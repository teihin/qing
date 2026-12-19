# -*- coding: utf-8 -*-
import os, sys, json, math
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from v10_redraw_utils import *
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "assets/V10/15-牌局设置")
IDS_PATH = os.path.join(HERE, "pset_ids.json")
IDS = json.load(open(IDS_PATH, encoding="utf-8")) if os.path.exists(IDS_PATH) else {}
TPL = os.path.join(ROOT, "assets/V10/07-弹窗/popup_close.png.meta")


def save(im, name):
    return write_asset(OUT, name, im, IDS, template_meta=TPL)


GOLD_TEXT = [(0, (255, 247, 224)), (0.45, (248, 224, 178)), (1, (208, 158, 98))]
CREAM = (244, 224, 192, 255)


def metallic_rect(cv, box, radius, top=(255, 242, 214), mid=(208, 166, 108), bot=(116, 76, 42), outline=True):
    comp_panel(cv, box, radius, [(0, top + (255,)), (0.45, mid + (255,)), (1, bot + (255,))],
               border_stops=[(0, (255, 250, 232, 255)), (1, (142, 96, 54, 255))] if outline else None,
               bw=1.0, top_hi=False, shadow=False)


# ================= 1. 面板 735x1077 (pad 22, 视觉 691x1033) =================
PAD = 22
AW, AH = 691, 1033
cv = canvas(AW + PAD * 2, AH + PAD * 2)
box = (PAD, PAD, PAD + AW, PAD + AH)
comp_panel(cv, box, 28,
           [(0, (31, 23, 20, 255)), (0.28, (22, 16, 14, 255)), (0.64, (15, 11, 10, 255)), (1, (10, 8, 8, 255))],
           border_stops=[(0, (246, 214, 182)), (0.22, (170, 112, 86)), (0.55, (112, 54, 48)), (0.8, (150, 44, 46)), (1, (255, 74, 84))],
           bw=1.7, top_hi=False, outer_glow=None, shadow=True,
           inner_glow=[(420, 10, 300, 170, (190, 34, 42), 86), (520, 990, 330, 170, (150, 24, 34), 52),
                       (80, 980, 240, 150, (90, 16, 24), 36)])
# clip decorative diagonal wedges to panel mask
m_rr = (PAD, PAD, PAD + AW, PAD + AH, 28)
def deco(d):
    # 右上红色斜向流光
    d.polygon([((PAD + 360) * S, (PAD + 0) * S), ((PAD + AW) * S, (PAD + 0) * S), ((PAD + AW) * S, (PAD + 150) * S)],
              fill=(176, 24, 36, 84))
    d.polygon([((PAD + 455) * S, (PAD + 0) * S), ((PAD + AW) * S, (PAD + 0) * S), ((PAD + AW) * S, (PAD + 58) * S)],
              fill=(255, 64, 72, 54))
    # 底部右侧红色斜切光带
    d.polygon([((PAD + AW - 60) * S, (PAD + AH) * S), ((PAD + AW) * S, (PAD + AH - 190) * S), ((PAD + AW) * S, (PAD + AH) * S)],
              fill=(176, 24, 36, 92))
    d.polygon([((PAD + 250) * S, (PAD + AH) * S), ((PAD + AW - 150) * S, (PAD + AH) * S), ((PAD + AW) * S, (PAD + AH - 60) * S), ((PAD + AW) * S, (PAD + AH) * S)],
              fill=(210, 30, 40, 44))
clip_layer(cv, deco, m_rr)
# 底部红色描边辉光
gl = Image.new("RGBA", cv.size, (0, 0, 0, 0)); gd = ImageDraw.Draw(gl)
gd.rounded_rectangle(((PAD + 2) * S, (PAD + 2) * S, (PAD + AW - 2) * S, (PAD + AH - 2) * S), int(27 * S),
                     outline=(255, 60, 70, 170), width=int(1.6 * S))
gl = gl.filter(ImageFilter.GaussianBlur(5 * S))
aa = np.array(gl.getchannel("A")).astype(np.float32)
H = cv.height; ys = np.linspace(0, 1, H)[:, None]
aa = aa * np.clip((ys - 0.55) / 0.35, 0, 1) ** 1.5 * 0.75
gl.putalpha(Image.fromarray(aa.astype(np.uint8))); cv.alpha_composite(gl)
# 内层内容面板
inner = (PAD + 35, PAD + 119, PAD + 655, PAD + 929)  # screen x65..685, y402..1212
comp_panel(cv, inner, 20,
           [(0, (26, 20, 18, 150)), (0.5, (18, 13, 12, 130)), (1, (12, 9, 9, 150))],
           border_stops=[(0, (255, 216, 188, 78)), (0.5, (170, 80, 70, 56)), (1, (170, 46, 54, 110))],
           bw=1.1, top_hi=False, shadow=False)
# 底部左右角标
lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
for sx, cx in [(1, PAD + 17), (-1, PAD + AW - 17)]:
    cy = PAD + AH - 28
    d.line([((cx - sx * 16) * S, (cy + 14) * S), (cx * S, (cy + 14) * S), (cx * S, (cy - 10) * S)],
           fill=(232, 140, 124, 150), width=int(1.5 * S), joint="curve")
cv.alpha_composite(lay)
save(cv, "pset_panel_v10")

# ================= 2. 标题（含下划线+钻）420x120 =================
# screen center (375,346), 字心 334.5, 下线 y=377, 左线 x=220..434, 钻 x=458
cv = canvas(420, 120)
ox, oy = 165, 286
text_on(cv, (375 - ox, 335 - oy), "牌局设置", 42,
        grad=[(0, (255, 252, 238)), (0.42, (250, 226, 180)), (0.75, (230, 186, 122)), (1, (176, 120, 66))],
        anchor="mm", stroke=1.2, stroke_fill=(255, 226, 170, 140),
        shadow=((0, 2.5), (52, 12, 12, 220)))
# 底部金色横线 + 钻石
lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
y = 377 - oy
for i in range(40):
    t0 = i / 40.0; t1 = (i + 1) / 40.0
    xa = (220 + (434 - 220) * t0 - ox) * S; xb = (220 + (434 - 220) * t1 - ox) * S
    al = int(40 + 185 * (math.sin(t0 * math.pi) ** 0.7))
    d.line([(xa, y * S), (xb, y * S)], fill=(244, 200, 154, al), width=int(1.6 * S))
cv.alpha_composite(lay)
radial_glow(cv, 458 - ox, y, 16, 10, (255, 170, 110), 70)
diamond(cv, 458 - ox, y, 4.6, (248, 218, 178, 255), outline=(255, 244, 222, 230), lw=1.0)
save(cv, "pset_title_v10")

# ================= 3. 关闭按钮 72x72 =================
cv = canvas(72, 72)
radial_glow(cv, 36, 36, 33, 33, (255, 54, 62), 70)
comp_panel(cv, (10, 10, 62, 62), 26,
           [(0, (44, 30, 25, 250)), (0.5, (30, 18, 16, 250)), (1, (16, 10, 10, 252))],
           border_stops=[(0, (255, 222, 180)), (0.45, (224, 128, 96)), (0.82, (190, 44, 48)), (1, (255, 70, 78))],
           bw=1.8, top_hi=False, shadow=False)
lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
x = 36
d.line([((x - 8) * S, (x - 8) * S), ((x + 8) * S, (x + 8) * S)], fill=(255, 240, 220, 255), width=int(2.9 * S))
d.line([((x + 8) * S, (x - 8) * S), ((x - 8) * S, (x + 8) * S)], fill=(255, 240, 220, 255), width=int(2.9 * S))
for px, py in [(x - 8, x - 8), (x + 8, x + 8), (x + 8, x - 8), (x - 8, x + 8)]:
    d.ellipse(((px - 1.5) * S, (py - 1.5) * S, (px + 1.5) * S, (py + 1.5) * S), fill=(255, 240, 220, 255))
cv.alpha_composite(lay.filter(ImageFilter.GaussianBlur(0.3 * S)))
save(cv, "pset_close_v10")

# ================= 4. 小图标矢量 =================
def ic_spade(d, cx, cy, s, fill):
    # s 为整体高度一半
    pts = [(cx, cy - s * 0.95),
           (cx + s * 0.18, cy - s * 0.62), (cx + s * 0.62, cy - s * 0.18), (cx + s * 0.82, cy + s * 0.22),
           (cx + s * 0.66, cy + s * 0.55), (cx + s * 0.34, cy + s * 0.6), (cx + s * 0.14, cy + s * 0.45),
           (cx + s * 0.2, cy + s * 0.8), (cx - s * 0.2, cy + s * 0.8),
           (cx - s * 0.14, cy + s * 0.45), (cx - s * 0.34, cy + s * 0.6), (cx - s * 0.66, cy + s * 0.55),
           (cx - s * 0.82, cy + s * 0.22), (cx - s * 0.62, cy - s * 0.18), (cx - s * 0.18, cy - s * 0.62)]
    d.polygon([(p[0] * S, p[1] * S) for p in pts], fill=fill)


def ic_cards(d, cx, cy, s, fill, fill2):
    # 两张叠放的牌
    pts1 = [(cx - s * 0.85, cy - s * 0.62), (cx + s * 0.05, cy - s * 0.9), (cx + s * 0.55, cy + s * 0.55),
            (cx - s * 0.38, cy + s * 0.86)]
    d.polygon([(p[0] * S, p[1] * S) for p in pts1], fill=fill2)
    pts2 = [(cx - s * 0.15, cy - s * 0.82), (cx + s * 0.82, cy - s * 0.35), (cx + s * 0.32, cy + s * 0.92),
            (cx - s * 0.58, cy + s * 0.42)]
    d.polygon([(p[0] * S, p[1] * S) for p in pts2], fill=fill)


cv = canvas(590, 56)
ox, oy = 80, 0  # 节点覆盖 screen x=80..670，y 中心=28
# 桌面标题图标 + 文字 + 星
lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
ic_spade(d, 106 - ox, 28, 16, (243, 220, 180, 255))
ic_spade(d, 106 - ox + 0.5, 28 - 0.6, 13.5, (255, 244, 220, 255))
cv.alpha_composite(lay.filter(ImageFilter.GaussianBlur(0.25 * S)))
text_on(cv, (141 - ox, 28), "选择桌面", 28, anchor="lm",
        grad=[(0, (255, 246, 224)), (0.55, (246, 220, 176)), (1, (204, 158, 102))],
        stroke=0.6, stroke_fill=(255, 232, 190, 90), shadow=((0, 1.8), (30, 8, 8, 200)))
star4(cv, 653.5 - ox, 28, 7.0, (255, 232, 190), core=(255, 250, 236), alpha=245, thick=0.22)
save(cv, "pset_hdr_table_v10")

cv = canvas(590, 56)
lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
ic_cards(d, 106 - ox, 28, 15, (255, 238, 204, 255), (214, 178, 128, 255))
cv.alpha_composite(lay.filter(ImageFilter.GaussianBlur(0.25 * S)))
text_on(cv, (141 - ox, 28), "选择牌背", 28, anchor="lm",
        grad=[(0, (255, 246, 224)), (0.55, (246, 220, 176)), (1, (204, 158, 102))],
        stroke=0.6, stroke_fill=(255, 232, 190, 90), shadow=((0, 1.8), (30, 8, 8, 200)))
star4(cv, 653.5 - ox, 28, 7.0, (255, 232, 190), core=(255, 250, 236), alpha=245, thick=0.22)
save(cv, "pset_hdr_back_v10")

# ================= 5. 五个桌面 90x156 =================
def make_table(name, stops, glow_col, spade_col, glow_alpha=180):
    cv = canvas(90, 156)
    # 外发光
    radial_glow(cv, 45, 78, 48, 84, glow_col, int(glow_alpha * 0.55))
    # 胶囊外框（深金属）
    outer = (2, 2, 88, 154)
    comp_panel(cv, outer, 43,
               [(0, (62, 50, 40, 255)), (0.25, (30, 24, 20, 255)), (0.75, (24, 18, 16, 255)), (1, (58, 44, 32, 255))],
               border_stops=[(0, (206, 178, 132)), (0.5, (92, 68, 46)), (1, (196, 160, 104))],
               bw=1.4, top_hi=False, shadow=False)
    # 金色上下包头
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    for bx0, by0, bx1, by1 in [(20, 2, 70, 10), (20, 146, 70, 154)]:
        d.rounded_rectangle((bx0 * S, by0 * S, bx1 * S, by1 * S), int(4 * S), fill=(224, 178, 108, 255))
        d.rounded_rectangle(((bx0 + 4) * S, (by0 + 2) * S, (bx1 - 4) * S, (by0 + 5) * S), int(1.5 * S), fill=(255, 240, 206, 255))
    # 左右金色卡扣
    for yy in (45, 103):
        for xx in (2, 84):
            d.rounded_rectangle((xx * S, yy * S, (xx + 4) * S, (yy + 8) * S), int(1.5 * S), fill=(228, 186, 118, 255))
    cv.alpha_composite(lay)
    # 内场
    inner = (8, 8, 82, 148)
    comp_panel(cv, inner, 37, stops, border_stops=[(0, (255, 255, 255, 70)), (0.5, (0, 0, 0, 120)), (1, (0, 0, 0, 160))],
               bw=1.6, top_hi=False, shadow=False,
               inner_glow=[(45, 78, 30, 56, glow_col, 150), (45, 16, 30, 30, (255, 255, 255), 34), (45, 140, 36, 28, (0, 0, 0), 110)])
    # 黑桃
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    ic_spade(d, 45, 76, 16, spade_col + (235,))
    cv.alpha_composite(lay.filter(ImageFilter.GaussianBlur(0.35 * S)))
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    ic_spade(d, 45, 77, 15, spade_col + (255,))
    ic_spade(d, 44.4, 76, 9, (255, 255, 255, 80))
    cv.alpha_composite(lay)
    save(cv, name)

make_table("pset_table_red_v10", [(0, (72, 5, 12)), (0.35, (150, 14, 26)), (0.55, (182, 22, 34)), (0.8, (104, 9, 18)), (1, (50, 4, 10))], (255, 42, 54), (255, 60, 76), 80)
make_table("pset_table_blue_v10", [(0, (4, 12, 34)), (0.35, (10, 42, 104)), (0.55, (18, 76, 180)), (0.8, (10, 44, 108)), (1, (4, 14, 40))], (30, 100, 255), (62, 136, 255), 20)
make_table("pset_table_green_v10", [(0, (4, 22, 16)), (0.35, (8, 58, 40)), (0.55, (14, 112, 76)), (0.8, (8, 62, 42)), (1, (4, 24, 18))], (20, 180, 120), (52, 228, 156), 20)
make_table("pset_table_cyan_v10", [(0, (4, 20, 28)), (0.35, (8, 56, 80)), (0.55, (12, 106, 138)), (0.8, (8, 58, 82)), (1, (4, 22, 32))], (20, 180, 220), (52, 218, 244), 20)
make_table("pset_table_purple_v10", [(0, (22, 6, 26)), (0.35, (48, 14, 58)), (0.55, (100, 24, 108)), (0.8, (50, 15, 60)), (1, (22, 8, 26))], (170, 50, 190), (230, 96, 240), 20)

# 桌面选中叠层 110x176
cv = canvas(110, 176)
# 发光外框 + 金环（围绕 86x152 内场）
gl = Image.new("RGBA", cv.size, (0, 0, 0, 0)); gd = ImageDraw.Draw(gl)
gd.rounded_rectangle((14 * S, 14 * S, 96 * S, 162 * S), int(41 * S), outline=(255, 50, 56, 220), width=int(3.2 * S))
gl = gl.filter(ImageFilter.GaussianBlur(4.0 * S)); cv.alpha_composite(gl)
lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
d.rounded_rectangle((13 * S, 13 * S, 97 * S, 163 * S), int(42 * S), outline=(255, 226, 168, 250), width=int(1.8 * S))
d.rounded_rectangle((17 * S, 17 * S, 93 * S, 159 * S), int(38 * S), outline=(255, 64, 70, 180), width=int(1.6 * S))
cv.alpha_composite(lay)
# 勾选徽标
bx, by, br = 74, 150, 17
radial_glow(cv, bx, by, 26, 26, (255, 180, 100), 60)
comp_panel(cv, (bx - br, by - br, bx + br, by + br), br,
           [(0, (46, 34, 26, 255)), (0.5, (24, 16, 14, 255)), (1, (14, 9, 9, 255))],
           border_stops=[(0, (255, 244, 214)), (0.5, (240, 196, 128)), (1, (160, 98, 48))],
           bw=2.2, top_hi=False, shadow=False)
lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
d.line([((bx - 7) * S, (by + 0.5) * S), ((bx - 1.5) * S, (by + 6) * S), ((bx + 8) * S, (by - 5.5) * S)],
       fill=(255, 240, 214, 255), width=int(3.0 * S), joint="curve")
cv.alpha_composite(lay)
save(cv, "pset_table_sel_v10")

# ================= 6. 三张牌背 136x186 =================
def crown(d, cx, cy, w, h, fill):
    pts = [(cx - w / 2, cy + h / 2), (cx - w * 0.56, cy - h * 0.25), (cx - w * 0.27, cy + h * 0.08),
           (cx, cy - h * 0.55), (cx + w * 0.27, cy + h * 0.08), (cx + w * 0.56, cy - h * 0.25),
           (cx + w / 2, cy + h / 2)]
    d.polygon([(p[0] * S, p[1] * S) for p in pts], fill=fill)
    d.rectangle(((cx - w / 2) * S, (cy + h * 0.42) * S, (cx + w / 2) * S, (cy + h * 0.62) * S), fill=fill)
    for px, py, rr in [(cx - w * 0.56, cy - h * 0.32, w * 0.075), (cx, cy - h * 0.64, w * 0.085), (cx + w * 0.56, cy - h * 0.32, w * 0.075)]:
        d.ellipse(((px - rr) * S, (py - rr) * S, (px + rr) * S, (py + rr) * S), fill=fill)


def make_card(name, base_stops, frame_col, accent_col, lat_alpha=18):
    W, H = 136, 186
    cv = canvas(W, H)
    comp_panel(cv, (0, 0, W, H), 9, base_stops, border_stops=[(0, frame_col + (255,)), (0.5, tuple(int(c * 0.7) for c in frame_col) + (220,)), (1, frame_col + (255,))], bw=1.5, top_hi=False, shadow=False,
               inner_glow=[(68, 70, 70, 70, accent_col, 50), (68, 178, 90, 60, (0, 0, 0), 100)])
    m_rr = (0, 0, W, H, 9)
    # 菱格织纹
    def lat(d):
        for i in range(-8, 16):
            x = i * 14
            d.line([(x * S, 0), ((x + H) * S, H * S)], fill=(255, 232, 202, lat_alpha), width=max(1, int(0.8 * S)))
            d.line([((x + H) * S, 0), (x * S, H * S)], fill=(255, 232, 202, int(lat_alpha * 0.8)), width=max(1, int(0.8 * S)))
    clip_layer(cv, lat, m_rr)
    # 边框装饰
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    fc = (232, 198, 142, 230)
    d.rounded_rectangle((5.5 * S, 5.5 * S, (W - 5.5) * S, (H - 5.5) * S), int(5 * S), outline=fc, width=int(1.1 * S))
    d.rounded_rectangle((9 * S, 9 * S, (W - 9) * S, (H - 9) * S), int(3 * S), outline=(232, 198, 142, 110), width=int(0.8 * S))
    # 四角小卷草
    for sx, sy in [(1, 1), (-1, 1), (1, -1), (-1, -1)]:
        cx = 13 if sx == 1 else W - 13; cy = 13 if sy == 1 else H - 13
        d.arc(((cx - 6) * S, (cy - 6) * S, (cx + 6) * S, (cy + 6) * S), 0, 360, fill=(232, 198, 142, 150), width=int(0.9 * S))
        d.ellipse(((cx - 1.4) * S, (cy - 1.4) * S, (cx + 1.4) * S, (cy + 1.4) * S), fill=(255, 236, 190, 220))
    # 上下中央菱形
    for cy in (12, H - 12):
        d.polygon([(68 * S, (cy - 3) * S), (71 * S, cy * S), (68 * S, (cy + 3) * S), (65 * S, cy * S)], fill=(255, 230, 180, 230))
        d.line([((40) * S, cy * S), ((61) * S, cy * S)], fill=(232, 198, 142, 150), width=int(0.9 * S))
        d.line([((75) * S, cy * S), ((96) * S, cy * S)], fill=(232, 198, 142, 150), width=int(0.9 * S))
    cv.alpha_composite(lay)
    # 皇冠
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    crown(d, 68, 52, 24, 13, (248, 218, 160, 255))
    cv.alpha_composite(lay)
    # NG
    text_on(cv, (68, 88), "NG", 42, anchor="mm", font_path=FONT_BOLD,
            grad=[(0, (255, 250, 224)), (0.4, (250, 218, 156)), (0.75, (206, 152, 80)), (1, (152, 100, 44))],
            stroke=1.6, stroke_fill=(255, 232, 184, 150), shadow=((0, 2.6), (30, 8, 10, 200)))
    # POKER
    txt = "POKER"
    fs = 10.5
    f = ImageFont.truetype(FONT_BOLD, int(fs * S))
    total = sum(f.getlength(c) / S for c in txt) + 3.4 * (len(txt) - 1)
    x = 68 - total / 2
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    for ch in txt:
        d.text((x * S, 124 * S), ch, font=f, fill=(248, 222, 174, 255), anchor="lm")
        x += f.getlength(ch) / S + 3.4
    d.line([(34 * S, 124 * S), (45 * S, 124 * S)], fill=(232, 198, 142, 200), width=int(1.0 * S))
    d.line([(91 * S, 124 * S), (102 * S, 124 * S)], fill=(232, 198, 142, 200), width=int(1.0 * S))
    cv.alpha_composite(lay)
    diamond(cv, 68, 145, 4.2, (246, 214, 160, 255), outline=(255, 244, 220, 230), lw=0.8)
    save(cv, name)

make_card("pset_card_red_v10", [(0, (108, 12, 26)), (0.45, (156, 24, 44)), (1, (76, 8, 18))], (226, 180, 126), (255, 70, 80), 20)
make_card("pset_card_blue_v10", [(0, (12, 44, 104)), (0.45, (24, 78, 160)), (1, (8, 28, 70))], (214, 186, 132), (80, 150, 255), 18)
make_card("pset_card_green_v10", [(0, (8, 72, 52)), (0.45, (14, 106, 74)), (1, (6, 46, 34))], (218, 190, 130), (60, 220, 150), 18)

# 牌背选中叠层 148x200
cv = canvas(148, 200)
gl = Image.new("RGBA", cv.size, (0, 0, 0, 0)); gd = ImageDraw.Draw(gl)
gd.rounded_rectangle((6 * S, 6 * S, 142 * S, 194 * S), int(10 * S), outline=(255, 220, 140, 230), width=int(3.0 * S))
gl = gl.filter(ImageFilter.GaussianBlur(3.6 * S)); cv.alpha_composite(gl)
lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
d.rounded_rectangle((6.5 * S, 6.5 * S, 141.5 * S, 193.5 * S), int(10 * S), outline=(255, 238, 190, 250), width=int(1.8 * S))
cv.alpha_composite(lay)
bx, by, br = 126, 180, 16
radial_glow(cv, bx, by, 24, 24, (255, 180, 100), 60)
comp_panel(cv, (bx - br, by - br, bx + br, by + br), br,
           [(0, (46, 34, 24, 255)), (0.5, (24, 16, 12, 255)), (1, (12, 8, 8, 255))],
           border_stops=[(0, (255, 244, 214)), (0.5, (240, 196, 128)), (1, (160, 98, 48))],
           bw=2.2, top_hi=False, shadow=False)
lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
d.line([((bx - 6.5) * S, (by + 0.5) * S), ((bx - 1.5) * S, (by + 5.5) * S), ((bx + 7.5) * S, (by - 5) * S)],
       fill=(255, 244, 224, 255), width=int(2.8 * S), joint="curve")
cv.alpha_composite(lay)
save(cv, "pset_card_sel_v10")

# ================= 7. 控制区整图（含图标文字）612x274 =================
W, H = 612, 274
cv = canvas(W, H)
comp_panel(cv, (2, 2, W - 2, H - 2), 20,
           [(0, (27, 20, 18, 255)), (0.45, (19, 14, 13, 255)), (1, (11, 9, 9, 255))],
           border_stops=[(0, (246, 214, 184, 120)), (0.35, (120, 74, 62, 100)), (0.75, (130, 46, 50, 130)), (1, (238, 54, 62, 220))],
           bw=1.3, top_hi=False, shadow=False,
           inner_glow=[(W / 2, H - 4, 260, 46, (190, 30, 40), 65), (W / 2, 2, 240, 34, (150, 110, 86), 26)])
# 顶边高光与底边红光
lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
d.line([(40 * S, 3.2 * S), ((W - 40) * S, 3.2 * S)], fill=(255, 232, 206, 46), width=int(1.2 * S))
cv.alpha_composite(lay)
gl = Image.new("RGBA", cv.size, (0, 0, 0, 0)); gd = ImageDraw.Draw(gl)
gd.line([(60 * S, (H - 3) * S), ((W - 60) * S, (H - 3) * S)], fill=(255, 52, 62, 200), width=int(1.8 * S))
cv.alpha_composite(gl.filter(ImageFilter.GaussianBlur(3.0 * S)))

# 分隔线
lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
for yy in (77, 157):
    for i in range(40):
        t0 = i / 40.0; t1 = (i + 1) / 40.0
        xa = (90 + 480 * t0) * S; xb = (90 + 480 * t1) * S
        al = int(30 * math.sin(t0 * math.pi) ** 0.6)
        d.line([(xa, yy * S), (xb, yy * S)], fill=(255, 210, 186, al), width=int(1.0 * S))
cv.alpha_composite(lay)


def draw_icon_hi(kind, size=48):
    """4x 超采样绘制图标，返回 size*size 逻辑像素图。"""
    Z = 4
    im = Image.new("RGBA", (size * Z * 2, size * Z * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = size  # center in hi px ; unit = 1 logical = 2*Z? use scale k= size*Z*2/48
    k = size * Z * 2 / 48.0
    cx = cy = size * Z

    def P(x, y):
        return (cx + x * k, cy + y * k)

    def poly(pts, fill):
        d.polygon([P(*p) for p in pts], fill=fill)

    gold = (246, 224, 184, 255); gold2 = (212, 166, 108, 255); dark = (128, 88, 48, 255)
    if kind == "speaker":
        # 喇叭主体
        poly([(-15, -6), (-8, -6), (2, -15), (5, -13), (5, 13), (2, 15), (-8, 6), (-15, 6)], gold2)
        poly([(-14, -5), (-8, -5), (1, -13), (3.5, -10), (3.5, 10), (1, 13), (-8, 5), (-14, 5)], gold)
        d.rounded_rectangle(P(-17, -8) + P(-9, 8), radius=int(2 * k), fill=gold)
        for rr, w in [(10, 2.6), (17, 2.2)]:
            d.arc(P(-2 - rr, -rr) + P(-2 + rr, rr), -52, 52, fill=(246, 220, 178, 255), width=int(w * k))
        d.arc(P(2, -7) + P(16, 7), -55, 55, fill=(200, 150, 94, 180), width=int(1.5 * k))
    elif kind == "mic":
        d.rounded_rectangle(P(-8, -21) + P(8, 5), radius=int(8 * k), fill=gold)
        d.rounded_rectangle(P(-5, -18) + P(1, 1), radius=int(3 * k), fill=(255, 246, 224, 230))
        d.arc(P(-14, -13) + P(14, 13), 0, 180, fill=gold2, width=int(3 * k))
        d.line([P(0, 12), P(0, 19)], fill=gold2, width=int(3 * k))
        d.rounded_rectangle(P(-9, 18) + P(9, 22), radius=int(2 * k), fill=gold2)
    elif kind == "spot":
        # 聚光灯头 + 光束
        d.polygon([P(4, 2), P(22, 8), P(20, 22), P(-1, 12)], fill=(230, 196, 142, 130))
        d.polygon([P(5, 3), P(21, 9), P(19, 20), P(1, 12)], fill=(250, 226, 186, 160))
        d.rounded_rectangle(P(-16, -16) + P(6, 8), radius=int(6 * k), fill=gold)
        d.rounded_rectangle(P(-13, -13) + P(1, 3), radius=int(4 * k), fill=(255, 244, 220, 190))
        d.rounded_rectangle(P(-19, 3) + P(8, 9), radius=int(2 * k), fill=gold2)
        d.line([P(-11, 9), P(-6, 20)], fill=gold2, width=int(3 * k))
        d.arc(P(-15, 13) + P(6, 26), 180, 350, fill=gold2, width=int(2.4 * k))
    return im.resize((size * 2, size * 2), Image.LANCZOS)


for kind, xy in [("speaker", (45, 41)), ("mic", (45, 116)), ("spot", (45, 198))]:
    ic = draw_icon_hi(kind, 46)
    cv.alpha_composite(ic, (int((xy[0] - 23) * S), int((xy[1] - 23) * S)))
# 文字
text_on(cv, (110, 41), "游戏音效", 27, anchor="lm",
        grad=[(0, (255, 246, 224)), (0.55, (244, 216, 172)), (1, (200, 152, 96))],
        shadow=((0, 1.8), (26, 8, 8, 200)))
text_on(cv, (110, 116), "语音聊天", 27, anchor="lm",
        grad=[(0, (255, 246, 224)), (0.55, (244, 216, 172)), (1, (200, 152, 96))],
        shadow=((0, 1.8), (26, 8, 8, 200)))
text_on(cv, (110, 190), "下注聚光灯", 27, anchor="lm",
        grad=[(0, (255, 246, 224)), (0.55, (244, 216, 172)), (1, (200, 152, 96))],
        shadow=((0, 1.8), (26, 8, 8, 200)))
text_on(cv, (110, 226), "聚焦当前操作位置", 20.5, anchor="lm", fill=(214, 184, 156, 235),
        shadow=((0, 1.4), (24, 8, 8, 180)))
save(cv, "pset_ctrl_v10")

# ================= 8. 开关 on/off 88x42 =================
def make_toggle(name, on):
    W, H = 88, 42
    cv = canvas(W, H)
    tr = (3, 4, 85, 38)
    if on:
        radial_glow(cv, 44, 21, 44, 21, (255, 50, 60), 46)
        comp_panel(cv, tr, 17,
                   [(0, (168, 34, 42, 255)), (0.35, (116, 22, 30, 255)), (1, (72, 12, 20, 255))],
                   border_stops=[(0, (255, 190, 168, 210)), (0.5, (226, 76, 78, 200)), (1, (136, 28, 34, 230))],
                   bw=1.3, top_hi=False, shadow=False,
                   inner_glow=[(44, 31, 40, 15, (255, 70, 70), 120)])
    else:
        comp_panel(cv, tr, 17,
                   [(0, (40, 24, 24, 255)), (0.5, (24, 14, 15, 255)), (1, (14, 9, 10, 255))],
                   border_stops=[(0, (190, 142, 110, 150)), (1, (90, 40, 40, 180))],
                   bw=1.2, top_hi=False, shadow=False)
    # 高光
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.line([(20 * S, 7.5 * S), (68 * S, 7.5 * S)], fill=(255, 200, 180, 70) if on else (255, 210, 190, 30), width=int(1.1 * S))
    cv.alpha_composite(lay)
    # 圆形旋钮
    kx = 67 if on else 21
    ky = 21
    kr = 15.2
    # 阴影
    sh = Image.new("RGBA", cv.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse(((kx - kr) * S, (ky - kr + 2) * S, (kx + kr) * S, (ky + kr + 2) * S), fill=(0, 0, 0, 150))
    cv.alpha_composite(sh.filter(ImageFilter.GaussianBlur(2.2 * S)))
    # 球体径向渐变
    Wp, Hp = cv.size
    yy, xx = np.mgrid[0:Hp, 0:Wp]
    cx, cy = kx * S - 4, ky * S - 5
    dd = np.sqrt((xx - kx * S) ** 2 + (yy - ky * S) ** 2) / (kr * S)
    hi = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / (kr * 1.7 * S)
    arr = np.zeros((Hp, Wp, 4), dtype=np.float32)
    t = np.clip(0.35 + 0.65 * (1 - hi), 0, 1)
    base = np.array([206, 184, 156], dtype=np.float32)
    topc = np.array([255, 250, 236], dtype=np.float32)
    col = base[None, None, :] * (1 - t[..., None]) + topc[None, None, :] * t[..., None]
    arr[..., 0:3] = col[..., 0:3]
    arr[..., 3] = np.clip((1.0 - dd) * kr * S * 1.2, 0, 1) * 255
    cv.alpha_composite(Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA"))
    # 外圈细边
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.ellipse(((kx - kr) * S, (ky - kr) * S, (kx + kr) * S, (ky + kr) * S), outline=(255, 246, 224, 210), width=int(1.2 * S))
    d.arc(((kx - kr + 3) * S, (ky - kr + 3) * S, (kx + kr - 3) * S, (ky + kr - 3) * S), 190, 250, fill=(255, 255, 255, 180), width=int(1.0 * S))
    cv.alpha_composite(lay)
    save(cv, name)

make_toggle("pset_toggle_off_v10", False)
make_toggle("pset_toggle_on_v10", True)

json.dump(IDS, open(IDS_PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("total", len(IDS))
