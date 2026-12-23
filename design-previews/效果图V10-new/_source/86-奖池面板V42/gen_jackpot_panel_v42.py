#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""奖池面板 V42 切图与预览生成（源图：三张 1088x1445 设计效果图）。
只切分/清理独立部件，不把整张效果图当背景。"""
import os, json, uuid, math
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = '/Volumes/SSD/qing'
PREV = os.path.join(ROOT, 'design-previews/效果图V10-new/86-奖池面板V42')
OUT = os.path.join(ROOT, 'assets/V10/81-奖池面板V42')
SRC = [os.path.join(PREV, f) for f in ['00-奖池总览-参考.jpg', '01-奖池-参考.jpg', '02-奖池记录-参考.jpg']]
NS = uuid.UUID('6b3f5f8e-5e1e-4a4f-9f4d-0f9f4a42a001')

os.makedirs(OUT, exist_ok=True)


def uid(name):
    return str(uuid.uuid5(NS, name))


def load_src(idx):
    return cv2.imread(SRC[idx], cv2.IMREAD_COLOR)  # BGR


def crop(im, box):
    x0, y0, x1, y1 = box
    return im[y0:y1, x0:x1].copy()


def erase(im, box, radius=7, axis='h', sigma=1.6):
    """平滑去除：按水平/垂直方向用两侧干净像素线性插值填充，避免 inpaint 留下糊斑。"""
    x0, y0, x1, y1 = [int(v) for v in box]
    out = im.copy()
    if axis == 'h':
        lc = im[y0:y1, max(0, x0 - 4):x0].mean(axis=1).astype(np.float32) if x0 >= 4 else im[y0:y1, x0:x0 + 1].mean(axis=1).astype(np.float32)
        rc = im[y0:y1, x1:min(im.shape[1], x1 + 4)].mean(axis=1).astype(np.float32) if x1 + 4 <= im.shape[1] else im[y0:y1, x1 - 1:x1].mean(axis=1).astype(np.float32)
        t = np.linspace(0, 1, x1 - x0)[None, :, None].astype(np.float32)
        reg = lc[:, None, :] * (1 - t) + rc[:, None, :] * t
    else:
        tc = im[max(0, y0 - 4):y0, x0:x1].mean(axis=0).astype(np.float32) if y0 >= 4 else im[y0:y0 + 1, x0:x1].mean(axis=0).astype(np.float32)
        bc = im[y1:min(im.shape[0], y1 + 4), x0:x1].mean(axis=0).astype(np.float32) if y1 + 4 <= im.shape[0] else im[y1 - 1:y1, x0:x1].mean(axis=0).astype(np.float32)
        t = np.linspace(0, 1, y1 - y0)[:, None, None].astype(np.float32)
        reg = tc[None, :, :] * (1 - t) + bc[None, :, :] * t
    if x1 - x0 >= 8 and y1 - y0 >= 8:
        reg = cv2.GaussianBlur(reg, (0, 0), float(sigma))
    reg = reg + 0.5
    out[y0:y1, x0:x1] = np.clip(reg, 0, 255).astype(np.uint8)
    return out


def fit_fill(im, box, ring=14, deg=2, feather=6):
    """用擦除框外圈像素拟合低阶平滑曲面再回填，适合大面积纯暗渐变背景。"""
    x0, y0, x1, y1 = [int(v) for v in box]
    H, W = im.shape[:2]
    ex0, ey0 = max(0, x0 - ring), max(0, y0 - ring)
    ex1, ey1 = min(W, x1 + ring), min(H, y1 + ring)
    ys, xs = np.mgrid[ey0:ey1, ex0:ex1]
    inner = (xs >= x0) & (xs < x1) & (ys >= y0) & (ys < y1)
    ring_mask = ~inner
    ry, rx = ys[ring_mask], xs[ring_mask]
    cols = im[ry, rx].astype(np.float32)
    u = (rx - x0) / max(1, (x1 - x0)); v = (ry - y0) / max(1, (y1 - y0))
    def basis(uu, vv):
        if deg == 1:
            return np.stack([np.ones_like(uu), uu, vv], axis=1)
        return np.stack([np.ones_like(uu), uu, vv, uu * uu, uu * vv, vv * vv], axis=1)
    A = basis(u, v)
    keep = np.ones(len(rx), bool)
    # 排除亮色干扰（月桂/描边等）
    lum = cols.mean(axis=1)
    keep &= lum <= np.percentile(lum, 62) + 1.5
    for _ in range(2):
        beta, *_ = np.linalg.lstsq(A[keep], cols[keep], rcond=None)
        res = np.abs(cols - A @ beta).mean(axis=1)
        thr = max(6.0, np.percentile(res[keep], 88) * 1.6)
        keep = keep & (res < thr)
        if keep.sum() < 20:
            keep = lum <= np.percentile(lum, 62) + 1.5
            break
    gy, gx = np.mgrid[y0:y1, x0:x1]
    gu = (gx - x0) / max(1, (x1 - x0)); gv = (gy - y0) / max(1, (y1 - y0))
    pred = (basis(gu.ravel(), gv.ravel()) @ beta).reshape(y1 - y0, x1 - x0, 3)
    # 边缘羽化
    dx = np.minimum(np.arange(x1 - x0), np.arange(x1 - x0)[::-1]).astype(np.float32)
    dy = np.minimum(np.arange(y1 - y0), np.arange(y1 - y0)[::-1]).astype(np.float32)
    d = np.minimum(dx[None, :], dy[:, None])
    a = np.clip(d / max(1.0, float(feather)), 0, 1)[..., None]
    out = im.copy()
    orig = im[y0:y1, x0:x1].astype(np.float32)
    out[y0:y1, x0:x1] = np.clip(orig * (1 - a) + pred * a, 0, 255).astype(np.uint8)
    return out


def fill_dark(im, box, color=(5, 5, 5)):
    x0, y0, x1, y1 = [int(v) for v in box]
    im[y0:y1, x0:x1] = color


def lum_rgba(bgr, thr=3, floor=0.0):
    """把黑底上的元素转为 RGBA：alpha=max(rgb)/255，叠在黑色上视觉等同原图。"""
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB).astype(np.float32)
    mx = rgb.max(axis=2)
    alpha = np.clip((mx - thr) / (255.0 - thr), 0, 1)
    alpha = np.maximum(alpha, floor)
    safe = np.maximum(mx, 1.0)
    # 预乘转直通：最终颜色 = 原图/alpha，叠黑恢复原图
    out = np.zeros_like(rgb)
    mask = alpha > 0.004
    out[mask] = np.clip(rgb[mask] * 255.0 / safe[mask][:, None], 0, 255)
    rgba = np.dstack([out, alpha * 255.0]).astype(np.uint8)
    return Image.fromarray(rgba, 'RGBA')



def tab_rgba(bgr):
    """页签切图：本体保持原图不透明（含选中态黑色文字），仅外侧保留柔光。"""
    from PIL import ImageDraw
    TW, TH = 332, 116
    SS = 4
    mask = Image.new('L', (TW * SS, TH * SS), 0)
    ImageDraw.Draw(mask).rounded_rectangle([18 * SS, 12 * SS, 313 * SS, 104 * SS], radius=24 * SS, fill=255)
    body = np.array(mask.resize((TW, TH), Image.LANCZOS)).astype(np.float32) / 255.0
    near = cv2.dilate((body > 0.02).astype(np.uint8), np.ones((13, 13), np.uint8)).astype(np.float32)
    near = cv2.GaussianBlur(near, (0, 0), 3.0)
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB).astype(np.float32)
    mx = rgb.max(axis=2)
    glow_a = np.clip((mx - 14) / 241.0, 0, 1) * near
    glow_rgb = np.zeros_like(rgb)
    safe = np.maximum(mx, 1)
    msk = mx > 1
    glow_rgb[msk] = np.clip(rgb[msk] * 255.0 / safe[msk][:, None], 0, 255)
    a = body + (1 - body) * glow_a
    out = np.zeros_like(rgb)
    m = body > 0
    out[m] = rgb[m]
    m2 = (body <= 0) & (glow_a > 0.004)
    out[m2] = glow_rgb[m2]
    return Image.fromarray(np.dstack([np.clip(out, 0, 255), np.clip(a * 255, 0, 255)]).astype(np.uint8), 'RGBA')

def save_png(img, name, meta=True):
    path = os.path.join(OUT, name)
    img.save(path)
    if meta:
        write_png_meta(path, img.size)
    return path


def write_png_meta(path, size):
    meta_path = path + '.meta'
    w, h = size
    tex_uuid = uid('tex:' + os.path.basename(path))
    sf_uuid = uid('sf:' + os.path.basename(path))
    if os.path.exists(meta_path):
        try:
            old = json.load(open(meta_path))
            tex_uuid = old.get('uuid', tex_uuid)
            for k, v in (old.get('subMetas') or {}).items():
                sf_uuid = v.get('uuid', sf_uuid)
        except Exception:
            pass
    stem = os.path.splitext(os.path.basename(path))[0]
    meta = {
        'ver': '2.3.7', 'uuid': tex_uuid, 'importer': 'texture', 'type': 'sprite',
        'wrapMode': 'clamp', 'filterMode': 'bilinear', 'premultiplyAlpha': False,
        'genMipmaps': False, 'packable': False, 'width': w, 'height': h,
        'platformSettings': {},
        'subMetas': {stem: {
            'ver': '1.0.6', 'uuid': sf_uuid, 'importer': 'sprite-frame',
            'rawTextureUuid': tex_uuid, 'trimType': 'none', 'trimThreshold': 1,
            'rotated': False, 'offsetX': 0, 'offsetY': 0, 'trimX': 0, 'trimY': 0,
            'width': w, 'height': h, 'rawWidth': w, 'rawHeight': h,
            'borderTop': 0, 'borderBottom': 0, 'borderLeft': 0, 'borderRight': 0,
            'subMetas': {}
        }}
    }
    json.dump(meta, open(meta_path, 'w'), ensure_ascii=False, indent=2)
    return tex_uuid, sf_uuid


def folder_meta():
    p = OUT + '.meta'
    if not os.path.exists(p):
        meta = {'ver': '1.1.3', 'uuid': uid('folder:81-jackpot-panel-v42'), 'importer': 'folder',
                'isBundle': False, 'bundleName': '', 'priority': 1, 'compressionType': {},
                'optimizeHotUpdate': {}, 'inlineSpriteFrames': {}, 'isRemoteBundle': {}, 'subMetas': {}}
        json.dump(meta, open(p, 'w'), ensure_ascii=False, indent=2)


# ----------------------------------------------------------------------------
# 1. 主面板底：取当前奖池图（竖版最高）外框、顶部铭牌、关闭按钮；内部全部清理为纯暗底
# ----------------------------------------------------------------------------
def build_panel_bg():
    im = load_src(1)  # 01 奖池
    H, W = im.shape[:2]
    # 清理内部区域为暗色渐变（保留边框、顶部 NG POKER 铭牌、关闭按钮）
    base = np.zeros_like(im)
    yy, xx = np.mgrid[0:H, 0:W]
    # 极暗底 + 左上淡灰蓝斜向反光 + 右下淡红反光
    base[:] = (4, 4, 4)  # BGR
    diag = np.clip(1.0 - (xx * 0.55 + yy * 0.25) / 560.0, 0, 1) ** 2
    base[..., 0] += (diag * 6).astype(np.uint8)
    base[..., 1] += (diag * 7).astype(np.uint8)
    base[..., 2] += (diag * 8).astype(np.uint8)
    red = np.exp(-(((xx - 1000) / 150.0) ** 2 + ((yy - 1290) / 135.0) ** 2)) * 34
    base[..., 2] += red.astype(np.uint8)
    # 内部矩形（圆角）遮罩，避开关闭按钮区域
    mask = np.zeros((H, W), np.uint8)
    cv2.rectangle(mask, (47, 116), (1044, 1368), 255, -1)
    out = im.copy()
    out[mask > 0] = base[mask > 0]
    # 给背景做透明度：内部圆角遮罩全不透明；外部靠原图亮度做透明
    rgb = cv2.cvtColor(out, cv2.COLOR_BGR2RGB).astype(np.float32)
    mx = rgb.max(axis=2)
    alpha = np.clip((mx - 3) / 252.0, 0, 1)
    alpha[mask > 0] = 1.0
    safe = np.maximum(mx, 1.0)
    col = np.zeros_like(rgb)
    m = alpha > 0.004
    col[m] = np.clip(rgb[m] * 255.0 / safe[m][:, None], 0, 255)
    # 内部遮罩区域保留真实颜色
    col[mask > 0] = rgb[mask > 0]
    rgba = np.dstack([col, alpha * 255]).astype(np.uint8)
    return Image.fromarray(rgba, 'RGBA')


# ----------------------------------------------------------------------------
# 2. 金色数字 BMFont（Times New Roman Bold 逐字切割 + 金属金渐变/描边）
# ----------------------------------------------------------------------------
FONT_PATH = '/System/Library/Fonts/Supplemental/Times New Roman Bold.ttf'
FONT_SIZE = 128
GLYPH_H = 112
GLYPH_BASE = 92
GLYPH_PAD = 5
TRACK_GAP = 9
STOPS = [(0.0, (255, 251, 230)), (0.10, (255, 243, 191)), (0.25, (253, 217, 124)),
         (0.45, (252, 198, 90)), (0.62, (243, 170, 48)), (0.80, (242, 162, 28)),
         (0.92, (249, 195, 62)), (1.0, (255, 228, 140))]
CHARS = list('0123456789,.%+-') + ['—']


def build_gradient_lut(n=256):
    ys = np.linspace(0, 1, n)
    cols = []
    for t in ys:
        for i in range(len(STOPS) - 1):
            a, ca = STOPS[i]
            b, cb = STOPS[i + 1]
            if a <= t <= b:
                k = (t - a) / (b - a)
                cols.append([ca[j] + (cb[j] - ca[j]) * k for j in range(3)])
                break
    return np.array(cols, np.float32)


GRAD = build_gradient_lut()


def glyph_image(ch):
    f = ImageFont.truetype(FONT_PATH, FONT_SIZE)
    W, Hc = 360, 320
    tmp = Image.new('L', (W, Hc), 0)
    d = ImageDraw.Draw(tmp)
    bx, by = 80, 180
    d.text((bx, by), ch, font=f, fill=255, anchor='ls')
    a = np.array(tmp, np.float32) / 255.0
    ys, xs = np.where(a > 0.01)
    if len(xs) == 0:
        raise RuntimeError('empty glyph ' + ch)
    x0, x1 = xs.min(), xs.max() + 1
    # 放到固定高度画布，保持基线一致
    ink = a[:, x0:x1]
    H = GLYPH_H
    canvas = np.zeros((H, ink.shape[1]), np.float32)
    off = GLYPH_BASE - by
    src_y0 = max(0, -off)
    dst_y0 = max(0, off)
    hh = min(H - dst_y0, Hc - src_y0, H)
    canvas[dst_y0:dst_y0 + hh] = ink[src_y0:src_y0 + hh]
    # 加左右透明留边，避免描边被裁切
    canvas = np.pad(canvas, ((0, 0), (GLYPH_PAD, GLYPH_PAD)), mode='constant')
    H, Wt = canvas.shape
    # 外描边 + 柔和阴影
    mask = (canvas > 0.04).astype(np.float32)
    outline = cv2.dilate(mask, np.ones((5, 5), np.uint8))
    shadow = cv2.GaussianBlur(np.roll(cv2.dilate(mask, np.ones((7, 7), np.uint8)), 4, axis=0), (0, 0), 2.4)
    gy = np.where((mask > 0).any(axis=1))[0]
    top, bot = gy.min(), gy.max()
    gi = np.clip((np.arange(H) - top) / max(1, bot - top) * (len(GRAD) - 1), 0, len(GRAD) - 1).astype(int)
    fill = GRAD[gi][:, None, :] / 255.0
    # 高光浮雕
    blur = cv2.GaussianBlur(canvas, (0, 0), 1.1)
    edge = (canvas - blur)[..., None]
    rgb = np.clip(fill + edge * 0.85, 0, 1)
    # 合成 RGBA（直通颜色）
    out = np.zeros((H, Wt, 4), np.float32)
    sa = np.clip(shadow * 0.78, 0, 1) * (1 - canvas)
    out[..., 3] = sa
    oa = np.clip(outline - canvas, 0, 1) * 0.92
    oc = np.array([46, 25, 4], np.float32) / 255.0
    out[..., :3] = out[..., :3] * (1 - oa[..., None]) + oc * oa[..., None]
    out[..., 3] = out[..., 3] * (1 - oa) + oa
    out[..., :3] = out[..., :3] * (1 - canvas[..., None]) + rgb * canvas[..., None]
    out[..., 3] = out[..., 3] * (1 - canvas) + canvas
    return (np.clip(out, 0, 1) * 255).astype(np.uint8), int(round((x1 - x0) + TRACK_GAP))


def build_digits():
    glyphs = []
    atlas_h = GLYPH_H
    x = 0
    for ch in CHARS:
        rgba, adv = glyph_image(ch)
        w = rgba.shape[1]
        glyphs.append((ch, rgba, x, w, adv))
        x += w + 2
    atlas_w = x
    atlas = np.zeros((atlas_h, atlas_w, 4), np.uint8)
    for ch, rgba, gx, w, adv in glyphs:
        atlas[:, gx:gx + w] = rgba
    img = Image.fromarray(atlas, 'RGBA')
    save_png(img, 'jp_digits.png')
    lines = ['info face="Jackpot Panel Digits V42" size=%d bold=1 italic=0 unicode=1 stretchH=100 smooth=1 aa=1 padding=0,0,0,0 spacing=0,0' % GLYPH_H,
             'common lineHeight=%d base=%d scaleW=%d scaleH=%d pages=1 packed=0' % (GLYPH_H, GLYPH_BASE, atlas_w, atlas_h),
             'page id=0 file="jp_digits.png"',
             'chars count=%d' % len(glyphs)]
    for ch, rgba, gx, w, adv in glyphs:
        lines.append('char id=%d x=%d y=0 width=%d height=%d xoffset=0 yoffset=0 xadvance=%d page=0 chnl=15' % (ord(ch), gx, w, GLYPH_H, adv))
    fnt_path = os.path.join(OUT, 'jp_digits.fnt')
    open(fnt_path, 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
    # fnt meta
    meta_path = fnt_path + '.meta'
    tex_meta = json.load(open(os.path.join(OUT, 'jp_digits.png.meta')))
    tex_uuid = tex_meta['uuid']
    fnt_uuid = uid('fnt:jp_digits.fnt')
    json.dump({'ver': '2.1.2', 'uuid': fnt_uuid, 'importer': 'bitmap-font', 'textureUuid': tex_uuid,
               'fontSize': GLYPH_H, 'subMetas': {}}, open(meta_path, 'w'), ensure_ascii=False, indent=2)
    return {ch: (rgba, adv) for ch, rgba, gx, w, adv in glyphs}


# ----------------------------------------------------------------------------
# 3. 各部件切图
# ----------------------------------------------------------------------------
def build_assets():
    folder_meta()
    out = {}
    im0 = load_src(0)  # 总览
    im1 = load_src(1)  # 奖池
    im2 = load_src(2)  # 记录

    # 主面板
    save_png(build_panel_bg(), 'jp_panel_bg.png')
    # 压暗遮罩（纯黑 82%）
    dim = np.zeros((16, 16, 4), np.uint8)
    dim[..., 3] = 210
    save_png(Image.fromarray(dim, 'RGBA'), 'jp_dim.png')

    # 标题（总览/奖池图基本一致，取奖池图）
    title = lum_rgba(crop(im1, (270, 112, 825, 292)))
    save_png(title, 'jp_title.png')
    out['title'] = (270, 112, title)

    # 关闭按钮
    close = lum_rgba(crop(im1, (945, 35, 1088, 185)))
    save_png(close, 'jp_close.png')
    out['close'] = (945, 35, close)

    # 6 个底部页签：固定裁切框 332x116（含发光），由各页选中/未选中提取
    tab_centers = {0: {0: (221, 334), 1: (545, 334), 2: (869, 334)},
                   1: {0: (224, 343), 1: (547, 343), 2: (867, 343)},
                   2: {0: (220, 350), 1: (543, 350), 2: (869, 350)}}
    TW, TH = 332, 116
    for ti in range(3):
        for state in ['off', 'on']:
            src_idx = ti if state == 'on' else (ti + 1) % 3
            src = [im0, im1, im2][src_idx]
            cx, cy = tab_centers[src_idx][ti]
            box = (cx - TW // 2, cy - TH // 2, cx + TW // 2, cy + TH // 2)
            tile = tab_rgba(crop(src, box))
            save_png(tile, 'jp_tab_%d_%s.png' % (ti, state))

    # ---------------- 总览页 ----------------
    # 顶部主卡：擦除动态金额 61,020
    hero0 = fit_fill(im0.copy(), (553, 527, 907, 648), ring=12, deg=2, feather=2)
    save_png(lum_rgba(crop(hero0, (52, 395, 1038, 700))), 'jp_hero_overview.png')
    out['hero_overview'] = (52, 395, 986, 305)
    # 分节标题
    sec0 = lum_rgba(crop(im0, (115, 690, 985, 778)))
    save_png(sec0, 'jp_section_overview.png')
    out['section_overview'] = (115, 690, sec0)
    # 6 个档位格子：擦除动态金额
    cell_boxes = [
        (52, 780, 544, 888), (547, 780, 1040, 888),
        (52, 889, 544, 997), (547, 889, 1040, 997),
        (52, 997, 544, 1105), (547, 997, 1040, 1105),
    ]
    erase_boxes = [
        (350, 801, 496, 865), (842, 801, 994, 865),
        (326, 909, 498, 974), (822, 909, 996, 974),
        (326, 1019, 502, 1085), (896, 1019, 1002, 1085),
    ]
    for i in range(6):
        c = erase(im0.copy(), erase_boxes[i], 8)
        tile = lum_rgba(crop(c, cell_boxes[i]))
        save_png(tile, 'jp_tier_%d.png' % i)
    out['tier_boxes'] = cell_boxes
    # 底部规则卡
    rule0 = lum_rgba(crop(im0, (52, 1112, 1038, 1336)))
    save_png(rule0, 'jp_rule_overview.png')
    out['rule_overview'] = (52, 1112, rule0)

    # ---------------- 当前奖池页 ----------------
    # 主卡：擦除 30,020 与 底皮 20/40
    hero1 = fit_fill(im1.copy(), (538, 560, 862, 668), ring=12, deg=2, feather=2)
    hero1 = fit_fill(hero1, (622, 520, 768, 551), ring=8, deg=1, feather=2)
    save_png(lum_rgba(crop(hero1, (52, 398, 1038, 692))), 'jp_hero_current.png')
    out['hero_current'] = (52, 398, 986, 294)
    sec1 = lum_rgba(crop(im1, (115, 695, 985, 795)))
    save_png(sec1, 'jp_section_current.png')
    out['section_current'] = (115, 695, sec1)
    # 表格外框+表头（清除内部行）
    tbl = im1.copy()
    fill_dark(tbl, (64, 850, 1026, 1208), (7, 6, 5))
    tbl_img = lum_rgba(crop(tbl, (50, 790, 1040, 1224)))
    save_png(tbl_img, 'jp_table_bg_current.png')
    out['table_bg_current'] = (50, 790, tbl_img)
    # 单行底图：取第一行，擦除天皇后与 20%
    row_src = erase(im1.copy(), (130, 866, 225, 912), 8)
    row_src = erase(row_src, (850, 868, 965, 916), 8)
    row_img = lum_rgba(crop(row_src, (62, 856, 1028, 926)))
    save_png(row_img, 'jp_row_bg.png')
    out['row_bg'] = row_img
    # 5 个牌型名称（透明切字）
    name_boxes = [(124, 869, 226, 914), (124, 940, 226, 986), (124, 1011, 226, 1057),
                  (124, 1082, 226, 1128), (124, 1153, 226, 1199)]
    for i, b in enumerate(name_boxes):
        txt = lum_rgba(crop(im1, b))
        save_png(txt, 'jp_hand_%d.png' % i)
    out['hand_boxes'] = name_boxes
    # 底部说明卡
    rule1 = lum_rgba(crop(im1, (52, 1218, 1038, 1368)))
    save_png(rule1, 'jp_rule_current.png')
    out['rule_current'] = (52, 1218, rule1)

    # ---------------- 奖池记录页 ----------------
    # 主卡：擦除 暂无赢家 与 小胶囊内的横线；保留“获奖金额”和空白胶囊
    hero2 = fit_fill(im2.copy(), (366, 545, 548, 605), ring=14, deg=2, feather=6)
    hero2 = fit_fill(hero2, (418, 634, 478, 660), ring=10, deg=1, feather=4)
    save_png(lum_rgba(crop(hero2, (52, 424, 1038, 724))), 'jp_hero_record.png')
    out['hero_record'] = (52, 424, 986, 300)
    # “暂无赢家”静态美术字
    no_winner = lum_rgba(crop(im2, (366, 545, 548, 605)))
    save_png(no_winner, 'jp_no_winner.png')
    out['no_winner_box'] = (366, 545, no_winner)
    sec2 = lum_rgba(crop(im2, (115, 728, 985, 805)))
    save_png(sec2, 'jp_section_record.png')
    out['section_record'] = (115, 728, sec2)
    # 表格大底板：清除空状态中心图形与文字，保留表头、筹码、红边
    rtbl = fit_fill(im2.copy(), (228, 952, 862, 1162), ring=18, deg=2, feather=16)
    rtbl_img = lum_rgba(crop(rtbl, (50, 792, 1040, 1372)))
    save_png(rtbl_img, 'jp_record_table_bg.png')
    out['record_table_bg'] = (50, 792, rtbl_img)
    # 空状态图形（NG POKER + 暂无获奖记录 + 月桂 + 横线）
    empty = lum_rgba(crop(im2, (220, 955, 870, 1158)))
    save_png(empty, 'jp_record_empty.png')
    out['record_empty_box'] = (220, 955, empty)

    # 数字图集
    out['glyphs'] = build_digits()
    return out


if __name__ == '__main__':
    build_assets()
    print('assets generated')
