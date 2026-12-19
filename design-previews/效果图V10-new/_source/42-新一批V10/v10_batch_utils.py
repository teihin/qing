# -*- coding: utf-8 -*-
"""新一批 8 张效果图（IMG_5063/65/66/67/68/69/70/72）落地公共工具。
设计稿 851x1849 按 750x1624 逻辑映射（x*750/851, y*1624/1849，近似统一 0.88）。
"""
import os, json
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = "/Volumes/SSD/qing"
DL = "/Users/yy/Downloads"
OUT = os.path.join(ROOT, "assets/V10/42-新一批")
os.makedirs(OUT, exist_ok=True)
W, H = 750, 1624
S = 2
FONT = os.path.join(ROOT, "assets/font/PingFF.ttf")
FONT_BOLD = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"

def font(sz, bold=False):
    return ImageFont.truetype(FONT_BOLD if bold else FONT, int(round(sz * S)))

def load_design(code):
    """返回 2x 逻辑画布（1500x3248）的设计图 RGBA。"""
    im = Image.open(os.path.join(DL, code + ".PNG")).convert("RGB").resize((W * S, H * S), Image.LANCZOS)
    return im.convert("RGBA")

def px(v): return int(round(v * S))
def box2(b):
    return tuple(px(v) for v in b)

def crop(im, box):
    return im.crop(box2(box))

def inpaint_h(im, box, src_l=None, src_r=None):
    """水平线性插值擦除 box（逻辑坐标）内文字/内容；src_l/src_r 可取框外采样列（逻辑 x）。"""
    a = np.array(im)
    x0, y0, x1, y1 = box2(box)
    sl = px(src_l) if src_l is not None else max(0, x0 - px(3))
    sr = px(src_r) if src_r is not None else min(a.shape[1] - 1, x1 + px(3))
    sl = max(0, min(a.shape[1] - 1, sl)); sr = max(0, min(a.shape[1] - 1, sr))
    for y in range(y0, y1):
        c0 = a[y, sl, :3].astype(np.float32); c1 = a[y, sr, :3].astype(np.float32)
        for x in range(x0, x1):
            t = (x - sl) / max(1, sr - sl)
            a[y, x, :3] = np.clip(c0 * (1 - t) + c1 * t, 0, 255).astype(np.uint8)
    return Image.fromarray(a, "RGBA")

def inpaint_v(im, box, src_t=None, src_b=None):
    a = np.array(im)
    x0, y0, x1, y1 = box2(box)
    st = px(src_t) if src_t is not None else max(0, y0 - px(3))
    sb = px(src_b) if src_b is not None else min(a.shape[0] - 1, y1 + px(3))
    for x in range(x0, x1):
        c0 = a[st, x, :3].astype(np.float32); c1 = a[sb, x, :3].astype(np.float32)
        for y in range(y0, y1):
            t = (y - st) / max(1, sb - st)
            a[y, x, :3] = np.clip(c0 * (1 - t) + c1 * t, 0, 255).astype(np.uint8)
    return Image.fromarray(a, "RGBA")

def fill_blur(im, box, src_box):
    """用 src_box 区域模糊放大填充 box（逻辑坐标），用于抹掉列表行区等。"""
    a = np.array(im)
    x0, y0, x1, y1 = box2(box)
    sx0, sy0, sx1, sy1 = box2(src_box)
    patch = Image.fromarray(a[sy0:sy1, sx0:sx1]).resize((x1 - x0, y1 - y0), Image.LANCZOS)
    # 边缘羽化 mask
    mask = Image.new("L", (x1 - x0, y1 - y0), 255)
    im.paste(patch, (x0, y0), mask)
    return im

def overwrite_png(path, im):
    """覆盖已有 png 并同步 meta 宽高，保留 UUID/SpriteFrame。"""
    im.save(path)
    meta_p = path + ".meta"
    if os.path.exists(meta_p):
        m = json.load(open(meta_p, encoding="utf-8"))
        w, h = im.size
        m["width"] = w; m["height"] = h
        for sub in m.get("subMetas", {}).values():
            if isinstance(sub, dict):
                sub["width"] = w; sub["height"] = h; sub["rawWidth"] = w; sub["rawHeight"] = h
        json.dump(m, open(meta_p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("overwrite", os.path.relpath(path, ROOT), im.size)

def to2(im_logical):
    """若按逻辑尺寸绘制，放大到 2x 输出。"""
    return im_logical.resize((im_logical.width * S, im_logical.height * S), Image.LANCZOS)

import uuid as _uuid
_TPL_META = os.path.join(ROOT, "assets/V10/22-带入积分/buyin_panel_v10.png.meta")

def make_asset(name, im, subdir=None):
    """新建 png + meta（复制模板 meta 结构），返回 {uuid, sf}。"""
    outdir = subdir or OUT
    os.makedirs(outdir, exist_ok=True)
    png = os.path.join(outdir, name + ".png")
    meta_p = png + ".meta"
    im.save(png)
    w, h = im.size
    if os.path.exists(meta_p):
        m = json.load(open(meta_p, encoding="utf-8"))
    else:
        tpl = json.load(open(_TPL_META, encoding="utf-8"))
        tpl["uuid"] = str(_uuid.uuid4())
        first_k = list(tpl["subMetas"].keys())[0]
        sub = tpl["subMetas"][first_k]
        sub["uuid"] = str(_uuid.uuid4())
        tpl["subMetas"] = {name: sub}
        m = tpl
    m["width"] = w; m["height"] = h
    sub = list(m["subMetas"].values())[0]
    sub["width"] = w; sub["height"] = h; sub["rawWidth"] = w; sub["rawHeight"] = h
    sub["rawTextureUuid"] = m["uuid"]
    # 保证 subMeta key 与文件名一致
    if list(m["subMetas"].keys())[0] != name:
        m["subMetas"] = {name: sub}
    json.dump(m, open(meta_p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("asset", name, (w, h))
    return {"uuid": m["uuid"], "sf": sub["uuid"]}

def inpaint_v_smooth(im, box, pad=4):
    """逐列在 box 上/下干净行之间纵向线性插值，自然抹掉内容，边界取邻近行避免色块/黑线。"""
    a = np.array(im).astype(np.float32)
    h, w = a.shape[:2]
    x0, y0, x1, y1 = box2(box)
    p = px(pad)
    st = max(0, y0 - p); sb = min(h - 1, y1 + p)
    ct = a[max(0, st - 2):st, x0:x1, :3].mean(axis=0)
    cb = a[sb:min(h, sb + 2), x0:x1, :3].mean(axis=0)
    n = y1 - y0
    for y in range(y0, y1):
        t = (y - y0 + 1) / max(1, n + 2 * p)
        a[y, x0:x1, :3] = np.clip(ct * (1 - t) + cb * t, 0, 255)
    return Image.fromarray(a.astype(np.uint8), "RGBA")

def clean_h_avg(im, box, pad=6, feather=2):
    """逐行用 box 左右紧邻的干净列均值横向线性插值，抹掉数字/文字并保留横向玻璃渐变与高光带。"""
    a = np.array(im).astype(np.float32)
    orig = a.copy()
    h, w = a.shape[:2]
    x0, y0, x1, y1 = [px(v) for v in box]
    p = px(pad)
    l = max(0, x0 - p); r = min(w, x1 + p)
    for y in range(y0, y1):
        c0 = a[y, l:x0, :3].mean(axis=0)
        c1 = a[y, x1:r, :3].mean(axis=0)
        n = x1 - x0
        for x in range(x0, x1):
            t = (x - x0) / max(1, n - 1)
            a[y, x, :3] = np.clip(c0 * (1 - t) + c1 * t, 0, 255)
    f = px(feather)
    for d in range(f):
        t = (d + 1) / (f + 1)
        yt, yb = y0 + d, y1 - 1 - d
        a[yt, x0:x1, :3] = orig[yt, x0:x1, :3] * (1 - t) + a[yt, x0:x1, :3] * t
        a[yb, x0:x1, :3] = orig[yb, x0:x1, :3] * (1 - t) + a[yb, x0:x1, :3] * t
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")

def inpaint_h_smooth(im, box, pad=6):
    """逐行用 box 左右紧邻干净列均值横向插值，保留纵向玻璃渐变，边界连续无色块。"""
    a = np.array(im).astype(np.float32)
    h, w = a.shape[:2]
    x0, y0, x1, y1 = box2(box)
    p = px(pad)
    l = max(0, x0 - p); r = min(w, x1 + p)
    for y in range(y0, y1):
        c0 = a[y, l:x0, :3].mean(axis=0)
        c1 = a[y, x1:r, :3].mean(axis=0)
        n = x1 - x0
        for x in range(x0, x1):
            t = (x - x0 + 0.5) / max(1, n)
            a[y, x, :3] = np.clip(c0 * (1 - t) + c1 * t, 0, 255)
    return Image.fromarray(a.astype(np.uint8), "RGBA")
