package api

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"strings"
	"unicode/utf8"
)

// 安全卫士公开展示配置：只控制游戏内「安全卫士」弹窗展示的封禁人数与封禁名单，
// 不参与真实封号逻辑。内容存在 mgr_platform_setting，后台在「封号管理」页面编辑，
// 游戏端通过无需登录的公开只读接口拉取。
const (
	securityGuardSettingKey  = "security_guard.public_config"
	securityGuardMaxEntries  = 100
	securityGuardAuditAction = "game.security_guard.update"
	securityGuardMaxCount    = 99999999
)

type securityGuardEntry struct {
	Name     string `json:"name"`
	PlayerID string `json:"playerId"`
	Reason   string `json:"reason"`
	Days     int    `json:"days"`
}

type securityGuardConfig struct {
	BanCount30d int                  `json:"banCount30d"`
	BanCount3d  int                  `json:"banCount3d"`
	Entries     []securityGuardEntry `json:"entries"`
}

func defaultSecurityGuardConfig() securityGuardConfig {
	return securityGuardConfig{Entries: []securityGuardEntry{}}
}

func normalizeSecurityGuardConfig(input securityGuardConfig) (securityGuardConfig, error) {
	out := securityGuardConfig{BanCount30d: input.BanCount30d, BanCount3d: input.BanCount3d, Entries: []securityGuardEntry{}}
	if out.BanCount30d < 0 || out.BanCount30d > securityGuardMaxCount {
		return out, errors.New("近 30 天封禁人数需在 0 到 99999999 之间")
	}
	if out.BanCount3d < 0 || out.BanCount3d > securityGuardMaxCount {
		return out, errors.New("近 3 天封禁人数需在 0 到 99999999 之间")
	}
	if len(input.Entries) > securityGuardMaxEntries {
		return out, fmt.Errorf("封禁名单最多配置 %d 条", securityGuardMaxEntries)
	}
	for i, raw := range input.Entries {
		row := securityGuardEntry{
			Name:     strings.TrimSpace(raw.Name),
			PlayerID: strings.TrimSpace(raw.PlayerID),
			Reason:   strings.TrimSpace(raw.Reason),
			Days:     raw.Days,
		}
		line := i + 1
		if row.Name == "" {
			return out, fmt.Errorf("封禁名单第 %d 行缺少展示昵称", line)
		}
		if utf8.RuneCountInString(row.Name) > 24 {
			return out, fmt.Errorf("封禁名单第 %d 行展示昵称不能超过 24 个字符", line)
		}
		if utf8.RuneCountInString(row.PlayerID) > 24 {
			return out, fmt.Errorf("封禁名单第 %d 行展示 ID 不能超过 24 个字符", line)
		}
		if row.Reason == "" {
			return out, fmt.Errorf("封禁名单第 %d 行缺少违规原因", line)
		}
		if utf8.RuneCountInString(row.Reason) > 24 {
			return out, fmt.Errorf("封禁名单第 %d 行违规原因不能超过 24 个字符", line)
		}
		if row.Days < 1 || row.Days > 365 {
			return out, fmt.Errorf("封禁名单第 %d 行封禁天数需在 1 到 365 之间", line)
		}
		out.Entries = append(out.Entries, row)
	}
	return out, nil
}

func (s *Server) currentSecurityGuardConfig(ctx context.Context) securityGuardConfig {
	raw := strings.TrimSpace(s.platformSetting(ctx, securityGuardSettingKey))
	if raw == "" {
		return defaultSecurityGuardConfig()
	}
	var cfg securityGuardConfig
	if err := json.Unmarshal([]byte(raw), &cfg); err != nil {
		return defaultSecurityGuardConfig()
	}
	if cfg.Entries == nil {
		cfg.Entries = []securityGuardEntry{}
	}
	return cfg
}

// handlePublicSecurityGuard 给游戏内「安全卫士」弹窗用的公开只读接口：无需登录。
// Caddy 对 :28800 的 /xuanmanager/* 剥离前缀后转发到本服务 /api/game/security-guard。
func (s *Server) handlePublicSecurityGuard(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Access-Control-Allow-Origin", "*")
	w.Header().Set("Cache-Control", "no-store, max-age=0")
	writeData(w, http.StatusOK, s.currentSecurityGuardConfig(r.Context()))
}

func (s *Server) handleGetSecurityGuardConfig(w http.ResponseWriter, r *http.Request, p principal) {
	writeData(w, http.StatusOK, s.currentSecurityGuardConfig(r.Context()))
}

func (s *Server) handleUpdateSecurityGuardConfig(w http.ResponseWriter, r *http.Request, p principal) {
	var input securityGuardConfig
	if !decodeJSON(w, r, &input) {
		return
	}
	normalized, err := normalizeSecurityGuardConfig(input)
	if err != nil {
		writeError(w, http.StatusBadRequest, "INVALID_SECURITY_GUARD_CONFIG", err.Error())
		return
	}
	encoded, err := json.Marshal(normalized)
	if err != nil {
		writeError(w, http.StatusInternalServerError, "WRITE_FAILED", "保存失败")
		return
	}
	before := s.currentSecurityGuardConfig(r.Context())
	if err := s.savePlatformSetting(r.Context(), securityGuardSettingKey, string(encoded), p.Username); err != nil {
		s.logger.Error("save security guard config", "error", err)
		writeError(w, http.StatusInternalServerError, "WRITE_FAILED", "保存失败")
		return
	}
	after := s.currentSecurityGuardConfig(r.Context())
	s.audit(r.Context(), &p, securityGuardAuditAction, "platform_setting", securityGuardSettingKey,
		map[string]any{"banCount30d": normalized.BanCount30d, "banCount3d": normalized.BanCount3d, "entryCount": len(normalized.Entries)},
		before, after, 0, "", clientIP(r))
	writeData(w, http.StatusOK, after)
}