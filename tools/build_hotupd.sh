#!/usr/bin/env bash
# 热更限速网关 hotupd：编译 / 上传 / 启动 / 回滚。
#
# 背景：源站 50Mbps，热更与游戏共用出口。Caddy 2.11 没有限速模块，
# file_server 无法限制带宽，热更一跑满游戏就开始丢包。
#
# 本脚本把 hotupd 部署到 /www/.xuanmanager/bin/，由普通用户运行，
# 不需要 root；改 Caddy 配置用现有的 NOPASSWD reload 权限。
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SERVER_SRC="$ROOT/XuanManager/server"
OUT_DIR="$ROOT/dist"
BIN="$OUT_DIR/hotupd"

DEPLOY_HOST="8.153.70.197"
DEPLOY_PORT="2233"
DEPLOY_USER="client_update"
DEPLOY_KEY="$HOME/.ssh/id_ed25519_newserver"
REMOTE_DIR="/www/.xuanmanager"
REMOTE_BIN="$REMOTE_DIR/bin/hotupd"

# 50Mbps 出口：留 18Mbps 给游戏，热更最多 32Mbps = 4MB/s
BANDWIDTH_MB=4
BIG_FILE_KB=512
MAX_GLOBAL=24
MAX_CONN=256

usage() {
    cat <<'EOF'
用法：
  ./tools/build_hotupd.sh build     只编译
  ./tools/build_hotupd.sh deploy    编译 + 上传 + 启动 + 改 Caddy + reload
  ./tools/build_hotupd.sh rollback  只回滚 Caddy（保留进程）
  ./tools/build_hotupd.sh status    查看运行状态
EOF
}

build() {
    mkdir -p "$OUT_DIR"
    echo "== 编译 hotupd (linux/amd64) =="
    cd "$SERVER_SRC"
    GOOS=linux GOARCH=amd64 CGO_ENABLED=0 go build -o "$BIN" ./cmd/hotupd
    ls -lh "$BIN"
}

ssh_run() {
    ssh -o BatchMode=yes -p "$DEPLOY_PORT" -i "$DEPLOY_KEY" "$DEPLOY_USER@$DEPLOY_HOST" "$@"
}

deploy() {
    build
    echo
    echo "== 上传二进制 =="
    scp -o BatchMode=yes -P "$DEPLOY_PORT" -i "$DEPLOY_KEY" "$BIN" "$DEPLOY_USER@$DEPLOY_HOST:$REMOTE_BIN.new"
    ssh_run "install -m 0755 $REMOTE_BIN.new $REMOTE_BIN && rm -f $REMOTE_BIN.new && ls -lh $REMOTE_BIN"

    echo
    echo "== 启动（若已在运行则重启）=="
    ssh_run "pkill -f 'bin/hotupd -addr 127.0.0.1:8895' 2>/dev/null || true; sleep 1"
    ssh_run "cd $REMOTE_DIR && nohup ./bin/hotupd \
        -addr 127.0.0.1:8895 \
        -root /www/html/up \
        -bandwidth-mb $BANDWIDTH_MB \
        -big-file-threshold-kb $BIG_FILE_KB \
        -max-global $MAX_GLOBAL \
        -max-conn $MAX_CONN \
        >> logs/hotupd.log 2>&1 & sleep 1; pgrep -fl hotupd | head -3"

    echo
    echo "== 自检（本地回环）=="
    ssh_run "curl -s -o /dev/null -w 'loopback=%{http_code}\\n' -m 5 http://127.0.0.1:8895/version.manifest"

    echo
    echo "== 下一步：改 Caddy 配置（见 docs/memory/topics/hot-update.md）=="
    echo "   28804 反代到 127.0.0.1:8895；28800 的 /up/* 改为 302 跳 28804"
    echo "   改完执行：caddy validate ... && sudo systemctl reload caddy"
}

rollback() {
    echo "== 回滚：把 Caddyfile 中 28804 反代与 28800 跳转恢复为 file_server =="
    ssh_run "cp /etc/caddy/Caddyfile /etc/caddy/Caddyfile.bak-hotupd-\$(date +%H%M%S) && echo 已备份"
    echo "请手动编辑 /etc/caddy/Caddyfile，然后："
    echo "  caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile"
    echo "  sudo systemctl reload caddy"
}

status() {
    echo "== 进程 =="
    ssh_run "pgrep -fl hotupd | head -3 || echo 未运行"
    echo "== 日志尾部 =="
    ssh_run "tail -5 $REMOTE_DIR/logs/hotupd.log 2>/dev/null || echo 无日志"
    echo "== 端口 =="
    ssh_run "curl -s -o /dev/null -w 'loopback=%{http_code}\\n' -m 5 http://127.0.0.1:8895/version.manifest"
}

case "${1:-}" in
    build) build ;;
    deploy) deploy ;;
    rollback) rollback ;;
    status) status ;;
    *) usage; exit 2 ;;
esac
