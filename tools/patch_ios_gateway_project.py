#!/usr/bin/env python3
"""把网关原生文件加入 iOS Xcode 工程的编译列表。

新增：
  gateway/qing_gateway_curve25519.c
  gateway/qing_gateway_table.c
  gateway/qing_gateway_noise.cpp
  gateway/qing_gateway_bridge.cpp
  gateway/QingGatewayBridge.mm（含 .h 引用）

用法：
    python3 tools/patch_ios_gateway_project.py --dry-run
    python3 tools/patch_ios_gateway_project.py --write
"""
import io
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PROJECTS = [
    "build-templates/jsb-link/frameworks/runtime-src/proj.ios_mac/8L.xcodeproj/project.pbxproj",
    "build/jsb-link/frameworks/runtime-src/proj.ios_mac/8L.xcodeproj/project.pbxproj",
]

# (显示名, 相对路径, 文件类型, 是否加入 Sources, 新 fileRef id, 新 buildFile id)
FILES = [
    ("qing_gateway_curve25519.c", "gateway/qing_gateway_curve25519.c", "sourcecode.c.c", True,
     "A1B2C3D40000000000000001", "A1B2C3D40000000000000011"),
    ("qing_gateway_table.c", "gateway/qing_gateway_table.c", "sourcecode.c.c", True,
     "A1B2C3D40000000000000002", "A1B2C3D40000000000000012"),
    ("qing_gateway_noise.cpp", "gateway/qing_gateway_noise.cpp", "sourcecode.cpp.cpp", True,
     "A1B2C3D40000000000000003", "A1B2C3D40000000000000013"),
    ("qing_gateway_bridge.cpp", "gateway/qing_gateway_bridge.cpp", "sourcecode.cpp.cpp", True,
     "A1B2C3D40000000000000004", "A1B2C3D40000000000000014"),
    ("QingGatewayBridge.mm", "gateway/QingGatewayBridge.mm", "sourcecode.cpp.objcpp", True,
     "A1B2C3D40000000000000005", "A1B2C3D40000000000000015"),
    ("QingGatewayBridge.h", "gateway/QingGatewayBridge.h", "sourcecode.c.h", False,
     "A1B2C3D40000000000000006", None),
    ("qing_gateway_bridge.h", "gateway/qing_gateway_bridge.h", "sourcecode.c.h", False,
     "A1B2C3D40000000000000007", None),
    ("qing_gateway_noise.h", "gateway/qing_gateway_noise.h", "sourcecode.c.h", False,
     "A1B2C3D40000000000000008", None),
    ("qing_gateway_curve25519.h", "gateway/qing_gateway_curve25519.h", "sourcecode.c.h", False,
     "A1B2C3D40000000000000009", None),
    ("qing_gateway_table.h", "gateway/qing_gateway_table.h", "sourcecode.c.h", False,
     "A1B2C3D4000000000000000A", None),
]


def patch(path: str, write: bool) -> int:
    if not os.path.isfile(path):
        print("SKIP 不存在:", path)
        return 1

    src = io.open(path, encoding="utf-8").read()
    if "qing_gateway_noise.cpp" in src:
        print("已包含网关文件:", path)
        return 0

    # 1) PBXBuildFile 段：在 regcore 的 bridge 之后插入
    buildfile_anchor = "\t\tDD59AD459D9F7A02D7B0C8EF /* qing_reg_bridge.cpp in Sources */ = {isa = PBXBuildFile; fileRef = 82ACA5ADE5E5A28705DC5061 /* qing_reg_bridge.cpp */; };\n"
    if buildfile_anchor not in src:
        print("未找到 PBXBuildFile 锚点:", path)
        return 1

    buildfile_add = ""
    for name, rel, ftype, in_sources, ref_id, build_id in FILES:
        if not in_sources:
            continue
        buildfile_add += (
            "\t\t" + build_id + " /* " + name + " in Sources */ = {isa = PBXBuildFile; fileRef = "
            + ref_id + " /* " + name + " */; };\n")

    # 2) PBXFileReference 段
    fileref_anchor = "\t\t82ACA5ADE5E5A28705DC5061 /* qing_reg_bridge.cpp */ = {isa = PBXFileReference; fileEncoding = 4; lastKnownFileType = sourcecode.cpp.cpp; name = qing_reg_bridge.cpp; path = regcore/qing_reg_bridge.cpp; sourceTree = \"<group>\"; };\n"
    if fileref_anchor not in src:
        print("未找到 PBXFileReference 锚点:", path)
        return 1

    fileref_add = ""
    for name, rel, ftype, in_sources, ref_id, build_id in FILES:
        fileref_add += (
            "\t\t" + ref_id + " /* " + name + " */ = {isa = PBXFileReference; fileEncoding = 4; "
            "lastKnownFileType = " + ftype + "; name = " + name + "; path = " + rel
            + "; sourceTree = \"<group>\"; };\n")

    # 3) 分组子项：插在 qing_reg_bridge.h 之后
    group_anchor = "\t\t\t\t10F18AD133F3174C35F3D2D5 /* qing_reg_bridge.h */,\n"
    if group_anchor not in src:
        print("未找到分组锚点:", path)
        return 1
    group_add = ""
    for name, rel, ftype, in_sources, ref_id, build_id in FILES:
        group_add += "\t\t\t\t" + ref_id + " /* " + name + " */,\n"

    # 4) Sources 编译列表
    sources_anchor = "\t\t\t\tDD59AD459D9F7A02D7B0C8EF /* qing_reg_bridge.cpp in Sources */,\n"
    if sources_anchor not in src:
        print("未找到 Sources 锚点:", path)
        return 1
    sources_add = ""
    for name, rel, ftype, in_sources, ref_id, build_id in FILES:
        if not in_sources:
            continue
        sources_add += "\t\t\t\t" + build_id + " /* " + name + " in Sources */,\n"

    out = src.replace(buildfile_anchor, buildfile_anchor + buildfile_add, 1)
    out = out.replace(fileref_anchor, fileref_anchor + fileref_add, 1)
    out = out.replace(group_anchor, group_anchor + group_add, 1)
    out = out.replace(sources_anchor, sources_anchor + sources_add, 1)

    if write:
        io.open(path, "w", encoding="utf-8").write(out)
        print("已修改:", path)
    else:
        print("将修改:", path)
    return 0


def main() -> int:
    write = "--write" in sys.argv
    rc = 0
    for rel in PROJECTS:
        rc |= patch(os.path.join(ROOT, rel), write)
    return rc


if __name__ == "__main__":
    sys.exit(main())
