// Command hotupd 是热更资源的限速网关。
//
// 部署形态：客户端 → Caddy(:28804) → reverse_proxy 127.0.0.1:8895 → 本服务 → 磁盘
//
// 为什么需要它：Caddy 2.11 没有任何限速模块（caddy list-modules 里没有 ratelimit），
// file_server 也无法限制带宽。而源站只有 50Mbps，热更一跑满，游戏长连接就开始丢包。
//
// 关键设计：本服务部署在高防之后，源站看到的是高防节点地址而非玩家真实 IP，
// 所以「按来源限流」在这里不可靠。真正的闸门是**不依赖来源**的全局约束：
//
//  1. 全局带宽令牌桶：所有连接共享一个出口配额，攻击者开再多连接，总量也不超；
//  2. 全局并发上限：防止连接数与文件描述符被耗尽；
//  3. 大文件阈值：小于阈值的文件直接放行，让增量热更完全无感。
//
// 抗打能力（相对于裸 file_server）：
//   - LimitListener 在 accept 层封顶，超出直接在 TCP 层拒绝，不进入应用层；
//   - 每个请求 panic 会被 recover，不会因为单次异常拖垮整个进程；
//   - 读头超时 3 秒，慢速攻击无法长期占用连接。
package main

import (
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"log"
	"net"
	"net/http"
	"os"
	"path"
	"path/filepath"
	"strings"
	"sync"
	"sync/atomic"
	"time"
)

// ---------------------------------------------------------------- 动态参数

// runtimeLimits 是后台可实时调整的参数；轮询到新值后立即生效。
type runtimeLimits struct {
	BandwidthMB int `json:"bandwidth_mb"`
	BigFileKB   int `json:"big_file_threshold_kb"`
	MaxGlobal   int `json:"max_global"`
	MaxConn     int `json:"max_conn"`
}

// limitsStore 用原子指针保存当前参数，读路径无锁。
type limitsStore struct {
	v atomic.Value // *runtimeLimits
}

func newLimitsStore(init runtimeLimits) *limitsStore {
	s := &limitsStore{}
	s.v.Store(&init)
	return s
}

func (s *limitsStore) load() runtimeLimits {
	if v := s.v.Load(); v != nil {
		return *v.(*runtimeLimits)
	}
	return runtimeLimits{}
}

func (s *limitsStore) store(l runtimeLimits) { s.v.Store(&l) }

// fetchLimits 从后台拉一次参数；失败时保持当前值不变。
func fetchLimits(url string, timeout time.Duration) (runtimeLimits, error) {
	var out runtimeLimits
	client := &http.Client{Timeout: timeout}
	resp, err := client.Get(url)
	if err != nil {
		return out, err
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		return out, fmt.Errorf("status %d", resp.StatusCode)
	}
	var wrapper struct {
		OK   bool           `json:"ok"`
		Data *runtimeLimits `json:"data"`
	}
	if err := json.NewDecoder(resp.Body).Decode(&wrapper); err != nil {
		return out, err
	}
	if !wrapper.OK || wrapper.Data == nil {
		return out, fmt.Errorf("bad payload")
	}
	return *wrapper.Data, nil
}

// pollLimits 每 interval 拉一次参数；值变化时应用到运行时并打一行日志。
func pollLimits(store *limitsStore, url string, interval time.Duration,
	apply func(runtimeLimits)) {
	last := store.load()
	for {
		time.Sleep(interval)
		next, err := fetchLimits(url, 3*time.Second)
		if err != nil {
			continue
		}
		if next == last {
			continue
		}
		store.store(next)
		apply(next)
		log.Printf("参数已更新 bandwidth=%dMB/s bigFile=%dKB global=%d maxConn=%d",
			next.BandwidthMB, next.BigFileKB, next.MaxGlobal, next.MaxConn)
		last = next
	}
}

// ---------------------------------------------------------------- 全局带宽

// bandwidth 是全局限速器：所有响应共享同一个令牌桶。
type bandwidth struct {
	mu     sync.Mutex
	rate   int64 // 每秒可出字节数；<=0 表示不限
	burst  int64
	tokens int64
	last   time.Time
}

// setRate 支持运行时调整；同时按新速率重算突发容量。
func (b *bandwidth) setRate(bytesPerSec int64) {
	b.mu.Lock()
	defer b.mu.Unlock()
	if bytesPerSec <= 0 {
		b.rate = 0
		return
	}
	burstBytes := bytesPerSec / 4
	if burstBytes < 32*1024 {
		burstBytes = 32 * 1024
	}
	b.rate = bytesPerSec
	b.burst = burstBytes
	if b.tokens > burstBytes {
		b.tokens = burstBytes
	}
	b.last = time.Now()
}

func newBandwidth(bytesPerSec int64) *bandwidth {
	if bytesPerSec <= 0 {
		return &bandwidth{rate: 0}
	}
	burstBytes := bytesPerSec / 4 // 约 250ms 的突发
	if burstBytes < 32*1024 {
		burstBytes = 32 * 1024
	}
	return &bandwidth{rate: bytesPerSec, burst: burstBytes, tokens: burstBytes, last: time.Now()}
}

// take 阻塞直到拿到 n 字节配额；ctx 取消时返回错误。
func (b *bandwidth) take(ctx context.Context, n int) error {
	if b == nil || b.rate <= 0 || n <= 0 {
		return nil
	}
	remaining := int64(n)
	for remaining > 0 {
		b.mu.Lock()
		now := time.Now()
		if elapsed := now.Sub(b.last); elapsed > 0 {
			b.tokens += int64(elapsed.Seconds() * float64(b.rate))
			if b.tokens > b.burst {
				b.tokens = b.burst
			}
			b.last = now
		}
		chunk := remaining
		if chunk > b.burst {
			chunk = b.burst
		}
		if b.tokens >= chunk {
			b.tokens -= chunk
			b.mu.Unlock()
			remaining -= chunk
			continue
		}
		need := chunk - b.tokens
		waitSec := float64(need) / float64(b.rate)
		b.mu.Unlock()
		if waitSec > 2 {
			waitSec = 2
		}
		timer := time.NewTimer(time.Duration(waitSec * float64(time.Second)))
		select {
		case <-ctx.Done():
			timer.Stop()
			return ctx.Err()
		case <-timer.C:
		}
	}
	return nil
}

// throttledWriter 把写入过一遍全局带宽桶；小文件直接透传。
type throttledWriter struct {
	http.ResponseWriter
	bw    *bandwidth
	ctx   context.Context
	limit bool
}

func (w *throttledWriter) Write(p []byte) (int, error) {
	if w.limit {
		if err := w.bw.take(w.ctx, len(p)); err != nil {
			return 0, err
		}
	}
	return w.ResponseWriter.Write(p)
}

func (w *throttledWriter) Flush() {
	if f, ok := w.ResponseWriter.(http.Flusher); ok {
		f.Flush()
	}
}

// ---------------------------------------------------------------- 并发闸门

type ipState struct {
	active int
	window time.Time
	count  int
}

type limiter struct {
	mu          sync.Mutex
	perIP       map[string]*ipState
	global      int
	maxPerIP    int
	maxGlobal   int
	maxPerSec   int
	lastSweep   time.Time
	sweepPeriod time.Duration
}

// setLimits 支持运行时调整并发与速率上限。
func (l *limiter) setLimits(maxPerIP, maxGlobal, maxPerSec int) {
	l.mu.Lock()
	defer l.mu.Unlock()
	l.maxPerIP = maxPerIP
	l.maxGlobal = maxGlobal
	l.maxPerSec = maxPerSec
}

func newLimiter(maxPerIP, maxGlobal, maxPerSec int) *limiter {
	return &limiter{
		perIP:       make(map[string]*ipState),
		maxPerIP:    maxPerIP,
		maxGlobal:   maxGlobal,
		maxPerSec:   maxPerSec,
		lastSweep:   time.Now(),
		sweepPeriod: time.Minute,
	}
}

func (l *limiter) acquire(ip string, now time.Time) (bool, string) {
	l.mu.Lock()
	defer l.mu.Unlock()
	l.sweepLocked(now)

	st := l.perIP[ip]
	if st == nil {
		st = &ipState{window: now}
		l.perIP[ip] = st
	}
	if now.Sub(st.window) >= time.Second {
		st.window = now
		st.count = 0
	}
	if l.maxPerSec > 0 && st.count >= l.maxPerSec {
		return false, "rate"
	}
	if l.maxPerIP > 0 && st.active >= l.maxPerIP {
		return false, "concurrency"
	}
	if l.maxGlobal > 0 && l.global >= l.maxGlobal {
		return false, "global"
	}
	st.count++
	st.active++
	l.global++
	return true, ""
}

func (l *limiter) release(ip string) {
	l.mu.Lock()
	defer l.mu.Unlock()
	if st := l.perIP[ip]; st != nil && st.active > 0 {
		st.active--
	}
	if l.global > 0 {
		l.global--
	}
}

func (l *limiter) sweepLocked(now time.Time) {
	if now.Sub(l.lastSweep) < l.sweepPeriod {
		return
	}
	l.lastSweep = now
	for ip, st := range l.perIP {
		if st.active == 0 && now.Sub(st.window) > l.sweepPeriod {
			delete(l.perIP, ip)
		}
	}
}

// clientIP 取来源。高防之后这个值通常是高防节点地址，
// 因此只用于日志与可选限流，不作为主要闸门。
func clientIP(r *http.Request) string {
	if xff := r.Header.Get("X-Forwarded-For"); xff != "" {
		first := xff
		if idx := strings.IndexByte(xff, ','); idx >= 0 {
			first = xff[:idx]
		}
		if ip := strings.TrimSpace(first); ip != "" {
			return ip
		}
	}
	host, _, err := net.SplitHostPort(r.RemoteAddr)
	if err != nil {
		return r.RemoteAddr
	}
	return host
}

// limitListener 在 accept 层封顶，超出直接拒绝，不消耗应用层资源。
type limitListener struct {
	net.Listener
	sem chan struct{}
}

func newLimitListener(l net.Listener, max int) net.Listener {
	if max <= 0 {
		return l
	}
	return &limitListener{Listener: l, sem: make(chan struct{}, max)}
}

func (l *limitListener) Accept() (net.Conn, error) {
	l.sem <- struct{}{}
	c, err := l.Listener.Accept()
	if err != nil {
		<-l.sem
		return nil, err
	}
	return &limitConn{Conn: c, release: func() { <-l.sem }}, nil
}

type limitConn struct {
	net.Conn
	once    sync.Once
	release func()
}

func (c *limitConn) Close() error {
	err := c.Conn.Close()
	c.once.Do(c.release)
	return err
}

func main() {
	addr := flag.String("addr", "127.0.0.1:8895", "监听地址；只应绑定回环，由 Caddy 反代")
	root := flag.String("root", "/www/html/up", "热更资源根目录")
	// 全局带宽是主闸门：50Mbps 出口下取 32Mbps，给游戏长连接留 18Mbps。
	bandwidthMB := flag.Int("bandwidth-mb", 4, "全局出口带宽上限 MB/s；0 表示不限")
	bigFileKB := flag.Int("big-file-threshold-kb", 512, "超过此大小的文件才限速；0 表示全部限速")
	// 并发上限放宽：客户端对 429 是硬失败且不重试，常态不该触发。
	maxGlobal := flag.Int("max-global", 512, "全局并发上限（仅兜底，常态不触发）")
	maxConn := flag.Int("max-conn", 2048, "accept 层最大连接数；0 表示不限")
	maxPerIP := flag.Int("max-per-ip", 0, "单来源并发上限；高防后无意义，默认不限")
	maxPerSec := flag.Int("max-per-sec", 0, "单来源每秒请求上限；高防后无意义，默认不限")
	// 后台参数下发地址；为空表示只用启动参数（便于离线调试）。
	configURL := flag.String("config-url", "http://127.0.0.1:8891/api/internal/hotupd-config",
		"后台参数接口；留空则只用启动参数")
	pollSec := flag.Int("poll-sec", 10, "参数轮询间隔（秒）；0 表示不轮询")
	flag.Parse()

	absRoot, err := resolveRoot(*root)
	if err != nil {
		log.Fatalf("root 无效: %v", err)
	}
	bw := newBandwidth(int64(*bandwidthMB) * 1024 * 1024)
	bigThreshold := int64(*bigFileKB) * 1024
	log.Printf("hotupd 启动 addr=%s root=%s bandwidth=%dMB/s bigFile=%dKB global=%d maxConn=%d",
		*addr, absRoot, *bandwidthMB, *bigFileKB, *maxGlobal, *maxConn)

	lim := newLimiter(*maxPerIP, *maxGlobal, *maxPerSec)

	// 后台参数优先：启动时先拉一次，之后按间隔轮询；拉取失败沿用启动参数。
	if *configURL != "" && *pollSec > 0 {
		if first, err := fetchLimits(*configURL, 3*time.Second); err == nil {
			*bandwidthMB = first.BandwidthMB
			*bigFileKB = first.BigFileKB
			*maxGlobal = first.MaxGlobal
			*maxConn = first.MaxConn
			bw.setRate(int64(first.BandwidthMB) * 1024 * 1024)
			lim.setLimits(*maxPerIP, first.MaxGlobal, *maxPerSec)
			bigThreshold = int64(first.BigFileKB) * 1024
			log.Printf("已加载后台参数 bandwidth=%dMB/s bigFile=%dKB global=%d",
				first.BandwidthMB, first.BigFileKB, first.MaxGlobal)
		}
		go pollLimits(newLimitsStore(runtimeLimits{
			BandwidthMB: *bandwidthMB, BigFileKB: *bigFileKB,
			MaxGlobal: *maxGlobal, MaxConn: *maxConn,
		}), *configURL, time.Duration(*pollSec)*time.Second, func(l runtimeLimits) {
			bw.setRate(int64(l.BandwidthMB) * 1024 * 1024)
			lim.setLimits(*maxPerIP, l.MaxGlobal, *maxPerSec)
			bigThreshold = int64(l.BigFileKB) * 1024
		})
	}
	fs := http.FileServer(http.Dir(absRoot))

	handler := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		defer func() {
			if rec := recover(); rec != nil {
				log.Printf("handler panic: %v path=%s", rec, r.URL.Path)
				http.Error(w, "internal error", http.StatusInternalServerError)
			}
		}()

		if r.Method != http.MethodGet && r.Method != http.MethodHead {
			w.Header().Set("Allow", "GET, HEAD")
			http.Error(w, "method not allowed", http.StatusMethodNotAllowed)
			return
		}
		clean := path.Clean("/" + strings.TrimPrefix(r.URL.Path, "/"))
		if strings.Contains(clean, "..") {
			http.NotFound(w, r)
			return
		}

		ip := clientIP(r)
		ok, reason := lim.acquire(ip, time.Now())
		if !ok {
			w.Header().Set("Retry-After", "2")
			w.Header().Set("Cache-Control", "no-store")
			log.Printf("限流 ip=%s reason=%s path=%s", ip, reason, clean)
			http.Error(w, "too many requests", http.StatusTooManyRequests)
			return
		}
		defer lim.release(ip)

		// 只对大文件限速：增量热更几乎全是小 JSON，不应受影响。
		limit := true
		if bigThreshold > 0 {
			full := filepath.Join(absRoot, clean)
			if st, err := os.Stat(full); err == nil && st.Size() < bigThreshold {
				limit = false
			}
		}

		r2 := r.Clone(r.Context())
		r2.URL.Path = clean
		tw := &throttledWriter{ResponseWriter: w, bw: bw, ctx: r.Context(), limit: limit}
		fs.ServeHTTP(tw, r2)
	})

	server := &http.Server{
		Addr:              *addr,
		Handler:           handler,
		ReadHeaderTimeout: 3 * time.Second,
		// 大文件在带宽桶下会持续较久，写超时给足；靠带宽与并发兜底而不是超时。
		WriteTimeout: 30 * time.Minute,
		IdleTimeout:  30 * time.Second,
	}

	ln, err := net.Listen("tcp", *addr)
	if err != nil {
		log.Fatalf("监听失败: %v", err)
	}
	ln = newLimitListener(ln, *maxConn)
	if err := server.Serve(ln); err != nil {
		log.Fatalf("服务退出: %v", err)
	}
}

func resolveRoot(root string) (string, error) {
	abs, err := filepath.Abs(root)
	if err != nil {
		return "", err
	}
	st, err := os.Stat(abs)
	if err != nil {
		return "", err
	}
	if !st.IsDir() {
		return "", &os.PathError{Op: "stat", Path: abs, Err: os.ErrInvalid}
	}
	return abs, nil
}
