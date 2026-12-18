package api

import (
	"context"
	"crypto/sha256"
	"database/sql"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"strconv"
	"strings"
	"time"

	"xuanmanager/internal/regattest"
	"xuanmanager/internal/regsecure"
)

// codeClientEnvironmentRejected 是「会话没能通过环境校验」的统一拒绝码。
// 不再用 ATTEST_REQUIRED 这类名字直接告诉调用方我们用的是哪种证明策略。
const codeClientEnvironmentRejected = "ENV_REJECTED"

var (
	// ErrReceiptBinding 表示这份 App Store 收据已经绑定到别的设备。
	ErrReceiptBinding = errors.New("ios receipt already bound to another device")
	// errAttestationRequired 表示服务端配置为强制，但客户端没有提供证明。
	errAttestationRequired = errors.New("registration attestation required")
	// errAttestationUnsupported 表示证明格式/平台暂不支持校验。
	// 当前校验器还是占位；attestationVerifierReady 返回 false，后台无法切到强制。
	errAttestationUnsupported = errors.New("registration attestation verifier not configured")
)

// applyRegistrationAttestation 根据后台配置决定是否校验、是否拦截。
// 返回 allowed=false 时调用方直接回业务错误；allowed=true 时继续注册。
func (s *Server) applyRegistrationAttestation(ctx context.Context, session *regsecure.ServerSession, deviceKey string) (bool, string, string) {
	if session == nil {
		return false, codeClientEnvironmentRejected, "当前设备环境异常，请使用官方客户端后重试"
	}
	cfg := s.registrationAttestConfig(ctx)
	// iOS 单独处理：只认 App Store / TestFlight 收据（拿不到就对设备无要求地放行）。
	// 无论 ios 有没有登记在 attest_platforms 里，都先尝试验收据：
	//   验过 → 正常注册（不标受限）；没验过/没配置 → 按硬化的现状放行并标受限。
	// 这样「有收据就走，没有就绕过」，不会因为收据缺失挡住真实用户。
	if strings.EqualFold(strings.TrimSpace(session.Platform()), "ios") && cfg.Mode != "off" {
		if trust, err := s.verifyIOSRegistrationProof(ctx, deviceKey, session.Attestation(), session.Challenge()); err == nil {
			if s.logger != nil {
				s.logger.Info("registration accepted via ios receipt", "device", shortHash(deviceKey), "trust", trust)
			}
			return true, "", ""
		} else {
			if s.logger != nil {
				s.logger.Info("ios receipt unavailable", "device", shortHash(deviceKey), "error", err,
					"enforced", s.iosReceiptEnforced(ctx))
			}
			if s.iosReceiptEnforced(ctx) {
				return false, codeClientEnvironmentRejected, "当前设备环境异常，请使用官方客户端后重试"
			}
		}
		s.markRegistrationDeviceRestricted(ctx, deviceKey)
		return true, "", ""
	}
	// 强制模式只允许登记在 attest_platforms 内、且具备证明能力的平台注册。
	// 未列入的 ios/web 不能因为“不需要校验”绕过，否则攻击者自报平台即可批量注册。
	// 观察/关闭模式保留记录与灰度能力；只拦高风险模式仍只针对新设备。
	forceProof := cfg.VerifierReady &&
		(cfg.Mode == "enforce" || (cfg.Mode == "high_risk" && s.registrationDeviceIsNew(ctx, deviceKey)))
	if forceProof && !cfg.applies(session.Platform()) && attestationRolloutHit(deviceKey, cfg.Rollout) {
		// 网页端没有硬件证明，但本地调试（localhost 预览）会用内置调试密钥做一次性证明；
		// 证明由服务端 registration.client_secrets 校验过（session.ClientProofOK），
		// 只有持有该密钥的开发构建才算通过。公网伪造客户端拿不到密钥，仍然被拒。
		if strings.EqualFold(strings.TrimSpace(session.Platform()), "web") && session.ClientProofOK() {
			if s.logger != nil {
				s.logger.Info("registration accepted via local debug proof",
					"platform", session.Platform(), "device", shortHash(deviceKey))
			}
			return true, "", ""
		}
		// harden：这类平台（iOS）拿不到任何可验证的硬件证明，做不到"证明客户端是真的"。
		// 与其把用户挡在门外，不如放行并把成本与权限压到最低：
		// 更高的 PoW 难度（registrationPowDifficulty）+ 更严的设备配额 + 账号标记受限。
		if cfg.Fallback == "harden" {
			if s.logger != nil {
				s.logger.Info("registration hardened without device proof",
					"platform", session.Platform(), "device", shortHash(deviceKey), "mode", cfg.Mode)
			}
			s.markRegistrationDeviceRestricted(ctx, deviceKey)
			return true, "", ""
		}
		if s.logger != nil {
			s.logger.Warn("registration attestation platform rejected",
				"platform", session.Platform(), "device", shortHash(deviceKey),
				"mode", cfg.Mode, "fallback", cfg.Fallback)
		}
		if cfg.Fallback == "reject" {
			return false, codeClientEnvironmentRejected, "当前设备环境异常，请使用官方客户端后重试"
		}
		// 配了「允许但受限」时保留注册，但标出未通过设备证明，不能当正常设备放行。
		s.markRegistrationDeviceRestricted(ctx, deviceKey)
		return true, "", ""
	}
	return s.applySessionAttestation(ctx, session, deviceKey, "registration")
}

// registrationPowDifficulty 返回该平台注册要解的 PoW 难度。
// 已列入 attest_platforms 的平台（当前是 Android）有硬件证明，用常规难度；
// 其余平台（iOS/网页）服务端拿不到硬件证据，改用更高的固定难度抬高单账号成本。
func (s *Server) registrationPowDifficulty(ctx context.Context, platform string) int {
	base := s.cfg.RegPowDifficulty
	if base <= 0 {
		base = 16
	}
	if base > 28 {
		base = 28
	}
	if !s.registrationAttestConfig(ctx).applies(platform) {
		harder := s.cfg.RegUnattestedPowDifficulty
		// 客户端是同步 JS 求解，太高会直接冻住界面：上限压到 18 位（约 26 万次哈希）。
		if harder > 18 {
			harder = 18
		}
		if harder > base {
			return harder
		}
	}
	return base
}

// applySessionAttestation 是注册、改密、取客服票据共用的 Android 应用完整性策略。
// 设备证明校验的是：官方包名 + 官方签名证书 + 硬件密钥 + Verified Boot + 本次挑战；
// iOS / Web 不在此策略内（后台 attest_platforms 默认仅 android）。
func (s *Server) applySessionAttestation(ctx context.Context, session *regsecure.ServerSession, deviceKey, action string) (bool, string, string) {
	// 强制认证打开时，iOS 的所有安全通道（取票、改密、客服票据）都要先过收据。
	if session != nil && strings.EqualFold(strings.TrimSpace(session.Platform()), "ios") && s.iosReceiptEnforcedForLogin(ctx) {
		trust, err := s.verifyIOSRegistrationProof(ctx, deviceKey, session.Attestation(), session.Challenge())
		if err != nil {
			if s.logger != nil {
				s.logger.Warn("ios receipt enforced rejection", "action", action,
					"device", shortHash(deviceKey), "att_len", len(strings.TrimSpace(session.Attestation())), "error", err)
			}
			return false, codeClientEnvironmentRejected, "当前设备环境异常，请使用官方客户端后重试"
		}
		session.SetTrust(trust)
		return true, "", ""
	}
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
	// harden 只用来放行「本来就无法证明」的平台（iOS/网页）；对已列入 attest_platforms
	// 的平台（Android）证明失败仍按拒绝处理，否则改一处配置就把安卓的硬证明放开了。
	if cfg.Fallback == "reject" || cfg.Fallback == "harden" {
		return false, codeClientEnvironmentRejected, "当前设备环境异常，请使用官方客户端后重试"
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
		if strings.EqualFold(platform, "ios") {
			return s.verifyIOSRegistrationProof(ctx, deviceKey, attest, challenge)
		}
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
	requireTrustedChain := !strings.EqualFold(strings.TrimSpace(s.platformSetting(ctx, settingAndroidRequireTrustedChain)), "false")
	minTrust := s.androidMinTrust(ctx)
	// 策略也纳入缓存键：后台改完立刻重建校验器。
	key := packages + "|" + signatures + "|" + strconv.FormatBool(requireTrustedChain) + "|" + strconv.Itoa(minTrust)
	s.androidAttestMu.Lock()
	defer s.androidAttestMu.Unlock()
	if key == s.androidAttestKey {
		return s.androidAttest
	}
	verifier, err := regattest.NewAndroidVerifierWithPolicy(packages, signatures, requireTrustedChain, minTrust)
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

// hardenedRegistrationQuotas 按后台配置给「没有硬件证明」的平台收紧配额。
// 后台留空或 0 表示不收紧（开服期默认），只有运营确认存在批量注册时才填值；
// 生效时取配置值与后台硬化值的较小者、窗口的较大者。
func (s *Server) hardenedRegistrationQuotas(ctx context.Context, platform string, exempt bool,
	stableLimit int, stableWindow time.Duration, fpLimit int, fpWindow time.Duration) (int, time.Duration, int, time.Duration) {
	if exempt || s.registrationAttestConfig(ctx).applies(platform) {
		return stableLimit, stableWindow, fpLimit, fpWindow
	}
	if hardened := s.platformSettingInt(ctx, settingRegistrationHardenedDeviceLimit, 0); hardened > 0 {
		if stableLimit <= 0 || hardened < stableLimit {
			stableLimit = hardened
		}
		hours := s.platformSettingInt(ctx, settingRegistrationHardenedDeviceHours, 24)
		if hours > 0 && stableWindow < time.Duration(hours)*time.Hour {
			stableWindow = time.Duration(hours) * time.Hour
		}
	}
	if hardened := s.platformSettingInt(ctx, settingRegistrationHardenedFingerprint, 0); hardened > 0 {
		if fpLimit <= 0 || hardened < fpLimit {
			fpLimit = hardened
		}
	}
	return stableLimit, stableWindow, fpLimit, fpWindow
}

// iosReceiptBundles 读取后台配置的 iOS bundle id 列表（收据校验用，可带 team 前缀）。
func (s *Server) iosReceiptBundles(ctx context.Context) string {
	if raw := strings.TrimSpace(s.platformSetting(ctx, settingRegistrationIOSReceiptBundles)); raw != "" {
		return raw
	}
	return strings.TrimSpace(s.cfg.RegIOSReceiptBundles)
}

// iosReceiptVerifier 按 bundle 列表缓存收据校验器；没配置时返回 nil。
func (s *Server) iosReceiptVerifier(ctx context.Context) *regattest.ReceiptVerifier {
	bundles := s.iosReceiptBundles(ctx)
	if bundles == "" {
		return nil
	}
	s.iosReceiptMu.Lock()
	defer s.iosReceiptMu.Unlock()
	if bundles == s.iosReceiptKey {
		return s.iosReceipt
	}
	verifier, err := regattest.NewReceiptVerifier(bundles)
	s.iosReceiptKey = bundles
	if err != nil {
		s.iosReceipt = nil
		return nil
	}
	s.iosReceipt = verifier
	return verifier
}

// bindIOSReceipt 把收据哈希绑定到设备公钥：一份收据只允许一台设备使用。
// 返回 false 表示这份收据已经绑到别的设备上（可视为被导出共享）。
func (s *Server) bindIOSReceipt(ctx context.Context, receiptHash, deviceKey, account, bundleID string) (bool, error) {
	if s.db == nil || receiptHash == "" || deviceKey == "" {
		return true, nil
	}
	if _, err := s.db.ExecContext(ctx, `INSERT INTO mgr_ios_receipt_binding
(receipt_hash, device_key_hash, account, bundle_id) VALUES (?, ?, ?, ?)
ON DUPLICATE KEY UPDATE account = IF(device_key_hash = VALUES(device_key_hash), VALUES(account), account)`,
		receiptHash, deviceKey, account, bundleID); err != nil {
		return false, err
	}
	var bound string
	if err := s.db.QueryRowContext(ctx,
		`SELECT device_key_hash FROM mgr_ios_receipt_binding WHERE receipt_hash = ? LIMIT 1`, receiptHash).Scan(&bound); err != nil {
		return false, err
	}
	return strings.TrimSpace(bound) == strings.TrimSpace(deviceKey), nil
}

// iosProofPayload 是 iOS 客户端上报的证明：目前只承接 App Store / TestFlight 收据。
type iosProofPayload struct {
	Platform string `json:"platform"`
	Receipt  string `json:"receipt"`
}

// verifyIOSRegistrationProof 只校验 App Store / TestFlight 收据。
// 拿不到收据（非商店安装）、收据无效或收据已被别的设备占用时返回 errAttestationUnsupported/err，
// 由上层按当前 harden 策略处理，保证“不行就退回现在”。
func (s *Server) verifyIOSRegistrationProof(ctx context.Context, deviceKey, attest, challenge string) (int, error) {
	var payload iosProofPayload
	if strings.TrimSpace(attest) == "" {
		// 客户端根本没上报证明（旧包 / 伪造端）：属于“缺少证明”，不是“校验器没配”。
		return 0, errAttestationRequired
	}
	if err := json.Unmarshal([]byte(strings.TrimSpace(attest)), &payload); err != nil {
		return 0, errAttestationRequired
	}
	if strings.TrimSpace(payload.Receipt) == "" {
		// 客户端没带收据（旧包 / 非商店安装 / 伪造端）：这是“缺少证明”，不是“校验器没配”。
		return 0, errAttestationRequired
	}
	verifier := s.iosReceiptVerifier(ctx)
	if verifier == nil {
		return 0, errAttestationUnsupported
	}
	trust, result, err := verifier.Verify(payload.Receipt)
	if err != nil {
		if s.logger != nil {
			s.logger.Warn("ios receipt rejected", "device", shortHash(deviceKey), "error", err)
		}
		return 0, err
	}
	ok, bindErr := s.bindIOSReceipt(ctx, result.Hash, deviceKey, "", result.BundleID)
	if bindErr != nil {
		if s.logger != nil {
			s.logger.Warn("ios receipt binding failed", "device", shortHash(deviceKey), "error", bindErr)
		}
		return 0, bindErr
	}
	if !ok {
		if s.logger != nil {
			s.logger.Warn("ios receipt reused by another device", "device", shortHash(deviceKey), "receipt", result.Hash[:12])
		}
		return 0, fmt.Errorf("%w: receipt already bound", ErrReceiptBinding)
	}
	if s.logger != nil {
		s.logger.Info("ios receipt verified", "device", shortHash(deviceKey), "bundle", result.BundleID, "receipt", result.Hash[:12])
	}
	return trust, nil
}

// normalizeIOSReceiptBundles 校验并规范化 iOS 收据白名单：
// 逗号分隔，每项是 bundle id（允许字母数字点横线）或带结尾 * 的前缀通配。
func normalizeIOSReceiptBundles(raw string) (string, error) {
	parts := strings.Split(raw, ",")
	kept := make([]string, 0, len(parts))
	for _, part := range parts {
		item := strings.TrimSpace(part)
		if item == "" {
			continue
		}
		body := strings.TrimSuffix(item, "*")
		if body == "" || len(body) > 128 {
			return "", errors.New("iOS 收据 bundle id 格式不正确")
		}
		for _, char := range body {
			switch {
			case char >= 'a' && char <= 'z':
			case char >= 'A' && char <= 'Z':
			case char >= '0' && char <= '9':
			case char == '.' || char == '-' || char == '_':
			default:
				return "", errors.New("iOS 收据 bundle id 只能包含字母、数字、点、横线、下划线，结尾可用 * 通配")
			}
		}
		kept = append(kept, item)
	}
	return strings.Join(kept, ","), nil
}

// iosReceiptEnforced 判断是否开启「iOS 收据强制认证」：开启后收据缺失/不匹配一律拒绝，
// 关闭时保持「验不过就按现状放行」。开关在后台注册防护页，改完立即生效。
// iosReceiptEnforcedForLogin 是登录类通道（取票/改密/客服票据）的独立开关。
// 注册与登录分开控制：旧 TestFlight 包拿不到收据时，只影响注册，不会把登录一起锁死。
func (s *Server) iosReceiptEnforcedForLogin(ctx context.Context) bool {
	return strings.EqualFold(strings.TrimSpace(s.platformSetting(ctx, settingRegistrationIOSReceiptEnforceLogin)), "true")
}

func (s *Server) iosReceiptEnforced(ctx context.Context) bool {
	return strings.EqualFold(strings.TrimSpace(s.platformSetting(ctx, settingRegistrationIOSReceiptEnforce)), "true")
}

// androidMinTrust 读取安卓证明的最低信任等级：1=软件 2=TEE 3=StrongBox，默认 2。
// 值为 1 表示接受 AOSP 软件证明链（国产 ROM 常见），安全性明显下降，需在后台显式开启。
func (s *Server) androidMinTrust(ctx context.Context) int {
	value := s.platformSettingInt(ctx, settingAndroidMinTrust, 2)
	if value < 1 || value > 3 {
		return 2
	}
	return value
}
