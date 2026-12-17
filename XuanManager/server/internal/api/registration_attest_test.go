package api

import (
	"context"
	"io"
	"log/slog"
	"strings"
	"testing"
	"time"

	"xuanmanager/internal/config"
	"xuanmanager/internal/regsecure"
)

func attestationPolicyTestSession(t *testing.T, platform string) *regsecure.ServerSession {
	t.Helper()
	signer, err := regsecure.GenerateSigningKey()
	if err != nil {
		t.Fatalf("signer: %v", err)
	}
	server, err := regsecure.NewServerSession(signer, regsecure.Config{AttestMode: "off", PowDifficulty: 8, ClockSkew: time.Minute})
	if err != nil {
		t.Fatalf("server session: %v", err)
	}
	client, err := regsecure.NewClientSession(regsecure.SigningPublicB64(signer))
	if err != nil {
		t.Fatalf("client session: %v", err)
	}
	hello, err := client.Hello(platform, "8.0.0")
	if err != nil {
		t.Fatalf("hello: %v", err)
	}
	ack, err := server.HandleHello(hello)
	if err != nil {
		t.Fatalf("server hello: %v", err)
	}
	if err := client.HandleAck(ack); err != nil {
		t.Fatalf("client ack: %v", err)
	}
	auth, err := client.Auth("abc123", time.Now())
	if err != nil {
		t.Fatalf("auth: %v", err)
	}
	if err := server.HandleAuth(auth); err != nil {
		t.Fatalf("server auth: %v", err)
	}
	return server
}

func newAttestationPolicyTestServer(mode, platforms, fallback, rollout string) *Server {
	s := &Server{
		cfg:    config.Config{RegAttestMode: "required"},
		logger: slog.New(slog.NewTextHandler(io.Discard, nil)),
	}
	s.settingValues = map[string]string{
		settingRegistrationAttestMode:      mode,
		settingRegistrationAttestPlatforms: platforms,
		settingRegistrationAttestFallback:  fallback,
		settingRegistrationAttestRollout:   rollout,
		settingAndroidPackageNames:         "com.ngplay.game",
		settingAndroidSignatureSHA256:      strings.Repeat("a", 64),
	}
	s.settingLoadedAt = time.Now()
	return s
}

func TestRegistrationAttestationRejectsUnlistedPlatformWhenEnforced(t *testing.T) {
	// 网页端没有收据可验，强制模式下仍然拒绝；iOS 走另一条「收据优先、缺失即放行」的路径。
	for _, mode := range []string{"enforce", "high_risk"} {
		s := newAttestationPolicyTestServer(mode, "android", "reject", "100")
		session := attestationPolicyTestSession(t, "web")
		allowed, code, message := s.applyRegistrationAttestation(context.Background(), session, "device-hash")
		if allowed || code != codeClientEnvironmentRejected || message == "" {
			t.Fatalf("mode=%s web: allowed=%v code=%q message=%q; want rejected", mode, allowed, code, message)
		}
	}
}

func TestRegistrationAttestationIOSFallsBackToHardenedWithoutReceipt(t *testing.T) {
	// 没有收据（未配置 bundle、非商店安装、伪造客户端）都不挡人：按硬化放行并标受限。
	for _, platforms := range []string{"android", "android,ios"} {
		s := newAttestationPolicyTestServer("enforce", platforms, "reject", "100")
		session := attestationPolicyTestSession(t, "ios")
		allowed, code, message := s.applyRegistrationAttestation(context.Background(), session, "device-hash")
		if !allowed || code != "" || message != "" {
			t.Fatalf("platforms=%s: allowed=%v code=%q message=%q; want hardened allow", platforms, allowed, code, message)
		}
	}
	// 配了 bundle 但收到的收据是坏的：同样退回放行。
	s := newAttestationPolicyTestServer("enforce", "android,ios", "reject", "100")
	s.settingValues[settingRegistrationIOSReceiptBundles] = "com.fireball.qing"
	s.settingLoadedAt = time.Now()
	session := attestationPolicyTestSession(t, "ios")
	allowed, code, _ := s.applyRegistrationAttestation(context.Background(), session, "device-hash")
	if !allowed || code != "" {
		t.Fatalf("bad receipt must fall back to allow: allowed=%v code=%q", allowed, code)
	}
}

func TestRegistrationAttestationAllowsUnlistedPlatformOnlyInNonBlockingModes(t *testing.T) {
	for _, tc := range []struct {
		name     string
		mode     string
		platform string
		rollout  string
	}{
		{"off-web", "off", "web", "100"},
		{"observe-ios", "observe", "ios", "100"},
		{"enforce-outside-rollout", "enforce", "web", "0"},
		{"restricted-fallback", "enforce", "ios", "100"},
	} {
		t.Run(tc.name, func(t *testing.T) {
			fallback := "reject"
			if tc.name == "restricted-fallback" {
				fallback = "restricted"
			}
			s := newAttestationPolicyTestServer(tc.mode, "android", fallback, tc.rollout)
			session := attestationPolicyTestSession(t, tc.platform)
			allowed, code, message := s.applyRegistrationAttestation(context.Background(), session, "device-hash")
			if !allowed || code != "" || message != "" {
				t.Fatalf("mode=%s rollout=%s fallback=%s: allowed=%v code=%q message=%q; want allowed", tc.mode, tc.rollout, fallback, allowed, code, message)
			}
		})
	}
}

func TestRegistrationAttestationStillRejectsAndroidWithoutProofWhenEnforced(t *testing.T) {
	s := newAttestationPolicyTestServer("enforce", "android", "reject", "100")
	session := attestationPolicyTestSession(t, "android")
	allowed, code, _ := s.applyRegistrationAttestation(context.Background(), session, "device-hash")
	if allowed || code != codeClientEnvironmentRejected {
		t.Fatalf("android without proof should be rejected in enforce mode: allowed=%v code=%q", allowed, code)
	}
}
func TestRegistrationAttestationHardenAllowsUnattestedPlatformButMarksRestricted(t *testing.T) {
	s := newAttestationPolicyTestServer("enforce", "android", "harden", "100")
	allowed, code, message := s.applyRegistrationAttestation(context.Background(), attestationPolicyTestSession(t, "ios"), "device-hash")
	if !allowed || code != "" || message != "" {
		t.Fatalf("harden should allow ios registration: allowed=%v code=%q message=%q", allowed, code, message)
	}
}

func TestRegistrationAttestationHardenDoesNotRelaxAttestedPlatform(t *testing.T) {
	s := newAttestationPolicyTestServer("enforce", "android", "harden", "100")
	allowed, code, _ := s.applyRegistrationAttestation(context.Background(), attestationPolicyTestSession(t, "android"), "device-hash")
	if allowed || code != codeClientEnvironmentRejected {
		t.Fatalf("android without proof must still be rejected: allowed=%v code=%q", allowed, code)
	}
}

func TestRegistrationPowDifficultyHardensUnattestedPlatforms(t *testing.T) {
	s := newAttestationPolicyTestServer("enforce", "android", "harden", "100")
	s.cfg.RegPowDifficulty = 16
	s.cfg.RegUnattestedPowDifficulty = 18
	if got := s.registrationPowDifficulty(context.Background(), "android"); got != 16 {
		t.Fatalf("attested platform difficulty = %d, want 16", got)
	}
	for _, platform := range []string{"ios", "web", "unknown"} {
		if got := s.registrationPowDifficulty(context.Background(), platform); got != 18 {
			t.Fatalf("platform %s difficulty = %d, want 18", platform, got)
		}
	}
	// 未配置硬化难度时与常规难度一致：客户端 PoW 是同步 JS，不能默认拉高。
	s.cfg.RegUnattestedPowDifficulty = 0
	if got := s.registrationPowDifficulty(context.Background(), "ios"); got != 16 {
		t.Fatalf("default hardened difficulty = %d, want 16", got)
	}
	// 配置过高也要压到 18 以内，避免把 iOS 主线程卡死。
	s.cfg.RegUnattestedPowDifficulty = 26
	if got := s.registrationPowDifficulty(context.Background(), "ios"); got != 18 {
		t.Fatalf("clamped hardened difficulty = %d, want 18", got)
	}
}

func TestHardenedRegistrationQuotasTightenUnattestedPlatforms(t *testing.T) {
	s := newAttestationPolicyTestServer("enforce", "android", "harden", "100")
	// 后台留空时默认不收紧：开服期不能因为硬化误伤同机玩家。
	stableLimit, stableWindow, fpLimit, fpWindow := s.hardenedRegistrationQuotas(
		context.Background(), "ios", false, 6, time.Hour, 15, 24*time.Hour)
	if stableLimit != 6 || stableWindow != time.Hour || fpLimit != 15 || fpWindow != 24*time.Hour {
		t.Fatalf("default must not tighten: %d/%s %d/%s", stableLimit, stableWindow, fpLimit, fpWindow)
	}

	// 运营显式配置后才收紧。
	s.settingValues[settingRegistrationHardenedDeviceLimit] = "1"
	s.settingValues[settingRegistrationHardenedDeviceHours] = "24"
	s.settingValues[settingRegistrationHardenedFingerprint] = "3"
	s.settingLoadedAt = time.Now()
	stableLimit, stableWindow, fpLimit, fpWindow = s.hardenedRegistrationQuotas(
		context.Background(), "ios", false, 6, time.Hour, 15, 24*time.Hour)
	if stableLimit != 1 || stableWindow != 24*time.Hour {
		t.Fatalf("ios stable quota = %d/%s, want 1/24h", stableLimit, stableWindow)
	}
	if fpLimit != 3 || fpWindow != 24*time.Hour {
		t.Fatalf("ios fingerprint quota = %d/%s, want 3/24h", fpLimit, fpWindow)
	}
	stableLimit, stableWindow, fpLimit, fpWindow = s.hardenedRegistrationQuotas(
		context.Background(), "android", false, 6, time.Hour, 15, 24*time.Hour)
	if stableLimit != 6 || stableWindow != time.Hour || fpLimit != 15 {
		t.Fatalf("android quota must stay untouched: %d/%s %d/%s", stableLimit, stableWindow, fpLimit, fpWindow)
	}
	// 持有本地调试证明的会话（localhost 预览）不受硬化配额影响。
	stableLimit, stableWindow, _, _ = s.hardenedRegistrationQuotas(
		context.Background(), "web", true, 6, time.Hour, 15, 24*time.Hour)
	if stableLimit != 6 || stableWindow != time.Hour {
		t.Fatalf("exempt session must keep configured quota: %d/%s", stableLimit, stableWindow)
	}
}
