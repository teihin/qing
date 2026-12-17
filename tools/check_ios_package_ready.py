#!/usr/bin/env python3
"""打包前自检：确认 build/jsb-link 已脱敏、图片已加密。

用法：python3 tools/check_ios_package_ready.py [--dir build/jsb-link]
退出码 0 = 可以打包；1 = 不能打包（会打印原因）。

只读检查，不修改任何文件。Creator 构建 + 脱敏/加密流程由使用者自己跑；
本脚本只负责在编译 IPA 之前确认状态，避免把明文资源打进包。
"""
from __future__ import annotations

import argparse
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import strip_build_output as core  # type: ignore

ENCRYPTED_PNG_MARKER = b"qqqq"
PLAIN_PNG_MARKER = b"\x89PNG"
DEBUG_SECRET_SOURCE = pathlib.Path(__file__).resolve().parent.parent / "assets/scripts/logic/RegDebugSecret.ts"


def check_scripts(build_dir: pathlib.Path) -> list[str]:
    problems: list[str] = []
    bundle = build_dir / "assets/main/index.jsc"
    if not bundle.is_file():
        return [f"缺少主包脚本: {bundle}"]
    raw = bundle.read_bytes()
    try:
        text = core.jsc_decode(raw).decode("utf-8", "ignore")
    except Exception as exc:  # noqa: BLE001
        return [f"主包脚本无法解码: {exc}"]
    secret = ""
    if DEBUG_SECRET_SOURCE.is_file():
        match = re.search(r"([0-9a-fA-F]{64})", DEBUG_SECRET_SOURCE.read_text(encoding="utf-8"))
        if match:
            secret = match.group(1).lower()
    if secret and secret in text.lower():
        problems.append("主包脚本里仍含网页调试密钥（未脱敏）")
    for keyword in ("WEB_ONLY_BEGIN", "qing-reg-proof-v3"):
        if keyword in text:
            problems.append(f"主包脚本里仍含 {keyword}（未脱敏）")
    return problems


def check_images(build_dir: pathlib.Path) -> list[str]:
    plain: list[str] = []
    total = 0
    for path in (build_dir / "assets").rglob("*.png"):
        total += 1
        try:
            head = path.open("rb").read(4)
        except OSError:
            continue
        if head == PLAIN_PNG_MARKER:
            plain.append(str(path))
    if total == 0:
        return ["assets 下没有 PNG，构建可能不完整"]
    if plain:
        sample = ", ".join(p.rsplit("/", 1)[-1] for p in plain[:3])
        return [f"{len(plain)}/{total} 张图片仍是明文 PNG（未加密），例如 {sample}"]
    print(f"图片加密: {total} 张全部为加密格式")
    return []


def main() -> int:
    parser = argparse.ArgumentParser(description="打包前检查 iOS 构建产物是否已脱敏与加密")
    parser.add_argument("--dir", default="build/jsb-link")
    args = parser.parse_args()
    build_dir = pathlib.Path(args.dir).resolve()
    if not build_dir.is_dir():
        print(f"构建目录不存在: {build_dir}")
        return 1
    problems = check_scripts(build_dir) + check_images(build_dir)
    if problems:
        print("不能打包，先处理：")
        for item in problems:
            print("  - " + item)
        return 1
    print("检查通过：脚本已脱敏、图片已加密，可以编译打包")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
