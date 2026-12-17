package api

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"io"
	"log/slog"
	"strings"
	"testing"
	"xuanmanager/internal/config"
)

func TestGenerateLoginTicketFormatAndUniqueness(t *testing.T) {
	seen := map[string]bool{}
	for i := 0; i < 200; i++ {
		ticket, err := generateLoginTicket()
		if err != nil {
			t.Fatalf("generate: %v", err)
		}
		if len(ticket) != 47 || !strings.HasPrefix(ticket, "lt1.") {
			t.Fatalf("unexpected ticket shape: %q", ticket)
		}
		if !loginTicketFormatPattern.MatchString(ticket) {
			t.Fatalf("ticket does not match contract format: %q", ticket)
		}
		if seen[ticket] {
			t.Fatalf("duplicate ticket generated: %q", ticket)
		}
		seen[ticket] = true
	}
}

func TestHashLoginTicketIsLowerHexSHA256(t *testing.T) {
	ticket, err := generateLoginTicket()
	if err != nil {
		t.Fatalf("generate: %v", err)
	}
	digest, err := hashLoginTicket(ticket)
	if err != nil {
		t.Fatalf("hash: %v", err)
	}
	want := sha256.Sum256([]byte(ticket))
	if digest != hex.EncodeToString(want[:]) {
		t.Fatalf("digest mismatch: got %s", digest)
	}
	if len(digest) != 64 || digest != strings.ToLower(digest) || !loginTicketHashPattern.MatchString(digest) {
		t.Fatalf("unexpected digest format: %s", digest)
	}
	// 非法票据不得产出摘要（不发 SQL）。
	for _, bad := range []string{"", "lt1.", "lt2." + strings.Repeat("A", 43), "lt1." + strings.Repeat("A", 42), "lt1." + strings.Repeat("A", 43) + "=", " lt1." + strings.Repeat("A", 43)} {
		if _, err := hashLoginTicket(bad); err == nil {
			t.Fatalf("expected invalid ticket rejected: %q", bad)
		}
	}
}

func TestNormalizeLoginTicketAccount(t *testing.T) {
	cases := map[string]string{
		"  k000001 ":  "k000001",
		"K00000A":     "k00000a",
		"legacy_boss": "legacy_boss",
	}
	for in, want := range cases {
		got, ok := normalizeLoginTicketAccount(in)
		if !ok || got != want {
			t.Fatalf("normalize(%q)=%q,%v want %q", in, got, ok, want)
		}
	}
	for _, bad := range []string{"", "  ", "abc 123", "a'b", "a\\b", "a\"b", "中文账号", "k000001;drop", strings.Repeat("a", 65)} {
		if got, ok := normalizeLoginTicketAccount(bad); ok {
			t.Fatalf("expected reject %q, got %q", bad, got)
		}
	}
}

func TestIssueLoginTicketRejectsBeforeDBWhenUntrusted(t *testing.T) {
	s := &Server{logger: slog.New(slog.NewTextHandler(io.Discard, nil))}
	// trust<2：没有通过 Android Key Attestation → 在触库前拒绝（s.db 为 nil 也不能 panic）。
	ticket, _, _, code, _ := s.issueLoginTicketCore(context.Background(), "k000001", "pw", "1.2.3.4", "devhash", 0, "android", false, "", "")
	if code != codeAppIntegrityRequired || ticket != "" {
		t.Fatalf("expected integrity rejection, got code=%d ticket=%q", code, ticket)
	}
	// 空密码 → 参数错误，同样不触库。
	ticket, _, _, code, _ = s.issueLoginTicketCore(context.Background(), "k000001", "  ", "1.2.3.4", "devhash", 2, "android", false, "", "")
	if code != codeBadParameters || ticket != "" {
		t.Fatalf("expected bad parameters, got code=%d ticket=%q", code, ticket)
	}
	// 非法账号形态 → 参数错误。
	ticket, _, _, code, _ = s.issueLoginTicketCore(context.Background(), "bad'account", "pw", "1.2.3.4", "devhash", 2, "android", false, "", "")
	if code != codeBadParameters || ticket != "" {
		t.Fatalf("expected bad parameters for invalid account, got code=%d ticket=%q", code, ticket)
	}
}

func TestLoginTicketDebugProof(t *testing.T) {
	keyHex := strings.Repeat("ab", 32)
	key, _ := hex.DecodeString(keyHex)
	s := &Server{logger: slog.New(slog.NewTextHandler(io.Discard, nil)), cfg: config.Config{LoginTicketDebugKey: keyHex}}
	nonce := "0123456789abcdef0123456789abcdef"
	proof := computeLoginTicketDebugProof(key, "k00000a", nonce)
	if len(proof) != 64 || !s.loginTicketDebugProofOK("k00000a", nonce, proof) {
		t.Fatal("valid debug proof was rejected")
	}
	// 账号不符、nonce 不符、proof 被改、大小写归一后一致、与无证明 session 拒绝
	if s.loginTicketDebugProofOK("k00000b", nonce, proof) {
		t.Fatal("proof for another account must fail")
	}
	if s.loginTicketDebugProofOK("k00000a", "fedcba9876543210fedcba9876543210", proof) {
		t.Fatal("proof with another nonce must fail")
	}
	if s.loginTicketDebugProofOK("k00000a", nonce, strings.Repeat("0", 64)) {
		t.Fatal("forged proof must fail")
	}
	if !s.loginTicketDebugProofOK("k00000a", strings.ToUpper(nonce), strings.ToUpper(proof)) {
		t.Fatal("uppercase hex proof should be accepted")
	}
	// 未配置调试密钥时永远拒绝
	off := &Server{logger: s.logger}
	if off.loginTicketDebugProofOK("k00000a", nonce, proof) {
		t.Fatal("debug proof must fail when no debug key configured")
	}
	// 无有效证明且 trust<2 → 触库前拒绝
	ticket, _, _, code, _ := s.issueLoginTicketCore(context.Background(), "K00000A", "pw", "127.0.0.1", "devhash", 0, "web", true, nonce, strings.Repeat("0", 64))
	if code != codeAppIntegrityRequired || ticket != "" {
		t.Fatalf("expected integrity rejection, got code=%d ticket=%q", code, ticket)
	}
}

func TestLoginTicketIntegrityModeNativeDeviceBinding(t *testing.T) {
	s := &Server{logger: slog.New(slog.NewTextHandler(io.Discard, nil))}
	if got := s.loginTicketIntegrityMode("ios", 0, true, "k00000a", "", ""); got != "rejected" {
		t.Fatalf("static client proof alone must not authorize ios, got %q", got)
	}
	if got := s.loginTicketIntegrityModeWithDevice("ios", 0, true, true, "k00000a", "", ""); got != "native_device_bound" {
		t.Fatalf("ios with bound Secure Enclave device should be allowed, got %q", got)
	}
	if got := s.loginTicketIntegrityModeWithDevice("iOS", 0, true, true, "k00000a", "", ""); got != "native_device_bound" {
		t.Fatalf("ios platform matching should be case-insensitive, got %q", got)
	}
	if got := s.loginTicketIntegrityModeWithDevice("ios", 0, false, true, "k00000a", "", ""); got != "native_device_bound" {
		t.Fatalf("ios device binding should not depend on static client proof, got %q", got)
	}
	if got := s.loginTicketIntegrityModeWithDevice("web", 0, false, true, "k00000a", "", ""); got != "web_debug_bound" {
		t.Fatalf("web debug device binding should not depend on static/debug proof, got %q", got)
	}
	for _, tc := range []struct {
		platform    string
		trust       int
		clientProof bool
		want        string
	}{
		{"ios", 0, false, "rejected"},
		{"android", 0, true, "rejected"},
		{"android", 0, false, "rejected"},
		{"web", 0, true, "rejected"},
		{"worker", 0, true, "rejected"},
		{"ios", 2, false, "attested"},
		{"android", 3, false, "attested"},
	} {
		if got := s.loginTicketIntegrityMode(tc.platform, tc.trust, tc.clientProof, "k00000a", "", ""); got != tc.want {
			t.Fatalf("platform=%s trust=%d proof=%v: got %q want %q", tc.platform, tc.trust, tc.clientProof, got, tc.want)
		}
	}
}
