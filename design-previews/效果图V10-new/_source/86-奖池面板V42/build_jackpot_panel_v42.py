#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 V42 奖池面板（三页）写入 panelGameView.prefab 与 drh8.fire，保留脚本契约节点路径。"""
import os, json, copy, random, string, base64

ROOT = '/Volumes/SSD/qing'
PREV = os.path.join(ROOT, 'design-previews/效果图V10-new/86-奖池面板V42')
D = os.path.join(ROOT, 'assets/V10/81-奖池面板V42')
PREFAB = os.path.join(ROOT, 'assets/resources/UI/panelGameView.prefab')
SCENE = os.path.join(ROOT, 'assets/Scenes/drh8.fire')
PING_UUID = 'fd7307b2-666e-4c26-963d-59f787cad6fb'
FNT_UUID = '248b22da-8f94-5dbb-b911-556f26c71ea3'
DEFAULT_MAT = 'eca5d2f2-8ef6-41c2-bbe6-f9c79d09c432'
SCENE_PREFAB_UUID = '1c485fb2-99c7-499b-a5e1-395955406b76'
DESIGN_W, DESIGN_H = 1088, 1445
CX, CY = 544.0, 722.5
S = 750.0 / 1088.0

random.seed(20261223)
_id_counter = [0]

def rid():
    _id_counter[0] += 1
    raw = ('v42node%04d' % _id_counter[0]).encode()
    return base64.b64encode(raw).decode().replace('=', '')[:22]

# 资源 sprite-frame uuid
def sf(name):
    m = json.load(open(os.path.join(D, name + '.png.meta')))
    return list(m['subMetas'].values())[0]['uuid']

SF = {
    'dim': sf('jp_dim'), 'bg': sf('jp_panel_bg'), 'title': sf('jp_title'), 'close': sf('jp_close'),
    'hero_over': sf('jp_hero_overview'), 'sec_over': sf('jp_section_overview'),
    'rule_over': sf('jp_rule_overview'),
    'hero_cur': sf('jp_hero_current'), 'sec_cur': sf('jp_section_current'),
    'table_cur': sf('jp_table_bg_current'), 'row_bg': sf('jp_row_bg'),
    'rule_cur': sf('jp_rule_current'),
    'hero_rec': sf('jp_hero_record'), 'no_winner': sf('jp_no_winner'),
    'sec_rec': sf('jp_section_record'), 'record_table': sf('jp_record_table_bg'),
    'record_empty': sf('jp_record_empty'),
}
for i in range(6):
    SF['tier%d' % i] = sf('jp_tier_%d' % i)
for i in range(5):
    SF['hand%d' % i] = sf('jp_hand_%d' % i)
for i in range(3):
    SF['tab%d_off' % i] = sf('jp_tab_%d_off' % i)
    SF['tab%d_on' % i] = sf('jp_tab_%d_on' % i)

# 字体数字墨迹中心相对行中心的偏移比例（112 画布中墨迹中心 51.5，行中 56 => -4.5）
def ink_y(target_y, fs):
    return target_y + 4.5 * fs / 112.0

def color(r, g, b, a=255):
    return {'__type__': 'cc.Color', 'r': r, 'g': g, 'b': b, 'a': a}

def vec2(x, y):
    return {'__type__': 'cc.Vec2', 'x': x, 'y': y}

def size(w, h):
    return {'__type__': 'cc.Size', 'width': w, 'height': h}

class Builder:
    def __init__(self, path, root_id, tpl):
        self.path = path
        self.d = json.load(open(path))
        self.root_id = root_id
        self.is_scene = path.endswith('.fire')
        self.root_obj = self.d[root_id]
        self.tpl = tpl
        # collect subtree (descendants only; keep root node itself)
        nodes = set()
        st = [c['__id__'] for c in self.d[root_id].get('_children', [])]
        while st:
            i = st.pop(); nodes.add(i)
            st += [c['__id__'] for c in self.d[i].get('_children', [])]
        ids = set(nodes)
        for ni in nodes:
            nd = self.d[ni]
            for c in nd.get('_components', []): ids.add(c['__id__'])
            if nd.get('_prefab'): ids.add(nd['_prefab']['__id__'])
        self.d[root_id]['_children'] = []
        # retain non-subtree objects, reindex references
        keep = [o for i, o in enumerate(self.d) if i not in ids]
        old_to_new = {}
        ni = 0
        for i in range(len(self.d)):
            if i not in ids:
                old_to_new[i] = ni; ni += 1
        def remap(x):
            if isinstance(x, dict):
                if '__id__' in x and isinstance(x['__id__'], int):
                    if x['__id__'] in old_to_new:
                        x['__id__'] = old_to_new[x['__id__']]
                    else:
                        raise RuntimeError('dangling ref to removed subtree: %r' % x)
                else:
                    for v in x.values(): remap(v)
            elif isinstance(x, list):
                for v in x: remap(v)
        for o in keep: remap(o)
        self.d = keep
        self.root_id = old_to_new[root_id]
        self.root_obj = self.d[self.root_id]

    def add(self, o):
        self.d.append(o)
        return len(self.d) - 1

    def prefab_info(self, root_ref, asset_ref):
        if self.is_scene:
            pi = {'__type__': 'cc.PrefabInfo', 'root': {'__id__': root_ref},
                  'asset': {'__uuid__': SCENE_PREFAB_UUID}, 'fileId': rid(), 'sync': False}
        else:
            pi = {'__type__': 'cc.PrefabInfo', 'root': {'__id__': root_ref},
                  'asset': {'__id__': asset_ref}, 'fileId': rid(), 'sync': False}
        return self.add(pi)

    def node(self, name, parent, w, h, x=0.0, y=0.0, active=True, anchor=(0.5, 0.5),
             scale=(1, 1), rot=0.0, col=None, prefab_root=None, asset_ref=0):
        o = {
            '__type__': 'cc.Node', '_name': name, '_objFlags': 0,
            '_parent': {'__id__': parent} if parent is not None else None,
            '_children': [], '_active': active, '_components': [],
            '_prefab': None, '_opacity': 255,
            '_color': col or color(255, 255, 255),
            '_contentSize': size(w, h), '_anchorPoint': vec2(*anchor),
            '_trs': {'__type__': 'TypedArray', 'ctor': 'Float64Array',
                     'array': [x, y, 0, 0, 0, 0, 1, scale[0], scale[1], 1]},
            '_eulerAngles': {'__type__': 'cc.Vec3', 'x': 0, 'y': 0, 'z': rot},
            '_skewX': 0, '_skewY': 0, '_is3DNode': False, '_groupIndex': 0, 'groupIndex': 0,
            '_id': rid() if self.is_scene else ''
        }
        nid = self.add(o)
        if prefab_root is not None:
            o['_prefab'] = {'__id__': self.prefab_info(prefab_root, asset_ref)}
        return nid

    def append_child(self, parent, child):
        self.d[parent]['_children'].append({'__id__': child})

    def add_comp(self, node_id, comp):
        comp['node'] = {'__id__': node_id}
        if self.is_scene:
            comp['_id'] = rid()
        cid = self.add(comp)
        self.d[node_id]['_components'].append({'__id__': cid})
        return cid

    def comp(self, typ):
        c = copy.deepcopy(self.tpl[typ])
        c.pop('_id', None)
        return c

    def sprite(self, node_id, frame_uuid, sprite_type=0, trim=False):
        c = self.comp('sprite')
        c['_spriteFrame'] = {'__uuid__': frame_uuid} if frame_uuid else None
        c['_type'] = sprite_type
        c['_sizeMode'] = 0
        c['_isTrimmedMode'] = trim
        c['_materials'] = [{'__uuid__': DEFAULT_MAT}]
        return self.add_comp(node_id, c)

    def label(self, node_id, text, font_uuid, fs, line_h, halign=1, valign=1, overflow=0, wrap=False, style=0):
        c = self.comp('label')
        c['_string'] = text; c['_N$string'] = text
        c['_fontSize'] = fs; c['_lineHeight'] = line_h
        c['_enableWrapText'] = wrap
        c['_N$file'] = {'__uuid__': font_uuid}
        c['_isSystemFontUsed'] = False
        c['_N$horizontalAlign'] = halign
        c['_N$verticalAlign'] = valign
        c['_N$overflow'] = overflow
        c['_spacingX'] = 0
        c['_materials'] = [{'__uuid__': DEFAULT_MAT}]
        if '_styleFlags' in c: c['_styleFlags'] = style
        if '_overflow' in c: c['_overflow'] = overflow
        return self.add_comp(node_id, c)

    def widget(self, node_id, l=0, r=0, t=0, b=0, ow=750, oh=1334):
        c = self.comp('widget')
        c.update({'_enabled': True, 'alignMode': 1, '_target': None, '_alignFlags': 45,
                  '_left': l, '_right': r, '_top': t, '_bottom': b,
                  '_verticalCenter': 0, '_horizontalCenter': 0,
                  '_isAbsLeft': True, '_isAbsRight': True, '_isAbsTop': True, '_isAbsBottom': True,
                  '_isAbsHorizontalCenter': True, '_isAbsVerticalCenter': True,
                  '_originalWidth': ow, '_originalHeight': oh})
        return self.add_comp(node_id, c)

    def layout(self, node_id, w, h, resize, ltype, sx=0, sy=0, vdir=1):
        c = self.comp('layout')
        c.update({'_enabled': True, '_layoutSize': size(w, h), '_resize': resize,
                  '_N$layoutType': ltype, '_N$cellSize': size(40, 40), '_N$startAxis': 0,
                  '_N$paddingLeft': 0, '_N$paddingRight': 0, '_N$paddingTop': 0, '_N$paddingBottom': 0,
                  '_N$spacingX': sx, '_N$spacingY': sy, '_N$verticalDirection': vdir,
                  '_N$horizontalDirection': 0, '_N$affectedByScale': False})
        return self.add_comp(node_id, c)

    def mask(self, node_id):
        c = self.comp('mask')
        c.update({'_enabled': True, '_materials': [{'__uuid__': DEFAULT_MAT}], '_spriteFrame': None,
                  '_type': 0, '_segments': 64, '_N$alphaThreshold': 0, '_N$inverted': False})
        return self.add_comp(node_id, c)

    def toggle(self, node_id, target_id, checkmark_id, checked):
        c = self.comp('toggle')
        c['_N$target'] = {'__id__': target_id}
        c['checkMark'] = {'__id__': checkmark_id}
        c['_N$isChecked'] = checked
        c['toggleGroup'] = None
        c['checkEvents'] = []
        c['clickEvents'] = []
        c['_N$interactable'] = True
        return self.add_comp(node_id, c)

    def button(self, node_id):
        c = self.comp('button')
        c['_N$target'] = {'__id__': node_id}
        c['clickEvents'] = []
        return self.add_comp(node_id, c)

    def scrollview(self, node_id, content_id):
        c = self.comp('scrollview')
        c.update({'node': {'__id__': node_id}, '_enabled': True, 'horizontal': False, 'vertical': True,
                  'inertia': True, 'brake': 0.5, 'elastic': True, 'bounceDuration': 0.8,
                  'scrollEvents': [], 'cancelInnerEvents': True,
                  '_N$content': {'__id__': content_id}, 'content': {'__id__': content_id},
                  'nCurPage': 0, 'nTotlePage': 0, 'nCount': 0, 'LastEvent': 0, 'page': None})
        return self.add_comp(node_id, c)

def make_tpls(path, root_id):
    d = json.load(open(path))
    nodes = set(); st = [c['__id__'] for c in d[root_id].get('_children', [])]
    while st:
        i = st.pop(); nodes.add(i); st += [c['__id__'] for c in d[i].get('_children', [])]
    ids = set(nodes)
    for ni in nodes:
        nd = d[ni]
        for c in nd.get('_components', []): ids.add(c['__id__'])
        if nd.get('_prefab'): ids.add(nd['_prefab']['__id__'])
    want = {'cc.Sprite': 'sprite', 'cc.Label': 'label', 'cc.Widget': 'widget', 'cc.Layout': 'layout',
            'cc.Mask': 'mask', 'cc.Toggle': 'toggle', 'cc.Button': 'button', '0d83fc3wRhLQ5psw1ZE2ymI': 'scrollview'}
    tpl = {}
    for i in sorted(ids):
        o = d[i]
        t = o.get('__type__')
        if t in want and want[t] not in tpl:
            tpl[want[t]] = copy.deepcopy(o)
    for k in want.values():
        assert k in tpl, 'missing tpl ' + k
    return tpl


def build_file(path, root_id):
    tpl = make_tpls(path, root_id)
    B = Builder(path, root_id, tpl)
    root = B.root_id
    PR = 6 if B.is_scene else 1

    def L(dx, dy):
        return dx - CX, CY - dy

    def sp(name, parent, cx, cy, w, h, frame, active=True, anchor=(0.5, 0.5), prefab_root=None):
        x, y = L(cx, cy)
        nid = B.node(name, parent, w, h, x, y, active, anchor=anchor, prefab_root=PR if prefab_root is None else prefab_root)
        B.sprite(nid, SF[frame])
        B.append_child(parent, nid)
        return nid

    def plain(name, parent, w=1088, h=1445, cx=CX, cy=CY, active=True, anchor=(0.5, 0.5), prefab_root=None):
        x, y = L(cx, cy)
        nid = B.node(name, parent, w, h, x, y, active, anchor=anchor, prefab_root=PR if prefab_root is None else prefab_root)
        B.append_child(parent, nid)
        return nid

    # ---------- 顶部遮罩 + 主背景 ----------
    mask = B.node('V8遮罩', root, 750, 1334, 0, 0, True, prefab_root=PR)
    B.sprite(mask, SF['dim'])
    B.widget(mask, 0, 0, 0, 0, 750, 1334)
    B.append_child(root, mask)

    bk = B.node('bk', root, DESIGN_W, DESIGN_H, 0, 0, True, scale=(S, S), prefab_root=PR)
    B.sprite(bk, SF['bg'])
    B.append_child(root, bk)
    sp('奖 池', bk, 547.5, 202.0, 555, 180, 'title')
    close = sp('关闭上上层', bk, 1016.5, 110.0, 143, 150, 'close')
    B.button(close)

    # ---------- 页签 ----------
    cond = B.node('条件', root, DESIGN_W, DESIGN_H, 0, 0, True, scale=(S, S), prefab_root=PR)
    B.append_child(root, cond)
    tab_defs = [('奖池总览', 0, 221), ('奖池', 1, 546), ('奖池记录', 2, 869)]
    for name, idx, cx in tab_defs:
        checked = (idx == 1)
        x, y = L(cx, 343)
        tg = B.node(name, cond, 332, 116, x, y, True, prefab_root=PR)
        B.append_child(cond, tg)
        bg = B.node('Background', tg, 332, 116, 0, 0, True, prefab_root=PR)
        B.sprite(bg, SF['tab%d_off' % idx])
        B.append_child(tg, bg)
        cm = B.node('checkmark', tg, 332, 116, 0, 0, checked, prefab_root=PR)
        cm_sprite = B.sprite(cm, SF['tab%d_on' % idx])
        B.append_child(tg, cm)
        # cc.Toggle.checkMark 必须指向 checkmark 节点上的 cc.Sprite 组件，不能是节点
        B.toggle(tg, bg, cm_sprite, checked)

    # ---------- 三页容器 ----------
    cont = B.node('容器', root, DESIGN_W, DESIGN_H, 0, 0, True, scale=(S, S), prefab_root=PR)
    B.append_child(root, cont)

    # ========== 页1：奖池总览 ==========
    p_over = plain('奖池总览', cont, active=False)
    sp('V42总览主卡', p_over, 545, 395 + 152.5, 986, 305, 'hero_over')
    # 总金额容器 + num
    total_box = plain('总金额', p_over)
    nid = B.node('num', total_box, 520, 120, *L(727, ink_y(581, 110)), True, prefab_root=PR)
    B.label(nid, '0', FNT_UUID, 110, 112, 1, 1, 0)
    B.append_child(total_box, nid)
    # 各级奖池奖励设定
    tiers = plain('各级奖池奖励设定', p_over)
    cells = [(52, 780, 492, 108), (547, 780, 493, 108), (52, 889, 492, 108),
             (547, 889, 493, 108), (52, 997, 492, 108), (547, 997, 493, 108)]
    for i, (x0, y0, w, h) in enumerate(cells):
        sp('V42档位%d' % i, tiers, x0 + w / 2.0, y0 + h / 2.0, w, h, 'tier%d' % i)
    tier_labels = [
        ('底皮1-3', '1,000', 488, 833.5),
        ('底皮2-5', '5,000', 988, 833.5),
        ('底皮5-10', '10,000', 488, 943.5),
        ('底皮10-20', '15,000', 988, 943.5),
        ('底皮20-40', '30,020', 488, 1052.5),
        ('底皮50-100', '0', 988, 1052.5),
    ]
    for lname, val, right_x, cy in tier_labels:
        # 右对齐：anchor(1,0.5)，靠右边定位
        x, y = L(right_x, ink_y(cy, 44))
        nid = B.node(lname, tiers, 200, 56, x, y, True, anchor=(1, 0.5), prefab_root=PR)
        B.label(nid, val, FNT_UUID, 44, 46, 2, 1, 0)
        B.append_child(tiers, nid)
    sp('V8分节标题', p_over, 550, 734, 870, 88, 'sec_over')
    sp('V8规则', p_over, 545, 1224, 986, 224, 'rule_over')

    # ========== 页2：当前奖池 ==========
    p_cur = plain('奖池', cont, active=True)
    sp('V42当前主卡', p_cur, 545, 398 + 147, 986, 294, 'hero_cur')
    amt_box = plain('金额', p_cur)
    nid = B.node('num', amt_box, 460, 110, *L(697, ink_y(607, 92)), True, prefab_root=PR)
    B.label(nid, '0', FNT_UUID, 92, 112, 1, 1, 0)
    B.append_child(amt_box, nid)
    # 当前级别（底皮胶囊内文字）
    x, y = L(690, 535)
    cur_lv = B.node('当前级别', p_cur, 300, 40, x, y, True, prefab_root=PR)
    cur_lv_col = color(247, 208, 120)
    B.d[cur_lv]['_color'] = cur_lv_col
    B.label(cur_lv, '底皮 —', PING_UUID, 27, 33, 1, 1, 0)
    B.append_child(p_cur, cur_lv)
    sp('V8分节标题', p_cur, 550, 745, 870, 100, 'sec_cur')
    sp('V8牌型表头', p_cur, 545, 1007, 990, 434, 'table_cur')
    # 牌型列表（Layout 垂直，行高70，间距1，共5行）
    lst_x, lst_y = 545 - CX, CY - 856.5
    lst = B.node('牌型列表', p_cur, 966, 354, lst_x, lst_y, True, anchor=(0.5, 1), prefab_root=PR)
    B.layout(lst, 966, 354, 0, 2, 0, 1, 1)
    B.append_child(p_cur, lst)
    hand_names = ['20%', '10%', '10%', '2%', '2%']
    for i in range(5):
        row = B.node('牌型_%d' % i, lst, 966, 70, 0, -i * 71.0, True, prefab_root=PR)
        B.sprite(row, SF['row_bg'])
        B.append_child(lst, row)
        # 名称：美术字切图（相对行中心 x=-370）
        hn = B.node('名称', row, 102, 45, -370, 0, True, prefab_root=PR)
        B.sprite(hn, SF['hand%d' % i])
        B.append_child(row, hn)
        # 比例：金色数字字体，右对齐
        pn = B.node('比例', row, 220, 50, 404.5, 5.9, True, anchor=(1, 0.5), prefab_root=PR)
        B.label(pn, hand_names[i], FNT_UUID, 34, 36, 2, 1, 0)
        B.append_child(row, pn)
    sp('V8规则', p_cur, 545, 1218 + 75, 986, 150, 'rule_cur')

    # ========== 页3：奖池记录 ==========
    p_rec = plain('奖池记录', cont, active=False)
    sp('V42记录主卡', p_rec, 545, 424 + 150, 986, 300, 'hero_rec')
    winner = plain('最大赢家', p_rec)
    sp('V8暂无赢家', winner, 457, 575, 182, 60, 'no_winner', active=True)
    # name（有赢家时显示）
    nid = B.node('name', winner, 250, 60, *L(457, 575), False, prefab_root=PR)
    B.d[nid]['_color'] = color(244, 232, 206)
    B.label(nid, '暂无赢家', PING_UUID, 34, 40, 1, 1, 2)
    B.append_child(winner, nid)
    # type（无赢家显示 —）
    nid = B.node('type', winner, 120, 34, *L(448, 647), True, prefab_root=PR)
    B.d[nid]['_color'] = color(238, 216, 164)
    B.label(nid, '—', PING_UUID, 26, 31, 1, 1, 2)
    B.append_child(winner, nid)
    # gold（BMFont，空态为空字符串）
    nid = B.node('gold', winner, 380, 64, *L(802, ink_y(646, 44)), True, prefab_root=PR)
    B.label(nid, '', FNT_UUID, 44, 48, 1, 1, 2)
    B.append_child(winner, nid)
    # time（新设计无展示位，保留节点供脚本赋值）
    nid = B.node('time', winner, 120, 30, 0, 0, False, prefab_root=PR)
    B.label(nid, '', PING_UUID, 22, 26, 1, 1, 0)
    B.append_child(winner, nid)

    sp('V8分节标题', p_rec, 550, 728 + 38.5, 870, 77, 'sec_rec')
    sp('V8记录底板', p_rec, 545, 792 + 290, 990, 580, 'record_table')
    # 记录列表 ScrollViewEx（视口 958x248，位于表头分隔线下方、筹码上方）
    rec_x, rec_y = 545 - CX, CY - 1026
    rec = B.node('记录列表', p_rec, 958, 248, rec_x, rec_y, True, prefab_root=PR)
    B.append_child(p_rec, rec)
    view = B.node('view', rec, 958, 248, 0, 0, True, prefab_root=PR)
    B.mask(view)
    B.append_child(rec, view)
    content = B.node('content', view, 958, 0, 0, 124, True, anchor=(0.5, 1), prefab_root=PR)
    B.layout(content, 958, 0, 1, 2, 0, 2, 1)
    B.append_child(view, content)
    B.scrollview(rec, content)
    # 空状态美术字（NG POKER + 暂无获奖记录）
    sp('V8空状态', p_rec, 545, 955 + 101.5, 650, 203, 'record_empty', active=True)
    # 错误兜底文本（平时隐藏）
    nid = B.node('V8记录状态', p_rec, 600, 50, *L(545, 1060), False, prefab_root=PR)
    B.d[nid]['_color'] = color(240, 225, 190)
    B.label(nid, '暂无获奖记录', PING_UUID, 28, 34, 1, 1, 2)
    B.append_child(p_rec, nid)
    # 滚动提示占位（新设计不显示旧提示）
    hint = B.node('V8滚动提示', p_rec, 10, 10, 0, 0, False, prefab_root=PR)
    B.append_child(p_rec, hint)

    # 写回
    json.dump(B.d, open(path, 'w'), ensure_ascii=False, indent=2)
    print(path, 'objects', len(B.d), 'root', B.root_id)


if __name__ == '__main__':
    build_file(PREFAB, 4273)
    build_file(SCENE, 4277)
