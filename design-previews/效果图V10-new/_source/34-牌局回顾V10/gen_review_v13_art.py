# -*- coding: utf-8 -*-
"""V13：牌局回顾翻页组件 + 翻牌提示新美术切图（3x 源图直接裁切，几何蒙版去黑雾/白雾，动态文字区擦除）。"""
import os, sys, json
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFilter

ROOT = "/Volumes/SSD/qing"
SRCDIR = os.path.join(ROOT, "design-previews/效果图V10-new/_source/34-牌局回顾V10")
OUT = os.path.join(ROOT, "assets/V10/20-牌局回顾与文字牌谱")
PREV = os.path.join(ROOT, "design-previews/效果图V10-new/34-牌局回顾V10")
sys.path.insert(0, os.path.join(ROOT, "design-previews/效果图V10-new/_source"))
from v10_redraw_utils import write_asset

SRC_PAGER = "/var/folders/4h/8yrqskrn1gb07vhmr3lnxhhm0000gn/T/telegram-cloud-document-2-5278393456778063932.jpg"
SRC_FLIP = "/var/folders/4h/8yrqskrn1gb07vhmr3lnxhhm0000gn/T/telegram-cloud-document-2-5278393456778064000.jpg"
os.makedirs(OUT, exist_ok=True)
os.makedirs(PREV, exist_ok=True)

IDS = {}
if os.path.exists(os.path.join(SRCDIR, "review_v13_ids.json")):
    IDS = json.load(open(os.path.join(SRCDIR, "review_v13_ids.json"), encoding="utf-8"))

pager = Image.open(SRC_PAGER).convert("RGBA")
flip = Image.open(SRC_FLIP).convert("RGBA")
pa = np.array(pager).astype(np.float32)
fa = np.array(flip).astype(np.float32)


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / max(1e-6, (e1 - e0)), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def save(name, arr):
    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
    write_asset(OUT, name, im, ids=IDS)
    return im


# ---------- 1. 四个圆形翻页按钮 ----------
def cut_button(src, cx, cy, name):
    half = 150
    x0, y0 = cx - half, cy - half
    crop = src[y0:y0 + 2 * half, x0:x0 + 2 * half].copy()
    yy, xx = np.mgrid[0:2 * half, 0:2 * half]
    r = np.hypot(xx - half + 0.5, yy - half + 0.5)
    m = 1.0 - smoothstep(128.0, 148.0, r)
    crop[..., 3] = 255.0 * m
    return save(name, crop)


cut_button(pa, 212, 316, "review_pg_first_v13")
cut_button(pa, 506, 316, "review_pg_prev_v13")
cut_button(pa, 1664, 316, "review_pg_next_v13")
cut_button(pa, 1959, 316, "review_pg_last_v13")

# ---------- 2. 页码胶囊 + 下方圆点光线（同一张底图，文字擦除） ----------
pill = pa.copy()
# 擦除占位 “8 / 8”（x≈958..1222, y≈236..366），保留左右金菱形。
# 胶囊内部是平滑暗色渐变：按行用左右两侧采样做水平线性插值，边缘 8px 羽化。
# 按行水平插值：左右两侧采样保留每行原有的黑红渐变，彻底避开金边/文字。
px0, px1, py0, py1 = 948, 1234, 236, 372
left_col = pill[py0:py1, px0 - 10:px0 - 1, :3].mean(1)
right_col = pill[py0:py1, px1 + 1:px1 + 10, :3].mean(1)
t = np.linspace(0.0, 1.0, px1 - px0, dtype=np.float32)[None, :, None]
fill = left_col[:, None, :] * (1.0 - t) + right_col[:, None, :] * t
my, mx = np.mgrid[py0:py1, px0:px1].astype(np.float32)
fe = 8.0
edge = np.clip(np.minimum(np.minimum(mx - px0, px1 - 1 - mx), np.minimum(my - py0, py1 - 1 - my)) / fe, 0, 1)
pill[py0:py1, px0:px1, :3] = pill[py0:py1, px0:px1, :3] * (1.0 - edge[..., None]) + fill * edge[..., None]

x0, y0, x1, y1 = 640, 172, 1534, 530
cp = pill[y0:y1, x0:x1].copy()
H, W = cp.shape[:2]
yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)

# 胶囊：段 (792,315)-(1380,315) 半径 114，蒙版实心到 121、羽化到 136
segx = np.clip(xx, 792.0, 1380.0)
d_cap = np.hypot(xx - segx, yy - 315.0)
m_cap = 1.0 - smoothstep(121.0, 136.0, d_cap)

# 下方圆点/光线带：圆角矩形 x658..1516, y462..514，外羽化 12
def sd_round_rect(x, y, x0, y0, x1, y1, r):
    cx0, cx1 = x0 + r, x1 - r
    cy0, cy1 = y0 + r, y1 - r
    qx = np.abs(x - (cx0 + cx1) / 2) - (cx1 - cx0) / 2
    qy = np.abs(y - (cy0 + cy1) / 2) - (cy1 - cy0) / 2
    ax = np.maximum(qx, 0)
    ay = np.maximum(qy, 0)
    return np.hypot(ax, ay) + np.minimum(np.maximum(qx, qy), 0) - 0

# 圆角矩形内部距离近似（此处只做带内/外羽化，角部用四角圆心距离）
qx = np.maximum(np.maximum(658 + 24 - xx, xx - (1516 - 24)), 0)
qy = np.maximum(np.maximum(462 + 24 - yy, yy - (514 - 24)), 0)
d_band = np.hypot(qx, qy)  # 带内=0，带外>0
m_band = 1.0 - smoothstep(0.0, 14.0, d_band)
cp[..., 3] = 255.0 * np.maximum(m_cap, m_band)
save("review_page_pill_v13", cp)

# ---------- 3. 翻牌提示文字（带黑雾，保留原 alpha） ----------
tx0, ty0, tx1, ty1 = 0, 203, 1029, 434
tip = fa[ty0:ty1, tx0:tx1].copy()
# 原图是“白字 + 灰色烟雾”：烟雾 RGB 偏灰(约105)，放到深色面板上会泛灰雾。
# 把低亮度像素压向黑色，保留 alpha 渐变和文字抗锯齿。
tl = tip[..., :3].max(2)
k = smoothstep(120.0, 225.0, tl)
tip[..., :3] *= k[..., None]
# 四边各 12px 渐隐，避免裁切边缘硬边（原始烟雾/光晕在框外自然衰减到 0）
th, tw = tip.shape[:2]
ex = np.minimum(np.arange(tw, dtype=np.float32), np.arange(tw - 1, -1, -1, dtype=np.float32))[None, :]
ey = np.minimum(np.arange(th, dtype=np.float32), np.arange(th - 1, -1, -1, dtype=np.float32))[:, None]
ef = np.clip(np.minimum(ex, ey) / 12.0, 0.0, 1.0)
tip[..., 3] *= ef * ef * (3 - 2 * ef)
save("review_flip_tip_v13", tip)

# ---------- 4. 翻牌按钮底图（擦除 “翻牌 / ◆ 500钻”，保留外圈金边红晕） ----------
btn = fa.copy()
# 按行左右采样水平插值擦除文字（左采样避开钻石 x<=1782，右采样避开文字 x>=1990）
qx0, qx1, qy0, qy1 = 1790, 2007, 236, 404
lcol = btn[qy0:qy1, 1784:1791, :3].mean(1)
rcol = btn[qy0:qy1, 2008:2016, :3].mean(1)
t2 = np.linspace(0.0, 1.0, qx1 - qx0, dtype=np.float32)[None, :, None]
fill2 = lcol[:, None, :] * (1.0 - t2) + rcol[:, None, :] * t2
my2, mx2 = np.mgrid[qy0:qy1, qx0:qx1].astype(np.float32)
fe2 = 8.0
edge2 = np.clip(np.minimum(np.minimum(mx2 - qx0, qx1 - 1 - mx2), np.minimum(my2 - qy0, qy1 - 1 - my2)) / fe2, 0, 1)
btn[qy0:qy1, qx0:qx1, :3] = btn[qy0:qy1, qx0:qx1, :3] * (1.0 - edge2[..., None]) + fill2 * edge2[..., None]

# 底图里的原钻石也擦掉：钻石改为独立「钻标」节点，已翻开时隐藏钻标，不能有残留底图。
dx0, dx1, dy0, dy1 = 1738, 1792, 326, 380
dcol_l = btn[dy0:dy1, 1726:1735, :3].mean(1)
dcol_r = btn[dy0:dy1, 1795:1804, :3].mean(1)
td = np.linspace(0.0, 1.0, dx1 - dx0, dtype=np.float32)[None, :, None]
dfill = dcol_l[:, None, :] * (1.0 - td) + dcol_r[:, None, :] * td
dmy, dmx = np.mgrid[dy0:dy1, dx0:dx1].astype(np.float32)
fed = 8.0
dedge = np.clip(np.minimum(np.minimum(dmx - dx0, dx1 - 1 - dmx), np.minimum(dmy - dy0, dy1 - 1 - dmy)) / fed, 0, 1)
btn[dy0:dy1, dx0:dx1, :3] = btn[dy0:dy1, dx0:dx1, :3] * (1.0 - dedge[..., None]) + dfill * dedge[..., None]

bx0, by0, bx1, by1 = 1566, 181, 2166, 469
cb = btn[by0:by1, bx0:bx1].copy()
byy, bxx = np.mgrid[by0:by1, bx0:bx1].astype(np.float32)
bseg = np.clip(bxx, 1711.0, 2022.0)
d_btn = np.hypot(bxx - bseg, byy - 325.0)
m_btn = 1.0 - smoothstep(107.0, 127.0, d_btn)
# 外侧去白/灰雾：低饱和度像素压低 alpha（金边 r<=102 不处理；红晕高饱和保留）
rgb_b = cb[..., :3]
mx = rgb_b.max(2); mn = rgb_b.min(2)
sat = (mx - mn) / np.maximum(mx, 1.0)
sat_f = smoothstep(0.28, 0.55, sat)
outer = smoothstep(94.0, 101.0, d_btn)
m_btn = m_btn * (1.0 - outer * (1.0 - sat_f))
cb[..., 3] = 255.0 * m_btn
save("review_flip_btn_v13", cb)

# ---------- 5. 钻石标（单裁 + 暗底抠透明） ----------
gx0, gy0, gx1, gy1 = 1740, 329, 1788, 377
gem = fa[gy0:gy1, gx0:gx1].copy()
mxg = gem[..., :3].max(2)
a_gem = smoothstep(70.0, 178.0, mxg)
gem[..., 3] = 255.0 * a_gem
save("review_flip_gem_v13", gem)

json.dump(IDS, open(os.path.join(SRCDIR, "review_v13_ids.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("ids:", {k: (v["w"], v["h"]) for k, v in IDS.items()})

# ---------- 6. 深底合成调试图 ----------
def on_dark(im, bgcol=(24, 8, 10)):
    bg = Image.new("RGBA", im.size, bgcol + (255,))
    bg.alpha_composite(im)
    return bg.convert("RGB")

for nm, im in [
    ("dbg_pager_center", Image.open(os.path.join(OUT, "review_page_pill_v13.png")).convert("RGBA")),
    ("dbg_flip", Image.open(os.path.join(OUT, "review_flip_btn_v13.png")).convert("RGBA")),
    ("dbg_gem", Image.open(os.path.join(OUT, "review_flip_gem_v13.png")).convert("RGBA")),
    ("dbg_tip", Image.open(os.path.join(OUT, "review_flip_tip_v13.png")).convert("RGBA")),
]:
    on_dark(im).save(os.path.join("/tmp", nm + ".png"))
# ---------- 7. 已翻牌态按钮底图（用户新图：深红底 + 烘焙「翻牌」+ 分隔线菱形，擦掉错字「以翻牌」） ----------
SRC_DONE = "/var/folders/4h/8yrqskrn1gb07vhmr3lnxhhm0000gn/T/telegram-cloud-document-2-5278393456778064130.jpg"
done_src = Image.open(SRC_DONE).convert("RGBA")
da = np.array(done_src).astype(np.float32)
# 源胶囊：x594..1625 (w1031), y292..686 (h394), 中心 (1109.5, 488.5)
# 目标与普通按钮同尺寸：600x288 3x，胶囊 x46..555, y45..243
# 裁切源区域并缩放，使源胶囊精确映射到目标胶囊位置
sx0, sy0, sx1, sy1 = 502.0, 202.0, 1717.0, 775.0
da_crop = da[int(round(sy0)):int(round(sy1)) + 1, int(round(sx0)):int(round(sx1)) + 1].copy()
# 擦除底部错字「以翻牌」(源 x965..1302, y534..628)，按行左右采样插值（上方分隔线 y<=525 保留）
ex0, ex1, ey0, ey1 = 956, 1310, 528, 632
lcol_d = da_crop[ey0 - int(sy0):ey1 - int(sy0), 935 - int(sx0):952 - int(sx0), :3].mean(1)
rcol_d = da_crop[ey0 - int(sy0):ey1 - int(sy0), 1314 - int(sx0):1331 - int(sx0), :3].mean(1)
tdd = np.linspace(0.0, 1.0, ex1 - ex0, dtype=np.float32)[None, :, None]
fill_d = lcol_d[:, None, :] * (1.0 - tdd) + rcol_d[:, None, :] * tdd
dmy, dmx = np.mgrid[ey0:ey1, ex0:ex1].astype(np.float32)
edge_d = np.clip(np.minimum(np.minimum(dmx - ex0, ex1 - 1 - dmx), np.minimum(dmy - ey0, ey1 - 1 - dmy)) / 4.0, 0, 1)
da_crop[ey0 - int(sy0):ey1 - int(sy0), ex0 - int(sx0):ex1 - int(sx0), :3] = (
    da_crop[ey0 - int(sy0):ey1 - int(sy0), ex0 - int(sx0):ex1 - int(sx0), :3] * (1.0 - edge_d[..., None])
    + fill_d * edge_d[..., None])
done_rgba = Image.fromarray(np.clip(da_crop, 0, 255).astype(np.uint8), "RGBA").resize((600, 288), Image.LANCZOS)
db = np.array(done_rgba).astype(np.float32)
by, bx = np.mgrid[0:288, 0:600].astype(np.float32)
bseg2 = np.clip(bx, 145.0, 456.0)
d_done = np.hypot(bx - bseg2, by - 144.0)
m_done = 1.0 - smoothstep(107.0, 127.0, d_done)
mx2 = db[..., :3].max(2); mn2 = db[..., :3].min(2)
sat2 = (mx2 - mn2) / np.maximum(mx2, 1.0)
sat_f2 = smoothstep(0.28, 0.55, sat2)
outer2 = smoothstep(94.0, 101.0, d_done)
m_done = m_done * (1.0 - outer2 * (1.0 - sat_f2))
db[..., 3] = 255.0 * m_done
im_done = save("review_flip_btn_opened_v13", db)
json.dump(IDS, open(os.path.join(SRCDIR, "review_v13_ids.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
on_dark(im_done).save("/tmp/dbg_flip_opened.png")
print("ids+done:", {k: (v["w"], v["h"]) for k, v in IDS.items()})
