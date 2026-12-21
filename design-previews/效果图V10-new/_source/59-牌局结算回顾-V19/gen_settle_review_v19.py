# -*- coding: utf-8 -*-
"""V19 牌局结算 - 牌局回顾 / 文字牌谱：从两张 849×1853 参考图切图（3x 贴图），全部 UI 独立拆件。"""
import os, json, uuid, math
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFilter

ROOT = "/Volumes/SSD/qing"
SRC = os.path.join(ROOT, "design-previews/效果图V10-new/_source/59-牌局结算回顾-V19")
OUT = os.path.join(ROOT, "assets/V10/59-牌局结算回顾-V19")
os.makedirs(OUT, exist_ok=True)
W, H = 750, 1624
K = 3  # 3x 贴图

hg_src = Image.open(os.path.join(SRC, "ref_huigu.jpg")).convert("RGB")
pp_src = Image.open(os.path.join(SRC, "ref_paipu.jpg")).convert("RGB")
HG3 = hg_src.resize((W * K, H * K), Image.LANCZOS)
PP3 = pp_src.resize((W * K, H * K), Image.LANCZOS)
HG = hg_src.resize((W, H), Image.LANCZOS)
PP = pp_src.resize((W, H), Image.LANCZOS)
HG_ARR = np.asarray(HG).astype(np.int32)
PP_ARR = np.asarray(PP).astype(np.int32)

IDS = {}


def crop3(im3, x0, y0, x1, y1):
    return im3.crop((int(round(x0 * K)), int(round(y0 * K)), int(round(x1 * K)), int(round(y1 * K))))


def key_alpha(img, lo=8, hi=40):
    """黑底发光件：按最大通道亮度抠成透明底，保留发光边缘。"""
    arr = np.asarray(img.convert("RGB")).astype(np.float32)
    m = arr.max(2)
    a = np.clip((m - lo) / (hi - lo), 0.0, 1.0)
    out = np.dstack([arr, a * 255.0]).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def save(im, name, note="", design=None):
    """保存 3x 贴图 + .meta；design=(w,h) 为逻辑尺寸。"""
    path = os.path.join(OUT, name + ".png")
    im.save(path)
    w, h = im.size
    dw, dh = design if design else (w // K, h // K)
    uid = str(uuid.uuid4())
    sf = str(uuid.uuid4())
    meta = {
        "ver": "2.3.7", "uuid": uid, "importer": "texture", "type": "sprite",
        "wrapMode": "clamp", "filterMode": "bilinear", "premultiplyAlpha": False,
        "genMipmaps": False, "packable": False, "width": w, "height": h,
        "platformSettings": {},
        "subMetas": {
            name: {
                "ver": "1.0.6", "uuid": sf, "importer": "sprite-frame", "rawTextureUuid": uid,
                "trimType": "none", "trimThreshold": 1, "rotated": False,
                "offsetX": 0, "offsetY": 0, "trimX": 0, "trimY": 0,
                "width": w, "height": h, "rawWidth": w, "rawHeight": h,
                "borderTop": 0, "borderBottom": 0, "borderLeft": 0, "borderRight": 0,
                "subMetas": {}
            }
        }
    }
    with open(path + ".meta", "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    IDS[name] = {"uuid": uid, "sf": sf, "w": dw, "h": dh, "note": note}
    print("saved", name, im.size, "design", (dw, dh), note)


def rounded_mask(w, h, r, scale):
    m = Image.new("L", (w * scale, h * scale), 0)
    d = ImageDraw.Draw(m)
    d.rounded_rectangle([0, 0, w * scale - 1, h * scale - 1], radius=r * scale, fill=255)
    return m


def erase_band(arr, x0, y0, x1, y1, pad=8):
    """在 3x 图像里把 [x0:x1,y0:y1] 用左右两侧干净列逐行线性插值抹掉（保留竖向光影）。"""
    a = arr.astype(np.float32)
    L = a[y0:y1, max(0, x0 - pad):x0].mean(1)
    R = a[y0:y1, x1:min(a.shape[1], x1 + pad)].mean(1)
    w = x1 - x0
    t = np.linspace(0, 1, w, dtype=np.float32)[None, :, None]
    a[y0:y1, x0:x1] = L[:, None, :] * (1 - t) + R[:, None, :] * t
    return np.clip(a, 0, 255).astype(np.uint8)


def inpaint_rect(arr, x0, y0, x1, y1, radius=7, margin=3):
    """在 750 参考里把矩形区内用周围插值抹平（arr HxWx3 uint8）。"""
    mask = np.zeros((arr.shape[0], arr.shape[1]), np.uint8)
    mask[max(0, y0):y1, max(0, x0):x1] = 255
    return cv2.inpaint(arr, mask, radius, cv2.INPAINT_TELEA)


# =========================================================
# 1) 全屏背景：从参考图保留顶部/底部红光弧，抹掉所有 UI 区（用暗底+羽化覆盖，避免 inpaint 残影）
bg = HG_ARR.astype(np.uint8).copy()
import cv2 as _cv
src2 = hg_src.resize((W * 2, H * 2), Image.LANCZOS)
a2 = np.asarray(src2).astype(np.float32)
mask2 = np.zeros(a2.shape[:2], np.float32)
def _box(x0, y0, x1, y1):
    mask2[int(y0 * 2):int(y1 * 2), int(x0 * 2):int(x1 * 2)] = 1.0
_box(8, 78, 336, 198)      # 返回+标题+底线
_box(480, 58, 750, 172)    # 三点+地九王（回顾态）
_box(0, 198, 750, 300)     # 信息条
_box(0, 300, 750, 1528)    # 列表/操作/分页/圆点（避开底部红弧）
mask2 = _cv.GaussianBlur(mask2, (0, 0), 8)[..., None]
base2 = np.zeros_like(a2); base2[..., 0] = 4.0; base2[..., 1] = 1.2; base2[..., 2] = 2.0
_yy = np.arange(a2.shape[0])[:, None] / 2.0
base2[..., 0] += np.clip((180 - _yy) / 180.0, 0, 1) * 3.0
bg_img = Image.fromarray(np.clip(a2 * (1 - mask2) + base2 * mask2, 0, 255).astype(np.uint8))
save(bg_img, "settle_review_bg_v19", "全屏黑底红光背景 1500x3248", design=(W, H))

# 2) 顶部标题（回顾=金色题字，文字=白色题字）+ 模式徽标
# =========================================================
for name, src3, roi, lo, hi, note in [
        ("settle_review_title_hg_v19", HG3, (18, 80, 322, 186), 18, 48, "返回+牌局结算(金)+红底线"),
        ("settle_review_title_pp_v19", PP3, (18, 66, 322, 172), 92, 190, "返回+牌局结算(白)+红底线")]:
    im = crop3(src3, *roi)  # 304x106
    save(key_alpha(im, lo, hi), name, note)

for name, src3, roi, note in [
        ("settle_review_mode_badge_v19", HG3, (500, 100, 742, 178), "三点+地九王胶囊(回顾态 242x78)"),
        ("settle_review_mode_badge_pp_v19", PP3, (500, 80, 742, 158), "三点+地九王胶囊(文字牌谱态 242x78)")]:
    im = crop3(src3, *roi)  # 242x78
    save(key_alpha(im, 18, 50), name, note)

# =========================================================
# 3) 信息条（擦掉动态数字，保留 底牌/尾飞/奖池 字样）
# =========================================================
bar_roi = (21, 216, 729, 282)  # 708x66
bar3 = crop3(HG3, *bar_roi)     # 2124x198
bar_ar = np.asarray(bar3.convert("RGB")).copy()
# 字值区（设计坐标转 3x 局部）：左 0: x 420..456 -> 局部 399..435；右 60: x 642..700 -> 局部 621..679；y 227..272 -> 局部 11..56
# 3x 局部坐标：左值 "0" 局部设计 x 400..436，右值 "60" x 615..682，y 12..58
bar_ar = erase_band(bar_ar, 1200, 36, 1320, 174, pad=18)
bar_ar = erase_band(bar_ar, 1878, 36, 2046, 174, pad=12)
bar_img = Image.fromarray(bar_ar)
# 圆角胶囊透明蒙版（局部 708x66, 3x）
m = rounded_mask(708, 66, 33, K)
bar_img.putalpha(m)
save(bar_img, "settle_review_infobar_v19", "底牌/尾飞/奖池 信息条（值已擦除）", design=(708, 66))

# =========================================================
# 4) 底部 Tabs（四种状态带字烘焙）
# =========================================================
tabs = {
    "settle_tab_hg_on_v19": (HG3, 52, 1234, 378, 1340, "牌局回顾 选中(金)"),
    "settle_tab_hg_off_v19": (PP3, 40, 1280, 378, 1384, "牌局回顾 未选(红框)"),
    "settle_tab_pp_off_v19": (HG3, 385, 1230, 707, 1338, "文字牌谱 未选(红框)"),
    "settle_tab_pp_on_v19": (PP3, 377, 1276, 709, 1384, "文字牌谱 选中(金)"),
}
for name, (src3, x0, y0, x1, y1, note) in tabs.items():
    im = crop3(src3, x0, y0, x1, y1)
    save(key_alpha(im, 8, 36), name, note)

# =========================================================
# 5) 分页：四圆钮 + 胶囊(擦字) + 三点
# =========================================================
pager = {
    "settle_pg_first_v19": (40, 1367, 124, 1451, "首页"),
    "settle_pg_prev_v19": (140, 1367, 224, 1451, "上一页"),
    "settle_pg_next_v19": (526, 1367, 610, 1451, "下一页"),
    "settle_pg_last_v19": (627, 1367, 711, 1451, "尾页"),
}
for name, (x0, y0, x1, y1, note) in pager.items():
    im = crop3(HG3, x0, y0, x1, y1)
    save(key_alpha(im, 8, 36), name, note)

# 胶囊 x 236..514, y 1371..1447 (278x76)，文字 "1 / 83" 在中心 x≈375 附近
pill_roi = (236, 1371, 514, 1447)
pill3 = crop3(HG3, *pill_roi)
pill_ar = np.asarray(pill3.convert("RGB")).copy()
# 擦掉中间 "1 / 83"：局部设计 x 84..196 -> 3x 252..588，y 8..68 -> 3x 24..204
pill_ar = erase_band(pill_ar, 250, 22, 590, 206, pad=18)
pill_img = Image.fromarray(pill_ar)
# 左右圆角蒙版（胶囊）
m = rounded_mask(278, 76, 26, K)
pill_img.putalpha(m)
save(pill_img, "settle_page_pill_v19", "页码胶囊（数字已擦）", design=(278, 76))

im = crop3(HG3, 341, 1459, 409, 1483)  # 68x24
save(key_alpha(im, 8, 36), "settle_page_dots_v19", "页脚三点（中红）")

# =========================================================
# 6) 回顾行：行底 + 头像环 + 庄印 + 状态胶囊 + 牌型胶囊
# =========================================================
# 6.1 行底：取第 2 行 (y 539..739)，边框/红光保留，内部抹干净
row_roi = (22, 539, 728, 739)  # 706x200
row3 = crop3(HG3, *row_roi)     # 2118x600
row_ar = np.asarray(row3.convert("RGB")).copy()
# 先贴几块无残影的暗色底把内容区盖住（再羽化接缝），保留外圈边框/红光
base = np.array([10, 4, 6], np.float32)
clean = np.zeros_like(row_ar, dtype=np.float32)
h0, w0 = row_ar.shape[:2]
gx = np.linspace(1.25, 0.85, w0, dtype=np.float32)[None, :, None]
gy = np.linspace(1.10, 0.92, h0, dtype=np.float32)[:, None, None]
clean = np.clip(base * gx * gy, 0, 255)
mask = np.zeros((h0, w0), np.float32)
for x0, y0, x1, y1 in [(66, 34, 540, 580), (540, 84, 1620, 548), (1640, 100, 2108, 548)]:
    mask[y0:y1, x0:x1] = 1.0
mask = cv2.GaussianBlur(mask, (0, 0), 5)[..., None]
row_ar = np.clip(row_ar.astype(np.float32) * (1 - mask) + clean * mask, 0, 255).astype(np.uint8)
# 行底四角圆角透明
row_img = Image.fromarray(row_ar)
m = rounded_mask(706, 200, 18, K)
row_img.putalpha(m)
save(row_img, "settle_row_bg_v19", "招募行底 706x200（内部已净化）", design=(706, 200))

# 6.2 头像金环：取第 4 行完整环 (center 105, 1051)
ring_roi = (47, 993, 163, 1109)  # 116x116
ring3 = crop3(HG3, *ring_roi).convert("RGBA")
arr = np.asarray(ring3).astype(np.float32)
h, w = arr.shape[:2]
yy, xx = np.mgrid[0:h, 0:w]
cx = cy = (w - 1) / 2.0
r = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
r_in, r_out = 49.0 * K, 55.2 * K
a = np.clip((r - r_in) / (1.2 * K), 0, 1) * np.clip((r_out - r) / (1.2 * K), 0, 1)
arr[..., 3] = a * 255
ring_img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
save(ring_img, "settle_review_ring_v19", "头像金环 116x116（中空）")

# 6.3 庄印：第 1 行 (center 60, 359) 46x46
badge_roi = (37, 336, 83, 382)
b3 = crop3(HG3, *badge_roi).convert("RGBA")
arr = np.asarray(b3).astype(np.float32)
h, w = arr.shape[:2]
yy, xx = np.mgrid[0:h, 0:w]
r = np.sqrt((xx - (w - 1) / 2) ** 2 + (yy - (h - 1) / 2) ** 2)
arr[..., 3] = np.clip((22.0 * K - r) / (1.2 * K), 0, 1) * 255
save(Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA"), "settle_review_dealer_v19", "庄印 46x46")

# 6.4 状态胶囊：第 1 行 y=321，中心 (107, 321+130=451)，ROI 100x42 -> (57, 430)-(157, 472)
st_roi = (57, 430, 157, 472)
st3 = crop3(HG3, *st_roi).convert("RGB")
st_ar = np.asarray(st3).copy()
# 擦掉“弃牌”文字：内部设计 x 12..88 -> 3x 36..264, y 7..35 -> 3x 21..105
st_ar = erase_band(st_ar, 40, 28, 260, 98, pad=6)
# 胶囊蒙版 100x42 圆角 21
m = rounded_mask(100, 42, 21, K)
st_img = Image.fromarray(st_ar); st_img.putalpha(m)
save(st_img, "settle_review_state_bg_v19", "状态胶囊底 100x42（字已擦）", design=(100, 42))

# 6.5 牌型胶囊：第 4 行 y=976，中心 (290.5, 1011.5)，ROI 88x34 -> (246, 994)-(334, 1028)
tg_roi = (246, 994, 334, 1028)
tg3 = crop3(HG3, *tg_roi).convert("RGB")
tg_ar = np.asarray(tg3).copy()
tg_ar = erase_band(tg_ar, 28, 18, 238, 86, pad=8)
m = rounded_mask(88, 34, 13, K)
tg_img = Image.fromarray(tg_ar); tg_img.putalpha(m)
save(tg_img, "settle_review_paixing_bg_v19", "牌型胶囊底 88x34（字已擦）", design=(88, 34))

# =========================================================
# 7) 文字牌谱：轮次盒 9 宫格 + 箭头 + 分隔线 + 4 个决策徽章
# =========================================================
# 7.1 轮次盒：取第 2 轮盒，输出 1x 设计像素 704x160 九宫格（border 40/40/36/36）。
# 注意：Cocos 2.4 SLICED 直接把 border 当节点逻辑像素用，3x 贴图 + 3x border 会导致圆角被放大 3 倍；
# 因此轮次盒必须保持 1x 贴图，border 用设计像素（36/40），运行时圆角才与效果图一致。
box_img = PP.crop((22, 784, 729, 855)).resize((704, 70), Image.LANCZOS)
box_ar = np.asarray(box_img.convert("RGB")).astype(np.float32)
# 擦掉“▶ 第二轮”文字与箭头（x30..194, y14..56），左右干净列逐行线性插值 + 轻微平滑，保留边框与底部红光
x0, x1, y0, y1 = 30, 194, 14, 56
L = box_ar[:, x0 - 4:x0 - 1].mean(1)
R = box_ar[:, x1 + 1:x1 + 3].mean(1)
tt = np.linspace(0, 1, x1 - x0, dtype=np.float32)[None, :, None]
orig_strip = box_ar[y0:y1, x0:x1].copy()
box_ar[y0:y1, x0:x1] = L[y0:y1, None, :] * (1 - tt) + R[y0:y1, None, :] * tt
smooth = cv2.GaussianBlur(box_ar[y0:y1, x0:x1].astype(np.float32), (0, 0), 0.8)
alpha = np.ones((y1 - y0, x1 - x0, 1), np.float32)
for i in range(3):
    a_ = (i + 1) / 4.0
    alpha[i, :, :] = a_; alpha[-i - 1, :, :] = a_
    alpha[:, i, :] = np.minimum(alpha[:, i, :], a_)
    alpha[:, -i - 1, :] = np.minimum(alpha[:, -i - 1, :], a_)
box_ar[y0:y1, x0:x1] = smooth * alpha + orig_strip * (1 - alpha)
clean = np.clip(box_ar, 0, 255).astype(np.uint8)
out1x = np.zeros((160, 704, 3), np.uint8)
out1x[:40] = clean[:40]
r_top = clean[39].astype(np.float32); r_bot = clean[30].astype(np.float32)
for i in range(80):
    t_ = i / 79.0
    out1x[40 + i] = np.clip(r_top * (1 - t_) + r_bot * t_, 0, 255).astype(np.uint8)
out1x[120:160] = clean[30:70]
g9 = np.dstack([out1x, np.full((160, 704), 255, np.uint8)])
save(Image.fromarray(g9, "RGBA"), "settle_paipu_round_bg_v19", "轮次盒 9 宫格 1x 704x160 (border 40/40/36/36，保留左右红边与原始圆角)", design=(704, 160))
mp = os.path.join(OUT, "settle_paipu_round_bg_v19.png.meta")
meta = json.load(open(mp, encoding="utf-8"))
for k, v in meta["subMetas"].items():
    v["borderTop"] = 40; v["borderBottom"] = 40
    v["borderLeft"] = 36; v["borderRight"] = 36
json.dump(meta, open(mp, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

# 7.2 箭头：展开▼（第一轮 x57..75,y305..318）；收起▶（第二轮 x~57..76,y~803..823）
ad = crop3(PP3, 48, 292, 86, 332)  # 38x40
save(key_alpha(ad, 12, 48), "settle_paipu_arrow_down_v19", "展开箭头 ▼")
ar = crop3(PP3, 48, 794, 86, 834)
save(key_alpha(ar, 12, 48), "settle_paipu_arrow_right_v19", "收起箭头 ▶")

# 7.3 行分隔线：取第 1 轮第 1、2 行之间 y=398，x 55..700
line = np.zeros((1 * K, 645 * K, 4), np.uint8)
line[..., 0] = 70; line[..., 1] = 66; line[..., 2] = 64; line[..., 3] = 150
save(Image.fromarray(line, "RGBA"), "settle_paipu_sep_v19", "牌谱行分隔线 645x1")

# 7.4 决策徽章：休/丢/大/敲（58x36，保留烘焙文字）
BADGES = {
    "休": (391.5, 350.85, 449.5, 386.85),
    "大": (391.5, 467.25, 449.5, 503.25),
    "敲": (391.5, 524.95, 449.5, 560.95),
    "丢": (391.5, 581.65, 449.5, 617.65),
}
RES_DEC = os.path.join(ROOT, "assets/resources/other/牌谱V19")
os.makedirs(RES_DEC, exist_ok=True)
for ch, (x0, y0, x1, y1) in BADGES.items():
    im = crop3(PP3, x0, y0, x1, y1).convert("RGBA")  # 58x35
    w_, h_ = im.size
    m = rounded_mask(w_ // K, h_ // K, 9, K).resize((w_, h_))
    im.putalpha(m)
    p = os.path.join(RES_DEC, ch + ".png")
    im.save(p)
    w, h = im.size
    uid = str(uuid.uuid4()); sf = str(uuid.uuid4())
    meta = {
        "ver": "2.3.7", "uuid": uid, "importer": "texture", "type": "sprite",
        "wrapMode": "clamp", "filterMode": "bilinear", "premultiplyAlpha": False,
        "genMipmaps": False, "packable": False, "width": w, "height": h,
        "platformSettings": {},
        "subMetas": {ch: {"ver": "1.0.6", "uuid": sf, "importer": "sprite-frame", "rawTextureUuid": uid,
                          "trimType": "none", "trimThreshold": 1, "rotated": False, "offsetX": 0, "offsetY": 0,
                          "trimX": 0, "trimY": 0, "width": w, "height": h, "rawWidth": w, "rawHeight": h,
                          "borderTop": 0, "borderBottom": 0, "borderLeft": 0, "borderRight": 0, "subMetas": {}}}
    }
    json.dump(meta, open(p + ".meta", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("saved resource badge", ch, im.size)

json.dump({"K": K, "ids": IDS}, open(os.path.join(SRC, "settle_review_v19_ids.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("done, assets:", len(IDS))