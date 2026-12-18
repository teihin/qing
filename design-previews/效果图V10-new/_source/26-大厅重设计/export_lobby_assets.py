#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把已确认的大厅重设计效果图拆成 2x 切图，写入 assets/V10/02-大厅/（保留原 png.meta uuid）。"""
import os, sys, json, uuid, importlib.util, math
from PIL import Image, ImageDraw, ImageFilter, ImageChops
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "../../../.."))
spec = importlib.util.spec_from_file_location("bl", os.path.join(HERE, "build_lobby_redesign.py"))
B = importlib.util.module_from_spec(spec); spec.loader.exec_module(B)
S = B.S
OUT = os.path.join(ROOT, "assets/V10/02-大厅")

def C(w, h):
    return Image.new("RGBA", (int(round(w * S)), int(round(h * S))), (0, 0, 0, 0))

def ensure_meta(fn, w, h):
    path = os.path.join(OUT, fn)
    meta_path = path + ".meta"
    px_w, px_h = int(round(w * S)), int(round(h * S))
    if os.path.exists(meta_path):
        m = json.load(open(meta_path, encoding="utf-8"))
        m["width"] = px_w; m["height"] = px_h
        for k, sub in m.get("subMetas", {}).items():
            sub["width"] = px_w; sub["height"] = px_h
            sub["rawWidth"] = px_w; sub["rawHeight"] = px_h
        json.dump(m, open(meta_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        return m["subMetas"][list(m["subMetas"].keys())[0]]["uuid"]
    stem = fn[:-4]
    tex_uuid = str(uuid.uuid4()); sf_uuid = str(uuid.uuid4())
    m = {
        "ver": "2.3.7", "uuid": tex_uuid, "importer": "texture", "type": "sprite",
        "wrapMode": "clamp", "filterMode": "bilinear", "premultiplyAlpha": False,
        "genMipmaps": False, "packable": True, "width": px_w, "height": px_h, "platformSettings": {},
        "subMetas": {stem: {
            "ver": "1.0.6", "uuid": sf_uuid, "importer": "sprite-frame", "rawTextureUuid": tex_uuid,
            "trimType": "custom", "trimThreshold": 1, "rotated": False, "offsetX": 0, "offsetY": 0,
            "trimX": 0, "trimY": 0, "width": px_w, "height": px_h, "rawWidth": px_w, "rawHeight": px_h,
            "borderTop": 0, "borderBottom": 0, "borderLeft": 0, "borderRight": 0, "subMetas": {}
        }}
    }
    json.dump(m, open(meta_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    return sf_uuid

UUIDS = {}
def save(fn, im, w, h):
    im.save(os.path.join(OUT, fn))
    UUIDS[fn] = ensure_meta(fn, w, h)
    print("saved", fn, im.size)

# 1. 背景
bg = B.make_background()
save("lobby_bg.png", bg, 750, 1624)

# 2. 左下角筹码
c = C(170, 150); B.draw_bg_decor(c, 0, -1330)
save("lobby_chips.png", c, 170, 150)

# 3. 顶部 LOGO 牌匾
c = C(396, 140); B.draw_logo_plaque(c, 30, 25, 336, 90)
save("lobby_brand.png", c, 396, 140)

# 4. 设置按钮
c = C(90, 90)
B.panel(c, (16, 16, 74, 74), 17,
        fill_top=(38, 23, 26, 242), fill_bot=(12, 8, 10, 250),
        border=((0, (196, 166, 156, 240)), (0.5, (70, 44, 46, 230)), (1, (146, 36, 40, 235))),
        border_w=1.6, shadow=10, shadow_a=180, shadow_dy=4, sheen=0.14, top_rim=95)
B.draw_icon_sliders(c, 45, 45)
save("lobby_icon_settings_hd.png", c, 90, 90)

# 5. 排行榜按钮
c = C(176, 90)
B.panel(c, (16, 16, 160, 74), 29,
        fill_top=(40, 24, 27, 242), fill_bot=(12, 8, 10, 250),
        border=((0, (206, 166, 150, 240)), (0.5, (72, 44, 44, 230)), (1, (176, 42, 46, 240))),
        border_w=1.6, shadow=10, shadow_a=180, shadow_dy=5, sheen=0.14, top_rim=95, glow=(190, 38, 36, 12, 4))
B.draw_icon_trophy(c, 48, 45, (246, 206, 134, 255))
B.text_at(c, (112, 45), "排行榜", B.cjkB(22), fill=(250, 238, 228, 255), anchor="mm", s_off=(0, 1.6), s_alpha=170, s_blur=1.2)
save("lobby_rank.png", c, 176, 90)

# 6. 资料卡背景（含货币胶囊、图标与静态标签）
# 本地原点 design (6,104)，画布 738x190，panel 本地 (22,22,716,168)
c = C(738, 190)
B.panel(c, (22, 22, 716, 168), 30,
        fill_top=(44, 26, 30, 236), fill_bot=(14, 10, 12, 248),
        border=((0, (244, 200, 182, 250)), (0.26, (118, 78, 76, 240)), (0.58, (56, 34, 36, 235)), (0.86, (152, 40, 44, 240)), (1, (236, 70, 66, 248))),
        border_w=2.0, shadow=18, shadow_a=205, shadow_dy=8, sheen=0.16, top_rim=115, glow=(240, 44, 46, 16, 5))
for i, (label, icon, label_col) in enumerate([("金币", "coin", (240, 200, 132, 255)), ("钻石", "diamond", (150, 204, 228, 255))]):
    bx0, by0, bx1, by1 = 428, 38 + i * 56, 694, 86 + i * 56
    B.panel(c, (bx0, by0, bx1, by1), 24,
            fill_top=(32, 21, 24, 248), fill_bot=(10, 8, 10, 252),
            border=((0, (148, 118, 112, 230)), (0.5, (56, 38, 40, 225)), (1, (112, 30, 34, 235))),
            border_w=1.4, shadow=5, shadow_a=160, shadow_dy=3, sheen=0.12, top_rim=80)
    cyc = (by0 + by1) / 2
    if icon == "coin": B.draw_icon_coin(c, 456, cyc, 16)
    else: B.draw_icon_diamond(c, 456, cyc, 16)
    d = ImageDraw.Draw(c)
    d.line([(B.P(620), B.P(by0 + 10)), (B.P(620), B.P(by1 - 10))], fill=(255, 255, 255, 24), width=max(1, B.P(1)))
    B.text_at(c, (656, cyc), label, B.cjkM(15), fill=label_col, anchor="mm", shadow=False)
save("lobby_profile_bg.png", c, 738, 190)

# 7. 资料卡头像金环（d=88, ring 3.2）
def draw_ring_only(c, cx, cy, d, rw, ring_col):
    """透明中心金属/金色头像环：中心完全不遮挡头像。"""
    k = S
    pad = 10
    size = (d + 2 * rw + 2 * pad)
    loc = Image.new("RGBA", (int(size * k), int(size * k)), (0, 0, 0, 0))
    cc = size * k / 2
    dp = d * k
    rw_px = rw * k
    r_out = dp / 2 + rw_px
    dd = ImageDraw.Draw(loc)
    # 外圈金属环带
    dd.ellipse([cc - r_out, cc - r_out, cc + r_out, cc + r_out], fill=ring_col)
    # 环带内缘深色描边
    dd.ellipse([cc - r_out, cc - r_out, cc + r_out, cc + r_out], outline=(40, 18, 18, 235), width=max(1, int(0.9 * k)))
    # 优质高光弧（左上）
    dd.arc([cc - r_out, cc - r_out, cc + r_out, cc + r_out], 196, 300, fill=(255, 236, 214, 210), width=max(1, int(max(1.0, rw * 0.42) * k)))
    # 挖空中心（与头像同尺寸），不遮挡头像
    dd.ellipse([cc - dp / 2, cc - dp / 2, cc + dp / 2, cc + dp / 2], fill=(0, 0, 0, 0))
    # 环带内缘细亮线（在环带内侧，不压头像）
    r_in = dp / 2 + rw_px * 0.30
    dd.ellipse([cc - r_in, cc - r_in, cc + r_in, cc + r_in], outline=(255, 226, 204, 150), width=max(1, int(0.7 * k)))
    # 再次清空头像区（保险）
    dd.ellipse([cc - dp / 2 + 1, cc - dp / 2 + 1, cc + dp / 2 - 1, cc + dp / 2 - 1], fill=(0, 0, 0, 0))
    return loc, size

locc, sz = draw_ring_only(None, 0, 0, 88, 3.2, (204, 154, 104, 255))
c = C(112, 112); c.alpha_composite(locc, (int((112 - sz) / 2 * S), int((112 - sz) / 2 * S)))
save("lobby_avatar_ring_profile.png", c, 112, 112)

# 资料卡复制图标
c = C(32, 32); B.draw_icon_copy(c, 16, 16, 16)
save("lobby_copy_icon.png", c, 32, 32)

# 8. 额度条背景（静态标题/图标/分隔）
# 本地原点 design (10,266)，画布 730x92，panel (18,18,712,74)
c = C(730, 92)
B.panel(c, (18, 18, 712, 74), 28,
        fill_top=(34, 22, 25, 240), fill_bot=(11, 8, 10, 250),
        border=((0, (140, 110, 104, 230)), (0.5, (52, 34, 36, 220)), (1, (120, 32, 36, 235))),
        border_w=1.5, shadow=12, shadow_a=190, shadow_dy=5, sheen=0.12, top_rim=85)
B.draw_icon_coin(c, 56, 47, 13, star=False)
B.text_at(c, (80, 34), "俱乐部额度", B.cjkM(13.5), fill=(196, 174, 166, 240), anchor="lm", shadow=False)
d = ImageDraw.Draw(c)
d.line([(B.P(365), B.P(32)), (B.P(365), B.P(60))], fill=(255, 255, 255, 22), width=max(1, B.P(1)))
d.polygon([(B.P(365), B.P(39)), (B.P(370), B.P(46)), (B.P(365), B.P(53)), (B.P(360), B.P(46))], fill=(196, 68, 62, 255), outline=(255, 204, 168, 200))
cxp, cyp = 410, 46
d.ellipse([B.P(cxp - 15), B.P(cyp - 15), B.P(cxp + 15), B.P(cyp + 15)], fill=(26, 16, 18, 255), outline=(152, 60, 56, 230), width=max(1, B.P(1.4)))
d.polygon([(B.P(cxp), B.P(cyp - 8)), (B.P(cxp + 8), B.P(cyp + 6)), (B.P(cxp - 8), B.P(cyp + 6))], outline=(236, 196, 140, 255), width=max(1, B.P(1.6)))
B.text_at(c, (434, 34), "联盟池", B.cjkM(13.5), fill=(196, 174, 166, 240), anchor="lm", shadow=False)
save("lobby_quota_bg.png", c, 730, 92)

# 9. 筛选条背景
c = C(402, 88)
B.panel(c, (14, 14, 388, 74), 30,
        fill_top=(34, 22, 25, 240), fill_bot=(11, 8, 10, 250),
        border=((0, (140, 110, 104, 230)), (0.5, (52, 34, 36, 220)), (1, (120, 32, 36, 235))),
        border_w=1.5, shadow=10, shadow_a=180, shadow_dy=4, sheen=0.10, top_rim=85)
save("lobby_tabs_bg.png", c, 402, 88)

# 10. 选中胶囊（全 Tab） 112x70，box (12,12,100,58)
c = C(112, 70); B.crystal_capsule(c, (12, 12, 100, 58), 23, tint="red", shadow=6, sheen=1.0)
save("lobby_tab_on.png", c, 112, 70)
# 透明未选中底
c = C(88, 46)
save("lobby_tab_off.png", c, 88, 46)

# 11. checkbox 33x33
def make_check(on):
    c = C(33, 33)
    B.panel(c, (4, 4, 29, 29), 7,
            fill_top=(46, 26, 28, 250) if on else (36, 23, 26, 248),
            fill_bot=(16, 8, 10, 252),
            border=((0, (255, 220, 190, 250) if on else (210, 100, 92, 240)), (0.5, (150, 60, 58, 240)), (1, (240, 84, 74, 250) if on else (176, 52, 54, 240))),
            border_w=1.5, shadow=4, shadow_a=140, shadow_dy=2, sheen=0.12, top_rim=90)
    if on:
        dd = ImageDraw.Draw(c)
        dd.line([(B.P(10), B.P(17)), (B.P(15), B.P(22)), (B.P(24), B.P(11))], fill=(255, 214, 140, 255), width=B.P(2.4), joint="curve")
    return c
save("lobby_check_off.png", make_check(False), 33, 33)
save("lobby_check_on.png", make_check(True), 33, 33)

# 12. 加入房间按钮 222x104, box (20,20,202,84) 182x64
c = C(222, 104)
B.crystal_capsule(c, (20, 20, 202, 84), 32, tint="red", shadow=8, sheen=1.15)
B.draw_icon_lightning(c, 58, 52, 17, (255, 232, 192, 255))
B.text_at(c, (124, 52), "加入房间", B.cjkB(24), fill=(255, 247, 240, 255), anchor="mm", s_off=(0, 1.8), s_alpha=170, s_blur=1.3)
save("lobby_join.png", c, 222, 104)

# 13. 房间卡片底图 355x454
c = C(355, 454); B.draw_room_card(c, 0, 0, 355, 454, {}, frame_only=True)
save("lobby_card_bg.png", c, 355, 454)

# 14. 头像槽金属环 52x52
locc, sz = draw_ring_only(None, 0, 0, 46, 1.8, (204, 128, 116, 255))
c = C(52, 52); c.alpha_composite(locc, (int((52 - sz) / 2 * S), int((52 - sz) / 2 * S)))
save("lobby_avatar_ring_slot.png", c, 52, 52)

# 15. 皮数胶囊 150x64, box (11,12,139,52)
c = C(150, 64); B.crystal_capsule(c, (11, 12, 139, 52), 20, tint="red", shadow=6, sheen=1.0)
save("lobby_stake_capsule.png", c, 150, 64)

# 16. 状态胶囊 176x68, box (12,12,164,57) 152x45
def make_status(tint, dot_col, dot_out):
    c = C(176, 68)
    B.crystal_capsule(c, (12, 12, 164, 57), 22.5, tint=tint, shadow=6, sheen=1.0)
    dd = ImageDraw.Draw(c)
    dd.ellipse([B.P(88 - 34 - 4.6), B.P(34.5 - 4.6), B.P(88 - 34 + 4.6), B.P(34.5 + 4.6)], fill=dot_col, outline=dot_out, width=max(1, B.P(0.9)))
    return c
save("lobby_status_live.png", make_status("red", (255, 214, 198, 255), (255, 230, 214, 175)), 176, 68)
save("lobby_status_wait.png", make_status("gold", (255, 224, 140, 255), (255, 244, 206, 190)), 176, 68)
save("lobby_status_full.png", make_status("dark", (196, 202, 212, 255), (228, 232, 240, 170)), 176, 68)

# 17. 私密房角标 64x26
c = C(64, 26)
B.panel(c, (2, 2, 62, 24), 10, fill_top=(56, 38, 22, 245), fill_bot=(24, 16, 10, 248),
        border=((0, (240, 200, 126, 255)), (0.5, (128, 88, 44, 240)), (1, (206, 150, 76, 240))),
        border_w=1.2, shadow=3, shadow_a=130, shadow_dy=2, sheen=0.12, top_rim=80)
B.text_at(c, (32, 13), "私密房", B.cjkM(12), fill=(250, 226, 180, 255), anchor="mm", shadow=False)
save("lobby_private.png", c, 64, 26)

# 18. 底部导航底座 750x180（局部坐标，dock y 24..148）
dx0, dy0, dx1, dy1, dr = 22, 24, 728, 148, 58
c = C(750, 180)
for blur_r, alpha_v in [(11, 88), (5, 128)]:
    padp = B.P(46)
    rw = (dx1 - dx0) * S + padp * 2; rh = (dy1 - dy0) * S + padp * 2
    gm = Image.new("L", (rw, rh), 0)
    x0p = (dx0 - 6) * S + padp
    y0p = (dy0 - 6) * S + padp
    ImageDraw.Draw(gm).rounded_rectangle([x0p, y0p, x0p + (dx1 - dx0) * S, y0p + (dy1 - dy0) * S], radius=B.P(dr), fill=alpha_v)
    gm = gm.filter(ImageFilter.GaussianBlur(blur_r * S * 0.55))
    gl = Image.new("RGBA", (rw, rh), (255, 54, 48, 255)); gl.putalpha(gm)
    B.paste_region(c, gl, B.P(dx0 - 6) - padp, B.P(dy0 - 6) - padp)
B.panel(c, (dx0, dy0, dx1, dy1), dr,
        fill_top=(62, 32, 36, 242), fill_bot=(16, 10, 12, 252),
        border=((0, (255, 224, 206, 255)), (0.22, (176, 118, 108, 250)), (0.55, (86, 42, 46, 240)),
                (0.82, (164, 40, 44, 246)), (1, (255, 88, 78, 255))),
        border_w=2.2, shadow=20, shadow_a=200, shadow_dy=6, sheen=0.18, top_rim=140, glow=(255, 58, 50, 44, 7))
ix0, iy0, ix1, iy1 = dx0 + 5, dy0 + 5, dx1 - 5, dy1 - 5
iw, ih = int((ix1 - ix0) * S), int((iy1 - iy0) * S)
rgrad = B.grad_img(iw, ih, [
    (0.0, (255, 240, 232, 30)), (0.20, (255, 140, 120, 0)),
    (0.62, (255, 88, 74, 0)), (0.84, (250, 68, 58, 46)), (1.0, (255, 86, 68, 108)),
], "v")
rgrad.putalpha(ImageChops.multiply(rgrad.getchannel("A"), B.rmask(iw, ih, B.P(dr - 5))))
B.paste_region(c, rgrad, B.P(ix0), B.P(iy0))
rim_l = Image.new("RGBA", (iw, ih), (0, 0, 0, 0))
ImageDraw.Draw(rim_l).rounded_rectangle([B.P(3), B.P(3), iw - 1 - B.P(3), ih - 1 - B.P(3)], radius=B.P(dr - 9), outline=(255, 152, 124, 90), width=max(1, B.P(1.2)))
B.paste_region(c, rim_l, B.P(ix0), B.P(iy0))
save("lobby_nav_bg.png", c, 750, 180)

# 19. 中央徽章 190x190
c = C(190, 190)
for br2, al2 in [(14, 70), (6, 112)]:
    padp = B.P(30)
    rw = int(132 * S + padp * 2); rh = rw
    gm = Image.new("L", (rw, rh), 0)
    c0 = padp + B.P(73)
    ImageDraw.Draw(gm).ellipse([c0 - B.P(73), c0 - B.P(73), c0 + B.P(73), c0 + B.P(73)], fill=al2)
    gm = gm.filter(ImageFilter.GaussianBlur(br2 * S * 0.45))
    gl = Image.new("RGBA", (rw, rh), (255, 56, 50, 255)); gl.putalpha(gm)
    B.paste_region(c, gl, B.P(95) - c0, B.P(95) - c0)
B.icon_medallion(c, 95, 95, 132)
save("lobby_nav_center.png", c, 190, 190)

# 20. 四个导航水晶按钮（普通/选中）
for kind, label, fn in [("service", "客服", "lobby_nav_service"), ("club", "俱乐部", "lobby_nav_club"),
                        ("promo", "推广", "lobby_nav_promo"), ("mine", "我的", "lobby_nav_mine")]:
    c = C(130, 126); B.draw_nav_button(c, 65, 13, 104, 100, kind, label, active=False)
    save(fn + ".png", c, 130, 126)
    c = C(130, 126); B.draw_nav_button(c, 65, 13, 104, 100, kind, label, active=True)
    save(fn + "_on.png", c, 130, 126)

# 21. 空位占位图标 52x52（透明底，暗色玻璃圆 + 虚线环 + 人形轮廓）
def make_empty_seat():
    k = 4  # 4x 超采样后缩到 2x
    size = 52
    px = size * k
    im = Image.new("RGBA", (px, px), (0, 0, 0, 0))
    dd = ImageDraw.Draw(im)
    cx = cy = px / 2.0
    r = 23.5 * k
    # 暗色玻璃底
    dd.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(26, 14, 17, 168))
    # 内圈微光
    r2 = 21.6 * k
    dd.ellipse([cx - r2, cy - r2, cx + r2, cy + r2], outline=(120, 56, 54, 90), width=max(1, int(0.7 * k)))
    # 实线外环（暗红金属细边）+ 顶部微高光
    dd.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(176, 104, 96, 190), width=max(1, int(1.6 * k)))
    r_hi = 23.5 * k
    dd.arc([cx - r_hi, cy - r_hi, cx + r_hi, cy + r_hi], 200, 320, fill=(246, 196, 176, 160), width=max(1, int(1.1 * k)))
    # 人形轮廓（头 + 肩）
    col = (198, 154, 146, 190)
    hr = 4.6 * k
    hy = cy - 4.0 * k
    dd.ellipse([cx - hr, hy - hr, cx + hr, hy + hr], outline=col, width=max(1, int(1.5 * k)))
    bbox = [cx - 9.5 * k, cy + 1.0 * k, cx + 9.5 * k, cy + 19.0 * k]
    dd.arc(bbox, 200, 340, fill=col, width=max(1, int(1.5 * k)))
    return im.resize((size * S, size * S), Image.LANCZOS)

save("lobby_seat_empty.png", make_empty_seat(), 52, 52)

json.dump(UUIDS, open(os.path.join(HERE, "asset_uuids.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("DONE", len(UUIDS))
