# -*- coding: utf-8 -*-
import os, sys, json, copy
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from render_previews_v10 import *

GAME_PREFAB = os.path.join(ROOT, 'assets/resources/UI/panelGameView.prefab')
ROW_PREFAB = os.path.join(ROOT, 'assets/resources/Prefabs/带入记录.prefab')
WATCH_PREFAB = os.path.join(ROOT, 'assets/resources/Prefabs/观战对象.prefab')
MSG_PREFAB = os.path.join(ROOT, 'assets/resources/UI/panelMessage.prefab')

def apply_widgets(d, idx, pw, ph):
    """在数据副本上模拟 Widget 对齐：pw/ph 为父节点尺寸（父锚点可能非中心）。"""
    n = d[idx]
    pa = n.get('_anchorPoint', {'x': 0.5, 'y': 0.5})
    pax, pay = pa.get('x', 0.5), pa.get('y', 0.5)
    left = -pax * pw; right = (1 - pax) * pw
    bot = -pay * ph; top = (1 - pay) * ph
    for ci, c in enumerate(n.get('_children', [])):
        ci = c['__id__']
        ch = d[ci]
        wg = None
        for cc in ch.get('_components', []):
            co = d[cc['__id__']]
            if co.get('__type__') == 'cc.Widget' and co.get('_enabled', True):
                wg = co
        w = ch['_contentSize']['width']; h = ch['_contentSize']['height']
        ax = ch.get('_anchorPoint', {'x': 0.5, 'y': 0.5}).get('x', 0.5)
        ay = ch.get('_anchorPoint', {'x': 0.5, 'y': 0.5}).get('y', 0.5)
        if wg:
            f = wg.get('_alignFlags', 0)
            L = wg.get('_left', 0); R = wg.get('_right', 0); T = wg.get('_top', 0); B = wg.get('_bottom', 0)
            x, y = ch['_trs']['array'][0], ch['_trs']['array'][1]
            if (f & 1) and (f & 4):
                h = (top - T) - (bot + B); y = (bot + B) + ay * h
            elif f & 1:
                y = (top - T) - (1 - ay) * h
            elif f & 4:
                y = (bot + B) + ay * h
            if (f & 8) and (f & 32):
                w = (right - R) - (left + L); x = (left + L) + ax * w
            elif f & 8:
                x = (left + L) + ax * w
            elif f & 32:
                x = (right - R) - (1 - ax) * w
            ch['_contentSize']['width'] = w; ch['_contentSize']['height'] = h
            ch['_trs']['array'][0] = x; ch['_trs']['array'][1] = y
        apply_widgets(d, ci, w, h)

def fmt_days(n):
    return '封禁 %d 天' % n

def render_security(tab, H, out_name):
    d = json.load(open(GAME_PREFAB, encoding='utf-8'))
    r = find_idx(d, 1, '安全卫士')
    d[r]['_active'] = True
    lay = find_idx(d, r, '面板/关闭层')
    # 根尺寸
    d[r]['_contentSize']['width'] = 750; d[r]['_contentSize']['height'] = H
    # 面板垂直居中
    panel = find_idx(d, r, '面板')
    d[panel]['_trs']['array'][1] = 0
    # 背景
    bg = base_bg(750, H, dim=0.32, blur=3.5)
    add_mask(bg, 135)
    # 固定 active 状态
    def setact(name, on):
        i = find_idx(d, r, name)
        if i is not None: d[i]['_active'] = bool(on)
    lo = {}; lc = {}
    t0 = find_idx(d, r, '安全卫士Tab0'); t1 = find_idx(d, r, '安全卫士Tab1')
    if t0 is not None and t1 is not None:
        for tabnode, on in ((t0, tab == 0), (t1, tab == 1)):
            z = find_idx(d, tabnode, '选中图'); w = find_idx(d, tabnode, '未选图')
            if z is not None: d[z]['_active'] = bool(on)
            if w is not None: d[w]['_active'] = not bool(on)
    if tab == 0:
        setact('主Tab', True); setact('名单Tab', False)
        for nm, val in [('近30天数','10'), ('近3天数','5')]:
            i = find_idx(d, r, nm)
            if i is not None: lo[i] = val
            else: print('WARN stat', nm)
    else:
        setact('主Tab', False); setact('名单Tab', True)
        content = find_idx(d, r, 'content')
        tpl = find_idx(d, r, '行模板')
        if tpl is None:
            print('no 行模板'); return
        # 模板停用，克隆一行
        d[tpl]['_active'] = False
        row = clone_subtree(d, tpl)
        d[row]['_parent'] = {'__id__': content}
        d[row]['_active'] = True
        d[row]['_trs']['array'][1] = -37
        d[content]['_children'].append({'__id__': row})
        d[content]['_contentSize']['height'] = 84
        for nm, val in [('昵称','黑的粉色发'), ('ID','112345'), ('原因','房家'), ('封禁天数', fmt_days(30))]:
            i = find_idx(d, row, nm)
            if i is not None: lo[i] = val
            else: print('WARN row label missing', nm)
    cv = bg.copy()
    rd = Renderer(d, cv, r, 375, H / 2.0, label_override=lo, label_color=lc)
    rd.render()
    cv.convert('RGB').save(os.path.join(OUT, out_name))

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
COL_POS = (255, 74, 64, 255)
COL_NEG = (182, 204, 72, 255)
COL_ZERO = (236, 222, 198, 255)
COL_SOLD_POS = (246, 86, 74, 255)
COL_SOLD_NEG = (176, 196, 76, 255)
COL_SOLD_ZERO = (196, 176, 150, 255)
COL_HINT = (198, 176, 144, 255)
COL_NAME = (246, 228, 196, 255)
COL_SUB = (176, 160, 138, 255)
COL_SOLD_NAME = (196, 176, 150, 255)
COL_SOLD_SUB = (160, 145, 128, 255)
COL_TIME = (214, 188, 150, 255)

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
    panel_scale = d[r]['_trs']['array'][2]  # 0.84：整窗缩为大半屏
    apply_widgets(d, r, 750, H)
    bg = base_bg(750, H, dim=0.42, blur=2.2)
    add_mask(bg, 58)
    cv = bg.copy()
    # 面板先画到透明层，再整体按 root scale 缩小合成到牌桌底图上
    layer = Image.new('RGBA', (750, H), (0, 0, 0, 0))
    st = find_idx(d, r, 'V8状态'); lo = {}; lc = {}
    if st is not None:
        lo[st] = '已开启'; lc[st] = (236, 222, 198, 255)
    pr = find_idx(d, r, 'V8价格')
    if pr is not None:
        lo[pr] = '20 轮/次'; lc[pr] = (198, 176, 144, 255)
    rd = Renderer(d, layer, r, 375, H / 2.0, skip={'V8遮罩'}, label_override=lo, label_color=lc)
    rd.render()
    # 列表区
    lst = find_idx(d, r, '战绩列表'); view = find_idx(d, lst, 'view'); content = find_idx(d, view, 'content')
    lst_y = d[lst]['_trs']['array'][1]
    lst_h = d[lst]['_contentSize']['height']
    list_top_screen = H / 2.0 - (lst_y + lst_h / 2.0)   # 顶部（内容锚点）
    list_bot_screen = H / 2.0 - (lst_y - lst_h / 2.0)
    cx = 375 + 1  # 列表 x=+1
    row_w, row_h = 670, 68
    gap = 10
    dy = 0.0
    for kind, name, buyin, score, _x, cd in RECORD_ROWS:
        hh = 48 if kind == 'hint' else row_h
        center_y = list_top_screen + dy + hh / 2.0
        if center_y - hh / 2 >= list_bot_screen:
            break
        if kind == 'live':
            rv = paste_prefab_row(ROW_PREFAB, row_w, row_h,
                overrides={'name': name, 'in': buyin, 'score': score, 'countdown': cd},
                active_off=['V8结算底', 'V8本人', 'V8离桌', 'V8分隔'], active_on=['底', 'head', 'ring', 'name', 'in', 'score', 'countdown'],
                label_color={'name': COL_NAME, 'in': COL_SUB, 'score': score_col(score), 'countdown': COL_TIME})
            add_avatar(rv, 44, 34, 56)
            ring = Image.open(os.path.join(ROOT, 'assets/V10/19-实时战绩/record_avatar_ring_v10.png')).convert('RGBA').resize((62, 62), Image.LANCZOS)
            rv.alpha_composite(ring, (44 - 31, 34 - 31))
            layer.alpha_composite(rv, (int(round(cx - row_w / 2)), int(round(center_y - row_h / 2))))
        elif kind == 'sold':
            rv = paste_prefab_row(ROW_PREFAB, row_w, row_h,
                overrides={'name': name, 'in': buyin, 'score': score, 'countdown': ''},
                active_off=['底', 'V8本人', 'V8离桌', 'V8分隔'], active_on=['V8结算底', 'head', 'ring', 'name', 'in', 'score'],
                label_color={'name': COL_SOLD_NAME, 'in': COL_SOLD_SUB, 'score': score_col(score, True)})
            add_avatar(rv, 44, 34, 56)
            ring = Image.open(os.path.join(ROOT, 'assets/V10/19-实时战绩/record_avatar_ring_v10.png')).convert('RGBA').resize((62, 62), Image.LANCZOS)
            rv.alpha_composite(ring, (44 - 31, 34 - 31))
            layer.alpha_composite(rv, (int(round(cx - row_w / 2)), int(round(center_y - row_h / 2))))
        else:
            # 分隔提示行：真实切图 V8分隔（两侧菱形金线，中间留空） + 居中文字
            hrow = Image.new('RGBA', (row_w, hh), (0, 0, 0, 0))
            sep = Image.open(os.path.join(ROOT, 'assets/V10/19-实时战绩/record_divide_line_v10.png')).convert('RGBA').resize((row_w, hh), Image.LANCZOS)
            hrow.alpha_composite(sep, (0, 0))
            dr = ImageDraw.Draw(hrow)
            font = get_font(18)
            bb = dr.textbbox((0, 0), name, font=font)
            tw = bb[2] - bb[0]
            dr.text(((row_w - tw) / 2, (hh - 18) / 2 - 1), name, font=font, fill=COL_HINT)
            layer.alpha_composite(hrow, (int(round(cx - row_w / 2)), int(round(center_y - hh / 2))))
        dy += hh + gap
    # 围观对象
    wl = find_idx(d, r, '围观列表')
    wl_h = d[wl]['_contentSize']['height']; wl_w = d[wl]['_contentSize']['width']
    wl_y = d[wl]['_trs']['array'][1]  # 已由 widget
    wl_top = H / 2.0 - (wl_y + wl_h / 2.0)
    wl_left = 375 + d[wl]['_trs']['array'][0] - wl_w / 2.0
    item = paste_prefab_row(WATCH_PREFAB, 180, 56, overrides={'name': '摸鱼'})
    layer.alpha_composite(item, (int(round(wl_left + 14)), int(round(wl_top + 4))))
    # 整体按 root scale 缩放后居中贴到牌桌底图
    lw, lh = int(round(750 * panel_scale)), int(round(H * panel_scale))
    scaled = layer.resize((lw, lh), Image.LANCZOS)
    cv.alpha_composite(scaled, ((750 - lw) // 2, (H - lh) // 2))
    cv.convert('RGB').save(os.path.join(OUT, out_name))

MSG_ROWS = [
    ('旺旺[测试]（群主）', '12月5日', '玩家 摸鱼 上分 20000 成功'),
    ('a1 [A1test]（群主）', '', '开始聊天'),
    ('真不错 [测试砖石扣费]（群主）', '', '开始聊天'),
    ('1 [港口璇]（群主）', '', '开始聊天'),
]

def render_message(H, out_name):
    d = json.load(open(MSG_PREFAB, encoding='utf-8'))
    r = 1
    d[r]['_active'] = True
    d[r]['_contentSize']['width'] = 750; d[r]['_contentSize']['height'] = H
    d[r]['_trs']['array'][0] = 375; d[r]['_trs']['array'][1] = H / 2.0
    apply_widgets(d, r, 750, H)
    # 游戏内浮层节点默认 inactive，这里打开并跳过绘制用遮罩
    ov = find_idx(d, r, '游戏内遮罩')
    if ov is not None:
        d[ov]['_active'] = True
    hb = find_idx(d, r, '聊天托管')
    if hb is not None:
        d[hb]['_active'] = False
    bfs = find_idx(d, r, 'BF开关')
    if bfs is not None:
        d[bfs]['_active'] = False
    bgn = find_idx(d, r, '背景')
    if bgn is not None:
        d[bgn]['_active'] = False
    bg = base_bg(750, H, dim=1.0, blur=1.2)
    # 顶部轻度压暗，模拟浮层遮罩实际叠加
    cv = bg.copy()
    lo = {}; lc = {}
    rd = Renderer(d, cv, r, 375, H / 2.0, skip={'游戏内遮罩'}, label_override=lo, label_color=lc)
    rd.render()
    # 消息模板行
    lst = find_idx(d, r, '列表')
    content = find_idx(d, find_idx(d, lst, 'view'), 'content')
    tpl = find_idx(d, content, '会话项')
    ret = find_idx(d, r, '返回')
    if ret is not None: d[ret]['_active'] = True
    ref = find_idx(d, r, '刷新')
    if ref is not None: d[ref]['_active'] = True
    lst_y = d[lst]['_trs']['array'][1]; lst_h = d[lst]['_contentSize']['height']
    d[content]['_trs']['array'][1] = lst_h / 2.0
    list_top = H / 2.0 - (lst_y + lst_h / 2.0)
    cx = 375 + d[lst]['_trs']['array'][0] if lst else 375
    row_w, row_h, gap = 692, 112, 20
    # 直接在 d 中放模板克隆（带数据 override）渲染整页更简单
    cv = bg.copy()
    lo = {}; lc = {}
    if tpl is not None:
        d[tpl]['_active'] = False
        for i, (nick, tm, txt) in enumerate(MSG_ROWS):
            row = clone_subtree(d, tpl)
            d[row]['_parent'] = {'__id__': content}
            d[row]['_active'] = True
            d[row]['_trs']['array'][1] = -(row_h / 2.0 + i * (row_h + gap))
            d[content]['_children'].append({'__id__': row})
            for nm, val in [('昵称', nick), ('时间', tm), ('预览', txt)]:
                j = find_idx(d, row, nm)
                if j is None: print('WARN msg label missing', nm); continue
                lo[j] = val
                if nm == '昵称': lc[j] = (246, 228, 196, 255)
                elif nm == '预览': lc[j] = (170, 164, 160, 255)
                elif nm == '时间': lc[j] = (150, 140, 126, 255)
            # 设计图各行均无红点
            dot = find_idx(d, row, '红点')
            if dot is not None: d[dot]['_active'] = False
        d[content]['_contentSize']['height'] = 4 * row_h + 3 * gap
    rd = Renderer(d, cv, r, 375, H / 2.0, label_override=lo, label_color=lc)
    rd.render()
    cv.convert('RGB').save(os.path.join(OUT, out_name))

if __name__ == '__main__':
    render_security(0, 1624, 'sg_main_1624.png')
    render_security(1, 1624, 'sg_list_1624.png')
    render_security(0, 1334, 'sg_main_1334.png')
    render_security(1, 1334, 'sg_list_1334.png')
    render_record(1624, 'record_1624.png')
    render_record(1334, 'record_1334.png')
    render_message(1624, 'msg_1624.png')
    render_message(1334, 'msg_1334.png')
    print('done')