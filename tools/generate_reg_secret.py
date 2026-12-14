#!/usr/bin/env python3
"""生成一次构建用的注册客户端密钥，写入混淆头并输出后台配置值。

用法：
  python3 tools/generate_reg_secret.py --build 8.0.1
  python3 tools/generate_reg_secret.py --build 8.0.1 --write     # 同时写入 5 份 qing_reg_secret.h

产物：
  - 32 字节随机密钥（hex）：复制到后台「客户端构建密钥」输入框（逗号分隔追加）
  - 混淆头：4 段打包整数 + 每字节独立掩码 + 位旋转变换 + 滚动校验
  - 脚本内置往返验证，失败会直接退出，避免写入无法还原的头文件

为什么不把明文写进头文件：
  发给客户端的密钥无法真正保密，混淆只提高提取成本；
  因此头文件里只存变换后的数据，明文只输出到标准输出供运维配置后台。
"""
import argparse
import hashlib
import io
import secrets
import sys

TARGETS = [
    "native/regcore/qing_reg_secret.h",
    "build/jsb-link/frameworks/runtime-src/proj.android-studio/jni/regcore/qing_reg_secret.h",
    "build-templates/jsb-link/frameworks/runtime-src/proj.android-studio/jni/regcore/qing_reg_secret.h",
    "build/jsb-link/frameworks/runtime-src/proj.ios_mac/regcore/qing_reg_secret.h",
    "build-templates/jsb-link/frameworks/runtime-src/proj.ios_mac/regcore/qing_reg_secret.h",
]

SUB_BASE = 0x3C


def build_header(key: bytes) -> str:
    n = len(key)
    mask = bytes(secrets.randbelow(256) for _ in range(n))
    enc = bytearray(n)
    for i in range(n):
        t = (key[i] + SUB_BASE + i) & 0xFF
        x = ((t << 5) | (t >> 3)) & 0xFF          # rotl(t,5)，对应还原时的 rotl(·,3)
        enc[i] = x ^ mask[i] ^ 0x5A

    # 往返验证：与 C++ 完全相同的还原路径，不通过就不写文件。
    back = bytearray(n)
    for i in range(n):
        v = enc[i] ^ (mask[i] ^ 0x5A)
        v = ((v << 3) | (v >> 5)) & 0xFF
        back[i] = (v - (SUB_BASE + i)) & 0xFF
    if bytes(back) != key:
        raise SystemExit("还原验证失败，拒绝写头文件")

    words = []
    for w in range(4):
        v = 0
        for b in range(8):
            v |= enc[w * 8 + b] << (b * 8)
        words.append(v)
    for i in range(n):
        if ((words[i >> 3] >> ((i & 7) * 8)) & 0xFF) != enc[i]:
            raise SystemExit("打包验证失败，拒绝写头文件")

    check = 0
    for b in key:
        check = (check * 131 + b) & 0xFF

    lines = [
        "#ifndef QING_REG_SECRET_H",
        "#define QING_REG_SECRET_H",
        "",
        "#include <stddef.h>",
        "#include <stdint.h>",
        "",
        "// 构建密钥：4 段打包整数 + 每字节独立掩码 + 位旋转变换 + 滚动校验。",
        "// 由 tools/generate_reg_secret.py 生成；每次发布构建应轮换。",
        f"#define QS_SECRET_LEN {n}",
        f"#define QS_SUB_BASE   0x{SUB_BASE:02x}",
        f"#define QS_CHECK_SUM  0x{check:02x}",
        "",
        "static const uint64_t QS_WORD[4] = {",
    ]
    for w in words:
        lines.append(f"    0x{w:016X}ULL,")
    lines += ["};", "", "// 掩码表按 0x5A 再异或存储，运行时还原。",
              "static const uint8_t QS_MASK[QS_SECRET_LEN] = {"]
    for b in range(0, n, 8):
        row = ",".join(f"0x{mask[j] ^ 0x5A:02x}" for j in range(b, b + 8))
        lines.append("    " + row + ",")
    lines += ["};", "", "#endif", ""]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--build", required=True, help="构建号，例如 8.0.1")
    parser.add_argument("--write", action="store_true", help="同时写入 5 份 qing_reg_secret.h")
    args = parser.parse_args()

    key = secrets.token_bytes(32)
    header = build_header(key)

    print(f"# build: {args.build}")
    print(f"secret={key.hex()}")
    print()
    print("后台 → 安全 → 注册防护 → 客户端构建密钥，追加这一把（逗号分隔，旧值保留一个版本周期）。")
    print(f"密钥指纹（核对用）：{hashlib.sha256(key).hexdigest()[:12]}")

    if args.write:
        written = 0
        for path in TARGETS:
            try:
                io.open(path, "w", encoding="utf-8").write(header)
                written += 1
            except FileNotFoundError:
                print(f"跳过（不存在）：{path}", file=sys.stderr)
        print(f"已写入 {written} 份混淆头。")
    else:
        print("未写入头文件；加 --write 才会覆盖 5 份 qing_reg_secret.h。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
