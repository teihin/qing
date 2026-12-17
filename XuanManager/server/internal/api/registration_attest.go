package api

import (
	"context"
	"crypto/sha256"
	"database/sql"
	"encoding/hex"
	"errors"
	"strings"

	"xuanmanager/internal/regattest"
	"xuanmanager/internal/regsecure"
)

var (
	// errAttestationRequired 表示服务端配置为强制，但客户端没有提供证明。
	errAttestationRequired = errors.New("registration attestation required")
	// errAttestationUnsupported 表示证明格式/平台暂不支持校验。
	// 当前校验器还是占位；attestationVerifierReady 返回 false，后台无法切到强制。
	errAttestationUnsupported = errors.New("registration attestation verifier not configured")
)

// applyRegistrationAttestation 根据后台配置决定是否校验、是否拦截。
// 返回 allowed=false 时调用方直接回业务错误；allowed=true 时继续注册。
func (s *Server) applyRegistrationAttestation(ctx context.Context, session *regsecure.ServerSession, deviceKey string) (bool, string, string) {
	return s.applySessionAttestation(ctx, session, deviceKey, "registration")
}

// applySessionAttestation 是注册、改密、取客服票据共用的 Android 应用完整性策略。
// 设备证明校验的是：官方包名 + 官方签名证书 + 硬件密钥 + Verified Boot + 本次挑战；
// iOS / Web 不在此策略内（后台 attest_platforms 默认仅 android）。
func (s *Server) applySessionAttestation(ctx context.Context, session *regsecure.ServerSession, deviceKey, action string) (bool, string, string) {
	cfg := s.registrationAttestConfig(ctx)
	if cfg.Mode == "off" || !cfg.applies(session.Platform()) {
		return true, "", ""
	}
	if !attestationRolloutHit(deviceKey, cfg.Rollout) {
		return true, "", ""
	}

	if cfg.Mode == "observe" {
		if strings.TrimSpace(session.Attestation()) == "" {
			// 客户端还没接 attestation 时，观察模式只静默放行，不刷日志。
			return true, "", ""
		}
		if trust, err := s.verifyRegistrationAttestation(ctx, session.Platform(), deviceKey, session.Attestation(), session.Challenge(), session.DeviceID()); err != nil {
			// 只记长度和头部片段：够判断是空、被截断还是格式错，又不落完整证书链。
			s.logger.Warn("attestation observe failed",
				"action", action, "error", err, "platform", session.Platform(),
				"attest_len", len(strings.TrimSpace(session.Attestation())))
		} else {
			session.SetTrust(trust)
		}
		return true, "", ""
	}

	// 校验器未就绪时绝不强制拦截，避免把全服注册关掉。
	if !cfg.VerifierReady {
		s.logger.Warn("attestation enforce skipped: verifier not ready", "action", action, "platform", session.Platform())
		return true, "", ""
	}
	if cfg.Mode == "high_risk" && !s.registrationDeviceIsNew(ctx, deviceKey) {
		return true, "", ""
	}

	trust, err := s.verifyRegistrationAttestation(ctx, session.Platform(), deviceKey, session.Attestation(), session.Challenge(), session.DeviceID())
	if err == nil && trust > 0 {
		session.SetTrust(trust)
		return true, "", ""
	}
	// 只记录错误类型与长度，不落证书链/设备公钥，避免把敏感运行材料写进日志。
	s.logger.Warn("attestation verify failed",
		"action", action, "error", err, "platform", session.Platform(),
		"device", shortHash(deviceKey), "attest_len", len(strings.TrimSpace(session.Attestation())),
		"fallback", cfg.Fallback)
	if cfg.Fallback == "reject" {
		return false, "ATTEST_REQUIRED", "当前设备环境异常，请使用官方客户端后重试"
	}
	s.markRegistrationDeviceRestricted(ctx, deviceKey)
	return true, "", ""
}

// attestationRolloutHit 用设备哈希做稳定灰度：同一个设备每次都落在同一侧。
func attestationRolloutHit(deviceKey string, rollout int) bool {
	if rollout >= 100 {
		return true
	}
	if rollout <= 0 {
		return false
	}
	sum := sha256.Sum256([]byte("attest-rollout:" + deviceKey))
	return int(sum[0])%100 < rollout
}

func (s *Server) registrationDeviceIsNew(ctx context.Context, deviceKey string) bool {
	if s.db == nil {
		return true
	}
	var count int
	err := s.db.QueryRowContext(ctx,
		`SELECT reg_count FROM mgr_registration_device WHERE pubkey_hash = ? LIMIT 1`, deviceKey).Scan(&count)
	if err == sql.ErrNoRows {
		return true
	}
	if err != nil {
		return false
	}
	return count == 0
}

func (s *Server) markRegistrationDeviceRestricted(ctx context.Context, deviceKey string) {
	if s.db == nil || deviceKey == "" {
		return
	}
	if _, err := s.db.ExecContext(ctx,
		`UPDATE mgr_registration_device SET restricted = 1 WHERE pubkey_hash = ?`, deviceKey); err != nil {
		s.logger.Warn("mark registration device restricted failed", "error", err)
	}
}

// verifyRegistrationAttestation 是 attestation 校验入口。
//
// 接入顺序（下一步）：
//  1. Android：解析 leaf 证书扩展 1.3.6.1.4.1.11129.2.1.17，校验 Google 根、
//     attestationChallenge、securityLevel、verifiedBootState、
//     attestationApplicationId（包名 + 签名摘要）。
//  2. iOS：校验 App Attest receipt（CBOR/COSE + Apple 公钥），
//     绑定 clientDataHash 与 rpId。
//
// 返回值 trust：0=未验证，1=软件密钥，2=硬件密钥，3=硬件+平台证明。
func (s *Server) verifyRegistrationAttestation(ctx context.Context, platform, deviceKey, attest, challenge, deviceID string) (int, error) {
	attest = strings.TrimSpace(attest)
	if attest == "" {
		return 0, errAttestationRequired
	}
	if !strings.EqualFold(platform, "android") {
		return 0, errAttestationUnsupported
	}
	verifier := s.androidVerifier(ctx)
	if verifier == nil {
		return 0, errAttestationUnsupported
	}
	challengeBytes, err := hex.DecodeString(challenge)
	if err != nil {
		return 0, errAttestationUnsupported
	}
	return verifier.Verify(attest, challengeBytes)
}

// androidAttestCredentials 读取后台配置的包名/签名摘要，环境变量仅作兜底。
func (s *Server) androidAttestCredentials(ctx context.Context) (string, string) {
	packages := strings.TrimSpace(s.platformSetting(ctx, settingAndroidPackageNames))
	signatures := strings.TrimSpace(s.platformSetting(ctx, settingAndroidSignatureSHA256))
	if packages == "" {
		packages = strings.TrimSpace(s.cfg.RegAndroidPackage)
	}
	if signatures == "" {
		signatures = strings.TrimSpace(s.cfg.RegAndroidSignatureSHA256)
	}
	return packages, signatures
}

// androidStoredCredentials 只读后台保存的值，用于判断“是否已经正式配置并验证”。
func (s *Server) androidStoredCredentials(ctx context.Context) (string, string) {
	return strings.TrimSpace(s.platformSetting(ctx, settingAndroidPackageNames)),
		strings.TrimSpace(s.platformSetting(ctx, settingAndroidSignatureSHA256))
}

// androidVerifier 按当前包名/签名摘要缓存校验器；后台改完下一次请求自动重建。
func (s *Server) androidVerifier(ctx context.Context) *regattest.AndroidVerifier {
	packages, signatures := s.androidAttestCredentials(ctx)
	key := packages + "|" + signatures
	s.androidAttestMu.Lock()
	defer s.androidAttestMu.Unlock()
	if key == s.androidAttestKey {
		return s.androidAttest
	}
	verifier, err := regattest.NewAndroidVerifier(packages, signatures)
	if err != nil {
		s.androidAttest = nil
		s.androidAttestKey = key
		return nil
	}
	s.androidAttest = verifier
	s.androidAttestKey = key
	return verifier
}

// registrationClientSecrets 读取原生构建密钥：后台配置优先，环境变量兜底。
// 返回 (secrets, requireProof)。没有配置任何 secret 时不强制，避免把新包全部挡掉。
func (s *Server) registrationClientSecrets(ctx context.Context) ([][]byte, bool) {
	raw := strings.TrimSpace(s.platformSetting(ctx, settingRegistrationClientSecrets))
	if raw == "" {
		raw = strings.TrimSpace(s.cfg.RegClientSecrets)
	}
	if raw == "" {
		return nil, false
	}
	secrets := make([][]byte, 0, 4)
	for _, item := range strings.Split(raw, ",") {
		item = strings.TrimSpace(item)
		if len(item) != 64 {
			continue
		}
		value, err := hex.DecodeString(item)
		if err != nil {
			continue
		}
		secrets = append(secrets, value)
	}
	if len(secrets) == 0 {
		return nil, false
	}
	mode := strings.ToLower(strings.TrimSpace(s.platformSetting(ctx, settingRegistrationAttestMode)))
	// 只有强制模式才拦；观察/关闭模式只记录。
	require := mode == "enforce" || mode == "high_risk"
	return secrets, require
}

// clientSignatureAllowed 用后台配置的签名白名单校验「改包重签」。
// 第二个返回值表示是否配置了白名单：没配置就不拦，避免把线上注册全关掉。
func (s *Server) clientSignatureAllowed(ctx context.Context, platform, signature string) (bool, bool) {
	if !strings.EqualFold(strings.TrimSpace(platform), "android") {
		return true, false
	}
	_, signatures := s.androidAttestCredentials(ctx)
	signatures = strings.TrimSpace(signatures)
	if signatures == "" {
		return true, false
	}
	signature = strings.TrimSpace(signature)
	if signature == "" {
		return false, true
	}
	for _, item := range strings.Split(signatures, ",") {
		if strings.EqualFold(strings.TrimSpace(item), signature) {
			return true, true
		}
	}
	return false, true
}
