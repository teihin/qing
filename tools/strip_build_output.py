#!/usr/bin/env python3
"""构建产物脱敏：抹掉协议表、网关公钥。

只改构建产物，不动开发源码 —— 因此不需要 restore。

处理对象：*.jsc（Cocos 的 xxtea(gzip(js)) 容器）
    __STATIC_PROTOCOL_RAW = '<json>'  -> null
    JSON.parse('{"protocolMD5"...}')  -> null（压缩器内联形式）
    GATEWAY_SERVER_PUBKEY = "<hex>"   -> ""
    GATEWAY_ENABLED = !0              -> !1

默认范围：build/jsb-link + 热更新最新版本目录（历史包已发布，默认跳过）。
需要全量扫描时加 --all。

用法：
    python3 tools/strip_build_output.py                  # 只检查
    python3 tools/strip_build_output.py --write           # 处理
    python3 tools/strip_build_output.py --write --all     # 含全部历史热更新包
    python3 tools/strip_build_output.py --write --dir X   # 指定目录
"""
import argparse
import io
import os
import re
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

XXTEA_KEY = b"86e2bb60-f89e-4d"
PUBKEY_HEX = "1e3d01387613e41e8a990d3e946c817617e8fe1a1116ac7ac29528fdb18bb73f"

BUILD_DIR = "build/jsb-link"
HOT_DIR = "hot-update-output"

STATIC_VAR = re.compile(
    r"(__STATIC_PROTOCOL_RAW\s*=\s*)(?:'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\")", re.S)
PUBKEY = re.compile(r"(GATEWAY_SERVER_PUBKEY\s*=\s*)\"[0-9a-fA-F]{64}\"")
ENABLED = re.compile(r"(GATEWAY_ENABLED\s*=\s*)!0")

MARKER = '{"protocolMD5"'
NEEDLE = "JSON.parse("

# ---------------------------------------------------------------------------
# jsc 编解码（按 cocos2d-x external/sources/xxtea/xxtea.cpp）
# ---------------------------------------------------------------------------
import struct
import gzip

DELTA = 0x9E3779B9
MASK = 0xFFFFFFFF


def _mx(sum_, y, z, p, e, k):
    return ((((z >> 5) ^ (y << 2)) + ((y >> 3) ^ (z << 4)))
            ^ ((sum_ ^ y) + (k[(p & 3) ^ e] ^ z))) & MASK


def _key_words(key):
    buf = bytearray(16)
    buf[:len(key)] = key[:16]
    return list(struct.unpack("<4I", bytes(buf)))


def _xxtea_decrypt(raw, key):
    if len(raw) < 8:
        return None
    n = len(raw) // 4
    v = list(struct.unpack("<%dI" % n, raw[:n * 4]))
    k = _key_words(key)
    rounds = 6 + 52 // n
    total = (rounds * DELTA) & MASK
    y = v[0]
    while total:
        e = (total >> 2) & 3
        for p in range(n - 1, -1, -1):
            z = v[p - 1] if p > 0 else v[n - 1]
            v[p] = (v[p] - _mx(total, y, z, p, e, k)) & MASK
            y = v[p]
        total = (total - DELTA) & MASK
    span = n * 4
    length = v[-1]
    if length < span - 7 or length > span - 4:
        return None
    return struct.pack("<%dI" % n, *v)[:length]


def _xxtea_encrypt(plain, key):
    length = len(plain)
    pad = (-length) % 4
    body = plain + b"\x00" * pad
    n = len(body) // 4
    v = list(struct.unpack("<%dI" % n, body))
    v.append(length)
    k = _key_words(key)
    vlen = n + 1
    q = 6 + 52 // vlen
    total = 0
    z = v[vlen - 1]
    while q > 0:
        total = (total + DELTA) & MASK
        e = (total >> 2) & 3
        for p in range(vlen - 1):
            y = v[p + 1]
            v[p] = (v[p] + _mx(total, y, z, p, e, k)) & MASK
            z = v[p]
        y = v[0]
        v[vlen - 1] = (v[vlen - 1] + _mx(total, y, z, vlen - 1, e, k)) & MASK
        z = v[vlen - 1]
        q -= 1
    return struct.pack("<%dI" % vlen, *v)


def jsc_decode(raw, key=XXTEA_KEY):
    mid = _xxtea_decrypt(raw, key)
    if mid is None:
        return None
    return gzip.decompress(mid)


def jsc_encode(js, key=XXTEA_KEY):
    return _xxtea_encrypt(gzip.compress(js, compresslevel=9, mtime=0), key)


# ---------------------------------------------------------------------------
# 脱敏
# ---------------------------------------------------------------------------

def replace_inline_parse(text):
    """把内联的 JSON.parse('<协议表 JSON>') 整体替换成 null。"""
    out = []
    i = 0
    count = 0
    while True:
        j = text.find(NEEDLE, i)
        if j < 0:
            out.append(text[i:])
            break
        out.append(text[i:j])
        k = j + len(NEEDLE)
        if k >= len(text) or text[k] not in "\'\"":
            out.append(text[j:k])
            i = k
            continue
        quote = text[k]
        body = k + 1
        if not text.startswith(MARKER, body):
            out.append(text[j:body])
            i = body
            continue
        pos = body
        end = -1
        while pos < len(text):
            ch = text[pos]
            if ch == "\\":
                pos += 2
                continue
            if ch == quote:
                end = pos
                break
            pos += 1
        if end < 0:
            out.append(text[j:body])
            i = body
            continue
        after = end + 1
        while after < len(text) and text[after] in " \t\r\n":
            after += 1
        if after < len(text) and text[after] == ")":
            after += 1
        out.append("null")
        count += 1
        i = after
    return "".join(out), count


# 本地调试构建密钥：getDebugBuildSecret 里 return 的 64 位 hex。
# 源码形式（未压缩）是  return "98d1...";
# 编译后是  n.getDebugBuildSecret = function() { return "98d1..."; };
# 只在 getDebugBuildSecret 附近替换，避免误伤其他普通字符串。
DEBUG_SECRET = re.compile(r'(getDebugBuildSecret[^;]{0,120}?return\s*)"([0-9a-fA-F]{64})"')
# localhost 调试签发 KBE 登录票据用的 debugProof 密钥：同样只在函数附近清空，
# 发布热更新 / APK / 网页发布包都不得带明文密钥。
LOGIN_TICKET_DEBUG_KEY = re.compile(r'(getLoginTicketDebugKey[^;]{0,180}?return\s*)"([0-9a-fA-F]{64})"')


def replace_debug_secret(text):
    """把调试密钥的返回值清空，返回 (文本, 替换次数)。"""
    count = 0

    def _sub(match):
        nonlocal count
        count += 1
        return match.group(1) + chr(34) + chr(34)

    return DEBUG_SECRET.subn(_sub, text)




# ---------------------------------------------------------------------------
# 发布构建后的网页专用代码清理（编译后的 __require 模块表）
# ---------------------------------------------------------------------------

_WEB_MODULE_START = re.compile(r"(?<![A-Za-z0-9_$])([A-Za-z0-9_$]+): \[ function\(e, t, n\) \{")
_WEB_MODULE_REMOVE = ("GatewaySocket", "GatewayNoiseNK", "GatewayX25519", "RegDebugSecret", "LoginTicketDebugKey")
_WEB_MODULE_REPLACE = {
    "GatewayBootstrap": 'GatewayBootstrap: [ function(e, t, n) { "use strict"; Object.defineProperty(n, "__esModule", { value: !0 }); n.getLastGatewayFailReason = function() { return null; }; n.setupGatewaySocket = function() {}; }, {} ], ',
    "LocalFallback": 'LocalFallback: [ function(e, t, n) { "use strict"; Object.defineProperty(n, "__esModule", { value: !0 }); n.computeLocalProofFallback = function() { return Promise.resolve(""); }; n.buildLocalTicketExtras = function() { return Promise.resolve({}); }; }, {} ], ',
}


def remove_web_only_modules(text):
    """删除编译后 bundle 的网页网关/本地调试/调试密钥模块，并清理 GameDef 的 GATEWAY_* 导出。"""
    matches = list(_WEB_MODULE_START.finditer(text))
    if not matches:
        return text, 0
    by_key = {}
    for i, m in enumerate(matches):
        by_key.setdefault(m.group(1), (i, m))
    edits = []
    for key in _WEB_MODULE_REMOVE:
        item = by_key.get(key)
        if not item:
            continue
        i, m = item
        if i + 1 >= len(matches):
            continue
        edits.append((m.start(), matches[i + 1].start(), ""))
    for key, replacement in _WEB_MODULE_REPLACE.items():
        item = by_key.get(key)
        if not item:
            continue
        i, m = item
        if i + 1 >= len(matches):
            continue
        edits.append((m.start(), matches[i + 1].start(), replacement))
    edits.sort(key=lambda x: x[0], reverse=True)
    for start, end, value in edits:
        text = text[:start] + value + text[end:]
    text = re.sub(r"n\.GATEWAY_ENVIRONMENT = n\.GATEWAY_SERVER_PUBKEY = n\.GATEWAY_ENABLED = ", "", text)
    text = re.sub(r"n\.GATEWAY_(?:ENABLED|SERVER_PUBKEY|ENVIRONMENT) = [^;]+;\s*", "", text)
    # Cocos bundle 尾部还有一份脚本名清单；被删除的模块也要从这里去掉。
    for key in _WEB_MODULE_REMOVE:
        text = text.replace('"' + key + '", ', '')
        text = text.replace(', "' + key + '"', '')
    return text, len(edits)


def sanitize(text):
    hits = {"table": 0, "pubkey": 0, "enabled": 0, "inline": 0, "debug_secret": 0, "ticket_debug_key": 0}
    text, n = STATIC_VAR.subn(lambda m: m.group(1) + "null", text)
    hits["table"] = n
    empty = chr(34) + chr(34)
    text, n = PUBKEY.subn(lambda m: m.group(1) + empty, text)
    hits["pubkey"] = n
    text, n = ENABLED.subn(lambda m: m.group(1) + "!1", text)
    hits["enabled"] = n
    text, n = replace_inline_parse(text)
    hits["inline"] = n
    # 本地调试用的注册构建密钥：源码里包在 WEB_ONLY 段，编译后变成
    # getDebugBuildSecret = function() { return "<64位hex>"; }
    # 这里必须清掉——热更新包与 APK 都不能带明文密钥。
    text, n = replace_debug_secret(text)
    hits["debug_secret"] = n
    text, n = LOGIN_TICKET_DEBUG_KEY.subn(lambda m: m.group(1) + chr(34) + chr(34), text)
    hits["ticket_debug_key"] = n
    text, n = remove_web_only_modules(text)
    hits["web_modules_removed"] = n
    return text, hits


# ---------------------------------------------------------------------------
# 进度显示
# ---------------------------------------------------------------------------

def progress(index, total, label, start):
    """单行原地刷新；非终端逐行打印。"""
    elapsed = time.time() - start
    text = label[:52]
    if total <= 0:
        total = 1
    percent = index * 100.0 / total
    if sys.stdout.isatty():
        line = "\r  [%d/%d %5.1f%%] %-52s %5.1fs" % (index, total, percent, text, elapsed)
        sys.stdout.write(line[:120])
        sys.stdout.flush()
    else:
        if index == 1 or index == total or index % 25 == 0:
            print("  [%d/%d] %s" % (index, total, text), flush=True)


def progress_done(prefix=""):
    if sys.stdout.isatty():
        sys.stdout.write("\r" + " " * 120 + "\r")
        sys.stdout.flush()


# ---------------------------------------------------------------------------
# 目录与主流程
# ---------------------------------------------------------------------------

def pick_targets(use_all, explicit):
    if explicit:
        return explicit
    targets = []
    if os.path.isdir(os.path.join(ROOT, BUILD_DIR)):
        targets.append(BUILD_DIR)
    hot_root = os.path.join(ROOT, HOT_DIR)
    if os.path.isdir(hot_root):
        versions = [d for d in os.listdir(hot_root)
                    if os.path.isdir(os.path.join(hot_root, d))]
        versions.sort(key=lambda s: [int(x) for x in s.split(".") if x.isdigit()])
        if use_all:
            targets.extend(HOT_DIR + "/" + v for v in versions)
        elif versions:
            targets.append(HOT_DIR + "/" + versions[-1])
    return targets


def collect_jsc(targets):
    found = []
    for rel in targets:
        base = os.path.join(ROOT, rel)
        if not os.path.isdir(base):
            continue
        for dirpath, _dirs, files in os.walk(base):
            for name in sorted(files):
                if name.endswith(".jsc"):
                    found.append(os.path.join(dirpath, name))
    return found


def sanitize_bytes(raw):
    """就地脱敏一段 jsc 字节。返回 (新字节, 命中统计)；非 jsc 或解码失败返回 (None, None)。"""
    try:
        js = jsc_decode(raw)
    except Exception:
        return None, None
    if js is None:
        return None, None
    text = js.decode("utf-8", "ignore")
    cleaned, hits = sanitize(text)
    if sum(hits.values()) == 0:
        return raw, hits
    return jsc_encode(cleaned.encode("utf-8")), hits


def sanitize_file(path):
    """就地脱敏单个 jsc 文件。返回命中统计或 None（无需处理）。"""
    raw = open(path, "rb").read()
    out, hits = sanitize_bytes(raw)
    if out is None or sum(hits.values()) == 0:
        return None
    io.open(path, "wb").write(out)
    return hits, len(raw), len(out)


def iter_jsc_dirs(build_dir):
    """native 打包读取的两个脚本目录：assets 与 src。"""
    for name in ("assets", "src"):
        base = os.path.join(build_dir, name)
        if os.path.isdir(base):
            yield base


def run(targets, write):
    """处理指定目录，返回 (扫描数, 命中数)。带进度输出。"""
    if not targets:
        print("  没有需要处理的目标目录")
        return 0, 0

    print("  范围: " + ", ".join(targets))
    files = collect_jsc(targets)
    print("  待扫描 %d 个 jsc" % len(files))
    print()

    start = time.time()
    changed = 0
    for index, path in enumerate(files, 1):
        short = os.path.relpath(path, ROOT)
        progress(index, len(files), short, start)

        raw = open(path, "rb").read()
        try:
            js = jsc_decode(raw)
        except Exception as error:
            progress_done()
            print("  解码失败 %s: %s" % (short, str(error)[:50]))
            continue
        if js is None:
            continue

        text = js.decode("utf-8", "ignore")
        cleaned, hits = sanitize(text)
        if sum(hits.values()) == 0:
            continue

        changed += 1
        if not write:
            progress_done()
            print("  待处理 %s  变量%d 内联%d 公钥%d 开关%d" % (
                short, hits["table"], hits["inline"], hits["pubkey"], hits["enabled"]))
            continue

        out = jsc_encode(cleaned.encode("utf-8"))
        io.open(path, "wb").write(out)
        progress_done()
        print("  已处理 %s  变量%d 内联%d 公钥%d 开关%d  %d -> %d 字节" % (
            short, hits["table"], hits["inline"], hits["pubkey"], hits["enabled"],
            len(raw), len(out)))

    progress_done()
    print()
    print("  扫描完成：%d 个，命中 %d 个，耗时 %.1fs" % (len(files), changed, time.time() - start))
    return len(files), changed


def verify_targets(targets):
    """复检：确认产物内已无敏感内容。返回问题列表。"""
    problems = []
    for path in collect_jsc(targets):
        try:
            js = jsc_decode(open(path, "rb").read())
        except Exception:
            problems.append(os.path.relpath(path, ROOT) + ": 无法解码")
            continue
        if js is None:
            continue
        text = js.decode("utf-8", "ignore")
        rel = os.path.relpath(path, ROOT)
        if "__STATIC_PROTOCOL_RAW = '{" in text or '__STATIC_PROTOCOL_RAW = "{' in text:
            problems.append(rel + ": 协议表明文（变量）")
        if "JSON.parse('" + MARKER in text or 'JSON.parse("' + MARKER in text:
            problems.append(rel + ": 协议表明文（内联）")
        if PUBKEY_HEX in text:
            problems.append(rel + ": 网关公钥")
        # 调试密钥：只允许 return ""，任何 64 位 hex 都算残留。
        if re.search(r'return\s*"[0-9a-fA-F]{64}"', text):
            problems.append(rel + ": 本地调试构建密钥")
        for forbidden in ("GatewayNoiseNK", "GatewayX25519", '"GatewaySocket"', "GatewaySocket: [",
                          "__REG_DEBUG_SECRET__", "xuan-login-ticket-debug-v1", "getDebugBuildSecret",
                          "getLoginTicketDebugKey", "computeLoginTicketDebugProof", "computeClientProofDebug",
                          "GATEWAY_SERVER_PUBKEY", "GATEWAY_ENABLED", "debugNonce", "debugProof"):
            if forbidden in text:
                problems.append(rel + ": 网页/调试残留 " + forbidden)
    return problems


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--all", action="store_true", help="含全部历史热更新包")
    parser.add_argument("--dir", action="append", default=None)
    args = parser.parse_args()

    targets = pick_targets(args.all, args.dir)
    run(targets, args.write)

    if args.write:
        print()
        print("  复检中...")
        problems = verify_targets(targets)
        if problems:
            print("  仍有残留：")
            for item in problems:
                print("    " + item)
            return 1
        print("  通过：产物内无协议表明文与网关公钥")
    else:
        print()
        print("  （未写入；加 --write 生效）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
