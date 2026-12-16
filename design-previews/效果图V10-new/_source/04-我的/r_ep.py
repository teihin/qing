# -*- coding: utf-8 -*-
"""按 prefab JSON 静态渲染 panelEscapePenalty（750x1624），用于与效果图逐像素核对。"""
import json, glob, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = '/Volumes/SSD/qing'
FONT_PATH = ROOT + '/assets/font/PingFF.ttf'
W, H = 750, 1624

uu2path = {}
for m in glob.glob(ROOT + '/assets/**/*.png.meta', recursive=True):
    try:
        j = json.load(open(m, encoding='utf-8'))
    except Exception:
        continue
    for k, v in (j.get('subMetas') or {}).items():
        uu2path[v['uuid']] = m[:-5]

tex_cache = {}
font_cache = {}


def font(sz):
    if sz not in font_cache:
        font_cache[sz] = ImageFont.truetype(FONT_PATH, sz)
    return font_cache[sz]


def tex(uuid):
    if uuid not in tex_cache:
        tex_cache[uuid] = Image.open(uu2path[uuid]).convert('RGBA')
    return tex_cache[uuid]


def nine_slice(im, w, h, border=16):
    sw, sh = im.size
    if (w, h) == (sw, sh):
        return im
    out = Image.new('RGBA', (w, h))
    xs_s = [(0, border), (border, sw - border), (sw - border, sw)]
    ys_s = [(0, border), (border, sh - border), (sh - border, sh)]
    xs_d = [0, border, w - border, w]
    ys_d = [0, border, h - border, h]
    for iy in range(3):
        for ix in range(3):
            piece = im.crop((xs_s[ix][0], ys_s[iy][0], xs_s[ix][1], ys_s[iy][1]))
            dw = xs_d[ix + 1] - xs_d[ix]; dh = ys_d[iy + 1] - ys_d[iy]
            if piece.width and piece.height and dw > 0 and dh > 0:
                out.paste(piece.resize((dw, dh), Image.BILINEAR), (xs_d[ix], ys_d[iy]))
    return out


def draw_label(canvas, node_id, d, x, y, w, h, clip=None):
    """在 (x,y) 为中心、w×h 的框内画 Label。"""
    comps = [d[c['__id__']] for c in d[node_id]['_components']]
    lab = next((c for c in comps if c['__type__'] == 'cc.Label'), None)
    if lab is None:
        return
    text = lab.get('_string', '')
    if text == '':
        return
    fs = lab['_fontSize']; lh = lab['_lineHeight']
    al = lab['_N$horizontalAlign']; ov = lab['_N$overflow']
    col = d[node_id]['_color']
    color = (col['r'], col['g'], col['b'], col['a'])
    f = font(fs)
    meas = ImageDraw.Draw(Image.new('L', (4, 4)))
    if ov == 2:  # SHRINK
        while fs > 6 and meas.textlength(text, font=f) > w:
            fs -= 1
            f = font(fs)
    outline = next((c for c in comps if c['__type__'] == 'cc.LabelOutline' and c.get('_enabled', True)), None)
    lines = text.split('\n')
    img = Image.new('RGBA', (int(w) + 4, int(h) + 4), (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)
    total_h = len(lines) * lh
    top = (img.height - total_h) / 2.0
    for i, ln in enumerate(lines):
        tw = meas.textlength(ln, font=f)
        if al == 0:
            tx = 2
        elif al == 2:
            tx = 2 + w - tw
        else:
            tx = 2 + (w - tw) / 2.0
        ty = top + i * lh + lh / 2.0
        if outline is not None:
            oc = outline['_color']
            dr.text((tx, ty), ln, font=f, fill=color, anchor='lm',
                    stroke_width=max(1, int(round(outline.get('_width', 1)))), stroke_fill=(oc['r'], oc['g'], oc['b'], oc['a']))
        else:
            dr.text((tx, ty), ln, font=f, fill=color, anchor='lm')
    canvas.alpha_composite(img, (int(round(x - w / 2.0 - 2)), int(round(y - h / 2.0 - 2))))


def resolve(d, i, pw, ph, px, py, out):
    """返回 (cx, cy, w, h) 及 widget 调整后的尺寸；px,py 为父中心（屏幕坐标，y 向下）。"""
    n = d[i]
    w = n['_contentSize']['width']; h = n['_contentSize']['height']
    ax = n['_anchorPoint']['x']; ay = n['_anchorPoint']['y']
    pos = n['_trs']['array']
    lx, ly = pos[0], pos[1]
    for c in n['_components']:
        co = d[c['__id__']]
        if co['__type__'] == 'cc.Widget' and co.get('_enabled', True):
            fl = co['_alignFlags']
            TOP, MID, BOT, LEFT, CENTER, RIGHT = 1, 2, 4, 8, 16, 32
            top = co['_top']; bottom = co['_bottom']; left = co['_left']; right = co['_right']
            hc = co['_horizontalCenter']; vc = co['_verticalCenter']
            if (fl & LEFT) and (fl & RIGHT):
                w = pw - left - right
                lx = -pw / 2.0 + left + ax * w
            elif fl & LEFT:
                lx = -pw / 2.0 + left + ax * w
            elif fl & RIGHT:
                lx = pw / 2.0 - right - (1 - ax) * w
            elif fl & CENTER:
                lx = hc
            if (fl & TOP) and (fl & BOT):
                h = ph - top - bottom
                top_edge = ph / 2.0 - top
                ly = top_edge - ay * h
            elif fl & TOP:
                ly = ph / 2.0 - top - ay * h
            elif fl & BOT:
                ly = -ph / 2.0 + bottom + (1 - ay) * h
            elif fl & MID:
                ly = vc
    cx = px + lx + (0.5 - ax) * w
    cy = py - (ly + (ay - 0.5) * h)
    out[i] = (cx, cy, w, h)
    return cx, cy, w, h, ax, ay


def render_node_tree(d, i, parent_frame, canvas, mask_rect=None):
    """递归渲染节点 i；parent_frame=(px,py,pw,ph) 父中心与尺寸。"""
    n = d[i]
    if not n.get('_active', True):
        return
    px, py, pw, ph = parent_frame
    cx, cy, w, h, ax, ay = resolve_cached(d, i, pw, ph, px, py)
    # 组件
    for c in n['_components']:
        co = d[c['__id__']]
        if not co.get('_enabled', True):
            continue
        t = co['__type__']
        if t == 'cc.Sprite':
            uuid = (co.get('_spriteFrame') or {}).get('__uuid__')
            if uuid and uuid in uu2path:
                im = tex(uuid)
                if co['_type'] == 1:
                    im2 = nine_slice(im, int(round(w)), int(round(h)), 16)
                elif im.size != (int(round(w)), int(round(h))):
                    im2 = im.resize((max(1, int(round(w))), max(1, int(round(h)))), Image.BILINEAR)
                else:
                    im2 = im
                layer = Image.new('RGBA', (W, H), (0, 0, 0, 0))
                layer.alpha_composite(im2, (int(round(cx - w * ax)), int(round(cy - h * ay))))
                canvas.alpha_composite(layer)
        elif t == 'cc.Label':
            layer = Image.new('RGBA', (W, H), (0, 0, 0, 0))
            draw_label(layer, i, d, cx, cy, w, h)
            canvas.alpha_composite(layer)
    # 子节点
    clip = None
    comps = [d[c['__id__']] for c in n['_components']]
    if any(c['__type__'] == 'cc.Mask' for c in comps):
        clip = (cx - w * ax, cy - h * ay, int(round(w)), int(round(h)))
    frame = (cx, cy, w, h)
    before = canvas.copy() if clip else None
    for ch in n['_children']:
        render_node_tree(d, ch['__id__'], frame, canvas)
    if clip:
        crop = canvas.crop((clip[0], clip[1], clip[0] + clip[2], clip[1] + clip[3]))
        canvas.paste(before)
        canvas.alpha_composite(crop, (clip[0], clip[1]))


_frame_cache = {}


def resolve_cached(d, i, pw, ph, px, py):
    return resolve(d, i, pw, ph, px, py, _frame_cache)


# ---------------- 主流程 ----------------
prefab = json.load(open(ROOT + '/assets/resources/UI/panelEscapePenalty.prefab', encoding='utf-8'))
row_prefab = json.load(open(ROOT + '/assets/resources/Prefabs/逃跑惩罚记录对象.prefab', encoding='utf-8'))

canvas = Image.new('RGBA', (W, H), (34, 8, 11, 255))
# 根 widget 按 750x1624 解析
root_frame = (375.0, 812.0, 750.0, 1624.0)

# 渲染根（不含动态列表行）
rows_data = [
    ('21:38', '阿泰', '-1280', '星辰俱乐部', False, '星辰1号桌'),
    ('21:22', '老周', '-350.5', '星辰俱乐部', True, '星辰2号桌'),
    ('20:55', '云姐', '-640', '云顶俱乐部', False, '云顶至尊桌'),
    ('20:31', '阿泰', '-80', '星辰俱乐部', False, '星辰3号桌'),
    ('19:48', '小鱼儿', '-1500', '云顶俱乐部', False, '云顶1号桌'),
    ('19:10', '老周', '-220', '星辰俱乐部', False, '星辰1号桌'),
    ('18:37', '云姐', '-960', '云顶俱乐部', True, '云顶2号桌'),
    ('17:52', '阿泰', '-500', '星辰俱乐部', False, '星辰2号桌'),
    ('17:20', '小鱼儿', '-320', '云顶俱乐部', False, '云顶至尊桌'),
    ('16:48', '老周', '-760', '星辰俱乐部', False, '星辰1号桌'),
]


def draw_rows(canvas, d):
    """读取 列表/view/content 的矩形，按 Layout 纵向排 10 行。"""
    # 先算列表 view 位置
    frame = {}
    def walk(i, pf):
        n = d[i]
        px, py, pw, ph = pf
        cx, cy, w, h, ax, ay = resolve(d, i, pw, ph, px, py, frame)
        if n['_name'] == 'content':
            return (cx, cy, w, h, ax, ay)
        for ch in n['_children']:
            r = walk(ch['__id__'], (cx, cy, w, h))
            if r: return r
        return None
    # 手动沿路径：列表(35) -> view(36) -> content(37)
    cx, cy, w, h, ax, ay = resolve(d, 1, *[812, 750, 1624], 375, 812, frame) if False else (375, 812, 1624 - 334 - 120, 334 + (1624 - 334 - 120) / 2.0, 0.5, 0.5)
    # 用真实解析：
    root_cx, root_cy = 375.0, 812.0
    r = resolve(d, 35, 750, 1624, root_cx, root_cy, frame)
    lcx, lcy, lw, lh = r[0], r[1], r[2], r[3]
    r = resolve(d, 36, lw, lh, lcx, lcy, frame)
    vcx, vcy, vw, vh = r[0], r[1], r[2], r[3]
    r = resolve(d, 37, vw, vh, vcx, vcy, frame)
    ccx, ccy, cw, ch = r[0], r[1], r[2], r[3]
    cax, cay = d[37]['_anchorPoint']['x'], d[37]['_anchorPoint']['y']
    # content 顶部（widget top=0 与 anchor y=1）
    top_y = ccy - ch / 2.0
    spacing = 10
    total = len(rows_data) * 100 + (len(rows_data) - 1) * spacing
    if d[37] and any(d[c['__id__']]['__type__'] == 'cc.Layout' for c in d[37]['_components']):
        for c in d[37]['_components']:
            co = d[c['__id__']]
            if co['__type__'] == 'cc.Layout':
                spacing = co['_N$spacingY']
        total = len(rows_data) * 100 + (len(rows_data) - 1) * spacing
    # 行底 top 对齐 layout 顶部 = content 顶部（content 高度被 resize 到 total）
    out_layer = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    for idx, (tm, name, money, club, pending, room) in enumerate(rows_data):
        rd = json.loads(json.dumps(row_prefab))
        # 应用脚本逻辑
        def find(rd, nm):
            for j, o in enumerate(rd):
                if isinstance(o, dict) and o.get('__type__') == 'cc.Node' and o.get('_name') == nm:
                    return j
        def setlab(nm, txt):
            j = find(rd, nm)
            for c in rd[j]['_components']:
                co = rd[c['__id__']]
                if co['__type__'] == 'cc.Label':
                    co['_string'] = txt; co['_N$string'] = txt
        setlab('time', tm); setlab('name', name); setlab('money', money); setlab('club', club); setlab('room', room)
        cj = find(rd, 'club')
        sub = find(rd, '待结转')
        rd[sub]['_active'] = pending
        rd[cj]['_trs']['array'][1] = 11 if pending else 0
        mj = find(rd, 'money')
        rd[mj]['_color'] = {'__type__': 'cc.Color', 'r': 167, 'g': 231, 'b': 29, 'a': 255}
        # 行中心：y = top_y + idx*(100+spacing) + 50；x 居中于 view
        row_cy = top_y + idx * (100 + spacing) + 50
        row_frame = (vcx, row_cy, cw, 100)
        tmp = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        # 渲染行根（行根 widget fl40 相对 content 宽 698）
        _frame_cache.clear()
        def render_row(i, pf, tgt):
            n = rd[i]
            if not n.get('_active', True):
                return
            px, py, pw, ph = pf
            cx, cy, w, h, ax, ay = resolve(rd, i, pw, ph, px, py, {})
            # fl40 只拉伸宽度，高度保持 100
            for c in n['_components']:
                co = rd[c['__id__']]
                if not co.get('_enabled', True):
                    continue
                if co['__type__'] == 'cc.Sprite':
                    uuid = (co.get('_spriteFrame') or {}).get('__uuid__')
                    if uuid and uuid in uu2path:
                        im = tex(uuid)
                        im2 = nine_slice(im, int(round(w)), int(round(h)), 16) if co['_type'] == 1 else im.resize((int(round(w)), int(round(h))), Image.BILINEAR)
                        tgt.alpha_composite(im2, (int(round(cx - w * ax)), int(round(cy - h * ay))))
                elif co['__type__'] == 'cc.Label':
                    draw_label(tgt, i, rd, cx, cy, w, h)
            for chx in n['_children']:
                render_row(chx['__id__'], (cx, cy, w, h), tgt)
        render_row(1, row_frame, out_layer)
    # 裁剪到 view 矩形
    clip = (int(round(vcx - vw / 2)), int(round(vcy - vh / 2)), int(round(vw)), int(round(vh)))
    crop = out_layer.crop((clip[0], clip[1], clip[0] + clip[2], clip[1] + clip[3]))
    canvas.alpha_composite(crop, (clip[0], clip[1]))


# 根渲染（跳过 content 无子节点）
_frame_cache.clear()
render_node_tree_canvas = canvas
# 手动按根子节点顺序渲染，列表处补行
n_root = prefab[1]
# 背景、标题栏、汇总卡、表头底、表头
for ch in (2, 89, 109, 6, 140):
    render_node_tree(prefab, ch, root_frame, canvas)
draw_rows(canvas, prefab)
# 分页
render_node_tree(prefab, 48, root_frame, canvas)

canvas.convert('RGB').save('/tmp/ep/render.png')
print('saved /tmp/ep/render.png')