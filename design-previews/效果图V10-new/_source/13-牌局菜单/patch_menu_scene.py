# -*- coding: utf-8 -*-
"""同步 patch assets/Scenes/drh8.fire 中内嵌的 panelGameView/ConfigMain（牌桌场景不是实例化 prefab）。"""
import os, json

ROOT = "/Volumes/SSD/qing"
SRC = os.path.join(ROOT, "design-previews/效果图V10-new/_source/13-牌局菜单")
IDS = json.load(open(os.path.join(SRC, "menu_ids.json"), encoding="utf-8"))["ids"]
SCENE = os.path.join(ROOT, "assets/Scenes/drh8.fire")
BAK = "/tmp/drh8.fire.bak"
def sf(name): return IDS[name]["sf"]
def col(r,g,b,a=255): return {"__type__":"cc.Color","r":r,"g":g,"b":b,"a":a}

def comp_idx(d, idx, typ):
    for c in d[idx].get("_components", []) or []:
        if d[c["__id__"]].get("__type__") == typ: return c["__id__"]
    return None
def comp(d, idx, typ):
    ci = comp_idx(d, idx, typ)
    return d[ci] if ci is not None else None

def set_sprite(d, idx, frame_name, w, h, enabled=True):
    sp = comp(d, idx, "cc.Sprite")
    sp["_enabled"] = enabled; sp["_type"] = 0; sp["_sizeMode"] = 0; sp["_fillType"] = 0
    sp["_isTrimmedMode"] = True; sp["_spriteFrame"] = {"__uuid__": sf(frame_name)}
    d[idx]["_contentSize"]["width"] = w; d[idx]["_contentSize"]["height"] = h
    d[idx]["_color"] = col(255,255,255,255)
def set_size(d, idx, w, h):
    d[idx]["_contentSize"]["width"] = w; d[idx]["_contentSize"]["height"] = h
def set_pos(d, idx, x, y):
    d[idx]["_trs"]["array"][0] = x; d[idx]["_trs"]["array"][1] = y
def child(d, node, name):
    for c in d[node].get("_children", []) or []:
        if d[c["__id__"]]["_name"] == name: return c["__id__"]
    raise RuntimeError("missing child " + name)

def main():
    d = json.load(open(BAK, encoding="utf-8"))
    menu = None
    for i, o in enumerate(d):
        if isinstance(o, dict) and o.get("__type__") == "cc.Node" and o.get("_name") == "ConfigMain":
            menu = i; break
    assert menu is not None
    PANEL_W, PANEL_H4 = 440, 608
    CELL_W, CELL_H = 197, 110
    SP_X, SP_Y = 10, 10
    PAD_L, PAD_R, PAD_T, PAD_B = 18, 18, 104, 34

    set_sprite(d, menu, "menu_panel_4", PANEL_W, PANEL_H4, enabled=True)
    set_pos(d, menu, -142, 262.8)
    wt = comp(d, menu, "cc.Widget")
    wt["_enabled"] = True; wt["_alignFlags"] = 9
    wt["_left"] = 13; wt["_right"] = 0; wt["_top"] = 100; wt["_bottom"] = 0
    wt["_originalWidth"] = PANEL_W; wt["_originalHeight"] = PANEL_H4
    wt["_isAbsLeft"] = True; wt["_isAbsRight"] = True; wt["_isAbsTop"] = True

    lay = comp(d, menu, "cc.Layout")
    lay["_enabled"] = True
    lay["_layoutSize"] = {"__type__": "cc.Size", "width": PANEL_W, "height": PANEL_H4}
    lay["_resize"] = 0; lay["_N$layoutType"] = 3; lay["_N$startAxis"] = 0
    lay["_N$cellSize"] = {"__type__": "cc.Size", "width": CELL_W, "height": CELL_H}
    lay["_N$paddingLeft"] = PAD_L; lay["_N$paddingRight"] = PAD_R
    lay["_N$paddingTop"] = PAD_T; lay["_N$paddingBottom"] = PAD_B
    lay["_N$spacingX"] = SP_X; lay["_N$spacingY"] = SP_Y
    lay["_N$verticalDirection"] = 1; lay["_N$horizontalDirection"] = 0

    pairs = [
        ("站起围观", "btn_stand"), ("补充钵钵", "btn_buyin"),
        ("留座离桌", "btn_seat"), ("牌型展示", "btn_handrank"),
        ("牌局设置", "btn_settings"), ("解散房间", "btn_dissolve"),
        ("联系上级", "btn_contact"), ("兑换钻石", "btn_exchange"),
        ("退出房间", "btn_exit"),
    ]
    for i, (nm, asset) in enumerate(pairs):
        idx = child(d, menu, nm)
        set_sprite(d, idx, asset, CELL_W, CELL_H, enabled=True)
        r, c = divmod(i, 2)
        cx = -PANEL_W / 2 + PAD_L + c * (CELL_W + SP_X) + CELL_W / 2
        cy = PANEL_H4 / 2 - PAD_T - r * (CELL_H + SP_Y) - CELL_H / 2
        set_pos(d, idx, cx, cy)

    # 4 行默认布局（解散房间先收起）
    d[child(d, menu, "解散房间")]["_active"] = False
    for i, (nm, _) in enumerate([
        ("站起围观", 0), ("补充钵钵", 0), ("留座离桌", 0), ("牌型展示", 0),
        ("牌局设置", 0), ("联系上级", 0), ("兑换钻石", 0), ("退出房间", 0)]):
        idx = child(d, menu, nm)
        r, c = divmod(i, 2)
        cx = -PANEL_W / 2 + PAD_L + c * (CELL_W + SP_X) + CELL_W / 2
        cy = PANEL_H4 / 2 - PAD_T - r * (CELL_H + SP_Y) - CELL_H / 2
        set_pos(d, idx, cx, cy)

    dot = child(d, child(d, menu, "联系上级"), "红点")
    set_size(d, dot, 24, 24); set_pos(d, dot, 74, 34)
    lb = comp(d, dot, "cc.Label")
    lb["_fontSize"] = 22; lb["_lineHeight"] = 24

    for o in d:
        if isinstance(o, dict) and o.get("__type__") == "4e2dfxQR6JLUai0Z4ywFUgl":
            o["configMainRows5Frame"] = {"__uuid__": sf("menu_panel_5")}
            print("updated scene script rows5")

    json.dump(d, open(SCENE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("patched scene", SCENE, len(d), "menu idx", menu)

if __name__ == "__main__":
    main()
