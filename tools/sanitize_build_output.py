#!/usr/bin/env python3
"""构建产物脱敏总入口：jsc 脱敏 + 关闭远程调试端口 + 校验。

只改构建产物，不动开发源码 —— 因此不需要 restore。
幂等：重复运行不会重复改动，可直接接在构建流程里。

集成位置：
  「1生成热更新包.command」的第 1 步 —— 脱敏后再从 build/jsb-link 生成热更新包，
  这样 APK 与热更新包用的都是干净资源。

用法：
    python3 tools/sanitize_build_output.py           # 只检查
    python3 tools/sanitize_build_output.py --write   # 处理
    python3 tools/sanitize_build_output.py --write --all   # 含全部历史热更新包
"""
import io
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import strip_build_output as core

ROOT = core.ROOT

MANIFEST_CANDIDATES = [
    "build/jsb-link/frameworks/runtime-src/proj.android-studio/app/AndroidManifest.xml",
    "build-templates/jsb-link/frameworks/runtime-src/proj.android-studio/app/AndroidManifest.xml",
]

BACKUP_TRUE = 'android:allowBackup="true"'
BACKUP_FALSE = 'android:allowBackup="false"'

APPDELEGATE_CANDIDATES = [
    "build/jsb-link/frameworks/runtime-src/Classes/AppDelegate.cpp",
]

DEBUGGER_CALL = re.compile(r"^([ \t]*)(jsb_enable_debugger\s*\([^;]*\)\s*;)", re.M)
PLAIN_JS_BACKUP_DIR = os.path.join(
    ROOT, "build/jsb-link/js backups (useful for debugging)")

DEBUGGER_COMMENT = (
    "    // 远程 JS 调试端口：0.0.0.0:9527 会让同网段任何人接管 JS 运行时，\n"
    "    // 发布包绝不能开。调试时临时取消注释，并只绑 127.0.0.1。\n"
    "    // jsb_enable_debugger(\"127.0.0.1\", 9527, false);"
)


def patch_debugger(write):
    print()
    print("=== 2/4 远程调试端口 ===")
    for rel in APPDELEGATE_CANDIDATES:
        path = os.path.join(ROOT, rel)
        if not os.path.isfile(path):
            print("  SKIP %s（不存在）" % rel)
            continue
        src = io.open(path, encoding="utf-8").read()
        if not DEBUGGER_CALL.search(src):
            print("  OK   已关闭或无调用")
            continue
        if write:
            io.open(path, "w", encoding="utf-8").write(
                DEBUGGER_CALL.sub(DEBUGGER_COMMENT, src, count=1))
        print("  %s jsb_enable_debugger" % ("已注释" if write else "将注释"))


def sanitize_plain_js_backups(write):
    """Creator 还会在 build/jsb-link/js backups 留明文 JS（不进 APK/热更，
    但本地可能被误打包/转发）。这里同样清掉调试密钥、协议表与公钥；
    返回复检问题列表。"""
    print()
    print("=== 1b/4 明文 JS 备份脱敏 ===")
    problems = []
    if not os.path.isdir(PLAIN_JS_BACKUP_DIR):
        print("  SKIP 无 js backups 目录")
        return problems
    changed = 0
    for dirpath, _dirs, files in os.walk(PLAIN_JS_BACKUP_DIR):
        for name in sorted(files):
            if not name.endswith(".js"):
                continue
            path = os.path.join(dirpath, name)
            try:
                src = io.open(path, encoding="utf-8", errors="ignore").read()
            except Exception as error:
                problems.append("%s 读取失败: %s" % (path, error))
                continue
            cleaned, hits = core.sanitize(src)
            if sum(hits.values()) > 0:
                changed += 1
                if write:
                    io.open(path, "w", encoding="utf-8").write(cleaned)
                print("  %s %s  命中=%s" % ("已处理" if write else "待处理", os.path.relpath(path, ROOT), hits))
            check = cleaned if write else src
            if core.DEBUG_SECRET.search(check) or core.LOGIN_TICKET_DEBUG_KEY.search(check):
                problems.append(os.path.relpath(path, ROOT) + ": 调试密钥明文")
    print("  备份 JS 共处理 %d 个" % changed)
    return problems


def patch_manifest(write):
    """关闭 android:allowBackup，避免 adb backup / 云备份导出应用数据。"""
    print()
    print("=== 3/4 AndroidManifest allowBackup ===")
    for rel in MANIFEST_CANDIDATES:
        path = os.path.join(ROOT, rel)
        if not os.path.isfile(path):
            print("  SKIP %s（不存在）" % rel)
            continue
        src = io.open(path, encoding="utf-8").read()
        short = rel.replace("build-templates/jsb-link/frameworks/runtime-src/", "templates/")
        short = short.replace("build/jsb-link/frameworks/runtime-src/", "build/")
        if BACKUP_FALSE in src:
            print("  OK   %s: false" % short)
            continue
        if BACKUP_TRUE not in src:
            print("  SKIP %s: 未找到 allowBackup" % short)
            continue
        if write:
            io.open(path, "w", encoding="utf-8").write(
                src.replace(BACKUP_TRUE, BACKUP_FALSE, 1))
        print("  %s %s: true -> false" % ("已修改" if write else "将修改", short))


def main():
    write = "--write" in sys.argv
    use_all = "--all" in sys.argv

    explicit = None
    for i, arg in enumerate(sys.argv):
        if arg == "--dir" and i + 1 < len(sys.argv):
            explicit = [sys.argv[i + 1]]

    targets = core.pick_targets(use_all, explicit)

    start = time.time()
    print()
    print("=== 1/4 产物脱敏 ===")
    scanned, changed = core.run(targets, write)
    backup_problems = sanitize_plain_js_backups(write)

    patch_debugger(write)
    patch_manifest(write)

    if not write:
        print()
        print("=== 4/4 校验 ===")
        print("  （未写入；加 --write 生效）")
        return 0

    print()
    print("=== 4/4 校验 ===")
    problems = core.verify_targets(targets)
    problems.extend(backup_problems)
    for rel in APPDELEGATE_CANDIDATES:
        path = os.path.join(ROOT, rel)
        if os.path.isfile(path) and DEBUGGER_CALL.search(io.open(path, encoding="utf-8").read()):
            problems.append(rel + ": 远程调试端口仍启用")
    for rel in MANIFEST_CANDIDATES:
        path = os.path.join(ROOT, rel)
        if os.path.isfile(path) and BACKUP_TRUE in io.open(path, encoding="utf-8").read():
            problems.append(rel + ": allowBackup 仍为 true")

    if problems:
        print("  仍有残留（禁止打包）：")
        for item in problems:
            print("    " + item)
        return 1

    print("  通过：无协议表明文、无网关公钥、调试端口已关、allowBackup=false")
    print()
    print("总耗时 %.1fs" % (time.time() - start))
    return 0


if __name__ == "__main__":
    sys.exit(main())
