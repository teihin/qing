#!/usr/bin/env python3
"""从 kb-protocol JSON 生成客户端静态协议表，注入 kbengine.js 的标记段。

关键：同时输出 rawAliases（utype/name/valname），
装载时按 valname 复现 KBEngine 动态 importAlias 的行为。
只取 names[0] 会把 name 与 valname 混为一谈，导致 datatype2id 被错误覆盖。

用法：
  python3 tools/gen_protocol_static.py            # 只打印统计
  python3 tools/gen_protocol_static.py --write    # 写入 kbengine.js
"""
import io
import json
import re
import sys

SRC = "docs/memory/topics/kb-protocol/kb-protocol-ABE51B27.json"
DST = "assets/scripts/kbe_scripts/kbengine.js"
BEGIN = "// ==== STATIC_PROTOCOL_BEGIN (自动生成，勿手改) ===="
END = "// ==== STATIC_PROTOCOL_END ===="


def build_payload():
    data = json.load(io.open(SRC, encoding="utf-8"))

    types = []
    for t in data["datatypes"]:
        item = {"u": t["utype"], "k": t["kind"]}
        if t["kind"] == "FIXED_DICT":
            item["f"] = [[f["name"], f["typeUid"]] for f in t.get("fields", [])]
            item["i"] = t.get("implementedBy", "")
        elif t["kind"] == "ARRAY":
            item["e"] = t["elementTypeUid"]
        types.append(item)

    # rawAliases: [utype, name, valname]，必须保留才能复现动态行为
    aliases = [[a["utype"], a["name"], a["valname"]] for a in data.get("rawAliases", [])]

    def pack(lst):
        return [[m["id"], m["name"], m["length"], m.get("argtype", 0),
                 m.get("argTypeIds", [])] for m in lst]

    ents = []
    for e in data["entities"]:
        ents.append({
            "n": e["name"],
            "u": e.get("utype", -1),
            "ua": bool(e.get("usePropertyDescrAlias")),
            "p": [[p["utype"], p["aliasID"], p["name"], p["defaultVal"],
                   p["typeUid"], p["flags"]] for p in e["propertys"]],
            "cm": [[m["utype"], m["aliasID"], m["name"], m.get("argTypeIds", [])]
                   for m in e["clientMethods"]],
            "bm": [[m["utype"], m["aliasID"], m["name"], m.get("argTypeIds", [])]
                   for m in e["baseMethods"]],
            "clm": [[m["utype"], m["aliasID"], m["name"], m.get("argTypeIds", [])]
                    for m in e["cellMethods"]],
        })

    return {
        "protocolMD5": data["baseappProtocolMD5"],
        "loginappMD5": data["loginappProtocolMD5"],
        "baseappMD5": data["baseappProtocolMD5"],
        "entityDefMD5": data["serverEntityDefMD5"],
        "types": types,
        "aliases": aliases,
        "loginapp": pack(data["messages"]["loginapp"]),
        "baseapp": pack(data["messages"]["baseapp"]),
        "client": pack(data["clientMessages"]),
        "entities": ents,
    }


def main():
    payload = build_payload()
    compact = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))

    block = (
        BEGIN + "\n"
        "// 来源：docs/memory/topics/kb-protocol/kb-protocol-ABE51B27.json\n"
        "// types  {u:utype, k:kind, f:[字段名,类型UID], e:元素UID, i:implementedBy}\n"
        "// aliases[utype, name, valname]  —— name 是原始类型名，valname 是别名\n"
        "// msgs   [id, name, length, argtype, argTypeIds]\n"
        "// props  [utype, aliasID, name, defaultVal, typeUid, flags]\n"
        "// meths  [utype, aliasID, name, argTypeIds]\n"
        "KBEngine.__STATIC_PROTOCOL_RAW = " + json.dumps(compact, ensure_ascii=False) + ";\n"
        + END
    )

    print("types     =", len(payload["types"]))
    print("aliases   =", len(payload["aliases"]))
    print("loginapp  =", len(payload["loginapp"]))
    print("baseapp   =", len(payload["baseapp"]))
    print("client    =", len(payload["client"]))
    print("entities  =", len(payload["entities"]))
    print("raw bytes =", len(compact))

    if "--write" not in sys.argv:
        print("（未写入；加 --write 生效）")
        return 0

    src = io.open(DST, encoding="utf-8").read()
    pattern = re.compile(re.escape(BEGIN) + r".*?" + re.escape(END), re.S)
    if not pattern.search(src):
        print("未找到标记段")
        return 1
    src = pattern.sub(block, src)
    io.open(DST, "w", encoding="utf-8").write(src)
    print("已写入", DST)
    return 0


if __name__ == "__main__":
    sys.exit(main())
