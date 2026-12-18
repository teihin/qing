package api

import (
	"context"
	"encoding/hex"
	"encoding/json"
	"errors"
	"net/http"
	"regexp"
	"strconv"
	"strings"
	"time"
)

// 平台级开关（后台可改、立即生效、不需重启服务）。
//
// 存在 mgr_platform_setting 里，读取带 10 秒内存缓存：
// 注册是低频操作，10 秒延迟对后台改完立即生效的体感没影响，
// 但能把每条注册请求一次查库降成基本不查。
const (
	settingRegistrationCaptcha           = "registration.captcha.enabled"
	settingRegistrationDailyLimit        = "registration.global_daily_limit"
	settingRegistrationDeviceLimit       = "registration.device_limit"
	settingRegistrationDeviceWindowHours = "registration.device_window_hours"
	settingRegistrationStableLimit       = "registration.stable_device_limit"
	settingRegistrationStableWindowHours = "registration.stable_device_window_hours"
	settingRegistrationFingerprintLimit  = "registration.fingerprint_limit"
	settingRegistrationFingerprintHours  = "registration.fingerprint_window_hours"
	settingRegistrationAttestMode        = "registration.attest_mode"
	settingRegistrationAttestPlatforms   = "registration.attest_platforms"
	settingRegistrationAttestFallback    = "registration.attest_fallback"
	settingRegistrationAttestRollout     = "registration.attest_rollout"
	settingAndroidPackageNames           = "registration.android_package_names"
	settingAndroidSignatureSHA256        = "registration.android_signature_sha256"
	// Android 证明策略：是否要求链尾落在 Google 根（软件证明链需关掉）、最低信任等级（1=软件 2=TEE 3=StrongBox）。
	settingAndroidRequireTrustedChain = "registration.android_require_trusted_chain"
	settingAndroidMinTrust            = "registration.android_min_trust"
	// 热更限速网关（hotupd）的实时参数：改完 10 秒内生效，不需要重启网关。
	settingHotupdateBandwidthMB      = "hotupdate.bandwidth_mb"
	settingHotupdateBigFileKB        = "hotupdate.big_file_threshold_kb"
	settingHotupdateMaxGlobal        = "hotupdate.max_global"
	settingHotupdateMaxConn          = "hotupdate.max_conn"
	settingRegistrationClientSecrets = "registration.client_secrets"
	// 无证明平台（iOS/网页）的硬化配额：留空或 0 表示不额外收紧，沿用普通配额。
	// 开服期间保持留空，确认有批量注册再收紧，避免误伤同机玩家。
	settingRegistrationHardenedDeviceLimit = "registration.hardened_device_limit"
	settingRegistrationHardenedDeviceHours = "registration.hardened_device_window_hours"
	settingRegistrationHardenedFingerprint = "registration.hardened_fingerprint_limit"
	// iOS App Attest 允许的 App ID（teamID.bundleID，逗号分隔）。留空表示不校验 iOS 证明，
	// 与现在行为一致（iOS 走 harden 放行）。填了并且把 ios 加进 attest_platforms 才强制。
	settingRegistrationIOSReceiptBundles = "registration.ios_receipt_bundles"
	// iOS 收据强制执行开关：true 时收据缺失/不匹配直接拒绝（注册、取票、改密、客服票据共用）。
	settingRegistrationIOSReceiptEnforce = "registration.ios_receipt_enforce"
	platformSettingCacheTTL              = 10 * time.Second
	// 全服日注册上限的默认值与取值范围：后台没配置或配置非法时按默认 300 生效。
	defaultRegistrationDailyLimit = 300
	maxRegistrationDailyLimit     = 100000
	// 单设备滑动窗口默认 2 个 / 1 小时；窗口最大 168 小时（与注册事件保留 7 天对齐）。
	defaultRegistrationDeviceLimit       = 2
	defaultRegistrationDeviceWindowHours = 1
	maxRegistrationDeviceLimit           = 1000
	maxRegistrationDeviceWindowHours     = 168
	defaultRegistrationStableLimit       = 2
	defaultRegistrationStableWindowHours = 1
)

var androidPackagePattern = regexp.MustCompile(`^[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z][A-Za-z0-9_]*)+$`)

func androidCredentialsLookValid(packages, signatures string) bool {
	packageOK := false
	for _, item := range strings.Split(packages, ",") {
		item = strings.TrimSpace(item)
		if item == "" {
			continue
		}
		if !androidPackagePattern.MatchString(item) {
			return false
		}
		packageOK = true
	}
	signatureOK := false
	for _, item := range strings.Split(signatures, ",") {
		item = strings.TrimSpace(item)
		if item == "" {
			continue
		}
		if len(item) != 64 {
			return false
		}
		for _, char := range item {
			if !((char >= '0' && char <= '9') || (char >= 'a' && char <= 'f') || (char >= 'A' && char <= 'F')) {
				return false
			}
		}
		signatureOK = true
	}
	return packageOK && signatureOK
}

type platformSecuritySettings struct {
	CaptchaEnabled bool `json:"captchaEnabled"`
	// DailyLimit 是全服每日允许成功注册的账号数；TodayCount 是今天已经成功的数量，
	// 后台用两者画进度条，运营能直观看到配额消耗情况。
	DailyLimit int `json:"registrationDailyLimit"`
	TodayCount int `json:"registrationTodayCount"`
	// 单设备滑动窗口：window 小时内最多成功注册 limit 个账号。
	DeviceLimit       int `json:"registrationDeviceLimit"`
	DeviceWindowHours int `json:"registrationDeviceWindowHours"`
	// L1 稳定设备（iOS Keychain / Android SSAID）。
	StableDeviceLimit       int `json:"registrationStableDeviceLimit"`
	StableDeviceWindowHours int `json:"registrationStableDeviceWindowHours"`
	// 多因子指纹聚合：同一台机器在窗口内最多注册几个号；0 表示不限制。
	FingerprintLimit       int `json:"registrationFingerprintLimit"`
	FingerprintWindowHours int `json:"registrationFingerprintWindowHours"`
	// L2 设备证明。
	AttestMode          string   `json:"attestMode"`
	AttestPlatforms     []string `json:"attestPlatforms"`
	AttestFallback      string   `json:"attestFallback"`
	AttestRollout       int      `json:"attestRollout"`
	AttestVerifierReady bool     `json:"attestVerifierReady"`
	// 安卓 Key Attestation 允许的包名/签名摘要，逗号分隔。
	AndroidPackageNames    string `json:"androidPackageNames"`
	AndroidSignatureSHA256 string `json:"androidSignatureSha256"`
	// Android 证明策略：是否要求证书链落在 Google 硬件根、最低信任等级（1=软件 2=TEE 3=StrongBox）。
	AndroidRequireTrustedChain bool `json:"androidRequireTrustedChain"`
	AndroidMinTrust            int  `json:"androidMinTrust"`
	// 原生构建密钥是否已配置（不在页面展示明文）。
	ClientSecretsConfigured bool `json:"clientSecretsConfigured"`
	// ClientSecrets 回显已配置的构建密钥明文，便于后台核对；仅拥有配置权限的账号可见。
	ClientSecrets string `json:"clientSecrets"`
	// 无证明平台（iOS/网页）的硬化配额：0 表示不额外收紧。
	HardenedDeviceLimit       int `json:"hardenedDeviceLimit"`
	HardenedDeviceWindowHours int `json:"hardenedDeviceWindowHours"`
	HardenedFingerprintLimit  int `json:"hardenedFingerprintLimit"`
	// IOSReceiptBundles 是 iOS 收据校验允许的 bundle id（可带结尾 * 通配），与后台同名字段一致。
	IOSReceiptBundles string `json:"iosReceiptBundles"`
	// IOSReceiptEnforce 为 true 时，iOS 收据缺失/不匹配直接拒绝注册与取票。
	IOSReceiptEnforce bool `json:"iosReceiptEnforce"`
	// 已配置的构建密钥数量，便于运营核对是否轮换过多把。
	ClientSecretCount int `json:"clientSecretCount"`
	// 热更限速网关（hotupd）的实时参数。
	HotupdateBandwidthMB int `json:"hotupdateBandwidthMb"`
	HotupdateBigFileKB   int `json:"hotupdateBigFileKb"`
	HotupdateMaxGlobal   int `json:"hotupdateMaxGlobal"`
	HotupdateMaxConn     int `json:"hotupdateMaxConn"`
}

func (s *Server) loadPlatformSettings(ctx context.Context) map[string]string {
	values := make(map[string]string)
	if s.db == nil {
		return values
	}
	rows, err := s.db.QueryContext(ctx, `SELECT setting_key, setting_value FROM mgr_platform_setting`)
	if err != nil {
		s.logger.Warn("read platform settings failed", "error", err)
		return values
	}
	defer rows.Close()
	for rows.Next() {
		var key, value string
		if err := rows.Scan(&key, &value); err == nil {
			values[key] = value
		}
	}
	return values
}

// platformSetting 读取单个开关，带短缓存。库不可用时按「关闭」处理（fail open），
// 避免数据库抖动导致全站注册被验证码卡住。
func (s *Server) platformSetting(ctx context.Context, key string) string {
	s.settingMu.Lock()
	if time.Since(s.settingLoadedAt) < platformSettingCacheTTL && s.settingValues != nil {
		value := s.settingValues[key]
		s.settingMu.Unlock()
		return value
	}
	s.settingMu.Unlock()

	values := s.loadPlatformSettings(ctx)

	s.settingMu.Lock()
	s.settingValues = values
	s.settingLoadedAt = time.Now()
	s.settingMu.Unlock()
	return values[key]
}

func (s *Server) registrationCaptchaEnabled(ctx context.Context) bool {
	return strings.EqualFold(s.platformSetting(ctx, settingRegistrationCaptcha), "true")
}

// registrationGlobalDailyLimit 返回全服日注册上限：后台配置优先，缺省或非法时回退默认 300。
func (s *Server) registrationGlobalDailyLimit(ctx context.Context) int {
	raw := strings.TrimSpace(s.platformSetting(ctx, settingRegistrationDailyLimit))
	if raw == "" {
		return defaultRegistrationDailyLimit
	}
	value, err := strconv.Atoi(raw)
	if err != nil || value <= 0 {
		return defaultRegistrationDailyLimit
	}
	if value > maxRegistrationDailyLimit {
		return maxRegistrationDailyLimit
	}
	return value
}

// registrationDeviceLimit 返回单设备滑动窗口配置（后台优先，env 兜底）。
func (s *Server) registrationDeviceLimit(ctx context.Context) (int, time.Duration) {
	limit := s.cfg.RegDevicePubLimit
	if limit <= 0 {
		limit = defaultRegistrationDeviceLimit
	}
	if raw := strings.TrimSpace(s.platformSetting(ctx, settingRegistrationDeviceLimit)); raw != "" {
		if value, err := strconv.Atoi(raw); err == nil && value > 0 && value <= maxRegistrationDeviceLimit {
			limit = value
		}
	}
	hours := s.cfg.RegDevicePubWindowHours
	if hours <= 0 {
		hours = defaultRegistrationDeviceWindowHours
	}
	if raw := strings.TrimSpace(s.platformSetting(ctx, settingRegistrationDeviceWindowHours)); raw != "" {
		if value, err := strconv.Atoi(raw); err == nil && value > 0 && value <= maxRegistrationDeviceWindowHours {
			hours = value
		}
	}
	return limit, time.Duration(hours) * time.Hour
}

// registrationStableDeviceLimit 返回稳定设备（重装不变）的滑动窗口配置。
func (s *Server) registrationStableDeviceLimit(ctx context.Context) (int, time.Duration) {
	limit := defaultRegistrationStableLimit
	if raw := strings.TrimSpace(s.platformSetting(ctx, settingRegistrationStableLimit)); raw != "" {
		if value, err := strconv.Atoi(raw); err == nil && value > 0 && value <= maxRegistrationDeviceLimit {
			limit = value
		}
	}
	hours := defaultRegistrationStableWindowHours
	if raw := strings.TrimSpace(s.platformSetting(ctx, settingRegistrationStableWindowHours)); raw != "" {
		if value, err := strconv.Atoi(raw); err == nil && value > 0 && value <= maxRegistrationDeviceWindowHours {
			hours = value
		}
	}
	return limit, time.Duration(hours) * time.Hour
}

// registrationFingerprintLimit 返回多因子指纹的聚合上限：同一指纹窗口内可注册的设备数。
// 默认 0 表示不限制，避免一上线就把老客户端挡住。
func (s *Server) registrationFingerprintLimit(ctx context.Context) (int, time.Duration) {
	// 后台配置优先，env（XUAN_REG_FINGERPRINT_LIMIT）作为缺省兜底。
	limit := s.cfg.RegFingerprintLimit
	if limit < 0 || limit > maxRegistrationDeviceLimit {
		limit = 0
	}
	if raw := strings.TrimSpace(s.platformSetting(ctx, settingRegistrationFingerprintLimit)); raw != "" {
		if value, err := strconv.Atoi(raw); err == nil && value >= 0 && value <= maxRegistrationDeviceLimit {
			limit = value
		}
	}
	hours := s.cfg.RegFingerprintWindowHours
	if hours <= 0 || hours > maxRegistrationDeviceWindowHours {
		hours = 24
	}
	if raw := strings.TrimSpace(s.platformSetting(ctx, settingRegistrationFingerprintHours)); raw != "" {
		if value, err := strconv.Atoi(raw); err == nil && value > 0 && value <= maxRegistrationDeviceWindowHours {
			hours = value
		}
	}
	return limit, time.Duration(hours) * time.Hour
}

type attestationConfig struct {
	Mode          string
	Platforms     map[string]bool
	Fallback      string
	Rollout       int
	VerifierReady bool
}

func (c attestationConfig) applies(platform string) bool {
	return c.Platforms[strings.ToLower(strings.TrimSpace(platform))]
}

// attestationVerifierReady 在校验器接入后改为 true；当前只有占位实现，
// 所以后台只能开「关闭 / 观察」，不能开「强制」。
func (s *Server) attestationVerifierReady(ctx context.Context) bool {
	packages, signatures := s.androidStoredCredentials(ctx)
	return androidCredentialsLookValid(packages, signatures)
}

func (s *Server) registrationAttestConfig(ctx context.Context) attestationConfig {
	mode := strings.ToLower(strings.TrimSpace(s.platformSetting(ctx, settingRegistrationAttestMode)))
	switch mode {
	case "off", "observe", "enforce", "high_risk":
	default:
		switch strings.ToLower(strings.TrimSpace(s.cfg.RegAttestMode)) {
		case "optional":
			mode = "observe"
		case "required":
			mode = "enforce"
		default:
			mode = "off"
		}
	}

	platforms := map[string]bool{"android": true}
	if raw := strings.TrimSpace(s.platformSetting(ctx, settingRegistrationAttestPlatforms)); raw != "" {
		parsed := map[string]bool{}
		for _, part := range strings.Split(raw, ",") {
			part = strings.ToLower(strings.TrimSpace(part))
			if part == "android" || part == "ios" || part == "web" {
				parsed[part] = true
			}
		}
		if len(parsed) > 0 {
			platforms = parsed
		}
	}

	fallback := strings.ToLower(strings.TrimSpace(s.platformSetting(ctx, settingRegistrationAttestFallback)))
	if fallback != "reject" && fallback != "restricted" && fallback != "harden" {
		fallback = "restricted"
	}

	rollout := 100
	if raw := strings.TrimSpace(s.platformSetting(ctx, settingRegistrationAttestRollout)); raw != "" {
		if value, err := strconv.Atoi(raw); err == nil && value >= 0 && value <= 100 {
			rollout = value
		}
	}

	return attestationConfig{
		Mode:          mode,
		Platforms:     platforms,
		Fallback:      fallback,
		Rollout:       rollout,
		VerifierReady: s.attestationVerifierReady(ctx),
	}
}

// registrationTodayCount 统计今天已成功注册的数量，用于后台进度条。
// 口径与全服日上限一致：数游戏库里的真实账号，而不是注册事件流水，
// 这样运营清理垃圾账号后计数会同步回落。
func (s *Server) registrationTodayCount(ctx context.Context) int {
	count, err := s.countTodayRegisteredAccounts(ctx)
	if err == nil {
		return count
	}
	if s.registrationGuard == nil {
		return 0
	}
	fallback, _, fallbackErr := s.registrationGuard.countOK(ctx, registrationDimensionGlobal, "", startOfToday(time.Now()))
	if fallbackErr != nil {
		return 0
	}
	return int(fallback)
}

// countTodayRegisteredAccounts 数游戏库里今天新建的账号（按北京时间算自然日）。
// third_marketing_info.date 是注册日期字符串，与注册流程写入的口径一致。
func (s *Server) countTodayRegisteredAccounts(ctx context.Context) (int, error) {
	db := s.gameDB
	if db == nil {
		return 0, errors.New("game database unavailable")
	}
	today := time.Now().In(dashboardLocation).Format("2006-01-02")
	var count int
	if err := db.QueryRowContext(ctx,
		`SELECT COUNT(*) FROM kbedm.third_marketing_info WHERE date = ?`, today).Scan(&count); err != nil {
		return 0, err
	}
	return count, nil
}

// invalidatePlatformSettings 让缓存立即失效，后台改完下一次请求就能读到新值。
func (s *Server) invalidatePlatformSettings() {
	s.settingMu.Lock()
	s.settingValues = nil
	s.settingLoadedAt = time.Time{}
	s.settingMu.Unlock()
}

func (s *Server) handleGetPlatformSecurity(w http.ResponseWriter, r *http.Request, p principal) {
	settings := s.loadPlatformSettings(r.Context())
	deviceLimit, deviceWindow := s.registrationDeviceLimit(r.Context())
	stableLimit, stableWindow := s.registrationStableDeviceLimit(r.Context())
	fpLimit, fpWindow := s.registrationFingerprintLimit(r.Context())
	attest := s.registrationAttestConfig(r.Context())
	androidPackages, androidSignatures := s.androidAttestCredentials(r.Context())
	platforms := make([]string, 0, len(attest.Platforms))
	for _, name := range []string{"android", "ios", "web"} {
		if attest.Platforms[name] {
			platforms = append(platforms, name)
		}
	}
	writeData(w, http.StatusOK, platformSecuritySettings{
		CaptchaEnabled:             strings.EqualFold(settings[settingRegistrationCaptcha], "true"),
		DailyLimit:                 s.registrationGlobalDailyLimit(r.Context()),
		TodayCount:                 s.registrationTodayCount(r.Context()),
		DeviceLimit:                deviceLimit,
		DeviceWindowHours:          int(deviceWindow / time.Hour),
		StableDeviceLimit:          stableLimit,
		StableDeviceWindowHours:    int(stableWindow / time.Hour),
		FingerprintLimit:           fpLimit,
		FingerprintWindowHours:     int(fpWindow / time.Hour),
		AttestMode:                 attest.Mode,
		AttestPlatforms:            platforms,
		AttestFallback:             attest.Fallback,
		AttestRollout:              attest.Rollout,
		AttestVerifierReady:        attest.VerifierReady,
		HardenedDeviceLimit:        s.platformSettingInt(r.Context(), settingRegistrationHardenedDeviceLimit, 0),
		HardenedDeviceWindowHours:  s.platformSettingInt(r.Context(), settingRegistrationHardenedDeviceHours, 24),
		HardenedFingerprintLimit:   s.platformSettingInt(r.Context(), settingRegistrationHardenedFingerprint, 0),
		IOSReceiptBundles:          s.iosReceiptBundles(r.Context()),
		IOSReceiptEnforce:          s.iosReceiptEnforced(r.Context()),
		AndroidPackageNames:        androidPackages,
		AndroidSignatureSHA256:     androidSignatures,
		AndroidRequireTrustedChain: !strings.EqualFold(strings.TrimSpace(s.platformSetting(r.Context(), settingAndroidRequireTrustedChain)), "false"),
		AndroidMinTrust:            s.androidMinTrust(r.Context()),
		ClientSecretsConfigured:    s.clientSecretsConfigured(r.Context()),
		ClientSecretCount:          len(s.clientSecretsList(r.Context())),
		ClientSecrets:              clientSecretsToHex(s.clientSecretsList(r.Context())),
		HotupdateBandwidthMB:       s.platformSettingInt(r.Context(), settingHotupdateBandwidthMB, defaultHotupdateBandwidthMB),
		HotupdateBigFileKB:         s.platformSettingInt(r.Context(), settingHotupdateBigFileKB, defaultHotupdateBigFileKB),
		HotupdateMaxGlobal:         s.platformSettingInt(r.Context(), settingHotupdateMaxGlobal, defaultHotupdateMaxGlobal),
		HotupdateMaxConn:           s.platformSettingInt(r.Context(), settingHotupdateMaxConn, defaultHotupdateMaxConn),
	})
}

func (s *Server) clientSecretsConfigured(ctx context.Context) bool {
	secrets, _ := s.registrationClientSecrets(ctx)
	return len(secrets) > 0
}

func (s *Server) savePlatformSetting(ctx context.Context, key, value, operator string) error {
	_, err := s.db.ExecContext(ctx, `INSERT INTO mgr_platform_setting (setting_key, setting_value, updated_by)
VALUES (?, ?, ?)
ON DUPLICATE KEY UPDATE setting_value = VALUES(setting_value), updated_by = VALUES(updated_by)`,
		key, value, operator)
	if err == nil {
		// 保存后立刻丢掉缓存：否则同一请求内的回读会拿到 10 秒前的旧值，
		// 表现为「保存了但页面显示的还是老数字」。
		s.invalidatePlatformSettings()
	}
	return err
}

type updatePlatformSecurityRequest struct {
	CaptchaEnabled *bool `json:"captchaEnabled"`
	// RegistrationDailyLimit 是全服日注册上限，不传表示只改其它项。
	RegistrationDailyLimit *int `json:"registrationDailyLimit"`
	// 单设备滑动窗口：window 小时内最多成功注册 limit 个。
	RegistrationDeviceLimit             *int `json:"registrationDeviceLimit"`
	RegistrationDeviceWindowHours       *int `json:"registrationDeviceWindowHours"`
	RegistrationStableDeviceLimit       *int `json:"registrationStableDeviceLimit"`
	RegistrationStableDeviceWindowHours *int `json:"registrationStableDeviceWindowHours"`
	// 指纹聚合：limit 传 0 表示关闭；窗口小时数与 stable 一样限制在 1..168。
	RegistrationFingerprintLimit       *int     `json:"registrationFingerprintLimit"`
	RegistrationFingerprintWindowHours *int     `json:"registrationFingerprintWindowHours"`
	AttestMode                         *string  `json:"attestMode"`
	AttestPlatforms                    []string `json:"attestPlatforms"`
	AttestFallback                     *string  `json:"attestFallback"`
	AttestRollout                      *int     `json:"attestRollout"`
	// 无证明平台（iOS/网页）的硬化配额；传 0 表示不收紧。
	HardenedDeviceLimit       *int `json:"hardenedDeviceLimit"`
	HardenedDeviceWindowHours *int `json:"hardenedDeviceWindowHours"`
	HardenedFingerprintLimit  *int `json:"hardenedFingerprintLimit"`
	// IOSReceiptBundles 传值表示整体覆盖；空串表示清空（禁用收据校验）。
	IOSReceiptBundles *string `json:"iosReceiptBundles"`
	// IOSReceiptEnforce 传值表示修改「iOS 收据强制认证」开关。
	IOSReceiptEnforce      *bool   `json:"iosReceiptEnforce"`
	AndroidPackageNames    *string `json:"androidPackageNames"`
	AndroidSignatureSHA256 *string `json:"androidSignatureSha256"`
	// AndroidRequireTrustedChain / AndroidMinTrust 传值表示修改安卓证明策略。
	AndroidRequireTrustedChain *bool `json:"androidRequireTrustedChain"`
	AndroidMinTrust            *int  `json:"androidMinTrust"`
	// ClientSecrets 传空表示不改；传值表示整体覆盖（64 位十六进制，逗号分隔）。
	ClientSecrets *string `json:"clientSecrets"`
	// 热更限速参数：0 表示不限制，具体含义见 hotupd 的 flag 说明。
	HotupdateBandwidthMB *int `json:"hotupdateBandwidthMb"`
	HotupdateBigFileKB   *int `json:"hotupdateBigFileKb"`
	HotupdateMaxGlobal   *int `json:"hotupdateMaxGlobal"`
	HotupdateMaxConn     *int `json:"hotupdateMaxConn"`
}

func (s *Server) handleUpdatePlatformSecurity(w http.ResponseWriter, r *http.Request, p principal) {
	var req updatePlatformSecurityRequest
	if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
		writeError(w, http.StatusBadRequest, "INVALID_REQUEST", "请求格式错误")
		return
	}
	currentAndroidPackages, currentAndroidSignatures := s.androidStoredCredentials(r.Context())
	nextAndroidPackages, nextAndroidSignatures := currentAndroidPackages, currentAndroidSignatures
	if req.AndroidPackageNames != nil {
		nextAndroidPackages = strings.TrimSpace(*req.AndroidPackageNames)
	}
	if req.AndroidSignatureSHA256 != nil {
		nextAndroidSignatures = strings.TrimSpace(*req.AndroidSignatureSHA256)
	}
	if (req.AndroidPackageNames != nil || req.AndroidSignatureSHA256 != nil) &&
		(strings.TrimSpace(nextAndroidPackages) != "" || strings.TrimSpace(nextAndroidSignatures) != "") &&
		!androidCredentialsLookValid(nextAndroidPackages, nextAndroidSignatures) {
		writeError(w, http.StatusBadRequest, "INVALID_REQUEST", "安卓包名或签名证书格式不正确")
		return
	}
	androidReady := androidCredentialsLookValid(nextAndroidPackages, nextAndroidSignatures)
	if req.CaptchaEnabled == nil && req.RegistrationDailyLimit == nil &&
		req.RegistrationDeviceLimit == nil && req.RegistrationDeviceWindowHours == nil &&
		req.RegistrationStableDeviceLimit == nil && req.RegistrationStableDeviceWindowHours == nil &&
		req.AttestMode == nil && req.AttestPlatforms == nil && req.AttestFallback == nil && req.AttestRollout == nil &&
		req.AndroidPackageNames == nil && req.AndroidSignatureSHA256 == nil &&
		req.HardenedDeviceLimit == nil && req.HardenedDeviceWindowHours == nil && req.HardenedFingerprintLimit == nil &&
		req.IOSReceiptBundles == nil && req.IOSReceiptEnforce == nil &&
		req.AndroidRequireTrustedChain == nil && req.AndroidMinTrust == nil {
		writeError(w, http.StatusBadRequest, "INVALID_REQUEST", "缺少需要修改的配置项")
		return
	}
	if req.RegistrationDailyLimit != nil {
		if *req.RegistrationDailyLimit <= 0 || *req.RegistrationDailyLimit > maxRegistrationDailyLimit {
			writeError(w, http.StatusBadRequest, "INVALID_REQUEST", "日注册上限必须是 1 到 100000 之间的整数")
			return
		}
	}
	if req.RegistrationDeviceLimit != nil {
		if *req.RegistrationDeviceLimit <= 0 || *req.RegistrationDeviceLimit > maxRegistrationDeviceLimit {
			writeError(w, http.StatusBadRequest, "INVALID_REQUEST", "单设备注册数必须是 1 到 1000 之间的整数")
			return
		}
	}
	if req.RegistrationDeviceWindowHours != nil {
		if *req.RegistrationDeviceWindowHours <= 0 || *req.RegistrationDeviceWindowHours > maxRegistrationDeviceWindowHours {
			writeError(w, http.StatusBadRequest, "INVALID_REQUEST", "统计窗口必须是 1 到 168 小时之间的整数")
			return
		}
	}
	if req.RegistrationStableDeviceLimit != nil {
		if *req.RegistrationStableDeviceLimit <= 0 || *req.RegistrationStableDeviceLimit > maxRegistrationDeviceLimit {
			writeError(w, http.StatusBadRequest, "INVALID_REQUEST", "稳定设备注册数必须是 1 到 1000 之间的整数")
			return
		}
	}
	if req.RegistrationStableDeviceWindowHours != nil {
		if *req.RegistrationStableDeviceWindowHours <= 0 || *req.RegistrationStableDeviceWindowHours > maxRegistrationDeviceWindowHours {
			writeError(w, http.StatusBadRequest, "INVALID_REQUEST", "稳定设备统计窗口必须是 1 到 168 小时之间的整数")
			return
		}
	}
	if req.AttestMode != nil {
		switch strings.ToLower(strings.TrimSpace(*req.AttestMode)) {
		case "off", "observe", "enforce", "high_risk":
		default:
			writeError(w, http.StatusBadRequest, "INVALID_REQUEST", "设备证明模式不正确")
			return
		}
		mode := strings.ToLower(strings.TrimSpace(*req.AttestMode))
		if (mode == "enforce" || mode == "high_risk") && !androidReady {
			writeError(w, http.StatusBadRequest, "INVALID_REQUEST", "请先填写有效的安卓包名和签名证书，再选择强制")
			return
		}
	}
	if req.AttestPlatforms != nil {
		if len(req.AttestPlatforms) == 0 {
			writeError(w, http.StatusBadRequest, "INVALID_REQUEST", "至少选择一个生效端")
			return
		}
		for _, platform := range req.AttestPlatforms {
			switch strings.ToLower(strings.TrimSpace(platform)) {
			case "android", "ios", "web":
			default:
				writeError(w, http.StatusBadRequest, "INVALID_REQUEST", "生效端只能是安卓、苹果或网页")
				return
			}
		}
	}
	if req.AttestFallback != nil {
		switch strings.ToLower(strings.TrimSpace(*req.AttestFallback)) {
		case "reject", "restricted", "harden":
		default:
			writeError(w, http.StatusBadRequest, "INVALID_REQUEST", "失败处理方式不正确")
			return
		}
	}
	if req.AttestRollout != nil {
		if *req.AttestRollout < 0 || *req.AttestRollout > 100 {
			writeError(w, http.StatusBadRequest, "INVALID_REQUEST", "灰度比例必须是 0 到 100 之间的整数")
			return
		}
	}
	if req.HardenedDeviceLimit != nil && (*req.HardenedDeviceLimit < 0 || *req.HardenedDeviceLimit > maxRegistrationDeviceLimit) {
		writeError(w, http.StatusBadRequest, "INVALID_REQUEST", "无证明平台设备注册数必须是 0 到 1000 之间的整数，0 表示不额外收紧")
		return
	}
	if req.HardenedDeviceWindowHours != nil && (*req.HardenedDeviceWindowHours < 1 || *req.HardenedDeviceWindowHours > maxRegistrationDeviceWindowHours) {
		writeError(w, http.StatusBadRequest, "INVALID_REQUEST", "无证明平台统计窗口必须是 1 到 168 小时之间的整数")
		return
	}
	if req.HardenedFingerprintLimit != nil && (*req.HardenedFingerprintLimit < 0 || *req.HardenedFingerprintLimit > maxRegistrationDeviceLimit) {
		writeError(w, http.StatusBadRequest, "INVALID_REQUEST", "无证明平台指纹注册数必须是 0 到 1000 之间的整数，0 表示不额外收紧")
		return
	}
	if req.AndroidMinTrust != nil && (*req.AndroidMinTrust < 1 || *req.AndroidMinTrust > 3) {
		writeError(w, http.StatusBadRequest, "INVALID_REQUEST", "安卓最低信任等级只能是 1（接受软件证明）、2（TEE）或 3（StrongBox）")
		return
	}
	if req.IOSReceiptBundles != nil {
		if _, err := normalizeIOSReceiptBundles(*req.IOSReceiptBundles); err != nil {
			writeError(w, http.StatusBadRequest, "INVALID_REQUEST", err.Error())
			return
		}
	}

	previousLimit, previousWindow := s.registrationDeviceLimit(r.Context())
	previousStableLimit, previousStableWindow := s.registrationStableDeviceLimit(r.Context())
	previousAttest := s.registrationAttestConfig(r.Context())
	previous := platformSecuritySettings{
		CaptchaEnabled:            s.registrationCaptchaEnabled(r.Context()),
		DailyLimit:                s.registrationGlobalDailyLimit(r.Context()),
		DeviceLimit:               previousLimit,
		DeviceWindowHours:         int(previousWindow / time.Hour),
		StableDeviceLimit:         previousStableLimit,
		StableDeviceWindowHours:   int(previousStableWindow / time.Hour),
		AttestMode:                previousAttest.Mode,
		AttestFallback:            previousAttest.Fallback,
		AttestRollout:             previousAttest.Rollout,
		HardenedDeviceLimit:       s.platformSettingInt(r.Context(), settingRegistrationHardenedDeviceLimit, 0),
		HardenedDeviceWindowHours: s.platformSettingInt(r.Context(), settingRegistrationHardenedDeviceHours, 24),
		HardenedFingerprintLimit:  s.platformSettingInt(r.Context(), settingRegistrationHardenedFingerprint, 0),
	}
	changes := map[string]any{}
	if req.CaptchaEnabled != nil {
		value := "false"
		if *req.CaptchaEnabled {
			value = "true"
		}
		if err := s.savePlatformSetting(r.Context(), settingRegistrationCaptcha, value, p.Username); err != nil {
			writeError(w, http.StatusInternalServerError, "WRITE_FAILED", "保存失败")
			return
		}
		changes["captchaEnabled"] = *req.CaptchaEnabled
	}
	if req.RegistrationDailyLimit != nil {
		if err := s.savePlatformSetting(r.Context(), settingRegistrationDailyLimit, strconv.Itoa(*req.RegistrationDailyLimit), p.Username); err != nil {
			writeError(w, http.StatusInternalServerError, "WRITE_FAILED", "保存失败")
			return
		}
		changes["registrationDailyLimit"] = *req.RegistrationDailyLimit
	}
	if req.RegistrationDeviceLimit != nil {
		if err := s.savePlatformSetting(r.Context(), settingRegistrationDeviceLimit, strconv.Itoa(*req.RegistrationDeviceLimit), p.Username); err != nil {
			writeError(w, http.StatusInternalServerError, "WRITE_FAILED", "保存失败")
			return
		}
		changes["registrationDeviceLimit"] = *req.RegistrationDeviceLimit
	}
	if req.RegistrationDeviceWindowHours != nil {
		if err := s.savePlatformSetting(r.Context(), settingRegistrationDeviceWindowHours, strconv.Itoa(*req.RegistrationDeviceWindowHours), p.Username); err != nil {
			writeError(w, http.StatusInternalServerError, "WRITE_FAILED", "保存失败")
			return
		}
		changes["registrationDeviceWindowHours"] = *req.RegistrationDeviceWindowHours
	}
	if req.RegistrationStableDeviceLimit != nil {
		if err := s.savePlatformSetting(r.Context(), settingRegistrationStableLimit, strconv.Itoa(*req.RegistrationStableDeviceLimit), p.Username); err != nil {
			writeError(w, http.StatusInternalServerError, "WRITE_FAILED", "保存失败")
			return
		}
		changes["registrationStableDeviceLimit"] = *req.RegistrationStableDeviceLimit
	}
	if req.RegistrationStableDeviceWindowHours != nil {
		if err := s.savePlatformSetting(r.Context(), settingRegistrationStableWindowHours, strconv.Itoa(*req.RegistrationStableDeviceWindowHours), p.Username); err != nil {
			writeError(w, http.StatusInternalServerError, "WRITE_FAILED", "保存失败")
			return
		}
		changes["registrationStableDeviceWindowHours"] = *req.RegistrationStableDeviceWindowHours
	}
	if req.RegistrationFingerprintLimit != nil {
		if err := s.savePlatformSetting(r.Context(), settingRegistrationFingerprintLimit, strconv.Itoa(*req.RegistrationFingerprintLimit), p.Username); err != nil {
			writeError(w, http.StatusInternalServerError, "WRITE_FAILED", "保存失败")
			return
		}
		changes["registrationFingerprintLimit"] = *req.RegistrationFingerprintLimit
	}
	if req.RegistrationFingerprintWindowHours != nil {
		if err := s.savePlatformSetting(r.Context(), settingRegistrationFingerprintHours, strconv.Itoa(*req.RegistrationFingerprintWindowHours), p.Username); err != nil {
			writeError(w, http.StatusInternalServerError, "WRITE_FAILED", "保存失败")
			return
		}
		changes["registrationFingerprintWindowHours"] = *req.RegistrationFingerprintWindowHours
	}
	if req.ClientSecrets != nil {
		normalized, err := normalizeClientSecrets(*req.ClientSecrets)
		if err != nil {
			writeError(w, http.StatusBadRequest, "INVALID_REQUEST", err.Error())
			return
		}
		if err := s.savePlatformSetting(r.Context(), settingRegistrationClientSecrets, normalized, p.Username); err != nil {
			writeError(w, http.StatusInternalServerError, "WRITE_FAILED", "保存失败")
			return
		}
		// 只记录把数，不记录内容。
		changes["clientSecretCount"] = len(s.clientSecretsList(r.Context()))
	}
	// 热更限速参数：逐项独立保存，网关 10 秒内自动生效，不需要重启。
	hotupdateItems := []struct {
		value *int
		key   string
		name  string
		min   int
		max   int
	}{
		{req.HotupdateBandwidthMB, settingHotupdateBandwidthMB, "hotupdateBandwidthMb", 0, 200},
		{req.HotupdateBigFileKB, settingHotupdateBigFileKB, "hotupdateBigFileKb", 0, 102400},
		{req.HotupdateMaxGlobal, settingHotupdateMaxGlobal, "hotupdateMaxGlobal", 0, 2000},
		{req.HotupdateMaxConn, settingHotupdateMaxConn, "hotupdateMaxConn", 0, 20000},
	}
	for _, item := range hotupdateItems {
		if item.value == nil {
			continue
		}
		if *item.value < item.min || *item.value > item.max {
			writeError(w, http.StatusBadRequest, "INVALID_ARGUMENT", "热更限速参数超出允许范围")
			return
		}
		if err := s.savePlatformSetting(r.Context(), item.key, strconv.Itoa(*item.value), p.Username); err != nil {
			writeError(w, http.StatusInternalServerError, "WRITE_FAILED", "保存失败")
			return
		}
		changes[item.name] = *item.value
	}
	if req.AttestMode != nil {
		mode := strings.ToLower(strings.TrimSpace(*req.AttestMode))
		if err := s.savePlatformSetting(r.Context(), settingRegistrationAttestMode, mode, p.Username); err != nil {
			writeError(w, http.StatusInternalServerError, "WRITE_FAILED", "保存失败")
			return
		}
		changes["attestMode"] = mode
	}
	if req.AttestPlatforms != nil {
		platforms := make([]string, 0, len(req.AttestPlatforms))
		for _, platform := range req.AttestPlatforms {
			platforms = append(platforms, strings.ToLower(strings.TrimSpace(platform)))
		}
		if err := s.savePlatformSetting(r.Context(), settingRegistrationAttestPlatforms, strings.Join(platforms, ","), p.Username); err != nil {
			writeError(w, http.StatusInternalServerError, "WRITE_FAILED", "保存失败")
			return
		}
		changes["attestPlatforms"] = platforms
	}
	if req.AttestFallback != nil {
		fallback := strings.ToLower(strings.TrimSpace(*req.AttestFallback))
		if err := s.savePlatformSetting(r.Context(), settingRegistrationAttestFallback, fallback, p.Username); err != nil {
			writeError(w, http.StatusInternalServerError, "WRITE_FAILED", "保存失败")
			return
		}
		changes["attestFallback"] = fallback
	}
	if req.AttestRollout != nil {
		if err := s.savePlatformSetting(r.Context(), settingRegistrationAttestRollout, strconv.Itoa(*req.AttestRollout), p.Username); err != nil {
			writeError(w, http.StatusInternalServerError, "WRITE_FAILED", "保存失败")
			return
		}
		changes["attestRollout"] = *req.AttestRollout
	}
	if req.AndroidPackageNames != nil {
		value := strings.TrimSpace(*req.AndroidPackageNames)
		if err := s.savePlatformSetting(r.Context(), settingAndroidPackageNames, value, p.Username); err != nil {
			writeError(w, http.StatusInternalServerError, "WRITE_FAILED", "保存失败")
			return
		}
		changes["androidPackageNames"] = value
	}
	if req.AndroidSignatureSHA256 != nil {
		value := strings.ToLower(strings.TrimSpace(*req.AndroidSignatureSHA256))
		if err := s.savePlatformSetting(r.Context(), settingAndroidSignatureSHA256, value, p.Username); err != nil {
			writeError(w, http.StatusInternalServerError, "WRITE_FAILED", "保存失败")
			return
		}
		changes["androidSignatureSha256"] = value
	}
	if req.HardenedDeviceLimit != nil {
		if err := s.savePlatformSetting(r.Context(), settingRegistrationHardenedDeviceLimit, strconv.Itoa(*req.HardenedDeviceLimit), p.Username); err != nil {
			writeError(w, http.StatusInternalServerError, "WRITE_FAILED", "保存失败")
			return
		}
		changes["hardenedDeviceLimit"] = *req.HardenedDeviceLimit
	}
	if req.HardenedDeviceWindowHours != nil {
		if err := s.savePlatformSetting(r.Context(), settingRegistrationHardenedDeviceHours, strconv.Itoa(*req.HardenedDeviceWindowHours), p.Username); err != nil {
			writeError(w, http.StatusInternalServerError, "WRITE_FAILED", "保存失败")
			return
		}
		changes["hardenedDeviceWindowHours"] = *req.HardenedDeviceWindowHours
	}
	if req.HardenedFingerprintLimit != nil {
		if err := s.savePlatformSetting(r.Context(), settingRegistrationHardenedFingerprint, strconv.Itoa(*req.HardenedFingerprintLimit), p.Username); err != nil {
			writeError(w, http.StatusInternalServerError, "WRITE_FAILED", "保存失败")
			return
		}
		changes["hardenedFingerprintLimit"] = *req.HardenedFingerprintLimit
	}
	if req.IOSReceiptBundles != nil {
		value, err := normalizeIOSReceiptBundles(*req.IOSReceiptBundles)
		if err != nil {
			writeError(w, http.StatusBadRequest, "INVALID_REQUEST", err.Error())
			return
		}
		if err := s.savePlatformSetting(r.Context(), settingRegistrationIOSReceiptBundles, value, p.Username); err != nil {
			writeError(w, http.StatusInternalServerError, "WRITE_FAILED", "保存失败")
			return
		}
		changes["iosReceiptBundles"] = value
	}
	if req.IOSReceiptEnforce != nil {
		value := "false"
		if *req.IOSReceiptEnforce {
			value = "true"
		}
		if err := s.savePlatformSetting(r.Context(), settingRegistrationIOSReceiptEnforce, value, p.Username); err != nil {
			writeError(w, http.StatusInternalServerError, "WRITE_FAILED", "保存失败")
			return
		}
		changes["iosReceiptEnforce"] = *req.IOSReceiptEnforce
	}
	if req.AndroidRequireTrustedChain != nil {
		value := "true"
		if !*req.AndroidRequireTrustedChain {
			value = "false"
		}
		if err := s.savePlatformSetting(r.Context(), settingAndroidRequireTrustedChain, value, p.Username); err != nil {
			writeError(w, http.StatusInternalServerError, "WRITE_FAILED", "保存失败")
			return
		}
		changes["androidRequireTrustedChain"] = *req.AndroidRequireTrustedChain
	}
	if req.AndroidMinTrust != nil {
		if err := s.savePlatformSetting(r.Context(), settingAndroidMinTrust, strconv.Itoa(*req.AndroidMinTrust), p.Username); err != nil {
			writeError(w, http.StatusInternalServerError, "WRITE_FAILED", "保存失败")
			return
		}
		changes["androidMinTrust"] = *req.AndroidMinTrust
	}
	s.invalidatePlatformSettings()

	currentLimit, currentWindow := s.registrationDeviceLimit(r.Context())
	currentStableLimit, currentStableWindow := s.registrationStableDeviceLimit(r.Context())
	currentFpLimit, currentFpWindow := s.registrationFingerprintLimit(r.Context())
	currentAttest := s.registrationAttestConfig(r.Context())
	current := platformSecuritySettings{
		CaptchaEnabled:          s.registrationCaptchaEnabled(r.Context()),
		DailyLimit:              s.registrationGlobalDailyLimit(r.Context()),
		DeviceLimit:             currentLimit,
		DeviceWindowHours:       int(currentWindow / time.Hour),
		StableDeviceLimit:       currentStableLimit,
		StableDeviceWindowHours: int(currentStableWindow / time.Hour),
		FingerprintLimit:        currentFpLimit,
		FingerprintWindowHours:  int(currentFpWindow / time.Hour),
		AttestMode:              currentAttest.Mode,
		AttestFallback:          currentAttest.Fallback,
		AttestRollout:           currentAttest.Rollout,
		ClientSecretsConfigured: s.clientSecretsConfigured(r.Context()),
		ClientSecretCount:       len(s.clientSecretsList(r.Context())),
		// PUT 的返回值会被前端直接用于刷新界面，这四个字段必须一并带上，
		// 否则 Go 会按零值序列化成 0，页面看起来像「保存后全变成 0」。
		HotupdateBandwidthMB: s.platformSettingInt(r.Context(), settingHotupdateBandwidthMB, defaultHotupdateBandwidthMB),
		HotupdateBigFileKB:   s.platformSettingInt(r.Context(), settingHotupdateBigFileKB, defaultHotupdateBigFileKB),
		HotupdateMaxGlobal:   s.platformSettingInt(r.Context(), settingHotupdateMaxGlobal, defaultHotupdateMaxGlobal),
		HotupdateMaxConn:     s.platformSettingInt(r.Context(), settingHotupdateMaxConn, defaultHotupdateMaxConn),
	}
	if req.CaptchaEnabled != nil {
		current.CaptchaEnabled = *req.CaptchaEnabled
	}
	if req.RegistrationDailyLimit != nil {
		current.DailyLimit = *req.RegistrationDailyLimit
	}
	if req.RegistrationDeviceLimit != nil {
		current.DeviceLimit = *req.RegistrationDeviceLimit
	}
	if req.RegistrationDeviceWindowHours != nil {
		current.DeviceWindowHours = *req.RegistrationDeviceWindowHours
	}
	if req.RegistrationStableDeviceLimit != nil {
		current.StableDeviceLimit = *req.RegistrationStableDeviceLimit
	}
	if req.RegistrationStableDeviceWindowHours != nil {
		current.StableDeviceWindowHours = *req.RegistrationStableDeviceWindowHours
	}
	if req.RegistrationFingerprintLimit != nil {
		current.FingerprintLimit = *req.RegistrationFingerprintLimit
	}
	if req.RegistrationFingerprintWindowHours != nil {
		current.FingerprintWindowHours = *req.RegistrationFingerprintWindowHours
	}
	if req.HardenedDeviceLimit != nil {
		current.HardenedDeviceLimit = *req.HardenedDeviceLimit
	}
	if req.HardenedDeviceWindowHours != nil {
		current.HardenedDeviceWindowHours = *req.HardenedDeviceWindowHours
	}
	if req.HardenedFingerprintLimit != nil {
		current.HardenedFingerprintLimit = *req.HardenedFingerprintLimit
	}
	if req.AttestMode != nil {
		current.AttestMode = strings.ToLower(strings.TrimSpace(*req.AttestMode))
	}
	if req.AttestPlatforms != nil {
		current.AttestPlatforms = req.AttestPlatforms
	}
	if req.AttestFallback != nil {
		current.AttestFallback = strings.ToLower(strings.TrimSpace(*req.AttestFallback))
	}
	if req.AttestRollout != nil {
		current.AttestRollout = *req.AttestRollout
	}
	if req.AndroidPackageNames != nil {
		current.AndroidPackageNames = strings.TrimSpace(*req.AndroidPackageNames)
	}
	if req.AndroidSignatureSHA256 != nil {
		current.AndroidSignatureSHA256 = strings.ToLower(strings.TrimSpace(*req.AndroidSignatureSHA256))
	}
	current.TodayCount = s.registrationTodayCount(r.Context())
	current.AttestVerifierReady = androidReady
	if current.AndroidPackageNames == "" || current.AndroidSignatureSHA256 == "" {
		current.AndroidPackageNames, current.AndroidSignatureSHA256 = s.androidAttestCredentials(r.Context())
	}
	s.audit(r.Context(), &p, "configuration.security.update", "platform_setting", "registration",
		nil, map[string]any{
			"captchaEnabled":                      previous.CaptchaEnabled,
			"registrationDailyLimit":              previous.DailyLimit,
			"registrationDeviceLimit":             previous.DeviceLimit,
			"registrationDeviceWindowHours":       previous.DeviceWindowHours,
			"registrationStableDeviceLimit":       previous.StableDeviceLimit,
			"registrationStableDeviceWindowHours": previous.StableDeviceWindowHours,
			"attestMode":                          previous.AttestMode,
			"attestFallback":                      previous.AttestFallback,
			"attestRollout":                       previous.AttestRollout,
		}, changes, 0, "", clientIP(r))
	writeData(w, http.StatusOK, current)
}

// clientSecretsList 返回当前生效的构建密钥（仅供后台显示数量/校验新值，不回显内容）。
func (s *Server) clientSecretsList(ctx context.Context) [][]byte {
	secrets, _ := s.registrationClientSecrets(ctx)
	return secrets
}

// clientSecretsToHex 把构建密钥列表转成后台可读的十六进制串，方便核对。
func clientSecretsToHex(secrets [][]byte) string {
	if len(secrets) == 0 {
		return ""
	}
	values := make([]string, 0, len(secrets))
	for _, secret := range secrets {
		values = append(values, hex.EncodeToString(secret))
	}
	return strings.Join(values, ",")
}

// normalizeClientSecrets 校验后台输入的构建密钥：64 位十六进制，逗号分隔，去重保序。
// 返回空串表示清空（等于不再强制 proof，由 attest_mode 决定是否拦）。
func normalizeClientSecrets(raw string) (string, error) {
	raw = strings.TrimSpace(raw)
	if raw == "" {
		return "", nil
	}
	seen := map[string]bool{}
	values := make([]string, 0, 4)
	for _, item := range strings.Split(raw, ",") {
		item = strings.ToLower(strings.TrimSpace(item))
		if item == "" {
			continue
		}
		if len(item) != 64 {
			return "", errors.New("构建密钥必须是 64 位十六进制")
		}
		if _, err := hex.DecodeString(item); err != nil {
			return "", errors.New("构建密钥必须是 64 位十六进制")
		}
		if seen[item] {
			continue
		}
		seen[item] = true
		values = append(values, item)
	}
	return strings.Join(values, ","), nil
}
