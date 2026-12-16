# -*- coding: utf-8 -*-
"""替换 zuotype 桌面与牌背为 V10（保留原文件名与 .meta uuid）：
桌面：1=绯红(默认) 2=蓝 3=绿 4=青 5=紫（旧金棕 5 被移除）
牌背：牌背0/搓背0=皇家蓝；1=宝石红；2=祖母绿。"""
import os, shutil, sys, json
from PIL import Image
ROOT = "/Volumes/SSD/qing"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from compose_effect import make_red_table

Z = os.path.join(ROOT, "assets/resources/zuotype")
BAK = "/tmp/zuotype.pre_settings"
os.makedirs(BAK, exist_ok=True)
if not os.path.exists(os.path.join(BAK, "1.png")):
    for fn in ["1.png", "2.png", "3.png", "4.jpg", "5.jpg", "1.png.meta", "2.png.meta", "3.png.meta", "4.jpg.meta", "5.jpg.meta"]:
        shutil.copy2(os.path.join(Z, fn), os.path.join(BAK, fn))

def load(fn):
    return Image.open(os.path.join(BAK, fn))

def save_meta_dims(path, w, h):
    m = json.load(open(path, encoding="utf-8"))
    m["width"] = w; m["height"] = h
    for sub in m.get("subMetas", {}).values():
        sub["width"] = w; sub["height"] = h
        sub["rawWidth"] = w; sub["rawHeight"] = h
    json.dump(m, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

# ---- 桌面重排 ----
old1, old2, old3, old4 = load("1.png").convert("RGBA"), load("2.png").convert("RGBA"), load("3.png").convert("RGBA"), load("4.jpg").convert("RGB")
new1 = make_red_table(750, 1624).convert("RGB").convert("RGBA")
new1.save(os.path.join(Z, "1.png"))
old1.save(os.path.join(Z, "2.png"))
old2.save(os.path.join(Z, "3.png"))
old3.convert("RGB").save(os.path.join(Z, "4.jpg"), quality=95)
old4.save(os.path.join(Z, "5.jpg"), quality=95)
save_meta_dims(os.path.join(Z, "1.png.meta"), 750, 1624)
save_meta_dims(os.path.join(Z, "2.png.meta"), 922, 2048)
save_meta_dims(os.path.join(Z, "3.png.meta"), 922, 2048)
save_meta_dims(os.path.join(Z, "4.jpg.meta"), 922, 2048)
save_meta_dims(os.path.join(Z, "5.jpg.meta"), 750, 1334)

# ---- 牌背 0/1/2 ----
backs = [("牌背0.png", "vector_sapphire.png"), ("牌背1.png", "vector_ruby.png"), ("牌背2.png", "vector_emerald.png")]
for fn, src in backs:
    im = Image.open(os.path.join(HERE, src)).convert("RGBA")
    im.save(os.path.join(Z, fn))
    cuo = fn.replace("牌背", "搓背")
    im.save(os.path.join(Z, cuo))
    for f in (fn, cuo):
        save_meta_dims(os.path.join(Z, f + ".meta"), im.width, im.height)

for fn in ["1.png", "2.png", "3.png", "4.jpg", "5.jpg", "牌背0.png", "牌背1.png", "牌背2.png", "搓背0.png", "搓背1.png", "搓背2.png"]:
    im = Image.open(os.path.join(Z, fn)); print(fn, im.size, im.mode)