# -*- coding: utf-8 -*-
"""把 16-游戏内图标 的 7 个 HUD 图标写入 assets/V10/16-游戏内图标/ 并替换
panelGameView.prefab + drh8.fire 中 6 个 HUD Sprite 的 spriteFrame（保留 UUID 之外的一切属性）。"""
import os, json, shutil, uuid

ROOT = "/Volumes/SSD/qing"
SRC = os.path.join(ROOT, "design-previews/效果图V10-new/_source/16-游戏内图标")
OUT = os.path.join(ROOT, "assets/V10/16-游戏内图标")
TEMPLATE = os.path.join(ROOT, "assets/V10/13-牌局菜单/menu/menu_panel_4.png.meta")
DIR_TEMPLATE = os.path.join(ROOT, "assets/V10/15-牌局设置.meta")
NS = uuid.UUID("6f1e8d1a-4a5b-4c7d-9e8f-20261216cc16")
NAMES = ["menu", "play", "cards", "headset", "list", "mic", "smile"]

os.makedirs(OUT, exist_ok=True)
if not os.path.exists(OUT + ".meta"):
    dm = json.load(open(DIR_TEMPLATE, encoding="utf-8"))
    dm["uuid"] = str(uuid.uuid5(NS, "hud-dir"))
    json.dump(dm, open(OUT + ".meta", "w", encoding="utf-8"), ensure_ascii=False, indent=2)

ids = {}
for n in NAMES:
    src = os.path.join(SRC, "icon_%s.png" % n)
    dst = os.path.join(OUT, "hud_icon_%s.png" % n)
    shutil.copyfile(src, dst)
    name = "hud_icon_%s" % n
    u = str(uuid.uuid5(NS, "hud:" + name))
    sf = str(uuid.uuid5(NS, "hud:" + name + ":sf"))
    m = json.load(open(TEMPLATE, encoding="utf-8"))
    m["uuid"] = u; m["width"] = 340; m["height"] = 340
    tpl = list(m["subMetas"].values())[0]
    tpl["uuid"] = sf; tpl["rawTextureUuid"] = u
    tpl["width"] = 340; tpl["height"] = 340; tpl["rawWidth"] = 340; tpl["rawHeight"] = 340
    m["subMetas"] = {name: tpl}
    json.dump(m, open(dst + ".meta", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    ids[n] = {"uuid": u, "sf": sf}

# old V7 sub uuid -> new sf uuid
OLD = {}
for old_name, key in [("1_170x170", "menu"), ("2_170x170", "play"), ("3_170x170", "cards"),
                      ("4_170x170", "headset"), ("5_170x170", "list"),
                      ("6_170x170", "mic"), ("表情_170x170", "smile")]:
    om = json.load(open(os.path.join(ROOT, "assets/V7/游戏内/%s.png.meta" % old_name), encoding="utf-8"))
    OLD[list(om["subMetas"].values())[0]["uuid"]] = ids[key]["sf"]

json.dump({"ids": ids, "old_to_new": OLD}, open(os.path.join(SRC, "hud_icon_ids.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=2)

def patch(path_):
    d = json.load(open(path_, encoding="utf-8"))
    cnt = 0
    def walk(x):
        nonlocal cnt
        if isinstance(x, dict):
            u = x.get("__uuid__")
            if u in OLD:
                x["__uuid__"] = OLD[u]; cnt += 1
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(d)
    json.dump(d, open(path_, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("patched", path_, "sprite refs:", cnt)

if __name__ == "__main__":
    patch(os.path.join(ROOT, "assets/resources/UI/panelGameView.prefab"))
    patch(os.path.join(ROOT, "assets/Scenes/drh8.fire"))
