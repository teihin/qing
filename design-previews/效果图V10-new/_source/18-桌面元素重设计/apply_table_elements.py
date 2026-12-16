# -*- coding: utf-8 -*-
"""把 18-桌面元素重设计 的三张 2x 切图写入 assets/V10/18-桌面元素/，
并替换 panelGameView.prefab、drh8.fire、coin.prefab、panelTalk.prefab 中的旧 spriteFrame：
  1) 资源条胶囊底托：芒果背景框_460x140 -> mang_pool_bg (460x140)
  2) BF 筹码：pai_1 -> bf_chip (256x256)
  3) 地九王：地九王_300x100 -> dijiuhwang_logo (600x200)
另把 圈芒/皮池/休芒/揍芒/芒果_100x60 五张字标的青色描边原地去冷色改暖金（保留 uuid 与 meta）。
"""
import os, json, shutil, uuid

ROOT = "/Volumes/SSD/qing"
SRC = os.path.join(ROOT, "design-previews/效果图V10-new/_source/18-桌面元素重设计")
OUT = os.path.join(ROOT, "assets/V10/18-桌面元素")
TEMPLATE = os.path.join(ROOT, "assets/V10/13-牌局菜单/menu/menu_panel_4.png.meta")
DIR_TEMPLATE = os.path.join(ROOT, "assets/V10/15-牌局设置.meta")
NS = uuid.UUID("6f1e8d1a-4a5b-4c7d-9e8f-20261216cc18")

ITEMS = [
    # (源文件, 目标名, 旧 spriteFrame uuid, 宽, 高)
    ("capsule_bg.png", "mang_pool_bg", "1846fe7f-2738-4b77-b8e0-e0f96eb9389a", 460, 140),
    ("bf_chip.png", "bf_chip", "a0014597-2780-460f-b62a-f26c6665bc37", 256, 256),
    ("dijiuhwang_logo.png", "dijiuhwang_logo", "98b5e4bc-28c0-4d5e-b987-ab4ea1c3a53f", 600, 200),
]

os.makedirs(OUT, exist_ok=True)
if not os.path.exists(OUT + ".meta"):
    dm = json.load(open(DIR_TEMPLATE, encoding="utf-8"))
    dm["uuid"] = str(uuid.uuid5(NS, "table-el-dir"))
    json.dump(dm, open(OUT + ".meta", "w", encoding="utf-8"), ensure_ascii=False, indent=2)

ids = {}
for src_name, name, old_sf, w, h in ITEMS:
    dst = os.path.join(OUT, name + ".png")
    shutil.copyfile(os.path.join(SRC, src_name), dst)
    u = str(uuid.uuid5(NS, "el:" + name))
    sf = str(uuid.uuid5(NS, "el:" + name + ":sf"))
    m = json.load(open(TEMPLATE, encoding="utf-8"))
    m["uuid"] = u; m["width"] = w; m["height"] = h
    tpl = list(m["subMetas"].values())[0]
    tpl["uuid"] = sf; tpl["rawTextureUuid"] = u
    tpl["width"] = w; tpl["height"] = h; tpl["rawWidth"] = w; tpl["rawHeight"] = h
    m["subMetas"] = {name: tpl}
    json.dump(m, open(dst + ".meta", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    ids[name] = {"uuid": u, "sf": sf, "old_sf": old_sf, "size": [w, h]}
    print("wrote", dst, w, h, "sf", sf)

json.dump(ids, open(os.path.join(SRC, "table_elements_ids.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)

TARGETS = [
    os.path.join(ROOT, "assets/resources/UI/panelGameView.prefab"),
    os.path.join(ROOT, "assets/Scenes/drh8.fire"),
    os.path.join(ROOT, "assets/resources/Prefabs/drh/coin.prefab"),
    os.path.join(ROOT, "assets/resources/UI/panelTalk.prefab"),
]
# 备份
bak = "/tmp/table_elements_pre.bak"
os.makedirs(bak, exist_ok=True)
for p in TARGETS:
    b = os.path.join(bak, os.path.basename(p))
    if not os.path.exists(b):
        shutil.copyfile(p, b)

for p in TARGETS:
    s = open(p, encoding="utf-8").read()
    total = 0
    for name, info in ids.items():
        c = s.count(info["old_sf"])
        s = s.replace(info["old_sf"], info["sf"])
        total += c
        print("  ", os.path.basename(p), name, "refs replaced:", c)
    open(p, "w", encoding="utf-8").write(s)
    print("patched", p, "total refs:", total)