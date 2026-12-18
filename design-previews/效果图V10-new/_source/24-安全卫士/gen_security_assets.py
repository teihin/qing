# -*- coding: utf-8 -*-
"""生成「安全卫士」正式切图到 assets/V10/25-安全卫士/。可重复执行（固定 UUID）。

静态美术（面板、Tab、标题、盾牌、四项检测、统计卡底、列表行底等）全部由本脚本
按 24-安全卫士 v4 效果图同一套绘制逻辑生成；运行时只动态写入封禁人数和名单文字。
"""
import os, sys, json, uuid, importlib.util
from PIL import Image, ImageDraw

ROOT = "/Volumes/SSD/qing"
SRC24 = os.path.join(ROOT, "design-previews/效果图V10-new/_source/24-安全卫士")
OUT = os.path.join(ROOT, "assets/V10/25-安全卫士")
os.makedirs(OUT, exist_ok=True)
IDS_PATH = os.path.join(SRC24, "security_ids.json")
IDS = json.load(open(IDS_PATH, encoding="utf-8"))["ids"] if os.path.exists(IDS_PATH) else {}

spec = importlib.util.spec_from_file_location("build_security_v4", os.path.join(SRC24, "build_security_v4.py"))
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)

K = b.K


def finish(name, img, w, h, border=None):
    img = img.resize((int(w), int(h)), Image.LANCZOS)
    img.save(os.path.join(OUT, name + ".png"))
    if name not in IDS:
        IDS[name] = {"uuid": str(uuid.uuid4()), "sf": str(uuid.uuid4())}
    IDS[name]["w"] = int(w)
    IDS[name]["h"] = int(h)
    meta = {"ver": "2.3.7", "uuid": IDS[name]["uuid"], "importer": "texture", "type": "sprite",
            "wrapMode": "clamp", "filterMode": "bilinear", "premultiplyAlpha": False, "genMipmaps": False,
            "packable": False, "width": int(w), "height": int(h), "platformSettings": {},
            "subMetas": {name: {"ver": "1.0.6", "uuid": IDS[name]["sf"], "importer": "sprite-frame",
                                "rawTextureUuid": IDS[name]["uuid"], "trimType": "none", "trimThreshold": 1,
                                "rotated": False, "offsetX": 0, "offsetY": 0, "trimX": 0, "trimY": 0,
                                "width": int(w), "height": int(h), "rawWidth": int(w), "rawHeight": int(h),
                                "borderTop": (border[0] if border else 0), "borderBottom": (border[1] if border else 0),
                                "borderLeft": (border[2] if border else 0), "borderRight": (border[3] if border else 0),
                                "subMetas": {}}}}
    json.dump(meta, open(os.path.join(OUT, name + ".png.meta"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("saved", name, img.size)


def full_canvas():
    return Image.new("RGBA", (b.W * K, b.H * K), (0, 0, 0, 0))


def crop_panel(canvas):
    return canvas.crop((b.PANEL[0] * K, b.PANEL[1] * K, b.PANEL[2] * K, b.PANEL[3] * K))


# ========== 1. 面板底 672x786（624x738 本体内缩，四周留 24px 霓虹外发光） ==========
c = full_canvas()
b.draw_panel(c)
pad = 24
box = (b.PANEL[0] - pad, b.PANEL[1] - pad, b.PANEL[2] + pad, b.PANEL[3] + pad)
finish("sg_panel_bg", c.crop([int(v * K) for v in box]), 624 + pad * 2, 738 + pad * 2)

# ========== 2. Tab 底条 568x82 ==========
c = Image.new("RGBA", (568 * K, 82 * K), (0, 0, 0, 0))
b.rrect_grad(c, (1, 1, 567, 81), 14, [(16, 9, 11), (11, 6, 8)], alpha=245, outline=(118, 46, 52, 220), ow=1.1)
finish("sg_tabs_bg", c, 568, 82)


# ========== 3. Tab 选中 / 未选（文字烘焙，运行时切换 选中图/未选图） ==========
def make_tab(name, w, label, active):
    c = Image.new("RGBA", (w * K, 70 * K), (0, 0, 0, 0))
    if active:
        b.rrect_grad(c, (1, 1, w - 1, 69), 11, [(236, 72, 82), (176, 22, 36), (102, 9, 18)], vertical=True,
                     outline=(255, 214, 154, 225), ow=1.2)
        d = ImageDraw.Draw(c)
        d.line([(15 * K, 2.6 * K), ((w - 15) * K, 2.6 * K)], fill=(255, 198, 178, 170), width=max(1, int(1.3 * K)))
        b.text_grad(c, label, w / 2, 35 - 18, 27, b.F_W6,
                    stops=[(255, 252, 242), (255, 229, 186), (232, 174, 108)], align="center", tracking=1,
                    outline=(70, 14, 14, 210))
    else:
        b.text_plain(c, label, w / 2, 35 - 17, 27, b.F_W3, color=(188, 164, 150, 255), align="center")
    finish(name, c.resize((w, 70), Image.LANCZOS), w, 70)


make_tab("sg_tab0_on", 282, "安全卫士", True)
make_tab("sg_tab0_off", 282, "安全卫士", False)
make_tab("sg_tab1_on", 270, "封禁名单", True)
make_tab("sg_tab1_off", 270, "封禁名单", False)

# ========== 4. 关闭按钮 72x72（48 圆钮 + 外圈光晕） ==========
c = Image.new("RGBA", (72 * K, 72 * K), (0, 0, 0, 0))
ccx = ccy = 36
cr = 24
gl = Image.new("RGBA", c.size, (0, 0, 0, 0))
ImageDraw.Draw(gl).ellipse([(ccx - cr - 3) * K, (ccy - cr - 3) * K, (ccx + cr + 3) * K, (ccy + cr + 3) * K],
                           fill=(255, 46, 58, 150))
c.alpha_composite(gl.filter(b.ImageFilter.GaussianBlur(3 * K)))
d = ImageDraw.Draw(c)
d.ellipse([(ccx - cr) * K, (ccy - cr) * K, (ccx + cr) * K, (ccy + cr) * K], fill=(24, 9, 12, 255),
          outline=(250, 208, 150, 235), width=max(1, int(1.4 * K)))
for a, bb in (((-1, -1), (1, 1)), ((-1, 1), (1, -1))):
    d.line([((ccx + a[0] * 8) * K, (ccy + a[1] * 8) * K), ((ccx + bb[0] * 8) * K, (ccy + bb[1] * 8) * K)],
           fill=(255, 226, 180, 255), width=max(1, int(2.2 * K)))
finish("sg_close", c, 72, 72)


# ========== 5. 主 Tab 静态图 624x738 ==========
def stat_card_bg(canvas, box, label):
    b.rrect_grad(canvas, box, 14, [(28, 13, 17), (15, 8, 11)], alpha=245, outline=(228, 70, 78, 155), ow=1.1,
                 glow=((170, 20, 32), 55, 14))
    b.arc_glow(canvas, (box[0] + box[2]) / 2, box[1] + 16, (box[2] - box[0]) / 2 - 10, 22, 215, 325,
               color=(255, 52, 62), width=1.6, alpha=180, blur=8, glow_alpha=95)
    b.text_plain(canvas, label, (box[0] + box[2]) / 2, box[1] + 22, 21, b.F_W3, color=(232, 204, 174, 255), align="center")
    gl = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(gl).ellipse([(box[0] + 60) * K, (box[1] + 56) * K, (box[2] - 60) * K, (box[3] - 10) * K],
                               fill=(255, 70, 62, 70))
    canvas.alpha_composite(gl.filter(b.ImageFilter.GaussianBlur(16 * K / 2)))


c = full_canvas()
b.text_grad(c, "NG·卫士", 100, 518, 58, b.F_W6, stops=b.IVORY, tracking=1, outline=(68, 12, 12, 220))
b.rrect_grad(c, (101, 592, 129, 618), 8, [(202, 34, 46), (112, 10, 20)], outline=(250, 210, 154, 190), ow=1.0)
d = ImageDraw.Draw(c)
d.line([(109 * K, 605 * K), (114 * K, 611 * K), (122 * K, 600 * K)], fill=(255, 234, 194, 255),
       width=max(1, int(2.2 * K)), joint="curve")
b.text_plain(c, "7×24 小时全方位实时防护", 142, 592, 23, b.F_W3, color=(248, 224, 188, 255))
b.arc_glow(c, 532, 612, 112, 102, 182, 358, color=(244, 206, 148), width=2.2, alpha=155, blur=14, glow_alpha=95)
b.paste_shield(c, 532, 606, 204, glow=True, glow_strength=1.15)
gw, gap = 273, 14
x0, y0, ch, vgap = 95, 722, 92, 12
items = ["作弊工具检测", "伙牌检测", "禁止数据采集", "防御数据篡改"]
for i, t in enumerate(items):
    r, col = divmod(i, 2)
    bx = x0 + col * (gw + gap)
    by = y0 + r * (ch + vgap)
    b.feature_card(c, (bx, by, bx + gw, by + ch), t)
sy0, sh = 946, 132
stat_card_bg(c, (95, sy0, 369, sy0 + sh), "近 30 天封禁人数")
stat_card_bg(c, (381, sy0, 655, sy0 + sh), "近 3 天封禁人数")
finish("sg_main_static", crop_panel(c), 624, 738)

# ========== 6. 封禁名单 Tab 静态标题 624x738 ==========
c = full_canvas()
b.text_grad(c, "封禁名单", 100, 524, 38, b.F_W6, stops=b.IVORY, tracking=1, outline=(68, 12, 12, 220))
b.text_plain(c, "违规账号将视情节封禁 3 天或 30 天", 100, 582, 20, b.F_W3, color=(232, 204, 178, 255))
gl = Image.new("RGBA", c.size, (0, 0, 0, 0))
ImageDraw.Draw(gl).ellipse([(542 - 7) * K, (545 - 7) * K, (542 + 7) * K, (545 + 7) * K], fill=(255, 52, 62, 180))
c.alpha_composite(gl.filter(b.ImageFilter.GaussianBlur(7 * K / 2)))
d = ImageDraw.Draw(c)
d.ellipse([(542 - 3) * K, (545 - 3) * K, (542 + 3) * K, (545 + 3) * K], fill=(255, 100, 100, 255))
b.text_plain(c, "名单实时更新", 554, 534, 18, b.F_W3, color=(226, 196, 172, 255))
finish("sg_list_static", crop_panel(c), 624, 738)

# ========== 7. 列表行底 560x80 ==========
c = Image.new("RGBA", (560 * K, 80 * K), (0, 0, 0, 0))
b.rrect_grad(c, (1, 1, 559, 79), 13, [(30, 14, 18), (17, 9, 12)], alpha=245, outline=(196, 54, 62, 118), ow=1.0)
d = ImageDraw.Draw(c)
d.rounded_rectangle([2 * K, 21 * K, 6 * K, 59 * K], radius=2 * K, fill=(232, 48, 60, 235))
finish("sg_row_bg", c, 560, 80)

# ========== 8. 头像图标 56x56 ==========
c = Image.new("RGBA", (56 * K, 56 * K), (0, 0, 0, 0))
b.draw_user_icon(c, 28, 28, 24)
finish("sg_avatar", c, 56, 56)

# ========== 9. 违规原因胶囊底 148x34 ==========
c = Image.new("RGBA", (148 * K, 34 * K), (0, 0, 0, 0))
b.rrect_grad(c, (1, 1, 147, 33), 16, [(92, 20, 27), (58, 13, 19)], outline=(236, 84, 90, 210), ow=1.0)
finish("sg_reason_pill", c, 148, 34)

# ========== 10. 牌桌入口盾牌图标 104x104 ==========
c = Image.new("RGBA", (104 * K, 104 * K), (0, 0, 0, 0))
b.paste_shield(c, 52, 52, 88, glow=True, glow_strength=0.9)
finish("sg_entry_shield", c, 104, 104)

json.dump({"ids": IDS}, open(IDS_PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

# 目录 meta（固定 uuid）
folder_meta = os.path.join(ROOT, "assets/V10/25-安全卫士.meta")
if not os.path.exists(folder_meta):
    json.dump({"ver": "1.1.3", "uuid": str(uuid.uuid4()), "importer": "folder", "isBundle": False,
               "bundleName": "", "priority": 1, "compressionType": {}, "optimizeHotUpdate": {},
               "inlineSpriteFrames": {}, "isRemoteBundle": {}, "subMetas": {}},
              open(folder_meta, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("done security assets:", len(IDS))