# -*- coding: utf-8 -*-
"""按 prefab 实际坐标/切图合成 35~38 四套 V10 重设计落地预览（750×1624 与 750×1334）。"""
import os, json, glob, shutil
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = "/Volumes/SSD/qing"
V10 = os.path.join(ROOT, "design-previews/效果图V10-new")
FONT = os.path.join(ROOT, "assets/font/PingFF.ttf")

# sf uuid -> png
SF2PNG = {}
for meta in glob.glob(os.path.join(ROOT, "assets/**/*.png.meta"), recursive=True):
    try:
        d = json.load(open(meta, encoding="utf-8"))
    except Exception:
        continue
    for sm in d.get("subMetas", {}).values():
        if sm.get("importer") == "sprite-frame":
            SF2PNG[sm["uuid"]] = meta[:-5]

BG = os.path.join(V10, "15-牌局设置/03-红色桌面.png")


def make_bg(H, dark=0.42, blur=3.5):
    im = Image.open(BG).convert("RGB")
    # 以 750 宽为基准缩放/裁切到 H
    if H == 1624:
        base = im
    else:
        # 居中裁切高度
        top = (1624 - H) // 2
        base = im.crop((0, top, 750, top + H))
    base = base.filter(ImageFilter.GaussianBlur(blur))
    arr = np.array(base).astype(np.float32) * dark
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).convert("RGBA")


def load_asset(sf, w, h):
    p = SF2PNG.get(sf)
    if not p or not os.path.exists(p):
        return None
    im = Image.open(p).convert("RGBA")
    tw, th = max(1, int(round(w * 2))), max(1, int(round(h * 2)))
    if im.size != (tw, th):
        im = im.resize((tw, th), Image.LANCZOS)
    return im


class Renderer:
    def __init__(self, data, root_idx, H):
        self.d = data; self.H = H; self.W = 750; self.S = 2
        self.cv = make_bg(H).resize((self.W * 2, H * 2), Image.LANCZOS)

    def P(self, x, y):
        return (self.W / 2 + x) * self.S, (self.H / 2 - y) * self.S

    def render(self, idx, parent_xy=(0, 0), inherited_op=255, skip_names=("mask", "V8遮罩")):
        d = self.d; n = d[idx]
        if not n.get("_active", True):
            return
        if n.get("_name") in skip_names or n.get("_name") == "Fill":
            return
        tr = n["_trs"]["array"]
        x = parent_xy[0] + tr[0]; y = parent_xy[1] + tr[1]
        op = n.get("_opacity", 255) * inherited_op / 255.0
        w = n["_contentSize"]["width"]; h = n["_contentSize"]["height"]
        an = n.get("_anchorPoint", {"x": 0.5, "y": 0.5}); ax, ay = an.get("x", 0.5), an.get("y", 0.5)
        for c in n.get("_components", []):
            co = d[c["__id__"]]; t = co["__type__"]
            if t == "cc.Sprite":
                sf = (co.get("_spriteFrame") or {}).get("__uuid__")
                if not sf: continue
                im = load_asset(sf, w, h)
                if im is None: continue
                if op < 254:
                    a = np.array(im.getchannel("A"), dtype=np.float32) * op / 255.0
                    im.putalpha(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)))
                cx, cy = self.P(x, y)
                px = int(round(cx - ax * w * self.S)); py = int(round(cy - (1 - ay) * h * self.S))
                # alpha_composite 需要非负坐标，裁剪
                x0, y0 = max(0, px), max(0, py); x1, y1 = min(self.cv.width, px + im.width), min(self.cv.height, py + im.height)
                if x1 > x0 and y1 > y0:
                    self.cv.alpha_composite(im.crop((x0 - px, y0 - py, x1 - px, y1 - py)), (x0, y0))
            elif t == "cc.Label":
                s = co.get("_N$string", co.get("_string", ""))
                ov = self.label_overrides.get((n.get("_name"), idx)) if hasattr(self, "label_overrides") else None
                if ov is not None: s = ov
                if not s: continue
                fs = co.get("_fontSize", 30); lh = co.get("_lineHeight", fs + 2)
                col = n.get("_color", {"r": 255, "g": 255, "b": 255, "a": 255})
                align = co.get("_N$horizontalAlign", 1)
                wrap = co.get("_enableWrapText", False); overflow = co.get("_N$overflow", 2)
                self.draw_label(s, x, y, w, h, ax, ay, fs, lh, (col["r"], col["g"], col["b"], int(col["a"] * op / 255.0)), align, wrap and overflow == 3)
        for c in n.get("_children", []):
            self.render(c["__id__"], (x, y), op)

    def draw_label(self, s, x, y, w, h, ax, ay, fs, lh, col, align, wrap_resize):
        f = ImageFont.truetype(FONT, int(round(fs * self.S)))
        lines = []
        for para in s.split("\n"):
            if not wrap_resize:
                lines.append(para); continue
            cur = ""
            for ch in para:
                if f.getlength(cur + ch) / self.S > w and cur:
                    lines.append(cur); cur = ch
                else:
                    cur += ch
            lines.append(cur)
        lay = Image.new("RGBA", self.cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
        total_h = lh * len(lines)
        cx, cy = self.P(x, y)
        # 节点区域
        left = cx - ax * w * self.S; top = cy - (1 - ay) * h * self.S
        block_top = top + (h * self.S - total_h * self.S) / 2
        for i, line in enumerate(lines):
            ly = block_top + (i + 0.5) * lh * self.S
            if align == 0: lx = left; anchor = "lm"
            elif align == 2: lx = left + w * self.S; anchor = "rm"
            else: lx = left + w * self.S / 2; anchor = "mm"
            # 阴影
            d.text((lx, ly + 2), line, font=f, fill=(24, 8, 8, 190), anchor=anchor)
            d.text((lx, ly), line, font=f, fill=col, anchor=anchor)
        self.cv.alpha_composite(lay)


def render_panel_root(name, H, overrides=None):
    p = json.load(open(os.path.join(ROOT, "assets/resources/UI/panelGameView.prefab"), encoding="utf-8"))
    def find(i, nm):
        if p[i].get("_name") == nm: return i
        for c in p[i].get("_children", []):
            z = find(c["__id__"], nm)
            if z is not None: return z
    root = find(1, name)
    p[root]['_active'] = True
    R = Renderer(p, root, H)
    R.label_overrides = overrides or {}
    R.render(root)
    return R.cv.resize((750, H), Image.LANCZOS)


def render_msg(H, text):
    p = json.load(open(os.path.join(ROOT, "assets/resources/UI/panelMsgView.prefab"), encoding="utf-8"))
    p[1]['_trs']['array'][0] = 0.0; p[1]['_trs']['array'][1] = 0.0
    R = Renderer(p, 1, H)
    R.label_overrides = {("msg", 11): text}
    R.render(1)
    return R.cv.resize((750, H), Image.LANCZOS)


os.makedirs(os.path.join(V10, "35-牌局设置V10"), exist_ok=True)
# --- 5053 牌局设置 ---
render_panel_root("系统设置", 1624).save(os.path.join(V10, "35-牌局设置V10/02-实机落地-1624.png"))
render_panel_root("系统设置", 1334).save(os.path.join(V10, "35-牌局设置V10/03-实机落地-1334.png"))
# --- 5052 补芒果 ---
render_panel_root("芒果提示", 1624, {("msg", 3768): "需要补芒 40 分"}).save(os.path.join(V10, "36-补芒提醒V10/02-实机落地-1624.png"))
# --- 5051 带入积分 ---
ov = {("msg", 2995): "1,000", ("已带入", 3026): "1,000", ("gold", 3041): "70,834",
      ("V8最低值", 3067): "1,000", ("V8最高值", 3072): "70,834"}
im = render_panel_root("带入窗口", 1624, ov)
# 预览覆盖：滑杆手柄在最小值位置（运行时由 Slider 组件驱动）
p = json.load(open(os.path.join(ROOT, "assets/resources/UI/panelGameView.prefab"), encoding="utf-8"))
def find(i, nm):
    if p[i].get("_name") == nm: return i
    for c in p[i].get("_children", []):
        z = find(c["__id__"], nm)
        if z is not None: return z
root = find(1, "带入窗口"); slider = find(root, "Slider"); handle = find(slider, "Handle")
R = Renderer(p, root, 1624); R.label_overrides = ov
# 手动按顺序：先渲染 root（不渲染 Handle 也行），再把 handle 放到 x=-252
R.render(root)
hs = find(handle, "Background")
# 重新覆盖 handle 到最小值：清空原 handle 绘制太麻烦，直接把 handle 渲染两次（原 -220 → -252 小偏移），改用重绘：
# 简单起见先生成 R 时修改副本坐标
p2 = json.loads(json.dumps(p))
def find2(i, nm):
    if p2[i].get("_name") == nm: return i
    for c in p2[i].get("_children", []):
        z = find2(c["__id__"], nm)
        if z is not None: return z
r2 = find2(1, "带入窗口"); p2[r2]['_active'] = True; sl2 = find2(r2, "Slider"); h2 = find2(sl2, "Handle")
p2[h2]["_trs"]["array"][0] = -252.0  # 与引擎 progress=0 一致
R2 = Renderer(p2, r2, 1624); R2.label_overrides = ov; R2.render(r2)
im = R2.cv.resize((750, 1624), Image.LANCZOS)
im.save(os.path.join(V10, "37-带入积分V10/02-实机落地-1624.png"))
# 1334
R3 = Renderer(p2, r2, 1334); R3.label_overrides = ov; R3.render(r2)
R3.cv.resize((750, 1334), Image.LANCZOS).save(os.path.join(V10, "37-带入积分V10/03-实机落地-1334.png"))
# --- 5050 弹窗提醒 ---
render_msg(1624, "留座限时3分钟，超时未回坐\n将按逃跑结算；牌局结束后开始留坐！").save(os.path.join(V10, "38-弹窗提醒V10/02-实机落地-1624.png"))
print("previews done")
