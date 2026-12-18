package api

import (
	"context"
	"database/sql"
	"errors"
	"net/http"
	"strings"
	"time"
	"unicode/utf8"

	"xuanmanager/internal/regsecure"
)

// 账号—设备公钥绑定：Android/iOS/网页调试共用同一张表、同一个账号绑定槽位。
// 同一账号只能绑定一台设备（一把持久 P-256 设备公钥）：
//   - iOS：Secure Enclave 持久私钥，无 App Attest，靠账号—设备绑定 + 密码 + 设备签名；
//   - Android：AndroidKeyStore 持久私钥 + Key Attestation（trust>=2），再叠加账号—设备绑定，
//     防止通过证明的 Android 设备任意接管已绑定 iOS 的账号，或反向绕过；
//   - Web 调试：浏览器本地随机生成并持久化的 P-256 设备密钥；仅用于调试，无硬件硬件证明。
//
// 首次绑定只发生在注册成功或已有账号密码校验通过之后；之后换任何平台的设备都必须
// 先由后台解除绑定，绑定不一致绝不覆盖。
type accountDeviceBinding struct {
	Account       string
	DevicePubHash string
	DevicePub     string
	DeviceID      string
	Platform      string
}

const (
	accountBindingDecisionBind   = "bind"
	accountBindingDecisionMatch  = "match"
	accountBindingDecisionReject = "reject"
)

// accountBindingDecision 是纯函数，便于单测：已有绑定只允许完全一致的公钥哈希/公钥；
// 未绑定才允许首次登记；任何不一致都拒绝，绝不覆盖已有账号绑定。
func accountBindingDecision(bound accountDeviceBinding, found bool, hash, pub string) string {
	if !found {
		return accountBindingDecisionBind
	}
	if strings.TrimSpace(hash) == "" || strings.TrimSpace(pub) == "" {
		return accountBindingDecisionReject
	}
	if bound.DevicePubHash == hash && bound.DevicePub == pub {
		return accountBindingDecisionMatch
	}
	return accountBindingDecisionReject
}

func accountDeviceBindingPlatform(platform string) bool {
	p := strings.ToLower(strings.TrimSpace(platform))
	return p == "ios" || p == "android" || p == "web"
}

func deviceBindingPlatformAllowed(platform string, trust int) bool {
	p := strings.ToLower(strings.TrimSpace(platform))
	switch p {
	case "ios", "web":
		return true
	case "android":
		// Android 必须先通过 Key Attestation（trust>=2），再叠加账号—设备公钥绑定。
		return trust >= 2
	default:
		return false
	}
}

// deviceBindingEligible 判断当前会话是否走账号—设备公钥绑定。
// Android 必须先通过硬件证明；iOS 依赖 Secure Enclave 设备签名；
// 网页调试使用浏览器持久随机设备密钥（仅调试用），不依赖旧静态构建密钥/debugProof。
func deviceBindingEligible(session *regsecure.ServerSession, trust int) bool {
	if session == nil {
		return false
	}
	return accountDeviceBindingPlatform(session.Platform()) && deviceBindingPlatformAllowed(session.Platform(), trust)
}

func (s *Server) getAccountDeviceBinding(ctx context.Context, account string) (accountDeviceBinding, bool, error) {
	if s.db == nil {
		return accountDeviceBinding{}, false, errors.New("account device binding database unavailable")
	}
	var row accountDeviceBinding
	err := s.db.QueryRowContext(ctx, `SELECT account, device_pub_hash, device_pub, device_id, platform
FROM mgr_account_device_binding WHERE account = ? LIMIT 1`, account).Scan(
		&row.Account, &row.DevicePubHash, &row.DevicePub, &row.DeviceID, &row.Platform)
	if errors.Is(err, sql.ErrNoRows) {
		return accountDeviceBinding{}, false, nil
	}
	if err != nil {
		return accountDeviceBinding{}, false, err
	}
	return row, true, nil
}

// insertAccountDeviceBinding 只做首次插入，不使用 ON DUPLICATE KEY UPDATE 覆盖已有绑定。
// INSERT IGNORE 在并发首次登记时可能静默忽略，调用方必须回读确认。
func (s *Server) insertAccountDeviceBinding(ctx context.Context, account, hash, pub, deviceID, platform string) error {
	if s.db == nil {
		return errors.New("account device binding database unavailable")
	}
	_, err := s.db.ExecContext(ctx, `INSERT IGNORE INTO mgr_account_device_binding
(account, device_pub_hash, device_pub, device_id, platform, bound_at, last_seen)
VALUES (?, ?, ?, ?, ?, NOW(), NOW())`, account, hash, pub, deviceID, strings.ToLower(strings.TrimSpace(platform)))
	return err
}

// ensureAccountDeviceBinding 校验/首次登记账号的设备公钥绑定。
// 调用前置条件：账号密码已校验通过（或注册成功），session 已通过安全通道 device_sig 验签；
// Android 还要求已经通过 Key Attestation（trust>=2）；Web 调试会话使用浏览器持久随机设备密钥。
// 返回 (是否匹配, 是否本次新登记, 错误)。
func (s *Server) ensureAccountDeviceBinding(ctx context.Context, session *regsecure.ServerSession, account string) (bool, bool, error) {
	if session == nil || !accountDeviceBindingPlatform(session.Platform()) {
		return false, false, errors.New("device session required")
	}
	// 安卓默认要求先通过 Key Attestation（trust>=2）。但无 GMS 认证的机型（荣耀、部分国产 ROM）
	// 根本生不出证明，后台把兜底设为 restricted 时应允许它们走「设备公钥绑定」：
	// 仍需密码 + 设备私钥签名 + 公钥绑定一致 + 签名白名单，只豁免硬件证明。
	if strings.EqualFold(strings.TrimSpace(session.Platform()), "android") && session.Trust() < 2 {
		if !s.attestFallbackPermitsUnattestedBinding(ctx, session.Platform()) {
			return false, false, errors.New("android device attestation not verified")
		}
	}
	account = strings.ToLower(strings.TrimSpace(account))
	if account == "" {
		return false, false, errors.New("empty account")
	}
	hash := session.DevicePubHash()
	pub := session.DevicePubBase64()
	if hash == "" || pub == "" {
		return false, false, errors.New("missing device public key")
	}

	bound, found, err := s.getAccountDeviceBinding(ctx, account)
	if err != nil {
		return false, false, err
	}
	switch accountBindingDecision(bound, found, hash, pub) {
	case accountBindingDecisionMatch:
		return true, false, nil
	case accountBindingDecisionReject:
		return false, false, nil
	}

	if err := s.insertAccountDeviceBinding(ctx, account, hash, pub, session.DeviceID(), session.Platform()); err != nil {
		return false, false, err
	}
	// 回读确认，防止并发登记或历史数据导致静默覆盖/误放行。
	bound, found, err = s.getAccountDeviceBinding(ctx, account)
	if err != nil {
		return false, false, err
	}
	if !found || accountBindingDecision(bound, true, hash, pub) != accountBindingDecisionMatch {
		return false, false, nil
	}
	return true, true, nil
}

// deleteAccountDeviceBinding 删除账号的公钥绑定；返回被删除前的绑定信息。
func (s *Server) deleteAccountDeviceBinding(ctx context.Context, account string) (accountDeviceBinding, bool, error) {
	account = strings.ToLower(strings.TrimSpace(account))
	before, found, err := s.getAccountDeviceBinding(ctx, account)
	if err != nil {
		return accountDeviceBinding{}, false, err
	}
	if !found {
		return accountDeviceBinding{}, false, nil
	}
	result, err := s.db.ExecContext(ctx, `DELETE FROM mgr_account_device_binding WHERE account = ?`, account)
	if err != nil {
		return accountDeviceBinding{}, false, err
	}
	if affected, err := result.RowsAffected(); err == nil && affected == 0 {
		return accountDeviceBinding{}, false, nil
	}
	return before, true, nil
}

// clearAntiTheftDeviceByLogin 清除 KBE 防盗号侧的明文设备 ID 与开关。
// 与现有 directUnbindAntiTheft 同一落库口径：游戏服没有可用的解绑命令，
// 后台直接更新 kbedm.third_marketing_info；在线角色需重新登录后才同步内存属性。
func (s *Server) clearAntiTheftDeviceByLogin(ctx context.Context, account string) (bool, error) {
	if s.db == nil {
		return false, errors.New("anti theft database unavailable")
	}
	account = strings.ToLower(strings.TrimSpace(account))
	if account == "" {
		return false, errors.New("empty account")
	}
	result, err := s.db.ExecContext(ctx, `UPDATE kbedm.third_marketing_info
SET anti_theft_on = 0,
    device_id = '',
    device_platform = NULL,
    device_version = 1,
    device_bound_at = NULL,
    binding_revision = COALESCE(binding_revision, 0) + 1
WHERE LOWER(TRIM(player_wxid)) = ?
  AND (COALESCE(anti_theft_on, 0) <> 0
       OR COALESCE(device_id, '') <> ''
       OR COALESCE(device_platform, '') <> ''
       OR device_bound_at IS NOT NULL)
LIMIT 1`, account)
	if err != nil {
		return false, err
	}
	affected, err := result.RowsAffected()
	if err != nil {
		return false, err
	}
	return affected > 0, nil
}

func (s *Server) handleAccountDeviceBindingStatus(w http.ResponseWriter, r *http.Request, _ principal) {
	account, ok := normalizeLoginTicketAccount(r.URL.Query().Get("account"))
	if !ok {
		writeError(w, http.StatusBadRequest, "INVALID_ACCOUNT", "账号格式错误")
		return
	}
	bound, found, err := s.getAccountDeviceBinding(r.Context(), account)
	if err != nil {
		writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取账号设备绑定失败")
		return
	}
	if !found {
		writeData(w, http.StatusOK, map[string]any{"bound": false, "account": account})
		return
	}
	writeData(w, http.StatusOK, map[string]any{
		"bound": true, "account": account, "devicePubHash": bound.DevicePubHash,
		"deviceId": bound.DeviceID, "platform": bound.Platform,
	})
}

type accountDeviceUnbindRequest struct {
	Account string `json:"account"`
	Confirm bool   `json:"confirm"`
}

type serviceAccountDeviceUnbindRequest struct {
	Account  string `json:"account"`
	PlayerID string `json:"playerId"`
	Reason   string `json:"reason"`
}

// handleServiceUnbindAccountDeviceBinding 供 KBE 在关闭玩家防盗号开关（设置_防盗号_开关 anti_theft_on=0）
// 后同步清理账号设备公钥绑定。KBE 负责防盗号表与设备 ID；这里只删除 XuanManager 的公钥绑定，
// 不反向改 KBE 表。接口幂等：未绑定返回 200 + publicKeyBindingCleared=false，方便 KBE 重试。
func (s *Server) handleServiceUnbindAccountDeviceBinding(w http.ResponseWriter, r *http.Request) {
	var input serviceAccountDeviceUnbindRequest
	if !decodeJSON(w, r, &input) {
		return
	}
	ctx, cancel := context.WithTimeout(r.Context(), 10*time.Second)
	defer cancel()

	rawAccount := strings.TrimSpace(input.Account)
	if rawAccount == "" && strings.TrimSpace(input.PlayerID) != "" {
		playerID, err := normalizeGamePlayerID(input.PlayerID)
		if err != nil {
			writeError(w, http.StatusBadRequest, "INVALID_PLAYER_ID", err.Error())
			return
		}
		if s.db == nil {
			writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取账号信息失败")
			return
		}
		// KBE 只带玩家 ID 时按营销表反查登录账号；查不到视为无绑定，保持幂等。
		err = s.db.QueryRowContext(ctx, `SELECT player_wxid FROM kbedm.third_marketing_info
WHERE player_guuid = ? AND COALESCE(player_wxid, '') <> '' LIMIT 1`, playerID).Scan(&rawAccount)
		if errors.Is(err, sql.ErrNoRows) {
			writeData(w, http.StatusOK, map[string]any{"publicKeyBindingCleared": false})
			return
		}
		if err != nil {
			writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取账号信息失败")
			return
		}
	}
	account, ok := normalizeLoginTicketAccount(rawAccount)
	if !ok {
		writeError(w, http.StatusBadRequest, "INVALID_ACCOUNT", "账号格式错误")
		return
	}

	antiTheftMutationMu.Lock()
	defer antiTheftMutationMu.Unlock()
	before, pubCleared, err := s.deleteAccountDeviceBinding(ctx, account)
	if err != nil {
		s.logger.Error("service clear account device binding failed", "error", err, "account", shortHash(account))
		writeError(w, http.StatusInternalServerError, "UNBIND_FAILED", "清除账号设备公钥绑定失败，请重试")
		return
	}
	after := map[string]any{"publicKeyBindingCleared": pubCleared}
	if !pubCleared {
		// 幂等：账号本来没有公钥绑定时不写审计，避免 KBE 正常开关流量刷审计表。
		writeData(w, http.StatusOK, after)
		return
	}
	after["account"] = before.Account
	after["devicePubHash"] = before.DevicePubHash
	after["platform"] = before.Platform
	reason := strings.TrimSpace(input.Reason)
	if utf8.RuneCountInString(reason) > 120 {
		reason = string([]rune(reason)[:120])
	}
	s.audit(ctx, nil, "game.account_device.kbe_unbind", "account_device_binding", account,
		map[string]any{"account": account, "playerId": strings.TrimSpace(input.PlayerID), "reason": reason},
		map[string]any{"account": before.Account, "devicePubHash": before.DevicePubHash, "deviceId": before.DeviceID, "platform": before.Platform},
		after, 0, "KBE 关闭防盗号开关同步清除账号设备公钥绑定", clientIP(r))
	writeData(w, http.StatusOK, after)
}

func (s *Server) handleUnbindAccountDeviceBinding(w http.ResponseWriter, r *http.Request, p principal) {
	var input accountDeviceUnbindRequest
	if !decodeJSON(w, r, &input) {
		return
	}
	if !input.Confirm {
		writeError(w, http.StatusBadRequest, "UNBIND_CONFIRM_REQUIRED", "请确认解除该账号的设备绑定")
		return
	}
	account, ok := normalizeLoginTicketAccount(input.Account)
	if !ok {
		writeError(w, http.StatusBadRequest, "INVALID_ACCOUNT", "账号格式错误")
		return
	}

	// 与防盗号解绑共用同一把锁，避免登录自动绑定与后台解绑交错。
	antiTheftMutationMu.Lock()
	defer antiTheftMutationMu.Unlock()
	ctx, cancel := context.WithTimeout(r.Context(), 15*time.Second)
	defer cancel()

	before, found, err := s.getAccountDeviceBinding(ctx, account)
	if err != nil {
		writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取账号设备绑定失败")
		return
	}
	deleted, pubCleared, err := s.deleteAccountDeviceBinding(ctx, account)
	if pubCleared && !found {
		before = deleted
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, "UNBIND_FAILED", "解除账号设备公钥绑定失败")
		return
	}
	antiCleared, err := s.clearAntiTheftDeviceByLogin(ctx, account)
	if err != nil {
		s.logger.Error("clear anti theft device after account device unbind", "error", err, "account", shortHash(account))
		s.audit(ctx, &p, "game.account_device.unbind", "account_device_binding", account,
			map[string]any{"account": account}, map[string]any{"publicKeyBinding": before},
			map[string]any{"publicKeyBindingCleared": pubCleared}, 500, "公钥绑定已处理，但防盗号设备清理失败", clientIP(r))
		writeError(w, http.StatusInternalServerError, "UNBIND_PARTIAL_FAILED", "公钥绑定已解除，但防盗号设备清理失败，请重试")
		return
	}
	if !pubCleared && !antiCleared {
		writeError(w, http.StatusNotFound, "BINDING_NOT_FOUND", "该账号当前没有设备绑定或防盗号设备")
		return
	}
	after := map[string]any{"publicKeyBindingCleared": pubCleared, "antiTheftDeviceCleared": antiCleared}
	if found {
		after["account"] = before.Account
		after["devicePubHash"] = before.DevicePubHash
		after["platform"] = before.Platform
	}
	s.audit(ctx, &p, "game.account_device.unbind", "account_device_binding", account,
		map[string]any{"account": account},
		map[string]any{"account": before.Account, "devicePubHash": before.DevicePubHash, "deviceId": before.DeviceID, "platform": before.Platform},
		after, 0, "后台同时解除账号公钥绑定与 KBE 防盗号设备 ID", clientIP(r))
	writeData(w, http.StatusOK, map[string]any{
		"message":                 "账号设备绑定已解除（含防盗号设备 ID 与设备公钥），该账号下次在 Android/iOS/网页调试登录会重新绑定新设备",
		"publicKeyBindingCleared": pubCleared,
		"antiTheftDeviceCleared":  antiCleared,
	})
}
