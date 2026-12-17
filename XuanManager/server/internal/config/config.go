package config

import (
	"fmt"
	"net"
	"net/url"
	"os"
	"strconv"
	"strings"
	"time"

	"github.com/go-sql-driver/mysql"
)

// beijingLocation 固定北京时间。XuanManager 一律按北京时间解释库里的墙上时间，
// 不能依赖 time.Local（服务器系统时区被改成 UTC 时会把返回给前端的偏移整体算错 8 小时）。
var beijingLocation = time.FixedZone("Asia/Shanghai", 8*60*60)

type Config struct {
	HTTPAddr                   string
	StaticDir                  string
	CookieSecure               bool
	SessionTTL                 time.Duration
	DBHost                     string
	DBPort                     string
	DBName                     string
	DBUser                     string
	DBPassword                 string
	GameDBHost                 string
	GameDBPort                 string
	GameDBName                 string
	GameDBUser                 string
	GameDBPassword             string
	GameAdminURL               string
	ServiceToken               string
	GameMode                   string
	GameExchangeSign           string
	CredentialKey              string
	NotificationCarouselWorker bool
	BootstrapAdminUser         string
	BootstrapAdminPass         string
	BootstrapAdminName         string

	// 注册防护配额。0 表示关闭该维度，用于「先观察再收紧」。
	RegAttempts10Min    int
	RegIPHourly         int
	RegIPDaily          int
	RegDeviceDaily      int
	RegGlobalDaily      int
	RegHoneypotBanHours int
	// RegistrationAddr 是注册接口的独立监听地址（例如 ":28802"）。
	// 配了就在这个端口上只开放注册接口并关闭 keep-alive，便于四层代理按连接数限速；
	// 留空表示不单独开端口，注册仍走主服务。
	RegistrationAddr string
	// LoginTicketAddr 是登录取票 WS 的独立监听地址（默认 ":28806"）。
	// 只挂 /api/game/login-ticket-ws，与注册/改密的 28802 完全隔离。
	LoginTicketAddr string
	// 注册安全通道（WS）与旧 HTTP 接口开关。新版本只走 WS；HTTP 默认关闭，
	// 避免攻击者绕过通道直接 POST。
	RegWSEnabled   bool
	RegHTTPEnabled bool
	// 邀请码是否必填。默认 false：任意注册；填了仍然校验并归属上级。
	RegInvitationRequired bool
	// 服务端长期签名密钥：优先用 XUAN_REG_SERVER_KEY（base64 PKCS8），
	// 否则从 XUAN_REG_SERVER_KEY_FILE 读取；都没有时启动生成临时密钥（仅开发）。
	RegServerKey     string
	RegServerKeyFile string
	// attestation 模式：off / optional / required。
	RegAttestMode string
	// Android Key Attestation 校验所需的包名与签名证书 SHA-256（逗号分隔多证书）。
	RegAndroidPackage         string
	RegClientSecrets          string
	RegAndroidSignatureSHA256 string
	// RegIOSReceiptBundles 是 App Store 收据允许的 bundle id（可带 team 前缀，逗号分隔）。
	// 留空表示不校验 iOS 证明，iOS 注册继续走 harden 放行。
	RegIOSReceiptBundles string
	// 人工确认校验器已在真机验证通过后才置 true；避免配置了包名/证书就自动解锁“强制”。
	RegAttestVerifierReady bool
	// 设备公钥配额：window 小时内最多 limit 个成功注册。
	// 后台 mgr_platform_setting 优先，env 只作为缺省兜底。
	RegDevicePubLimit       int
	RegDevicePubWindowHours int
	// 多因子指纹聚合：同一指纹窗口内可注册的设备数上限；0 表示不限制。
	RegFingerprintLimit int
	// RegFingerprintWindowHours 是上面窗口的小时数，默认 24。
	RegFingerprintWindowHours int
	// PoW 难度（前导 0 位数），默认 16。
	RegPowDifficulty int
	// RegUnattestedPowDifficulty 是无法做硬件设备证明的平台（iOS/网页等）使用的 PoW 难度。
	// 这类平台服务端拿不到可验证的硬件证据，只能靠提高单位账号成本压住批量注册。
	RegUnattestedPowDifficulty int

	// PayBaseURL 是玩家付款链接的对外域名（只到域名/端口，不含路径），
	// 留空则用后台自己所在的域名；后台在「网页支付 → 付款链接域名」里改的值优先。
	PayBaseURL string
	// PayPath 是玩家付款页与公开支付接口的路径前缀，默认 /pgw。
	// 刻意与后台的 /xuanmanager 分开：玩家拿到的链接里不该出现后台入口。
	PayPath string
	// ChatTicketKey 与 ChatTool 的 CHAT_DIRECT_TICKET_KEY 相同，用于签发短时 dc1 客服/语音票据。
	ChatTicketKey string
	// LoginTicketTTLSeconds 是 KBE 登录票据（lt1.*）的有效期秒数，默认 120。
	LoginTicketTTLSeconds int
	// LoginTicketDebugKey 是可选的 localhost 调试签发密钥（64 位 hex / 32 字节）。
	// 仅本地调试版（带 WEB_ONLY 调试密钥、构建后裁剪）能算 proof；留空=关闭调试签发。
	LoginTicketDebugKey string
}

func Load() (Config, error) {
	ttl, err := time.ParseDuration(env("XUAN_SESSION_TTL", "8h"))
	if err != nil || ttl < 30*time.Minute || ttl > 7*24*time.Hour {
		return Config{}, fmt.Errorf("XUAN_SESSION_TTL 必须在 30m 到 168h 之间")
	}

	secure, err := strconv.ParseBool(env("XUAN_COOKIE_SECURE", "false"))
	if err != nil {
		return Config{}, fmt.Errorf("XUAN_COOKIE_SECURE 必须是 true 或 false")
	}

	carouselWorker, err := strconv.ParseBool(env("XUAN_NOTIFICATION_CAROUSEL_WORKER", "false"))
	if err != nil {
		return Config{}, fmt.Errorf("XUAN_NOTIFICATION_CAROUSEL_WORKER 必须是 true 或 false")
	}

	// 数据库与应用分离部署时显式打开；默认关闭，保持「只允许本机数据库」的原有安全基线。
	allowRemoteDB, err := strconv.ParseBool(env("XUAN_DB_ALLOW_REMOTE", "false"))
	if err != nil {
		return Config{}, fmt.Errorf("XUAN_DB_ALLOW_REMOTE 必须是 true 或 false")
	}

	cfg := Config{
		HTTPAddr:                   env("XUAN_HTTP_ADDR", "127.0.0.1:8891"),
		StaticDir:                  env("XUAN_STATIC_DIR", "../web/dist"),
		CookieSecure:               secure,
		SessionTTL:                 ttl,
		DBHost:                     env("XUAN_DB_HOST", "127.0.0.1"),
		DBPort:                     env("XUAN_DB_PORT", "3306"),
		DBName:                     env("XUAN_DB_NAME", "webcm"),
		DBUser:                     strings.TrimSpace(os.Getenv("XUAN_DB_USER")),
		DBPassword:                 os.Getenv("XUAN_DB_PASSWORD"),
		GameDBHost:                 env("XUAN_GAME_DB_HOST", "127.0.0.1"),
		GameDBPort:                 env("XUAN_GAME_DB_PORT", "3306"),
		GameDBName:                 env("XUAN_GAME_DB_NAME", "kbedm"),
		GameDBUser:                 strings.TrimSpace(os.Getenv("XUAN_GAME_DB_USER")),
		GameDBPassword:             os.Getenv("XUAN_GAME_DB_PASSWORD"),
		GameAdminURL:               env("XUAN_GAME_ADMIN_URL", "http://127.0.0.1:8890"),
		ServiceToken:               strings.TrimSpace(os.Getenv("XUAN_SERVICE_TOKEN")),
		GameMode:                   strings.ToLower(env("XUAN_GAME_MODE", "club")),
		GameExchangeSign:           strings.TrimSpace(os.Getenv("XUAN_GAME_EXCHANGE_SIGN")),
		CredentialKey:              strings.TrimSpace(os.Getenv("XUAN_CREDENTIAL_KEY")),
		PayBaseURL:                 strings.TrimRight(strings.TrimSpace(os.Getenv("XUAN_PAY_BASE_URL")), "/"),
		NotificationCarouselWorker: carouselWorker,
		BootstrapAdminUser:         strings.TrimSpace(os.Getenv("XUAN_BOOTSTRAP_ADMIN_USERNAME")),
		BootstrapAdminPass:         os.Getenv("XUAN_BOOTSTRAP_ADMIN_PASSWORD"),
		BootstrapAdminName:         env("XUAN_BOOTSTRAP_ADMIN_NAME", "超级管理员"),

		// 单 IP 一小时/一天最多成功注册几个号；同设备 24 小时几个；全服一天总量兜底。
		// 默认只开 IP 两档：一个 IP 一小时注册 20 个号已经明显不正常，而网吧/同一 WiFi
		// 短时间多人注册也很少到 20。设备维度和全局兜底默认关闭，等真被打时
		// 再用环境变量打开，避免误伤正常玩家。
		RegAttempts10Min:          envInt("XUAN_REG_ATTEMPTS_10MIN", 20),
		RegIPHourly:               envInt("XUAN_REG_IP_HOURLY", 20),
		RegIPDaily:                envInt("XUAN_REG_IP_DAILY", 20),
		RegDeviceDaily:            envInt("XUAN_REG_DEVICE_DAILY", 0),
		RegGlobalDaily:            envInt("XUAN_REG_GLOBAL_DAILY", 0),
		RegFingerprintLimit:       envInt("XUAN_REG_FINGERPRINT_LIMIT", 0),
		RegFingerprintWindowHours: envInt("XUAN_REG_FINGERPRINT_HOURS", 24),
		RegHoneypotBanHours:       envInt("XUAN_REG_HONEYPOT_BAN_HOURS", 24),
		RegistrationAddr:          strings.TrimSpace(env("XUAN_REGISTRATION_ADDR", "")),
		LoginTicketAddr:           strings.TrimSpace(env("XUAN_LOGIN_TICKET_ADDR", ":28806")),
	}
	regWS, err := envBool("XUAN_REG_WS_ENABLED", true)
	if err != nil {
		return Config{}, err
	}
	regHTTP, err := envBool("XUAN_REG_HTTP_ENABLED", false)
	if err != nil {
		return Config{}, err
	}
	regInvitation, err := envBool("XUAN_REG_INVITATION_REQUIRED", false)
	if err != nil {
		return Config{}, err
	}
	cfg.RegWSEnabled = regWS
	cfg.RegHTTPEnabled = regHTTP
	cfg.RegInvitationRequired = regInvitation
	cfg.RegServerKey = strings.TrimSpace(os.Getenv("XUAN_REG_SERVER_KEY"))
	cfg.ChatTicketKey = strings.TrimSpace(os.Getenv("XUAN_CHAT_TICKET_KEY"))
	cfg.RegServerKeyFile = env("XUAN_REG_SERVER_KEY_FILE", "/www/.xuanmanager/reg_server_key")
	cfg.RegAttestMode = strings.ToLower(strings.TrimSpace(env("XUAN_REG_ATTEST_MODE", "optional")))
	cfg.RegAndroidPackage = strings.TrimSpace(os.Getenv("XUAN_REG_ANDROID_PACKAGE"))
	cfg.RegClientSecrets = strings.TrimSpace(os.Getenv("XUAN_REG_CLIENT_SECRETS"))
	cfg.RegAndroidSignatureSHA256 = strings.TrimSpace(os.Getenv("XUAN_REG_ANDROID_SIGNATURE_SHA256"))
	cfg.RegIOSReceiptBundles = strings.TrimSpace(os.Getenv("XUAN_REG_IOS_RECEIPT_BUNDLES"))
	verifierReady, err := envBool("XUAN_REG_ATTEST_VERIFIER_READY", false)
	if err != nil {
		return Config{}, err
	}
	cfg.RegAttestVerifierReady = verifierReady
	cfg.RegDevicePubLimit = envInt("XUAN_REG_DEVICE_PUB_LIMIT", 2)
	cfg.RegDevicePubWindowHours = envInt("XUAN_REG_DEVICE_PUB_WINDOW_HOURS", 1)
	cfg.RegPowDifficulty = envInt("XUAN_REG_POW_DIFFICULTY", 16)
	// 默认 0 表示与常规难度一致：客户端 PoW 是同步纯 JS 实现，难度每加 1 位耗时翻倍，
	// 20 位在 iOS(JSC) 上会把主线程卡死几十秒，表现为「正在建立安全连接」不动。
	cfg.RegUnattestedPowDifficulty = envInt("XUAN_REG_UNATTESTED_POW_DIFFICULTY", 0)
	cfg.LoginTicketTTLSeconds = envInt("XUAN_LOGIN_TICKET_TTL_SECONDS", 120)
	if cfg.LoginTicketTTLSeconds < 30 || cfg.LoginTicketTTLSeconds > 600 {
		return Config{}, fmt.Errorf("XUAN_LOGIN_TICKET_TTL_SECONDS 必须在 30 到 600 秒之间")
	}
	cfg.LoginTicketDebugKey = strings.ToLower(strings.TrimSpace(os.Getenv("XUAN_LOGIN_TICKET_DEBUG_KEY")))
	if cfg.LoginTicketDebugKey != "" {
		if len(cfg.LoginTicketDebugKey) != 64 {
			return Config{}, fmt.Errorf("XUAN_LOGIN_TICKET_DEBUG_KEY 必须是 64 位十六进制")
		}
		for _, ch := range cfg.LoginTicketDebugKey {
			if !((ch >= '0' && ch <= '9') || (ch >= 'a' && ch <= 'f')) {
				return Config{}, fmt.Errorf("XUAN_LOGIN_TICKET_DEBUG_KEY 必须是 64 位十六进制")
			}
		}
	}
	switch cfg.RegAttestMode {
	case "off", "optional", "required":
	default:
		return Config{}, fmt.Errorf("XUAN_REG_ATTEST_MODE 必须是 off、optional 或 required")
	}
	if cfg.RegPowDifficulty < 0 || cfg.RegPowDifficulty > 28 {
		return Config{}, fmt.Errorf("XUAN_REG_POW_DIFFICULTY 必须在 0 到 28 之间")
	}
	if cfg.RegUnattestedPowDifficulty < 0 || cfg.RegUnattestedPowDifficulty > 28 {
		return Config{}, fmt.Errorf("XUAN_REG_UNATTESTED_POW_DIFFICULTY 必须在 0 到 28 之间")
	}
	if cfg.RegDevicePubLimit < 0 || cfg.RegDevicePubWindowHours < 0 {
		return Config{}, fmt.Errorf("XUAN_REG_DEVICE_PUB_LIMIT / XUAN_REG_DEVICE_PUB_WINDOW_HOURS 不能为负数")
	}

	if cfg.DBUser == "" || cfg.DBPassword == "" {
		return Config{}, fmt.Errorf("必须通过运行环境提供 XUAN_DB_USER 和 XUAN_DB_PASSWORD")
	}
	if cfg.DBHost != "127.0.0.1" && cfg.DBHost != "localhost" {
		if err := validateRemoteDBHost("XUAN_DB_HOST", cfg.DBHost, allowRemoteDB); err != nil {
			return Config{}, err
		}
	}
	if cfg.DBName != "webcm" {
		return Config{}, fmt.Errorf("XUAN_DB_NAME 必须是 webcm")
	}
	if cfg.GameDBUser == "" || cfg.GameDBPassword == "" {
		return Config{}, fmt.Errorf("必须通过运行环境提供 XUAN_GAME_DB_USER 和 XUAN_GAME_DB_PASSWORD")
	}
	if cfg.GameDBHost != "127.0.0.1" && cfg.GameDBHost != "localhost" {
		if err := validateRemoteDBHost("XUAN_GAME_DB_HOST", cfg.GameDBHost, allowRemoteDB); err != nil {
			return Config{}, err
		}
	}
	if cfg.GameDBName != "kbedm" {
		return Config{}, fmt.Errorf("XUAN_GAME_DB_NAME 必须是 kbedm")
	}
	if err := validateGameAdminURL(cfg.GameAdminURL); err != nil {
		return Config{}, err
	}
	if err := validateGameMode(cfg.GameMode); err != nil {
		return Config{}, err
	}
	if cfg.ServiceToken != "" && len(cfg.ServiceToken) < 32 {
		return Config{}, fmt.Errorf("XUAN_SERVICE_TOKEN 至少需要 32 个字符")
	}
	// 机器人登录密码的落库密钥：优先 XUAN_CREDENTIAL_KEY，没配就退到数据库口令。
	// 退到数据库口令是为了让已有部署不额外加环境变量也能用；更换任一来源都会让旧密文解不开。
	if cfg.CredentialKey == "" {
		cfg.CredentialKey = cfg.DBPassword
	}
	payPath, err := normalizePayPath(env("XUAN_PAY_PATH", "/pgw"))
	if err != nil {
		return Config{}, err
	}
	cfg.PayPath = payPath
	return cfg, nil
}

// validateRemoteDBHost 在 XUAN_DB_ALLOW_REMOTE=true 时放行局域网私有地址，
// 其余情况保持原有「只允许本机」限制，避免把公网地址误配成数据库主机。
func validateRemoteDBHost(name, host string, allowRemote bool) error {
	if !allowRemote {
		return fmt.Errorf("%s 只允许 127.0.0.1 或 localhost；数据库分离部署请显式设置 XUAN_DB_ALLOW_REMOTE=true", name)
	}
	ip := net.ParseIP(host)
	if ip == nil || !ip.IsPrivate() {
		return fmt.Errorf("%s 在 XUAN_DB_ALLOW_REMOTE=true 时只允许局域网私有地址（10.x / 172.16-31.x / 192.168.x）", name)
	}
	return nil
}

// normalizePayPath 校验玩家付款页的路径前缀：只允许小写字母、数字、下划线和短横线，
// 并且不能占用后台或接口已使用的段，避免把后台入口又暴露回玩家链接里。
func normalizePayPath(raw string) (string, error) {
	value := strings.Trim(strings.TrimSpace(raw), "/")
	if value == "" {
		value = "pgw"
	}
	if len(value) < 2 || len(value) > 32 {
		return "", fmt.Errorf("XUAN_PAY_PATH 需要 2~32 个字符")
	}
	for _, r := range value {
		if !(r >= 'a' && r <= 'z') && !(r >= '0' && r <= '9') && r != '_' && r != '-' {
			return "", fmt.Errorf("XUAN_PAY_PATH 只能用小写字母、数字、下划线和短横线")
		}
	}
	switch value {
	case "xuanmanager", "api", "up", "chattool", "audio":
		return "", fmt.Errorf("XUAN_PAY_PATH 不能占用已有的路径段 %q", value)
	}
	return "/" + value, nil
}

func validateGameAdminURL(raw string) error {
	parsed, err := url.Parse(raw)
	if err != nil || parsed.Scheme != "http" || parsed.User != nil || parsed.RawQuery != "" || parsed.Fragment != "" {
		return fmt.Errorf("XUAN_GAME_ADMIN_URL 必须是服务器本机 HTTP 地址")
	}
	if parsed.Hostname() != "127.0.0.1" && parsed.Hostname() != "localhost" {
		return fmt.Errorf("XUAN_GAME_ADMIN_URL 只允许 127.0.0.1 或 localhost")
	}
	if parsed.Port() != "8890" || (parsed.Path != "" && parsed.Path != "/") {
		return fmt.Errorf("XUAN_GAME_ADMIN_URL 必须使用本机 8890 端口且不能包含路径")
	}
	return nil
}

func validateGameMode(mode string) error {
	if mode != "club" && mode != "standard" {
		return fmt.Errorf("XUAN_GAME_MODE 必须是 club 或 standard")
	}
	return nil
}

func (c Config) MySQLDSN() string {
	return mysqlDSN(c.DBUser, c.DBPassword, c.DBHost, c.DBPort, c.DBName)
}

func (c Config) GameMySQLDSN() string {
	return mysqlDSN(c.GameDBUser, c.GameDBPassword, c.GameDBHost, c.GameDBPort, c.GameDBName)
}

func mysqlDSN(user, password, host, port, name string) string {
	mc := mysql.NewConfig()
	mc.User = user
	mc.Passwd = password
	mc.Net = "tcp"
	mc.Addr = host + ":" + port
	mc.DBName = name
	mc.ParseTime = true
	// 固定用北京时间解释库里的 DATETIME：MySQL 会话时区为 SYSTEM（Asia/Shanghai），
	// 库里 DATETIME、NOW()、CURRENT_TIMESTAMP、FROM_UNIXTIME() 存的都是北京时间墙上时间，
	// 因此 SQL 里不得再叠加 +8 小时，这里也不能用 time.Local。
	mc.Loc = beijingLocation
	mc.Timeout = 5 * time.Second
	mc.ReadTimeout = 10 * time.Second
	mc.WriteTimeout = 10 * time.Second
	mc.Collation = "utf8mb4_unicode_ci"
	return mc.FormatDSN()
}

func env(name, fallback string) string {
	if value := strings.TrimSpace(os.Getenv(name)); value != "" {
		return value
	}
	return fallback
}

// envInt 读整数配置：非法值或负数静默回退到默认值，避免一个笔误让服务起不来。
func envInt(name string, fallback int) int {
	raw := strings.TrimSpace(os.Getenv(name))
	if raw == "" {
		return fallback
	}
	value, err := strconv.Atoi(raw)
	if err != nil || value < 0 {
		return fallback
	}
	return value
}

func envBool(name string, fallback bool) (bool, error) {
	raw := strings.TrimSpace(os.Getenv(name))
	if raw == "" {
		return fallback, nil
	}
	value, err := strconv.ParseBool(raw)
	if err != nil {
		return false, fmt.Errorf("%s 必须是 true 或 false", name)
	}
	return value, nil
}
