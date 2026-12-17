package regsecure

import (
	"crypto/ecdsa"
	"crypto/elliptic"
	"crypto/rand"
	"encoding/json"
	"errors"
	"testing"
	"time"
)

func newTestSigner(t *testing.T) *ecdsa.PrivateKey {
	t.Helper()
	key, err := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	if err != nil {
		t.Fatalf("generate signer: %v", err)
	}
	return key
}

func newTestPair(t *testing.T) (*ServerSession, *ClientSession) {
	t.Helper()
	signer := newTestSigner(t)
	server, err := NewServerSession(signer, Config{PowDifficulty: 8, ClockSkew: time.Minute, AttestMode: "off"})
	if err != nil {
		t.Fatalf("new server session: %v", err)
	}
	client, err := NewClientSession(SigningPublicB64(signer))
	if err != nil {
		t.Fatalf("new client session: %v", err)
	}
	return server, client
}

func handshake(t *testing.T, server *ServerSession, client *ClientSession, account string) {
	t.Helper()
	hello, err := client.Hello("android", "8.0.0")
	if err != nil {
		t.Fatalf("client hello: %v", err)
	}
	ack, err := server.HandleHello(hello)
	if err != nil {
		t.Fatalf("server hello: %v", err)
	}
	if err := client.HandleAck(ack); err != nil {
		t.Fatalf("client ack: %v", err)
	}
	auth, err := client.Auth(account, time.Now())
	if err != nil {
		t.Fatalf("client auth: %v", err)
	}
	if err := server.HandleAuth(auth); err != nil {
		t.Fatalf("server auth: %v", err)
	}
	if server.Account() != account {
		t.Fatalf("account mismatch: %s", server.Account())
	}
	if server.DevicePubHash() == "" {
		t.Fatal("device pub hash empty")
	}
}

func TestHandshakeAndBidirectionalFrames(t *testing.T) {
	server, client := newTestPair(t)
	handshake(t, server, client, "abc123")

	frame, err := client.Seal([]byte("{\"loginName\":\"abc123\"}"), time.Now())
	if err != nil {
		t.Fatalf("client seal: %v", err)
	}
	plain, err := server.OpenFrame(frame)
	if err != nil {
		t.Fatalf("server open: %v", err)
	}
	if string(plain) != "{\"loginName\":\"abc123\"}" {
		t.Fatalf("unexpected plaintext: %s", plain)
	}

	reply, err := server.SealFrame([]byte("{\"ok\":true}"))
	if err != nil {
		t.Fatalf("server seal: %v", err)
	}
	out, err := client.Open(reply, time.Now())
	if err != nil {
		t.Fatalf("client open: %v", err)
	}
	if string(out) != "{\"ok\":true}" {
		t.Fatalf("unexpected reply: %s", out)
	}
}

func TestReplayRejected(t *testing.T) {
	server, client := newTestPair(t)
	handshake(t, server, client, "abc123")

	frame, err := client.Seal([]byte("hello"), time.Now())
	if err != nil {
		t.Fatalf("seal: %v", err)
	}
	if _, err := server.OpenFrame(frame); err != nil {
		t.Fatalf("first open: %v", err)
	}
	if _, err := server.OpenFrame(frame); !errors.Is(err, ErrReplay) {
		t.Fatalf("want replay error, got %v", err)
	}
}

func TestTamperedFrameRejected(t *testing.T) {
	server, client := newTestPair(t)
	handshake(t, server, client, "abc123")

	frame, err := client.Seal([]byte("hello"), time.Now())
	if err != nil {
		t.Fatalf("seal: %v", err)
	}
	frame[len(frame)-1] ^= 0xFF
	if _, err := server.OpenFrame(frame); !errors.Is(err, ErrFrame) {
		t.Fatalf("want frame error, got %v", err)
	}
}

func TestClockSkewRejected(t *testing.T) {
	server, client := newTestPair(t)
	handshake(t, server, client, "abc123")

	frame, err := client.Seal([]byte("hello"), time.Now().Add(-5*time.Minute))
	if err != nil {
		t.Fatalf("seal: %v", err)
	}
	if _, err := server.OpenFrame(frame); !errors.Is(err, ErrClock) {
		t.Fatalf("want clock error, got %v", err)
	}
}

func TestStateOrderRejected(t *testing.T) {
	server, _ := newTestPair(t)
	if err := server.HandleAuth([]byte("{}")); !errors.Is(err, ErrState) {
		t.Fatalf("want state error, got %v", err)
	}
}

func TestWrongDeviceSignatureRejected(t *testing.T) {
	server, client := newTestPair(t)
	hello, _ := client.Hello("android", "8.0.0")
	ack, err := server.HandleHello(hello)
	if err != nil {
		t.Fatalf("hello: %v", err)
	}
	if err := client.HandleAck(ack); err != nil {
		t.Fatalf("ack: %v", err)
	}
	auth, err := client.Auth("abc123", time.Now())
	if err != nil {
		t.Fatalf("auth: %v", err)
	}
	auth[len(auth)-3] ^= 0x01
	if err := server.HandleAuth(auth); err == nil {
		t.Fatal("tampered auth accepted")
	}
}

func TestPoW(t *testing.T) {
	seed := "0011223344556677"
	nonce := ""
	for i := 0; i < 1<<20; i++ {
		candidate := strconvHex(uint64(i))
		if CheckPoW(seed, candidate, 10) {
			nonce = candidate
			break
		}
	}
	if nonce == "" {
		t.Fatal("no pow solution found")
	}
	if !CheckPoW(seed, nonce, 10) {
		t.Fatal("valid pow rejected")
	}
	if CheckPoW(seed, nonce+"0", 10) {
		t.Fatal("invalid pow accepted")
	}
}

func TestNativeHardwareModeDoesNotUseStaticProof(t *testing.T) {
	secret := make([]byte, 32)
	for i := range secret {
		secret[i] = byte(i + 1)
	}
	for _, platform := range []string{"ios", "android"} {
		t.Run(platform, func(t *testing.T) {
			signer := newTestSigner(t)
			server, err := NewServerSession(signer, Config{
				PowDifficulty: 8, ClockSkew: time.Minute, AttestMode: "off",
				ClientSecrets: [][]byte{secret}, RequireClientProof: true,
			})
			if err != nil {
				t.Fatal(err)
			}
			client, err := NewClientSession(SigningPublicB64(signer))
			if err != nil {
				t.Fatal(err)
			}
			hello, err := client.Hello(platform, "8.0.0")
			if err != nil {
				t.Fatal(err)
			}
			ack, err := server.HandleHello(hello)
			if err != nil {
				t.Fatalf("hello rejected: %v", err)
			}
			var decoded HelloAck
			if err := json.Unmarshal(ack, &decoded); err != nil {
				t.Fatal(err)
			}
			if decoded.Salt != "" {
				t.Fatalf("native platform must not receive static proof salt: %q", decoded.Salt)
			}
			if err := client.HandleAck(ack); err != nil {
				t.Fatal(err)
			}
			auth, err := client.Auth("abc123", time.Now())
			if err != nil {
				t.Fatal(err)
			}
			if err := server.HandleAuth(auth); err != nil {
				t.Fatalf("hardware-signed auth without static proof rejected: %v", err)
			}
			if server.ClientProofOK() {
				t.Fatal("native session must not be marked static-proof verified")
			}
		})
	}
}

func TestWebDebugStillRequiresStaticProof(t *testing.T) {
	secret := make([]byte, 32)
	for i := range secret {
		secret[i] = byte(i + 1)
	}
	signer := newTestSigner(t)
	server, err := NewServerSession(signer, Config{
		PowDifficulty: 8, ClockSkew: time.Minute, AttestMode: "off",
		ClientSecrets: [][]byte{secret}, RequireClientProof: true,
	})
	if err != nil {
		t.Fatal(err)
	}
	client, err := NewClientSession(SigningPublicB64(signer))
	if err != nil {
		t.Fatal(err)
	}
	hello, err := client.Hello("web", "8.0.0")
	if err != nil {
		t.Fatal(err)
	}
	ack, err := server.HandleHello(hello)
	if err != nil {
		t.Fatalf("web hello rejected: %v", err)
	}
	var decoded HelloAck
	if err := json.Unmarshal(ack, &decoded); err != nil {
		t.Fatal(err)
	}
	if decoded.Salt == "" {
		t.Fatal("web debug session must receive signed proof salt")
	}
	if err := client.HandleAck(ack); err != nil {
		t.Fatal(err)
	}
	auth, err := client.Auth("abc123", time.Now())
	if err != nil {
		t.Fatal(err)
	}
	if err := server.HandleAuth(auth); !errors.Is(err, ErrAuthProof) {
		t.Fatalf("web without static proof should be rejected with ErrAuthProof, got %v", err)
	}
}
