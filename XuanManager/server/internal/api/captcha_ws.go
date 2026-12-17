package api

import (
	"encoding/json"
	"net/http"
	"strings"
	"time"

	"xuanmanager/internal/realtime"
	"xuanmanager/internal/regsecure"
)

type wsCaptchaRequest struct {
	Action string `json:"action"`
}

// captchaOwner 把验证码绑定到「设备公钥 + 登录账号」。
// 注册提交时用同一握手会话计算 owner，其他设备/账号拿到 captchaId 也用不了。
func captchaOwner(devicePubHash, account string) string {
	return strings.TrimSpace(devicePubHash) + "|" + strings.ToLower(strings.TrimSpace(account))
}

// handleCaptchaWS 通过加密 WS 签发注册滑动验证码，取完即关闭。
//
// 流程：与注册相同握手 -> 客户端发送加密帧 {"action":"captcha"} ->
// 服务端在加密帧返回图片/拼图/偏移，验证码答案只留在服务端。
// 这条短连接不等待用户拖动，拖完滑块后再单独走 /reg-ws 提交注册。
func (s *Server) handleCaptchaWS(w http.ResponseWriter, r *http.Request) {
	if !s.cfg.RegWSEnabled || s.regSigner == nil {
		http.NotFound(w, r)
		return
	}
	if !s.allowWSHandshake(s.captchaHandshakeGate) {
		w.Header().Set("Retry-After", "1")
		http.Error(w, "busy", http.StatusTooManyRequests)
		return
	}
	if s.captchaConnSem != nil {
		select {
		case s.captchaConnSem <- struct{}{}:
			defer func() { <-s.captchaConnSem }()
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
	s.logger.Info("captcha ws upgrade", "remote", clientIP(r), "ua", r.UserAgent())

	_ = conn.SetReadDeadline(time.Now().Add(15 * time.Second))
	secrets, requireProof := s.registrationClientSecrets(r.Context())
	session, err := regsecure.NewServerSession(s.regSigner, regsecure.Config{
		PowDifficulty:      s.cfg.RegPowDifficulty,
		ClockSkew:          time.Minute,
		AttestMode:         s.cfg.RegAttestMode,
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
	var helloPeek struct {
		V        int    `json:"v"`
		Platform string `json:"platform"`
		DeviceID string `json:"device_id"`
	}
	if json.Unmarshal(hello, &helloPeek) == nil && helloPeek.V >= 3 && strings.EqualFold(helloPeek.Platform, "web") {
		if !s.registrationSaltGate.allow(helloPeek.DeviceID, time.Now()) {
			s.logger.Warn("captcha ws salt limited", "remote", clientIP(r))
			return
		}
	}
	ack, err := session.HandleHello(hello)
	if err != nil {
		s.logger.Warn("captcha ws hello rejected", "remote", clientIP(r), "error", err)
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
		s.logger.Warn("captcha ws auth rejected", "remote", clientIP(r), "error", err)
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

	_ = conn.SetReadDeadline(time.Now().Add(30 * time.Second))
	frame, err := conn.ReadMessage()
	if err != nil {
		return
	}
	plain, err := session.OpenFrame(frame)
	if err != nil {
		s.logger.Warn("captcha ws frame rejected", "remote", clientIP(r), "error", err)
		return
	}
	var request wsCaptchaRequest
	if err := json.Unmarshal(plain, &request); err != nil {
		s.writeSecureError(conn, session, "BAD_PARAMETERS", "参数格式错误")
		return
	}
	if action := strings.TrimSpace(request.Action); action != "" && action != "captcha" {
		s.writeSecureError(conn, session, "BAD_PARAMETERS", "参数格式错误")
		return
	}
	// 验证码开关也通过加密帧下发，客户端不再需要匿名 HTTP registration-config。
	if !s.registrationCaptchaEnabled(r.Context()) {
		encoded, err := json.Marshal(map[string]any{"ok": true, "data": map[string]any{"captchaRequired": false}})
		if err != nil {
			return
		}
		sealed, err := session.SealFrame(encoded)
		if err != nil {
			return
		}
		_ = conn.WriteBinary(sealed)
		return
	}

	response, code, message := s.issueRegistrationCaptcha(time.Now(),
		captchaOwner(session.DevicePubHash(), session.Account()))
	if code != "" {
		s.logger.Warn("captcha ws issue failed", "remote", clientIP(r), "code", code)
		s.writeSecureError(conn, session, code, message)
		return
	}
	encoded, err := json.Marshal(map[string]any{"ok": true, "data": response})
	if err != nil {
		return
	}
	sealed, err := session.SealFrame(encoded)
	if err != nil {
		return
	}
	if err := conn.WriteBinary(sealed); err != nil {
		return
	}
	s.logger.Info("captcha ws issued", "remote", clientIP(r), "platform", session.Platform())
}
