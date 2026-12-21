# -*- coding: utf-8 -*-
"""按 panelRecordList.prefab / 战绩对象.prefab 实际节点数据渲染 750x1624 与 750x1334 预览。"""
import os, json, copy
from PIL import Image, ImageDraw, ImageFont

ROOT = "/Volumes/SSD/qing"
SRC = os.path.join(ROOT, "design-previews/效果图V10-new/_source/54-我的战绩-V14")
OUT = os.path.join(ROOT, "design-previews/效果图V10-new/54-我的战绩-V14")
ASSET = os.path.join(ROOT, "assets/V10/54-我的战绩-V14/record")
PANEL = os.path.join(ROOT, "assets/resources/UI/panelRecordList.prefab")
ROW = os.path.join(ROOT, "assets/resources/Prefabs/战绩对象.prefab")
IDS = json.load(open(os.path.join(SRC, "record_ids_v14.json"), encoding="utf-8"))["ids"]
BY_SF = {v["sf"]: k for k, v in IDS.items()}
FONT = os.path.join(ROOT, "assets/font/PingFF.ttf")

TOP, CENTER, BOTTOM, LEFT, HCENTER, RIGHT = 1, 2, 4, 8, 16, 32


def render_prefab(prefab_path, W, H, samples=None, root_name=None, external_rows=None):
    d = json.load(open(prefab_path, encoding="utf-8"))
    root = next(i for i, o in enumerate(d) if o.get("__type__") == "cc.Node" and i > 0 and not o.get("_parent"))
    canvas = Image.new("RGBA", (W, H), (9, 4, 5, 255))
    cache = {}

    def get_asset(name):
        if name not in cache:
            cache[name] = Image.open(os.path.join(ASSET, name + ".png")).convert("RGBA")
        return cache[name]

    def widget_layout(o, pw, ph):
        w = None
        for c in o.get("_components", []) or []:
            co = d[c["__id__"]]
            if co.get("__type__") == "cc.Widget" and co.get("_enabled"):
                w = co; break
        wow = float(o["_contentSize"]["width"]); h0 = float(o["_contentSize"]["height"])
        ox, oy = o["_trs"]["array"][0], o["_trs"]["array"][1]
        ax = o["_anchorPoint"]["x"]; ay = o["_anchorPoint"]["y"]
        if w:
            f = w.get("_alignFlags", 0)
            L, R, T, B = w.get("_left", 0), w.get("_right", 0), w.get("_top", 0), w.get("_bottom", 0)
            if (f & LEFT) and (f & RIGHT):
                wow = pw - L - R; ox = -pw / 2.0 + L + wow * ax
            elif f & LEFT:
                ox = -pw / 2.0 + L + wow * ax
            elif f & RIGHT:
                ox = pw / 2.0 - R - wow * (1 - ax)
            elif f & HCENTER:
                ox = w.get("_horizontalCenter", 0) + (0.5 - ax) * wow
            if (f & TOP) and (f & BOTTOM):
                h0 = ph - T - B; oy = ph / 2.0 - T - h0 * (1 - ay)
            elif f & TOP:
                oy = ph / 2.0 - T - h0 * (1 - ay)
            elif f & BOTTOM:
                oy = -ph / 2.0 + B + h0 * ay
            elif f & CENTER:
                oy = w.get("_verticalCenter", 0) + (ay - 0.5) * h0
        return ox, oy, wow, h0

    def draw_node(i, px, py, pw, ph, depth=0):
        o = d[i]
        if not o.get("_active", True):
            return
        ox, oy, nw, nh = widget_layout(o, pw, ph)
        # 节点锚点在父坐标系中的位置 -> 画布像素中心
        cx = px + ox; cy = py - oy   # parent center in PIL coords + local y up -> down
        for c in o.get("_components", []) or []:
            co = d[c["__id__"]]
            t = co.get("__type__")
            if t == "cc.Sprite" and co.get("_enabled"):
                sf = co.get("_spriteFrame")
                if isinstance(sf, dict) and sf.get("__uuid__") in BY_SF:
                    im = get_asset(BY_SF[sf["__uuid__"]])
                    x0 = cx - nw * o["_anchorPoint"]["x"]; y0 = cy - nh * (1 - o["_anchorPoint"]["y"])
                    if co.get("_type") == 1:
                        draw_sliced(canvas, im, int(round(x0)), int(round(y0)), int(round(nw)), int(round(nh)), IDS[BY_SF[sf["__uuid__"]]]["border"])
                    else:
                        r = im.resize((max(1, int(round(nw))), max(1, int(round(nh)))), Image.LANCZOS)
                        canvas.alpha_composite(r, (int(round(x0)), int(round(y0))))
            elif t == "cc.Label" and co.get("_enabled"):
                fs = co.get("_fontSize", 24)
                font = ImageFont.truetype(FONT, int(fs))
                txt = co.get("_string", "")
                col = co.get("_color") or o.get("_color") or {"r": 255, "g": 255, "b": 255, "a": 255}
                if samples and o.get("_name") in samples:
                    txt = samples[o.get("_name")]
                if samples and o.get("_name") == "输赢" and "score_color" in samples:
                    c = samples["score_color"]; col = {"r": c[0], "g": c[1], "b": c[2], "a": 255}
                x0 = cx - nw * o["_anchorPoint"]["x"]; y0 = cy - nh * (1 - o["_anchorPoint"]["y"])
                # outline
                ow = 0; ocol = None
                for c2 in o.get("_components", []) or []:
                    co2 = d[c2["__id__"]]
                    if co2.get("__type__") == "cc.LabelOutline" and co2.get("_enabled"):
                        ow = max(1, int(round(co2.get("_width", 1)))); ocol = co2.get("_color")
                if samples and o.get("_name") == "输赢" and "score_color" in samples and ow:
                    col = col  # 行运行时描边跟随字色
                    cc_ = samples["score_color"]; ocol = {"r": cc_[0], "g": cc_[1], "b": cc_[2], "a": 255}
                dr = ImageDraw.Draw(canvas)
                ha = co.get("_N$horizontalAlign", 1)
                bb = dr.textbbox((0, 0), txt, font=font)
                tw = bb[2] - bb[0]; th = bb[3] - bb[1]
                if ha == 1: tx = x0 + (nw - tw) / 2 - bb[0]
                elif ha == 2: tx = x0 + nw - tw - bb[0]
                else: tx = x0 - bb[0]
                ty = y0 + (nh - th) / 2 - bb[1]
                if ow and ocol:
                    dr.text((tx, ty), txt, font=font, fill=(col["r"], col["g"], col["b"], col.get("a", 255)),
                            stroke_width=ow, stroke_fill=(ocol["r"], ocol["g"], ocol["b"], ocol.get("a", 255)))
                else:
                    dr.text((tx, ty), txt, font=font, fill=(col["r"], col["g"], col["b"], col.get("a", 255)))
        # children 前后顺序：先画的在底，后画的在上
        for c in o.get("_children", []) or []:
            draw_node(c["__id__"], cx, cy, nw, nh, depth + 1)
        # 外部行模板在列表 content 中绘制（模拟 6 条上限/示例 2 条）
        if external_rows is not None and o.get("_name") == "content":
            pass

    def draw_sliced(canvas, im, x, y, w, h, border):
        t, b, l, r = border
        iw, ih = im.size
        sx = w / float(nw_ref) if False else 1.0
        # border 像素为原始资源像素；按节点尺寸 / 资源尺寸 缩放
        kx = w / float(iw); ky = h / float(ih)
        bl, br, bt, bb = int(round(l * kx)), int(round(r * kx)), int(round(t * ky)), int(round(b * ky))
        bx = min(bl, iw // 2); by = min(bt, ih // 2)
        # 避免小尺寸时重叠
        if bl + br > w:
            k = w / float(bl + br); bl = int(bl * k); br = w - bl
        if bt + bb > h:
            k = h / float(bt + bb); bt = int(bt * k); bb = h - bt
        xs = [(0, l, 0, bl), (l, iw - r, bl, w - br), (iw - r, iw, w - br, w)]
        ys = [(0, t, 0, bt), (t, ih - b, bt, h - bb), (ih - b, ih, h - bb, h)]
        for (sx0, sx1, dx0, dx1) in xs:
            for (sy0, sy1, dy0, dy1) in ys:
                if sx1 <= sx0 or sy1 <= sy0 or dx1 <= dx0 or dy1 <= dy0: continue
                part = im.crop((sx0, sy0, sx1, sy1)).resize((dx1 - dx0, dy1 - dy0), Image.LANCZOS)
                canvas.alpha_composite(part, (x + dx0, y + dy0))

    draw_node(root, W / 2.0, H / 2.0, W, H)
    return canvas


def main():
    for H in (1624, 1334):
        img = render_prefab(PANEL, 750, H, samples={"总局数": "20", "总手数": "249", "页码": "1/1"})
        # 列表行（模拟数据）与参考图一致：2 条
        rows = [
            {"房间号": "820410", "底皮": "20/40", "带入": "1000", "输赢": "378", "score_color": (245, 48, 52)},
            {"房间号": "556014", "底皮": "20/40", "带入": "1000", "输赢": "-40", "score_color": (104, 230, 46)},
        ]
        list_top = 664; list_bottom = 178
        ytop = 10
        for rw in rows:
            row_img = render_prefab(ROW, 708, 84, samples=rw)
            img.alpha_composite(row_img, (21, int(list_top + ytop)))
            ytop += 84 + 16
        img.convert("RGB").save(os.path.join(OUT, "preview_record_%d.png" % H))
        print("saved preview", H)


def _patch_row_labels(base_img, rw):
    pass


if __name__ == "__main__":
    main()
