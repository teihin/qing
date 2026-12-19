# -*- coding: utf-8 -*-
import json, os
ROOT = "/Volumes/SSD/qing"
P = os.path.join(ROOT, "assets/resources/UI/panelGameView.prefab")
IDS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "pset_ids.json"), encoding="utf-8"))
p = json.load(open(P, encoding="utf-8"))


def find(i, name):
    if p[i].get("_name") == name:
        return i
    for c in p[i].get("_children", []):
        z = find(c["__id__"], name)
        if z is not None:
            return z
    return None


def path(i, *names):
    for n in names:
        i = find(i, n)
        if i is None:
            raise KeyError(n)
    return i


def sf(i):
    for c in p[i]["_components"]:
        co = p[c["__id__"]]
        if co["__type__"] == "cc.Sprite":
            return co
    raise KeyError("no sprite " + p[i]["_name"])


def set_sf(i, name, sid=None):
    co = sf(i)
    u = IDS[name]["sf"] if sid is None else sid
    co["_spriteFrame"] = {"__uuid__": u, "__expectedType__": "cc.SpriteFrame"}


def size(i, w, h):
    p[i]["_contentSize"]["width"] = w
    p[i]["_contentSize"]["height"] = h


def pos(i, x, y):
    p[i]["_trs"]["array"][0] = x
    p[i]["_trs"]["array"][1] = y


root = path(1, "系统设置")
# 面板与标题
bk = find(root, "bk")
size(bk, 735, 1077); pos(bk, 0, 12.5); set_sf(bk, "pset_panel_v10")
title = find(bk, "牌局设置")
p[title]["_active"] = True
size(title, 420, 120); pos(title, 0, 466); set_sf(title, "pset_title_v10")
close = find(root, "关闭上层")
pos(close, 295, 486); size(close, 80, 80)
btn = find(close, "btn_4")
size(btn, 72, 72); pos(btn, 0, 0); set_sf(btn, "pset_close_v10")

setroot = find(root, "设置")
# 标题行
hdr1 = find(setroot, "V8桌面分隔线"); size(hdr1, 590, 56); pos(hdr1, 0, 371); set_sf(hdr1, "pset_hdr_table_v10")
hdr2 = find(setroot, "V8牌背分隔线"); size(hdr2, 590, 56); pos(hdr2, 0, 133); set_sf(hdr2, "pset_hdr_back_v10")
for nm in ["选择桌面", "选择牌面", "V8桌面图标", "V8牌背图标", "V8控制区分隔线"]:
    p[find(root, nm)]["_active"] = False

# 5 个桌面
tables = [("桌面1", "pset_table_red_v10", -219), ("桌面2", "pset_table_blue_v10", -108),
          ("桌面3", "pset_table_green_v10", 3), ("桌面4", "pset_table_cyan_v10", 114),
          ("桌面5", "pset_table_purple_v10", 225)]
for nm, asset, x in tables:
    n = find(root, nm); size(n, 90, 156); pos(n, x, 261.5)
    bg = find(n, "Background"); size(bg, 90, 156); pos(bg, 0, 0); set_sf(bg, asset)
    ck = find(n, "checkmark"); size(ck, 110, 176); pos(ck, 0, 0); set_sf(ck, "pset_table_sel_v10")

# 3 张牌背
backs = [("牌背1", "pset_card_red_v10", -170), ("牌背0", "pset_card_blue_v10", 1), ("牌背2", "pset_card_green_v10", 174)]
for nm, asset, x in backs:
    n = find(root, nm); size(n, 136, 186); pos(n, x, 1)
    bg = find(n, "Background"); size(bg, 136, 186); pos(bg, 0, 0); set_sf(bg, asset)
    ck = find(n, "checkmark"); size(ck, 148, 200); pos(ck, 0, 0); set_sf(ck, "pset_card_sel_v10")

# 控制区整图 + 三个开关
ctrl = find(root, "V8控制区底框"); size(ctrl, 612, 274); pos(ctrl, 2, -266); set_sf(ctrl, "pset_ctrl_v10")
for nm, y in [("音效开关", -170), ("语音开关", -245.5), ("聚光灯开关", -321)]:
    n = find(root, nm); size(n, 88, 42); pos(n, 245, y)
    bg = find(n, "Background"); size(bg, 88, 42); pos(bg, 0, 0); set_sf(bg, "pset_toggle_off_v10")
    ck = find(n, "checkmark"); size(ck, 88, 42); pos(ck, 0, 0); set_sf(ck, "pset_toggle_on_v10"); p[ck]["_active"] = True

json.dump(p, open(P, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("patched panelGameView 系统设置")
