package api

import (
	"encoding/json"
	"net/http"
	"strings"
	"time"

	"xuanmanager/internal/realtime"
	"xuanmanager/internal/regsecure"
)

type wsRegisterPayload struct {
	LoginName      string `json:"loginName"`
	Nickname       string `json:"nickname"`
	Password       string `json:"password"`
	AvatarIndex    string `json:"avatarIndex"`
	AntiTheft      bool   `json:"antiTheftEnabled"`
	DeviceID       string `json:"deviceId"`
	DevicePlatform string `json:"devicePlatform"`
	DeviceVersion  int    `json:"deviceVersion"`
	CaptchaID      string `json:"captchaId"`
	CaptchaOffset  int    `json:"captchaOffset"`
	CaptchaElapsed int    `json:"captchaElapsed"`
	CaptchaTrack   []int  `json:"captchaTrack"`
	Website        string `json:"website"`
	PowNonce       string `json:"powNonce"`
}

func shortHash(value string) string {
	if len(value) <= 12 {
		return value
	}
	return value[:12]
}

// handleRegistrationServerKey 返回服务端长期公钥。
// 公钥本身不是秘密；客户端仍然必须用内置值 pin，不能无条件信任本接口。
func (s *Server) handleRegistrationServerKey(w http.ResponseWriter, _ *http.Request) {
	writeData(w, http.StatusOK, map[string]any{
		"v":      regsecure.Version,
		"pubkey": s.regServerPub,
	})
}

// handleRegistrationWS 是注册安全通道的唯一入口。
//
// 协议：hello(明文 JSON) -> hello_ack(签名) -> auth(HMAC+设备签名) -> ready
// 之后所有注册字段走 AES-GCM 数据帧；失败一律关闭连接，不回具体原因。
func (s *Server) handleRegistrationWS(w http.ResponseWriter, r *http.Request) {
	if !s.cfg.RegWSEnabled || s.regSigner == nil {
		http.NotFound(w, r)
		return
	}
	if !s.allowWSHandshake(s.regHandshakeGate) {
		w.Header().Set("Retry-After", "1")
		http.Error(w, "busy", http.StatusTooManyRequests)
		return
	}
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
	s.logger.Info("registration ws upgrade",
		"remote", clientIP(r), "origin", r.Header.Get("Origin"), "ua", r.UserAgent())

	_ = conn.SetReadDeadline(time.Now().Add(15 * time.Second))
	secrets, requireProof := s.registrationClientSecrets(r.Context())

	hello, err := conn.ReadMessage()
	if err != nil {
		return
	}
	// v3 会在 hello_ack 里下发一次性证明盐：先按设备号限流，避免只建连接刷盐。
	var helloPeek struct {
		V        int    `json:"v"`
		Platform string `json:"platform"`
		DeviceID string `json:"device_id"`
	}
	if json.Unmarshal(hello, &helloPeek) == nil && helloPeek.V >= 3 && strings.EqualFold(helloPeek.Platform, "web") {
		if !s.registrationSaltGate.allow(helloPeek.DeviceID, time.Now()) {
			s.logger.Warn("registration ws salt limited", "remote", clientIP(r))
			return
		}
	}
	// 难度按平台区分：能做硬件证明的平台用常规难度；iOS/网页等无法证明硬件的平台
	// 提高 PoW 成本，让批量注册从"几乎免费"变成"每个账号都要付算力"。
	powDifficulty := s.registrationPowDifficulty(r.Context(), helloPeek.Platform)
	session, err := regsecure.NewServerSession(s.regSigner, regsecure.Config{
		PowDifficulty:      powDifficulty,
		ClockSkew:          time.Minute,
		AttestMode:         s.cfg.RegAttestMode,
		ClientSecrets:      secrets,
		RequireClientProof: requireProof,
	})
	if err != nil {
		return
	}

	ack, err := session.HandleHello(hello)
	if err != nil {
		s.logger.Warn("registration ws hello rejected", "error", err, "remote", clientIP(r))
		return
	}
	s.logger.Info("registration ws hello ok",
		"remote", clientIP(r), "platform", session.Platform(), "build", session.Build(),
		"proof", session.ClientProofOK(), "sig", shortHash(session.ClientSignature()),
		"secrets", len(secrets), "require", requireProof)
	if fp := session.DeviceFingerprint(); fp != "" {
		// 只记前 12 位：足够做同指纹聚合，又不落完整指纹。
		s.logger.Info("registration ws fingerprint",
			"remote", clientIP(r), "platform", session.Platform(), "fp", shortHash(fp),
			"proof", session.ClientProofOK(), "sig", shortHash(session.ClientSignature()))
	}

	// 签名白名单：改包必然重签，证书摘要随之变化，这是唯一无法伪造的改包证据。
	// 未配置白名单时不拦，避免误伤；配置后按 attest_mode 决定只记录还是直接拒绝。
	if allowed, configured := s.clientSignatureAllowed(r.Context(), session.Platform(), session.ClientSignature()); configured {
		if !allowed {
			mode := s.registrationAttestConfig(r.Context()).Mode
			if mode == "enforce" || mode == "high_risk" {
				s.logger.Warn("registration ws signature rejected",
					"remote", clientIP(r), "platform", session.Platform())
				return
			}
			s.logger.Warn("registration ws signature mismatch",
				"remote", clientIP(r), "platform", session.Platform(), "mode", mode)
		}
	}
	if err := conn.WriteText(ack); err != nil {
		return
	}

	authRaw, err := conn.ReadMessage()
	if err != nil {
		return
	}
	if err := session.HandleAuth(authRaw); err != nil {
		s.logger.Warn("registration ws auth rejected", "error", err, "remote", clientIP(r), "debug", session.DebugInfo())
		return
	}
	s.logger.Info("registration ws auth ok",
		"remote", clientIP(r), "device", shortHash(session.DevicePubHash()))

	ctx := r.Context()
	deviceKey := session.DevicePubHash()
	if err := s.ensureRegistrationDeviceWithFingerprint(ctx, deviceKey, session.Platform(), session.DeviceFingerprint()); err != nil {
		s.logger.Warn("registration device upsert failed", "error", err)
	}
	if allowed, code, message := s.applyRegistrationAttestation(ctx, session, deviceKey); !allowed {
		s.writeSecureError(conn, session, code, message)
		return
	}

	powRequired := !session.ClientProofOK()
	if err := conn.WriteJSON(regsecure.Ready{
		Type:        "ready",
		V:           regsecure.Version,
		Trust:       session.Trust(),
		Time:        time.Now().Unix(),
		PowRequired: &powRequired,
	}); err != nil {
		return
	}

	_ = conn.SetReadDeadline(time.Now().Add(30 * time.Second))
	frame, err := conn.ReadMessage()
	if err != nil {
		return
	}
	s.logger.Info("registration ws frame received", "remote", clientIP(r), "bytes", len(frame))
	plain, err := session.OpenFrame(frame)
	if err != nil {
		s.logger.Warn("registration ws frame rejected", "error", err, "remote", clientIP(r))
		return
	}
	var payload wsRegisterPayload
	if err := json.Unmarshal(plain, &payload); err != nil {
		s.logger.Warn("registration ws payload invalid", "error", err, "remote", clientIP(r))
		return
	}
	if strings.TrimSpace(payload.LoginName) != session.Account() {
		s.logger.Warn("registration ws account mismatch", "remote", clientIP(r))
		return
	}
	if strings.TrimSpace(payload.DeviceID) != strings.TrimSpace(session.DeviceID()) ||
		strings.TrimSpace(payload.DevicePlatform) != strings.TrimSpace(session.Platform()) {
		// 防止 hello 里的设备号（已进 attestation challenge）与注册帧里的设备号不一致。
		s.logger.Warn("registration ws device mismatch", "remote", clientIP(r))
		return
	}
	if !regsecure.CheckPoW(session.PowSeed(), payload.PowNonce, session.PowDifficulty()) {
		// 原生核心已完成 client_secret 证明时，PoW 由 secret 替代，避免重复消耗低端机。
		if !session.ClientProofOK() {
			s.writeSecureError(conn, session, "POW_INVALID", "验证失败，请重试")
			return
		}
	}
	stableKey := registrationStableKey(payload.DevicePlatform, payload.DeviceID)
	stableLimit, stableWindow := s.registrationStableDeviceLimit(ctx)
	// 多因子指纹聚合：同一台机器换密钥对反复注册会在这里被计数。
	fpLimit, fpWindow := s.registrationFingerprintLimit(ctx)
	// 没有硬件证明的平台（iOS）额外收紧：设备 1 个 / 24 小时、指纹 3 个 / 24 小时。
	// 持有本地调试证明的网页会话（localhost 预览）不受这条限制，否则本机反复测试会被卡住。
	stableLimit, stableWindow, fpLimit, fpWindow = s.hardenedRegistrationQuotas(
		ctx, session.Platform(), session.ClientProofOK(), stableLimit, stableWindow, fpLimit, fpWindow)
	if allowed, code := s.registrationFingerprintAllowed(ctx, session.DeviceFingerprint(), fpLimit, fpWindow); !allowed {
		s.logger.Warn("registration ws fingerprint limited",
			"remote", clientIP(r), "fp", shortHash(session.DeviceFingerprint()), "limit", fpLimit)
		s.writeSecureError(conn, session, code, "当前设备注册过于频繁，请稍后再试")
		return
	}
	if stableKey != "" {
		if allowed, code := s.registrationStableDeviceAllowed(ctx, stableKey, stableLimit, stableWindow); !allowed {
			s.logger.Warn("registration ws stable limited",
				"remote", clientIP(r), "code", code, "limit", stableLimit, "window", stableWindow.String())
			s.writeSecureError(conn, session, code, "当前设备注册过于频繁，请稍后再试")
			return
		}
	} else {
		// 极少数拿不到稳定设备号的客户端，退回按设备公钥限流，仍然使用同一套窗口/上限。
		if allowed, code := s.registrationDeviceAllowed(ctx, deviceKey, stableLimit, stableWindow); !allowed {
			s.logger.Warn("registration ws device limited",
				"remote", clientIP(r), "code", code, "limit", stableLimit, "window", stableWindow.String())
			s.writeSecureError(conn, session, code, "当前设备注册过于频繁，请稍后再试")
			return
		}
	}

	ip := clientIP(r)
	ipHash := registrationIPHash(ip)
	if strings.TrimSpace(payload.Website) != "" {
		s.registrationGuard.ban(ctx, ipHash, "honeypot", time.Now())
		s.registrationGuard.record(ctx, registrationEvent{IPHash: ipHash, DeviceKey: deviceKey, Result: registrationResultHoneypot})
		s.audit(ctx, nil, "game.registration.honeypot", "third_marketing_info", "",
			map[string]any{"honeypot": "website"}, nil, nil, 0, "注册蜜罐命中，已封禁该 IP", ip)
		s.writeSecureError(conn, session, "REGISTRATION_REJECTED", "请求被拒绝，请稍后重试")
		return
	}
	if s.registrationCaptchaEnabled(ctx) {
		if code := s.checkRegistrationCaptchaOwned(payload.CaptchaID, payload.CaptchaOffset, payload.CaptchaElapsed, payload.CaptchaTrack, captchaOwner(session.DevicePubHash(), session.Account())); code != "" {
			s.writeSecureError(conn, session, code, captchaErrorMessage(code))
			return
		}
	}
	if limit := s.registrationGlobalDailyLimit(ctx); limit > 0 {
		if used, err := s.registrationGuard.countGlobal(ctx, time.Now()); err == nil && used >= limit {
			s.writeSecureError(conn, session, "REGISTRATION_LIMIT_REACHED", "注册异常，请联系管理员")
			return
		}
	}

	outcome := s.createRegistration(ctx, gameRegistrationRequest{
		Nickname:         payload.Nickname,
		LoginName:        payload.LoginName,
		Password:         payload.Password,
		AvatarIndex:      payload.AvatarIndex,
		AntiTheftEnabled: payload.AntiTheft,
		DeviceID:         payload.DeviceID,
		DevicePlatform:   payload.DevicePlatform,
		DeviceVersion:    payload.DeviceVersion,
	}, ip, ipHash, deviceKey, stableKey)

	// Android/iOS/网页调试注册成功时把当前设备公钥绑定到新账号：之后取票只接受同一设备。
	// 绑定失败不把“已注册成功”伪装成失败（账号已在 KBM 落库），只记录供后续取票时按未绑定处理。
	if outcome.Code == "" && accountDeviceBindingPlatform(session.Platform()) {
		if normalized, ok := normalizeLoginTicketAccount(outcomeLoginName(outcome, payload.LoginName)); ok {
			if bound, newlyBound, bindErr := s.ensureAccountDeviceBinding(ctx, session, normalized); bindErr != nil || !bound {
				s.logger.Warn("registration account device binding failed", "account", shortHash(normalized),
					"platform", session.Platform(), "device", shortHash(session.DevicePubHash()), "error", bindErr)
			} else if newlyBound {
				s.logger.Info("registration account device bound", "account", shortHash(normalized),
					"platform", session.Platform(), "device", shortHash(session.DevicePubHash()))
			}
		}
	}

	response := regsecure.ErrorFrame{OK: outcome.Code == "", Data: outcome.Data}
	if outcome.Code != "" {
		response.Error = &regsecure.ErrorPayload{Code: outcome.Code, Message: outcome.Message}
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
}

// writeSecureError 在认证通过后返回业务错误；协议错误仍然静默关闭。
func (s *Server) writeSecureError(conn *realtime.Conn, session *regsecure.ServerSession, code, message string) {
	encoded, err := json.Marshal(regsecure.ErrorFrame{
		OK:    false,
		Error: &regsecure.ErrorPayload{Code: code, Message: message},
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

// outcomeLoginName 优先用注册核心返回的规范化登录名，没有时回退到请求里的 loginName。
func outcomeLoginName(outcome registrationOutcome, fallback string) string {
	if outcome.Data != nil {
		for _, key := range []string{"loginName", "playerWxid", "account"} {
			if value, ok := outcome.Data[key]; ok {
				if text, ok := value.(string); ok && strings.TrimSpace(text) != "" {
					return text
				}
			}
		}
	}
	return fallback
}
