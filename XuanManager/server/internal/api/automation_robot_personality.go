package api

import (
	"encoding/json"
	"fmt"
	"net/http"
	"strconv"
	"strings"
)

// strategyPersonalityFromConfig 取策略配置里的默认性格（空/非法返回空）。
func strategyPersonalityFromConfig(raw string) string {
	if strings.TrimSpace(raw) == "" {
		return ""
	}
	var parsed struct {
		Personality string `json:"personality"`
	}
	if json.Unmarshal([]byte(raw), &parsed) != nil {
		return ""
	}
	personality, msg := normalizeRobotPersonality(parsed.Personality)
	if msg != "" {
		return ""
	}
	return personality
}

type robotPersonalityRequest struct {
	IDs         []int64 `json:"ids"`
	Personality string  `json:"personality"`
}

type robotPersonalityResult struct {
	ID         int64  `json:"id"`
	TerminalNo string `json:"terminalNo"`
	Ok         bool   `json:"ok"`
	Message    string `json:"message"`
}

// handleSetRobotPersonality 单台/批量设置机器人性格。personality 为空表示清除单独设置、跟随绑定策略默认性格。
// 权限沿用 automation.robot.update（与编辑机器人一致）。
func (s *Server) handleSetRobotPersonality(w http.ResponseWriter, r *http.Request, p principal) {
	var input robotPersonalityRequest
	if !decodeJSON(w, r, &input) {
		return
	}
	if len(input.IDs) == 0 || len(input.IDs) > 100 {
		writeError(w, http.StatusBadRequest, "INVALID_IDS", "批量设置性格需要选择 1 到 100 个机器人")
		return
	}
	personality, msg := normalizeRobotPersonality(input.Personality)
	if msg != "" {
		writeError(w, http.StatusBadRequest, "INVALID_PERSONALITY", msg)
		return
	}
	scope, err := s.automationScope(r.Context(), p)
	if err != nil {
		writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取数据范围失败")
		return
	}
	seen := map[int64]bool{}
	results := make([]robotPersonalityResult, 0, len(input.IDs))
	succeeded, failed := 0, 0
	for _, id := range input.IDs {
		if id <= 0 || seen[id] {
			continue
		}
		seen[id] = true
		item := robotPersonalityResult{ID: id}
		var terminalNo, clubID string
		if err := s.db.QueryRowContext(r.Context(), "SELECT terminal_no, club_id FROM mgr_automation_robot WHERE id = ?", id).
			Scan(&terminalNo, &clubID); err != nil {
			item.Message = "终端不存在"
			failed++
			results = append(results, item)
			continue
		}
		item.TerminalNo = terminalNo
		if !scope.Allows(clubID) {
			item.Message = "超出当前角色的俱乐部范围"
			failed++
			results = append(results, item)
			continue
		}
		if _, err := s.db.ExecContext(r.Context(), "UPDATE mgr_automation_robot SET personality = ? WHERE id = ?", personality, id); err != nil {
			if s.logger != nil {
				s.logger.Error("update robot personality", "error", err, "robotId", id)
			}
			item.Message = "保存性格失败"
			failed++
			results = append(results, item)
			continue
		}
		item.Ok = true
		if personality == "" {
			item.Message = "已改为跟随策略默认性格"
		} else {
			item.Message = "已设置性格：" + robotPersonalityLabelForAPI(personality)
		}
		succeeded++
		results = append(results, item)
	}
	if len(results) == 0 {
		writeError(w, http.StatusBadRequest, "INVALID_IDS", "没有有效的机器人 ID")
		return
	}
	display := "跟随策略"
	if personality != "" {
		display = robotPersonalityLabelForAPI(personality)
	}
	s.audit(r.Context(), &p, "automation.robot.personality", "automation_robot", joinInt64s(input.IDs),
		map[string]any{"ids": input.IDs, "personality": personality}, nil,
		map[string]any{"succeeded": succeeded, "failed": failed}, 0,
		fmt.Sprintf("设置机器人性格为 %s：成功 %d 台，失败 %d 台", display, succeeded, failed), clientIP(r))
	writeData(w, http.StatusOK, map[string]any{
		"results": results, "succeeded": succeeded, "failed": failed,
		"message": fmt.Sprintf("设置性格为 %s：成功 %d 台，失败 %d 台", display, succeeded, failed),
	})
}

func robotPersonalityLabelForAPI(value string) string {
	switch value {
	case robotPersonalityAggressive:
		return "激进"
	case robotPersonalityConservative:
		return "保守"
	case robotPersonalityVeteran:
		return "老树子"
	default:
		return value
	}
}

// 保留 strconv 引用给未来批量结果扩展时使用，避免 import 被误删。
var _ = strconv.Itoa
