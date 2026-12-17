package regattest

import (
	"encoding/base64"
	"testing"
)

func TestNewReceiptVerifierRequiresBundle(t *testing.T) {
	if _, err := NewReceiptVerifier(""); err == nil {
		t.Fatal("empty bundle list must be rejected")
	}
	verifier, err := NewReceiptVerifier("7Q54T2MBWP.com.fireball.qing")
	if err != nil {
		t.Fatalf("verifier: %v", err)
	}
	if !verifier.bundleIDs["com.fireball.qing"] {
		t.Fatal("team prefix must be stripped before comparing")
	}
	if verifier.bundleIDs["7Q54T2MBWP.com.fireball.qing"] {
		t.Fatal("team prefix must not be kept as bundle id")
	}
}

func TestReceiptVerifierRejectsMalformed(t *testing.T) {
	verifier, err := NewReceiptVerifier("com.fireball.qing")
	if err != nil {
		t.Fatalf("verifier: %v", err)
	}
	for _, payload := range []string{"", "@@@", base64.StdEncoding.EncodeToString([]byte("not a pkcs7"))} {
		if _, _, err := verifier.Verify(payload); err == nil {
			t.Fatalf("payload %q must be rejected", payload)
		}
	}
}

func TestReceiptVerifierBundleWildcard(t *testing.T) {
	verifier, err := NewReceiptVerifier("com.fireball.qing, WoodGrainCarver.com.app.*")
	if err != nil {
		t.Fatalf("verifier: %v", err)
	}
	if !verifier.bundleAllowed("com.fireball.qing") {
		t.Fatal("exact bundle must match")
	}
	if !verifier.bundleAllowed("WoodGrainCarver.com.app.JyHMPKIH") {
		t.Fatal("wildcard prefix must match third-party signed bundle")
	}
	if verifier.bundleAllowed("WoodGrainCarver.other.app.X") {
		t.Fatal("wildcard must not match unrelated prefix")
	}
	if verifier.bundleAllowed("") {
		t.Fatal("empty bundle must not match")
	}
}
