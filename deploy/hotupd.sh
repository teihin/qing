#!/usr/bin/env bash
# hotupd 热更限速网关的启动/停止/状态脚本。
#
# 与其他服务（chattool、audio-server）保持一致：由 cron 每分钟调用一次，
# 已在运行时打印 "already running" 并退出 0，供 watchdog 过滤日志。
#
# 注意：不能用 pkill -f "bin/hotupd -addr" 做停止，那会把执行该命令的 shell
# 自身一起匹配杀掉；必须按进程名精确结束。
set -euo pipefail

deploy_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
pid_file="${deploy_dir}/run/hotupd.pid"
log_file="${deploy_dir}/logs/hotupd.log"
health_url="http://127.0.0.1:8895/up/version.manifest"
config_url="http://127.0.0.1:8891/api/internal/hotupd-config"

# 50Mbps 出口：热更最多 40Mbps（5MB/s），留 10Mbps 给游戏长连接。
# 并发上限刻意放宽：客户端对 429 是硬失败且不重试，常态绝不能触发。
BANDWIDTH_MB=5
BIG_FILE_KB=512
MAX_GLOBAL=512
MAX_CONN=2048

alive() {
  local pid
  pid="$(pgrep -x hotupd 2>/dev/null | head -1 || true)"
  [[ -n "${pid}" ]] && kill -0 "${pid}" 2>/dev/null
}

healthy() {
  curl --fail --silent --max-time 2 "${health_url}" >/dev/null 2>&1
}

start() {
  if alive; then
    echo "hotupd already running"
    exit 0
  fi
  mkdir -p "${deploy_dir}/run" "${deploy_dir}/logs"
  setsid nohup "${deploy_dir}/bin/hotupd" \
    -addr 127.0.0.1:8895 \
    -root /www/html \
    -bandwidth-mb "${BANDWIDTH_MB}" \
    -big-file-threshold-kb "${BIG_FILE_KB}" \
    -max-global "${MAX_GLOBAL}" \
    -max-conn "${MAX_CONN}" \
    -config-url "${config_url}" \
    -poll-sec 10 \
    >>"${log_file}" 2>&1 < /dev/null &

  for _ in {1..20}; do
    if healthy; then
      pgrep -x hotupd | head -1 > "${pid_file}" || true
      echo "hotupd started"
      exit 0
    fi
    sleep 0.25
  done
  echo "hotupd did not become ready" >&2
  exit 1
}

stop() {
  if ! alive; then
    echo "hotupd not running"
    rm -f "${pid_file}"
    exit 0
  fi
  pkill -x hotupd || true
  for _ in {1..30}; do
    if ! alive; then
      rm -f "${pid_file}"
      echo "hotupd stopped"
      exit 0
    fi
    sleep 0.1
  done
  echo "hotupd did not stop" >&2
  exit 1
}

status() {
  if alive; then
    echo "hotupd running pid=$(pgrep -x hotupd | head -1)"
    echo -n "config: "
    curl --silent --max-time 3 "${config_url}" || echo "(unreachable)"
    echo
  else
    echo "hotupd not running"
    exit 1
  fi
}

case "${1:-start}" in
  start) start ;;
  stop) stop ;;
  restart) stop; start ;;
  status) status ;;
  *) echo "用法: $0 {start|stop|restart|status}" >&2; exit 2 ;;
esac
