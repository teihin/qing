# -*- coding: utf-8 -*-
"""生成牌局设置 V10 切图（全部 2x）到 assets/V10/15-牌局设置/，并写确定性 meta。"""
import os, sys, json, uuid
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import compose_effect as CE

ROOT = "/Volumes/SSD/qing"
OUTDIR = os.path.join(ROOT, "assets/V10/15-牌局设置")
TEMPLATE = os.path.join(ROOT, "assets/V10/13-牌局菜单/menu/menu_panel_4.png.meta")
FOLDER_TPL = os.path.join(ROOT, "assets/V10/14-牌型提示.meta")
NS = uuid.UUID("6f1e8d1a-4a5b-4c7d-9e8f-20261216cc15")
os.makedirs(OUTDIR, exist_ok=True)

def write_meta(png_path, name, w, h):
    m = json.load(open(TEMPLATE, encoding="utf-8"))
    u = str(uuid.uuid5(NS, name))
    sf = str(uuid.uuid5(NS, name + ":sf"))
    m["uuid"] = u; m["width"] = w; m["height"] = h
    tpl = list(m["subMetas"].values())[0]
    tpl["uuid"] = sf; tpl["rawTextureUuid"] = u
    tpl["width"] = w; tpl["height"] = h; tpl["rawWidth"] = w; tpl["rawHeight"] = h
    m["subMetas"] = {name: tpl}
    json.dump(m, open(png_path + ".meta", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    return {"uuid": u, "sf": sf, "w": w, "h": h, "lw": w // 2, "lh": h // 2}

IDS = {}

# 1) 弹窗底板 2x：738x1083 逻辑（690x1035 面板 + 四周 24 投影留白）
def make_panel_asset():
    raw = Image.open(os.path.join(HERE, "panel.png")).convert("RGB")
    panel = raw.crop((56, 147, 1194, 1736)).resize((1380, 2070), Image.LANCZOS)
    pa = np.array(panel).astype(np.float64)
    pa[..., 0] = np.clip(pa[..., 0] * 1.02, 0, 255)
    pa[..., 1] = np.clip(pa[..., 1] * 0.93, 0, 255)
    pa[..., 2] = np.clip(pa[..., 2] * 0.80, 0, 255)
    panel = Image.fromarray(pa.astype(np.uint8), "RGB")
    panel = CE.rounded_img(panel, 220)
    W, H = 1476, 2166
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(sh)
    d.rounded_rectangle(((24 + 4) * 2, (24 + 14) * 2, (24 + 690 - 4) * 2, (24 + 1035 + 18) * 2),
                        radius=220, fill=(0, 0, 0, 170))
    out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(44)))
    out.alpha_composite(panel, (48, 48))
    return out

panel = make_panel_asset()
p = os.path.join(OUTDIR, "settings_panel_bg.png"); panel.save(p)
IDS["settings_panel_bg"] = write_meta(p, "settings_panel_bg", 1476, 2166)
IDS["settings_panel_bg"]["panel_h"] = 1035  # 逻辑面板高

# 2) 标题铭牌 + 烘焙「牌局设置」 2x
def make_title_asset():
    plate_raw = Image.open(os.path.join(HERE, "title_plate.png")).convert("RGB")
    pa = np.array(plate_raw).astype(int)
    b = pa.max(axis=2)
    ys, xs = np.where(b > 26)
    plate = plate_raw.crop((max(0, xs.min() - 4), max(0, ys.min() - 4),
                            min(plate_raw.width, xs.max() + 5), min(plate_raw.height, ys.max() + 5)))
    ph = int(round(420 * plate.height / plate.width))
    pw2, ph2 = 840, ph * 2
    big = plate.resize((pw2, ph2), Image.LANCZOS)
    lum = np.array(big).max(axis=2).astype(np.float32)
    amask = np.clip((lum - 14) / 42.0, 0, 1)
    amask = amask * amask * (3 - 2 * amask)
    out = big.convert("RGBA")
    out.putalpha(Image.fromarray((amask * 255).astype(np.uint8), "L"))
    title = CE.gold_text_layer(640, 108, "牌局设置", 66, spacing=10,
                               top=(255, 246, 220), bot=(230, 176, 104), shadow=True, stroke_w=2)
    x = (pw2 - title.width) // 2
    y = (((ph - 54) // 2) - 1) * 2
    out.alpha_composite(title, (x, y))
    return out, ph

title_img, title_ph = make_title_asset()
p = os.path.join(OUTDIR, "settings_title_plate.png"); title_img.save(p)
IDS["settings_title_plate"] = write_meta(p, "settings_title_plate", title_img.width, title_img.height)
IDS["settings_title_plate"]["panel_ph"] = title_ph

# 3) 关闭按钮 56 逻辑 -> 112
cb = CE.close_button(112)
p = os.path.join(OUTDIR, "settings_close.png"); cb.save(p)
IDS["settings_close"] = write_meta(p, "settings_close", 112, 112)

# 4) 分区标题条 2x：逻辑 520x44（x=0 对应面板 L=88，y 中心对齐）
def make_header(text, icon_path):
    S = 2
    W, H = 520 * S, 44 * S
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    icon = Image.open(icon_path).convert("RGBA")
    ih = 80
    iw = int(round(icon.width * ih / icon.height))
    icon = icon.resize((iw, ih), Image.LANCZOS)
    canvas.alpha_composite(icon, (0, 22 * S - ih // 2))
    tx = iw + 12 * S
    tl = CE.gold_text_layer(400, 80, text, 54, spacing=4,
                            top=(255, 243, 212), bot=(226, 166, 92), shadow=True, stroke_w=0)
    tl = tl.crop(tl.getbbox())
    canvas.alpha_composite(tl, (tx, 22 * S - tl.height // 2))
    line_x0 = tx + tl.width + 18 * S
    line_y = 22 * S
    right_x = 514 * S
    d = ImageDraw.Draw(canvas)
    n = max(1, right_x - line_x0)
    for i in range(int(n)):
        t = i / n
        a = int(150 * (1 - t) + 30 * t)
        d.line((line_x0 + i, line_y, line_x0 + i + 1, line_y), fill=(212, 170, 104, a), width=1)
    r = 4 * S
    d.polygon([(right_x, line_y - r), (right_x + r, line_y), (right_x, line_y + r), (right_x - r, line_y)],
              fill=(238, 196, 124, 220))
    return canvas

for key, text, ic in [
    ("settings_header_table", "选择桌面", "assets/V7/settings_v8_table_icon.png"),
    ("settings_header_back", "选择牌背", "assets/V7/settings_v8_back_icon.png"),
]:
    im = make_header(text, os.path.join(ROOT, ic))
    p = os.path.join(OUTDIR, key + ".png"); im.save(p)
    IDS[key] = write_meta(p, key, im.width, im.height)

# 5) 桌面缩略图 2x 188x312
red_thumb_src = CE.recolor_blue_to_red(Image.open(os.path.join(ROOT, "assets/V7/settings_v8_table_1.png")).convert("RGBA"))
table_map = [
    ("settings_table_red", red_thumb_src),
    ("settings_table_blue", Image.open(os.path.join(ROOT, "assets/V7/settings_v8_table_1.png")).convert("RGBA")),
    ("settings_table_green", Image.open(os.path.join(ROOT, "assets/V7/settings_v8_table_2.png")).convert("RGBA")),
    ("settings_table_cyan", Image.open(os.path.join(ROOT, "assets/V7/settings_v8_table_3.png")).convert("RGBA")),
    ("settings_table_purple", Image.open(os.path.join(ROOT, "assets/V7/settings_v8_table_4.png")).convert("RGBA")),
]
for key, im in table_map:
    im = im.resize((188, 312), Image.LANCZOS)
    p = os.path.join(OUTDIR, key + ".png"); im.save(p)
    IDS[key] = write_meta(p, key, 188, 312)

# 6) 桌面选中框 2x：逻辑 104x166（缩略图 94x156 居中）
def make_table_selected():
    W, H = 208, 332
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    # 逻辑 (3,3)-(101,163) 对应缩略图 (5..99) 外扩 2
    gd.rounded_rectangle((3 * 2, 3 * 2, 101 * 2, 163 * 2), radius=14 * 2,
                         outline=(255, 196, 110, 160), width=5 * 2)
    out.alpha_composite(glow.filter(ImageFilter.GaussianBlur(7 * 2)))
    frame = Image.open(os.path.join(ROOT, "assets/V7/settings_v8_table_1_selected.png")).convert("RGBA").resize((188, 312), Image.LANCZOS)
    out.alpha_composite(frame, (10, 10))
    return out

im = make_table_selected()
p = os.path.join(OUTDIR, "settings_table_selected.png"); im.save(p)
IDS["settings_table_selected"] = write_meta(p, "settings_table_selected", 208, 332)

# 7) 牌背缩略/游戏资源 600x828
for key, src in [
    ("settings_back_blue", "vector_sapphire.png"),
    ("settings_back_red", "vector_ruby.png"),
    ("settings_back_green", "vector_emerald.png"),
]:
    im = Image.open(os.path.join(HERE, src)).convert("RGBA")
    p = os.path.join(OUTDIR, key + ".png"); im.save(p)
    IDS[key] = write_meta(p, key, im.width, im.height)

# 8) 牌背选中框 2x：逻辑 144x194（牌面 132x182 位于 (6,6)）
def make_card_selected():
    W, H = 288, 388
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    # 牌面 rect (6,6)-(138,188)，外发光 rect (2,2)-(142,192)
    gd.rounded_rectangle((2 * 2, 2 * 2, 142 * 2, 192 * 2), radius=13 * 2,
                         outline=(255, 198, 112, 175), width=6 * 2)
    out.alpha_composite(glow.filter(ImageFilter.GaussianBlur(8 * 2)))
    d = ImageDraw.Draw(out)
    d.rounded_rectangle((4 * 2, 4 * 2, 139 * 2, 189 * 2), radius=11 * 2,
                        outline=(248, 214, 152, 255), width=3 * 2)
    d.rounded_rectangle((6 * 2, 6 * 2, 137 * 2, 187 * 2), radius=9 * 2,
                        outline=(116, 70, 32, 220), width=1 * 2)
    badge = CE.check_badge(60)
    out.alpha_composite(badge, (110 * 2, 161 * 2))
    return out

im = make_card_selected()
p = os.path.join(OUTDIR, "settings_card_selected.png"); im.save(p)
IDS["settings_card_selected"] = write_meta(p, "settings_card_selected", 288, 388)

# 9) 控制区整图 2x：514x300 逻辑 = 1028x600（含底框、分隔线、图标、文字；开关由节点覆盖）
def make_control_box_2x(w, h, radius=18):
    S = 4
    im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w * S - 1, h * S - 1), radius=radius * S, fill=(16, 9, 12, 205))
    grad = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grad)
    gd.rounded_rectangle((1 * S, 1 * S, w * S - 1 - S, h * S - 1 - S), radius=(radius - 1) * S, fill=(34, 16, 20, 120))
    im.alpha_composite(grad)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((1 * S, 1 * S, w * S - 1 - S, h * S - 1 - S), radius=(radius - 1) * S,
                        outline=(188, 146, 86, 190), width=int(1.4 * S))
    d.rounded_rectangle((4 * S, 4 * S, w * S - 4 * S, h * S - 4 * S), radius=(radius - 4) * S,
                        outline=(102, 66, 40, 110), width=int(0.9 * S))
    return im.resize((w * 2, h * 2), Image.LANCZOS)

def make_control_asset():
    bw, bh = 514, 300
    out = make_control_box_2x(bw, bh, 18)
    def put_icon(path, height, cy):
        ic = Image.open(os.path.join(ROOT, path)).convert("RGBA")
        ic = ic.resize((int(ic.width * height / ic.height), height), Image.LANCZOS)
        out.alpha_composite(ic, (40, int(cy - height / 2)))
    r1, r2, r3 = 52 * 2, 122 * 2, 236 * 2
    put_icon("assets/V7/settings_v8_sound_icon.png", 84, r1)
    t = CE.gold_text_layer(440, 76, "游戏音效", 48, spacing=2, top=(246, 236, 218), bot=(214, 192, 160), shadow=True, stroke_w=0)
    t = t.crop(t.getbbox()); out.alpha_composite(t, (156, int(r1 - t.height / 2)))
    put_icon("assets/V7/settings_v8_voice_icon.png", 92, r2)
    t = CE.gold_text_layer(440, 76, "语音聊天", 48, spacing=2, top=(246, 236, 218), bot=(214, 192, 160), shadow=True, stroke_w=0)
    t = t.crop(t.getbbox()); out.alpha_composite(t, (156, int(r2 - t.height / 2)))
    # divider at logical y=168 -> 2x 336, x 32..482 -> 2x 64..964
    d = ImageDraw.Draw(out)
    n = (bw - 64) * 2
    for i in range(n):
        tt = i / n
        a = int(60 + 90 * tt * (1 - tt) * 4 * 0.5)
        d.line((64 + i, 336, 64 + i + 1, 336), fill=(196, 152, 90, min(130, a)), width=2)
    put_icon("assets/V7/settings_v8_spotlight_icon.png", 108, r3)
    t1 = CE.gold_text_layer(440, 64, "下注聚光灯", 48, spacing=2, top=(246, 236, 218), bot=(214, 192, 160), shadow=True, stroke_w=0).crop((0, 0, 440, 64))
    t1 = t1.crop(t1.getbbox()); out.alpha_composite(t1, (156, int(r3 - 34 - t1.height / 2)))
    t2 = CE.gold_text_layer(520, 50, "聚焦当前操作位置", 34, spacing=2, top=(196, 172, 138), bot=(160, 132, 100), shadow=False, stroke_w=0)
    t2 = t2.crop(t2.getbbox()); out.alpha_composite(t2, (158, int(r3 + 30 - t2.height / 2)))
    return out

im = make_control_asset()
p = os.path.join(OUTDIR, "settings_control_box.png"); im.save(p)
IDS["settings_control_box"] = write_meta(p, "settings_control_box", im.width, im.height)

# 目录 meta
folder_meta = os.path.join(ROOT, "assets/V10/15-牌局设置.meta")
if os.path.exists(FOLDER_TPL) and not os.path.exists(folder_meta):
    fm = json.load(open(FOLDER_TPL, encoding="utf-8"))
    fm["uuid"] = str(uuid.uuid5(NS, "folder"))
    json.dump(fm, open(folder_meta, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

json.dump(IDS, open(os.path.join(HERE, "settings_ids.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("generated", len(IDS), "assets; title_ph", title_ph)
for k, v in IDS.items():
    print(k, v.get("w"), v.get("h"), v["sf"][:8])