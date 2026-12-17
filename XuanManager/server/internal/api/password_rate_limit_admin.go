package api

import (
	"context"
	"math"
	"net/http"
	"sort"
	"strings"
	"time"
)

// passwordAttemptLimiter 的只读快照与手动解除入口：仅服务后台「临时限流封禁」列表使用。
// 这些锁是进程内内存状态，不写数据库；重启 XuanManager 会清空。

type passwordAttemptLock struct {
	Key         string
	StartedAt   time.Time
	Failures    int
	LockedUntil time.Time
}

type passwordRateLimitItem struct {
	Limiter             string    `json:"limiter"`
	Key                 string    `json:"key"`
	Scope               string    `json:"scope"`
	Subject             string    `json:"subject"`
	Failures            int       `json:"failures"`
	MaxFailures         int       `json:"maxFailures"`
	WindowSeconds       int64     `json:"windowSeconds"`
	LockDurationSeconds int64     `json:"lockDurationSeconds"`
	StartedAt           time.Time `json:"startedAt"`
	LockedAt            time.Time `json:"lockedAt"`
	LockedUntil         time.Time `json:"lockedUntil"`
	RemainingSeconds    int64     `json:"remainingSeconds"`
}

func (l *passwordAttemptLimiter) lockedSnapshot(now time.Time) []passwordAttemptLock {
	if l == nil {
		return nil
	}
	l.mu.Lock()
	defer l.mu.Unlock()
	out := make([]passwordAttemptLock, 0, len(l.entries))
	for key, entry := range l.entries {
		if entry.LockedUntil.IsZero() {
			continue
		}
		if !now.Before(entry.LockedUntil) {
			delete(l.entries, key)
			continue
		}
		out = append(out, passwordAttemptLock{
			Key:         key,
			StartedAt:   entry.StartedAt,
			Failures:    entry.Failures,
			LockedUntil: entry.LockedUntil,
		})
	}
	sort.Slice(out, func(i, j int) bool {
		return out[i].LockedUntil.Before(out[j].LockedUntil)
	})
	return out
}

func (l *passwordAttemptLimiter) unlock(key string) bool {
	if l == nil || strings.TrimSpace(key) == "" {
		return false
	}
	l.mu.Lock()
	defer l.mu.Unlock()
	if _, ok := l.entries[key]; !ok {
		return false
	}
	delete(l.entries, key)
	return true
}

func describePasswordLimitKey(limiter, key string) (scope, subject string) {
	subject = key
	scope = "密码验证"
	if limiter == "account" {
		switch {
		case strings.HasPrefix(key, "loginticket-account:"):
			return "登录取票", strings.TrimPrefix(key, "loginticket-account:")
		case strings.HasPrefix(key, "ticket-account:"):
			return "客服/语音票据", strings.TrimPrefix(key, "ticket-account:")
		case strings.HasPrefix(key, "pay-"):
			return "修改交易密码", strings.TrimPrefix(key, "pay-")
		case strings.HasPrefix(key, "account:"):
			return "自助改登录密码", strings.TrimPrefix(key, "account:")
		}
		return scope, subject
	}
	switch {
	case strings.HasPrefix(key, "loginticket-client:account:"):
		return "登录取票（账号兜底）", strings.TrimPrefix(key, "loginticket-client:account:")
	case strings.HasPrefix(key, "loginticket-client:"):
		return "登录取票（设备）", strings.TrimPrefix(key, "loginticket-client:")
	case strings.HasPrefix(key, "ticket-client:"):
		return "客服/语音票据（设备）", strings.TrimPrefix(key, "ticket-client:")
	case strings.HasPrefix(key, "pay-client-"):
		return "修改交易密码（设备）", strings.TrimPrefix(key, "pay-client-")
	case strings.HasPrefix(key, "client:"):
		return "自助改登录密码（设备）", strings.TrimPrefix(key, "client:")
	}
	return "设备验证", subject
}

func (s *Server) collectPasswordRateLimits(now time.Time) []passwordRateLimitItem {
	items := make([]passwordRateLimitItem, 0)
	appendLimiter := func(limiter string, l *passwordAttemptLimiter) {
		if l == nil {
			return
		}
		for _, entry := range l.lockedSnapshot(now) {
			scope, subject := describePasswordLimitKey(limiter, entry.Key)
			remaining := entry.LockedUntil.Sub(now).Seconds()
			if remaining < 1 {
				remaining = 1
			}
			lockedAt := entry.LockedUntil.Add(-l.lockDuration)
			if lockedAt.Before(entry.StartedAt) {
				lockedAt = entry.StartedAt
			}
			items = append(items, passwordRateLimitItem{
				Limiter:             limiter,
				Key:                 entry.Key,
				Scope:               scope,
				Subject:             subject,
				Failures:            entry.Failures,
				MaxFailures:         l.maxFailures,
				WindowSeconds:       int64(l.window / time.Second),
				LockDurationSeconds: int64(l.lockDuration / time.Second),
				StartedAt:           entry.StartedAt,
				LockedAt:            lockedAt,
				LockedUntil:         entry.LockedUntil,
				RemainingSeconds:    int64(math.Ceil(remaining)),
			})
		}
	}
	appendLimiter("account", s.passwordAccountLimiter)
	appendLimiter("device", s.passwordIPLimiter)
	sort.Slice(items, func(i, j int) bool {
		if items[i].RemainingSeconds == items[j].RemainingSeconds {
			return items[i].Key < items[j].Key
		}
		return items[i].RemainingSeconds > items[j].RemainingSeconds
	})
	return items
}

func (s *Server) handleListPasswordRateLimits(w http.ResponseWriter, r *http.Request, _ principal) {
	now := time.Now()
	items := s.collectPasswordRateLimits(now)
	writeData(w, http.StatusOK, map[string]any{
		"items":      items,
		"total":      len(items),
		"serverTime": now,
	})
}

type unlockPasswordRateLimitRequest struct {
	Limiter string `json:"limiter"`
	Key     string `json:"key"`
	Confirm bool   `json:"confirm"`
}

func (s *Server) handleUnlockPasswordRateLimit(w http.ResponseWriter, r *http.Request, p principal) {
	var input unlockPasswordRateLimitRequest
	if !decodeJSON(w, r, &input) {
		return
	}
	if !input.Confirm {
		writeError(w, http.StatusBadRequest, "UNLOCK_CONFIRM_REQUIRED", "请确认手动解除该限流封禁")
		return
	}
	key := strings.TrimSpace(input.Key)
	if key == "" || len(key) > 300 {
		writeError(w, http.StatusBadRequest, "INVALID_LIMIT_KEY", "限流封禁标识无效")
		return
	}
	var limiter *passwordAttemptLimiter
	switch strings.TrimSpace(input.Limiter) {
	case "account":
		limiter = s.passwordAccountLimiter
	case "device":
		limiter = s.passwordIPLimiter
	default:
		writeError(w, http.StatusBadRequest, "INVALID_LIMITER", "限流类型无效")
		return
	}
	now := time.Now()
	var before any
	for _, item := range s.collectPasswordRateLimits(now) {
		if item.Limiter == input.Limiter && item.Key == key {
			before = item
			break
		}
	}
	if before == nil {
		writeError(w, http.StatusNotFound, "LOCK_NOT_FOUND", "该限流封禁不存在或已自动解除")
		return
	}
	if !limiter.unlock(key) {
		writeError(w, http.StatusNotFound, "LOCK_NOT_FOUND", "该限流封禁不存在或已自动解除")
		return
	}
	action := "game.rate_limit.unlock"
	s.logger.Info("manual password rate limit unlock", "operator", p.Username, "limiter", input.Limiter, "key", key, "ip", clientIP(r))
	s.audit(context.Background(), &p, action, "password_rate_limit", input.Limiter+":"+key,
		map[string]any{"limiter": input.Limiter, "key": key},
		before, map[string]any{"unlocked": true}, 0, "后台手动解除限流封禁", clientIP(r))
	writeData(w, http.StatusOK, map[string]any{"message": "限流封禁已解除，该账号/设备可立即重试"})
}
