#!/usr/bin/env python3
"""原生构建前清理网页版专用实现与明文资源，避免进入发布包。

用法：
    python3 tools/strip_web_gateway.py            # 只报告
    python3 tools/strip_web_gateway.py --write    # 执行
    python3 tools/strip_web_gateway.py --restore  # 从备份恢复

处理内容：
  1. 移除所有 //<WEB_ONLY_BEGIN> ... //<WEB_ONLY_END> 之间的代码
     （含 GameDef 的 GATEWAY_* 常量、GatewayBootstrap 的 JS 实现）
  2. 删除纯 JS 实现文件：GatewaySocket / GatewayNoiseNK / GatewayX25519
  3. 移除 kbengine.js 中内嵌的明文静态协议表，改为读原生提供者

处理完成后，原生包内：
  - 静态协议表与网关公钥只在 native/gateway 的 C 数组里
  - Noise 握手与加解密只在原生层
  - JS 侧不再出现明文协议表、公钥或 Noise 实现
"""
import io
import os
import re
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKUP_DIR = os.path.join(ROOT, ".web-gateway-backup")

REWRITE_FILES = [
    # 本地调试用的注册构建密钥：移除 WEB_ONLY 段，函数壳保留，
    # 这样静态 import 在发布包里依然成立（返回空串），不会构建失败。
    "assets/scripts/logic/RegDebugSecret.ts",
    "assets/scripts/logic/LoginTicketDebugKey.ts",
    "assets/scripts/logic/GatewayBootstrap.ts",
    "assets/scripts/common/GameDef.ts",
    "assets/scripts/kbe_scripts/kbengine.js",
]

DELETE_FILES = [
    "assets/scripts/logic/GatewaySocket.ts",
    "assets/scripts/logic/GatewayNoiseNK.ts",
    "assets/scripts/logic/GatewayX25519.ts",
]

MARKER = re.compile(r"[ \t]*//<WEB_ONLY_BEGIN>.*?//<WEB_ONLY_END>[ \t]*\n?", re.S)

STATIC_BEGIN = "// ==== STATIC_PROTOCOL_BEGIN (自动生成，勿手改) ===="
STATIC_END = "// ==== STATIC_PROTOCOL_END ===="
STATIC_BLOCK = re.compile(re.escape(STATIC_BEGIN) + r".*?" + re.escape(STATIC_END), re.S)

# 泄漏判定：赋值号后面直接跟双引号，说明是明文 JSON 字符串
LEAK_STATIC = '__STATIC_PROTOCOL_RAW = "'
LEAK_PUBKEY = "1e3d01387613e41e8a990d3e946c817617e8fe1a1116ac7ac29528fdb18bb73f"
# 调试密钥特征：WEB_ONLY 段里的 64 位 hex 返回值。
# 不能用标识符名判断——RegSecure 里会合法引用 getDebugBuildSecret()。
LEAK_DEBUG_SECRET = re.compile(r'return\s+"[0-9a-fA-F]{64}"')

STATIC_REPLACEMENT = (
    STATIC_BEGIN + "\n"
    "// 原生构建：静态协议表由原生层提供（native/gateway/qing_gateway_table.c），\n"
    "// 通过 KBEngine.__nativeTableProvider 注入，JS 内不再保存明文。\n"
    "KBEngine.__STATIC_PROTOCOL_RAW = null;\n"
    + STATIC_END
)


def backup(rel: str) -> None:
    bak = os.path.join(BACKUP_DIR, rel.replace("/", "__"))
    os.makedirs(BACKUP_DIR, exist_ok=True)
    path = os.path.join(ROOT, rel)
    if os.path.exists(path) and not os.path.exists(bak):
        shutil.copy2(path, bak)


def do_restore() -> int:
    if not os.path.isdir(BACKUP_DIR):
        print("没有备份目录，无需恢复")
        return 0
    count = 0
    for name in os.listdir(BACKUP_DIR):
        src = os.path.join(BACKUP_DIR, name)
        rel = name.replace("__", "/")
        dst = os.path.join(ROOT, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
        count += 1
    print("已恢复 %d 个文件" % count)
    return 0


def do_strip(write: bool) -> int:
    changed = 0

    for rel in REWRITE_FILES:
        path = os.path.join(ROOT, rel)
        if not os.path.isfile(path):
            print("SKIP %s（不存在）" % rel)
            continue
        src = io.open(path, encoding="utf-8").read()
        text, n_marker = MARKER.subn("", src)
        if STATIC_BLOCK.search(text):
            text, n_static = STATIC_BLOCK.subn(STATIC_REPLACEMENT, text)
        else:
            n_static = 0
        if n_marker == 0 and n_static == 0:
            print("SKIP %s（无可处理内容）" % rel)
            continue
        if write:
            backup(rel)
            io.open(path, "w", encoding="utf-8").write(text)
        print("%s %s：标记段 %d，静态表块 %d" % ("已处理" if write else "将处理", rel, n_marker, n_static))
        changed += 1

    for rel in DELETE_FILES:
        path = os.path.join(ROOT, rel)
        if not os.path.isfile(path):
            print("SKIP %s（不存在）" % rel)
            continue
        if write:
            backup(rel)
            os.remove(path)
        print("%s %s" % ("已删除" if write else "将删除", rel))
        changed += 1

    if write:
        print()
        print("=== 残留校验 ===")
        leak = check_leaks()
        if leak:
            print("发现残留（必须处理）：")
            for item in leak:
                print("  " + item)
            return 1
        print("未发现明文协议表或网关公钥残留")

    if not write:
        print()
        print("共 %d 项待处理（未写入；加 --write 生效）" % changed)
    else:
        print()
        print("共处理 %d 项。构建完成后执行 --restore 还原。" % changed)
    return 0


def check_leaks():
    """扫描 assets/scripts，确认没有明文协议表或网关公钥。"""
    findings = []
    base = os.path.join(ROOT, "assets", "scripts")
    for dirpath, _dirnames, filenames in os.walk(base):
        for name in filenames:
            if not name.endswith((".ts", ".js")):
                continue
            path = os.path.join(dirpath, name)
            try:
                text = io.open(path, encoding="utf-8", errors="ignore").read()
            except OSError:
                continue
            rel = os.path.relpath(path, ROOT)
            if LEAK_STATIC in text:
                findings.append(rel + ": 含静态协议表明文")
            if LEAK_PUBKEY in text:
                findings.append(rel + ": 含网关公钥明文")
            if LEAK_DEBUG_SECRET.search(text):
                findings.append(rel + ": 含本地调试构建密钥")
    return findings


def main() -> int:
    if "--restore" in sys.argv:
        return do_restore()
    return do_strip("--write" in sys.argv)


if __name__ == "__main__":
    sys.exit(main())
