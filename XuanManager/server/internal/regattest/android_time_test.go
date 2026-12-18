package regattest

import (
	"crypto/x509"
	"testing"
	"time"
)

func TestAttestationVerifyTimeClampsSmallSkew(t *testing.T) {
	now := time.Now()
	// 手机时钟快 2 秒：证书 NotBefore 在未来 2 秒，属于正常漂移，应夹到有效区间内。
	leaf := &x509.Certificate{
		NotBefore: now.Add(2 * time.Second),
		NotAfter:  now.Add(5 * time.Minute),
	}
	got := attestationVerifyTime([]*x509.Certificate{leaf})
	if got.Before(leaf.NotBefore) {
		t.Fatalf("clamped time %v still before NotBefore %v", got, leaf.NotBefore)
	}
	if got.After(leaf.NotAfter) {
		t.Fatalf("clamped time %v after NotAfter %v", got, leaf.NotAfter)
	}
}

func TestAttestationVerifyTimeClampsExpiredLeaf(t *testing.T) {
	now := time.Now()
	// 手机时钟慢：叶子证书已过期 3 分钟，仍在容差内，应夹到 NotAfter 之前。
	leaf := &x509.Certificate{
		NotBefore: now.Add(-10 * time.Minute),
		NotAfter:  now.Add(-3 * time.Minute),
	}
	got := attestationVerifyTime([]*x509.Certificate{leaf})
	if got.After(leaf.NotAfter) {
		t.Fatalf("clamped time %v after NotAfter %v", got, leaf.NotAfter)
	}
}

func TestAttestationVerifyTimeKeepsNowBeyondSkew(t *testing.T) {
	now := time.Now()
	// 超出容差（2 小时）不夹：仍然用当前时间，让过期证书继续被拒。
	leaf := &x509.Certificate{
		NotBefore: now.Add(-3 * time.Hour),
		NotAfter:  now.Add(-2 * time.Hour),
	}
	got := attestationVerifyTime([]*x509.Certificate{leaf})
	if got.Sub(time.Now()) > time.Minute {
		t.Fatalf("time should stay close to now, got %v", got)
	}
	if !got.After(leaf.NotAfter) {
		t.Fatalf("expired cert beyond skew must stay expired, got %v", got)
	}
}
