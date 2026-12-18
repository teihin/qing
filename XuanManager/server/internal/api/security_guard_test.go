package api

import "testing"

func TestNormalizeSecurityGuardConfig(t *testing.T) {
	cfg, err := normalizeSecurityGuardConfig(securityGuardConfig{
		BanCount30d: 128,
		BanCount3d:  12,
		Entries: []securityGuardEntry{
			{Name: " 玩家***01 ", PlayerID: " ID: 184***21 ", Reason: " 作弊工具检测 ", Days: 30},
		},
	})
	if err != nil {
		t.Fatalf("normalize valid config: %v", err)
	}
	if cfg.BanCount30d != 128 || cfg.BanCount3d != 12 || len(cfg.Entries) != 1 {
		t.Fatalf("unexpected normalized config: %+v", cfg)
	}
	row := cfg.Entries[0]
	if row.Name != "玩家***01" || row.PlayerID != "ID: 184***21" || row.Reason != "作弊工具检测" || row.Days != 30 {
		t.Fatalf("fields not trimmed: %+v", row)
	}
}

func TestNormalizeSecurityGuardConfigRejectsInvalid(t *testing.T) {
	cases := []securityGuardConfig{
		{BanCount30d: -1, Entries: []securityGuardEntry{}},
		{BanCount3d: securityGuardMaxCount + 1, Entries: []securityGuardEntry{}},
		{Entries: []securityGuardEntry{{Name: "", Reason: "伙牌检测", Days: 3}}},
		{Entries: []securityGuardEntry{{Name: "玩家***01", Reason: "", Days: 3}}},
		{Entries: []securityGuardEntry{{Name: "玩家***01", Reason: "伙牌检测", Days: 0}}},
	}
	for i, input := range cases {
		if _, err := normalizeSecurityGuardConfig(input); err == nil {
			t.Fatalf("case %d should be rejected", i)
		}
	}
}

func TestNormalizeSecurityGuardConfigEmptyEntries(t *testing.T) {
	cfg, err := normalizeSecurityGuardConfig(securityGuardConfig{})
	if err != nil {
		t.Fatalf("empty config should be valid: %v", err)
	}
	if cfg.Entries == nil || len(cfg.Entries) != 0 {
		t.Fatalf("entries must be non-nil empty slice")
	}
}