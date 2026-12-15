#!/usr/bin/env python3
"""把静态协议表编译进原生层，生成 C 常量数组。

用途：原生构建时 JS 里不再保存明文协议表，改为通过桥接从原生读取。
     网页调试仍用 kbengine.js 内嵌的明文表（由 gen_protocol_static.py 生成）。

用法：
  python3 tools/gen_protocol_native.py            # 只打印统计
  python3 tools/gen_protocol_native.py --write    # 写入 native/gateway/
"""
import io
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "docs/memory/topics/kb-protocol/kb-protocol-ABE51B27.json")
OUT_DIR = os.path.join(ROOT, "native/gateway")
OUT_C = os.path.join(OUT_DIR, "qing_gateway_table.c")
OUT_H = os.path.join(OUT_DIR, "qing_gateway_table.h")

# 与服务端确认过的正式服网关公钥（X25519，32 字节）
GATEWAY_SERVER_PUBKEY_HEX = "1e3d01387613e41e8a990d3e946c817617e8fe1a1116ac7ac29528fdb18bb73f"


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


def c_array(name: str, blob: bytes, per_line: int = 16) -> str:
    lines = [f"const unsigned char {name}[] = {{"]
    for i in range(0, len(blob), per_line):
        chunk = blob[i:i + per_line]
        lines.append("    " + ",".join(f"0x{b:02x}" for b in chunk) + ",")
    lines.append("};")
    return "\n".join(lines)


def main() -> int:
    payload = build_payload()
    compact = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    blob = compact.encode("utf-8")
    pub = bytes.fromhex(GATEWAY_SERVER_PUBKEY_HEX)

    print("protocol table bytes =", len(blob))
    print("gateway pubkey bytes =", len(pub))
    print("types=%d aliases=%d loginapp=%d baseapp=%d client=%d entities=%d" % (
        len(payload["types"]), len(payload["aliases"]), len(payload["loginapp"]),
        len(payload["baseapp"]), len(payload["client"]), len(payload["entities"])))

    if "--write" not in sys.argv:
        print("（未写入；加 --write 生效）")
        return 0

    os.makedirs(OUT_DIR, exist_ok=True)

    header = '''// 自动生成，勿手改。生成命令：python3 tools/gen_protocol_native.py --write
//
// 静态协议表与网关公钥编进原生层，避免出现在 JS 源码里。
#ifndef QING_GATEWAY_TABLE_H
#define QING_GATEWAY_TABLE_H

#include <stddef.h>

#ifdef __cplusplus
extern "C" {
#endif

// 静态协议表（UTF-8 JSON，长度不含结尾 NUL）
extern const unsigned char qing_gateway_protocol_table[];
extern const unsigned int qing_gateway_protocol_table_len;

// 网关静态公钥（X25519，32 字节）
extern const unsigned char qing_gateway_server_pubkey[32];

#ifdef __cplusplus
}
#endif
#endif
'''
    body = "// 自动生成，勿手改。生成命令：python3 tools/gen_protocol_native.py --write\n"
    body += '#include "qing_gateway_table.h"\n\n'
    body += c_array("qing_gateway_protocol_table", blob) + "\n"
    body += "const unsigned int qing_gateway_protocol_table_len = %d;\n\n" % len(blob)
    body += c_array("qing_gateway_server_pubkey", pub) + "\n"

    io.open(OUT_H, "w", encoding="utf-8").write(header)
    io.open(OUT_C, "w", encoding="utf-8").write(body)
    print("已写入:")
    print("  ", OUT_H)
    print("  ", OUT_C)
    print("  ", OUT_C, os.path.getsize(OUT_C), "bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
