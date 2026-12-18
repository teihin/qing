#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""登录界面主 LOGO：沿用大厅顶部 NG POKER 横向黑玻璃金属牌匾风格，导出 2x 透明底 PNG。"""
import os, json, importlib.util
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "../../../.."))
SRC = os.path.join(ROOT, "design-previews/效果图V10-new/_source/26-大厅重设计/build_lobby_redesign.py")
spec = importlib.util.spec_from_file_location("bl", SRC)
B = importlib.util.module_from_spec(spec); spec.loader.exec_module(B)
S = B.S
OUT = os.path.join(ROOT, "assets/V10/01-登录界面/login_logo_plaque.png")
META = OUT + ".meta"

W, H = 540, 190           # 逻辑画布（中心与牌匾中心重合）
PX0, PY0, PW, PH = 30, 30, 480, 130
c = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
B.panel(c, (PX0, PY0, PX0 + PW, PY0 + PH), 28,
        fill_top=(28, 16, 18, 248), fill_bot=(8, 5, 7, 252),
        border=((0, (210, 168, 158, 255)), (0.35, (86, 54, 56, 255)), (0.72, (52, 28, 30, 255)), (1, (170, 42, 48, 255))),
        border_w=2.2, shadow=16, shadow_a=200, shadow_dy=7, sheen=0.14, top_rim=118, glow=(236, 42, 44, 72, 15))
cy = PY0 + PH / 2.0
ew = 146
gap = 22
poker_font = B.enBlk(51)
poker_w = B.text_width("POKER", poker_font)
total_w = ew + gap + poker_w
start_x = PX0 + (PW - total_w) / 2.0
B.emblem_3d(c, start_x + ew / 2.0, cy, ew)
px = start_x + ew + gap
B.text_3d(c, (px, cy), "POKER", poker_font,
          [(0, (255, 255, 253, 255)), (0.40, (252, 246, 240, 255)), (0.72, (240, 228, 222, 255)), (1.0, (222, 208, 202, 255))],
          extrude=(86, 20, 24, 255), depth=2, anchor="lm")
c.save(OUT)
import uuid, copy, os.path as _os
if not _os.path.exists(META):
    base = json.load(open(OUT.replace(".png", ".png") if False else os.path.join(ROOT, "assets/V10/01-登录界面/login_logo.png.meta"), encoding="utf-8"))
    nm = copy.deepcopy(base); nm["uuid"] = str(uuid.uuid4())
    sb = nm["subMetas"].pop("login_logo"); sb["uuid"] = str(uuid.uuid4()); sb["rawTextureUuid"] = nm["uuid"]
    nm["subMetas"] = {"login_logo_plaque": sb}
    json.dump(nm, open(META, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
m = json.load(open(META, encoding="utf-8"))
m["width"] = W * S; m["height"] = H * S
for k, sub in m.get("subMetas", {}).items():
    sub["width"] = W * S; sub["height"] = H * S; sub["rawWidth"] = W * S; sub["rawHeight"] = H * S
json.dump(m, open(META, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("saved", OUT, c.size)
