package api

import (
	"encoding/json"
	"testing"
)

func TestPlayerGUIDPattern(t *testing.T) {
	valid := []string{"954431", "529749", "1", "123456789012345678"}
	for _, value := range valid {
		if !playerGUIDPattern.MatchString(value) {
			t.Fatalf("expected valid guid: %s", value)
		}
	}
	invalid := []string{"", "abc123", "12 34", "-1", "12345678901234567890", "954431.0"}
	for _, value := range invalid {
		if playerGUIDPattern.MatchString(value) {
			t.Fatalf("expected invalid guid: %s", value)
		}
	}
}

func TestValidatePayPasswordChange(t *testing.T) {
	cases := []struct {
		name      string
		playerID  string
		loginPwd  string
		newPayPwd string
		wantCode  int
	}{
		{"ok min length 6", "954431", "test1234", "654321", codePasswordOK},
		{"ok chinese and english", "954431", "test1234", "交易abc密码", codePasswordOK},
		{"short input left for game server to reject", "954431", "test1234", "12345", codePasswordOK},
		{"whitespace input left for game server to reject", "954431", "test1234", "abcd 123", codePasswordOK},
		{"ok with long pay password", "954431", "test1234", "01234567890123456789012345678901", codePasswordOK},
		{"ok max length 64", "954431", "test1234", "0123456789012345678901234567890101234567890123456789012345678901", codePasswordOK},
		{"ok over 64 chars", "954431", "test1234", "01234567890123456789012345678901012345678901234567890123456789012", codePasswordOK},
		{"bad guid", "abc", "test1234", "654321", codeBadParameters},
		{"empty login password", "954431", "", "654321", codeBadParameters},
		{"blank login password", "954431", "   ", "654321", codeBadParameters},
		{"empty pay password", "954431", "test1234", "", codeNewPwdEmpty},
		{"ok length 34", "954431", "test1234", "0123456789012345678901234567890123", codePasswordOK},
	}
	for _, c := range cases {
		code, _ := validatePayPasswordChange(c.playerID, c.loginPwd, c.newPayPwd)
		if code != c.wantCode {
			t.Fatalf("%s: got code %d, want %d", c.name, code, c.wantCode)
		}
	}
}

// 游戏服拒绝时必须把它返回的 error 文案原样交给客户端，不能替换成自定义/模糊提示。
func TestChangePayPasswordForwardsGameRejectMessage(t *testing.T) {
	const serverMessage = "密码长度需为 8 到 64 位"
	result := gameCommandResponse{RetCode: 769, RetResult: json.RawMessage(`{"error":"` + serverMessage + `"}`)}
	if got := gameCommandErrorMessage(result, "修改失败，请稍后再试"); got != serverMessage {
		t.Fatalf("game reject message = %q, want server message %q", got, serverMessage)
	}
}
