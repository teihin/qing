package api

import (
	"context"
	"encoding/json"
	"net/http"
	"strings"
	"time"

	"xuanmanager/internal/realtime"
	"xuanmanager/internal/regsecure"
)

// handleLoginTicketWS 是登录取票专用安全通道：握手与 pwd-ws 完全一致
// （设备签名 + 构建密钥 proof + Android Key Attestation / localhost web 调试 proof），
// 但使用独立的握手令牌桶、并发闸门与更短的握手超时，不挤占改密/客服票据。
func (s *Server) handleLoginTicketWS(w http.ResponseWriter, r *http.Request) {
	if s.regSigner == nil {
		http.NotFound(w, r)
		return
	}
	if !s.allowWSHandshake(s.loginTicketHandshakeGate) {
		w.Header().Set("Retry-After", "1")
		http.Error(w, "busy", http.StatusTooManyRequests)
		return
	}
	if s.loginTicketConnSem != nil {
		select {
		case s.loginTicketConnSem <- struct{}{}:
			defer func() { <-s.loginTicketConnSem }()
		default:
			http.Error(w, "busy", http.StatusServiceUnavailable)
			return
		}
	}

	conn, err := realtime.Upgrade(w, r)
	if err != nil {
		return
	}
	defer conn.Close()
	s.logger.Info("login ticket ws upgrade", "remote", clientIP(r), "ua", r.UserAgent())

	// 匿名连接最多占 5 秒完成 hello/auth，降低慢连接占槽的 DoS 面。
	_ = conn.SetReadDeadline(time.Now().Add(5 * time.Second))
	secrets, requireProof := s.registrationClientSecrets(r.Context())
	session, err := regsecure.NewServerSession(s.regSigner, regsecure.Config{
		PowDifficulty:      s.cfg.RegPowDifficulty,
		ClockSkew:          time.Minute,
		AttestMode:         "optional",
		ClientSecrets:      secrets,
		RequireClientProof: requireProof,
	})
	if err != nil {
		return
	}

	hello, err := conn.ReadMessage()
	if err != nil {
		return
	}
	ack, err := session.HandleHello(hello)
	if err != nil {
		s.logger.Warn("login ticket ws hello rejected", "remote", clientIP(r), "error", err)
		return
	}
	if err := conn.WriteText(ack); err != nil {
		return
	}

	authRaw, err := conn.ReadMessage()
	if err != nil {
		return
	}
	if err := session.HandleAuth(authRaw); err != nil {
		s.logger.Warn("login ticket ws auth rejected", "remote", clientIP(r), "error", err)
		return
	}
	s.logger.Info("login ticket ws auth ok", "remote", clientIP(r), "platform", session.Platform(),
		"device", shortHash(session.DevicePubHash()))

	// 与改密通道共用同一套证明策略；Android 正式包必须通过 Key Attestation，
	// localhost 调试版（web + client proof + debug proof）由 issueLoginTicketCore 再核验。
	if allowed, code, message := s.applySessionAttestation(r.Context(), session, session.DevicePubHash(), "login_ticket"); !allowed {
		s.logger.Warn("login ticket ws attestation rejected", "remote", clientIP(r),
			"platform", session.Platform(), "device", shortHash(session.DevicePubHash()), "code", code)
		s.writePasswordWSError(conn, session, codeAppIntegrityRequired, message)
		return
	}

	if err := conn.WriteJSON(regsecure.Ready{
		Type:  "ready",
		V:     regsecure.Version,
		Trust: session.Trust(),
		Time:  time.Now().Unix(),
	}); err != nil {
		return
	}

	_ = conn.SetReadDeadline(time.Now().Add(10 * time.Second))
	frame, err := conn.ReadMessage()
	if err != nil {
		return
	}
	plain, err := session.OpenFrame(frame)
	if err != nil {
		s.logger.Warn("login ticket ws frame rejected", "remote", clientIP(r), "error", err)
		return
	}
	var payload wsChangePwdPayload
	if err := json.Unmarshal(plain, &payload); err != nil {
		s.logger.Warn("login ticket ws payload invalid", "remote", clientIP(r))
		return
	}
	action := strings.TrimSpace(payload.Action)
	if action != "" && action != passwordWSActionLoginTicket {
		s.writePasswordWSError(conn, session, codeBadParameters, "参数格式错误")
		return
	}
	account := strings.TrimSpace(payload.Account)
	if account == "" || strings.TrimSpace(payload.LoginPwd) == "" {
		s.writePasswordWSError(conn, session, codeBadParameters, "参数格式错误")
		return
	}
	if bound := strings.TrimSpace(session.Account()); bound != "" && !strings.EqualFold(bound, account) {
		s.writePasswordWSError(conn, session, codeBadParameters, "参数格式错误")
		return
	}
	normalized, ok := normalizeLoginTicketAccount(account)
	if !ok {
		s.writePasswordWSError(conn, session, codeBadParameters, "参数格式错误")
		return
	}
	clientKey := session.DevicePubHash()
	now := time.Now()
	if !s.loginTicketUserRate.allow("account:"+normalized, now) || !s.loginTicketUserRate.allow("device:"+clientKey, now) {
		s.logger.Warn("login ticket ws rate limited", "remote", clientIP(r), "account", shortHash(normalized))
		s.writePasswordWSError(conn, session, codeRateLimited, "请求过于频繁，请稍后再试")
		return
	}

	ctx, cancel := context.WithTimeout(r.Context(), 5*time.Second)
	defer cancel()
	ticket, expiresAt, ttlSeconds, code, message := s.issueLoginTicketCore(ctx, account, payload.LoginPwd,
		clientIP(r), clientKey, session.Trust(), session.Platform(), session.ClientProofOK(),
		payload.DebugNonce, payload.DebugProof)
	if code != codePasswordOK {
		s.writePasswordWSError(conn, session, code, message)
		return
	}
	response, err := json.Marshal(map[string]any{
		"ok":      true,
		"code":    codePasswordOK,
		"message": "ok",
		"data": map[string]any{
			"ticket":    ticket,
			"expiresAt": expiresAt,
			"expiresIn": ttlSeconds,
		},
	})
	if err != nil {
		return
	}
	sealed, err := session.SealFrame(response)
	if err != nil {
		return
	}
	_ = conn.WriteBinary(sealed)
	s.logger.Info("login ticket ws issued", "remote", clientIP(r), "platform", session.Platform(),
		"account", shortHash(normalized), "debug", session.Trust() < 2)
}
