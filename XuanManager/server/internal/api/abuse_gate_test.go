package api

import (
	"testing"
	"time"
)

func TestTokenBucketBurstAndRefill(t *testing.T) {
	b := newTokenBucket(2, 2)
	now := time.Unix(1000, 0)
	if !b.allow(now) || !b.allow(now) {
		t.Fatal("burst should allow 2 requests")
	}
	if b.allow(now) {
		t.Fatal("third immediate request should be limited")
	}
	if !b.allow(now.Add(500 * time.Millisecond)) {
		t.Fatal("expected one token after half a second")
	}
	if b.allow(now.Add(500 * time.Millisecond)) {
		t.Fatal("token should be consumed")
	}
}

func TestCaptchaStoreCapacityAndExpiry(t *testing.T) {
	store := newCaptchaStore()
	store.maxEntries = 2
	now := time.Now()
	if !store.put("a", 1, now, "") || !store.put("b", 2, now, "") {
		t.Fatal("first two entries should fit")
	}
	if store.hasCapacity(now) {
		t.Fatal("full store should report no capacity")
	}
	if store.put("c", 3, now, "") {
		t.Fatal("put beyond capacity should be rejected")
	}
	later := now.Add(captchaTTL + time.Second)
	if !store.hasCapacity(later) {
		t.Fatal("expired entries should be swept and free capacity")
	}
	if !store.put("c", 3, later, "") {
		t.Fatal("put after expiry should succeed")
	}
}

func TestCaptchaOwnerBinding(t *testing.T) {
	store := newCaptchaStore()
	now := time.Now()
	if !store.put("id-1", 7, now, "device-a|alice") {
		t.Fatal("put should succeed")
	}
	if _, ok := store.take("id-1", "device-b|bob"); ok {
		t.Fatal("another device/account should not redeem the captcha")
	}
	if _, ok := store.take("id-1", "device-a|alice"); !ok {
		t.Fatal("owner should redeem the captcha")
	}
	if _, ok := store.take("id-1", "device-a|alice"); ok {
		t.Fatal("captcha should be one-time")
	}
}
