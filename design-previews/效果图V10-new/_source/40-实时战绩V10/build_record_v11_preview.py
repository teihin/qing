# -*- coding: utf-8 -*-
"""按更新后的 panelGameView.prefab + 带入记录.prefab + 观战对象.prefab 渲染实时战绩 V11 实机落地预览。"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from render_previews_v10 import *
from build_previews_v10 import apply_widgets
from PIL import ImageDraw

GAME_PREFAB = os.path.join(ROOT, 'assets/resources/UI/panelGameView.prefab')
ROW_PREFAB = os.path.join(ROOT, 'assets/resources/Prefabs/带入记录.prefab')
WATCH_PREFAB = os.path.join(ROOT, 'assets/resources/Prefabs/观战对象.prefab')
OUT = os.path.join(ROOT, 'design-previews/效果图V10-new/40-实时战绩V10')

RECORD_ROWS = [
    ('live', '陆野竹', '5,000', '+1,666', '', '01:13'),
    ('live', '林知夏', '5,000', '-258', '', '00:50'),
    ('live', '沈知意', '5,000', '+229', '', '01:25'),
    ('live', '周予安', '5,000', '-560', '', '01:05'),
    ('live', '江砚', '5,000', '-4,700', '', '00:57'),
    ('hint', '以下为已结算记录', '', '', '', ''),
    ('sold', '归鹤鸣', '1,000', '+3,574', '—', ''),
    ('hint', '没有更多记录', '', '', '', ''),
]
COL_POS = (250, 42, 42, 255); COL_NEG = (150, 230, 40, 255); COL_ZERO = (240, 236, 228, 255)
COL_SOLD_POS = (250, 42, 42, 255); COL_SOLD_NEG = (150, 230, 40, 255); COL_SOLD_ZERO = (240, 236, 228, 255)
COL_HINT = (232, 204, 130, 255); COL_NAME = (244, 240, 234, 255); COL_SUB = (244, 240, 234, 255)
COL_SOLD_NAME = (244, 240, 234, 255); COL_SOLD_SUB = (244, 240, 234, 255); COL_TIME = (244, 240, 234, 255)

def score_col(v, sold=False):
    s = str(v)
    if s.startswith('+'): return COL_SOLD_POS if sold else COL_POS
    if s.startswith('-'): return COL_SOLD_NEG if sold else COL_NEG
    return COL_SOLD_ZERO if sold else COL_ZERO

def render_record(H, out_name):
    d = json.load(open(GAME_PREFAB, encoding='utf-8'))
    r = find_idx(d, 1, '实时战绩')
    d[r]['_active'] = True
    d[r]['_contentSize']['width'] = 750; d[r]['_contentSize']['height'] = H
    d[r]['_trs']['array'][0] = 0; d[r]['_trs']['array'][1] = 0
    panel_scale = d[r]['_trs']['array'][2]
    apply_widgets(d, r, 750, H)
    bg = base_bg(750, H, dim=0.05, blur=1.0)
    add_mask(bg, 0)
    cv = bg.copy()
    layer = Image.new('RGBA', (750, H), (0, 0, 0, 0))
    st = find_idx(d, r, 'V8状态'); lo = {}; lc = {}
    if st is not None: lo[st] = '已开启'; lc[st] = (244, 240, 232, 255)
    pr = find_idx(d, r, 'V8价格')
    if pr is not None: lo[pr] = '20 轮/次'; lc[pr] = (166, 160, 152, 255)
    rd = Renderer(d, layer, r, 375, H / 2.0, skip={'V8遮罩'}, label_override=lo, label_color=lc)
    rd.render()
    lst = find_idx(d, r, '战绩列表'); view = find_idx(d, lst, 'view'); content = find_idx(d, view, 'content')
    lst_y = d[lst]['_trs']['array'][1]; lst_h = d[lst]['_contentSize']['height']
    list_top_screen = H / 2.0 - (lst_y + lst_h / 2.0)
    list_bot_screen = H / 2.0 - (lst_y - lst_h / 2.0)
    row_w, row_h = 544, 66; gap = 9
    cx = 375 + d[lst]['_trs']['array'][0]
    dy = 0.0
    for kind, name, buyin, score, _x, cd in RECORD_ROWS:
        hh = 54 if kind == 'hint' else row_h
        center_y = list_top_screen + dy + hh / 2.0
        if center_y + hh / 2 > list_bot_screen + 1: break
        if kind == 'live':
            rv = paste_prefab_row(ROW_PREFAB, row_w, row_h,
                overrides={'name': name, 'in': buyin, 'score': score, 'countdown': cd},
                active_off=['V8结算底', 'V8本人', 'V8离桌', 'V8分隔'],
                active_on=['底', 'head', 'ring', 'name', 'in', 'score', 'countdown'],
                label_color={'name': COL_NAME, 'in': COL_SUB, 'score': score_col(score), 'countdown': COL_TIME})
            add_avatar(rv, 39, 33, 46)
            ring = Image.open(os.path.join(ROOT, 'assets/V10/19-实时战绩/record_avatar_ring_v10.png')).convert('RGBA').resize((50, 50), Image.LANCZOS)
            rv.alpha_composite(ring, (39 - 25, 33 - 25))
            layer.alpha_composite(rv, (int(round(cx - row_w / 2)), int(round(center_y - row_h / 2))))
        elif kind == 'sold':
            rv = paste_prefab_row(ROW_PREFAB, row_w, row_h,
                overrides={'name': name, 'in': buyin, 'score': score, 'countdown': ''},
                active_off=['底', 'V8本人', 'V8离桌', 'V8分隔'],
                active_on=['V8结算底', 'head', 'ring', 'name', 'in', 'score'],
                label_color={'name': COL_SOLD_NAME, 'in': COL_SOLD_SUB, 'score': score_col(score, True)})
            add_avatar(rv, 39, 33, 46)
            ring = Image.open(os.path.join(ROOT, 'assets/V10/19-实时战绩/record_avatar_ring_v10.png')).convert('RGBA').resize((50, 50), Image.LANCZOS)
            rv.alpha_composite(ring, (39 - 25, 33 - 25))
            layer.alpha_composite(rv, (int(round(cx - row_w / 2)), int(round(center_y - row_h / 2))))
        else:
            hrow = Image.new('RGBA', (row_w, hh), (0, 0, 0, 0))
            sep = Image.open(os.path.join(ROOT, 'assets/V10/19-实时战绩/record_divide_line_v10.png')).convert('RGBA').resize((row_w, hh), Image.LANCZOS)
            hrow.alpha_composite(sep, (0, 0))
            dr = ImageDraw.Draw(hrow); font = get_font(22)
            bb = dr.textbbox((0, 0), name, font=font); tw = bb[2] - bb[0]
            dr.text(((row_w - tw) / 2, (hh - 22) / 2 - 1), name, font=font, fill=COL_HINT)
            layer.alpha_composite(hrow, (int(round(cx - row_w / 2)), int(round(center_y - hh / 2))))
        dy += hh + gap
    wl = find_idx(d, r, '围观列表')
    wl_h = d[wl]['_contentSize']['height']; wl_w = d[wl]['_contentSize']['width']
    wl_y = d[wl]['_trs']['array'][1]
    wl_top = H / 2.0 - (wl_y + wl_h / 2.0)
    wl_left = 375 + d[wl]['_trs']['array'][0] - wl_w / 2.0
    item = paste_prefab_row(WATCH_PREFAB, 210, 84, overrides={'name': '摸鱼'})
    add_avatar(item, 55, 42, 70)
    ring = Image.open(os.path.join(ROOT, 'assets/V10/19-实时战绩/record_avatar_ring_v10.png')).convert('RGBA').resize((74, 74), Image.LANCZOS)
    item.alpha_composite(ring, (55 - 37, 42 - 37))
    layer.alpha_composite(item, (int(round(wl_left + 16)), int(round(wl_top))))
    if abs(panel_scale - 1.0) > 1e-4:
        lw, lh = int(round(750 * panel_scale)), int(round(H * panel_scale))
        layer = layer.resize((lw, lh), Image.LANCZOS)
        cv.alpha_composite(layer, ((750 - lw) // 2, (H - lh) // 2))
    else:
        cv.alpha_composite(layer, (0, 0))
    cv.convert('RGB').save(os.path.join(OUT, out_name))

if __name__ == '__main__':
    render_record(1624, '05-实机落地V11-1624.png')
    render_record(1334, '06-实机落地V11-1334.png')
    print('done')
