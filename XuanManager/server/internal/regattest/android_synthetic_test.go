package regattest

import (
	"crypto/ecdsa"
	"crypto/elliptic"
	"crypto/rand"
	"crypto/sha256"
	"crypto/x509"
	"crypto/x509/pkix"
	"encoding/asn1"
	"encoding/base64"
	"encoding/json"
	"math/big"
	"testing"
	"time"
)

func TestAndroidVerifierSyntheticChain(t *testing.T) {
	rootKey, err := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	if err != nil {
		t.Fatal(err)
	}
	rootTemplate := &x509.Certificate{
		SerialNumber:          big.NewInt(1),
		Subject:               pkix.Name{CommonName: "test root"},
		NotBefore:             time.Now().Add(-time.Hour),
		NotAfter:              time.Now().Add(time.Hour),
		IsCA:                  true,
		BasicConstraintsValid: true,
		KeyUsage:              x509.KeyUsageCertSign,
	}
	rootDER, err := x509.CreateCertificate(rand.Reader, rootTemplate, rootTemplate, &rootKey.PublicKey, rootKey)
	if err != nil {
		t.Fatal(err)
	}
	rootCert, _ := x509.ParseCertificate(rootDER)

	leafKey, err := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	if err != nil {
		t.Fatal(err)
	}
	challenge := sha256.Sum256([]byte("challenge"))
	appDigest := sha256.Sum256(rootDER)
	appIDDER, err := asn1.Marshal(struct {
		Packages []struct {
			Name    []byte
			Version int
		} `asn1:"set"`
		Digests [][]byte `asn1:"set"`
	}{
		Packages: []struct {
			Name    []byte
			Version int
		}{{Name: []byte("com.example.app"), Version: 1}},
		Digests: [][]byte{appDigest[:]},
	})
	if err != nil {
		t.Fatal(err)
	}
	octets, err := asn1.Marshal(appIDDER)
	if err != nil {
		t.Fatal(err)
	}
	appExplicit := asn1.RawValue{Class: asn1.ClassContextSpecific, Tag: 709, IsCompound: true, Bytes: octets}

	rootOfTrustDER, err := asn1.Marshal(struct {
		Key   []byte
		Lock  bool
		State asn1.Enumerated
		Hash  []byte
	}{Key: []byte("boot"), Lock: true, State: 0, Hash: []byte("hash")})
	if err != nil {
		t.Fatal(err)
	}
	rootExplicit := asn1.RawValue{Class: asn1.ClassContextSpecific, Tag: 704, IsCompound: true, Bytes: rootOfTrustDER}
	authListDER, err := asn1.Marshal([]asn1.RawValue{rootExplicit, appExplicit})
	if err != nil {
		t.Fatal(err)
	}
	emptySequence, err := asn1.Marshal(asn1.RawValue{Class: asn1.ClassUniversal, Tag: asn1.TagSequence, IsCompound: true})
	if err != nil {
		t.Fatal(err)
	}
	description := keyDescription{
		AttestationVersion:       3,
		AttestationSecurityLevel: 1,
		KeymasterVersion:         4,
		KeymasterSecurityLevel:   1,
		AttestationChallenge:     challenge[:],
		UniqueID:                 []byte{},
		SoftwareEnforced:         asn1.RawValue{FullBytes: emptySequence},
		TEEEnforced:              asn1.RawValue{FullBytes: authListDER},
	}
	extensionValue, err := asn1.Marshal(description)
	if err != nil {
		t.Fatal(err)
	}
	leafTemplate := &x509.Certificate{
		SerialNumber: big.NewInt(2),
		Subject:      pkix.Name{CommonName: "test leaf"},
		NotBefore:    time.Now().Add(-time.Hour),
		NotAfter:     time.Now().Add(time.Hour),
		KeyUsage:     x509.KeyUsageDigitalSignature,
		ExtraExtensions: []pkix.Extension{
			{Id: oidKeyAttestation, Value: extensionValue},
		},
	}
	leafDER, err := x509.CreateCertificate(rand.Reader, leafTemplate, rootCert, &leafKey.PublicKey, rootKey)
	if err != nil {
		t.Fatal(err)
	}

	roots := x509.NewCertPool()
	roots.AddCert(rootCert)
	verifier := &AndroidVerifier{
		roots:            roots,
		packageNames:     map[string]bool{"com.example.app": true},
		signatureDigests: [][]byte{appDigest[:]},
	}
	payload, _ := json.Marshal(androidAttestation{
		Platform: "android",
		Chain:    []string{base64.StdEncoding.EncodeToString(leafDER), base64.StdEncoding.EncodeToString(rootDER)},
	})
	trust, err := verifier.Verify(string(payload), challenge[:])
	if err != nil {
		t.Fatalf("verify: %v", err)
	}
	if trust != 2 {
		t.Fatalf("trust = %d, want 2", trust)
	}
}
