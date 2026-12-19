from PIL import Image, ImageDraw, ImageFilter, ImageFont
import numpy as np, os, shutil

ROOT = "/Volumes/SSD/qing"
V7 = f"{ROOT}/assets/V7"
FONT = "/System/Library/Fonts/Hiragino Sans GB.ttc"
SS = 4

def F(size, bold=True):
    return ImageFont.truetype(FONT, int(round(size * SS)), index=1 if bold else 0)

def s(v):
    return int(round(v * SS))

def rounded_mask(w, h, r):
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=r, fill=255)
    return m

def vgrad(w, h, stops):
    """stops: list of (t, (r,g,b)) with t in 0..1; returns RGBA array at supersampled size."""
    arr = np.zeros((h, w, 4), dtype=np.float32)
    ys = np.linspace(0, 1, h)
    cols = []
    ts = [st[0] for st in stops]
    vals = [st[1] for st in stops]
    for y in ys:
        for i in range(len(ts) - 1):
            if ts[i] <= y <= ts[i + 1]:
                u = (y - ts[i]) / max(1e-6, ts[i + 1] - ts[i])
                c = [vals[i][k] * (1 - u) + vals[i + 1][k] * u for k in range(3)]
                break
        else:
            c = vals[-1]
        cols.append(c)
    arr[:, :, :3] = np.array(cols, dtype=np.float32)[:, None, :]
    arr[:, :, 3] = 255
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")

def top_gloss(W, H, alpha=28, fade=0.36, color=(255, 255, 255)):
    arr = np.zeros((H, W, 4), dtype=np.uint8)
    yy = np.arange(H)[:, None] / max(1, H - 1)
    a = (np.clip(1 - yy / max(1e-6, fade), 0, 1) ** 1.8 * alpha).astype(np.uint8)
    arr[:, :, 0] = color[0]
    arr[:, :, 1] = color[1]
    arr[:, :, 2] = color[2]
    arr[:, :, 3] = np.repeat(a, W, axis=1)
    return Image.fromarray(arr, "RGBA")

def glass_bg(w, h, r, top=(38, 13, 19), bot=(11, 4, 6), glow=True):
    W, H = s(w), s(h)
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    g = vgrad(W, H, [(0, top), (1, bot)])
    g.putalpha(rounded_mask(W, H, s(r)))
    img.alpha_composite(g)
    if glow:
        # warm crimson atmosphere from top edge, clipped to rounded rect
        arr = np.zeros((H, W, 4), dtype=np.uint8)
        yy = np.arange(H)[:, None] / max(1, H - 1)
        a = (np.clip(1 - yy / 0.42, 0, 1) ** 2.0 * 78).astype(np.uint8)
        arr[:, :, 0] = 126
        arr[:, :, 1] = 20
        arr[:, :, 2] = 30
        arr[:, :, 3] = np.repeat(a, W, axis=1)
        gi = Image.fromarray(arr, "RGBA")
        gi.putalpha(Image.composite(gi.getchannel("A"), Image.new("L", (W, H), 0), rounded_mask(W, H, s(r))))
        img.alpha_composite(gi)
        # subtle smooth top gloss, no hard band
        sg = top_gloss(W, H, alpha=14, fade=0.34, color=(255, 214, 172))
        sg.putalpha(Image.composite(sg.getchannel("A"), Image.new("L", (W, H), 0), rounded_mask(W, H, s(r))))
        img.alpha_composite(sg)
    return img

def gold_border(d, w, h, r, outer=(176, 124, 74, 255), inner=(68, 43, 37, 255)):
    d.rounded_rectangle([s(1), s(1), s(w) - s(1) - 1, s(h) - s(1) - 1], radius=s(r), outline=outer, width=max(1, s(1.8)))
    d.rounded_rectangle([s(4), s(4), s(w) - s(4) - 1, s(h) - s(4) - 1], radius=s(max(2, r - 3)), outline=inner, width=max(1, s(0.8)))

def corner_ornaments(d, w, h, inset=8, ln=15, color=(236, 196, 132, 255), dot=True):
    ww, hh = s(w), s(h)
    ins, L = s(inset), s(ln)
    lw = max(1, s(1.5))
    # TL, TR, BL, BR
    d.line([(ins, ins + L), (ins, ins), (ins + L, ins)], fill=color, width=lw)
    d.line([(ww - ins, ins + L), (ww - ins, ins), (ww - ins - L, ins)], fill=color, width=lw)
    d.line([(ins, hh - ins - L), (ins, hh - ins), (ins + L, hh - ins)], fill=color, width=lw)
    d.line([(ww - ins, hh - ins - L), (ww - ins, hh - ins), (ww - ins - L, hh - ins)], fill=color, width=lw)
    if dot:
        dr = s(1.7)
        for cx, cy in [(ins, ins), (ww - ins, ins), (ins, hh - ins), (ww - ins, hh - ins)]:
            d.ellipse([cx - dr, cy - dr, cx + dr, cy + dr], fill=(245, 211, 154, 255))

def finish(img, w, h):
    return img.resize((w, h), Image.LANCZOS)

def make_panel(w, h, r, border, orn_inset=None, orn_len=15):
    img = glass_bg(w, h, r)
    d = ImageDraw.Draw(img)
    gold_border(d, w, h, r)
    if orn_inset is not None:
        corner_ornaments(d, w, h, inset=orn_inset, ln=orn_len)
    return finish(img, w, h)

def make_gold_button(w, h, r, text=None, text_size=30):
    W, H = s(w), s(h)
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    g = vgrad(W, H, [(0.0, (252, 232, 190)), (0.5, (234, 190, 122)), (1.0, (197, 144, 78))])
    g.putalpha(rounded_mask(W, H, s(r)))
    img.alpha_composite(g)
    # smooth top gloss
    ov = top_gloss(W, H, alpha=38, fade=0.38)
    ov.putalpha(Image.composite(ov.getchannel("A"), Image.new("L", (W, H), 0), rounded_mask(W, H, s(r))))
    img.alpha_composite(ov)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([s(1), s(1), W - s(1) - 1, H - s(1) - 1], radius=s(r), outline=(255, 238, 200, 255), width=max(1, s(1.5)))
    d.rounded_rectangle([s(3), s(3), W - s(3) - 1, H - s(3) - 1], radius=s(max(2, r - 2)), outline=(196, 148, 86, 130), width=max(1, s(0.8)))
    if text:
        ft = F(text_size, True)
        cx, cy = W // 2, H // 2
        d.text((cx, cy + s(1.4)), text, font=ft, fill=(255, 246, 222, 125), anchor="mm")
        d.text((cx, cy), text, font=ft, fill=(64, 34, 16, 255), anchor="mm")
    return finish(img, w, h)

def make_secondary_button(w, h, r, text=None, text_size=30, border=(160, 111, 66, 255), draw_gold_frame=True):
    W, H = s(w), s(h)
    img = glass_bg(w, h, r, top=(48, 16, 22), bot=(22, 7, 10), glow=False)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([s(1), s(1), W - s(1) - 1, H - s(1) - 1], radius=s(r), outline=border, width=max(1, s(1.6)))
    d.rounded_rectangle([s(3), s(3), W - s(3) - 1, H - s(3) - 1], radius=s(max(2, r - 2)), outline=(74, 42, 34, 180), width=max(1, s(0.7)))
    # smooth top micro highlight + bottom red glow line
    ov = top_gloss(W, H, alpha=18, fade=0.3, color=(255, 225, 190))
    ov.putalpha(Image.composite(ov.getchannel("A"), Image.new("L", (W, H), 0), rounded_mask(W, H, s(r))))
    img.alpha_composite(ov)
    ov2 = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od2 = ImageDraw.Draw(ov2)
    od2.line([(s(max(12, r)), H - s(5)), (W - s(max(12, r)), H - s(5))], fill=(196, 35, 52, 85), width=max(1, s(1.1)))
    ov2.putalpha(Image.composite(ov2.getchannel("A"), Image.new("L", (W, H), 0), rounded_mask(W, H, s(r))))
    img.alpha_composite(ov2)
    if text:
        ft = F(text_size, True)
        d = ImageDraw.Draw(img)
        cx, cy = W // 2, H // 2
        d.text((cx, cy + s(1.4)), text, font=ft, fill=(10, 3, 5, 210), anchor="mm")
        d.text((cx, cy), text, font=ft, fill=(240, 206, 160, 255), anchor="mm")
    return finish(img, w, h)

def make_title_plaque(w, h, r, border_lr=36):
    img = glass_bg(w, h, r, top=(44, 15, 21), bot=(18, 6, 9), glow=False)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([s(1), s(1), s(w) - s(1) - 1, s(h) - s(1) - 1], radius=s(r), outline=(176, 124, 74, 255), width=max(1, s(1.8)))
    d.rounded_rectangle([s(4), s(4), s(w) - s(4) - 1, s(h) - s(4) - 1], radius=s(max(2, r - 3)), outline=(68, 43, 37, 220), width=max(1, s(0.8)))
    ov = top_gloss(s(w), s(h), alpha=18, fade=0.32, color=(255, 220, 180))
    ov.putalpha(Image.composite(ov.getchannel("A"), Image.new("L", (s(w), s(h)), 0), rounded_mask(s(w), s(h), s(r))))
    img.alpha_composite(ov)
    return finish(img, w, h)

def make_close(size):
    W = H = s(size)
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # soft shadow
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.ellipse([s(3), s(4), W - s(3), H - s(2)], fill=(0, 0, 0, 110))
    sh = sh.filter(ImageFilter.GaussianBlur(s(1.6)))
    img.alpha_composite(sh)
    d = ImageDraw.Draw(img)
    m = s(size * 0.075)
    d.ellipse([m, m, W - m, H - m], fill=(30, 8, 12, 255), outline=(203, 151, 93, 255), width=max(1, s(2.0)))
    d.ellipse([m + s(3), m + s(3), W - m - s(3), H - m - s(3)], outline=(74, 42, 34, 210), width=max(1, s(0.8)))
    c = size / 2.0
    o = size * 0.185
    lw = max(1, s(2.4))
    d.line([(s(c - o), s(c - o)), (s(c + o), s(c + o))], fill=(244, 216, 172, 255), width=lw)
    d.line([(s(c + o), s(c - o)), (s(c - o), s(c + o))], fill=(244, 216, 172, 255), width=lw)
    return finish(img, size, size)

def draw_baked_dialog(dual=True):
    w, h = 532, 366
    W, H = s(w), s(h)
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    # main panel starts y=8, ends y=358
    pt, pb = 8, 358
    ph = pb - pt
    panel = glass_bg(w - 2, ph, 26)
    # place panel centered horizontally 1px margin
    img.alpha_composite(panel, (s(1), s(pt)))
    d = ImageDraw.Draw(img)
    # gold border + inner line for panel (coords offset y)
    d.rounded_rectangle([s(2), s(pt + 1), s(w - 2) - 1, s(pb - 1) - 1], radius=s(26), outline=(176, 124, 74, 255), width=max(1, s(1.8)))
    d.rounded_rectangle([s(5), s(pt + 4), s(w - 5) - 1, s(pb - 4) - 1], radius=s(23), outline=(68, 43, 37, 220), width=max(1, s(0.8)))
    # corner ornaments, kept inside panel
    corner_ornaments(d, w - 12, ph - 12, inset=8, ln=16)
    # Note: corner_ornaments drew at origin; need offset! Redraw via temp overlay instead
    # We'll clear region method not easy, so redo by pasting from scratch below:
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    img.alpha_composite(panel, (s(1), s(pt)))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([s(2), s(pt + 1), s(w - 2) - 1, s(pb - 1) - 1], radius=s(26), outline=(176, 124, 74, 255), width=max(1, s(1.8)))
    d.rounded_rectangle([s(5), s(pt + 4), s(w - 5) - 1, s(pb - 4) - 1], radius=s(23), outline=(68, 43, 37, 220), width=max(1, s(0.8)))
    # corner ornaments manually offset
    def corners(ox, oy, iw, ih, ins=10, ln=16):
        ins, L, lw = s(ins), s(ln), max(1, s(1.6))
        col = (236, 196, 132, 255)
        x0, y0, x1, y1 = s(ox), s(oy), s(ox + iw), s(oy + ih)
        d.line([(x0 + ins, y0 + ins + L), (x0 + ins, y0 + ins), (x0 + ins + L, y0 + ins)], fill=col, width=lw)
        d.line([(x1 - ins, y0 + ins + L), (x1 - ins, y0 + ins), (x1 - ins - L, y0 + ins)], fill=col, width=lw)
        d.line([(x0 + ins, y1 - ins - L), (x0 + ins, y1 - ins), (x0 + ins + L, y1 - ins)], fill=col, width=lw)
        d.line([(x1 - ins, y1 - ins - L), (x1 - ins, y1 - ins), (x1 - ins - L, y1 - ins)], fill=col, width=lw)
        dr = s(1.7)
        for cx, cy in [(x0 + ins, y0 + ins), (x1 - ins, y0 + ins), (x0 + ins, y1 - ins), (x1 - ins, y1 - ins)]:
            d.ellipse([cx - dr, cy - dr, cx + dr, cy + dr], fill=(245, 211, 154, 255))
    corners(3, pt + 2, w - 6, ph - 4, ins=12, ln=15)

    # decorative title lines + diamond, centered at y=38
    cy = 39
    cx = w // 2
    # title text
    title = "温馨提示"
    ft_title = F(30, True)
    d.text((s(cx), s(cy + 1.8)), title, font=ft_title, fill=(20, 5, 8, 220), anchor="mm")
    d.text((s(cx), s(cy)), title, font=ft_title, fill=(248, 222, 173, 255), anchor="mm")
    # tiny diamond ornaments flanking title (kept modest so it doesn't crowd text)
    for sign in (-1, 1):
        bx = cx + sign * 104
        # short line
        d.line([(s(bx), s(cy)), (s(bx + sign * 46), s(cy))], fill=(112, 82, 58, 230), width=max(1, s(1.1)))
        dd = 4.0
        dx0, dy0 = cx + sign * 92, cy
        d.polygon([(s(dx0), s(dy0 - dd)), (s(dx0 + dd), s(dy0)), (s(dx0), s(dy0 + dd)), (s(dx0 - dd), s(dy0))], fill=(238, 198, 134, 255))

    if dual:
        # buttons match old visual layout closely (visual centers 149 / 382, y 290)
        bw, bh, br = 206, 64, 16
        # secondary cancel
        btn_c = make_secondary_button(bw, bh, br, text="取消", text_size=29)
        btn_o = make_gold_button(bw, bh, br, text="确定", text_size=29)
        # place at supersampled coords
        def paste_btn(btn, cx_logical, cy_logical):
            bx = s(cx_logical - bw / 2.0)
            by = s(cy_logical - bh / 2.0)
            img.alpha_composite(btn.resize((s(bw), s(bh)), Image.LANCZOS), (bx, by))
        # add subtle drop shadow before pasting
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sd = ImageDraw.Draw(sh)
        for cxl in (149, 382):
            sd.rounded_rectangle([s(cxl - bw/2), s(290 - bh/2 + 3), s(cxl + bw/2), s(290 + bh/2 + 5)], radius=s(br), fill=(0, 0, 0, 110))
        sh = sh.filter(ImageFilter.GaussianBlur(s(3)))
        img.alpha_composite(sh)
        paste_btn(btn_c, 149, 290)
        paste_btn(btn_o, 382, 290)
    else:
        bw, bh, br = 210, 64, 16
        btn_o = make_gold_button(bw, bh, br, text="确定", text_size=29)
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sd = ImageDraw.Draw(sh)
        sd.rounded_rectangle([s(266 - bw/2), s(278 - bh/2 + 3), s(266 + bw/2), s(278 + bh/2 + 5)], radius=s(br), fill=(0, 0, 0, 110))
        sh = sh.filter(ImageFilter.GaussianBlur(s(3)))
        img.alpha_composite(sh)
        img.alpha_composite(btn_o.resize((s(bw), s(bh)), Image.LANCZOS), (s(266 - bw/2), s(278 - bh/2)))
    return finish(img, w, h)

def save_overwrite(img, name):
    path = f"{V7}/{name}.png"
    assert os.path.exists(path + ".meta"), path
    old = Image.open(path)
    assert old.size == img.size, f"{name}: {old.size} != {img.size}"
    img.save(path, "PNG")

def main():
    # 9-slice panels & buttons
    save_overwrite(make_panel(640, 640, 30, 40, orn_inset=17, orn_len=14), "original_dialog_panel")
    save_overwrite(make_title_plaque(360, 76, 20, 36), "original_dialog_title")
    save_overwrite(make_secondary_button(240, 76, 14, draw_gold_frame=False), "original_dialog_button_blue")
    save_overwrite(make_gold_button(240, 76, 14), "original_dialog_button_gold")
    save_overwrite(make_panel(460, 497, 26, 34, orn_inset=15, orn_len=12), "agent_v8_popup")
    save_overwrite(make_panel(460, 558, 26, 34, orn_inset=15, orn_len=12), "agent_v8_ratio_popup")
    save_overwrite(make_title_plaque(144, 58, 14, 25), "ingame_dialog_v8_header")
    save_overwrite(make_gold_button(96, 66, 10), "ingame_dialog_v8_gold_button")
    save_overwrite(make_secondary_button(151, 67, 13, draw_gold_frame=False), "agent_v8_button_base")

    # close buttons
    save_overwrite(make_close(58), "popup_close_exact")
    save_overwrite(make_close(63), "player_info_v8_close")

    # baked dialogs
    dual = draw_baked_dialog(True)
    single = draw_baked_dialog(False)
    save_overwrite(dual, "popup_message_dual_exact")
    save_overwrite(single, "popup_message_single_exact")
    save_overwrite(dual, "popup_message_dual_v8_exact")
    save_overwrite(single, "popup_message_single_v8_exact")

    # baked switch-account button
    save_overwrite(make_gold_button(210, 64, 16, text="切换账号", text_size=26), "popup_switch_account_button_exact")

    # baked agent buttons
    specs = [
        ("agent_v8_button_add", 311, 98, "gold", "确认添加", 34),
        ("agent_v8_button_cancel", 276, 88, "sec", "取消", 32),
        ("agent_v8_button_delete", 281, 91, "gold", "确认删除", 32),
        ("agent_v8_button_income", 274, 88, "gold", "提取收益", 32),
        ("agent_v8_button_ok", 385, 94, "gold", "知道了", 34),
        ("agent_v8_button_ratio", 282, 97, "gold", "确认设置", 32),
        ("agent_v8_button_withdraw", 283, 99, "gold", "确认提取", 32),
    ]
    for name, w, h, kind, text, ts in specs:
        if kind == "gold":
            im = make_gold_button(w, h, 16, text=text, text_size=ts)
        else:
            im = make_secondary_button(w, h, 16, text=text, text_size=ts)
        save_overwrite(im, name)

    print("done")

if __name__ == "__main__":
    main()
