# -*- coding: utf-8 -*-
"""按正式 panelGameView.prefab 的 ConfigMain 子树 + V10 切图自绘校验预览（750x1624 / 750x1334，4/5 行）。"""
import os, json, copy
from PIL import Image, ImageDraw

ROOT = "/Volumes/SSD/qing"
PREFAB = os.path.join(ROOT, "assets/resources/UI/panelGameView.prefab")
OUT = os.path.join(ROOT, "design-previews/效果图V10-new/_source/13-牌局菜单")
BASE = json.load(open(PREFAB, encoding="utf-8"))
IDS = json.load(open(os.path.join(OUT, "menu_ids.json"), encoding="utf-8"))["ids"]
SF = {}
for name, info in IDS.items():
    p = os.path.join(ROOT, "assets/V10/13-牌局菜单/menu", name + ".png")
    SF[info["sf"]] = p

def comp(d, idx, typ):
    for c in d[idx].get("_components", []) or []:
        o = d[c["__id__"]]
        if o.get("__type__") == typ: return o
    return None

def render(d, H, out, five=False):
    menu = 3843
    d = copy.deepcopy(d)
    # simulate script open
    creator = five
    d[menu]["_active"] = True
    dissolve = None
    for c in d[menu]["_children"]:
        if d[c["__id__"]]["_name"] == "解散房间":
            dissolve = c["__id__"]
    d[dissolve]["_active"] = creator
    # script RefreshConfigMainSize
    lay = comp(d, menu, "cc.Layout")
    rows = 5 if creator else 4
    cell_h = lay["_N$cellSize"]["height"]
    height = lay["_N$paddingTop"] + rows * cell_h + max(0, rows - 1) * lay["_N$spacingY"] + lay["_N$paddingBottom"]
    d[menu]["_contentSize"]["height"] = height
    top_edge = H / 2 - 100  # widget top
    y_center = top_edge - height / 2
    bottom_y = y_center - height / 2
    min_bottom = -H / 2 + 16
    if bottom_y < min_bottom:
        y_center += min_bottom - bottom_y
    d[menu]["_trs"]["array"][0] = 0
    d[menu]["_trs"]["array"][1] = y_center
    # sprite: 4/5 panel frame
    sp = comp(d, menu, "cc.Sprite")
    sp["_spriteFrame"] = {"__uuid__": IDS["menu_panel_5" if creator else "menu_panel_4"]["sf"]}
    # canvas: dark game table bg approximation from effect outside panel
    bg = Image.open(os.path.join(ROOT, "design-previews/效果图V10-new/13-牌局菜单/01-牌局菜单.png")).convert("RGBA")
    canvas = Image.new("RGBA", (750, H), (9, 4, 6, 255))
    # crop panel region from bg for decorative background (only outside menu region)
    canvas.alpha_composite(bg.resize((750, 1624), Image.LANCZOS).crop((0, 1400, 750, 1624)), (0, H - 224))
    # draw panel centered x=32..718
    px = 375 - 375 + 13
    py = H / 2 - d[menu]["_trs"]["array"][1] - height / 2
    panel = Image.open(SF[sp["_spriteFrame"]["__uuid__"]]).convert("RGBA").resize((440, int(round(height))), Image.LANCZOS)
    canvas.alpha_composite(panel, (int(round(px)), int(round(py))))
    # draw active children grid
    idx = 0
    for c in d[menu]["_children"]:
        ni = c["__id__"]; n = d[ni]
        if not n["_active"]: continue
        nsp = comp(d, ni, "cc.Sprite")
        if nsp is None: continue
        r, col = divmod(idx, 2)
        x = px + lay["_N$paddingLeft"] + col * (lay["_N$cellSize"]["width"] + lay["_N$spacingX"])
        y = py + lay["_N$paddingTop"] + r * (cell_h + lay["_N$spacingY"])
        img = Image.open(SF[nsp["_spriteFrame"]["__uuid__"]]).convert("RGBA").resize((197, 110), Image.LANCZOS)
        canvas.alpha_composite(img, (int(round(x)), int(round(y))))
        idx += 1
    canvas.convert("RGB").save(out)
    print("saved", out, "panel top", round(py, 1), "bottom", round(py + height, 1))

if __name__ == "__main__":
    render(BASE, 1624, os.path.join(OUT, "preview_1624_4rows.png"), five=False)
    render(BASE, 1334, os.path.join(OUT, "preview_1334_4rows.png"), five=False)
    render(BASE, 1624, os.path.join(OUT, "preview_1624_5rows.png"), five=True)
    render(BASE, 1334, os.path.join(OUT, "preview_1334_5rows.png"), five=True)
