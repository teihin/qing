# -*- coding: utf-8 -*-
import json, os
ROOT = "/Volumes/SSD/qing"
P = os.path.join(ROOT, "assets/resources/UI/panelGameView.prefab")
IDS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "mango_ids.json"), encoding="utf-8"))
p = json.load(open(P, encoding="utf-8"))

def find(i, name):
    if p[i].get("_name") == name: return i
    for c in p[i].get("_children", []):
        z = find(c["__id__"], name)
        if z is not None: return z

def comp(i, typ):
    for c in p[i]["_components"]:
        co = p[c["__id__"]]
        if co["__type__"] == typ: return co
    raise KeyError(typ)

def set_sf(i, name):
    sp = comp(i, "cc.Sprite")
    sp["_enabled"] = True  # 旧节点底图 Sprite 被关过，V10 按钮底图需要启用才可见
    sp["_spriteFrame"] = {"__uuid__": IDS[name]["sf"], "__expectedType__": "cc.SpriteFrame"}

def size(i, w, h):
    p[i]["_contentSize"]["width"] = w; p[i]["_contentSize"]["height"] = h

def pos(i, x, y):
    p[i]["_trs"]["array"][0] = x; p[i]["_trs"]["array"][1] = y

def color(i, r, g, b, a=255):
    p[i]["_color"] = {"__type__": "cc.Color", "r": r, "g": g, "b": b, "a": a}

root = find(1, "芒果提示")
bk = find(root, "bk"); size(bk, 608, 404); pos(bk, 0, 0); set_sf(bk, "mango_panel_v10")

msg = find(root, "msg")
size(msg, 500, 56); pos(msg, 0, 46)
lab = comp(msg, "cc.Label"); lab["_fontSize"] = 40; lab["_lineHeight"] = 50; lab["_N$overflow"] = 2; lab["_enableWrapText"] = True
color(msg, 246, 222, 186, 255)

ok = find(root, "确认芒果"); size(ok, 254, 84); pos(ok, 128, -104); set_sf(ok, "mango_btn_ok_v10")
cancel = find(root, "关闭上层"); size(cancel, 254, 84); pos(cancel, -129, -104); set_sf(cancel, "mango_btn_cancel_v10")

title = find(root, "V8标题"); p[title]["_active"] = True; size(title, 345, 95); pos(title, 0, 172); set_sf(title, "mango_title_v10")
find(title, "V8文字"); p[find(title, "V8文字")]["_active"] = False

json.dump(p, open(P, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("patched 芒果提示")
