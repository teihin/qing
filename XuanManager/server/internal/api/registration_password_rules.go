package api

import (
	"errors"
	"strings"
)

// ---------------------------------------------------------------------------
// 注册密码强度与昵称唯一性校验
//
// 规则来源：业务要求「密码不能过于简单，必须是英文数字组合」+
//          「昵称不能和账号一致」。
//
// 放在服务端而不是只放客户端：客户端校验只是体验，改包就能绕过，
// 真正的约束必须在落库前执行。
// ---------------------------------------------------------------------------

// registrationPasswordMinLen / MaxLen 与 validateRegistrationText 保持一致。
const (
	registrationPasswordMinLen = 6
	registrationPasswordMaxLen = 32
)

// weakRegistrationPasswords 是最常见的一批弱口令。
// 只覆盖「一眼可猜」的量级，不做全量字典——长度与组合规则才是主防线。
var weakRegistrationPasswords = map[string]struct{}{
	"123456":    {},
	"1234567":   {},
	"12345678":  {},
	"123456789": {},
	"abcdef":    {},
	"abc123":    {},
	"a123456":   {},
	"111111":    {},
	"000000":    {},
	"666666":    {},
	"888888":    {},
	"qwerty":    {},
	"qwe123":    {},
	"asd123":    {},
	"zxc123":    {},
	"admin123":  {},
	"password":  {},
	"pass123":   {},
	"test123":   {},
	"aa123456":  {},
}

// isSequentialOrRepeated 判断是否「全同字符」或「连续递增/递减」。
// 覆盖 111111 / aaaaaa / abcdef / 123456 / 654321 这几类。
func isSequentialOrRepeated(value string) bool {
	runes := []rune(value)
	if len(runes) < 2 {
		return true
	}

	allSame := true
	for _, r := range runes[1:] {
		if r != runes[0] {
			allSame = false
			break
		}
	}
	if allSame {
		return true
	}

	stepUp := true
	stepDown := true
	for i := 1; i < len(runes); i++ {
		delta := int(runes[i]) - int(runes[i-1])
		if delta != 1 {
			stepUp = false
		}
		if delta != -1 {
			stepDown = false
		}
		if !stepUp && !stepDown {
			return false
		}
	}
	return stepUp || stepDown
}

// validateRegistrationPassword 校验注册密码强度。
//
// 规则：
//  1. 长度 6-32（与既有 validateRegistrationText 一致，这里重复检查便于独立调用）；
//  2. 必须同时包含英文字母和数字；
//  3. 不能是纯重复字符或纯连续序列（111111 / abcdef / 123456）；
//  4. 不能命中常见弱口令表；
//  5. 不能与登录账号或昵称相同（忽略大小写）。
func validateRegistrationPassword(loginName, nickname, password string) error {
	length := len([]rune(password))
	if length < registrationPasswordMinLen || length > registrationPasswordMaxLen {
		return errors.New("登录密码长度必须是 6 到 32 位")
	}

	hasLetter := false
	hasDigit := false
	for _, char := range password {
		switch {
		case char >= '0' && char <= '9':
			hasDigit = true
		case (char >= 'a' && char <= 'z') || (char >= 'A' && char <= 'Z'):
			hasLetter = true
		default:
			return errors.New("登录密码只能包含英文字母和数字")
		}
	}
	if !hasLetter || !hasDigit {
		return errors.New("登录密码必须同时包含英文字母和数字")
	}

	if isSequentialOrRepeated(password) {
		return errors.New("登录密码不能是重复字符或连续序列")
	}

	lower := strings.ToLower(password)
	if _, weak := weakRegistrationPasswords[lower]; weak {
		return errors.New("登录密码过于简单，请更换")
	}
	if lower == strings.ToLower(strings.TrimSpace(loginName)) {
		return errors.New("登录密码不能与账号相同")
	}
	if nickname != "" && lower == strings.ToLower(strings.TrimSpace(nickname)) {
		return errors.New("登录密码不能与昵称相同")
	}
	return nil
}
