package api

import (
	"context"
	"crypto/ecdsa"
	"database/sql"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log/slog"
	"net"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"sync"
	"time"

	"xuanmanager/internal/config"
	"xuanmanager/internal/regattest"
	"xuanmanager/internal/security"
)

const (
	sessionCookie = "xuan_session"
	csrfCookie    = "xuan_csrf"
)

type contextKey string

const principalKey contextKey = "xuan-principal"

type Server struct {
	db                     *sql.DB
	gameDB                 *sql.DB
	cfg                    config.Config
	mux                    *http.ServeMux
	logger                 *slog.Logger
	registrationLimiter    *registrationRateLimiter
	registrationGuard      *registrationGuard
	registrationSaltGate   *saltGate
	passwordAccountLimiter *passwordAttemptLimiter
	passwordIPLimiter      *passwordAttemptLimiter
	gameHTTPClient         httpDoer
	platformRevenueSem     chan struct{}
	totpKey                []byte

	// 注册安全通道：长期签名密钥、公钥（客户端 pin）、并发闸门。
	regSigner    *ecdsa.PrivateKey
	regServerPub string
	regConnSem   chan struct{}
	// 改密通道独立配额：与注册分开，互不挤占。
	pwdConnSem chan struct{}
	// 登录取票独立配额：与改密/客服票据分开，支持全服集中登录且互不挤占。
	loginTicketConnSem       chan struct{}
	loginTicketHandshakeGate *tokenBucket
	loginTicketUserRate      *keyedTokenBucket
	// 验证码 WS 独立配额：短连接取码，容量按开服峰值设置。
	captchaConnSem chan struct{}
	// WS 握手尝试限速：高防后无法取得真实客户端 IP，只用全局限速桶。
	regHandshakeGate     *tokenBucket
	pwdHandshakeGate     *tokenBucket
	captchaHandshakeGate *tokenBucket
	androidAttest        *regattest.AndroidVerifier
	androidAttestMu      sync.Mutex
	androidAttestKey     string
	// iOS App Store / TestFlight 收据校验器（App Attest 不可用时的降级路径）。
	iosReceipt    *regattest.ReceiptVerifier
	iosReceiptMu  sync.Mutex
	iosReceiptKey string
	// 仅测试用：替换注册落库，验证 WS 全链路。
	regCreateOverride func(context.Context, gameRegistrationRequest, string, string, string) registrationOutcome

	// 注册滑动验证码：一次一码，内存存储，定期清理。
	captcha *captchaStore
	// 验证码接口是全匿名的，渲染前先过全局令牌桶与并发闸门。
	captchaGate *tokenBucket
	captchaSem  chan struct{}

	// 平台开关缓存（mgr_platform_setting），避免每条注册都查库。
	settingMu       sync.Mutex
	settingValues   map[string]string
	settingLoadedAt time.Time

	// 游戏服 union_manage 列是否已部署；只在首次查询时探测一次，避免每条玩家列表都查 information_schema。
	manageScopeColumnMu      sync.Mutex
	manageScopeColumnChecked bool
	manageScopeColumnOK      bool

	// 游戏服靓号表是否已建；未建时玩家列表降级为不显示靓号，避免整页报错。
	prettyTableMu        sync.Mutex
	prettyTableChecked   bool
	prettyTableOK        bool
	prettyTableNextCheck time.Time

	// club_history_info 的时间列布局（date 是否已含时间 / 是否有独立 time 列），只探测一次。
	clubHistoryTimeMu      sync.Mutex
	clubHistoryTimeChecked bool
	clubHistoryTimeExpr    string

	// 让座令牌：同一房间同一轮最多批准一台机器人让座（防止各自调度导致全员离桌）。
	roomYieldMu     sync.Mutex
	roomYieldTokens map[string]time.Time
}

type handlerFunc func(http.ResponseWriter, *http.Request, principal)

func New(db *sql.DB, cfg config.Config, logger *slog.Logger) http.Handler {
	return NewWithGameDB(db, db, cfg, logger)
}

func NewWithGameDB(db, gameDB *sql.DB, cfg config.Config, logger *slog.Logger, shared ...*SharedPasswordLimiters) http.Handler {
	s := newServer(db, gameDB, cfg, logger, shared...)
	s.routes()
	return s.securityHeaders(s.mux)
}

// NewRegistrationOnly 只挂注册接口，供独立端口使用。
//
// 该端口直接对外、不经过反向代理，所以调用方要同时关闭 keep-alive：
// 四层代理只能看到 TCP 连接，看不到 HTTP 请求，只有让「一次注册 = 一条连接」，
// 代理侧按「单 IP 连接数」限速才等价于按「注册次数」限速。
func NewRegistrationOnly(db, gameDB *sql.DB, cfg config.Config, logger *slog.Logger, shared ...*SharedPasswordLimiters) http.Handler {
	s := newServer(db, gameDB, cfg, logger, shared...)
	mux := http.NewServeMux()
	// 这个端口是直连的，不经过 Caddy 的 /xuanmanager 前缀剥离，
	// 所以两种路径都要挂：带前缀（客户端实际请求）和不带前缀（与主服务保持一致）。
	for _, prefix := range []string{"", "/xuanmanager"} {
		mux.HandleFunc("GET "+prefix+"/api/game/registration-config", s.handleRegistrationConfig)
		mux.HandleFunc("GET "+prefix+"/api/game/registration-captcha", s.handleRegistrationCaptcha)
		mux.HandleFunc("OPTIONS "+prefix+"/api/game/registrations", s.handleRegistrationOptions)
		mux.HandleFunc("POST "+prefix+"/api/game/registrations", s.handleCreateGameRegistration)
		mux.HandleFunc("GET "+prefix+"/api/game/reg-server-key", s.handleRegistrationServerKey)
		if cfg.RegWSEnabled {
			mux.HandleFunc("GET "+prefix+"/api/game/reg-ws", s.handleRegistrationWS)
			// 注册验证码改由加密 WS 签发，HTTP 取码入口已关闭。
			mux.HandleFunc("GET "+prefix+"/api/game/captcha-ws", s.handleCaptchaWS)
			// 改密安全通道：与注册共用握手与加密，避免交易密码走明文 HTTP。
			mux.HandleFunc("GET "+prefix+"/api/game/pwd-ws", s.handlePasswordWS)
			// 过渡兼容：仍发布在 28802 的旧客户端（8.0.37 及以前）继续可取票；
			// 新客户端走独立 28806 端口，待旧包淘汰后可删除本行。
			mux.HandleFunc("GET "+prefix+"/api/game/login-ticket-ws", s.handleLoginTicketWS)
		}
	}
	// 验证码清理：进程退出即结束，无需外部生命周期管理。
	go s.captchaJanitor()
	// 启动时输出一次注册策略，便于运维核对后台配置是否与预期一致。
	s.registrationPolicySnapshot()
	return s.securityHeaders(mux)
}

// NewLoginTicketOnly 只开放登录取票 WS，监听独立端口（默认 :28806）。
// 与注册/改密的注册端口分开：登录高峰不会挤占改密/客服票据，也便于单独做高防与容量扩展。
func NewLoginTicketOnly(db, gameDB *sql.DB, cfg config.Config, logger *slog.Logger, shared ...*SharedPasswordLimiters) http.Handler {
	s := newServer(db, gameDB, cfg, logger, shared...)
	mux := http.NewServeMux()
	for _, prefix := range []string{"", "/xuanmanager"} {
		mux.HandleFunc("GET "+prefix+"/api/game/login-ticket-ws", s.handleLoginTicketWS)
	}
	return s.securityHeaders(mux)
}

// SharedPasswordLimiters 让同一进程内的主后台、28802 注册/改密服务、28806 独立取票服务
// 共用同一组密码失败/限流封禁计数器：取票锁能在后台列表看到并手动解除，不会各自维护一份。
type SharedPasswordLimiters struct {
	account *passwordAttemptLimiter
	client  *passwordAttemptLimiter
}

func NewSharedPasswordLimiters() *SharedPasswordLimiters {
	return &SharedPasswordLimiters{
		account: newPasswordAttemptLimiter(5, time.Hour, 10*time.Minute),
		client:  newPasswordAttemptLimiter(20, time.Hour, 10*time.Minute),
	}
}

func newServer(db, gameDB *sql.DB, cfg config.Config, logger *slog.Logger, shared ...*SharedPasswordLimiters) *Server {
	// 尝试次数限流（防连点）。做成配置项，调参不用重新发二进制。
	// 显式配 0 表示关闭：高防接入后源 IP 统一为节点地址，按 IP 限流会误伤整节点玩家。
	attemptsPer10Min := cfg.RegAttempts10Min
	if attemptsPer10Min < 0 {
		attemptsPer10Min = 0
	}
	accountLimiter := newPasswordAttemptLimiter(5, time.Hour, 10*time.Minute)
	clientLimiter := newPasswordAttemptLimiter(20, time.Hour, 10*time.Minute)
	if len(shared) > 0 && shared[0] != nil {
		accountLimiter = shared[0].account
		clientLimiter = shared[0].client
	}
	s := &Server{
		db:                  db,
		gameDB:              gameDB,
		cfg:                 cfg,
		mux:                 http.NewServeMux(),
		logger:              logger,
		registrationLimiter: newRegistrationRateLimiter(attemptsPer10Min, 10*time.Minute),
		registrationGuard:   newRegistrationGuard(db, cfg, logger),
		// 单设备每小时最多领 120 次证明盐：验证码与注册各消耗一次，
		// 约 60 次注册尝试，够正常重试；批量刷连接还有握手令牌桶兜底。
		registrationSaltGate: newSaltGate(120, time.Hour),
		// 玩家自助改密（改登录密码 / 改交易密码共用）：1 小时窗口内失败 5 次（IP 20 次）锁 10 分钟。
		// 锁时长从 30 分钟收到 10 分钟：玩家输错几次就被锁半小时，实际比密码错本身更劝退。
		passwordAccountLimiter: accountLimiter,
		passwordIPLimiter:      clientLimiter,
		gameHTTPClient:         &http.Client{Timeout: 6 * time.Second},
		platformRevenueSem:     make(chan struct{}, 1),
		totpKey:                security.DeriveTOTPKey(cfg.CredentialKey),
		captcha:                newCaptchaStore(),
	}
	// 全服日上限按「今日真实账号数」算：运营清理垃圾号后配额要能回落，
	// 不能用只增不减的注册事件流水。
	s.registrationGuard.globalCount = s.countTodayRegisteredAccounts
	s.regSigner, s.regServerPub = loadRegistrationSigner(cfg, logger)
	// 连接并发配额：注册提交与验证码取码都是短连接，按开服峰值放宽容量；
	// 真正的洪水由握手令牌桶、验证码令牌桶和并发渲染闸门共同压住。
	s.regConnSem = make(chan struct{}, 512)
	s.pwdConnSem = make(chan struct{}, 64)
	// 登录取票：容量按 2000+ 同时在线与集中重连设计；与改密/客服票据隔离。
	// 令牌桶只限制匿名握手速率，真正防刷在认证后按设备/账号限流（loginTicketUserRate）。
	s.loginTicketConnSem = make(chan struct{}, 4096)
	// 2000 人同时重登可一次性入桶（burst 2000），之后稳态 800 次/秒；并发闸门 4096。
	s.loginTicketHandshakeGate = newTokenBucket(800, 2000)
	s.loginTicketUserRate = newKeyedTokenBucket(0.5, 6, 10*time.Minute)
	s.captchaConnSem = make(chan struct{}, 512)
	// WS 取码：握手全服 300 次/秒（突发 600）。高防后无真实 IP，按全局计数。
	s.captchaHandshakeGate = newTokenBucket(300, 600)
	// 验证码签发：全服稳态 200 张/秒、突发 500 张，最多同时渲染 48 张。
	// 单张渲染约 0.6ms，正常开服洪峰能消化。
	s.captchaGate = newTokenBucket(200, 500)
	s.captchaSem = make(chan struct{}, 48)
	// WS 握手：注册 300 次/秒（突发 600），改密 8 次/秒（突发 16）。
	s.regHandshakeGate = newTokenBucket(300, 600)
	s.pwdHandshakeGate = newTokenBucket(8, 16)
	if cfg.RegAndroidPackage != "" && cfg.RegAndroidSignatureSHA256 != "" {
		verifier, err := regattest.NewAndroidVerifier(cfg.RegAndroidPackage, cfg.RegAndroidSignatureSHA256)
		if err != nil {
			if logger != nil {
				logger.Error("load Android attestation verifier failed", "error", err)
			}
		} else {
			s.androidAttest = verifier
		}
	}
	return s
}

func (s *Server) routes() {
	s.mux.HandleFunc("GET /api/health", s.handleHealth)
	// 推广落地页的公开只读接口：玩家浏览器直接请求，不登录、不带 Cookie。
	s.mux.HandleFunc("GET /api/public/promotion-links", s.handlePublicPromotionSiteLinks)
	// 游戏内「安全卫士」弹窗的公开只读配置：不登录、不带 Cookie。
	s.mux.HandleFunc("GET /api/game/security-guard", s.handlePublicSecurityGuard)
	// 游戏内「我的 → 秩序规则」弹窗的公开只读富文本：不登录、不带 Cookie。
	s.mux.HandleFunc("GET /api/game/persistent-rules", s.handlePublicPersistentRules)
	// 游戏内「伙牌举报」提交：公开接口，客户端直接请求，后台校验并扣钻后写入 kbedm.usr_report_info。
	s.mux.HandleFunc("OPTIONS /api/game/report-requests", s.handlePublicSubmitReportOptions)
	s.mux.HandleFunc("POST /api/game/report-requests", s.handlePublicSubmitReportRequest)
	s.mux.HandleFunc("POST /api/auth/login", s.handleLogin)
	s.mux.HandleFunc("POST /api/auth/login/totp", s.handleTOTPLogin)
	s.mux.Handle("GET /api/auth/totp/status", s.authorized("", false, s.handleTOTPStatus))
	s.mux.Handle("POST /api/auth/totp/setup", s.authorized("", true, s.handleTOTPSetup))
	s.mux.Handle("POST /api/auth/totp/confirm", s.authorized("", true, s.handleTOTPConfirm))
	s.mux.Handle("POST /api/auth/totp/disable", s.authorized("", true, s.handleTOTPDisable))
	s.mux.Handle("POST /api/auth/totp/recovery", s.authorized("", true, s.handleTOTPRegenerateRecovery))
	s.mux.Handle("POST /api/service/clubs/{clubId}/members/{userId}/gold", s.serviceAuthorized(s.handleServiceClubMemberGold))
	s.mux.Handle("GET /api/service/game-call-logs", s.serviceAuthorized(s.handleServiceGameCallLogs))
	// KBE 关闭防盗号开关（设置_防盗号_开关 anti_theft_on=0）后同步清除 XuanManager 的账号设备公钥绑定。
	s.mux.Handle("POST /api/service/account-device-binding/unbind", s.serviceAuthorized(s.handleServiceUnbindAccountDeviceBinding))
	// 注册接口已迁到独立端口（见 NewRegistrationOnly / XUAN_REGISTRATION_ADDR）。
	// 主服务保留这两个路径，但只返回明确的升级提示：
	// 旧客户端如果不升级会表现为「点了没反应」，给一句话比给 404 好排查。
	s.mux.HandleFunc("GET /api/game/registration-config", s.handleRegistrationConfig)
	s.mux.HandleFunc("GET /api/game/registration-captcha", s.handleRegistrationCaptcha)
	s.mux.Handle("GET /api/configuration/security", s.authorized("configuration.security.view", false, s.handleGetPlatformSecurity))
	s.mux.Handle("PUT /api/configuration/security", s.authorized("configuration.security.update", true, s.handleUpdatePlatformSecurity))
	// 热更限速网关轮询此接口取实时参数；handler 内部校验来源必须是本机。
	s.mux.HandleFunc("GET /api/internal/hotupd-config", s.handleHotupdateConfig)
	s.mux.HandleFunc("OPTIONS /api/game/registrations", s.handleRegistrationOptions)
	s.mux.HandleFunc("POST /api/game/registrations", s.handleRegistrationMoved)
	s.mux.HandleFunc("OPTIONS /api/game/change-login-password", s.handleChangePasswordOptions)
	s.mux.HandleFunc("POST /api/game/change-login-password", s.handleChangePlayerLoginPassword)
	s.mux.HandleFunc("OPTIONS /api/game/change-pay-password", s.handleChangePayPasswordOptions)
	s.mux.HandleFunc("POST /api/game/change-pay-password", s.handleChangePlayerPayPassword)
	s.mux.Handle("GET /api/auth/me", s.authorized("", false, s.handleMe))
	s.mux.Handle("POST /api/auth/logout", s.authorized("", true, s.handleLogout))
	s.mux.Handle("PUT /api/auth/password", s.authorized("", true, s.handleChangePassword))

	s.mux.Handle("GET /api/dashboard/summary", s.authorized("dashboard.view", false, s.handleDashboard))
	s.mux.Handle("GET /api/game/players", s.authorized("game.player.view", false, s.handleListPlayers))
	s.mux.Handle("GET /api/game/players/{playerId}/sensitive", s.authorized("game.player.view", false, s.handleGetPlayerSensitiveInfo))
	s.mux.Handle("GET /api/game/players/{playerId}/relations", s.authorized("game.player.view", false, s.handlePlayerRelations))
	s.mux.Handle("POST /api/game/players/{playerId}/password", s.authorized("game.player.reset_password", true, s.handleResetPlayerPassword))
	s.mux.Handle("POST /api/game/players/{playerId}/balance-adjustments", s.authorized("game.player.balance_adjust", true, s.handleAdjustPlayerBalance))
	s.mux.Handle("POST /api/game/players/{playerId}/club-gold-adjustments", s.authorized("game.player.balance_adjust", true, s.handleAdjustPlayerClubGold))
	s.mux.Handle("GET /api/game/players/stone-grants", s.authorized("game.player.grant_stone", false, s.handleListPlayerStoneGrants))
	s.mux.Handle("POST /api/game/players/{playerId}/stone-grants", s.authorized("game.player.grant_stone", true, s.handleGrantPlayerStone))
	s.mux.Handle("GET /api/game/players/manage-scope/options", s.authorized("game.player.manage_scope", false, s.handlePlayerManageScopeOptions))
	s.mux.Handle("POST /api/game/players/{playerId}/manage-scope", s.authorized("game.player.manage_scope", true, s.handleSetPlayerManageScope))
	s.mux.Handle("GET /api/game/players/{playerId}/clubs", s.authorized("game.player.view", false, s.handleGetPlayerClubs))
	s.mux.Handle("GET /api/game/players/{playerId}/line-points", s.authorized("game.player.view", false, s.handleGetPlayerLinePoints))
	s.mux.Handle("GET /api/game/players/{playerId}/clubs/{clubId}/subordinates", s.authorized("game.player.view", false, s.handleGetPlayerClubSubordinates))
	s.mux.Handle("GET /api/game/players/{playerId}/rooms", s.authorized("game.room_record.view", false, s.handlePlayerRoomHistory))
	// 靓号拆成两个独立入口：账号ID靓号（uid）与俱乐部邀请码靓号（invite），
	// 路由段写死类型、权限也按类型分开，避免只该管邀请码的角色去动玩家 ID 靓号。
	for _, kind := range []string{prettyKindUID, prettyKindInvite} {
		base := "/api/game/pretty-numbers/" + kind
		view := "game.pretty_no." + kind + ".view"
		manage := "game.pretty_no." + kind + ".manage"
		s.mux.Handle("GET "+base, s.authorized(view, false, s.handleListPrettyNumbers))
		s.mux.Handle("GET "+base+"/candidates", s.authorized(view, false, s.handlePrettyNumberCandidates))
		s.mux.Handle("POST "+base, s.authorized(manage, true, s.handleAddPrettyNumber))
		s.mux.Handle("POST "+base+"/{prettyNo}/bind", s.authorized(manage, true, s.handleBindPrettyNumber))
		s.mux.Handle("POST "+base+"/{prettyNo}/unbind", s.authorized(manage, true, s.handleUnbindPrettyNumber))
	}
	s.mux.Handle("GET /api/game/user-data/lookup", s.authorized("game.user_data.view", false, s.handleUserDataLookup))
	s.mux.Handle("GET /api/game/user-data/profile", s.authorized("game.user_data.view", false, s.handleUserDataProfile))
	s.mux.Handle("GET /api/game/user-data/records", s.authorized("game.user_data.view", false, s.handleUserDataRecords))
	s.mux.Handle("GET /api/game/clubs", s.authorized("game.club.view", false, s.handleListClubs))
	s.mux.Handle("GET /api/game/clubs/{clubId}", s.authorized("game.club.view", false, s.handleGetClub))
	s.mux.Handle("GET /api/game/clubs/{clubId}/earnings", s.authorized("game.club.view", false, s.handleClubEarnings))
	s.mux.Handle("POST /api/game/clubs/{clubId}/stone-pool-adjustments", s.authorized("game.club.stone_pool_adjust", true, s.handleAdjustClubStonePool))
	s.mux.Handle("PUT /api/game/clubs/{clubId}/dark-setting", s.authorized("game.club.dark_setting", true, s.handleSetClubDarkSetting))
	// 强制带入钻石：写「强制入座扣钻_俱乐部_<clubId>」，客户端据此锁死开房规则的同步带入钻石，
	// 游戏服在创建玩法与建房两处做强校验。
	s.mux.Handle("PUT /api/game/clubs/{clubId}/seat-stone-force", s.authorized("game.club.seat_stone_force", true, s.handleSetClubSeatStoneForce))
	s.mux.Handle("PUT /api/game/clubs/{clubId}/bf-chat", s.authorized("game.club.bf_chat", true, s.handleSetClubBFChat))
	// 大厅排行榜入口：独立俱乐部写「排行榜_俱乐部_<clubId>」，已入盟的俱乐部由联盟写
	// 「排行榜_联盟_<unionId>」，客户端用 查询_哈希_信息 读取后决定「发现」页按钮显隐。
	s.mux.Handle("PUT /api/game/clubs/{clubId}/leaderboard-entry", s.authorized("game.club.leaderboard_entry", true, s.handleSetClubLeaderboardEntry))
	s.mux.Handle("PUT /api/game/unions/{unionId}/leaderboard-entry", s.authorized("game.union.leaderboard_entry", true, s.handleSetUnionLeaderboardEntry))
	s.mux.Handle("GET /api/game/unions", s.authorized("game.union.view", false, s.handleListUnions))
	s.mux.Handle("GET /api/game/unions/{unionId}", s.authorized("game.union.view", false, s.handleGetUnion))
	s.mux.Handle("GET /api/game/unions/{unionId}/earnings", s.authorized("game.union.view", false, s.handleUnionEarnings))
	s.mux.Handle("POST /api/game/unions/{unionId}/quota-adjustments", s.authorized("game.union.quota_adjust", true, s.handleAdjustUnionQuota))
	s.mux.Handle("PUT /api/game/unions/{unionId}/dark-setting", s.authorized("game.union.dark_setting", true, s.handleSetUnionDarkSetting))
	// 联盟版强制带入钻石：写联盟总群主俱乐部的同一个 key。
	s.mux.Handle("PUT /api/game/unions/{unionId}/seat-stone-force", s.authorized("game.union.seat_stone_force", true, s.handleSetUnionSeatStoneForce))
	// 俱乐部长期不活跃成员清理：按俱乐部 / 联盟筛选超期未登录成员并踢出俱乐部。
	s.mux.Handle("GET /api/game/clubs/{clubId}/member-cleanup", s.authorized("game.club.view", false, s.handleGetClubMemberCleanup))
	s.mux.Handle("GET /api/game/clubs/{clubId}/member-cleanup/search", s.authorized("game.club.view", false, s.handleSearchClubMemberCleanup))
	s.mux.Handle("POST /api/game/clubs/{clubId}/member-cleanup/kick", s.authorized("game.club.member_kick", true, s.handleKickClubMemberCleanup))
	s.mux.Handle("GET /api/game/unions/{unionId}/member-cleanup", s.authorized("game.union.view", false, s.handleGetUnionMemberCleanup))
	// 俱乐部荣耀榜：一个 scope（联盟 / 独立俱乐部）一份配置，读写走游戏服
	// 异步_查询/设置_俱乐部_活动_配置；俱乐部与联盟共用同一对权限码。
	s.mux.Handle("GET /api/game/clubs/{clubId}/honor-rank", s.authorized("game.club_honor_rank.view", false, s.handleGetClubHonorRank))
	s.mux.Handle("PUT /api/game/clubs/{clubId}/honor-rank", s.authorized("game.club_honor_rank.manage", true, s.handleSetClubHonorRank))
	s.mux.Handle("GET /api/game/unions/{unionId}/honor-rank", s.authorized("game.club_honor_rank.view", false, s.handleGetUnionHonorRank))
	s.mux.Handle("PUT /api/game/unions/{unionId}/honor-rank", s.authorized("game.club_honor_rank.manage", true, s.handleSetUnionHonorRank))
	// 排行榜独立模块：历史活动留档 + 实时排名（排名按活动时间窗直读游戏库）。
	s.mux.Handle("GET /api/game/honor-rank/activities", s.authorized("game.honor_rank.view", false, s.handleListHonorRankActivities))
	s.mux.Handle("GET /api/game/honor-rank/scopes", s.authorized("game.honor_rank.view", false, s.handleHonorRankScopes))
	s.mux.Handle("POST /api/game/honor-rank/activities", s.authorized("game.honor_rank.manage", true, s.handleCreateHonorRankActivity))
	s.mux.Handle("PUT /api/game/honor-rank/activities/{id}", s.authorized("game.honor_rank.manage", true, s.handleUpdateHonorRankActivity))
	s.mux.Handle("GET /api/game/honor-rank/activities/{id}", s.authorized("game.honor_rank.view", false, s.handleGetHonorRankActivity))
	s.mux.Handle("GET /api/game/honor-rank/activities/{id}/ranking", s.authorized("game.honor_rank.view", false, s.handleHonorRankActivityRanking))
	s.mux.Handle("POST /api/game/honor-rank/activities/{id}/close", s.authorized("game.honor_rank.manage", true, s.handleCloseHonorRankActivity))
	s.mux.Handle("GET /api/game/agent-contributions/clubs/{clubId}/members", s.authorized("game.agent_contribution.view", false, s.handleAgentContributionMembers))
	s.mux.Handle("POST /api/game/agent-contributions/clubs/{clubId}/display-data", s.authorized("game.agent_contribution.view", false, s.handleAgentContributionDisplayData))
	s.mux.Handle("GET /api/game/agent-contributions/clubs/{clubId}/agents/{agentId}/rule", s.authorized("game.agent_contribution.view", false, s.handleAgentContributionRuleGet))
	s.mux.Handle("PUT /api/game/agent-contributions/clubs/{clubId}/agents/{agentId}/rule", s.authorized("game.agent_contribution.adjust", true, s.handleAgentContributionRuleSet))
	s.mux.Handle("DELETE /api/game/agent-contributions/clubs/{clubId}/agents/{agentId}/rule", s.authorized("game.agent_contribution.adjust", true, s.handleAgentContributionRuleReset))
	s.mux.Handle("GET /api/game/agent-contributions/clubs/{clubId}/agents/{agentId}/bonus-dark", s.authorized("game.agent_contribution.view", false, s.handleAgentContributionBonusDarkGet))
	s.mux.Handle("PUT /api/game/agent-contributions/clubs/{clubId}/agents/{agentId}/bonus-dark", s.authorized("game.agent_contribution.adjust", true, s.handleAgentContributionBonusDarkSet))
	s.mux.Handle("GET /api/game/player-optimization", s.authorized("game.player_optimization.view", false, s.handleListPlayerOptimizations))
	s.mux.Handle("GET /api/game/player-optimization/history", s.authorized("game.player_optimization.view", false, s.handleListPlayerOptimizationHistory))
	s.mux.Handle("GET /api/game/player-optimization/{playerId}", s.authorized("game.player_optimization.view", false, s.handleGetPlayerOptimization))
	s.mux.Handle("POST /api/game/player-optimization", s.authorized("game.player_optimization.create", true, s.handleCreatePlayerOptimization))
	s.mux.Handle("PUT /api/game/player-optimization/{playerId}", s.authorized("game.player_optimization.update", true, s.handleUpdatePlayerOptimization))
	s.mux.Handle("DELETE /api/game/player-optimization/{playerId}", s.authorized("game.player_optimization.delete", true, s.handleDeletePlayerOptimization))
	// 自动输赢平衡：8 条命令全部走游戏服 8890 /hall/command，后台不直连游戏库写入。
	// 分组下拉只读 kbedm.club_player_group_info（导入源），不参与任何写操作。
	s.mux.Handle("GET /api/game/auto-balance/config", s.authorized("game.auto_balance.view", false, s.handleGetAutoBalanceOverview))
	s.mux.Handle("PUT /api/game/auto-balance/config", s.authorized("game.auto_balance.config", true, s.handleSetAutoBalanceConfig))
	s.mux.Handle("GET /api/game/auto-balance/candidates", s.authorized("game.auto_balance.view", false, s.handleListAutoBalanceCandidates))
	s.mux.Handle("POST /api/game/auto-balance/execute", s.authorized("game.auto_balance.execute", true, s.handleExecuteAutoBalance))
	s.mux.Handle("GET /api/game/auto-balance/teams", s.authorized("game.auto_balance.view", false, s.handleListAutoBalanceTeams))
	s.mux.Handle("POST /api/game/auto-balance/teams/members", s.authorized("game.auto_balance.team", true, s.handleSetAutoBalanceMembers))
	s.mux.Handle("DELETE /api/game/auto-balance/teams/members", s.authorized("game.auto_balance.team", true, s.handleRemoveAutoBalanceMembers))
	s.mux.Handle("POST /api/game/auto-balance/teams/import", s.authorized("game.auto_balance.team", true, s.handleImportAutoBalanceTeams))
	s.mux.Handle("GET /api/game/auto-balance/groups", s.authorized("game.auto_balance.team", false, s.handleListAutoBalanceGroups))
	s.mux.Handle("GET /api/game/auto-balance/player", s.authorized("game.auto_balance.team", false, s.handleCheckAutoBalancePlayer))
	s.mux.Handle("GET /api/game/jackpot/agents", s.authorized("game.jackpot.view", false, s.handleJackpotAgents))
	s.mux.Handle("GET /api/game/club-perf/unions", s.authorized("game.club_perf.view", false, s.handleClubPerfUnions))
	s.mux.Handle("GET /api/game/club-perf/overview", s.authorized("game.club_perf.view", false, s.handleClubPerfOverview))
	s.mux.Handle("GET /api/game/club-perf/candidates", s.authorized("game.club_perf.view", false, s.handleClubPerfCandidates))
	s.mux.Handle("GET /api/game/club-perf/player", s.authorized("game.club_perf.view", false, s.handleClubPerfPlayer))
	s.mux.Handle("POST /api/game/club-perf/grant", s.authorized("game.club_perf.grant", true, s.handleClubPerfGrant))
	s.mux.Handle("GET /api/game/club-perf/scale", s.authorized("game.club_perf.view", false, s.handleGetClubPerfScale))
	s.mux.Handle("PUT /api/game/club-perf/scale", s.authorized("game.club_perf.config", true, s.handleUpdateClubPerfScale))
	s.mux.Handle("GET /api/game/agent-rewards", s.authorized("game.agent_reward.view", false, s.handlerRewardOverview))
	s.mux.Handle("GET /api/game/agent-rewards/unions", s.authorized("game.agent_reward.view", false, s.handlerRewardUnions))
	s.mux.Handle("GET /api/game/agent-rewards/summary", s.authorized("game.agent_reward.view", false, s.handlerRewardSummary))
	s.mux.Handle("POST /api/game/agent-rewards/sync", s.authorized("game.agent_reward.edit", true, s.handlerRewardSync))
	s.mux.Handle("GET /api/game/agent-rewards/candidates", s.authorized("game.agent_reward.view", false, s.handlerRewardCandidates))
	s.mux.Handle("POST /api/game/agent-rewards/select", s.authorized("game.agent_reward.edit", true, s.handlerRewardSelect))
	s.mux.Handle("GET /api/game/agent-rewards/lists", s.authorized("game.agent_reward.view", false, s.handlerRewardLists))
	s.mux.Handle("POST /api/game/agent-rewards/lists", s.authorized("game.agent_reward.edit", true, s.handlerRewardListSave))
	s.mux.Handle("POST /api/game/agent-rewards/lists/{id}/apply", s.authorized("game.agent_reward.edit", true, s.handlerRewardListApply))
	s.mux.Handle("DELETE /api/game/agent-rewards/lists/{id}", s.authorized("game.agent_reward.edit", true, s.handlerRewardListDelete))
	s.mux.Handle("POST /api/game/agent-rewards/members", s.authorized("game.agent_reward.edit", true, s.handlerRewardMemberAdd))
	s.mux.Handle("PUT /api/game/agent-rewards/plan", s.authorized("game.agent_reward.edit", true, s.handlerRewardSavePlan))
	s.mux.Handle("PUT /api/game/agent-rewards/amounts", s.authorized("game.agent_reward.edit", true, s.handlerRewardSaveAmounts))
	s.mux.Handle("POST /api/game/agent-rewards/allocate", s.authorized("game.agent_reward.edit", true, s.handlerRewardAllocate))
	s.mux.Handle("POST /api/game/agent-rewards/pay", s.authorized("game.agent_reward.pay", true, s.handlerRewardPay))
	s.mux.Handle("POST /api/game/agent-rewards/exclude", s.authorized("game.agent_reward.edit", true, s.handlerRewardExclude))
	s.mux.Handle("DELETE /api/game/agent-rewards/exclude/{agentId}", s.authorized("game.agent_reward.edit", true, s.handlerRewardExcludeRemove))
	s.mux.Handle("POST /api/game/agent-rewards/sub-accounts", s.authorized("game.agent_reward.configure", true, s.handlerRewardSubAdd))
	s.mux.Handle("DELETE /api/game/agent-rewards/sub-accounts/{agentId}/{subId}", s.authorized("game.agent_reward.configure", true, s.handlerRewardSubRemove))
	s.mux.Handle("GET /api/game/agent-rewards/ledger", s.authorized("game.agent_reward.view", false, s.handlerRewardLedger))
	s.mux.Handle("GET /api/game/agent-rewards/{agentId}/line", s.authorized("game.agent_reward.view", false, s.handlerRewardLine))
	s.mux.Handle("PUT /api/game/jackpot/agents/{playerId}", s.authorized("game.jackpot.configure", true, s.handleSetJackpotAgent))
	s.mux.Handle("GET /api/game/jackpot/report", s.authorized("game.jackpot.view", false, s.handleJackpotReport))
	s.mux.Handle("GET /api/game/agents", s.authorized("game.agent.view", false, s.handleListAgents))
	s.mux.Handle("GET /api/game/agents/{agentId}/relationship", s.authorized("game.agent.view", false, s.handleAgentRelationship))
	s.mux.Handle("GET /api/game/agents/{agentId}/children", s.authorized("game.agent.view", false, s.handleAgentChildren))
	s.mux.Handle("GET /api/game/agents/{agentId}/bonuses", s.authorized("game.agent.view", false, s.handleAgentBonuses))
	s.mux.Handle("GET /api/game/transactions", s.authorized("game.transaction.view", false, s.handleListTransactions))
	s.mux.Handle("GET /api/game/platform-revenue/summary", s.authorized("game.platform_revenue.view", false, s.handlePlatformRevenueSummary))
	s.mux.Handle("GET /api/game/platform-revenue/details", s.authorized("game.platform_revenue.view", false, s.handlePlatformRevenueDetails))
	s.mux.Handle("GET /api/configuration/platform-revenue/summary", s.authorized("game.platform_revenue.view", false, s.handlePlatformRevenueSummary))
	s.mux.Handle("GET /api/configuration/platform-revenue/details", s.authorized("game.platform_revenue.view", false, s.handlePlatformRevenueDetails))
	s.mux.Handle("GET /api/game/transaction-blacklist", s.authorized("game.transaction_blacklist.view", false, s.handleGetTransactionBlacklist))
	s.mux.Handle("POST /api/game/transaction-blacklist", s.authorized("game.transaction_blacklist.create", true, s.handleCreateTransactionBlacklist))
	s.mux.Handle("PUT /api/game/transaction-blacklist/status", s.authorized("game.transaction_blacklist.update", true, s.handleUpdateTransactionBlacklistStatus))
	s.mux.Handle("PUT /api/game/transaction-blacklist/{playerId}", s.authorized("game.transaction_blacklist.update", true, s.handleUpdateTransactionBlacklist))
	s.mux.Handle("DELETE /api/game/transaction-blacklist/{playerId}", s.authorized("game.transaction_blacklist.delete", true, s.handleDeleteTransactionBlacklist))
	s.mux.Handle("GET /api/game/room-records", s.authorized("game.room_record.view", false, s.handleRoomRecord))
	s.mux.Handle("GET /api/game/room-records/{roomId}/rounds/{round}", s.authorized("game.room_record.view", false, s.handleRoomRecordRound))
	s.mux.Handle("GET /api/game/report-requests", s.authorized("game.report_request.view", false, s.handleListReportRequests))
	s.mux.Handle("GET /api/game/report-requests/{id}", s.authorized("game.report_request.view", false, s.handleReportRequestDetail))
	s.mux.Handle("GET /api/game/bans", s.authorized("game.ban.view", false, s.handleListBannedPlayers))
	s.mux.Handle("GET /api/game/bans/public-config", s.authorized("game.ban.view", false, s.handleGetSecurityGuardConfig))
	s.mux.Handle("PUT /api/game/bans/public-config", s.authorized("game.ban.create", true, s.handleUpdateSecurityGuardConfig))
	s.mux.Handle("GET /api/game/bans/history", s.authorized("game.ban.view", false, s.handleListPlayerBanHistory))
	s.mux.Handle("GET /api/game/bans/rate-limits", s.authorized("game.ban.view", false, s.handleListPasswordRateLimits))
	s.mux.Handle("POST /api/game/bans/rate-limits/unlock", s.authorized("game.ban.remove", true, s.handleUnlockPasswordRateLimit))
	s.mux.Handle("POST /api/game/bans", s.authorized("game.ban.create", true, s.handleCreatePlayerBan))
	s.mux.Handle("POST /api/game/bans/{playerId}/unban", s.authorized("game.ban.remove", true, s.handleRemovePlayerBan))
	s.mux.Handle("GET /api/game/anti-theft", s.authorized("game.anti_theft.view", false, s.handleListAntiTheftAccounts))
	s.mux.Handle("POST /api/game/anti-theft/{playerId}/unbind", s.authorized("game.anti_theft.unbind", true, s.handleUnbindAntiTheftAccount))
	s.mux.Handle("GET /api/game/account-device-binding", s.authorized("game.anti_theft.view", false, s.handleAccountDeviceBindingStatus))
	s.mux.Handle("POST /api/game/account-device-binding/unbind", s.authorized("game.anti_theft.unbind", true, s.handleUnbindAccountDeviceBinding))
	// 兼容旧 iOS 专用管理路径（读取/解绑统一绑定表，Android 绑定也一并可见）。
	s.mux.Handle("GET /api/game/ios-device-binding", s.authorized("game.anti_theft.view", false, s.handleAccountDeviceBindingStatus))
	s.mux.Handle("POST /api/game/ios-device-binding/unbind", s.authorized("game.anti_theft.unbind", true, s.handleUnbindAccountDeviceBinding))
	s.mux.Handle("GET /api/admin/hall/rooms", s.superAuthorized("game.room_maintenance.view", false, s.handleListCurrentRooms))
	s.mux.Handle("GET /api/game/room-maintenance", s.superAuthorized("game.room_maintenance.view", false, s.handleListCurrentRooms))
	s.mux.Handle("GET /api/game/room-maintenance/rooms", s.superAuthorized("game.room_maintenance.view", false, s.handleListClubRooms))
	s.mux.Handle("GET /api/game/room-maintenance/options", s.superAuthorized("game.room_maintenance.view", false, s.handleRoomMaintenanceOptions))
	s.mux.Handle("POST /api/game/room-maintenance/robots/{robotId}/redirect", s.superAuthorized("game.room_maintenance.view", true, s.handleRedirectRoomRobot))
	s.mux.Handle("POST /api/game/room-maintenance/robots/redirect-batch", s.superAuthorized("game.room_maintenance.view", true, s.handleRedirectRoomRobotsBatch))
	s.mux.Handle("GET /api/configuration/announcement", s.authorized("configuration.announcement.view", false, s.handleGetGameAnnouncement))
	s.mux.Handle("PUT /api/configuration/announcement", s.authorized("configuration.announcement.update", true, s.handleUpdateGameAnnouncement))
	s.mux.Handle("GET /api/configuration/persistent-rules", s.authorized("configuration.persistent_rules.view", false, s.handleGetPersistentRules))
	s.mux.Handle("PUT /api/configuration/persistent-rules", s.authorized("configuration.persistent_rules.update", true, s.handleUpdatePersistentRules))
	s.mux.Handle("GET /api/configuration/notifications", s.authorized("configuration.notification.view", false, s.handleListGameNotifications))
	s.mux.Handle("POST /api/configuration/notifications", s.authorized("configuration.notification.send", true, s.handleSendGameNotification))
	s.mux.Handle("GET /api/configuration/notification-carousel", s.authorized("configuration.notification.view", false, s.handleGetNotificationCarousel))
	s.mux.Handle("PUT /api/configuration/notification-carousel", s.authorized("configuration.notification.carousel.update", true, s.handleUpdateNotificationCarousel))
	s.mux.Handle("GET /api/configuration/reward-pools", s.authorized("configuration.reward_pool.view", false, s.handleGetRewardPools))
	s.mux.Handle("PUT /api/configuration/reward-pools", s.authorized("configuration.reward_pool.update", true, s.handleUpdateRewardPools))
	s.mux.Handle("GET /api/configuration/reward-pools/controls", s.authorized("configuration.reward_pool.view", false, s.handleGetRewardPoolControls))
	s.mux.Handle("PUT /api/configuration/reward-pools/controls", s.authorized("configuration.reward_pool.update", true, s.handleUpdateRewardPoolControls))
	s.mux.Handle("GET /api/configuration/payments", s.authorized("configuration.payment.view", false, s.handleGetPaymentConfiguration))
	s.mux.Handle("PUT /api/configuration/payments", s.authorized("configuration.payment.update", true, s.handleUpdatePaymentConfiguration))
	s.mux.Handle("GET /api/configuration/activities", s.authorized("configuration.activity.view", false, s.handleGetActivityConfiguration))
	s.mux.Handle("PUT /api/configuration/activities", s.authorized("configuration.activity.update", true, s.handleUpdateActivityConfiguration))
	s.mux.Handle("GET /api/configuration/stone-consume", s.authorized("configuration.stone_consume.view", false, s.handleGetStoneConsumePrice))
	s.mux.Handle("PUT /api/configuration/stone-consume", s.authorized("configuration.stone_consume.update", true, s.handleUpdateStoneConsumePrice))
	s.mux.Handle("GET /api/configuration/club-seat-stone-ratio", s.authorized("configuration.stone_consume.view", false, s.handleGetClubSeatStoneRatio))
	s.mux.Handle("PUT /api/configuration/club-seat-stone-ratio", s.authorized("configuration.stone_consume.update", true, s.handleUpdateClubSeatStoneRatio))
	s.mux.Handle("GET /api/configuration/promotion-download", s.authorized("configuration.promotion_download.view", false, s.handleGetPromotionDownloadURL))
	s.mux.Handle("PUT /api/configuration/promotion-download", s.authorized("configuration.promotion_download.update", true, s.handleUpdatePromotionDownloadURL))
	// 推广落地站（/webhome/）的苹果/安卓跳转地址：后台可改，落地页每次打开实时读取。
	s.mux.Handle("GET /api/configuration/promotion-site-links", s.authorized("configuration.promotion_download.view", false, s.handleGetPromotionSiteLinks))
	s.mux.Handle("PUT /api/configuration/promotion-site-links", s.authorized("configuration.promotion_download.update", true, s.handleUpdatePromotionSiteLinks))
	s.mux.Handle("GET /api/configuration/global-settings", s.authorized("configuration.global_settings.view", false, s.handleListGlobalSettings))
	s.mux.Handle("PUT /api/configuration/global-settings/{settingId}", s.authorized("configuration.global_settings.update", true, s.handleUpdateGlobalSetting))
	s.mux.Handle("GET /api/users", s.authorized("user.view", false, s.handleListUsers))
	s.mux.Handle("GET /api/users/role-options", s.authorized("user.view", false, s.handleRoleOptions))
	s.mux.Handle("POST /api/users", s.authorized("user.create", true, s.handleCreateUser))
	s.mux.Handle("PUT /api/users/{id}", s.authorized("user.update", true, s.handleUpdateUser))
	s.mux.Handle("PUT /api/users/{id}/status", s.authorized("user.status", true, s.handleUserStatus))
	s.mux.Handle("PUT /api/users/{id}/password", s.authorized("user.reset_password", true, s.handleResetPassword))
	s.mux.Handle("POST /api/users/{id}/totp/reset", s.authorized("user.reset_totp", true, s.handleResetUserTOTP))

	s.mux.Handle("GET /api/roles", s.authorized("role.view", false, s.handleListRoles))
	s.mux.Handle("POST /api/roles", s.authorized("role.create", true, s.handleCreateRole))
	s.mux.Handle("PUT /api/roles/{id}", s.authorized("role.update", true, s.handleUpdateRole))
	s.mux.Handle("PUT /api/roles/{id}/permissions", s.authorized("role.assign_permissions", true, s.handleRolePermissions))

	s.mux.Handle("GET /api/modules", s.authorized("module.view", false, s.handleListModules))
	s.mux.Handle("POST /api/modules", s.authorized("module.create", true, s.handleCreateModule))
	s.mux.Handle("PUT /api/modules/{id}", s.authorized("module.update", true, s.handleUpdateModule))
	s.mux.Handle("GET /api/permissions", s.authorized("module.view", false, s.handleListPermissions))
	s.mux.Handle("GET /api/role-permissions", s.authorized("role.view", false, s.handleListPermissions))
	s.mux.Handle("POST /api/permissions", s.authorized("permission.create", true, s.handleCreatePermission))
	s.mux.Handle("PUT /api/permissions/{id}", s.authorized("permission.update", true, s.handleUpdatePermission))

	s.mux.Handle("GET /api/audit", s.authorized("audit.view", false, s.handleAuditList))
	s.mux.Handle("GET /api/system/game-logs", s.authorized("system.game_log.view", false, s.handleGameCallLogs))

	s.registerAutomationRoutes()
	s.registerPayRoutes()

	s.mux.HandleFunc("/", s.handleStatic)
}

func (s *Server) authorized(permission string, mutate bool, next handlerFunc) http.Handler {
	return s.authorizedAny([]string{permission}, mutate, next)
}

// serviceAuthorized 只接受本机直连（不经过 Caddy）的服务间请求，避免管理命令
// 通过公网 /xuanmanager/api/service 暴露。
func (s *Server) serviceAuthorized(next http.HandlerFunc) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if s.cfg.ServiceToken == "" {
			writeError(w, http.StatusServiceUnavailable, "SERVICE_DISABLED", "后台服务通道未启用")
			return
		}
		if strings.TrimSpace(r.Header.Get("X-Forwarded-For")) != "" || !loopbackRemote(r.RemoteAddr) {
			writeError(w, http.StatusForbidden, "SERVICE_FORBIDDEN", "后台服务通道只允许本机直连")
			return
		}
		auth := strings.TrimSpace(r.Header.Get("Authorization"))
		token := ""
		if len(auth) > 7 && strings.EqualFold(auth[:7], "bearer ") {
			token = strings.TrimSpace(auth[7:])
		}
		if !security.EqualToken(token, s.cfg.ServiceToken) {
			writeError(w, http.StatusUnauthorized, "SERVICE_UNAUTHORIZED", "后台服务令牌不正确")
			return
		}
		next(w, r)
	})
}

func loopbackRemote(remoteAddr string) bool {
	host, _, err := net.SplitHostPort(remoteAddr)
	if err != nil {
		host = remoteAddr
	}
	ip := net.ParseIP(strings.TrimSpace(host))
	return ip != nil && ip.IsLoopback()
}

func (s *Server) authorizedAny(permissions []string, mutate bool, next handlerFunc) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		p, err := s.authenticate(r)
		if err != nil {
			writeError(w, http.StatusUnauthorized, "UNAUTHORIZED", "登录已失效，请重新登录")
			return
		}
		allowed := len(permissions) == 0
		for _, permission := range permissions {
			if permission == "" || p.Can(permission) {
				allowed = true
				break
			}
		}
		if !allowed {
			writeError(w, http.StatusForbidden, "FORBIDDEN", "当前角色没有此操作权限")
			return
		}
		if mutate {
			if !sameOrigin(r) {
				writeError(w, http.StatusForbidden, "BAD_ORIGIN", "请求来源校验失败")
				return
			}
			if !security.EqualTokenHash(r.Header.Get("X-CSRF-Token"), p.CSRFHash) {
				writeError(w, http.StatusForbidden, "BAD_CSRF", "安全校验已失效，请刷新页面")
				return
			}
		}
		next(w, r.WithContext(context.WithValue(r.Context(), principalKey, p)), p)
	})
}

func (s *Server) superAuthorized(permission string, mutate bool, next handlerFunc) http.Handler {
	return s.authorized(permission, mutate, func(w http.ResponseWriter, r *http.Request, p principal) {
		if !p.IsSuper {
			writeError(w, http.StatusForbidden, "SUPER_ADMIN_ONLY", "房间维护仅超级管理员可以使用")
			return
		}
		next(w, r, p)
	})
}

func (s *Server) authenticate(r *http.Request) (principal, error) {
	cookie, err := r.Cookie(sessionCookie)
	if err != nil || len(cookie.Value) != 64 {
		return principal{}, errors.New("missing session")
	}
	tokenHash := security.HashToken(cookie.Value)
	var p principal
	var isSuper bool
	err = s.db.QueryRowContext(r.Context(), `SELECT
u.id, u.username, u.display_name, u.role_id, r.code, r.name, u.is_super, u.totp_enabled, sess.csrf_hash
FROM mgr_session sess
JOIN mgr_user u ON u.id = sess.user_id
JOIN mgr_role r ON r.id = u.role_id
WHERE sess.token_hash = ? AND sess.expires_at > NOW()
  AND u.status = 'enabled' AND r.status = 'enabled'`, tokenHash).Scan(
		&p.ID, &p.Username, &p.DisplayName, &p.RoleID, &p.RoleCode, &p.RoleName, &isSuper, &p.TOTPEnabled, &p.CSRFHash,
	)
	if err != nil {
		return principal{}, err
	}
	p.IsProtectedRoot = isProtectedRootIdentity(p.Username)
	p.IsSuper = isEffectiveSuper(isSuper, p.RoleCode)
	p.Permissions = map[string]bool{}
	query := `SELECT p.code FROM mgr_permission p WHERE p.status = 'enabled'`
	args := []any{}
	if !p.IsSuper {
		query = `SELECT p.code FROM mgr_role_permission rp
JOIN mgr_permission p ON p.id = rp.permission_id
WHERE rp.role_id = ? AND p.status = 'enabled'`
		args = append(args, p.RoleID)
	}
	rows, err := s.db.QueryContext(r.Context(), query, args...)
	if err != nil {
		return principal{}, err
	}
	defer rows.Close()
	for rows.Next() {
		var code string
		if err := rows.Scan(&code); err != nil {
			return principal{}, err
		}
		p.Permissions[code] = true
	}
	_, _ = s.db.ExecContext(r.Context(), "UPDATE mgr_session SET last_seen_at = NOW() WHERE token_hash = ?", tokenHash)
	return p, rows.Err()
}

func (s *Server) securityHeaders(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("X-Content-Type-Options", "nosniff")
		w.Header().Set("X-Frame-Options", "DENY")
		w.Header().Set("Referrer-Policy", "same-origin")
		w.Header().Set("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
		w.Header().Set("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'")
		next.ServeHTTP(w, r)
	})
}

func (s *Server) handleHealth(w http.ResponseWriter, r *http.Request) {
	// 健康检查只供本机 start.sh / 监控使用，公网不暴露服务存在与状态。
	if !isDirectLoopbackRequest(r) {
		writeError(w, http.StatusNotFound, "NOT_FOUND", "接口不存在")
		return
	}
	ctx, cancel := context.WithTimeout(r.Context(), 2*time.Second)
	defer cancel()
	if err := s.db.PingContext(ctx); err != nil {
		writeError(w, http.StatusServiceUnavailable, "DB_UNAVAILABLE", "数据库暂不可用")
		return
	}
	if err := s.gameDB.PingContext(ctx); err != nil {
		writeError(w, http.StatusServiceUnavailable, "GAME_DB_UNAVAILABLE", "游戏数据库暂不可用")
		return
	}
	writeData(w, http.StatusOK, map[string]any{"status": "ok", "service": "XuanManager"})
}

func (s *Server) handleStatic(w http.ResponseWriter, r *http.Request) {
	if strings.HasPrefix(r.URL.Path, "/api/") {
		writeError(w, http.StatusNotFound, "NOT_FOUND", "接口不存在")
		return
	}
	clean := filepath.Clean(strings.TrimPrefix(r.URL.Path, "/"))
	if clean == "." {
		clean = "index.html"
	}
	path := filepath.Join(s.cfg.StaticDir, clean)
	if info, err := os.Stat(path); err == nil && !info.IsDir() {
		http.ServeFile(w, r, path)
		return
	}
	http.ServeFile(w, r, filepath.Join(s.cfg.StaticDir, "index.html"))
}

func writeData(w http.ResponseWriter, status int, data any) {
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(map[string]any{"ok": true, "data": data})
}

func writeError(w http.ResponseWriter, status int, code, message string) {
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(map[string]any{
		"ok":    false,
		"error": map[string]string{"code": code, "message": message},
	})
}

func decodeJSON(w http.ResponseWriter, r *http.Request, dst any) bool {
	r.Body = http.MaxBytesReader(w, r.Body, 1<<20)
	decoder := json.NewDecoder(r.Body)
	decoder.DisallowUnknownFields()
	if err := decoder.Decode(dst); err != nil {
		writeError(w, http.StatusBadRequest, "INVALID_JSON", "请求内容格式不正确")
		return false
	}
	if err := decoder.Decode(&struct{}{}); err != io.EOF {
		writeError(w, http.StatusBadRequest, "INVALID_JSON", "请求只能包含一个 JSON 对象")
		return false
	}
	return true
}

func parseID(w http.ResponseWriter, r *http.Request) (int64, bool) {
	id, err := strconv.ParseInt(r.PathValue("id"), 10, 64)
	if err != nil || id <= 0 {
		writeError(w, http.StatusBadRequest, "INVALID_ID", "ID 不正确")
		return 0, false
	}
	return id, true
}

func pageParams(r *http.Request) (int, int) {
	page, _ := strconv.Atoi(r.URL.Query().Get("page"))
	size, _ := strconv.Atoi(r.URL.Query().Get("pageSize"))
	if page < 1 {
		page = 1
	}
	if size < 1 {
		size = 20
	}
	if size > 100 {
		size = 100
	}
	return page, size
}

func validStatus(value string) bool {
	return value == "enabled" || value == "disabled"
}

func sameOrigin(r *http.Request) bool {
	origin := r.Header.Get("Origin")
	if origin == "" {
		return true
	}
	u, err := url.Parse(origin)
	return err == nil && strings.EqualFold(u.Host, r.Host)
}

func clientIP(r *http.Request) string {
	host, _, err := net.SplitHostPort(r.RemoteAddr)
	if err != nil {
		host = r.RemoteAddr
	}
	remoteIP := net.ParseIP(strings.TrimSpace(host))
	if remoteIP != nil && remoteIP.IsLoopback() {
		forwarded := strings.Split(r.Header.Get("X-Forwarded-For"), ",")
		for i := len(forwarded) - 1; i >= 0; i-- {
			candidate := strings.TrimSpace(forwarded[i])
			if net.ParseIP(candidate) != nil {
				return candidate
			}
		}
	}
	return host
}

func (s *Server) audit(ctx context.Context, p *principal, action, targetType, targetID string, request, before, after any, resultCode int, resultMessage, ip string) {
	if s.db == nil {
		// 后台库不可用时审计写不进去，但不能让业务请求因为审计失败而崩。
		return
	}
	var operatorID any
	operatorName := ""
	if p != nil {
		operatorID = p.ID
		operatorName = p.Username
	}
	marshal := func(value any) any {
		if value == nil {
			return nil
		}
		body, err := json.Marshal(value)
		if err != nil {
			return fmt.Sprintf(`{"marshalError":%q}`, err.Error())
		}
		return string(body)
	}
	_, err := s.db.ExecContext(ctx, `INSERT INTO mgr_audit_log
(operator_id, operator_name, action, target_type, target_id, request_json, before_json, after_json, result_code, result_message, ip)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`, operatorID, operatorName, action, targetType, targetID,
		marshal(request), marshal(before), marshal(after), resultCode, resultMessage, ip)
	if err != nil {
		s.logger.Error("write audit log", "error", err, "action", action)
	}
}

// registrationPolicySnapshot 输出一次当前生效的注册安全策略，便于运维核对。
// 不含任何密钥内容，只报告「是否配置」和数量。
func (s *Server) registrationPolicySnapshot() {
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()
	attest := s.registrationAttestConfig(ctx)
	deviceLimit, deviceWindow := s.registrationDeviceLimit(ctx)
	stableLimit, stableWindow := s.registrationStableDeviceLimit(ctx)
	fpLimit, fpWindow := s.registrationFingerprintLimit(ctx)
	secrets, requireProof := s.registrationClientSecrets(ctx)
	packages, signatures := s.androidAttestCredentials(ctx)
	s.logger.Info("registration policy",
		"attest_mode", attest.Mode,
		"attest_android", attest.applies("android"),
		"attest_ios", attest.applies("ios"),
		"attest_fallback", attest.Fallback,
		"attest_rollout", attest.Rollout,
		"verifier_ready", attest.VerifierReady,
		"device_limit", deviceLimit, "device_window", deviceWindow.String(),
		"stable_limit", stableLimit, "stable_window", stableWindow.String(),
		"fingerprint_limit", fpLimit, "fingerprint_window", fpWindow.String(),
		"global_daily", s.registrationGlobalDailyLimit(ctx),
		"captcha", s.registrationCaptchaEnabled(ctx),
		"client_secrets", len(secrets), "require_proof", requireProof,
		"android_packages", packages,
		"android_signature_configured", strings.TrimSpace(signatures) != "")
}
