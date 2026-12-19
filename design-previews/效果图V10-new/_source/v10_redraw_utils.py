# -*- coding: utf-8 -*-
"""V10 黑红金弹窗重设计通用绘制工具（逻辑坐标 750×1624，输出 2x PNG + meta）。"""
import os, json, math, uuid
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = "/Volumes/SSD/qing"
FONT = os.path.join(ROOT, "assets/font/PingFF.ttf")
FONT_FUTURA = "/System/Library/Fonts/Supplemental/Futura.ttc"
FONT_BOLD = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
S = 2


def font(size, path=FONT):
    return ImageFont.truetype(path, int(round(size * S)))


def canvas(w, h):
    return Image.new("RGBA", (int(round(w * S)), int(round(h * S))), (0, 0, 0, 0))


def vgrad(w, h, stops):
    arr = np.zeros((h, w, 4), dtype=np.float32)
    ys = np.linspace(0, 1, h)
    for i in range(len(stops) - 1):
        t0, c0 = stops[i]; t1, c1 = stops[i + 1]
        m = (ys >= t0) & (ys <= t1)
        k = (ys[m] - t0) / max(1e-9, t1 - t0)
        a0 = c0[3] if len(c0) > 3 else 255
        a1 = c1[3] if len(c1) > 3 else 255
        for ch, (v0, v1) in enumerate([(c0[0], c1[0]), (c0[1], c1[1]), (c0[2], c1[2]), (a0, a1)]):
            arr[m, :, ch] = (v0 + (v1 - v0) * k)[:, None]
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")


def rrect_mask(w, h, box, radius, ss=1):
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle(box, int(radius), fill=255)
    return m


def comp_panel(cv, box, radius, stops, border_stops=None, bw=1.6, top_hi=True,
               outer_glow=None, inner_glow=None, shadow=True):
    """box in logical coords on cv (2x canvas)."""
    x0, y0, x1, y1 = [int(round(v * S)) for v in box]
    w, h = x1 - x0, y1 - y0
    rad = int(radius * S)
    if shadow:
        sl = Image.new("RGBA", cv.size, (0, 0, 0, 0))
        ImageDraw.Draw(sl).rounded_rectangle((x0 - 2 * S, y0 + 4 * S, x1 + 2 * S, y1 + 8 * S), rad, fill=(0, 0, 0, 150))
        cv.alpha_composite(sl.filter(ImageFilter.GaussianBlur(10 * S)))
    if outer_glow:
        col, alpha, blur = outer_glow
        gp = int(blur * 3.2 * S)
        gm = Image.new("RGBA", (w + gp * 2, h + gp * 2), (0, 0, 0, 0))
        ImageDraw.Draw(gm).rounded_rectangle((gp, gp, gp + w - 1, gp + h - 1), rad,
                                             outline=(col[0], col[1], col[2], alpha), width=max(1, int(2.2 * S)))
        gm = gm.filter(ImageFilter.GaussianBlur(blur * S))
        cv.alpha_composite(gm, (x0 - gp, y0 - gp))
    m = rrect_mask(w, h, (0, 0, w - 1, h - 1), rad)
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    layer.paste(vgrad(w, h, stops), (0, 0), m)
    if inner_glow:
        ma = np.array(m).astype(np.float32) / 255.0
        yy, xx = np.mgrid[0:h, 0:w]
        for (gx, gy, rx, ry, gcol, gal) in inner_glow:
            d = np.sqrt(((xx - gx * S) / (rx * S)) ** 2 + ((yy - gy * S) / (ry * S)) ** 2)
            a = np.clip(1 - d, 0, 1) ** 2.1 * gal
            arr = np.zeros((h, w, 4), dtype=np.uint8)
            arr[..., 0] = gcol[0]; arr[..., 1] = gcol[1]; arr[..., 2] = gcol[2]
            arr[..., 3] = np.clip(a * ma, 0, 255).astype(np.uint8)
            layer.alpha_composite(Image.fromarray(arr, "RGBA"))
    if top_hi:
        hi = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(hi).rounded_rectangle((int(1.2 * S), int(1.2 * S), w - int(1.2 * S), h - int(1.2 * S)),
                                             max(1, rad - int(1.2 * S)), outline=(255, 224, 204, 46), width=max(1, int(1.0 * S)))
        layer.alpha_composite(Image.composite(hi, Image.new("RGBA", (w, h), (0, 0, 0, 0)), m))
    if border_stops:
        bm = Image.new("L", (w, h), 0)
        ImageDraw.Draw(bm).rounded_rectangle((0, 0, w - 1, h - 1), rad, outline=255, width=max(1, int(bw * S)))
        bd = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        bd.paste(vgrad(w, h, border_stops), (0, 0), bm)
        layer.alpha_composite(bd)
    cv.alpha_composite(layer, (x0, y0))


def draw_grad_text(lay, xy, txt, fs, grad=None, fill=None, anchor="mm", stroke=0, stroke_fill=None,
                   shadow=None, font_path=FONT, spacing=0):
    """Draw text on a 2x RGBA layer. xy logical."""
    d = ImageDraw.Draw(lay)
    f = ImageFont.truetype(font_path, int(round(fs * S)))
    px, py = xy[0] * S, xy[1] * S
    if shadow:
        off, scol = shadow
        d.text((px + off[0] * S, py + off[1] * S), txt, font=f, fill=scol, anchor=anchor,
               stroke_width=int(stroke * S), stroke_fill=scol)
    if grad is None:
        d.text((px, py), txt, font=f, fill=fill, anchor=anchor, stroke_width=int(stroke * S), stroke_fill=stroke_fill)
        return
    m = Image.new("L", lay.size, 0)
    ImageDraw.Draw(m).text((px, py), txt, font=f, fill=255, anchor=anchor, stroke_width=int(stroke * S), stroke_fill=255)
    bb = m.getbbox()
    if not bb:
        return
    x0, y0, x1, y1 = bb
    g = vgrad(x1 - x0, y1 - y0, grad)
    sub = Image.new("RGBA", (x1 - x0, y1 - y0), (0, 0, 0, 0))
    sub.paste(g, (0, 0), m.crop(bb))
    lay.alpha_composite(sub, (x0, y0))


def text_on(cv, xy, txt, fs, fill=None, grad=None, anchor="mm", stroke=0, stroke_fill=None, shadow=None,
            font_path=FONT):
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0))
    draw_grad_text(lay, xy, txt, fs, grad=grad, fill=fill, anchor=anchor, stroke=stroke,
                   stroke_fill=stroke_fill, shadow=shadow, font_path=font_path)
    cv.alpha_composite(lay)


def diamond(cv, cx, cy, r, color, outline=None, lw=1.2):
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    pts = [(cx * S, (cy - r) * S), ((cx + r) * S, cy * S), (cx * S, (cy + r) * S), ((cx - r) * S, cy * S)]
    d.polygon(pts, fill=color)
    if outline:
        d.line(pts + [pts[0]], fill=outline, width=max(1, int(lw * S)))
    cv.alpha_composite(lay)


def star4(cv, cx, cy, r, color, core=None, alpha=235, thick=0.24):
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    r2 = max(0.8, r * thick)
    pts = []
    for i in range(8):
        ang = -math.pi / 2 + i * math.pi / 4
        rr = r if i % 2 == 0 else r2
        pts.append(((cx + math.cos(ang) * rr) * S, (cy + math.sin(ang) * rr) * S))
    d.polygon(pts, fill=color + ((alpha,) if len(color) == 3 else color))
    if core:
        cr = max(0.7, r * 0.14)
        d.ellipse(((cx - cr) * S, (cy - cr) * S, (cx + cr) * S, (cy + cr) * S), fill=core + (255,))
    cv.alpha_composite(lay)


def radial_glow(cv, cx, cy, rx, ry, color, alpha):
    W, H = cv.size
    yy, xx = np.mgrid[0:H, 0:W]
    d = np.sqrt(((xx - cx * S) / max(1e-6, rx * S)) ** 2 + ((yy - cy * S) / max(1e-6, ry * S)) ** 2)
    a = np.clip(1 - d, 0, 1) ** 2.0 * alpha
    arr = np.zeros((H, W, 4), dtype=np.uint8)
    arr[..., 0] = color[0]; arr[..., 1] = color[1]; arr[..., 2] = color[2]
    arr[..., 3] = np.clip(a, 0, 255).astype(np.uint8)
    cv.alpha_composite(Image.fromarray(arr, "RGBA"))


def diag_wedge(cv, box, color=(190, 24, 40), alpha=70, blur=18, polygon=None):
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    if polygon is None:
        x0, y0, x1, y1 = box
        polygon = [(x0, y0), (x1, y0), (x1, y1)]
    pts = [(p[0] * S, p[1] * S) for p in polygon]
    d.polygon(pts, fill=color + (alpha,))
    if blur:
        lay = lay.filter(ImageFilter.GaussianBlur(blur * S))
    cv.alpha_composite(lay)


def clip_layer(cv, draw_fn, mask_rrect=None):
    """Draw on a temp layer, optionally clip to rounded rect logical (x0,y0,x1,y1,radius)."""
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(lay))
    if mask_rrect:
        x0, y0, x1, y1, rr = mask_rrect
        m = Image.new("L", cv.size, 0)
        ImageDraw.Draw(m).rounded_rectangle((x0 * S, y0 * S, x1 * S, y1 * S), int(rr * S), fill=255)
        a = np.array(lay.getchannel("A"), dtype=np.float32) * (np.array(m, dtype=np.float32) / 255.0)
        lay.putalpha(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)))
    cv.alpha_composite(lay)


def write_asset(outdir, name, im, ids=None, template_meta=None):
    """Write 2x png + meta. Preserves existing uuid/sf when meta exists."""
    os.makedirs(outdir, exist_ok=True)
    png = os.path.join(outdir, name + ".png")
    meta_p = png + ".meta"
    w, h = im.size
    im.save(png)
    if os.path.exists(meta_p):
        meta = json.load(open(meta_p, encoding="utf-8"))
    else:
        if template_meta is None:
            template_meta = os.path.join(ROOT, "assets/V10/22-带入积分/buyin_panel_v10.png.meta")
        meta = json.load(open(template_meta, encoding="utf-8"))
        u = ids.get("uuid") if ids else None
        sf = ids.get("sf") if ids else None
        if u is None:
            u = str(uuid.uuid4())
        if sf is None:
            sf = str(uuid.uuid4())
        meta["uuid"] = u
        for k in list(meta.get("subMetas", {}).keys()):
            del meta["subMetas"][k]
        sub = json.loads(json.dumps(list(json.load(open(template_meta, encoding="utf-8"))["subMetas"].values())[0]))
        sub["uuid"] = sf; sub["rawTextureUuid"] = u
        meta["subMetas"] = {name: sub}
    if len(meta.get("subMetas", {})) != 1:
        # reset to single subMeta preserving first
        first = list(meta["subMetas"].values())[0]
        meta["subMetas"] = {name: first}
    else:
        k = list(meta["subMetas"].keys())[0]
        if k != name:
            meta["subMetas"] = {name: meta["subMetas"][k]}
    sub = list(meta["subMetas"].values())[0]
    meta["width"] = w; meta["height"] = h
    sub["width"] = w; sub["height"] = h; sub["rawWidth"] = w; sub["rawHeight"] = h
    sub["rawTextureUuid"] = meta["uuid"]
    json.dump(meta, open(meta_p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    if ids is not None:
        ids[name] = {"uuid": meta["uuid"], "sf": sub["uuid"], "w": w, "h": h}
    print("asset", name, w, h, sub["uuid"][:8])
    return sub["uuid"]


def read_sf(meta_path):
    m = json.load(open(meta_path, encoding="utf-8"))
    return list(m["subMetas"].values())[0]["uuid"]
