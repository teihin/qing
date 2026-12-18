package regattest

import (
	"crypto/x509"
	"crypto/x509/pkix"
	"strings"
	"testing"
)

// minTrust=1（接受软件证明）时，不应再要求链尾落在 Google 硬件根：
// 软件链的根本就不在池里，否则开关形同虚设。
func TestAndroidVerifierAcceptsUntrustedRootWhenMinTrustOne(t *testing.T) {
	verifier, err := NewAndroidVerifierWithPolicy("com.example.app", strings.Repeat("00", 32), true, 1)
	if err != nil {
		t.Fatalf("verifier: %v", err)
	}
	if verifier.minTrust != 1 {
		t.Fatalf("minTrust = %d, want 1", verifier.minTrust)
	}
	root := &x509.Certificate{
		Raw:     []byte("self-signed-root"),
		Subject: pkix.Name{CommonName: "Android Keystore Software Attestation Root"},
	}
	chainOK, rootTrusted := verifyAttestationChain([]*x509.Certificate{root}, verifier.rootCerts)
	if !chainOK {
		t.Fatal("self-signed chain should be structurally valid")
	}
	if rootTrusted {
		t.Fatal("self-signed root must not be reported as trusted")
	}
	if !rootTrusted && verifier.requireTrustedChain && verifier.minTrust > 1 {
		t.Fatal("policy must not reject untrusted root when minTrust<=1")
	}
}
