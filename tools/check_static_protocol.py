#!/usr/bin/env python3
"""校验 kbengine.js 内嵌的静态协议表与源 JSON 一致。

用法：
  python3 tools/check_static_protocol.py

检查项：
  1. 静态表能解析
  2. 三个摘要与 JSON 一致
  3. 类型/消息/实体数量与 JSON 一致
  4. rawAliases 的 name/valname 未被混淆（用于 datatype2id 复现）
"""
import io
import json
import re
import sys

JS = "assets/scripts/kbe_scripts/kbengine.js"
JSON_SRC = "docs/memory/topics/kb-protocol/kb-protocol-ABE51B27.json"


def main() -> int:
    js = io.open(JS, encoding="utf-8").read()
    m = re.search(r"KBEngine\.__STATIC_PROTOCOL_RAW = (\".*?\");", js, re.S)
    if not m:
        print("FAIL 未找到 STATIC_PROTOCOL_RAW")
        return 1
    table = json.loads(json.loads(m.group(1)))
    src = json.load(io.open(JSON_SRC, encoding="utf-8"))

    ok = True

    def chk(label, a, b):
        nonlocal ok
        if a == b:
            print(f"  OK   {label:<28} {a}")
        else:
            ok = False
            print(f"  FAIL {label:<28} 静态={a!r} JSON={b!r}")

    print("=== 摘要 ===")
    chk("baseappProtocolMD5", table["baseappMD5"], src["baseappProtocolMD5"])
    chk("loginappProtocolMD5", table["loginappMD5"], src["loginappProtocolMD5"])
    chk("entityDefMD5", table["entityDefMD5"], src["serverEntityDefMD5"])

    print("=== 数量 ===")
    chk("types", len(table["types"]), len(src["datatypes"]))
    chk("aliases", len(table["aliases"]), len(src.get("rawAliases", [])))
    chk("loginapp", len(table["loginapp"]), len(src["messages"]["loginapp"]))
    chk("baseapp", len(table["baseapp"]), len(src["messages"]["baseapp"]))
    chk("client", len(table["client"]), len(src["clientMessages"]))
    chk("entities", len(table["entities"]), len(src["entities"]))

    print("=== 别名 name/valname 未混淆 ===")
    src_alias = {a["utype"]: (a["name"], a["valname"]) for a in src["rawAliases"]}
    bad = []
    for u, nm, vn in table["aliases"]:
        expect = src_alias.get(u)
        if expect != (nm, vn):
            bad.append((u, (nm, vn), expect))
    if bad:
        ok = False
        print(f"  FAIL {len(bad)} 条不一致")
        for item in bad[:5]:
            print("       ", item)
    else:
        print(f"  OK   {len(table['aliases'])} 条全部一致")

    print("=== 关键抽查 ===")
    e = table["entities"][0]
    chk("实体名", e["n"], "Account")
    chk("实体utype", e["u"], 1)
    chk("属性数", len(e["p"]), 71)
    chk("客户端方法数", len(e["cm"]), 52)
    chk("服务端方法数", len(e["bm"]), 55)
    chk("cell方法数", len(e["clm"]), 0)
    gold = [p for p in e["p"] if p[2] == "gold"][0]
    chk("gold typeUid", gold[4], 7)
    act = next((p for p in e["p"] if p[2] == "action_stats"), None)
    chk("action_stats存在", act is not None, True)
    if act is not None:
        chk("action_stats utype", act[0], 48)
        chk("action_stats aliasID", act[1], 3)
        chk("action_stats default", act[3], "0,0,0,0,0,0")
        chk("action_stats typeUid", act[4], 10)
        chk("action_stats flags", act[5], 32)

    print()
    print("结论:", "全部通过" if ok else "存在不一致")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
