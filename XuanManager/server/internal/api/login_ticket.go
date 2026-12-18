package api

import (
	"context"
	"crypto/hmac"
	"crypto/rand"
	"crypto/sha256"
	"database/sql"
	"encoding/base64"
	"encoding/hex"
	"errors"
	"log/slog"
	"regexp"
	"strings"
	"time"

	"xuanmanager/internal/regsecure"
)

// KBE 登录票据（lt1.*）——由 XuanManager 在 pwd-ws 加密帧的 issueLoginTicket 动作里签发。
//
// 契约见 服务器文档整理/KBE登录票据改造方案-方案B异步主库校验.md：
//   - 票据 = "lt1." + base64url(32 字节安全随机数，无 padding)，总长 47；
//   - 表 mgr_login_ticket 只存 SHA-256(ticket) 的小写 hex，不存明文；
//   - issued_at / expires_at 以 MySQL 主库 UNIX_TIMESTAMP() 为准（TTL 默认 120 秒）；
//   - 绑定账号 = 去首尾空白后的 ASCII 登录名统一小写；
//   - 一次性消费由 KBE interfaces 用主库条件 UPDATE 完成（status 0→1）；
//   - XuanManager 负责建表、签发、吊销（status=2）和定期清理过期行。
const (
	loginTicketPrefix            = "lt1."
	loginTicketRandomBytes       = 32
	defaultLoginTicketTTLSeconds = 120
)

var (
	loginTicketFormatPattern     = regexp.MustCompile(`^lt1\.[A-Za-z0-9_-]{43}$`)
	loginTicketHashPattern       = regexp.MustCompile(`^[0-9a-f]{64}$`)
	loginTicketDebugNoncePattern = regexp.MustCompile(`^[0-9a-f]{16,64}$`)
	// KBE 普通账号为 ^[A-Za-z0-9]{6,16}$；这里放宽到可打印 ASCII 的登录名（下划线、点、连字符），
	// 以覆盖 legacy_boss 等受控特殊账号。签发只做形态校验，不构成免票白名单。
	loginTicketAccountPattern = regexp.MustCompile(`^[A-Za-z0-9_.-]{1,64}$`)
)

// normalizeLoginTicketAccount 把登录名规范化为票据表里存的值：去首尾空白 + 小写。
// 非 ASCII / 含空白、引号、反斜杠、控制字符的登录名一律拒绝（第二个返回值为 false）。
func normalizeLoginTicketAccount(raw string) (string, bool) {
	account := strings.ToLower(strings.TrimSpace(raw))
	if account == "" || !loginTicketAccountPattern.MatchString(account) {
		return "", false
	}
	return account, true
}

// generateLoginTicket 生成 "lt1." + base64url(32 字节随机数)。
func generateLoginTicket() (string, error) {
	buf := make([]byte, loginTicketRandomBytes)
	if _, err := rand.Read(buf); err != nil {
		return "", err
	}
	ticket := loginTicketPrefix + base64.RawURLEncoding.EncodeToString(buf)
	if !loginTicketFormatPattern.MatchString(ticket) {
		return "", errors.New("login ticket format invalid")
	}
	return ticket, nil
}

// hashLoginTicket 计算票据的 SHA-256 小写十六进制摘要（64 位），只允许合法格式的票据。
func hashLoginTicket(ticket string) (string, error) {
	if !loginTicketFormatPattern.MatchString(ticket) {
		return "", errors.New("login ticket format invalid")
	}
	sum := sha256.Sum256([]byte(ticket))
	digest := hex.EncodeToString(sum[:])
	if !loginTicketHashPattern.MatchString(digest) {
		return "", errors.New("login ticket hash invalid")
	}
	return digest, nil
}

// loginTicketTTLSeconds 取签发 TTL（秒），非法或未配置时回落到默认 120 秒。
func (s *Server) loginTicketTTLSeconds() int {
	ttl := defaultLoginTicketTTLSeconds
	if s != nil && s.cfg.LoginTicketTTLSeconds >= 30 && s.cfg.LoginTicketTTLSeconds <= 600 {
		ttl = s.cfg.LoginTicketTTLSeconds
	}
	return ttl
}

// computeLoginTicketDebugProof 计算 localhost 调试签发票据用的 HMAC-SHA256（hex）。
// 原文：xuan-login-ticket-debug-v1|<规范化账号>|<客户端随机 nonce>。
func computeLoginTicketDebugProof(key []byte, normalizedAccount, nonce string) string {
	mac := hmac.New(sha256.New, key)
	mac.Write([]byte("xuan-login-ticket-debug-v1|" + normalizedAccount + "|" + nonce))
	return hex.EncodeToString(mac.Sum(nil))
}

// loginTicketDebugProofOK 校验 localhost 调试证明：只有在服务端配置了
// XUAN_LOGIN_TICKET_DEBUG_KEY 且客户端持有同一调试密钥（本地调试构建才带，发布构建已裁剪）
// 时返回 true。普通用户/改包客户端拿不到该密钥。
func (s *Server) loginTicketDebugProofOK(normalizedAccount, rawNonce, rawProof string) bool {
	keyHex := strings.TrimSpace(s.cfg.LoginTicketDebugKey)
	if len(keyHex) != 64 {
		return false
	}
	key, err := hex.DecodeString(keyHex)
	if err != nil || len(key) != 32 {
		return false
	}
	nonce := strings.ToLower(strings.TrimSpace(rawNonce))
	proof := strings.ToLower(strings.TrimSpace(rawProof))
	if !loginTicketDebugNoncePattern.MatchString(nonce) || len(proof) != 64 {
		return false
	}
	given, err := hex.DecodeString(proof)
	if err != nil {
		return false
	}
	expected, _ := hex.DecodeString(computeLoginTicketDebugProof(key, normalizedAccount, nonce))
	return len(expected) == 32 && hmac.Equal(given, expected)
}

// loginTicketIntegrityMode 判定取票前的会话完整性模式：
//   - attested：无会话对象的旧调用路径且 trust>=2（Android Key Attestation）；
//   - native_device_bound：Android/iOS 原生设备公钥与本账号绑定一致（密码校验后才允许首次绑定）；
//   - web_debug_bound：网页调试浏览器设备公钥与本账号绑定一致；
//   - local_debug：localhost web 调试双证明；
//   - rejected：其余全部拒绝。
func (s *Server) loginTicketIntegrityMode(platform string, trust int, clientProofOK bool, normalized, debugNonce, debugProof string) string {
	return s.loginTicketIntegrityModeWithDevice(platform, trust, clientProofOK, false, normalized, debugNonce, debugProof)
}

func (s *Server) loginTicketIntegrityModeWithDevice(platform string, trust int, clientProofOK bool, nativeDeviceOK bool, normalized, debugNonce, debugProof string) string {
	if trust >= 2 && !nativeDeviceOK {
		return "attested"
	}
	if accountDeviceBindingPlatform(platform) && nativeDeviceOK {
		if strings.EqualFold(strings.TrimSpace(platform), "web") {
			return "web_debug_bound"
		}
		return "native_device_bound"
	}
	normalizedPlatform := strings.ToLower(strings.TrimSpace(platform))
	if normalizedPlatform == "web" && clientProofOK && s.loginTicketDebugProofOK(normalized, debugNonce, debugProof) {
		return "local_debug"
	}
	return "rejected"
}

// issueLoginTicketCore 校验账号登录密码后签发一次性 KBE 登录票据。
//
// 调用前置条件：安全通道握手认证通过、账号与会话绑定一致、会话已过应用完整性策略。
// trust 取 session.Trust()：2=TEE、3=StrongBox；<2 表示没有通过 Android Key Attestation。
// 允许签发的三种情况：
//  1. Android/iOS 原生设备公钥通过安全通道 device_sig 验签，且与本账号的账号—设备绑定一致；
//     Android 还必须先通过 Key Attestation（trust>=2）；
//  2. 网页调试（web 会话）使用浏览器本地持久随机 P-256 设备密钥，签名通过后同样走账号—设备绑定；
//     不再依赖静态构建密钥/debugProof；
//  3. 旧的无会话对象内部调用仅在 trust>=2 时保留兼容（正式取票不经过该分支）。
//
// 返回 (ticket, expiresAt, ttlSeconds, code, message)。
func (s *Server) issueLoginTicketCore(ctx context.Context, rawAccount, loginPwd, ip, clientKey string, trust int, platform string, clientProofOK bool, debugNonce, debugProof string) (string, int64, int, int, string) {
	return s.issueLoginTicketCoreInternal(ctx, rawAccount, loginPwd, ip, clientKey, trust, platform, clientProofOK, nil, debugNonce, debugProof)
}

// issueLoginTicketCoreWithDeviceBinding 供 login-ticket-ws / pwd-ws 使用：Android/iOS/网页调试都必须经过
// 账号密码校验后，再校验/首次登记账号—设备公钥绑定；Android 还必须先通过 Key Attestation（trust>=2）。
func (s *Server) issueLoginTicketCoreWithDeviceBinding(ctx context.Context, rawAccount, loginPwd, ip string, session *regsecure.ServerSession, debugNonce, debugProof string) (string, int64, int, int, string) {
	if session == nil {
		return "", 0, 0, codeAppIntegrityRequired, "当前设备环境异常，请使用官方客户端后重试"
	}
	return s.issueLoginTicketCoreInternal(ctx, rawAccount, loginPwd, ip, session.DevicePubHash(),
		session.Trust(), session.Platform(), session.ClientProofOK(), session, debugNonce, debugProof)
}

func (s *Server) issueLoginTicketCoreInternal(ctx context.Context, rawAccount, loginPwd, ip, clientKey string, trust int, platform string, clientProofOK bool, deviceSession *regsecure.ServerSession, debugNonce, debugProof string) (string, int64, int, int, string) {
	account := strings.TrimSpace(rawAccount)
	if account == "" || strings.TrimSpace(loginPwd) == "" {
		return "", 0, 0, codeBadParameters, "参数格式错误"
	}
	normalized, ok := normalizeLoginTicketAccount(account)
	if !ok {
		return "", 0, 0, codeBadParameters, "参数格式错误"
	}
	// 不采信客户端自报的 platform/version/scene：Android/iOS/网页调试设备都必须在密码校验后
	// 校验账号—设备公钥绑定；Android 还必须先通过 Key Attestation（trust>=2）。
	// 网页调试只依赖浏览器本地持久随机设备密钥，和设备 ID 类似，不再要求静态 proof/debugProof。
	debugIssued := false
	normalizedPlatform := strings.ToLower(strings.TrimSpace(platform))
	bindEligible := deviceBindingEligible(deviceSession, trust)
	// 兜底策略为 restricted 时，拿不到 Key Attestation 的安卓设备（荣耀等无 GMS 认证机型）
	// 也允许走「设备公钥绑定」路径：仍需登录密码 + 设备私钥签名 + 公钥绑定一致 + 签名白名单，
	// 只豁免硬件证明这一项。否则后台把证明失败改成放行也登不进来（历史上被这里的第二道判断卡住）。
	if !bindEligible && deviceSession != nil && s.attestFallbackPermitsUnattestedBinding(ctx, normalizedPlatform) {
		bindEligible = true
	}
	nativeDeviceOK := false
	var integrityMode string
	if bindEligible {
		integrityMode = "native_device_bound_pending"
	} else {
		integrityMode = s.loginTicketIntegrityModeWithDevice(platform, trust, clientProofOK, nativeDeviceOK, normalized, debugNonce, debugProof)
	}
	switch integrityMode {
	case "attested":
		// 无会话对象的旧调用路径（仅兼容测试/旧内部调用）；正式取票都走 pending 后的绑定校验。
		if deviceSession != nil {
			return "", 0, 0, codeAppIntegrityRequired, "当前设备环境异常，请使用官方客户端后重试"
		}
	case "native_device_bound_pending":
		// 密码校验通过后再绑定/比对设备，避免未通过密码的人抢绑账号。
	case "local_debug":
		// 兼容旧调试调用路径；正式网页调试会话走上面的设备公钥绑定，不依赖 debugProof。
		debugIssued = true
		s.logger.Info("issue login ticket accepted via local debug proof",
			"account", shortHash(normalized), "ip", ip, "platform", platform)
	default:
		s.logger.Warn("issue login ticket rejected: attestation not verified",
			"ip", ip, "platform", platform, "trust", trust,
			"client_proof_ok", clientProofOK,
			"debug_key_configured", strings.TrimSpace(s.cfg.LoginTicketDebugKey) != "",
			"debug_nonce_len", len(strings.TrimSpace(debugNonce)),
			"debug_proof_len", len(strings.TrimSpace(debugProof)))
		return "", 0, 0, codeAppIntegrityRequired, "当前设备环境异常，请使用官方客户端后重试"
	}

	now := time.Now()
	accountKey := "loginticket-account:" + normalized
	clientFailKey := "loginticket-client:" + strings.TrimSpace(clientKey)
	if strings.TrimSpace(clientKey) == "" {
		clientFailKey = "loginticket-client:account:" + normalized
	}
	if s.passwordAccountLimiter.blocked(accountKey, now) || s.passwordIPLimiter.blocked(clientFailKey, now) {
		return "", 0, 0, codeRateLimited, "请求过于频繁，请稍后再试"
	}

	queryCtx, cancel := context.WithTimeout(ctx, 5*time.Second)
	defer cancel()
	// KBE 原有密码查询仍使用原登录名（这里用去首尾空白后的原始账号，不做小写化）。
	var storedPwd sql.NullString
	// 首次登录前 third_marketing_info.player_guuid 还是空的（要等 KBE 创建角色才回写），
	// 取票是 KBE 创建角色的前置步骤，不能把 player_guuid 非空当作密码校验条件，否则新账号
	// 正确密码也会被当作“账号或登录密码错误”，永远拿不到首张票据。
	err := s.db.QueryRowContext(queryCtx, `SELECT t.player_wxpwd
FROM kbedm.third_marketing_info t
WHERE t.player_wxid = ? LIMIT 1`, account).Scan(&storedPwd)
	if errors.Is(err, sql.ErrNoRows) {
		s.passwordAccountLimiter.fail(accountKey, now)
		s.passwordIPLimiter.fail(clientFailKey, now)
		return "", 0, 0, codeAccountOrPayPwdWrong, "账号或登录密码错误"
	}
	if err != nil {
		s.logger.Error("issue login ticket lookup failed", "error", err)
		return "", 0, 0, codeBadParameters, "服务暂时不可用，请稍后再试"
	}
	if !storedPwd.Valid || strings.TrimSpace(storedPwd.String) == "" ||
		!strings.EqualFold(md5Hex(loginPwd), strings.TrimSpace(storedPwd.String)) {
		s.passwordAccountLimiter.fail(accountKey, now)
		s.passwordIPLimiter.fail(clientFailKey, now)
		s.logger.Warn("issue login ticket credential mismatch", "account", normalized, "ip", ip, "platform", platform)
		return "", 0, 0, codeAccountOrPayPwdWrong, "账号或登录密码错误"
	}

	if bindEligible {
		ok, newlyBound, bindErr := s.ensureAccountDeviceBinding(queryCtx, deviceSession, normalized)
		if bindErr != nil {
			s.logger.Warn("issue login ticket rejected: account device binding mismatch",
				"account", normalized, "ip", ip, "platform", platform,
				"device", shortHash(clientKey), "error", bindErr)
			return "", 0, 0, codeAppIntegrityRequired, "当前设备环境异常，请使用官方客户端后重试"
		}
		if !ok {
			s.logger.Warn("issue login ticket rejected: account bound by another device",
				"account", shortHash(normalized), "ip", ip, "platform", platform,
				"device", shortHash(clientKey))
			return "", 0, 0, codeAppIntegrityRequired, "设备已被其他设备绑定，请先解绑！"
		}
		if normalizedPlatform == "web" {
			debugIssued = true
		}
		s.logger.Info("issue login ticket accepted via account device binding",
			"account", shortHash(normalized), "ip", ip, "platform", platform,
			"device", shortHash(clientKey), "newly_bound", newlyBound)
	}

	ticket, err := generateLoginTicket()
	if err != nil {
		s.logger.Error("generate login ticket failed", "error", err)
		return "", 0, 0, codeBadParameters, "登录票据签发失败"
	}
	digest, err := hashLoginTicket(ticket)
	if err != nil {
		s.logger.Error("hash login ticket failed", "error", err)
		return "", 0, 0, codeBadParameters, "登录票据签发失败"
	}
	ttlSeconds := s.loginTicketTTLSeconds()
	trustLevel := trust
	if trustLevel > 127 {
		trustLevel = 127
	}
	deviceHash := strings.TrimSpace(clientKey)
	if len(deviceHash) > 64 {
		deviceHash = deviceHash[:64]
	}
	// 时间一律由 MySQL 主库给出：UNIX_TIMESTAMP()，不用应用机时钟。
	if _, err := s.db.ExecContext(queryCtx, `INSERT INTO mgr_login_ticket
(ticket_hash, account, platform, attest_trust, device_key_hash, issued_at, expires_at, used_at, used_by, status)
VALUES (?, ?, ?, ?, ?, UNIX_TIMESTAMP(), UNIX_TIMESTAMP() + ?, NULL, NULL, 0)`,
		digest, normalized, platform, trustLevel, deviceHash, ttlSeconds); err != nil {
		s.logger.Error("issue login ticket insert failed", "error", err)
		return "", 0, 0, codeBadParameters, "登录票据签发失败"
	}
	var issuedAt, expiresAt int64
	if err := s.db.QueryRowContext(queryCtx, `SELECT issued_at, expires_at FROM mgr_login_ticket WHERE ticket_hash = ? LIMIT 1`, digest).
		Scan(&issuedAt, &expiresAt); err != nil {
		s.logger.Error("issue login ticket readback failed", "error", err)
		return "", 0, 0, codeBadParameters, "登录票据签发失败"
	}

	s.passwordAccountLimiter.succeed(accountKey)
	s.passwordIPLimiter.succeed(clientFailKey)
	// 日志只记哈希前缀，绝不打完整票据/密码。
	s.logger.Info("login ticket issued",
		"account", shortHash(normalized), "hash", digest[:8], "platform", platform,
		"trust", trustLevel, "debug", debugIssued, "issued_at", issuedAt, "expires_at", expiresAt)
	return ticket, expiresAt, ttlSeconds, codePasswordOK, ""
}

// RunLoginTicketJanitor 定期清理已过期超过 1 小时的票据行（启动时先跑一次）。
// 已消费/吊销但未过期的行保留到过期后再清，方便排查重放与审计。
func RunLoginTicketJanitor(ctx context.Context, db *sql.DB, logger *slog.Logger) {
	run := func() {
		cleanupCtx, cancel := context.WithTimeout(ctx, time.Minute)
		defer cancel()
		if _, err := db.ExecContext(cleanupCtx,
			`DELETE FROM mgr_login_ticket WHERE expires_at < UNIX_TIMESTAMP() - 3600`); err != nil {
			logger.Warn("login ticket cleanup failed", "error", err)
		}
	}
	run()
	ticker := time.NewTicker(10 * time.Minute)
	defer ticker.Stop()
	for {
		select {
		case <-ctx.Done():
			return
		case <-ticker.C:
			run()
		}
	}
}

// attestFallbackPermitsUnattestedBinding 判断当前策略是否允许「没有设备证明」的安卓会话
// 走账号—设备公钥绑定。只有后台把证明失败兜底设为 restricted（放行但受限）时才成立，
// 且只对安卓生效；iOS 走收据、web 走调试 proof，各自有独立判定。
func (s *Server) attestFallbackPermitsUnattestedBinding(ctx context.Context, platform string) bool {
	if !strings.EqualFold(strings.TrimSpace(platform), "android") {
		return false
	}
	cfg := s.registrationAttestConfig(ctx)
	return cfg.Mode != "off" && cfg.Fallback == "restricted"
}
