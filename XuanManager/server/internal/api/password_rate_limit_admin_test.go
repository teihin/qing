package api

import (
	"encoding/json"
	"net/http/httptest"
	"testing"
	"time"
)

func TestPasswordLimiterLockedSnapshotAndUnlock(t *testing.T) {
	t0 := time.Date(2026, 12, 17, 18, 0, 0, 0, time.UTC)
	l := newPasswordAttemptLimiter(5, time.Hour, 10*time.Minute)
	for i := 0; i < 5; i++ {
		l.fail("loginticket-account:hh000001", t0)
	}
	snap := l.lockedSnapshot(t0.Add(2 * time.Minute))
	if len(snap) != 1 || snap[0].Key != "loginticket-account:hh000001" {
		t.Fatalf("expected one locked entry, got %#v", snap)
	}
	if snap[0].Failures != 5 {
		t.Fatalf("expected failures 5, got %d", snap[0].Failures)
	}
	wantUnlock := t0.Add(10 * time.Minute)
	if !snap[0].LockedUntil.Equal(wantUnlock) {
		t.Fatalf("lockedUntil=%v want %v", snap[0].LockedUntil, wantUnlock)
	}
	if !l.unlock("loginticket-account:hh000001") {
		t.Fatal("existing key should be unlockable")
	}
	if len(l.lockedSnapshot(t0.Add(2*time.Minute))) != 0 {
		t.Fatal("manual unlock should remove the lock")
	}
	for i := 0; i < 5; i++ {
		l.fail("loginticket-account:hh000002", t0)
	}
	if got := l.lockedSnapshot(t0.Add(10 * time.Minute)); len(got) != 0 {
		t.Fatalf("expired lock should be removed, got %#v", got)
	}
}

func TestCollectAndDescribeRateLimits(t *testing.T) {
	now := time.Now()
	s := &Server{
		passwordAccountLimiter: newPasswordAttemptLimiter(5, time.Hour, 10*time.Minute),
		passwordIPLimiter:      newPasswordAttemptLimiter(20, time.Hour, 10*time.Minute),
	}
	for i := 0; i < 5; i++ {
		s.passwordAccountLimiter.fail("loginticket-account:hh000001", now)
	}
	for i := 0; i < 20; i++ {
		s.passwordIPLimiter.fail("loginticket-client:devicehash", now)
	}
	// 未达到阈值的普通错误不计入封禁列表。
	s.passwordAccountLimiter.fail("account:someone", now)
	items := s.collectPasswordRateLimits(now.Add(30 * time.Second))
	if len(items) != 2 {
		t.Fatalf("expected 2 active locks, got %d: %#v", len(items), items)
	}
	byLimiter := map[string]passwordRateLimitItem{}
	for _, item := range items {
		byLimiter[item.Limiter] = item
	}
	acc := byLimiter["account"]
	if acc.Subject != "hh000001" || acc.Scope != "登录取票" || acc.MaxFailures != 5 || acc.LockDurationSeconds != 600 {
		t.Fatalf("unexpected account lock: %#v", acc)
	}
	if acc.RemainingSeconds != 570 {
		t.Fatalf("expected 570 remaining seconds, got %d", acc.RemainingSeconds)
	}
	dev := byLimiter["device"]
	if dev.Subject != "devicehash" || dev.Scope != "登录取票（设备）" || dev.MaxFailures != 20 {
		t.Fatalf("unexpected device lock: %#v", dev)
	}
}

func TestHandleListPasswordRateLimitsResponse(t *testing.T) {
	now := time.Now()
	s := &Server{
		passwordAccountLimiter: newPasswordAttemptLimiter(5, time.Hour, 10*time.Minute),
		passwordIPLimiter:      newPasswordAttemptLimiter(20, time.Hour, 10*time.Minute),
	}
	for i := 0; i < 5; i++ {
		s.passwordAccountLimiter.fail("loginticket-account:a000001", now)
	}
	req := httptest.NewRequest("GET", "/api/game/bans/rate-limits", nil)
	rec := httptest.NewRecorder()
	s.handleListPasswordRateLimits(rec, req, principal{})
	var body struct {
		OK   bool `json:"ok"`
		Data struct {
			Items []passwordRateLimitItem `json:"items"`
			Total int                     `json:"total"`
		} `json:"data"`
	}
	if err := json.Unmarshal(rec.Body.Bytes(), &body); err != nil {
		t.Fatalf("decode response: %v body=%s", err, rec.Body.String())
	}
	if !body.OK || body.Data.Total != 1 || len(body.Data.Items) != 1 {
		t.Fatalf("unexpected list response: %s", rec.Body.String())
	}
	item := body.Data.Items[0]
	if item.Key != "loginticket-account:a000001" || item.Subject != "a000001" || item.Limiter != "account" {
		t.Fatalf("unexpected item: %#v", item)
	}
}

func TestSharedPasswordLimitersVisibleFromMainServer(t *testing.T) {
	shared := NewSharedPasswordLimiters()
	mainServer := &Server{passwordAccountLimiter: shared.account, passwordIPLimiter: shared.client}
	ticketServer := &Server{passwordAccountLimiter: shared.account, passwordIPLimiter: shared.client}
	now := time.Now()
	for i := 0; i < 5; i++ {
		ticketServer.passwordAccountLimiter.fail("loginticket-account:a000001", now)
	}
	items := mainServer.collectPasswordRateLimits(now.Add(time.Second))
	if len(items) != 1 || items[0].Key != "loginticket-account:a000001" || items[0].Subject != "a000001" {
		t.Fatalf("main server should see lock created by ticket server: %#v", items)
	}
	if !mainServer.passwordAccountLimiter.unlock(items[0].Key) {
		t.Fatal("manual unlock should remove shared lock")
	}
	if len(ticketServer.collectPasswordRateLimits(now.Add(2*time.Second))) != 0 {
		t.Fatal("ticket server should observe shared unlock")
	}
}
