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

// issueLoginTicketCore 校验账号登录密码后签发一次性 KBE 登录票据。
//
// 调用前置条件：pwd-ws 握手认证通过、账号与会话绑定一致、会话已过应用完整性策略。
// trust 取 session.Trust()：2=TEE、3=StrongBox；<2 表示没有通过 Android Key Attestation。
// 除 trust>=2 外，还允许 localhost 调试版（web 会话）持有的 debugProof 通过。
// 调试签发同时要求：platform=web、已通过 pwd-ws 的客户端 proof（构建密钥 HMAC）、
// debugProof 的独立 HMAC 正确；发布构建里两个调试密钥都会被裁剪，无法算出 proof。
// 返回 (ticket, expiresAt, ttlSeconds, code, message)。
func (s *Server) issueLoginTicketCore(ctx context.Context, rawAccount, loginPwd, ip, clientKey string, trust int, platform string, clientProofOK bool, debugNonce, debugProof string) (string, int64, int, int, string) {
	account := strings.TrimSpace(rawAccount)
	if account == "" || strings.TrimSpace(loginPwd) == "" {
		return "", 0, 0, codeBadParameters, "参数格式错误"
	}
	normalized, ok := normalizeLoginTicketAccount(account)
	if !ok {
		return "", 0, 0, codeBadParameters, "参数格式错误"
	}
	// 只有服务端核验通过的证明（trust>=2）才能取票；不采信客户端自报的 platform/version/scene。
	// localhost 调试版（无 Android 硬件证明）可凭调试 proof 取票，发布构建中调试密钥已被裁剪。
	debugIssued := false
	if trust < 2 {
		if strings.ToLower(strings.TrimSpace(platform)) != "web" || !clientProofOK || !s.loginTicketDebugProofOK(normalized, debugNonce, debugProof) {
			s.logger.Warn("issue login ticket rejected: attestation not verified",
				"ip", ip, "platform", platform, "trust", trust,
				"client_proof_ok", clientProofOK,
				"debug_key_configured", strings.TrimSpace(s.cfg.LoginTicketDebugKey) != "",
				"debug_nonce_len", len(strings.TrimSpace(debugNonce)),
				"debug_proof_len", len(strings.TrimSpace(debugProof)))
			return "", 0, 0, codeAppIntegrityRequired, "当前设备环境异常，请使用官方客户端后重试"
		}
		debugIssued = true
		s.logger.Info("issue login ticket accepted via local debug proof",
			"account", shortHash(normalized), "ip", ip, "platform", platform)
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
	var guuid string
	var storedPwd sql.NullString
	err := s.db.QueryRowContext(queryCtx, `SELECT t.player_guuid, t.player_wxpwd
FROM kbedm.third_marketing_info t
WHERE t.player_wxid = ? LIMIT 1`, account).Scan(&guuid, &storedPwd)
	if errors.Is(err, sql.ErrNoRows) {
		s.passwordAccountLimiter.fail(accountKey, now)
		s.passwordIPLimiter.fail(clientFailKey, now)
		return "", 0, 0, codeAccountOrPayPwdWrong, "账号或登录密码错误"
	}
	if err != nil {
		s.logger.Error("issue login ticket lookup failed", "error", err)
		return "", 0, 0, codeBadParameters, "服务暂时不可用，请稍后再试"
	}
	if strings.TrimSpace(guuid) == "" || !storedPwd.Valid || strings.TrimSpace(storedPwd.String) == "" ||
		!strings.EqualFold(md5Hex(loginPwd), strings.TrimSpace(storedPwd.String)) {
		s.passwordAccountLimiter.fail(accountKey, now)
		s.passwordIPLimiter.fail(clientFailKey, now)
		s.logger.Warn("issue login ticket credential mismatch", "account", shortHash(normalized), "ip", ip)
		return "", 0, 0, codeAccountOrPayPwdWrong, "账号或登录密码错误"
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
