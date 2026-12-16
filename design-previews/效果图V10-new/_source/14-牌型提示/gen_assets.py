# -*- coding: utf-8 -*-
"""生成 牌型提示 V10 切图（2x）：弹窗底板 1240x2480、标题牌 700x152（烘焙「牌型展示」金色字）。"""
import os, sys, json, uuid
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from compose_effect import make_title_text

ROOT = "/Volumes/SSD/qing"
OUTDIR = os.path.join(ROOT, "assets/V10/14-牌型提示")
TEMPLATE = os.path.join(ROOT, "assets/V10/13-牌局菜单/menu/menu_panel_4.png.meta")
NS = uuid.UUID("6f1e8d1a-4a5b-4c7d-9e8f-20261216cc14")

os.makedirs(OUTDIR, exist_ok=True)

def write_meta(png_path, name, w, h):
    m = json.load(open(TEMPLATE, encoding="utf-8"))
    u = str(uuid.uuid5(NS, name))
    sf = str(uuid.uuid5(NS, name + ":sf"))
    m["uuid"] = u; m["width"] = w; m["height"] = h
    sub = m["subMetas"]
    tpl = list(sub.values())[0]
    tpl["uuid"] = sf; tpl["rawTextureUuid"] = u
    tpl["width"] = w; tpl["height"] = h; tpl["rawWidth"] = w; tpl["rawHeight"] = h
    m["subMetas"] = {name: tpl}
    json.dump(m, open(png_path + ".meta", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    return u, sf

# 1) 弹窗底板 1240x2480
src = Image.open(os.path.join(HERE, "hand_panel.png")).convert("RGBA").resize((1240, 2480), Image.LANCZOS)
p_bg = os.path.join(OUTDIR, "hand_panel_bg.png")
src.save(p_bg)
u1, sf1 = write_meta(p_bg, "hand_panel_bg", 1240, 2480)

# 2) 标题牌 700x152（含烘焙标题文字）
plaque = Image.open(os.path.join(HERE, "hand_title.png")).convert("RGBA").resize((700, 152), Image.LANCZOS)
txt = make_title_text(700, 152, "牌型展示", 72)
plaque.alpha_composite(txt)
p_title = os.path.join(OUTDIR, "hand_title_plate.png")
plaque.save(p_title)
u2, sf2 = write_meta(p_title, "hand_title_plate", 700, 152)

# 目录 meta
folder_meta = os.path.join(ROOT, "assets/V10/14-牌型提示.meta")
if not os.path.exists(folder_meta):
    json.dump({"ver":"1.1.3","uuid":"0e34c5de-3c1e-5ac1-9f4e-a2a8c9d7a0a1","importer":"folder","isBundle":False,"bundleName":"","priority":1,"compressionType":{},"optimizeHotUpdate":{},"inlineSpriteFrames":{},"isRemoteBundle":{},"subMetas":{}}, open(folder_meta,"w",encoding="utf-8"), indent=2)

ids = {"hand_panel_bg": {"uuid": u1, "sf": sf1, "w": 1240, "h": 2480},
       "hand_title_plate": {"uuid": u2, "sf": sf2, "w": 700, "h": 152}}
json.dump(ids, open(os.path.join(HERE, "hand_ids.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("generated", ids)
