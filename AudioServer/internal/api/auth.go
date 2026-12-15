package api

import (
	"context"
	"crypto/hmac"
	"crypto/sha256"
	"encoding/base64"
	"encoding/json"
	"errors"
	"net"
	"net/http"
	"strings"
	"sync"
	"time"
)

type audioTicketPayload struct {
	Guuid  string `json:"guuid"`
	Name   string `json:"name"`
	Avatar string `json:"avatar"`
	Issued int64  `json:"iat"`
	Expiry int64  `json:"exp"`
	Nonce  string `json:"nonce"`
}

func signAudioTicket(key []byte, encoded string) string {
	mac := hmac.New(sha256.New, key)
	mac.Write([]byte("dc1." + encoded))
	return base64.RawURLEncoding.EncodeToString(mac.Sum(nil))
}

// verifyAudioTicket 校验 XuanManager 签发的 dc1 短时票据，返回玩家 guuid。
func verifyAudioTicket(ticket string, key []byte) (string, error) {
	if len(key) < 32 {
		return "", errors.New("ticket key unavailable")
	}
	parts := strings.Split(strings.TrimSpace(ticket), ".")
	if len(parts) != 3 || parts[0] != "dc1" || parts[1] == "" || parts[2] == "" {
		return "", errors.New("bad ticket")
	}
	expected := signAudioTicket(key, parts[1])
	if !hmac.Equal([]byte(expected), []byte(parts[2])) {
		return "", errors.New("bad signature")
	}
	body, err := base64.RawURLEncoding.DecodeString(parts[1])
	if err != nil {
		return "", errors.New("bad payload")
	}
	var payload audioTicketPayload
	if err := json.Unmarshal(body, &payload); err != nil {
		return "", errors.New("bad payload")
	}
	now := time.Now()
	issued := time.Unix(payload.Issued, 0)
	expiry := time.Unix(payload.Expiry, 0)
	if strings.TrimSpace(payload.Guuid) == "" || expiry.Before(now) || issued.After(now.Add(time.Minute)) ||
		expiry.Sub(issued) > 10*time.Minute {
		return "", errors.New("expired ticket")
	}
	return strings.TrimSpace(payload.Guuid), nil
}

// isDirectLoopbackRequest 只认可源站本机直连（ChatTool 内部调用/健康检查），
// 经 Caddy 反代来的公网请求一定带转发头，必须走玩家票据。
func isDirectLoopbackRequest(r *http.Request) bool {
	host, _, err := net.SplitHostPort(r.RemoteAddr)
	if err != nil {
		host = r.RemoteAddr
	}
	ip := net.ParseIP(strings.TrimSpace(host))
	if ip == nil || !ip.IsLoopback() {
		return false
	}
	for _, key := range []string{"X-Forwarded-For", "X-Forwarded-Host", "X-Real-IP", "Forwarded"} {
		if strings.TrimSpace(r.Header.Get(key)) != "" {
			return false
		}
	}
	return true
}

func (s *Server) authenticateAudioRequest(r *http.Request) (string, bool) {
	if isDirectLoopbackRequest(r) {
		return "internal", true
	}
	ticket := strings.TrimSpace(r.Header.Get("X-Audio-Ticket"))
	if ticket == "" {
		ticket = strings.TrimSpace(r.URL.Query().Get("ticket"))
	}
	principal, err := verifyAudioTicket(ticket, []byte(s.config.Security.TicketKey))
	if err != nil {
		return "", false
	}
	return principal, true
}

// audioQuota 是单玩家的起点/上传频率与并发配额（高防后没有真实 IP，不能按 IP 限）。
type audioQuota struct {
	mu       sync.Mutex
	starts   map[string][]time.Time
	active   map[string]int
	maxStart int
	window   time.Duration
	maxOpen  int
}

func newAudioQuota() *audioQuota {
	return &audioQuota{starts: map[string][]time.Time{}, active: map[string]int{},
		maxStart: 12, window: time.Minute, maxOpen: 4}
}

func (q *audioQuota) allowStart(principal string) bool {
	q.mu.Lock()
	defer q.mu.Unlock()
	now := time.Now()
	cutoff := now.Add(-q.window)
	kept := q.starts[principal][:0]
	for _, at := range q.starts[principal] {
		if at.After(cutoff) {
			kept = append(kept, at)
		}
	}
	if len(kept) >= q.maxStart {
		q.starts[principal] = kept
		return false
	}
	q.starts[principal] = append(kept, now)
	return true
}

func (q *audioQuota) acquire(principal string) bool {
	q.mu.Lock()
	defer q.mu.Unlock()
	if q.active[principal] >= q.maxOpen {
		return false
	}
	q.active[principal]++
	return true
}

func (q *audioQuota) release(principal string) {
	q.mu.Lock()
	defer q.mu.Unlock()
	if q.active[principal] > 0 {
		q.active[principal]--
	}
}

func audioContextWithPrincipal(parent context.Context, principal string) context.Context {
	type key struct{}
	return context.WithValue(parent, key{}, principal)
}
