#!/usr/bin/env python3
"""校验 kb-protocol JSON 的完整性与关键指标。

用法：
  python3 tools/check_kb_protocol.py docs/memory/topics/kb-protocol/kb-protocol-ABE51B27.json

期望值来自服务端下发日志：
  propertys(71) clientMethods(52) baseMethods(55) cellMethods(0)
"""
import json
import sys

EXPECT = {
    "serverProtocolMD5": "ABE51B27BDD8C0EE47267D5910FD3AA5",
    "serverEntityDefMD5": "E38850871521C4A1100734885CFB6E32",
    "loginappMessages": 9,
    "baseappMessages": 14,
    "clientMessages": 87,
    "entities": 1,
    "totalPropertys": 71,
    "clientMethods": 52,
    "baseMethods": 55,
    "cellMethods": 0,
}


def main() -> int:
    if len(sys.argv) < 2:
        print("用法: python3 tools/check_kb_protocol.py <json路径>")
        return 2

    with open(sys.argv[1], encoding="utf-8") as fh:
        data = json.load(fh)

    ok = True
    summary = data.get("summary", {})

    def check(label, actual, expect):
        nonlocal ok
        mark = "OK  " if actual == expect else "FAIL"
        if actual != expect:
            ok = False
        print(f"  {mark} {label:<20} 实际={actual!r:<40} 期望={expect!r}")

    print("=== 版本摘要 ===")
    check("serverProtocolMD5", data.get("serverProtocolMD5"), EXPECT["serverProtocolMD5"])
    check("serverEntityDefMD5", data.get("serverEntityDefMD5"), EXPECT["serverEntityDefMD5"])

    print("=== 消息与实体计数 ===")
    check("loginappMessages", summary.get("loginappMessages"), EXPECT["loginappMessages"])
    check("baseappMessages", summary.get("baseappMessages"), EXPECT["baseappMessages"])
    check("clientMessages", summary.get("clientMessages"), EXPECT["clientMessages"])
    check("entities", summary.get("entities"), EXPECT["entities"])
    check("totalPropertys", summary.get("totalPropertys"), EXPECT["totalPropertys"])

    print("=== 实体方法计数 ===")
    entities = data.get("entities", [])
    cm = sum(len(e.get("clientMethods", [])) for e in entities)
    bm = sum(len(e.get("baseMethods", [])) for e in entities)
    cell = sum(len(e.get("cellMethods", [])) for e in entities)
    check("clientMethods", cm, EXPECT["clientMethods"])
    check("baseMethods", bm, EXPECT["baseMethods"])
    check("cellMethods", cell, EXPECT["cellMethods"])
    check("totalMethods", summary.get("totalMethods"), cm + bm + cell)

    print("=== argtype 字段（区分 STREAM 与普通参数）===")
    missing_argtype = []
    for server in ("loginapp", "baseapp"):
        for msg in data.get("messages", {}).get(server, []):
            if "argtype" not in msg:
                missing_argtype.append(f"{server}/{msg.get('name')}")
    for msg in data.get("clientMessages", []):
        if "argtype" not in msg:
            missing_argtype.append(f"client/{msg.get('name')}")
    if missing_argtype:
        ok = False
        print(f"  FAIL 缺 argtype {len(missing_argtype)} 处")
    else:
        print("  OK   所有消息含 argtype")

    print("=== 两个组件的协议摘要 ===")
    for key in ("loginappProtocolMD5", "baseappProtocolMD5"):
        value = data.get(key, "")
        mark = "OK  " if value else "FAIL"
        if not value:
            ok = False
        print(f"  {mark} {key:<22} {value}")

    print("=== 中文默认值编码 ===")
    for ent in entities:
        for prop in ent.get("propertys", []):
            if prop.get("name") in ("name", "role"):
                value = prop.get("defaultVal", "")
                intact = "�" not in value and not any(ord(ch) > 0x7F and ord(ch) < 0x100 for ch in value)
                mark = "OK  " if intact else "FAIL"
                if not intact:
                    ok = False
                print(f"  {mark} {prop.get('name'):<8} defaultVal={value!r}")

    print("=== 别名数量一致性 ===")
    alias_count = data.get("aliasCount", -1)
    raw_aliases = data.get("rawAliases", [])
    dts = data.get("datatypes", [])
    unsupported = [t for t in dts if t.get("kind") == "unsupported"]
    names = [t.get("names", ["?"])[0] if t.get("names") else "?" for t in unsupported]
    print(f"  aliasCount        = {alias_count}")
    print(f"  rawAliases.length = {len(raw_aliases)}")
    print(f"  datatypes.length  = {len(dts)}")
    print(f"  unsupported       = {len(unsupported)} -> {names}")
    if alias_count > 0:
        if not (alias_count == len(raw_aliases) == len(dts)):
            ok = False
            print("  FAIL 三个数量未对齐")
        else:
            print("  OK   三个数量已对齐")

    print("=== 结构完整性 ===")
    missing = []
    for server in ("loginapp", "baseapp"):
        for msg in data.get("messages", {}).get(server, []):
            if "argTypeIds" not in msg:
                missing.append(f"{server}/{msg.get('name')} 缺 argTypeIds")
    for msg in data.get("clientMessages", []):
        if "argTypeIds" not in msg:
            missing.append(f"client/{msg.get('name')} 缺 argTypeIds")
    for ent in entities:
        for prop in ent.get("propertys", []):
            if "typeUid" not in prop:
                missing.append(f"{ent.get('name')}.{prop.get('name')} 缺 typeUid")
    if missing:
        ok = False
        print(f"  FAIL 缺失字段 {len(missing)} 处：")
        for item in missing[:10]:
            print(f"       {item}")
    else:
        print("  OK   所有消息含 argTypeIds，所有属性含 typeUid")

    print()
    print("结论:", "全部通过" if ok else "存在不一致，需核对")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
