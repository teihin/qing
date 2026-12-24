package api

import (
	"context"
	"errors"
	"fmt"
	"net/http"
	"strings"
	"sync"
	"unicode/utf8"
)

// 系统全局设置统一登记表：今后新增的全局设置按类型追加到 globalSettingDefinitions，
// 后台页面按列表展示；值直接寄存在游戏端哈希表 kbedm.usr_hash_info（缺行用默认值）。
const (
	globalSettingIDClubQuotaEnabled = "club_quota_enabled"
	// 游戏端从 usr_hash_info 读取的键名，沿用现有中文哈希键约定。
	globalSettingKeyClubQuotaEnabled = "是否启用俱乐部额度"
	// 客户端打开优化界面前校验的进入密码（全局唯一，明文存 HASH 供客户端查询比对）。
	globalSettingIDOptimizeEntryPassword    = "optimize_entry_password"
	globalSettingKeyOptimizeEntryPassword   = "进入优化界面密码"
	globalSettingStorageTable               = "kbedm.usr_hash_info"
	globalSettingAuditAction                = "configuration.global_setting.update"
	globalSettingOptimizePasswordMaxRune    = 32
)

type globalSettingDefinition struct {
	ID            string
	HashKey       string
	Name          string
	Description   string
	Type          string
	DefaultBool   bool
	DefaultString string
	MaxLength     int
	Secret        bool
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
	{
		ID:            globalSettingIDOptimizeEntryPassword,
		HashKey:       globalSettingKeyOptimizeEntryPassword,
		Name:          "进入优化界面密码",
		Description:   "巡查或牌桌内打开优化界面前需要输入的密码；修改后客户端需重新验证才能进入。",
		Type:          "string",
		DefaultString: "",
		MaxLength:     globalSettingOptimizePasswordMaxRune,
		Secret:        true,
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
	MaxLength     int    `json:"maxLength,omitempty"`
	Secret        bool   `json:"secret,omitempty"`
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
	Value         any  `json:"value"`
	ExpectedValue any  `json:"expectedValue"`
	Confirm       bool `json:"confirm"`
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
		Type: definition.Type, MaxLength: definition.MaxLength, Secret: definition.Secret,
	}
	if definition.Type == "string" {
		item.DefaultValue = definition.DefaultString
	} else {
		item.DefaultValue = definition.DefaultBool
	}
	rows, err := s.loadHashSettingRows(ctx, definition.HashKey)
	if err != nil {
		return item, err
	}
	item.RowCount = len(rows)
	if len(rows) > 1 {
		item.DuplicateRows = len(rows) - 1
	}
	if definition.Type == "string" {
		value := definition.DefaultString
		if len(rows) > 0 {
			item.Configured = true
			item.RawValue = rows[len(rows)-1].Content
			parsed, parseErr := parseGlobalStringSetting(item.RawValue, definition.MaxLength)
			if parseErr != nil {
				item.ParseError = parseErr.Error()
			} else {
				value = parsed
			}
		}
		item.Value = value
		return item, nil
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

func parseGlobalStringSetting(content string, maxLength int) (string, error) {
	value := strings.TrimSpace(content)
	if strings.ContainsAny(value, "\r\n") {
		return "", fmt.Errorf("不能包含换行符")
	}
	if maxLength > 0 && utf8.RuneCountInString(value) > maxLength {
		return "", fmt.Errorf("长度不能超过 %d 个字符", maxLength)
	}
	return value, nil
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

func normalizeGlobalSettingValue(definition globalSettingDefinition, raw any) (any, error) {
	if definition.Type == "string" {
		text, ok := raw.(string)
		if !ok {
			return "", errors.New("请提交字符串设置值")
		}
		value := strings.TrimSpace(text)
		if value == "" {
			return "", errors.New("进入优化界面密码不能为空")
		}
		if strings.ContainsAny(value, "\r\n") {
			return "", errors.New("进入优化界面密码不能包含换行符")
		}
		if definition.MaxLength > 0 && utf8.RuneCountInString(value) > definition.MaxLength {
			return "", fmt.Errorf("进入优化界面密码不能超过 %d 个字符", definition.MaxLength)
		}
		return value, nil
	}
	value, ok := raw.(bool)
	if !ok {
		return false, errors.New("请提交开关设置值")
	}
	return value, nil
}

func sameGlobalSettingValue(definition globalSettingDefinition, a any, b any) bool {
	if definition.Type == "string" {
		left, _ := a.(string)
		right, _ := b.(string)
		return left == right
	}
	left, _ := a.(bool)
	right, _ := b.(bool)
	return left == right
}

func validateUpdateGlobalSettingRequest(definition globalSettingDefinition, input updateGlobalSettingRequest) (any, any, error) {
	if input.Value == nil {
		return nil, nil, errors.New("请提交要保存的设置值")
	}
	if input.ExpectedValue == nil {
		return nil, nil, errors.New("请提交页面当前值")
	}
	if !input.Confirm {
		return nil, nil, errors.New("请先勾选确认再保存")
	}
	target, err := normalizeGlobalSettingValue(definition, input.Value)
	if err != nil {
		return nil, nil, err
	}
	var expected any
	if definition.Type == "string" {
		// 页面当前值允许为空串（尚未配置过密码时首次设置），只校验类型与长度。
		rawExpected, ok := input.ExpectedValue.(string)
		if !ok {
			return nil, nil, errors.New("页面当前值无效，请重新读取后再保存")
		}
		normalized, parseErr := parseGlobalStringSetting(rawExpected, definition.MaxLength)
		if parseErr != nil {
			return nil, nil, errors.New("页面当前值无效，请重新读取后再保存")
		}
		expected = normalized
	} else {
		normalized, parseErr := normalizeGlobalSettingValue(definition, input.ExpectedValue)
		if parseErr != nil {
			return nil, nil, errors.New("页面当前值无效，请重新读取后再保存")
		}
		expected = normalized
	}
	return target, expected, nil
}

// writeStringHashSetting 写文本型 HASH 设置并回读校验；失败恢复写入前的行快照。
func (s *Server) writeStringHashSetting(ctx context.Context, key string, content string) (string, error) {
	beforeRows, err := s.loadHashSettingRows(ctx, key)
	if err != nil {
		return "", err
	}
	var insertedID int64
	if len(beforeRows) == 0 {
		result, execErr := s.db.ExecContext(ctx,
			`INSERT INTO kbedm.usr_hash_info (hash_key, hash_content) VALUES (?, ?)`, key, content)
		if execErr == nil {
			insertedID, execErr = result.LastInsertId()
		}
		err = execErr
	} else {
		_, err = s.db.ExecContext(ctx,
			`UPDATE kbedm.usr_hash_info SET hash_content = ? WHERE hash_key = ?`, content, key)
	}
	if err != nil {
		if restoreErr := s.restoreHashSettingRows(ctx, key, beforeRows, insertedID); restoreErr != nil {
			return "", fmt.Errorf("%w（恢复原配置也失败：%v）", err, restoreErr)
		}
		return "", err
	}
	rows, err := s.loadHashSettingRows(ctx, key)
	after := ""
	if err == nil && len(rows) > 0 {
		after = strings.TrimSpace(rows[len(rows)-1].Content)
	}
	verifyErr := err
	if verifyErr == nil && after != content {
		verifyErr = fmt.Errorf("回读值不一致")
	}
	if verifyErr != nil {
		if restoreErr := s.restoreHashSettingRows(ctx, key, beforeRows, insertedID); restoreErr != nil {
			return "", fmt.Errorf("%w（恢复原配置也失败：%v）", verifyErr, restoreErr)
		}
		return "", verifyErr
	}
	return after, nil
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
	target, expected, err := validateUpdateGlobalSettingRequest(definition, input)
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
	currentValue := current.Value
	if !sameGlobalSettingValue(definition, currentValue, expected) {
		writeError(w, http.StatusConflict, "GLOBAL_SETTING_CONFLICT", "该设置已被其他操作修改，请刷新后重试")
		return
	}
	if current.Configured && current.ParseError == "" && sameGlobalSettingValue(definition, currentValue, target) {
		writeError(w, http.StatusBadRequest, "GLOBAL_SETTING_UNCHANGED", "设置没有变化")
		return
	}
	auditTarget := target
	auditCurrent := currentValue
	if definition.Secret {
		auditTarget = "******"
		auditCurrent = "******"
	}
	requestAudit := map[string]any{"id": definition.ID, "hashKey": definition.HashKey, "value": auditTarget}
	beforeAudit := map[string]any{"value": auditCurrent, "configured": current.Configured, "rawValue": current.RawValue}
	if definition.Secret && beforeAudit["rawValue"] != "" {
		beforeAudit["rawValue"] = "******"
	}

	writeErr := error(nil)
	if definition.Type == "string" {
		_, writeErr = s.writeStringHashSetting(ctx, definition.HashKey, target.(string))
	} else {
		_, writeErr = s.writeBoolHashSetting(ctx, definition.HashKey, target.(bool))
	}
	if writeErr != nil {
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
		map[string]any{"value": auditTarget, "hashKey": definition.HashKey}, 0, "全局设置已保存并回读校验", clientIP(r))
	s.logger.Info("global setting updated", "operator", p.Username, "id", definition.ID, "hashKey", definition.HashKey, "before", auditCurrent, "after", auditTarget)
	writeData(w, http.StatusOK, state)
}
