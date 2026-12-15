package api

import (
	"sync"
	"time"
)

// tokenBucket 是进程内的全局限速桶，用来兜住匿名接口 / WS 握手这类低成本攻击面。
// nil 接收者视为不限速，方便测试里手工构造的精简 Server。
type tokenBucket struct {
	mu     sync.Mutex
	rate   float64
	burst  float64
	tokens float64
	last   time.Time
}

func newTokenBucket(ratePerSecond float64, burst int) *tokenBucket {
	if ratePerSecond <= 0 || burst <= 0 {
		return nil
	}
	return &tokenBucket{rate: ratePerSecond, burst: float64(burst), tokens: float64(burst)}
}

// allow 尝试取一个令牌。now 由调用方传入，便于单元测试控制时间。
func (b *tokenBucket) allow(now time.Time) bool {
	if b == nil {
		return true
	}
	b.mu.Lock()
	defer b.mu.Unlock()
	if b.last.IsZero() {
		b.last = now
		b.tokens = b.burst
	} else if now.After(b.last) {
		elapsed := now.Sub(b.last).Seconds()
		b.tokens += elapsed * b.rate
		if b.tokens > b.burst {
			b.tokens = b.burst
		}
		b.last = now
	}
	if b.tokens < 1 {
		return false
	}
	b.tokens--
	return true
}

// allowWSHandshake 在升级 WebSocket 之前做握手尝试限速。
// 高防四层转发拿不到真实用户 IP，源站看到的都是高防出口 IP，所以只使用全局令牌桶；
// 设备/账号维度的限制放在握手识别出 device key 之后执行。
func (s *Server) allowWSHandshake(global *tokenBucket) bool {
	return global.allow(time.Now())
}
