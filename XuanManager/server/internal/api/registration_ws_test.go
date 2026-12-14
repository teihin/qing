package api

import (
	"context"
	"encoding/json"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"

	"xuanmanager/internal/config"
	"xuanmanager/internal/realtime"
	"xuanmanager/internal/regsecure"
)

func TestRegistrationWSHandshake(t *testing.T) {
	signer, err := regsecure.GenerateSigningKey()
	if err != nil {
		t.Fatalf("signer: %v", err)
	}
	server := &Server{
		cfg: config.Config{
			RegWSEnabled:     true,
			RegHTTPEnabled:   false,
			RegAttestMode:    "off",
			RegPowDifficulty: 8,
		},
		logger:       slog.Default(),
		regSigner:    signer,
		regServerPub: regsecure.SigningPublicB64(signer),
		regConnSem:   make(chan struct{}, 1),
	}
	httpServer := httptest.NewServer(http.HandlerFunc(server.handleRegistrationWS))
	defer httpServer.Close()

	wsURL := "ws" + strings.TrimPrefix(httpServer.URL, "http") + "/api/game/reg-ws"
	conn, err := realtime.Dial(context.Background(), wsURL, http.Header{})
	if err != nil {
		t.Fatalf("dial: %v", err)
	}
	defer conn.Close()

	client, err := regsecure.NewClientSession(server.regServerPub)
	if err != nil {
		t.Fatalf("client: %v", err)
	}
	hello, err := client.Hello("android", "8.0.0")
	if err != nil {
		t.Fatalf("hello: %v", err)
	}
	if err := conn.WriteText(hello); err != nil {
		t.Fatalf("write hello: %v", err)
	}
	ack, err := conn.ReadMessage()
	if err != nil {
		t.Fatalf("read ack: %v", err)
	}
	if err := client.HandleAck(ack); err != nil {
		t.Fatalf("handle ack: %v", err)
	}

	auth, err := client.Auth("abc123", time.Now())
	if err != nil {
		t.Fatalf("auth: %v", err)
	}
	if err := conn.WriteText(auth); err != nil {
		t.Fatalf("write auth: %v", err)
	}
	ready, err := conn.ReadMessage()
	if err != nil {
		t.Fatalf("read ready: %v", err)
	}
	if err := client.HandleReady(ready); err != nil {
		t.Fatalf("handle ready: %v", err)
	}
}

func TestRegistrationWSFullFrame(t *testing.T) {
	signer, err := regsecure.GenerateSigningKey()
	if err != nil {
		t.Fatalf("signer: %v", err)
	}
	server := &Server{
		cfg: config.Config{
			RegWSEnabled:     true,
			RegHTTPEnabled:   false,
			RegAttestMode:    "off",
			RegPowDifficulty: 8,
		},
		logger:       slog.Default(),
		regSigner:    signer,
		regServerPub: regsecure.SigningPublicB64(signer),
		regConnSem:   make(chan struct{}, 1),
		regCreateOverride: func(context.Context, gameRegistrationRequest, string, string, string) registrationOutcome {
			return registrationSuccess(map[string]any{"message": "注册成功"})
		},
	}
	server.settingValues = map[string]string{
		settingRegistrationCaptcha:    "false",
		settingRegistrationDailyLimit: "0",
	}
	server.settingLoadedAt = time.Now()
	server.registrationGuard = newRegistrationGuard(nil, config.Config{}, slog.Default())

	httpServer := httptest.NewServer(http.HandlerFunc(server.handleRegistrationWS))
	defer httpServer.Close()

	wsURL := "ws" + strings.TrimPrefix(httpServer.URL, "http") + "/api/game/reg-ws"
	conn, err := realtime.Dial(context.Background(), wsURL, http.Header{})
	if err != nil {
		t.Fatalf("dial: %v", err)
	}
	defer conn.Close()

	client, err := regsecure.NewClientSession(server.regServerPub)
	if err != nil {
		t.Fatalf("client: %v", err)
	}
	hello, _ := client.Hello("android", "8.0.0")
	if err := conn.WriteText(hello); err != nil {
		t.Fatalf("hello: %v", err)
	}
	ack, err := conn.ReadMessage()
	if err != nil {
		t.Fatalf("ack: %v", err)
	}
	if err := client.HandleAck(ack); err != nil {
		t.Fatalf("handle ack: %v", err)
	}
	auth, _ := client.Auth("abc123", time.Now())
	if err := conn.WriteText(auth); err != nil {
		t.Fatalf("auth: %v", err)
	}
	ready, err := conn.ReadMessage()
	if err != nil {
		t.Fatalf("ready: %v", err)
	}
	if err := client.HandleReady(ready); err != nil {
		t.Fatalf("handle ready: %v", err)
	}
	nonce, err := client.SolvePoW()
	if err != nil {
		t.Fatalf("pow: %v", err)
	}
	payload, _ := json.Marshal(map[string]any{
		"loginName":      "abc123",
		"nickname":       "玩家",
		"password":       "111111",
		"avatarIndex":    "1",
		"deviceId":       "",
		"devicePlatform": "android",
		"powNonce":       nonce,
	})
	frame, err := client.Seal(payload, time.Now())
	if err != nil {
		t.Fatalf("seal: %v", err)
	}
	if err := conn.WriteBinary(frame); err != nil {
		t.Fatalf("write frame: %v", err)
	}
	resultFrame, err := conn.ReadMessage()
	if err != nil {
		t.Fatalf("read result: %v", err)
	}
	plain, err := client.Open(resultFrame, time.Now())
	if err != nil {
		t.Fatalf("open result: %v", err)
	}
	var result struct {
		OK bool `json:"ok"`
	}
	if err := json.Unmarshal(plain, &result); err != nil || !result.OK {
		t.Fatalf("unexpected result: %s err=%v", plain, err)
	}
}
