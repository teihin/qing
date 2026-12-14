package regattest

import (
	"strings"
	"testing"
)

func TestNewAndroidVerifierLoadsRoots(t *testing.T) {
	verifier, err := NewAndroidVerifier("com.example.app", strings.Repeat("00", 32))
	if err != nil {
		t.Fatalf("new verifier: %v", err)
	}
	if verifier == nil || verifier.roots == nil {
		t.Fatal("verifier roots missing")
	}
	if _, err := verifier.Verify("", make([]byte, 32)); err == nil {
		t.Fatal("empty attestation accepted")
	}
	if _, err := verifier.Verify(`{"platform":"android","chain":[]}`, make([]byte, 32)); err == nil {
		t.Fatal("empty chain accepted")
	}
}

func TestNewAndroidVerifierRejectsBadSignature(t *testing.T) {
	if _, err := NewAndroidVerifier("com.example.app", "not-hex"); err == nil {
		t.Fatal("bad signature accepted")
	}
}
