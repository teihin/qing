# -*- coding: utf-8 -*-
"""牌局设置 V10「轻量版」：生成游戏切图（2x，assets/V10/15-牌局设置/）并合成同源效果图 04。
参考 V10 公告弹窗：扁平暗红黑面板 + 细红线框 + 金色角标 + 内层细线框。"""
import os, sys, json, uuid
import numpy as np
from collections import deque
from PIL import Image, ImageDraw, ImageFilter
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import compose_effect as CE

ROOT = "/Volumes/SSD/qing"
OUTDIR = os.path.join(ROOT, "assets/V10/15-牌局设置")
PREV = os.path.join(ROOT, "design-previews/效果图V10-new/15-牌局设置")
TEMPLATE = os.path.join(ROOT, "assets/V10/13-牌局菜单/menu/menu_panel_4.png.meta")
NS = uuid.UUID("6f1e8d1a-4a5b-4c7d-9e8f-20261216cc15")
S = 2
PW, PH = 690, 1035
PX, PY = 30, 294
L, R = 88, 602
W, H = 750, 1624
IDS = {}

os.makedirs(OUTDIR, exist_ok=True)


def write_meta(png_path, name, w, h):
    m = json.load(open(TEMPLATE, encoding="utf-8"))
    u = str(uuid.uuid5(NS, "light:" + name))
    sf = str(uuid.uuid5(NS, "light:" + name + ":sf"))
    m["uuid"] = u; m["width"] = w; m["height"] = h
    tpl = list(m["subMetas"].values())[0]
    tpl["uuid"] = sf; tpl["rawTextureUuid"] = u
    tpl["width"] = w; tpl["height"] = h; tpl["rawWidth"] = w; tpl["rawHeight"] = h
    m["subMetas"] = {name: tpl}
    json.dump(m, open(png_path + ".meta", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    IDS[name] = {"uuid": u, "sf": sf, "w": w, "h": h}


def save_asset(im, name):
    p = os.path.join(OUTDIR, name + ".png")
    im.save(p)
    write_meta(p, name, im.width, im.height)
    return p


def overlay(base, fn, blur=None):
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    fn(ImageDraw.Draw(layer))
    if blur:
        layer = layer.filter(ImageFilter.GaussianBlur(blur))
    base.alpha_composite(layer)


def clean_icon(path):
    """只取最大连通块的外接框（+4px 内边距），去掉 V7 图标右缘的碎屑。"""
    im = Image.open(os.path.join(ROOT, path)).convert("RGBA")
    a = np.array(im)[..., 3]
    m = a > 12
    h, w = m.shape
    seen = np.zeros_like(m, bool)
    best = None
    for y in range(h):
        for x in range(w):
            if m[y, x] and not seen[y, x]:
                q = deque([(y, x)]); seen[y, x] = True
                n = 0; x0 = x1 = x; y0 = y1 = y
                while q:
                    cy, cx = q.popleft(); n += 1
                    x0 = min(x0, cx); x1 = max(x1, cx); y0 = min(y0, cy); y1 = max(y1, cy)
                    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)):
                        ny, nx = cy + dy, cx + dx
                        if 0 <= ny < h and 0 <= nx < w and m[ny, nx] and not seen[ny, nx]:
                            seen[ny, nx] = True; q.append((ny, nx))
                if best is None or n > best[0]:
                    best = (n, x0, y0, x1, y1)
    _, x0, y0, x1, y1 = best
    pad = 4
    return im.crop((max(0, x0 - pad), max(0, y0 - pad), min(w, x1 + 1 + pad), min(h, y1 + 1 + pad)))


# ============================================================
# 1) 弹窗底板 2x：1476x2166（逻辑 738x1083 = 690x1035 面板 + 24 投影留白；标题烘焙）
# ============================================================
OX = OY = 24


def make_panel():
    AW, AH = 1476, 2166
    out = Image.new("RGBA", (AW, AH), (0, 0, 0, 0))
    overlay(out, lambda d: d.rounded_rectangle(((OX + 2) * S, (OY + 8) * S, (OX + PW - 2) * S, (OY + PH + 12) * S),
                                               radius=28 * S, fill=(0, 0, 0, 150)), blur=16 * S)
    pw2, ph2 = PW * S, PH * S
    yy, xx = np.mgrid[0:ph2, 0:pw2].astype(np.float64)
    t = yy / (ph2 - 1)
    r = 32 - 15 * t; g = 14 - 6 * t; b = 18 - 7 * t
    glow = np.exp(-(((xx - pw2 / 2) / (pw2 * 0.34)) ** 2 + ((yy - ph2 * 0.02) / (ph2 * 0.11)) ** 2))
    r += glow * 42; g += glow * 6; b += glow * 8
    rng = np.random.default_rng(1216)
    noise = rng.normal(0, 1.5, (ph2, pw2))
    for ch in (r, g, b):
        ch += noise
    base = np.stack([np.clip(r, 0, 255), np.clip(g, 0, 255), np.clip(b, 0, 255)], axis=-1).astype(np.uint8)
    panel = Image.fromarray(base, "RGB").convert("RGBA")
    mask = Image.new("L", (pw2, ph2), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, pw2 - 1, ph2 - 1), radius=28 * S, fill=252)
    panel.putalpha(mask)
    out.alpha_composite(panel, (OX * S, OY * S))

    def decor(d):
        P = lambda u, v: ((OX + u) * S, (OY + v) * S)
        d.rounded_rectangle((*P(1, 1), *P(PW - 1, PH - 1)), radius=28 * S, outline=(196, 92, 74, 225), width=2 * S)
        d.rounded_rectangle((*P(5, 5), *P(PW - 5, PH - 5)), radius=24 * S, outline=(212, 168, 104, 46), width=S)
        bl, bi = 26, 20
        for sx, sy in [(1, 1), (-1, 1), (1, -1), (-1, -1)]:
            ax = bi if sx > 0 else PW - bi
            ay = bi if sy > 0 else PH - bi
            d.line([P(ax, ay + sy * bl), P(ax, ay), P(ax + sx * bl, ay)],
                   fill=(222, 182, 116, 215), width=int(1.8 * S), joint="curve")
        # 内层细线框
        d.rounded_rectangle((*P(34, 118), *P(656, 982)), radius=16 * S,
                            fill=(255, 236, 222, 9), outline=(226, 132, 104, 62), width=int(1.4 * S))
    overlay(out, decor)

    # 标题（烘焙在底部，36 逻辑像素）
    title = CE.gold_text_layer(800, 112, "牌局设置", 34 * S, spacing=5 * S,
                               top=(255, 247, 233), bot=(238, 214, 176), shadow=True, stroke_w=0)
    cx = PW // 2
    out.alpha_composite(title, ((OX + cx - 200) * S, (OY + 60 - 28) * S))

    def title_decor(d):
        ly = (OY + 94) * S
        lx0 = (OX + cx - 86) * S
        lx1 = (OX + cx + 66) * S
        for i in range(lx1 - lx0):
            tt = i / max(1, lx1 - lx0 - 1)
            a = int(30 + 205 * tt ** 1.6)
            d.line((lx0 + i, ly, lx0 + i + 1, ly), fill=(214, 64, 52, a), width=2)
        d.rectangle(((OX + cx + 76) * S - 7, ly - 7, (OX + cx + 76) * S + 7, ly + 7), fill=(230, 190, 120, 235))
    overlay(out, title_decor)
    return out


save_asset(make_panel(), "settings_panel_light")

# ============================================================
# 2) 分区标题条 2x：1040x88（逻辑 520x44，左端对应面板 L=88）
# ============================================================
def make_header(icon_path, icon_h, text):
    cw, ch = 520 * S, 44 * S
    im = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    ic = clean_icon(icon_path)
    ih = icon_h * S
    iw = int(round(ic.width * ih / ic.height))
    ic = ic.resize((iw, ih), Image.LANCZOS)
    ic.putalpha(ic.split()[3].point(lambda p: int(p * 0.92)))
    im.alpha_composite(ic, (0, int(22 * S - ih / 2)))
    tl = CE.gold_text_layer(800, 152, text, 25 * S, spacing=2 * S,
                            top=(255, 247, 234), bot=(238, 216, 184), shadow=True, stroke_w=0)
    tl = tl.crop(tl.getbbox())
    tx = iw + 12 * S
    im.alpha_composite(tl, (tx, int(22 * S - tl.height / 2)))
    x0 = tx + tl.width + 18 * S
    x1 = 514 * S
    yy_ = 22 * S

    def line(d):
        n = max(1, x1 - x0)
        for i in range(n):
            tt = i / n
            aa = int(110 * (1 - tt) + 25 * tt)
            d.line((x0 + i, yy_, x0 + i + 1, yy_), fill=(206, 170, 112, aa), width=1)
        rr = 4 * S
        d.polygon([(x1, yy_ - rr), (x1 + rr, yy_), (x1, yy_ + rr), (x1 - rr, yy_)], fill=(226, 188, 122, 210))
    overlay(im, line)
    return im


save_asset(make_header("assets/V7/settings_v8_table_icon.png", 30, "选择桌面"), "settings_header_table_light")
save_asset(make_header("assets/V7/settings_v8_back_icon.png", 28, "选择牌背"), "settings_header_back_light")

# ============================================================
# 3) 选中框 2x：桌面 104x166、牌背 144x194（透明中心）
# ============================================================
def make_table_selected():
    iw, ih = 104, 166
    out = Image.new("RGBA", (iw * S, ih * S), (0, 0, 0, 0))
    # 桌面缩略图 94x156 位于 (5,5)
    overlay(out, lambda d: d.rounded_rectangle((2 * S, 2 * S, 102 * S, 164 * S), radius=15 * S,
                                               outline=(236, 178, 108, 150), width=4 * S), blur=5 * S)
    overlay(out, lambda d: d.rounded_rectangle((5 * S, 5 * S, 99 * S, 161 * S), radius=11 * S,
                                               outline=(248, 216, 156, 255), width=int(2.2 * S)))
    badge = CE.check_badge(26 * S)
    out.alpha_composite(badge, ((5 + 94 - 26 + 2) * S, (5 + 156 - 26 + 3) * S))
    return out


save_asset(make_table_selected(), "settings_table_selected_light")


def make_card_selected():
    iw, ih = 144, 194
    out = Image.new("RGBA", (iw * S, ih * S), (0, 0, 0, 0))
    # 牌背 132x182 位于 (6,6)
    overlay(out, lambda d: d.rounded_rectangle((2 * S, 2 * S, 142 * S, 192 * S), radius=13 * S,
                                               outline=(240, 182, 112, 160), width=5 * S), blur=6 * S)
    overlay(out, lambda d: d.rounded_rectangle((6 * S, 6 * S, 137 * S, 187 * S), radius=10 * S,
                                               outline=(250, 220, 162, 255), width=int(2.4 * S)))
    badge = CE.check_badge(28 * S)
    out.alpha_composite(badge, ((6 + 132 - 28 + 3) * S, (6 + 182 - 28 + 4) * S))
    return out


save_asset(make_card_selected(), "settings_card_selected_light")

# ============================================================
# 4) 控制区整图 2x：1028x580（逻辑 514x290；底框+分隔线+图标+文字；开关节点覆盖）
# ============================================================
def make_control():
    bw, bh = R - L, 290
    im = Image.new("RGBA", (bw * S, bh * S), (0, 0, 0, 0))
    overlay(im, lambda d: d.rounded_rectangle((0, 0, bw * S - 1, bh * S - 1), radius=14 * S,
                                              fill=(255, 232, 218, 11), outline=(255, 196, 160, 56), width=int(1.2 * S)))
    dy = 160 * S
    x0, x1 = 30 * S, (bw - 30) * S

    def div(d):
        for i in range(x1 - x0):
            tt = i / max(1, x1 - x0 - 1)
            aa = int(26 + 52 * (4 * tt * (1 - tt)))
            d.line((x0 + i, dy, x0 + i + 1, dy), fill=(222, 180, 126, aa), width=1)
    overlay(im, div)

    def put_icon(path, height, cy):
        ic = clean_icon(path)
        ih = height * S
        iw = int(round(ic.width * ih / ic.height))
        ic = ic.resize((iw, ih), Image.LANCZOS)
        # 统一图标中心在 u=42，纵向在行中心
        im.alpha_composite(ic, (int(42 * S - iw / 2), int(cy * S - ih / 2)))

    r1, r2, r3 = 48, 114, 222
    put_icon("assets/V7/settings_v8_sound_icon.png", 37, r1)
    t = CE.gold_text_layer(440, 72, "游戏音效", 24 * S, spacing=S, top=(247, 237, 224), bot=(218, 198, 172), shadow=True, stroke_w=0)
    t = t.crop(t.getbbox()); im.alpha_composite(t, (76 * S, int(r1 * S - t.height / 2)))
    put_icon("assets/V7/settings_v8_voice_icon.png", 44, r2)
    t = CE.gold_text_layer(440, 72, "语音聊天", 24 * S, spacing=S, top=(247, 237, 224), bot=(218, 198, 172), shadow=True, stroke_w=0)
    t = t.crop(t.getbbox()); im.alpha_composite(t, (76 * S, int(r2 * S - t.height / 2)))
    put_icon("assets/V7/settings_v8_spotlight_icon.png", 44, r3)
    t1 = CE.gold_text_layer(440, 60, "下注聚光灯", 24 * S, spacing=S, top=(247, 237, 224), bot=(218, 198, 172), shadow=True, stroke_w=0)
    t1 = t1.crop(t1.getbbox()); im.alpha_composite(t1, (76 * S, int((r3 - 16) * S - t1.height / 2)))
    t2 = CE.gold_text_layer(520, 48, "聚焦当前操作位置", 17 * S, spacing=S, top=(198, 176, 146), bot=(162, 136, 106), shadow=False, stroke_w=0)
    t2 = t2.crop(t2.getbbox()); im.alpha_composite(t2, (77 * S, int((r3 + 15) * S - t2.height / 2)))
    return im


save_asset(make_control(), "settings_control_box_light")

# ============================================================
# 5) 合成效果图 04（与游戏节点坐标同源）
# ============================================================
canvas = Image.open(os.path.join(PREV, "03-红色桌面.png")).convert("RGBA").resize((W * S, H * S), Image.LANCZOS)
canvas.alpha_composite(Image.new("RGBA", canvas.size, (0, 0, 0, 96)))

def paste_asset(name, cx, cy, w, h):
    im = Image.open(os.path.join(OUTDIR, name + ".png")).convert("RGBA").resize((w * S, h * S), Image.LANCZOS)
    canvas.alpha_composite(im, (int(round(cx * S - w * S / 2)), int(round(cy * S - h * S / 2))))

# 面板（含阴影留白：738x1083，中心与面板中心一致）
paste_asset("settings_panel_light", PX + PW / 2, PY + PH / 2, 738, 1083)

# 关闭按钮：popup_close 92x92 (@2x)
pc = Image.open(os.path.join(ROOT, "assets/V10/07-弹窗/popup_close.png")).convert("RGBA")
canvas.alpha_composite(pc, (int((PX + PW - 34 - 46) * S), int((PY + 34) * S)))

# 分区标题条：左端面板 L=88，中心 y=156/374
paste_asset("settings_header_table_light", PX + L + 260, PY + 156, 520, 44)
paste_asset("settings_header_back_light", PX + L + 260, PY + 374, 520, 44)

# 桌面缩略图
tw, th = 94, 156
gap = (R - L - 5 * tw) / 4.0
ty0 = PY + 180
red_thumb = CE.recolor_blue_to_red(Image.open(os.path.join(ROOT, "assets/V7/settings_v8_table_1.png")))
table_srcs = [red_thumb] + [Image.open(os.path.join(ROOT, f"assets/V7/settings_v8_table_{i}.png")) for i in (1, 2, 3, 4)]
for i, src in enumerate(table_srcs):
    x = int(round(PX + L + i * (tw + gap)))
    im = src.convert("RGBA").resize((tw * S, th * S), Image.LANCZOS)
    canvas.alpha_composite(im, (x * S, ty0 * S))
    if i == 0:
        paste_asset("settings_table_selected_light", x + tw / 2, ty0 + th / 2, 104, 166)

# 牌背
cw, ch = 132, 182
c_gap = 24
cx0 = PX + (PW - (3 * cw + 2 * c_gap)) // 2
cy0 = PY + 398
for i, fn in enumerate(["vector_sapphire.png", "vector_ruby.png", "vector_emerald.png"]):
    x = cx0 + i * (cw + c_gap)
    im = Image.open(os.path.join(HERE, fn)).convert("RGBA").resize((cw * S, ch * S), Image.LANCZOS)
    # 轻投影
    overlay(canvas, lambda d: d.rounded_rectangle((x * S + 2, cy0 * S + 6, (x + cw) * S - 2, (cy0 + ch) * S + 10),
                                                  radius=11 * S, fill=(0, 0, 0, 120)), blur=6 * S)
    canvas.alpha_composite(im, (x * S, cy0 * S))
    if i == 0:
        paste_asset("settings_card_selected_light", x + cw / 2, cy0 + ch / 2, 144, 194)

# 控制区 + 三个开关（开关在盒内右侧，右边距 22）
bx, by, bw, bh = PX + L, PY + 606, R - L, 290
paste_asset("settings_control_box_light", bx + bw / 2, by + bh / 2, bw, bh)
tog = Image.open(os.path.join(ROOT, "assets/V10/11-游戏设置/settings/toggle_on.png")).convert("RGBA").resize((70 * S, 35 * S), Image.LANCZOS)
tog_left = bx + bw - 22 - 70
for off in (48, 114, 222):
    canvas.alpha_composite(tog, (int(tog_left * S), int((by + off - 17.5) * S)))

out = canvas.resize((W, H), Image.LANCZOS).convert("RGB")
out.save(os.path.join(PREV, "04-牌局设置-轻量版.png"), quality=95)
json.dump(IDS, open(os.path.join(HERE, "settings_ids_light.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("saved light assets", list(IDS.keys()), "preview ok")