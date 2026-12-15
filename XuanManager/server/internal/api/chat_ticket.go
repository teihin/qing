package api

import (
	"context"
	"crypto/hmac"
	"crypto/rand"
	"crypto/sha256"
	"database/sql"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"strings"
	"time"
)

// chatTicketTTL 是客服/语音短时票据的有效期，与 ChatTool 校验器的最长 10 分钟窗口兼容。
const chatTicketTTL = 5 * time.Minute

type chatTicketPayload struct {
	Guuid  string `json:"guuid"`
	Name   string `json:"name"`
	Avatar string `json:"avatar"`
	Issued int64  `json:"iat"`
	Expiry int64  `json:"exp"`
	Nonce  string `json:"nonce"`
}

func signChatTicket(key []byte, encoded string) string {
	mac := hmac.New(sha256.New, key)
	mac.Write([]byte("dc1." + encoded))
	return base64.RawURLEncoding.EncodeToString(mac.Sum(nil))
}

func issueSignedChatTicket(key []byte, guuid, name, avatar string, now time.Time) (string, int64, error) {
	if len(key) < 32 {
		return "", 0, errors.New("chat ticket key not configured")
	}
	nonceBytes := make([]byte, 16)
	if _, err := rand.Read(nonceBytes); err != nil {
		return "", 0, err
	}
	expiry := now.Add(chatTicketTTL)
	payload := chatTicketPayload{
		Guuid: strings.TrimSpace(guuid), Name: strings.TrimSpace(name), Avatar: strings.TrimSpace(avatar),
		Issued: now.Unix(), Expiry: expiry.Unix(), Nonce: hex.EncodeToString(nonceBytes),
	}
	body, err := json.Marshal(payload)
	if err != nil {
		return "", 0, err
	}
	encoded := base64.RawURLEncoding.EncodeToString(body)
	return "dc1." + encoded + "." + signChatTicket(key, encoded), expiry.Unix(), nil
}

// issueChatTicketCore 核验玩家登录账号+登录密码后签发短时 dc1 票据。
// 票据由服务端密钥签名，客户端只持有票据串，不能自报 guuid 伪造客服/直聊/语音身份。
func (s *Server) issueChatTicketCore(ctx context.Context, rawAccount, loginPwd, ip, clientKey string) (string, int64, int, string) {
	account := strings.TrimSpace(rawAccount)
	if account == "" || strings.TrimSpace(loginPwd) == "" {
		return "", 0, codeBadParameters, "参数格式错误"
	}
	if len(s.cfg.ChatTicketKey) < 32 {
		return "", 0, codeBadParameters, "客服票据服务未配置"
	}
	now := time.Now()
	accountKey := "ticket-account:" + strings.ToLower(account)
	if strings.TrimSpace(clientKey) == "" {
		clientKey = "account:" + strings.ToLower(account)
	}
	clientFailKey := "ticket-client:" + clientKey
	if s.passwordAccountLimiter.blocked(accountKey, now) || s.passwordIPLimiter.blocked(clientFailKey, now) {
		return "", 0, codeRateLimited, "请求过于频繁，请稍后再试"
	}

	ctx, cancel := context.WithTimeout(ctx, 5*time.Second)
	defer cancel()
	var guuid string
	var storedPwd sql.NullString
	var name string
	err := s.db.QueryRowContext(ctx, `SELECT t.player_guuid, t.player_wxpwd,
COALESCE(NULLIF(a.sm_name, ''), t.player_wxname, '')
FROM kbedm.third_marketing_info t
LEFT JOIN kbedm.tbl_Account a ON a.sm_guuid = t.player_guuid
WHERE t.player_wxid = ? LIMIT 1`, account).Scan(&guuid, &storedPwd, &name)
	if errors.Is(err, sql.ErrNoRows) {
		s.passwordAccountLimiter.fail(accountKey, now)
		s.passwordIPLimiter.fail(clientFailKey, now)
		return "", 0, codeAccountOrPayPwdWrong, "账号或登录密码错误"
	}
	if err != nil {
		s.logger.Error("issue chat ticket lookup failed", "error", err)
		return "", 0, codeBadParameters, "服务暂时不可用，请稍后再试"
	}
	if strings.TrimSpace(guuid) == "" || !storedPwd.Valid || strings.TrimSpace(storedPwd.String) == "" ||
		!strings.EqualFold(md5Hex(loginPwd), strings.TrimSpace(storedPwd.String)) {
		s.passwordAccountLimiter.fail(accountKey, now)
		s.passwordIPLimiter.fail(clientFailKey, now)
		s.logger.Warn("issue chat ticket credential mismatch", "account", account, "ip", ip)
		return "", 0, codeAccountOrPayPwdWrong, "账号或登录密码错误"
	}
	ticket, expiry, err := issueSignedChatTicket([]byte(s.cfg.ChatTicketKey), guuid, name, "", now)
	if err != nil {
		s.logger.Error("issue chat ticket sign failed", "error", err)
		return "", 0, codeBadParameters, "客服票据签发失败"
	}
	s.passwordAccountLimiter.succeed(accountKey)
	s.passwordIPLimiter.succeed(clientFailKey)
	s.logger.Info("chat ticket issued", "account", account, "guuid", guuid, "exp", expiry)
	return ticket, expiry, codePasswordOK, ""
}
