package api

import (
	"context"
	"errors"
	"fmt"
	"net/http"
	"strings"
	"sync"
)

// 系统全局设置统一登记表：今后新增的全局设置按类型追加到 globalSettingDefinitions，
// 后台页面按列表展示；值直接寄存在游戏端哈希表 kbedm.usr_hash_info（缺行用默认值）。
const (
	globalSettingIDClubQuotaEnabled = "club_quota_enabled"
	// 游戏端从 usr_hash_info 读取的键名，沿用现有中文哈希键约定。
	globalSettingKeyClubQuotaEnabled = "是否启用俱乐部额度"
	globalSettingStorageTable        = "kbedm.usr_hash_info"
	globalSettingAuditAction         = "configuration.global_setting.update"
)

type globalSettingDefinition struct {
	ID          string
	HashKey     string
	Name        string
	Description string
	Type        string
	DefaultBool bool
}

// 第一项：是否启用俱乐部额度。当前游戏内额度功能在用，缺省按启用，避免未配置时意外停用。
var globalSettingDefinitions = []globalSettingDefinition{
	{
		ID:          globalSettingIDClubQuotaEnabled,
		HashKey:     globalSettingKeyClubQuotaEnabled,
		Name:        "是否启用俱乐部额度",
		Description: "俱乐部额度功能的全局总开关；关闭后是否停用由游戏服务端读取该 HASH 后执行。",
		Type:        "bool",
		DefaultBool: true,
	},
}

var globalSettingsMutationMu sync.Mutex

type globalSettingItem struct {
	ID            string `json:"id"`
	HashKey       string `json:"hashKey"`
	Name          string `json:"name"`
	Description   string `json:"description"`
	Type          string `json:"type"`
	Value         any    `json:"value"`
	DefaultValue  any    `json:"defaultValue"`
	RawValue      string `json:"rawValue"`
	Configured    bool   `json:"configured"`
	RowCount      int    `json:"rowCount"`
	DuplicateRows int    `json:"duplicateRows"`
	ParseError    string `json:"parseError,omitempty"`
}

type globalSettingsState struct {
	Items   []globalSettingItem `json:"items"`
	Storage string              `json:"storage"`
}

type updateGlobalSettingRequest struct {
	Value         *bool `json:"value"`
	ExpectedValue *bool `json:"expectedValue"`
	Confirm       bool  `json:"confirm"`
}

func findGlobalSettingDefinition(id string) (globalSettingDefinition, bool) {
	id = strings.TrimSpace(id)
	for _, definition := range globalSettingDefinitions {
		if definition.ID == id {
			return definition, true
		}
	}
	return globalSettingDefinition{}, false
}

func parseGlobalBoolSetting(content string) (bool, error) {
	switch strings.ToLower(strings.TrimSpace(content)) {
	case "1", "true", "on", "yes", "开", "开启":
		return true, nil
	case "0", "false", "off", "no", "关", "关闭":
		return false, nil
	default:
		return false, fmt.Errorf("无法识别的开关值 %q", strings.TrimSpace(content))
	}
}

func (s *Server) queryGlobalSetting(ctx context.Context, definition globalSettingDefinition) (globalSettingItem, error) {
	item := globalSettingItem{
		ID: definition.ID, HashKey: definition.HashKey, Name: definition.Name, Description: definition.Description,
		Type: definition.Type, DefaultValue: definition.DefaultBool,
	}
	rows, err := s.loadHashSettingRows(ctx, definition.HashKey)
	if err != nil {
		return item, err
	}
	item.RowCount = len(rows)
	if len(rows) > 1 {
		item.DuplicateRows = len(rows) - 1
	}
	value := definition.DefaultBool
	if len(rows) > 0 {
		item.Configured = true
		item.RawValue = rows[len(rows)-1].Content
		parsed, parseErr := parseGlobalBoolSetting(item.RawValue)
		if parseErr != nil {
			item.ParseError = parseErr.Error()
		} else {
			value = parsed
		}
	}
	item.Value = value
	return item, nil
}

func (s *Server) queryGlobalSettings(ctx context.Context) (globalSettingsState, error) {
	state := globalSettingsState{Items: make([]globalSettingItem, 0, len(globalSettingDefinitions)), Storage: globalSettingStorageTable}
	for _, definition := range globalSettingDefinitions {
		item, err := s.queryGlobalSetting(ctx, definition)
		if err != nil {
			return state, err
		}
		state.Items = append(state.Items, item)
	}
	return state, nil
}

// clubQuotaEnabled 读取「是否启用俱乐部额度」当前生效值（HASH 缺行按默认启用）。
// 供客户端配套的后台列表/写操作守卫使用；读库失败返回错误，由调用方决定降级或拒绝写入。
func (s *Server) clubQuotaEnabled(ctx context.Context) (bool, error) {
	if s == nil || s.db == nil {
		return false, errors.New("配置存储未就绪")
	}
	definition, ok := findGlobalSettingDefinition(globalSettingIDClubQuotaEnabled)
	if !ok {
		return false, errors.New("俱乐部额度开关未登记")
	}
	item, err := s.queryGlobalSetting(ctx, definition)
	if err != nil {
		return false, err
	}
	enabled, ok := item.Value.(bool)
	if !ok {
		return false, errors.New("俱乐部额度开关值无效")
	}
	return enabled, nil
}

func validateUpdateGlobalSettingRequest(input updateGlobalSettingRequest) (bool, bool, error) {
	if input.Value == nil {
		return false, false, errors.New("请提交要保存的设置值")
	}
	if input.ExpectedValue == nil {
		return false, false, errors.New("请提交页面当前值")
	}
	if !input.Confirm {
		return false, false, errors.New("请先勾选确认再保存")
	}
	return *input.Value, *input.ExpectedValue, nil
}

// GET /api/configuration/global-settings：统一返回登记表中的全部全局设置及当前 HASH 值。
func (s *Server) handleListGlobalSettings(w http.ResponseWriter, r *http.Request, _ principal) {
	if s.db == nil {
		writeError(w, http.StatusInternalServerError, "GLOBAL_SETTINGS_UNAVAILABLE", "配置存储未就绪")
		return
	}
	state, err := s.queryGlobalSettings(r.Context())
	if err != nil {
		s.logger.Error("read global settings", "error", err)
		writeError(w, http.StatusInternalServerError, "GLOBAL_SETTINGS_QUERY_FAILED", "读取全局设置失败")
		return
	}
	writeData(w, http.StatusOK, state)
}

// PUT /api/configuration/global-settings/{settingId}：直接写 kbedm.usr_hash_info，回读校验并审计。
func (s *Server) handleUpdateGlobalSetting(w http.ResponseWriter, r *http.Request, p principal) {
	definition, ok := findGlobalSettingDefinition(r.PathValue("settingId"))
	if !ok {
		writeError(w, http.StatusNotFound, "GLOBAL_SETTING_NOT_FOUND", "没有找到这个全局设置")
		return
	}
	if s.db == nil {
		writeError(w, http.StatusInternalServerError, "GLOBAL_SETTINGS_UNAVAILABLE", "配置存储未就绪")
		return
	}
	var input updateGlobalSettingRequest
	if !decodeJSON(w, r, &input) {
		return
	}
	target, expected, err := validateUpdateGlobalSettingRequest(input)
	if err != nil {
		writeError(w, http.StatusBadRequest, "INVALID_GLOBAL_SETTING", err.Error())
		return
	}

	globalSettingsMutationMu.Lock()
	defer globalSettingsMutationMu.Unlock()
	ctx := r.Context()
	current, err := s.queryGlobalSetting(ctx, definition)
	if err != nil {
		s.logger.Error("read global setting before update", "error", err, "id", definition.ID)
		writeError(w, http.StatusInternalServerError, "GLOBAL_SETTINGS_QUERY_FAILED", "读取原全局设置失败")
		return
	}
	currentValue, _ := current.Value.(bool)
	if currentValue != expected {
		writeError(w, http.StatusConflict, "GLOBAL_SETTING_CONFLICT", "该设置已被其他操作修改，请刷新后重试")
		return
	}
	if current.Configured && current.ParseError == "" && currentValue == target {
		writeError(w, http.StatusBadRequest, "GLOBAL_SETTING_UNCHANGED", "设置没有变化")
		return
	}
	requestAudit := map[string]any{"id": definition.ID, "hashKey": definition.HashKey, "value": target}
	beforeAudit := map[string]any{"value": currentValue, "configured": current.Configured, "rawValue": current.RawValue}

	if _, writeErr := s.writeBoolHashSetting(ctx, definition.HashKey, target); writeErr != nil {
		s.logger.Error("write global setting failed", "error", writeErr, "id", definition.ID)
		s.audit(ctx, &p, globalSettingAuditAction, "usr_hash_info", definition.HashKey, requestAudit, beforeAudit, nil, http.StatusInternalServerError, "保存全局设置失败: "+writeErr.Error(), clientIP(r))
		writeError(w, http.StatusInternalServerError, "GLOBAL_SETTING_UPDATE_FAILED", "保存全局设置失败")
		return
	}
	state, err := s.queryGlobalSettings(ctx)
	if err != nil {
		s.logger.Error("read global settings after update", "error", err, "id", definition.ID)
		state = globalSettingsState{Items: []globalSettingItem{}, Storage: globalSettingStorageTable}
	}
	s.audit(ctx, &p, globalSettingAuditAction, "usr_hash_info", definition.HashKey, requestAudit, beforeAudit,
		map[string]any{"value": target, "hashKey": definition.HashKey}, 0, "全局设置已保存并回读校验", clientIP(r))
	s.logger.Info("global setting updated", "operator", p.Username, "id", definition.ID, "hashKey", definition.HashKey, "before", currentValue, "after", target)
	writeData(w, http.StatusOK, state)
}
