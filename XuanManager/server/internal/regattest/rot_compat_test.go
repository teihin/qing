package regattest

import (
	"encoding/asn1"
	"testing"
)

func TestRootOfTrustWithoutBootHash(t *testing.T) {
	// RootOfTrust ::= SEQUENCE { verifiedBootKey OCTET STRING, deviceLocked BOOLEAN, verifiedBootState ENUMERATED }
	type old struct {
		Key    []byte
		Locked bool
		State  asn1.Enumerated
	}
	der, err := asn1.Marshal(old{Key: []byte{1, 2, 3}, Locked: true, State: 0})
	if err != nil {
		t.Fatalf("marshal: %v", err)
	}
	var parsed rootOfTrust
	if _, err := asn1.Unmarshal(der, &parsed); err != nil {
		t.Fatalf("unmarshal 3-field RootOfTrust: %v", err)
	}
	if !parsed.DeviceLocked || parsed.VerifiedBootState != 0 || len(parsed.VerifiedBootHash) != 0 {
		t.Fatalf("unexpected parse: %+v", parsed)
	}
}
