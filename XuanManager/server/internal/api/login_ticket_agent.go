package api

import (
	"context"
	"database/sql"
	"errors"
	"fmt"
	"net/http"
	"strings"
)

// agentLoginTicketRequest 是自动化 worker 节点申请机器人登录票据的请求。
// 节点用 X-Agent-Token（租约令牌）认证；只允许给分配给该节点的机器人账号签发。
type agentLoginTicketRequest struct {
	Account string `json:"account"`
}

func (s *Server) handleAgentLoginTicket(w http.ResponseWriter, r *http.Request, agent agentIdentity) {
	var input agentLoginTicketRequest
	if !decodeJSON(w, r, &input) {
		return
	}
	account := strings.TrimSpace(input.Account)
	if account == "" {
		writeError(w, http.StatusBadRequest, "INVALID_PARAMETERS", "账号不能为空")
		return
	}
	normalized, ok := normalizeLoginTicketAccount(account)
	if !ok {
		writeError(w, http.StatusBadRequest, "INVALID_PARAMETERS", "账号格式不正确")
		return
	}
	ctx := r.Context()
	var robotAccount string
	err := s.db.QueryRowContext(ctx, `SELECT account FROM mgr_automation_robot
WHERE worker_id = ? AND LOWER(account) = ? LIMIT 1`, agent.WorkerID, normalized).Scan(&robotAccount)
	if errors.Is(err, sql.ErrNoRows) {
		s.logger.Warn("agent login ticket rejected: robot not assigned", "workerId", agent.WorkerID, "account", shortHash(normalized))
		writeError(w, http.StatusForbidden, "ROBOT_NOT_ASSIGNED", "该机器人账号未分配给当前节点")
		return
	}
	if err != nil {
		s.logger.Error("agent login ticket robot lookup failed", "error", err, "workerId", agent.WorkerID)
		writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取机器人分配失败")
		return
	}
	ticket, expiresAt, ttlSeconds, code, message := s.issueAutomationLoginTicket(ctx, normalized, agent)
	if code != codePasswordOK {
		writeError(w, http.StatusInternalServerError, "TICKET_ISSUE_FAILED", message)
		return
	}
	s.logger.Info("agent login ticket issued", "workerId", agent.WorkerID, "account", shortHash(normalized),
		"hash", shortHash(ticket), "expires_at", expiresAt)
	writeData(w, http.StatusOK, map[string]any{
		"ticket":    ticket,
		"expiresAt": expiresAt,
		"expiresIn": ttlSeconds,
	})
}

// issueAutomationLoginTicket 为服务端受控的自动化 worker 账号签发一次性票据。
// 调用方已通过节点租约认证，并确认机器人账号分配给该节点；不要求 Android 硬件证明。
func (s *Server) issueAutomationLoginTicket(ctx context.Context, normalized string, agent agentIdentity) (string, int64, int, int, string) {
	ticket, err := generateLoginTicket()
	if err != nil {
		s.logger.Error("generate automation login ticket failed", "error", err)
		return "", 0, 0, codeBadParameters, "登录票据签发失败"
	}
	digest, err := hashLoginTicket(ticket)
	if err != nil {
		s.logger.Error("hash automation login ticket failed", "error", err)
		return "", 0, 0, codeBadParameters, "登录票据签发失败"
	}
	ttlSeconds := s.loginTicketTTLSeconds()
	deviceHash := fmt.Sprintf("agent:%d", agent.WorkerID)
	if _, err := s.db.ExecContext(ctx, `INSERT INTO mgr_login_ticket
(ticket_hash, account, platform, attest_trust, device_key_hash, issued_at, expires_at, used_at, used_by, status)
VALUES (?, ?, ?, ?, ?, UNIX_TIMESTAMP(), UNIX_TIMESTAMP() + ?, NULL, NULL, 0)`,
		digest, normalized, "worker", 0, deviceHash, ttlSeconds); err != nil {
		s.logger.Error("insert automation login ticket failed", "error", err, "workerId", agent.WorkerID)
		return "", 0, 0, codeBadParameters, "登录票据签发失败"
	}
	var expiresAt int64
	if err := s.db.QueryRowContext(ctx, `SELECT expires_at FROM mgr_login_ticket WHERE ticket_hash = ? LIMIT 1`, digest).
		Scan(&expiresAt); err != nil {
		s.logger.Error("readback automation login ticket failed", "error", err, "workerId", agent.WorkerID)
		return "", 0, 0, codeBadParameters, "登录票据签发失败"
	}
	return ticket, expiresAt, ttlSeconds, codePasswordOK, ""
}
