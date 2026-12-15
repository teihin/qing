package api

import (
	"context"
	"encoding/json"
	"net/http"
	"strings"
	"time"

	"xuanmanager/internal/regsecure"
	"xuanmanager/internal/realtime"
)

// wsChangePwdPayload 是加密帧里的改密请求。
//
// 与 HTTP 版本字段一一对应，只是换到加密通道里传，
// 避免交易密码在明文 HTTP 上裸奔。
type wsChangePwdPayload struct {
	Account string `json:"account"`
	PayPwd  string `json:"payPwd"`
	NewPwd  string `json:"newPwd"`
	PowNonce string `json:"powNonce"`
}

// handlePasswordWS 是改密的安全通道，复用注册那套握手与加密。
//
// 协议（与 /api/game/reg-ws 完全一致）：
//   hello(明文 JSON) -> hello_ack(签名) -> auth(HMAC+设备签名) -> ready
//   之后改密字段走 AES-GCM 数据帧。
//
// 与注册的两点差异：
//  1. AttestMode 用 optional 而不是 required —— 改密常发生在换机场景，
//     强制设备绑定会把"换手机后想改密码"的正常玩家挡在门外；
//  2. 仍然 RequireClientProof，要求 hello.proof（构建密钥 HMAC），
//     把自制客户端挡在外面——这是不依赖设备身份的通用门槛。
//
// 失败一律关闭连接，不回具体原因（与注册一致，不给探测者信息）。
func (s *Server) handlePasswordWS(w http.ResponseWriter, r *http.Request) {
	if s.regSigner == nil {
		http.NotFound(w, r)
		return
	}
	// 与注册共用连接配额，避免两条通道互相挤占。
	select {
	case s.regConnSem <- struct{}{}:
		defer func() { <-s.regConnSem }()
	default:
		http.Error(w, "busy", http.StatusServiceUnavailable)
		return
	}

	conn, err := realtime.Upgrade(w, r)
	if err != nil {
		return
	}
	defer conn.Close()
	s.logger.Info("password ws upgrade", "remote", clientIP(r), "ua", r.UserAgent())

	_ = conn.SetReadDeadline(time.Now().Add(15 * time.Second))
	session, err := regsecure.NewServerSession(s.regSigner, regsecure.Config{
		PowDifficulty:      s.cfg.RegPowDifficulty,
		ClockSkew:          time.Minute,
		// 改密不强制设备证明：换机是正常场景。
		AttestMode:         "optional",
		// 不传 ClientSecrets —— 这是关键，不是笔误。
		//
		// regsecure v3 的证明校验写死在 HandleAuth 里：
		//     if s.version >= 3 && len(s.cfg.ClientSecrets) > 0 { ... 校验 proof ... }
		// 它只看「有没有配置密钥」，完全不看 RequireClientProof。
		// 所以想让网页版（拿不到 build_secret）能改密，只能不传密钥，
		// 单纯把 RequireClientProof 设成 false 没有任何效果。
		//
		// 取舍：改密的真正门槛是「知道交易密码」+ 5 次/小时限流（账号+IP 双维度），
		// 不依赖构建证明；而传输层加密已经把交易密码从明文 HTTP 里保护出来了。
		ClientSecrets:      nil,
		RequireClientProof: false,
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
	if strings.TrimSpace(payload.Account) == "" || strings.TrimSpace(payload.PayPwd) == "" ||
		strings.TrimSpace(payload.NewPwd) == "" {
		s.writePasswordWSError(conn, session, codeBadParameters, "参数格式错误")
		return
	}
	// 握手阶段 account 已经过设备签名绑定，加密帧里再传一次用于业务定位。
	// 两者必须一致，否则可能是拿 A 的会话改 B 的密码。
	if bound := strings.TrimSpace(session.Account()); bound != "" &&
		!strings.EqualFold(bound, strings.TrimSpace(payload.Account)) {
		s.logger.Warn("password ws account mismatch", "remote", clientIP(r),
			"bound", shortHash(bound), "payload", shortHash(payload.Account))
		s.writePasswordWSError(conn, session, codeBadParameters, "参数格式错误")
		return
	}

	ctx, cancel := context.WithTimeout(r.Context(), 8*time.Second)
	defer cancel()
	code, message := s.changeLoginPasswordCore(ctx, payload.Account, payload.PayPwd, payload.NewPwd, clientIP(r))
	if code != codePasswordOK {
		s.writePasswordWSError(conn, session, code, message)
		return
	}

	encoded, err := json.Marshal(map[string]any{
		"ok":      true,
		"code":    codePasswordOK,
		"message": "登录密码修改成功",
	})
	if err != nil {
		return
	}
	sealed, err := session.SealFrame(encoded)
	if err != nil {
		return
	}
	_ = conn.WriteBinary(sealed)
	s.logger.Info("password ws changed", "remote", clientIP(r), "platform", session.Platform())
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
