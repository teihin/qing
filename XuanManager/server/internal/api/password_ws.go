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

// wsChangePwdPayload 是加密帧里的改密请求。
//
// 与 HTTP 版本字段一一对应，只是换到加密通道里传，
// 避免交易密码在明文 HTTP 上裸奔。
type wsChangePwdPayload struct {
	// Action 为空时按旧客户端处理，视为修改登录密码。
	Action  string `json:"action"`
	Account string `json:"account"`
	PayPwd  string `json:"payPwd"`
	NewPwd  string `json:"newPwd"`
	// 修改交易密码使用：playerId 为玩家 guuid，loginPwd 为登录密码，
	// newPayPwd 为新交易密码。登录名仍放在 Account，用于和握手会话绑定。
	PlayerID  string `json:"playerId"`
	LoginPwd  string `json:"loginPwd"`
	NewPayPwd string `json:"newPayPwd"`
	PowNonce  string `json:"powNonce"`
	// DebugNonce / DebugProof 仅 localhost 调试版申请登录票据时附带（HMAC 调试密钥）。
	DebugNonce string `json:"debugNonce"`
	DebugProof string `json:"debugProof"`
}

const (
	passwordWSActionLogin      = "changeLoginPassword"
	passwordWSActionPay        = "changePayPassword"
	passwordWSActionChatTicket = "issueChatTicket"
	// passwordWSActionLoginTicket 签发 KBE 登录票据（lt1.*），由客户端放进 Loginapp_login 的 clientdatas。
	passwordWSActionLoginTicket = "issueLoginTicket"
)

// handlePasswordWS 是改密的安全通道，复用注册那套握手与加密。
//
// 协议（与 /api/game/reg-ws 完全一致）：
//
//	hello(明文 JSON) -> hello_ack(签名) -> auth(HMAC+设备签名) -> ready
//	之后改密字段走 AES-GCM 数据帧。
//
// 与注册的两点差异：
//  1. AttestMode 用 optional 而不是 required —— 改密常发生在换机场景，
//     强制设备绑定会把"换手机后想改密码"的正常玩家挡在门外；
//  2. 与注册同样校验 hello.proof（构建密钥 HMAC）和设备签名，
//     把自制客户端和刷连接脚本挡在外面；AttestMode=optional 只为兼容换机改密。
//
// 失败一律关闭连接，不回具体原因（与注册一致，不给探测者信息）。
func (s *Server) handlePasswordWS(w http.ResponseWriter, r *http.Request) {
	if s.regSigner == nil {
		http.NotFound(w, r)
		return
	}
	if !s.allowWSHandshake(s.pwdHandshakeGate) {
		w.Header().Set("Retry-After", "1")
		http.Error(w, "busy", http.StatusTooManyRequests)
		return
	}
	// 改密有自己的连接配额，注册的连接洪泛影响不到改密，反之亦然。
	if s.pwdConnSem != nil {
		select {
		case s.pwdConnSem <- struct{}{}:
			defer func() { <-s.pwdConnSem }()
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
	s.logger.Info("password ws upgrade", "remote", clientIP(r), "ua", r.UserAgent())

	_ = conn.SetReadDeadline(time.Now().Add(15 * time.Second))
	secrets, requireProof := s.registrationClientSecrets(r.Context())
	session, err := regsecure.NewServerSession(s.regSigner, regsecure.Config{
		PowDifficulty: s.cfg.RegPowDifficulty,
		ClockSkew:     time.Minute,
		// 改密不强制设备证明：换机是正常场景。
		AttestMode: "optional",
		// 与注册使用同一套已发布客户端构建密钥；本机调试用 RegDebugSecret 生成 proof。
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
		s.logger.Warn("password ws hello rejected", "remote", clientIP(r), "error", err)
		return
	}
	s.logger.Info("password ws hello ok",
		"remote", clientIP(r), "platform", session.Platform(),
		"proof", session.ClientProofOK())
	if err := conn.WriteText(ack); err != nil {
		return
	}

	authRaw, err := conn.ReadMessage()
	if err != nil {
		return
	}
	if err := session.HandleAuth(authRaw); err != nil {
		s.logger.Warn("password ws auth rejected", "remote", clientIP(r), "debug", session.DebugInfo())
		return
	}
	s.logger.Info("password ws auth ok",
		"remote", clientIP(r), "device", shortHash(session.DevicePubHash()))

	// Android 改密/取客服票据必须携带有效的应用完整性证明：换签名重新打包的 APK
	// 无法生成与官方包名+证书摘要匹配的硬件证明，在进入 Ready 之前直接拒绝。
	if allowed, code, message := s.applySessionAttestation(r.Context(), session, session.DevicePubHash(), "password"); !allowed {
		s.logger.Warn("password ws attestation rejected", "remote", clientIP(r),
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

	_ = conn.SetReadDeadline(time.Now().Add(30 * time.Second))
	frame, err := conn.ReadMessage()
	if err != nil {
		return
	}
	plain, err := session.OpenFrame(frame)
	if err != nil {
		s.logger.Warn("password ws frame rejected", "error", err, "remote", clientIP(r))
		return
	}
	var payload wsChangePwdPayload
	if err := json.Unmarshal(plain, &payload); err != nil {
		s.logger.Warn("password ws payload invalid", "error", err, "remote", clientIP(r))
		return
	}
	account := strings.TrimSpace(payload.Account)
	if account == "" {
		s.writePasswordWSError(conn, session, codeBadParameters, "参数格式错误")
		return
	}
	// 握手阶段 account 已经过设备签名绑定，加密帧里再传一次用于业务定位。
	// 两者必须一致，否则可能是拿 A 的会话改 B 的密码。
	if bound := strings.TrimSpace(session.Account()); bound != "" &&
		!strings.EqualFold(bound, account) {
		s.logger.Warn("password ws account mismatch", "remote", clientIP(r),
			"bound", shortHash(bound), "payload", shortHash(account))
		s.writePasswordWSError(conn, session, codeBadParameters, "参数格式错误")
		return
	}

	ctx, cancel := context.WithTimeout(r.Context(), 8*time.Second)
	defer cancel()
	clientKey := session.DevicePubHash()
	action := strings.TrimSpace(payload.Action)
	if action == "" {
		action = passwordWSActionLogin
	}

	var code int
	var message string
	var successMessage string
	var resultData any
	switch action {
	case passwordWSActionLogin:
		if strings.TrimSpace(payload.PayPwd) == "" || strings.TrimSpace(payload.NewPwd) == "" {
			s.writePasswordWSError(conn, session, codeBadParameters, "参数格式错误")
			return
		}
		code, message = s.changeLoginPasswordCore(ctx, account, payload.PayPwd, payload.NewPwd, clientIP(r), clientKey)
		successMessage = "登录密码修改成功"
	case passwordWSActionPay:
		if strings.TrimSpace(payload.PlayerID) == "" || strings.TrimSpace(payload.LoginPwd) == "" ||
			strings.TrimSpace(payload.NewPayPwd) == "" {
			s.writePasswordWSError(conn, session, codeBadParameters, "参数格式错误")
			return
		}
		code, message = s.changePayPasswordCore(ctx, account, payload.PlayerID, payload.LoginPwd, payload.NewPayPwd, clientIP(r), clientKey)
		successMessage = "交易密码修改成功"
	case passwordWSActionChatTicket:
		if strings.TrimSpace(payload.LoginPwd) == "" {
			s.writePasswordWSError(conn, session, codeBadParameters, "参数格式错误")
			return
		}
		ticket, expiresAt, ticketCode, ticketMessage := s.issueChatTicketCore(ctx, account, payload.LoginPwd, clientIP(r), clientKey)
		code, message = ticketCode, ticketMessage
		if code == codePasswordOK {
			resultData = map[string]any{
				"ticket":    ticket,
				"expiresAt": expiresAt,
				"expiresIn": int(chatTicketTTL / time.Second),
			}
			successMessage = "ok"
		}
	case passwordWSActionLoginTicket:
		if strings.TrimSpace(payload.LoginPwd) == "" {
			s.writePasswordWSError(conn, session, codeBadParameters, "参数格式错误")
			return
		}
		// 兼容旧取票入口（28802 pwd-ws）：与 28806 一样走先验密码、再校验 iOS 设备绑定的核心。
		ticket, expiresAt, ttlSeconds, ticketCode, ticketMessage := s.issueLoginTicketCoreWithDeviceBinding(ctx, account, payload.LoginPwd, clientIP(r), session, payload.DebugNonce, payload.DebugProof)
		code, message = ticketCode, ticketMessage
		if code == codePasswordOK {
			resultData = map[string]any{
				"ticket":    ticket,
				"expiresAt": expiresAt,
				"expiresIn": ttlSeconds,
			}
			successMessage = "ok"
		}
	default:
		s.writePasswordWSError(conn, session, codeBadParameters, "参数格式错误")
		return
	}
	if code != codePasswordOK {
		s.writePasswordWSError(conn, session, code, message)
		return
	}

	response := map[string]any{
		"ok":      true,
		"code":    codePasswordOK,
		"message": successMessage,
	}
	if resultData != nil {
		response["data"] = resultData
	}
	encoded, err := json.Marshal(response)
	if err != nil {
		return
	}
	sealed, err := session.SealFrame(encoded)
	if err != nil {
		return
	}
	_ = conn.WriteBinary(sealed)
	s.logger.Info("password ws changed", "remote", clientIP(r), "platform", session.Platform(), "action", action)
}

func (s *Server) writePasswordWSError(conn *realtime.Conn, session *regsecure.ServerSession, code int, message string) {
	encoded, err := json.Marshal(map[string]any{
		"ok":    false,
		"code":  code,
		"error": map[string]string{"code": playerErrorCode(code), "message": message},
	})
	if err != nil {
		return
	}
	sealed, err := session.SealFrame(encoded)
	if err != nil {
		return
	}
	_ = conn.WriteBinary(sealed)
}
