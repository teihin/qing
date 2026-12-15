package api

// 热更限速网关（hotupd）的实时参数下发。
//
// 设计：hotupd 是独立进程，不连数据库；它每 10 秒向本服务拉一次参数。
// 这样后台改完即可生效，不需要重启网关，也不需要登录服务器改启动参数。
//
// 本接口只应被本机访问：主服务监听 127.0.0.1:8891，外部通过 Caddy 反代，
// 而这里显式校验来源必须是回环地址，避免被公网借道读取配置。

import (
	"context"
	"net"
	"net/http"
	"strconv"
	"strings"
)

// hotupdateLimits 是下发给 hotupd 的参数。字段为 0 表示「不限制」。
type hotupdateLimits struct {
	BandwidthMB int `json:"bandwidth_mb"`
	BigFileKB   int `json:"big_file_threshold_kb"`
	MaxGlobal   int `json:"max_global"`
	MaxConn     int `json:"max_conn"`
}

const (
	defaultHotupdateBandwidthMB = 4   // 32Mbps，50Mbps 出口下留 18Mbps 给游戏
	defaultHotupdateBigFileKB   = 512 // 小于此值的文件不限速
	// 并发类上限刻意放宽：客户端（Cocos 2.4）对 HTTP >=400 设置了 FAILONERROR 且不做重试，
	// 一旦返回 429 就是「热更直接失败」。所以并发闸门不能用来做常态限流，
	// 只做极端洪水时的兜底；真正管住带宽的是 bandwidth_mb。
	// 512 约可承载 85 个客户端同时更新（每端 6 并发）；2048 是 accept 层兜底。
	defaultHotupdateMaxGlobal = 512
	defaultHotupdateMaxConn   = 2048
)

// handleHotupdateConfig 返回当前生效的限速参数，供 hotupd 轮询。
func (s *Server) handleHotupdateConfig(w http.ResponseWriter, r *http.Request) {
	// 只允许本机直连。公网请求经 Caddy 反代后 RemoteAddr 同样是 127.0.0.1，
	// 因此必须同时拒绝带代理转发头的请求。
	if !isDirectLoopbackRequest(r) {
		writeError(w, http.StatusNotFound, "NOT_FOUND", "接口不存在")
		return
	}
	writeData(w, http.StatusOK, s.hotupdateLimits(r))
}

// hotupdateLimits 读取后台配置，缺省或非法时回落到默认值。
func (s *Server) hotupdateLimits(r *http.Request) hotupdateLimits {
	ctx := r.Context()
	return hotupdateLimits{
		BandwidthMB: clampHotupdate(s.platformSettingInt(ctx, settingHotupdateBandwidthMB, defaultHotupdateBandwidthMB), 0, 200),
		BigFileKB:   clampHotupdate(s.platformSettingInt(ctx, settingHotupdateBigFileKB, defaultHotupdateBigFileKB), 0, 102400),
		MaxGlobal:   clampHotupdate(s.platformSettingInt(ctx, settingHotupdateMaxGlobal, defaultHotupdateMaxGlobal), 0, 2000),
		MaxConn:     clampHotupdate(s.platformSettingInt(ctx, settingHotupdateMaxConn, defaultHotupdateMaxConn), 0, 20000),
	}
}

// platformSettingInt 读取整型配置；空值或非法返回 fallback。
func (s *Server) platformSettingInt(ctx context.Context, key string, fallback int) int {
	raw := strings.TrimSpace(s.platformSetting(ctx, key))
	if raw == "" {
		return fallback
	}
	value, err := strconv.Atoi(raw)
	if err != nil {
		return fallback
	}
	return value
}

func clampHotupdate(value, min, max int) int {
	if value < min {
		return min
	}
	if value > max {
		return max
	}
	return value
}

// isLoopbackRequest 判断请求是否来自本机。
func isLoopbackRequest(r *http.Request) bool {
	host, _, err := net.SplitHostPort(r.RemoteAddr)
	if err != nil {
		host = r.RemoteAddr
	}
	ip := net.ParseIP(strings.TrimSpace(host))
	return ip != nil && ip.IsLoopback()
}

// isDirectLoopbackRequest 只认可源站本机直连，不认可经 Caddy 等代理转发来的本机连接。
// 公网访问会带上 X-Forwarded-* 等头，必须拒绝。
func isDirectLoopbackRequest(r *http.Request) bool {
	if !isLoopbackRequest(r) {
		return false
	}
	for _, key := range []string{"X-Forwarded-For", "X-Forwarded-Host", "X-Real-IP", "Forwarded"} {
		if strings.TrimSpace(r.Header.Get(key)) != "" {
			return false
		}
	}
	return true
}
