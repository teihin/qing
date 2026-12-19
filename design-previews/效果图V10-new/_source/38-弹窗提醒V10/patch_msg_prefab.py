# -*- coding: utf-8 -*-
import json, os, re
ROOT = "/Volumes/SSD/qing"
P = os.path.join(ROOT, "assets/resources/UI/panelMsgView.prefab")
TS = os.path.join(ROOT, "assets/scripts/UI/panelMsgView.ts")
IDS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "msg_ids.json"), encoding="utf-8"))
p = json.load(open(P, encoding="utf-8"))

def node(i, name):
    assert p[i]["_name"] == name, (p[i].get("_name"), name)
    return i

def set_sf(i, name):
    for c in p[i]["_components"]:
        co = p[c["__id__"]]
        if co["__type__"] == "cc.Sprite":
            co["_spriteFrame"] = {"__uuid__": IDS[name]["sf"], "__expectedType__": "cc.SpriteFrame"}
            return
    raise KeyError("no sprite")

def size(i, w, h):
    p[i]["_contentSize"]["width"] = w; p[i]["_contentSize"]["height"] = h

def pos(i, x, y):
    p[i]["_trs"]["array"][0] = x; p[i]["_trs"]["array"][1] = y

bk = 6
size(bk, 638, 430); pos(bk, 0, 0); set_sf(bk, "popup_msg_panel_v10")

msg = 11
size(msg, 510, 150); pos(msg, 0, 37)
p[msg]["_color"] = {"__type__": "cc.Color", "r": 226, "g": 210, "b": 186, "a": 255}
for c in p[msg]["_components"]:
    co = p[c["__id__"]]
    if co["__type__"] == "cc.Label":
        co["_fontSize"] = 32; co["_lineHeight"] = 44; co["_enableWrapText"] = True; co["_N$overflow"] = 3
        co["_N$horizontalAlign"] = 1; co["_N$verticalAlign"] = 1
        co["_spacingX"] = 0

ok = 14
size(ok, 256, 92); pos(ok, 0, -109); set_sf(ok, "popup_msg_btn_ok_v10")
cancel = 18
size(cancel, 256, 92); pos(cancel, -138, -109); set_sf(cancel, "popup_msg_btn_cancel_v10")

json.dump(p, open(P, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

s = open(TS, encoding="utf-8").read()
s = s.replace("// 按钮纵坐标按容器高度推：底边距 56 + 按钮半高，\n        // 430（新提示框）/366（登录异常框）两种版式都不用再各写一套常量。\n        let buttonY = -bk.height / 2 + 56 + confirmButton.height / 2;",
              "// 按钮纵坐标按容器高度推：底边距 60（含面板底边留白）+ 按钮半高，\n        // V10 黑红面板（高 410）与旧提示框都用同一公式，避免各写常量。\n        let buttonY = -bk.height / 2 + 60 + confirmButton.height / 2;")
open(TS, "w", encoding="utf-8").write(s)
print("patched panelMsgView prefab + ts")
