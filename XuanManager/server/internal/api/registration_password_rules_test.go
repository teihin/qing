package api

import "testing"

func TestValidateRegistrationPassword(t *testing.T) {
	cases := []struct {
		name     string
		login    string
		nick     string
		password string
		wantErr  bool
	}{
		// 合法：字母+数字组合
		{"字母数字组合", "a000001", "玩家甲", "abc124", false},
		{"大小写混合数字", "a000001", "玩家甲", "Abc12345", false},
		{"长一些的组合", "a000001", "玩家甲", "q1w2e3r4", false},

		// 长度
		{"太短", "a000001", "玩家甲", "ab12", true},
		{"太长", "a000001", "玩家甲", "a123456789012345678901234567890123", true},

		// 组合要求
		{"纯数字", "a000001", "玩家甲", "123456", true},
		{"纯数字八位", "a000001", "玩家甲", "12345678", true},
		{"纯字母", "a000001", "玩家甲", "abcdefg", true},
		{"含特殊字符", "a000001", "玩家甲", "abc123!", true},
		{"含空格", "a000001", "玩家甲", "abc 123", true},

		// 重复与序列
		{"全同数字", "a000001", "玩家甲", "111111", true},
		{"全同字母", "a000001", "玩家甲", "aaaaaa", true},
		{"连续数字", "a000001", "玩家甲", "123456", true},
		{"连续倒序", "a000001", "玩家甲", "654321", true},
		{"连续字母", "a000001", "玩家甲", "abcdef", true},

		// 弱口令
		{"弱口令abc123", "a000001", "玩家甲", "abc123", true},  // 在弱口令表内，必须拒绝
		{"弱口令qwerty", "a000001", "玩家甲", "qwerty", true},   // 纯字母
		{"弱口令admin123", "a000001", "玩家甲", "admin123", true},

		// 与账号/昵称相同
		{"等于账号", "abc123", "玩家甲", "abc123", true},
		{"等于账号大小写", "abc123", "玩家甲", "ABC123", true},
		{"等于昵称", "a000001", "player1", "player1", true}, // 纯字母也会先被组合规则拒，但都算 true
	}

	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			err := validateRegistrationPassword(tc.login, tc.nick, tc.password)
			if tc.wantErr && err == nil {
				t.Fatalf("期望被拒，实际通过：%s", tc.password)
			}
			if !tc.wantErr && err != nil {
				t.Fatalf("期望通过，实际被拒：%s（%v）", tc.password, err)
			}
		})
	}
}

func TestIsSequentialOrRepeated(t *testing.T) {
	repeated := []string{"111111", "aaaaaa", "000000", "123456", "654321", "abcdef", "fedcba"}
	for _, v := range repeated {
		if !isSequentialOrRepeated(v) {
			t.Fatalf("应判定为重复/连续：%s", v)
		}
	}
	normal := []string{"abc123", "q1w2e3", "a1b2c3", "xyz789", "pass01"}
	for _, v := range normal {
		if isSequentialOrRepeated(v) {
			t.Fatalf("不应判定为重复/连续：%s", v)
		}
	}
}
