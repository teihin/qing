package api

import (
	"sync"
	"time"
)

// keyedTokenBucket 是按设备/账号维度的进程内令牌桶。
// 用于登录取票：全局桶只负责承载总入口流量，认证后还要防止单设备/单账号刷票。
type keyedTokenBucket struct {
	mu      sync.Mutex
	rate    float64
	burst   float64
	ttl     time.Duration
	buckets map[string]*keyedBucket
	sweptAt time.Time
}

type keyedBucket struct {
	tokens float64
	last   time.Time
}

func newKeyedTokenBucket(ratePerSecond, burst float64, ttl time.Duration) *keyedTokenBucket {
	if ratePerSecond <= 0 || burst <= 0 {
		return nil
	}
	return &keyedTokenBucket{
		rate:    ratePerSecond,
		burst:   burst,
		ttl:     ttl,
		buckets: make(map[string]*keyedBucket),
	}
}

// allow 尝试从 key 对应的桶中取一个令牌；now 由调用方传入，便于单测。
func (b *keyedTokenBucket) allow(key string, now time.Time) bool {
	if b == nil || key == "" {
		return true
	}
	b.mu.Lock()
	defer b.mu.Unlock()
	entry := b.buckets[key]
	if entry == nil {
		entry = &keyedBucket{tokens: b.burst, last: now}
		b.buckets[key] = entry
	} else if now.After(entry.last) {
		entry.tokens += now.Sub(entry.last).Seconds() * b.rate
		if entry.tokens > b.burst {
			entry.tokens = b.burst
		}
		entry.last = now
	}
	// 低频清理长时间不用的 key，避免海量匿名/设备 key 让 map 无限增长。
	if b.sweptAt.IsZero() || now.Sub(b.sweptAt) > time.Minute {
		for k, v := range b.buckets {
			if now.Sub(v.last) > b.ttl {
				delete(b.buckets, k)
			}
		}
		b.sweptAt = now
	}
	if entry.tokens < 1 {
		return false
	}
	entry.tokens--
	return true
}
