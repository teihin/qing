#!/usr/bin/env python3
"""从 qing_reg_secret.h 还原明文构建密钥（仅本机调试用）。

用途：网页版（localhost）无法调用原生桥，拿不到 hello.proof；
本工具把伪造头里的密钥还原成 hex，写入 RegDebugSecret.ts，
让本地调试能走完整的 v3 证明校验。

注意：产物只用于本地调试；仓库为私人仓库，文件随仓库跟踪，
但发布构建仍由 tools/strip_build_output.py 清理密钥值，绝不打进发布包。
构建脚本会删除该文件（见 tools/strip_web_gateway.py）。

用法：
    python3 tools/extract_reg_secret.py            # 只打印
    python3 tools/extract_reg_secret.py --write    # 写入 RegDebugSecret.ts
"""
import argparse
import io
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HEADER = os.path.join(ROOT, "native/regcore/qing_reg_secret.h")
TARGET = os.path.join(ROOT, "assets/scripts/logic/RegDebugSecret.ts")

SUB_BASE = 0x3C


def parse_header(text):
    """解析 QS_SECRET_LEN / QS_CHECK_SUM / QS_WORD / QS_MASK。"""
    def grab(pattern, cast, flags=0):
        m = re.search(pattern, text, flags)
        return cast(m.group(1)) if m else None

    length = grab(r"#define\s+QS_SECRET_LEN\s+(\d+)", int)
    check = grab(r"#define\s+QS_CHECK_SUM\s+0x([0-9a-fA-F]+)", lambda v: int(v, 16))
    sub_base = grab(r"#define\s+QS_SUB_BASE\s+0x([0-9a-fA-F]+)", lambda v: int(v, 16))

    words_block = re.search(r"QS_WORD\[4\]\s*=\s*\{(.*?)\}", text, re.S)
    mask_block = re.search(r"QS_MASK\[QS_SECRET_LEN\]\s*=\s*\{(.*?)\}", text, re.S)
    if not (length and words_block and mask_block):
        return None

    words = [int(v, 16) for v in re.findall(r"0x([0-9a-fA-F]{16})ULL", words_block.group(1))]
    mask_raw = [int(v, 16) for v in re.findall(r"0x([0-9a-fA-F]{2})", mask_block.group(1))]
    if len(words) != 4 or len(mask_raw) != length:
        return None
    return {
        "len": length,
        "check": check,
        "sub_base": sub_base if sub_base is not None else SUB_BASE,
        "words": words,
        "mask": mask_raw,
    }


def rebuild(info):
    """还原密钥：解包 → 去掩码 → 反旋转 → 减基址。"""
    n = info["len"]
    enc = bytearray(n)
    for i in range(n):
        enc[i] = (info["words"][i >> 3] >> ((i & 7) * 8)) & 0xFF

    key = bytearray(n)
    for i in range(n):
        # 头文件里存的是 mask ^ 0x5A；编码时 enc = x ^ mask ^ 0x5A，
        # 所以 enc ^ 存储值 正好消掉两个 0x5A，不要再异或一次。
        v = enc[i] ^ info["mask"][i]
        # 编码用了 rotl(t,5)，还原用 rotl(·,3)（等价于 rotr(·,5)）。
        v = ((v << 3) | (v >> 5)) & 0xFF
        key[i] = (v - (info["sub_base"] + i)) & 0xFF
    return bytes(key)


def verify(key, expected_check):
    check = 0
    for b in key:
        check = (check * 131 + b) & 0xFF
    return expected_check is None or check == expected_check


TS_TEMPLATE = """// 自动生成，勿手改。生成命令：python3 tools/extract_reg_secret.py --write
//
// 用途：网页版（localhost）调试时生成 hello.proof。
// 浏览器没有原生桥，拿不到构建密钥，服务端 v3 会直接拒绝。
//
// 结构说明：密钥值包在 WEB_ONLY 段里，函数壳在外层。
// 这样 strip 之后文件仍可被静态 import（返回空串），
// 不会因为模块消失导致构建失败。
//
// 三重保护：
//   1. 运行时守卫：RegSecure 只在 localhost / 127.0.0.1 时调用；
//   2. 构建清理：tools/strip_web_gateway.py 移除密钥值；
//   3. 版本控制：私人仓库，文件随仓库跟踪（未忽略）。

export function getDebugBuildSecret(): string {
    //<WEB_ONLY_BEGIN>
    return "%s";
    //<WEB_ONLY_END>
    return "";
}
"""


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true", help="写入 RegDebugSecret.ts")
    args = parser.parse_args()

    if not os.path.isfile(HEADER):
        print("找不到 %s" % HEADER, file=sys.stderr)
        return 1
    text = io.open(HEADER, encoding="utf-8").read()
    info = parse_header(text)
    if info is None:
        print("头文件解析失败（格式可能已变）", file=sys.stderr)
        return 1

    key = rebuild(info)
    if not verify(key, info["check"]):
        print("校验和不匹配：还原结果不可信，拒绝使用", file=sys.stderr)
        return 1

    hex_key = key.hex()
    print("secret=%s" % hex_key)
    print("len=%d  check=0x%02x  验证通过" % (info["len"], info["check"]))

    if args.write:
        io.open(TARGET, "w", encoding="utf-8").write(TS_TEMPLATE % hex_key)
        print("已写入 %s" % os.path.relpath(TARGET, ROOT))
        print("提醒：该文件随私人仓库跟踪；发布构建会自动清空其中的密钥值。")
    else:
        print("未写入；加 --write 生效。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
