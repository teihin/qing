# -*- coding: utf-8 -*-
"""V18 牌局结算：按效果图拆切/重绘 1x 切图（不整图当底图，保持原始效果）。"""
import os, json, uuid
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = "/Volumes/SSD/qing"
SRC = os.path.join(ROOT, "design-previews/效果图V10-new/_source/58-牌局结算-V18")
OUT = os.path.join(ROOT, "assets/V10/58-牌局结算-V18")
PREV = os.path.join(ROOT, "design-previews/效果图V10-new/58-牌局结算-V18")
os.makedirs(OUT, exist_ok=True); os.makedirs(PREV, exist_ok=True)
NS = uuid.UUID("6f1e8d1a-4a5b-4c7d-9e8f-20261220d018")
IDS = {"ids": {}}
FONT = os.path.join(ROOT, "assets/font/PingFF.ttf")


def uid(name, kind):
    return str(uuid.uuid5(NS, "v10-settle-v18/%s/%s" % (kind, name)))


def save_asset(name, img, border=(0, 0, 0, 0)):
    t, b, l, r = border
    img.save(os.path.join(OUT, name + ".png"))
    w, h = img.size
    info = {"uuid": uid(name, "tex"), "sf": uid(name, "sf"), "w": w, "h": h, "border": [t, b, l, r]}
    IDS["ids"][name] = info
    meta = {"ver": "2.3.7", "uuid": info["uuid"], "importer": "texture", "type": "sprite",
            "wrapMode": "clamp", "filterMode": "bilinear", "premultiplyAlpha": False,
            "genMipmaps": False, "packable": False, "width": w, "height": h, "platformSettings": {},
            "subMetas": {name: {"ver": "1.0.6", "uuid": info["sf"], "importer": "sprite-frame",
                                "rawTextureUuid": info["uuid"], "trimType": "none", "trimThreshold": 1,
                                "rotated": False, "offsetX": 0, "offsetY": 0, "trimX": 0, "trimY": 0,
                                "width": w, "height": h, "rawWidth": w, "rawHeight": h,
                                "borderTop": t, "borderBottom": b, "borderLeft": l, "borderRight": r,
                                "subMetas": {}}}}
    json.dump(meta, open(os.path.join(OUT, name + ".png.meta"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def rrect_depth(W, H, rect, r):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    cx = (rect[0] + rect[2]) / 2.0; cy = (rect[1] + rect[3]) / 2.0
    hw = (rect[2] - rect[0]) / 2.0; hh = (rect[3] - rect[1]) / 2.0
    qx = np.abs(xx - cx) - (hw - r); qy = np.abs(yy - cy) - (hh - r)
    sdf = np.sqrt(np.maximum(qx, 0) ** 2 + np.maximum(qy, 0) ** 2) + np.minimum(np.maximum(qx, qy), 0) - r
    return -sdf, xx, yy


def rgba(rgb, a):
    return Image.fromarray(np.dstack([np.clip(rgb, 0, 255), np.clip(a * 255, 0, 255)]).astype(np.uint8), "RGBA")


REF = Image.open(os.path.join(SRC, "ref_settle.jpg")).convert("RGB").resize((750, 1624), Image.LANCZOS)
RA = np.asarray(REF).astype(np.float32)

# ================= 1. 背景 750x1624（上方纯黑微渐变 + 底部无 UI 区域直接用效果图真实像素） =================
W, H = 750, 1624
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
ty = yy / H
bg = np.zeros((H, W, 3), np.float32)
CUT = 1458
for c, (v0, v1) in enumerate([(5.0, 9.0), (5.0, 9.0), (5.2, 9.2)]):
    t = np.clip(yy / float(CUT), 0, 1)
    bg[:, :, c] = v0 + (v1 - v0) * t
# 底部无 UI 区域（y>=1458）：包含细灰弧与红色弧光，直接取效果图像素保持 1:1
strip = RA[CUT:H, 0:W, :].copy()
fade = 10
for k in range(fade):
    y = CUT - fade + k
    w = k / float(fade)
    bg[y] = bg[y] * (1 - w) + strip[0] * w
bg[CUT:H] = strip
save_asset("settle_v18_bg", Image.fromarray(np.clip(bg, 0, 255).astype(np.uint8), "RGB").convert("RGBA"))

# ================= 2. 顶部标题 750x100（取效果图透明金字 + 红色下划线，位置 y_top=7..107） =================
tx0, ty0, tx1, ty1 = 0, 7, 750, 107
crop = RA[ty0:ty1, tx0:tx1, :].copy()
lum = crop.max(2)
al = np.zeros_like(lum)
# 仅保留标题文字与红线区域（避开返回圆钮）
sub = np.zeros_like(lum, dtype=bool)
sub[0:100, 100:310] = True
key = sstep(16, 78, lum) * sub
al = np.maximum(al, key)
# 红色下划线保留其红色光晕（高于背景的红色分量）
redkey = sstep(10, 60, crop[:, :, 0] - 2.0) * sub * (crop[:, :, 0] - crop[:, :, 1] > 12)
al = np.maximum(al, redkey)
rgb = crop.copy()
# 避免把极暗背景带进来：用 alpha 截断并提亮边缘
al = np.clip(al, 0, 1)
# 轻微补偿暗底混色
lift = np.where(al > 0.02, 1.0 + 0.10 * (1 - al), 1.0)
rgb = np.clip(rgb * lift[..., None], 0, 255)
title = rgba(rgb, al)
save_asset("settle_v18_title", title)


# ================= 通用：圆角按钮提取（暗底上） =================
def rounded_extract(crop_box, rect_local, r, glow_r=0.0, glow_gain=0.5):
    """在 crop 内把圆角矩形内部视为不透明，外圈光晕用 luma 键控提取。"""
    x0, y0, x1, y1 = crop_box
    arr = RA[y0:y1, x0:x1, :].copy()
    h, w = arr.shape[:2]
    dep, _, _ = rrect_depth(w, h, rect_local, r)
    inside = sstep(-0.8, 0.8, dep)
    lum = arr.max(2)
    # 外圈：亮于暗底的辉光
    if glow_r > 0:
        dep2, _, _ = rrect_depth(w, h, (rect_local[0] - glow_r, rect_local[1] - glow_r,
                                        rect_local[2] + glow_r, rect_local[3] + glow_r), r + glow_r)
        region = sstep(0, 1, dep2)
    else:
        region = 0.0
    out_al = np.clip((lum - 6.0) / 60.0, 0, 1) * glow_gain * region
    al = np.maximum(inside, out_al)
    rgb = arr.copy()
    return rgba(rgb, al)


# ================= 3. 返回圆钮 72x72（程序化） =================
SS = 4; CW = CH = 72; ww = CW * SS; hh = CH * SS
dep, cxx, cyy = rrect_depth(ww, hh, (5.0 * SS, 5.0 * SS, 67.0 * SS, 67.0 * SS), 31.0 * SS)
al = sstep(0, 1.2 * SS, dep)
rr = np.sqrt((cxx - 36 * SS) ** 2 + (cyy - 36 * SS) ** 2) / (31.0 * SS)
fill = np.zeros((hh, ww, 3), np.float32)
rad = np.clip(rr, 0, 1)
for c, (c0, c1) in enumerate([(26, 12), (26, 12), (29, 14)]):
    fill[:, :, c] = c0 + (c1 - c0) * rad
# 顶部玻璃高光
hl = np.exp(-(((cxx - 36 * SS) / (22 * SS)) ** 2 + ((cyy - 20 * SS) / (11 * SS)) ** 2))
fill += hl[..., None] * np.array([28, 28, 34], np.float32)
rim = 1 - sstep(1.0 * SS, 2.7 * SS, dep)
# 银白边，上方更亮
rimc = np.zeros((hh, ww, 3), np.float32)
ylight = np.clip((cyy - 5 * SS) / (66 * SS), 0, 1)
b_ = 1 - 0.55 * ylight
for c in range(3):
    rimc[:, :, c] = (250 - c * 8) * (b_ + 0.25 * np.exp(-(((cxx - 36 * SS) / (20 * SS)) ** 2 + ((cyy - 8 * SS) / (3.0 * SS)) ** 2)))
rimc = np.clip(rimc, 0, 255)
fill = fill * (1 - rim[..., None]) + rimc * rim[..., None]
# 内圈暗描边
inner = 1 - sstep(0.8 * SS, 1.8 * SS, dep + 2.2 * SS)
fill *= (1 - 0.35 * inner[..., None])
img = rgba(fill, al).resize((CW, CH), Image.LANCZOS)
d = 4  # supersample factor for chevron
chw = 72 * d
ch = Image.new("RGBA", (chw, chw), (0, 0, 0, 0))
cd = ImageDraw.Draw(ch)
pts = [(43.5 * d, 24.0 * d), (30.0 * d, 36.0 * d), (43.5 * d, 48.0 * d)]
cd.line(pts, fill=(255, 255, 255, 255), width=int(4.2 * d), joint="curve")
for p in pts[:1] + pts[1:]:
    pass
ch = ch.resize((72, 72), Image.LANCZOS)
# 柔光边
glow = Image.new("RGBA", (72, 72), (255, 255, 255, 0))
glow.alpha_composite(ch)
glow = glow.filter(ImageFilter.GaussianBlur(1.2))
ga = np.asarray(glow).astype(np.float32); ga[..., 3] *= 0.35
ch = Image.alpha_composite(Image.fromarray(ga.astype(np.uint8), "RGBA"), ch)
img.alpha_composite(ch)
save_asset("settle_v18_back", img)

# ================= 4. 牌局回顾按钮 200x70（原图圆角玻璃胶囊，原位切出） =================
rx0, ry0, rx1, ry1 = 530, 22, 734, 96
arr_r = RA[ry0:ry1, rx0:rx1, :].copy()
al_r = np.clip((arr_r.max(2) - 7.0) / 22.0, 0, 1)
save_asset("settle_v18_review", rgba(arr_r, al_r))

# ================= 5. 三枚排行头像环（透明环 + 圆洞与称号区挖空） =================
def ring_extract(name, cx, cy, half, inner_r, cut_rect, y_limit, outer_r):
    """cx,cy 参考图 750 坐标头像中心；half=半边长；cut_rect=(x0,y0,x1,y1) 称号覆盖区（参考图坐标）。"""
    x0 = int(round(cx - half)); y0 = int(round(cy - half))
    w = h = int(round(half * 2))
    arr = RA[y0:y0 + h, x0:x0 + w, :].copy()
    lum = arr.max(2)
    al = sstep(8, 38, lum)
    yy2, xx2 = np.mgrid[0:h, 0:w].astype(np.float32)
    rr = np.sqrt((xx2 - (cx - x0)) ** 2 + (yy2 - (cy - y0)) ** 2)
    hole = 1 - sstep(inner_r - 0.6, inner_r + 1.0, rr)
    al *= (1 - hole)
    # 挖掉称号胶囊内部（称号另做独立切图叠在上面）
    dep, _, _ = rrect_depth(w, h, (cut_rect[0] - x0 + 3, cut_rect[1] - y0 + 3,
                                    cut_rect[2] - x0 - 3, cut_rect[3] - y0 - 3), 18)
    al *= (1 - sstep(-0.5, 1.0, dep))
    # 只保留环形带内的内容：限制最大半径，并裁掉环下方的称号名/顶部虚线并入物
    al *= (1 - sstep(outer_r - 1.0, outer_r + 1.0, rr))
    gy = np.arange(h)[:, None] + y0
    al *= (gy <= y_limit).astype(np.float32)
    save_asset(name, rgba(arr, al))


# 头像中心：左 (136,238)、中 (375,237)、右 (617,238)；环半径约 106 / 148
ring_extract("settle_v18_ring_th", 136, 238, 112, 77.0, (84, 291, 193, 327), 329, 110)
ring_extract("settle_v18_ring_mvp", 375, 237, 150, 100.0, (308, 297, 443, 340), 345, 148)
# MVP 环内缘左上有参考图原本的暗色背景带（半透明深棕），套真实头像时会显成一圈黑缝；清成透明，头像放大到 220 垫到环下
_p = os.path.join(OUT, "settle_v18_ring_mvp.png")
_a = np.asarray(Image.open(_p).convert("RGBA")).astype(np.float32)
_yy, _xx = np.mgrid[0:300, 0:300].astype(np.float32)
_rr = np.sqrt((_xx - 150) ** 2 + (_yy - 150) ** 2)
_mx = _a[..., :3].max(2)
_gap = (1 - sstep(112.0, 115.0, _rr)) * (1 - sstep(38, 58, _mx))
_a[..., 3] *= (1 - _gap)
save_asset("settle_v18_ring_mvp", Image.fromarray(np.clip(_a, 0, 255).astype(np.uint8), "RGBA"))
ring_extract("settle_v18_ring_dy", 617, 238, 112, 77.0, (563, 291, 673, 327), 329, 110)

# ================= 6. 三个称号胶囊（原图圆角外形内原样切出） =================
def plate_extract(name, box, r):
    x0, y0, x1, y1 = box
    arr = RA[y0:y1, x0:x1, :].copy()
    h, w = arr.shape[:2]
    dep, _, _ = rrect_depth(w, h, (0.6, 0.6, w - 0.6, h - 0.6), r)
    al = sstep(-0.6, 0.8, dep)
    save_asset(name, rgba(arr, al))


plate_extract("settle_v18_plate_th", (82, 289, 195, 330), 18)
plate_extract("settle_v18_plate_mvp", (306, 294, 445, 343), 22)
plate_extract("settle_v18_plate_dy", (561, 288, 675, 330), 18)


# ================= 7. 信息条 706x58（程序化玻璃胶囊） =================
def make_pill_bar(name, Wc, Hc, r, fills, rim_top=245, rim_mid=150, rim_bot=175, inner_glow=0.0, ss=4):
    w = Wc * ss; h = Hc * ss
    dep, X, Y = rrect_depth(w, h, (0.6 * ss, 0.6 * ss, (Wc - 0.6) * ss, (Hc - 0.6) * ss), r * ss)
    a = sstep(0, 1.0 * ss, dep)
    t = np.clip((Y - 0.6 * ss) / ((Hc - 1.2) * ss), 0, 1)
    rgb = np.zeros((h, w, 3), np.float32)
    for c, (c0, c1) in enumerate(fills):
        rgb[:, :, c] = c0 + (c1 - c0) * t
    if inner_glow > 0:
        g = np.exp(-(((t - 0.02) / 0.16) ** 2)) * inner_glow
        rgb += g[..., None] * np.array([26, 26, 30], np.float32)
    # 玻璃横向暗角：中间略亮
    hx = np.clip(np.abs(X / w - 0.5) * 2, 0, 1)
    rgb *= (1 - 0.18 * hx[..., None] ** 2)
    # 描边：顶部亮，侧面中，底部中亮
    rim = 1 - sstep(1.4 * ss, 2.6 * ss, dep)
    topw = 1 - sstep(0.0, 0.10, t)
    botw = sstep(0.86, 1.0, t)
    bx = np.exp(-((hx - 0.0) / 0.35) ** 2)
    base = rim_mid + 25 * np.exp(-((t - 0.22) / 0.18) ** 2) + 30 * np.exp(-((t - 0.82) / 0.12) ** 2)
    sidec = np.zeros((h, w, 3), np.float32)
    for c in range(3):
        sidec[:, :, c] = np.clip(base - c * 5, 0, 255)
    topc = np.array([rim_top, rim_top - 4, rim_top - 8], np.float32)
    botc = np.array([rim_bot, rim_bot - 2, rim_bot + 2], np.float32)
    rc = sidec * (1 - topw[..., None]) + topc * topw[..., None]
    rc = rc * (1 - botw[..., None]) + botc * botw[..., None]
    # 两端高光热点
    cxp = np.exp(-((np.abs(X / w - 0.5) - 0.44) / 0.05) ** 2) * np.exp(-((t - 0.12) / 0.18) ** 2)
    rc += cxp[..., None] * np.array([95, 98, 105], np.float32)
    rc = np.clip(rc, 0, 255)
    rgb = rgb * (1 - rim[..., None]) + rc * rim[..., None]
    out = rgba(rgb, a).resize((Wc, Hc), Image.LANCZOS)
    save_asset(name, out)


make_pill_bar("settle_v18_infobar", 706, 58, 28.5,
              [(18, 8), (18, 8), (21, 10)], rim_top=230, rim_mid=125, rim_bot=170, inner_glow=0.9)

# ================= 8. 表头条 706x70（玻璃条 + 金色选中胶囊「玩家信息」+ 两条竖分割线） =================
SS = 4; Wc, Hc = 706, 70
w = Wc * SS; h = Hc * SS
dep, X, Y = rrect_depth(w, h, (0.8 * SS, 1.0 * SS, (Wc - 0.8) * SS, (Hc - 1.0) * SS), 33.0 * SS)
a = sstep(0, 1.0 * SS, dep)
t = np.clip((Y - 1.0 * SS) / ((Hc - 2.0) * SS), 0, 1)
rgb = np.zeros((h, w, 3), np.float32)
for c, (c0, c1) in enumerate([(22, 8), (22, 8), (25, 10)]):
    rgb[:, :, c] = c0 + (c1 - c0) * t
hx = np.clip(np.abs(X / w - 0.5) * 2, 0, 1)
rgb *= (1 - 0.22 * hx[..., None] ** 2)
# 银色细边
rim = 1 - sstep(1.4 * SS, 2.6 * SS, dep)
topw = 1 - sstep(0.0, 0.12, t); botw = sstep(0.84, 1.0, t)
base = 135 + 35 * np.exp(-((t - 0.2) / 0.12) ** 2) + 40 * np.exp(-((t - 0.84) / 0.1) ** 2)
sidec = np.stack([base, base - 4, base + 0], axis=-1)
rc = sidec * (1 - topw[..., None]) + np.array([238, 236, 228], np.float32) * topw[..., None]
rc = rc * (1 - botw[..., None]) + np.array([205, 205, 210], np.float32) * botw[..., None]
rc = np.clip(rc, 0, 255)
rgb = rgb * (1 - rim[..., None]) + rc * rim[..., None]
hdr = rgba(rgb, a)

# 金色选中胶囊：参考图 x30..243,y455..515 -> 表头内局部 (7..220, 5..65)
gx0, gy0, gx1, gy1 = 7.0 * SS, 5.0 * SS, 221.0 * SS, 65.0 * SS
gdep, GX, GY = rrect_depth(w, h, (gx0, gy0, gx1, gy1), 29.0 * SS)
ga = sstep(-0.6 * SS, 0.8 * SS, gdep)
gt = np.clip((GY - gy0) / (gy1 - gy0), 0, 1)
gx = np.clip((GX - gx0) / (gx1 - gx0), 0, 1)
# 金色纵向渐变：上亮香槟 → 中金棕 → 下亮金
c_top = np.array([253, 248, 238], np.float32)
c_hi = np.array([240, 222, 180], np.float32)
c_mid = np.array([196, 148, 78], np.float32)
c_low = np.array([160, 114, 54], np.float32)
c_bot = np.array([232, 205, 150], np.float32)
grgb = np.zeros((h, w, 3), np.float32)
w1 = sstep(0.02, 0.26, gt); w2 = sstep(0.26, 0.62, gt); w3 = sstep(0.68, 0.88, gt); w4 = sstep(0.88, 0.99, gt)
for c in range(3):
    v = c_top[c] * (1 - w1) + c_hi[c] * w1
    v = v * (1 - w2) + c_mid[c] * w2
    v = v * (1 - w3) + c_low[c] * w3
    v = v * (1 - w4) + c_bot[c] * w4
    grgb[:, :, c] = v
# 横向高光：左中略亮，右端微暗
grgb *= (1.12 - 0.30 * gx)[..., None]
# 顶部内侧白高光带
hlt = np.exp(-(((gt - 0.085) / 0.075) ** 2)) * np.exp(-(((gx - 0.42) / 0.42) ** 2))
grgb += hlt[..., None] * np.array([60, 58, 50], np.float32)
# 明亮金边
grim = 1 - sstep(1.0 * SS, 2.6 * SS, gdep)
g_rimc = np.zeros((h, w, 3), np.float32)
g_rimc[:, :, 0] = 255 - 30 * gt
g_rimc[:, :, 1] = 244 - 70 * gt
g_rimc[:, :, 2] = 214 - 110 * gt
grgb = grgb * (1 - grim[..., None]) + g_rimc * grim[..., None]
# 胶囊底部外金光
glow = Image.new("RGBA", (w, h), (255, 190, 90, 0))
gd = ImageDraw.Draw(glow)
gd.rounded_rectangle((gx0, gy0, gx1, gy1), radius=29 * SS, outline=(255, 190, 90, 255), width=5 * SS)
glow = glow.filter(ImageFilter.GaussianBlur(6 * SS))
hdr.alpha_composite(glow)
hdr.alpha_composite(rgba(grgb, ga))
# 金色胶囊内阴影下沿（更立体）
shd = Image.new("RGBA", (w, h), (60, 34, 6, 0))
sd = ImageDraw.Draw(shd)
sd.rounded_rectangle((gx0 + 2 * SS, gy0 + 4 * SS, gx1 - 2 * SS, gy1 - 1 * SS), radius=28 * SS, outline=(70, 40, 8, 255), width=4 * SS)
shd = shd.filter(ImageFilter.GaussianBlur(2.2 * SS))
# 只保留胶囊内下沿阴影：用胶囊 mask 限制
sa = np.asarray(shd).astype(np.float32); sa[..., 3] *= np.clip(ga, 0, 1) * 0.45
hdr.alpha_composite(Image.fromarray(sa.astype(np.uint8), "RGBA"))
# 表头竖分割线（x=417,574 -> 表头局部 394,551；y 中心 17px 高）
for sep_x in (394, 551):
    for dx, alv in [(-1, 60), (0, 175), (1, 95)]:
        line = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ld = ImageDraw.Draw(line)
        ld.line((sep_x * SS + dx * SS, 17 * SS, sep_x * SS + dx * SS, 51 * SS), fill=(220, 214, 200, alv), width=SS)
        hdr.alpha_composite(line)
hdr = hdr.resize((Wc, Hc), Image.LANCZOS)
# 表头改为直接取效果图原位条带（玩家信息/带入/手数/输赢为静态列标题，文字一并烘焙，保证 1:1 一致）
_hw, _hh = 706, 70
_harr = RA[450:520, 22:728, :3].astype(np.float32).copy()
_hdep, _, _ = rrect_depth(_hw, _hh, (1.2, 4.2, _hw - 1.2, _hh - 4.2), 28.5)
_hal = sstep(-0.8, 0.8, _hdep)
hdr = rgba(_harr, _hal)
save_asset("settle_v18_header", hdr)

json.dump(IDS, open(os.path.join(SRC, "settle_ids_v18.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("part1 assets:", list(IDS["ids"].keys()))
# ================= 9. 战绩行卡 704x86（黑玻璃圆角卡） =================
SS = 4; Wc, Hc = 704, 86
w = Wc * SS; h = Hc * SS
dep, X, Y = rrect_depth(w, h, (0.8 * SS, 0.8 * SS, (Wc - 0.8) * SS, (Hc - 0.8) * SS), 21.0 * SS)
a = sstep(0, 1.0 * SS, dep)
t = np.clip((Y - 0.8 * SS) / ((Hc - 1.6) * SS), 0, 1)
rgb = np.zeros((h, w, 3), np.float32)
# 黑玻璃纵向渐变：顶部 #232221 → 中下 #0a0a0a
stops = [(0.0, (36, 35, 34)), (0.16, (27, 27, 26)), (0.42, (16, 16, 16)), (0.78, (9, 9, 9)), (1.0, (8, 8, 8))]
for c in range(3):
    v = np.full((h, w), stops[0][1][c], np.float32)
    for i in range(1, len(stops)):
        t0, c0 = stops[i - 1]; t1, c1 = stops[i]
        k = sstep(t0, t1, t)
        v = v * (1 - k) + c1[c] * k
    rgb[:, :, c] = v
hx = np.clip(np.abs(X / w - 0.5) * 2, 0, 1)
rgb *= (1 - 0.10 * hx[..., None] ** 2)
# 顶部玻璃内高光带
g = np.exp(-(((t - 0.045) / 0.045) ** 2)) * np.exp(-(((X / w - 0.5) / 0.38) ** 2))
rgb += g[..., None] * np.array([18, 18, 18], np.float32)
# 描边：顶部银亮，两侧中灰，底部中灰
rim = 1 - sstep(1.3 * SS, 2.4 * SS, dep)
topw = 1 - sstep(0.0, 0.10, t); botw = sstep(0.90, 1.0, t)
# 左亮右暗的不对称侧边光（参考图左缘 ~80、右缘 ~30）
side = (86 - 56 * np.clip(X / w, 0, 1)) + 16 * np.exp(-((t - 0.25) / 0.22) ** 2)
side = np.clip(side, 18, 110)
sidec = np.stack([side, side - 2, side - 2], axis=-1)
rc = sidec * (1 - topw[..., None]) + np.array([104, 102, 100], np.float32) * topw[..., None]
rc = rc * (1 - botw[..., None]) + np.array([46, 45, 44], np.float32) * botw[..., None]
rc = np.clip(rc, 0, 255)
rgb = rgb * (1 - rim[..., None]) + rc * rim[..., None]
save_asset("settle_v18_row_bg", rgba(rgb, a).resize((Wc, Hc), Image.LANCZOS))

# ================= 10. 行卡红/绿光效覆盖层 720x104（卡体居中偏移 8,9；仅边缘光效，底卡沿用 row_bg） =================
GW, GH = 720, 104
SS = 4
w = GW * SS; h = GH * SS
ox, oy = 8.0 * SS, 9.0 * SS
card = (ox, oy, ox + 704 * SS, oy + 86 * SS)
dep, X, Y = rrect_depth(w, h, card, 21.0 * SS)
t = np.clip((Y - card[1]) / (card[3] - card[1]), 0, 1)
xl = np.clip((X - card[0]) / (card[2] - card[0]), 0, 1)
rim = (1 - sstep(1.3 * SS, 2.6 * SS, dep)) * sstep(0, 0.6 * SS, dep)


def build_overlay(wash_a, wash_rgb, rim_rgb, rim_a, glow_rgb, glow_w, glow_blur, glow_mask):
    """wash: 内部染色(RGBA)，rim: 描边(RGB+alpha)，glow: 外部光晕。"""
    rgb = wash_rgb * wash_a[..., None] + rim_rgb * rim_a[..., None] * (1 - wash_a[..., None])
    al = wash_a + rim_a * (1 - wash_a)
    safe = np.maximum(al, 1e-4)
    rgb = rgb / safe[..., None]
    img = rgba(rgb, al)
    gl = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(gl)
    gd.rounded_rectangle(card, radius=21 * SS, outline=glow_rgb + (glow_w,), width=int(3.2 * SS))
    gl = gl.filter(ImageFilter.GaussianBlur(glow_blur * SS))
    ga = np.asarray(gl).astype(np.float32)
    ga[..., 3] *= glow_mask.astype(np.float32)
    img.alpha_composite(Image.fromarray(ga.astype(np.uint8), "RGBA"))
    return img


# 10a 赢家红：中性底卡 + 右下/底部红晕染色 + 红边光 + 外部红光（集中在右半，左半保持中性）
dxw = np.clip(1.0 - xl, 0, 1); dyw = np.clip(1.0 - t, 0, 1)
xmask = sstep(0.28, 0.92, xl)
w_wash = 0.34 * np.exp(-((dyw / 0.24) ** 2)) * (0.12 + 0.88 * xmask) \
    + 0.16 * np.exp(-((dxw / 0.09) ** 2)) * sstep(0.20, 0.90, t)
w_wash = np.clip(w_wash, 0, 0.45) * sstep(0, 1.2 * SS, dep)
win_rgb_wash = np.full((h, w, 3), 0, np.float32)
win_rgb_wash[:, :, 0] = 232; win_rgb_wash[:, :, 1] = 30; win_rgb_wash[:, :, 2] = 38
rimI_w = np.clip((0.08 + 0.82 * xmask) * sstep(0.74, 1.0, t) + 0.72 * sstep(0.93, 1.0, xl) * sstep(0.18, 0.85, t), 0, 0.95)
win_rgb_rim = np.zeros((h, w, 3), np.float32)
win_rgb_rim[:, :, 0] = 245
win_rgb_rim[:, :, 1] = 42 + 60 * rimI_w
win_rgb_rim[:, :, 2] = 48 + 56 * rimI_w
gmask_w = sstep(0.30, 1.0, xl) * (0.25 + 0.75 * sstep(0.55, 1.0, t))
img_win = build_overlay(w_wash, win_rgb_wash, win_rgb_rim, rim * rimI_w, (255, 30, 42), 175, 4.0, gmask_w)
# 底部高亮芯线（右半边更亮）
hl = Image.new("RGBA", (w, h), (0, 0, 0, 0))
hd = ImageDraw.Draw(hl)
hd.line((ox + 230 * SS, oy + 84.4 * SS, ox + 674 * SS, oy + 84.4 * SS), fill=(255, 135, 130, 145), width=int(1.1 * SS))
hl = hl.filter(ImageFilter.GaussianBlur(0.6 * SS))
img_win.alpha_composite(hl)
save_asset("settle_v18_row_win", img_win.resize((GW, GH), Image.LANCZOS))

# 10b 输家绿：中性底卡 + 右下角绿色晕染 + 底/右绿边光 + 外部绿光（左边/左边框保持中性）
dx = np.clip(1.0 - xl, 0, 1); dy = np.clip(1.0 - t, 0, 1)
corner = np.exp(-((dx / 0.23) ** 2 + (dy / 0.27) ** 2))
edge_b = np.exp(-(dy / 0.155) ** 2) * sstep(0.55, 0.93, xl)
edge_r = np.exp(-(dx / 0.09) ** 2) * sstep(0.42, 1.0, t)
w_wash_g = np.clip(0.28 * corner + 0.15 * edge_b + 0.11 * edge_r, 0, 0.36) * sstep(0, 1.2 * SS, dep)
grn_rgb_wash = np.full((h, w, 3), 0, np.float32)
grn_rgb_wash[:, :, 0] = 70; grn_rgb_wash[:, :, 1] = 200; grn_rgb_wash[:, :, 2] = 46
rimI_g = np.clip((0.85 * sstep(0.55, 0.88, xl) + 0.22 * sstep(0.48, 0.82, xl)) * sstep(0.76, 1.0, t)
                 + 0.58 * sstep(0.93, 1.0, xl) * sstep(0.42, 0.94, t), 0, 0.92)
grn_rgb_rim = np.zeros((h, w, 3), np.float32)
grn_rgb_rim[:, :, 0] = 118 + 55 * rimI_g
grn_rgb_rim[:, :, 1] = 218 + 30 * rimI_g
grn_rgb_rim[:, :, 2] = 82 + 24 * rimI_g
gmask_g = sstep(0.42, 1.0, xl) * (0.08 + 0.92 * sstep(0.50, 1.0, t))
img_lose = build_overlay(w_wash_g, grn_rgb_wash, grn_rgb_rim, rim * rimI_g, (110, 232, 70), 160, 4.4, gmask_g)
save_asset("settle_v18_row_lose", img_lose.resize((GW, GH), Image.LANCZOS))

# ================= 11. 赢分胶囊 180x88（局部中心 90,44；胶囊 150x66） =================
CW2, CH2 = 180, 88; SS = 4
w = CW2 * SS; h = CH2 * SS
cx0, cy0, cx1, cy1 = 15.0 * SS, 11.0 * SS, 165.0 * SS, 77.0 * SS
dep, X, Y = rrect_depth(w, h, (cx0, cy0, cx1, cy1), 33.0 * SS)
a = sstep(0, 1.0 * SS, dep)
t = np.clip((Y - cy0) / (cy1 - cy0), 0, 1)
xl = np.clip((X - cx0) / (cx1 - cx0), 0, 1)
rgb = np.zeros((h, w, 3), np.float32)
for c, (c0, c1, c2) in enumerate([(34, 72, 82), (7, 9, 11), (9, 10, 12)]):
    k1 = sstep(0.0, 0.45, t); k2 = sstep(0.45, 0.85, t)
    v = c0 * (1 - k1) + c1 * k1
    v = v * (1 - k2) + c2 * k2
    rgb[:, :, c] = v
# 中心柔红光（文字后方）
g = np.exp(-(((X / w - 0.5) / 0.36) ** 2 + ((Y / h - 0.52) / 0.36) ** 2))
rgb += g[..., None] * np.array([46, 4, 6], np.float32)
# 左右暗角
hx = np.clip(np.abs(X / w - 0.5) * 2, 0, 1)
rgb *= (1 - 0.35 * hx[..., None] ** 3)
# 边框
rim = 1 - sstep(1.2 * SS, 2.3 * SS, dep)
topw = 1 - sstep(0.0, 0.14, t); botw = sstep(0.78, 0.96, t)
sidec = np.zeros((h, w, 3), np.float32)
for c, base in enumerate([128, 18, 24]):
    sidec[:, :, c] = base * (0.75 + 0.35 * np.exp(-((t - 0.5) / 0.32) ** 2))
rc = sidec * (1 - topw[..., None]) + np.array([176, 54, 60], np.float32) * topw[..., None]
rc = rc * (1 - botw[..., None]) + np.array([255, 96, 96], np.float32) * botw[..., None]
rc = np.clip(rc, 0, 255)
rgb = rgb * (1 - rim[..., None]) + rc * rim[..., None]
cap = rgba(rgb, a)
# 外发光
gl = Image.new("RGBA", (w, h), (0, 0, 0, 0))
gd = ImageDraw.Draw(gl)
gd.rounded_rectangle((cx0, cy0, cx1, cy1), radius=33 * SS, outline=(255, 30, 42, 130), width=int(2.4 * SS))
gl = gl.filter(ImageFilter.GaussianBlur(3.0 * SS))
cap.alpha_composite(gl)
# 底边高光短线（右中段最亮）
hl = Image.new("RGBA", (w, h), (0, 0, 0, 0))
hd = ImageDraw.Draw(hl)
hd.ellipse((cx0 + 98 * SS, cy1 - 5.0 * SS, cx0 + 128 * SS, cy1 + 2.0 * SS), fill=(255, 196, 186, 220))
hl = hl.filter(ImageFilter.GaussianBlur(2.0 * SS))
cap.alpha_composite(hl)
# 顶部高光短线
hl2 = Image.new("RGBA", (w, h), (0, 0, 0, 0))
hd2 = ImageDraw.Draw(hl2)
hd2.ellipse((cx0 + 28 * SS, cy0 - 0.6 * SS, cx0 + 70 * SS, cy0 + 2.8 * SS), fill=(255, 175, 168, 150))
hl2 = hl2.filter(ImageFilter.GaussianBlur(1.4 * SS))
cap.alpha_composite(hl2)
save_asset("settle_v18_score_win", cap.resize((CW2, CH2), Image.LANCZOS))

# ================= 12. 输分绿色底光 190x84 =================
gw, gh = 190, 84
yy, xx = np.mgrid[0:gh, 0:gw].astype(np.float32)
g = np.exp(-(((xx - gw / 2) / 56.0) ** 2 + ((yy - gh / 2) / 24.0) ** 2))
al = 0.42 * g
arr = np.dstack([np.full((gh, gw), 84, np.float32), np.full((gh, gw), 230, np.float32), np.full((gh, gw), 66, np.float32), al * 255])
save_asset("settle_v18_score_glow_green", Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA"))

# ================= 12b. 赢分红色底光 190x84（与输分绿光同形，替代原红色胶囊按钮） =================
arr_r = np.dstack([np.full((gh, gw), 240, np.float32), np.full((gh, gw), 66, np.float32), np.full((gh, gw), 74, np.float32), al * 255])
save_asset("settle_v18_score_glow_red", Image.fromarray(np.clip(arr_r, 0, 255).astype(np.uint8), "RGBA"))

# ================= 13. 行头像金环 78x78 =================
RS = 78; S4 = 4
w = RS * S4; h = w
yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
cx = cy = (RS / 2.0) * S4
rr = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / S4
ang = np.arctan2(yy - cy, xx - cx)
ring = np.exp(-(((rr - 33.0) / 1.55) ** 2))
rim_in = np.exp(-(((rr - 31.6) / 0.8) ** 2))
shade = 0.72 + 0.28 * np.cos(ang + 2.2)  # 左上亮，右下暖金
gold = np.zeros((h, w, 3), np.float32)
gold[:, :, 0] = 255 * shade
gold[:, :, 1] = (224 - 36 * (1 - shade)) * shade
gold[:, :, 2] = (160 - 70 * (1 - shade)) * shade
# 外深描边 + 内暗描边
outer_dark = np.exp(-(((rr - 35.0) / 0.9) ** 2))
inner_dark = np.exp(-(((rr - 30.8) / 0.8) ** 2))
a_ring = np.clip(ring + 0.35 * inner_dark + 0.25 * outer_dark, 0, 1)
rgb = gold * ring[..., None] / np.maximum(a_ring[..., None], 1e-4)
rgb = rgb * np.clip(1 - 0.55 * outer_dark[..., None] - 0.45 * inner_dark[..., None], 0.1, 1)
# 外圈柔光
glow = np.exp(-(((rr - 34.0) / 3.2) ** 2)) * 0.30
al = np.clip(a_ring + glow, 0, 1)
rgb = rgb + np.array([255, 200, 120], np.float32) * (glow * (1 - a_ring))[..., None]
rgb = np.clip(rgb, 0, 255)
save_asset("settle_v18_row_ring", rgba(rgb, al).resize((RS, RS), Image.LANCZOS))

# ================= 14. 行内竖分割线 3x46 =================
sw, shh = 3, 46
yy, xx = np.mgrid[0:shh, 0:sw].astype(np.float32)
fy = 1 - np.clip(np.abs((yy - (shh - 1) / 2.0) / ((shh - 1) / 2.0)), 0, 1) ** 3
fx = np.exp(-((xx - 1.0) / 0.75) ** 2)
al = 0.62 * fy * fx
arr = np.dstack([np.full((shh, sw), 196, np.float32), np.full((shh, sw), 194, np.float32), np.full((shh, sw), 190, np.float32), al * 255])
save_asset("settle_v18_row_sep", Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA"))

# ================= 15. 返回大厅按钮 540x150（含光晕，原位切出） =================
bx0, by0, bx1, by1 = 105, 1325, 645, 1475
arr_b = RA[by0:by1, bx0:bx1, :].copy()
hb, wb = arr_b.shape[:2]
# 按钮本体：参考 x139..611,y1353..1440 -> crop 内 (34,28)-(506,115)
rect_b = (34.0, 28.0, 506.0, 115.0)
dep_b, _, _ = rrect_depth(wb, hb, rect_b, 43.5)
inside_b = sstep(-0.8, 0.8, dep_b)
lum_b = arr_b.max(2)
# 只在按钮周围 26px 范围内提取光晕
dep_glow, _, _ = rrect_depth(wb, hb, (rect_b[0] - 24, rect_b[1] - 24, rect_b[2] + 24, rect_b[3] + 24), 65)
region_b = sstep(0, 1, dep_glow)
out_al_b = np.clip((lum_b - 7.0) / 55.0, 0, 1) * 0.85 * region_b
al_b = np.maximum(inside_b, out_al_b)
# 染红光晕颜色保持原样
save_asset("settle_v18_return", rgba(arr_b, al_b))

json.dump(IDS, open(os.path.join(SRC, "settle_ids_v18.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("all assets:", list(IDS["ids"].keys()))
