#!/usr/bin/env python3
"""把 native/gateway 与网关 Java/ObjC 桥同步到各原生工程副本。

背景：本项目存在多份原生工程副本（native/ 源头 + build-templates/ + build/），
历史上曾因只改一份导致构建用旧代码。本脚本统一同步。

用法：
    python3 tools/sync_native_gateway.py            # 只报告
    python3 tools/sync_native_gateway.py --write    # 执行
"""
import io
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

GATEWAY_SRC = os.path.join(ROOT, "native/gateway")
JAVA_SRC = os.path.join(ROOT, "native/android/gateway/QingGatewayBridge.java")
IOS_SRC_DIR = os.path.join(ROOT, "native/ios/gateway")

# Android jni/gateway 目标目录
ANDROID_TARGETS = [
    "build-templates/jsb-link/frameworks/runtime-src/proj.android-studio/jni/gateway",
    "build/jsb-link/frameworks/runtime-src/proj.android-studio/jni/gateway",
]

# Android Java 目标目录
JAVA_TARGETS = [
    "build-templates/jsb-link/frameworks/runtime-src/proj.android-studio/app/src/org/cocos2dx/javascript",
    "build/jsb-link/frameworks/runtime-src/proj.android-studio/app/src/org/cocos2dx/javascript",
]

# iOS 目标目录
IOS_TARGETS = [
    "build-templates/jsb-link/frameworks/runtime-src/proj.ios_mac/gateway",
    "build/jsb-link/frameworks/runtime-src/proj.ios_mac/gateway",
]

IOS_FILES = ["QingGatewayBridge.h", "QingGatewayBridge.mm"]
# iOS 工程同样编译 native/gateway 的平台无关源码（不含 Android 的 qing_gateway_jni.cpp）。
IOS_SHARED_GATEWAY_FILES = [
    "qing_gateway_curve25519.c",
    "qing_gateway_curve25519.h",
    "qing_gateway_table.c",
    "qing_gateway_table.h",
    "qing_gateway_noise.cpp",
    "qing_gateway_noise.h",
    "qing_gateway_bridge.cpp",
    "qing_gateway_bridge.h",
]


def copy_dir_files(src_dir, dst_dir, write, patterns=None):
    if not os.path.isdir(src_dir):
        print("SKIP 源目录不存在:", src_dir)
        return 0
    os.makedirs(dst_dir, exist_ok=True)
    count = 0
    for name in sorted(os.listdir(src_dir)):
        if patterns and not any(name.endswith(p) for p in patterns):
            continue
        src = os.path.join(src_dir, name)
        if not os.path.isfile(src):
            continue
        dst = os.path.join(dst_dir, name)
        if write:
            shutil.copy2(src, dst)
        count += 1
    print(("已同步 " if write else "将同步 ") + dst_dir + " (%d 文件)" % count)
    return count


def copy_named_files(src_dir, dst_dir, names, write):
    if not os.path.isdir(src_dir):
        print("SKIP 源目录不存在:", src_dir)
        return 0
    os.makedirs(dst_dir, exist_ok=True)
    count = 0
    for name in names:
        src = os.path.join(src_dir, name)
        if not os.path.isfile(src):
            print("WARN 源文件不存在:", src)
            continue
        dst = os.path.join(dst_dir, name)
        if write:
            shutil.copy2(src, dst)
        count += 1
    print(("已同步 " if write else "将同步 ") + dst_dir + " (%d 文件)" % count)
    return count


def main():
    write = "--write" in sys.argv
    total = 0

    for rel in ANDROID_TARGETS:
        total += copy_dir_files(GATEWAY_SRC, os.path.join(ROOT, rel), write)

    for rel in JAVA_TARGETS:
        dst_dir = os.path.join(ROOT, rel)
        os.makedirs(dst_dir, exist_ok=True)
        dst = os.path.join(dst_dir, "QingGatewayBridge.java")
        if write:
            shutil.copy2(JAVA_SRC, dst)
        print(("已同步 " if write else "将同步 ") + rel + "/QingGatewayBridge.java")
        total += 1

    for rel in IOS_TARGETS:
        dst_dir = os.path.join(ROOT, rel)
        total += copy_named_files(IOS_SRC_DIR, dst_dir, IOS_FILES, write)
        total += copy_named_files(GATEWAY_SRC, dst_dir, IOS_SHARED_GATEWAY_FILES, write)

    print()
    print("共 %d 项" % total + ("（已写入）" if write else "（未写入；加 --write 生效）"))
    print()
    print("提醒：iOS 的 .h/.mm 还需加入 Xcode 工程的 Sources，见")
    print("      tools/patch_ios_gateway_project.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
