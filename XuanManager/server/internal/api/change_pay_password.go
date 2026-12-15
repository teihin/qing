package api

import (
	"context"
	"database/sql"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"regexp"
	"strings"
	"time"
)

// 游戏内「修改交易密码」改为用登录密码核验身份。
//
// 游戏服的 `修改_玩家_交易密码` 只认旧交易密码，没法改成校验登录密码；
// 后台账号对此也没有写权限（webcm_user 只有 kbedm.* 的 SELECT，交易密码
// 落在 tbl_Account.sm_userPWD2）。所以这里由后台自己做两件事：
//   1. 用 kbedm.third_marketing_info.player_wxpwd（登录校验的权威摘要）比对登录密码；
//   2. 通过服务器本机 8890 的 `异步_设置_玩家_属性`（name=userPWD2）写交易密码，
//      由游戏服落库，写完回读 tbl_Account.sm_userPWD2 确认。
//
// 接口给已登录的玩家端用，没有后台登录态，核验完全依赖登录密码。

const (
	playerChangePayPasswordAction = "game.player.change_pay_password"
	playerChangePayPasswordCtx    = "玩家自助修改交易密码"
	// 与玩家管理里的登录密码重置一致：游戏服受理成功返回这两个码。
	gameRetCodeOK  = 512
	gameRetCodeOK2 = 1280
)

var playerGUIDPattern = regexp.MustCompile(`^[0-9]{1,19}$`)

type playerPayPasswordChangeRequest struct {
	PlayerID  string `json:"player_id"`
	LoginPwd  string `json:"login_pwd"`
	NewPayPwd string `json:"new_pay_pwd"`
}

func (s *Server) handleChangePayPasswordOptions(w http.ResponseWriter, _ *http.Request) {
	setRegistrationCORS(w)
	w.WriteHeader(http.StatusNoContent)
}

// validatePayPasswordChange 只做入参格式校验，方便单测覆盖。
func validatePayPasswordChange(playerID, loginPwd, newPayPwd string) (int, string) {
	if !playerGUIDPattern.MatchString(playerID) || strings.TrimSpace(loginPwd) == "" {
		return codeBadParameters, "参数格式错误"
	}
	if strings.TrimSpace(newPayPwd) == "" {
		return codeNewPwdEmpty, "新交易密码不能为空"
	}
	// 交易密码在游戏里是短口令，这里只挡明显的异常输入。
	if len([]rune(newPayPwd)) > 32 || strings.ContainsAny(newPayPwd, " \t\r\n") {
		return codeBadParameters, "新交易密码格式不正确"
	}
	return codePasswordOK, ""
}

func (s *Server) handleChangePlayerPayPassword(w http.ResponseWriter, r *http.Request) {
	setRegistrationCORS(w)
	// HTTP 明文改密已下线：交易密码只允许通过 /api/game/pwd-ws 的加密帧提交。
	writeError(w, http.StatusGone, "CLIENT_UPGRADE_REQUIRED", "请更新客户端后通过安全通道修改交易密码")
}

// changePayPasswordCore 修改交易密码，仅由 WS 安全通道调用。
//
// account 是登录账号（已由 WS 握手绑定），playerID 是游戏角色 guuid。
// 两者必须对应同一个玩家，避免拿自己的会话去改别人的交易密码。
// 身份核验：player_wxpwd 比对登录密码；写交易密码仍走游戏服并回读确认。
func (s *Server) changePayPasswordCore(ctx context.Context, rawAccount, rawPlayerID, loginPwd, newPayPwd, ip, clientKey string) (int, string) {
	account := strings.TrimSpace(rawAccount)
	playerID := strings.TrimSpace(rawPlayerID)
	if account == "" {
		return codeBadParameters, "参数格式错误"
	}
	if code, message := validatePayPasswordChange(playerID, loginPwd, newPayPwd); code != codePasswordOK {
		return code, message
	}

	now := time.Now()
	accountKey := "pay-" + playerID
	// 高防后无真实客户端 IP：按设备公钥哈希限流，缺失时退回账号维度。
	if strings.TrimSpace(clientKey) == "" {
		clientKey = "account:" + strings.ToLower(account)
	}
	ipKey := "pay-client-" + clientKey
	if s.passwordAccountLimiter.blocked(accountKey, now) || s.passwordIPLimiter.blocked(ipKey, now) {
		s.logger.Warn("change-pay-password rate limited", "player_id", playerID, "ip", ip)
		s.auditPlayerPayPasswordChange(ctx, playerID, "", codeRateLimited, "请求过于频繁", ip)
		return codeRateLimited, "请求过于频繁，请稍后再试"
	}

	ctx, cancel := context.WithTimeout(ctx, 8*time.Second)
	defer cancel()

	var storedGUID string
	var storedLoginPwd sql.NullString
	err := s.db.QueryRowContext(ctx, `SELECT t.player_guuid, t.player_wxpwd
FROM kbedm.third_marketing_info t
WHERE t.player_wxid = ? LIMIT 1`, account).Scan(&storedGUID, &storedLoginPwd)
	if errors.Is(err, sql.ErrNoRows) {
		s.passwordAccountLimiter.fail(accountKey, now)
		s.passwordIPLimiter.fail(ipKey, now)
		s.auditPlayerPayPasswordChange(ctx, playerID, "", codeAccountOrPayPwdWrong, "账号不存在", ip)
		return codeAccountOrPayPwdWrong, "登录密码错误"
	}
	if err != nil {
		s.logger.Error("change-pay-password lookup failed", "error", err, "player_id", playerID)
		return codeBadParameters, "服务暂时不可用，请稍后再试"
	}
	if strings.TrimSpace(storedGUID) != playerID {
		s.passwordAccountLimiter.fail(accountKey, now)
		s.passwordIPLimiter.fail(ipKey, now)
		s.logger.Warn("change-pay-password player mismatch", "player_id", playerID, "ip", ip)
		s.auditPlayerPayPasswordChange(ctx, playerID, "", codeAccountOrPayPwdWrong, "账号与角色不匹配", ip)
		return codeAccountOrPayPwdWrong, "登录密码错误"
	}
	if !storedLoginPwd.Valid || strings.TrimSpace(storedLoginPwd.String) == "" {
		s.logger.Warn("change-pay-password login password missing", "player_id", playerID, "ip", ip)
		s.auditPlayerPayPasswordChange(ctx, playerID, "", codeAccountOrPayPwdWrong, "登录密码缺失", ip)
		return codeAccountOrPayPwdWrong, "登录密码错误"
	}
	if !strings.EqualFold(md5Hex(loginPwd), strings.TrimSpace(storedLoginPwd.String)) {
		s.passwordAccountLimiter.fail(accountKey, now)
		s.passwordIPLimiter.fail(ipKey, now)
		s.logger.Warn("change-pay-password login password mismatch", "player_id", playerID, "ip", ip)
		s.auditPlayerPayPasswordChange(ctx, playerID, "", codeAccountOrPayPwdWrong, "登录密码错误", ip)
		return codeAccountOrPayPwdWrong, "登录密码错误"
	}

	result, err := s.callGameCommand(ctx, "异步_设置_玩家_属性", map[string]any{
		"guuid":   playerID,
		"name":    "userPWD2",
		"value":   newPayPwd,
		"context": playerChangePayPasswordCtx,
	})
	if err != nil {
		s.logger.Error("change-pay-password game command failed", "error", err, "player_id", playerID)
		return codeBadParameters, "服务暂时不可用，请稍后再试"
	}
	if result.RetCode != gameRetCodeOK && result.RetCode != gameRetCodeOK2 {
		s.logger.Warn("change-pay-password game command rejected", "player_id", playerID, "ret_code", result.RetCode)
		s.auditPlayerPayPasswordChange(ctx, playerID, "", codeBadParameters, fmt.Sprintf("游戏服拒绝 ret_code=%d", result.RetCode), ip)
		return codeBadParameters, "修改失败，请稍后再试"
	}

	// 游戏服是异步落库的，回读确认后再给玩家成功提示，避免"提示成功但密码没变"。
	if err := s.waitForPlayerPayPassword(ctx, playerID, newPayPwd); err != nil {
		s.logger.Error("change-pay-password readback failed", "error", err, "player_id", playerID)
		s.auditPlayerPayPasswordChange(ctx, playerID, "", codeBadParameters, "回读未生效", ip)
		return codeBadParameters, "修改未生效，请稍后再试"
	}

	s.passwordAccountLimiter.succeed(accountKey)
	s.passwordIPLimiter.succeed(ipKey)
	s.logger.Info("change-pay-password ok", "player_id", playerID, "ip", ip)
	s.auditPlayerPayPasswordChange(ctx, playerID, playerID, codePasswordOK, "修改成功", ip)
	return codePasswordOK, "ok"
}

func (s *Server) waitForPlayerPayPassword(ctx context.Context, playerID, password string) error {
	var lastErr error
	for attempt := 0; attempt < 16; attempt++ {
		var matches bool
		lastErr = s.db.QueryRowContext(ctx, `SELECT LOWER(sm_userPWD2) = MD5(?)
FROM kbedm.tbl_Account WHERE sm_guuid = ? LIMIT 1`, password, playerID).Scan(&matches)
		if lastErr == nil && matches {
			return nil
		}
		if attempt < 15 {
			timer := time.NewTimer(250 * time.Millisecond)
			select {
			case <-ctx.Done():
				timer.Stop()
				return ctx.Err()
			case <-timer.C:
			}
		}
	}
	if lastErr != nil {
		return lastErr
	}
	return errors.New("pay password did not match expected digest")
}

func (s *Server) auditPlayerPayPasswordChange(ctx context.Context, playerID, targetID string, code int, result, ip string) {
	request, err := json.Marshal(map[string]string{"player_id": playerID})
	if err != nil {
		request = []byte(`{}`)
	}
	if _, err := s.db.ExecContext(ctx, `INSERT INTO mgr_audit_log
(operator_id, operator_name, action, target_type, target_id, request_json, result_code, result_message, ip)
VALUES (NULL, ?, ?, ?, ?, ?, ?, ?, ?)`,
		playerSelfServiceOperator, playerChangePayPasswordAction, "game_player", targetID,
		string(request), code, result, ip); err != nil {
		s.logger.Error("write pay password change audit", "error", err)
	}
}
