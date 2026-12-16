# -*- coding: utf-8 -*-
import os, json, copy

ROOT = "/Volumes/SSD/qing"
SRC = os.path.join(ROOT, "design-previews/效果图V10-new/_source/13-牌局菜单")
IDS = json.load(open(os.path.join(SRC, "menu_ids.json"), encoding="utf-8"))["ids"]
PREFAB = os.path.join(ROOT, "assets/resources/UI/panelGameView.prefab")
BAK = "/tmp/panelGameView.prefab.bak"

def sf(name):
    return IDS[name]["sf"]

def col(r, g, b, a=255):
    return {"__type__": "cc.Color", "r": r, "g": g, "b": b, "a": a}

def comp_obj(d, idx, typ):
    for c in d[idx].get("_components", []) or []:
        o = d[c["__id__"]]
        if o.get("__type__") == typ:
            return o
    return None

def set_sprite(d, idx, frame_name, w, h, enabled=True):
    sp = comp_obj(d, idx, "cc.Sprite")
    sp["_enabled"] = enabled
    sp["_type"] = 0
    sp["_sizeMode"] = 0
    sp["_fillType"] = 0
    sp["_isTrimmedMode"] = True
    sp["_spriteFrame"] = {"__uuid__": sf(frame_name)}
    cs = d[idx]["_contentSize"]
    cs["width"] = w; cs["height"] = h
    d[idx]["_color"] = col(255, 255, 255, 255)

def set_size(d, idx, w, h):
    cs = d[idx]["_contentSize"]
    cs["width"] = w; cs["height"] = h

def set_pos(d, idx, x, y):
    d[idx]["_trs"]["array"][0] = x
    d[idx]["_trs"]["array"][1] = y

def find(d, root, path):
    cur = root
    for part in path.split("/"):
        nxt = None
        for c in d[cur].get("_children", []) or []:
            if d[c["__id__"]]["_name"] == part:
                nxt = c["__id__"]; break
        if nxt is None:
            raise RuntimeError("missing " + path)
        cur = nxt
    return cur

def main():
    d = json.load(open(BAK, encoding="utf-8"))
    menu = 3843
    assert d[menu]["_name"] == "ConfigMain"

    PANEL_W, PANEL_H4 = 440, 608
    CELL_W, CELL_H = 197, 110
    SP_X, SP_Y = 10, 10
    PAD_L, PAD_R, PAD_T, PAD_B = 18, 18, 104, 34

    # root panel
    set_sprite(d, menu, "menu_panel_4", PANEL_W, PANEL_H4, enabled=True)
    set_pos(d, menu, -142, 262.8)
    wt = comp_obj(d, menu, "cc.Widget")
    wt["_enabled"] = True
    wt["_alignFlags"] = 9  # TOP | LEFT
    wt["_left"] = 13; wt["_right"] = 0; wt["_top"] = 100; wt["_bottom"] = 0
    wt["_originalWidth"] = PANEL_W; wt["_originalHeight"] = PANEL_H4
    wt["_isAbsLeft"] = True; wt["_isAbsRight"] = True; wt["_isAbsTop"] = True

    lay = comp_obj(d, menu, "cc.Layout")
    lay["_enabled"] = True
    lay["_layoutSize"] = {"__type__": "cc.Size", "width": PANEL_W, "height": PANEL_H4}
    lay["_resize"] = 0
    lay["_N$layoutType"] = 3  # GRID
    lay["_N$cellSize"] = {"__type__": "cc.Size", "width": CELL_W, "height": CELL_H}
    lay["_N$startAxis"] = 0
    lay["_N$paddingLeft"] = PAD_L
    lay["_N$paddingRight"] = PAD_R
    lay["_N$paddingTop"] = PAD_T
    lay["_N$paddingBottom"] = PAD_B
    lay["_N$spacingX"] = SP_X
    lay["_N$spacingY"] = SP_Y
    lay["_N$verticalDirection"] = 1
    lay["_N$horizontalDirection"] = 0

    mapping = [
        ("站起围观", "btn_stand"),
        ("补充钵钵", "btn_buyin"),
        ("留座离桌", "btn_seat"),
        ("牌型展示", "btn_handrank"),
        ("牌局设置", "btn_settings"),
        ("解散房间", "btn_dissolve"),
        ("联系上级", "btn_contact"),
        ("兑换钻石", "btn_exchange"),
        ("退出房间", "btn_exit"),
    ]
    for i, (nm, asset) in enumerate(mapping):
        idx = find(d, menu, nm)
        set_sprite(d, idx, asset, CELL_W, CELL_H, enabled=True)
        r, c = divmod(i, 2)
        cx = -PANEL_W / 2 + PAD_L + c * (CELL_W + SP_X) + CELL_W / 2
        cy = PANEL_H4 / 2 - PAD_T - r * (CELL_H + SP_Y) - CELL_H / 2
        set_pos(d, idx, cx, cy)

    # 默认收起「解散房间」：8 个按钮对应 4 行底板；打开菜单时脚本按房主身份再切换并刷新尺寸
    d[find(d, menu, "解散房间")]["_active"] = False
    # 4 行默认排布：联系上级/兑换钻石/退出房间 前移
    for i, (nm, asset) in enumerate([
        ("站起围观", "btn_stand"), ("补充钵钵", "btn_buyin"),
        ("留座离桌", "btn_seat"), ("牌型展示", "btn_handrank"),
        ("牌局设置", "btn_settings"), ("联系上级", "btn_contact"),
        ("兑换钻石", "btn_exchange"), ("退出房间", "btn_exit")]):
        idx = find(d, menu, nm)
        r, c = divmod(i, 2)
        cx = -PANEL_W / 2 + PAD_L + c * (CELL_W + SP_X) + CELL_W / 2
        cy = PANEL_H4 / 2 - PAD_T - r * (CELL_H + SP_Y) - CELL_H / 2
        set_pos(d, idx, cx, cy)

    # red dot on 联系上级
    dot = find(d, menu, "联系上级/红点")
    set_size(d, dot, 24, 24)
    set_pos(d, dot, 74, 34)
    lb = comp_obj(d, dot, "cc.Label")
    lb["_fontSize"] = 22; lb["_lineHeight"] = 24

    # 关闭上层 remains inactive; 5-row bg frame on root script
    # script component property configMainRows5Frame
    for o in d:
        if isinstance(o, dict) and o.get("__type__") == "4e2dfxQR6JLUai0Z4ywFUgl":
            o["configMainRows5Frame"] = {"__uuid__": sf("menu_panel_5")}
            print("updated rows5 frame")

    json.dump(d, open(PREFAB, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("patched", PREFAB, len(d))

if __name__ == "__main__":
    main()
