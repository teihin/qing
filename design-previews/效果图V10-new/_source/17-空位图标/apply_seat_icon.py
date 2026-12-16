# -*- coding: utf-8 -*-
"""把 17-空位图标 的 384×384 2x 切图写入 assets/V10/17-空位图标/，
并替换 panelGameView.prefab + drh8.fire 中旧空位图标 spriteFrame（8 个坐下节点）。"""
import os, json, shutil, uuid

ROOT = "/Volumes/SSD/qing"
SRC = os.path.join(ROOT, "design-previews/效果图V10-new/_source/17-空位图标")
OUT = os.path.join(ROOT, "assets/V10/17-空位图标")
TEMPLATE = os.path.join(ROOT, "assets/V10/13-牌局菜单/menu/menu_panel_4.png.meta")
DIR_TEMPLATE = os.path.join(ROOT, "assets/V10/15-牌局设置.meta")
NS = uuid.UUID("6f1e8d1a-4a5b-4c7d-9e8f-20261216cc17")
NAME = "empty_seat_light"

os.makedirs(OUT, exist_ok=True)
if not os.path.exists(OUT + ".meta"):
    dm = json.load(open(DIR_TEMPLATE, encoding="utf-8"))
    dm["uuid"] = str(uuid.uuid5(NS, "seat-dir"))
    json.dump(dm, open(OUT + ".meta", "w", encoding="utf-8"), ensure_ascii=False, indent=2)

src = os.path.join(SRC, "seat_icon.png")
dst = os.path.join(OUT, NAME + ".png")
shutil.copyfile(src, dst)
u = str(uuid.uuid5(NS, "seat:" + NAME))
sf = str(uuid.uuid5(NS, "seat:" + NAME + ":sf"))
m = json.load(open(TEMPLATE, encoding="utf-8"))
m["uuid"] = u; m["width"] = 384; m["height"] = 384
tpl = list(m["subMetas"].values())[0]
tpl["uuid"] = sf; tpl["rawTextureUuid"] = u
tpl["width"] = 384; tpl["height"] = 384; tpl["rawWidth"] = 384; tpl["rawHeight"] = 384
m["subMetas"] = {NAME: tpl}
json.dump(m, open(dst + ".meta", "w", encoding="utf-8"), ensure_ascii=False, indent=2)

old_m = json.load(open(os.path.join(ROOT, "assets/V7/ingame_empty_seat_clean_v8.png.meta"), encoding="utf-8"))
OLD_SF = list(old_m["subMetas"].values())[0]["uuid"]
json.dump({"uuid": u, "sf": sf, "old_sf": OLD_SF}, open(os.path.join(SRC, "seat_icon_ids.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=2)

def patch(path_):
    d = json.load(open(path_, encoding="utf-8"))
    cnt = 0
    def walk(x):
        nonlocal cnt
        if isinstance(x, dict):
            if x.get("__uuid__") == OLD_SF:
                x["__uuid__"] = sf; cnt += 1
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(d)
    json.dump(d, open(path_, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("patched", path_, "refs:", cnt)

if __name__ == "__main__":
    patch(os.path.join(ROOT, "assets/resources/UI/panelGameView.prefab"))
    patch(os.path.join(ROOT, "assets/Scenes/drh8.fire"))
