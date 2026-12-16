# -*- coding: utf-8 -*-
"""panelEscapePenalty.prefab → V10 逃跑惩罚统计布局（1:1 对齐 06-逃跑惩罚统计.png）。"""
import json, random, string

P = '/Volumes/SSD/qing/assets/resources/UI/panelEscapePenalty.prefab'
d = json.load(open(P, encoding='utf-8'))

QH = 1624.0 / 2  # 812

SP_BG = 'fe38b680-8c8d-4e3e-9889-e9c885578c4f'
SP_TOPBAR = 'fb9a1640-4cf9-4002-84a5-4af30c7200b3'
HL_BACK = '484162ff-5774-4185-87e4-81efc3b378e1'
QG_HEAD = '5cb18701-3fcc-4384-8609-fffb5a33bc83'
QG_BTN = '6976b3fd-e45f-40c3-be90-aca64dd9fada'
QG_PILL = 'a54b5d2d-fac5-4794-83c0-31607ff01697'
QG_FIRST = '36a2aefc-0e7e-4447-a60c-f2711deabe47'
QG_PREV = '630c501a-fac5-40c6-a6e4-688a3d7540c2'
QG_NEXT = 'ff1e2bfd-fc3d-486b-8b33-670c6b6b7de0'
QG_LAST = 'c8a833fe-562e-4d04-952f-3f2a650cd66b'
T_EP_TITLE = '9d177d08-d1aa-4f0f-927f-15020902336d'
T_EP_HEAD = 'c64f337d-f439-4668-aedd-4ec540f856e4'
EP_CARDSEP = 'b11f499f-bbaf-4224-adee-28b5f6b899ec'
MATERIAL = 'eca5d2f2-8ef6-41c2-bbe6-f9c79d09c432'
FONT_UUID = 'fd7307b2-666e-4c26-963d-59f787cad6fb'


def nid(o):
    return {'__id__': o}


def add(o):
    d.append(o)
    return len(d) - 1


def new_file_id():
    alphabet = string.ascii_letters + string.digits + '+/'
    return ''.join(random.choice(alphabet) for _ in range(22))


def set_size(i, w, h):
    d[i]['_contentSize'] = {'__type__': 'cc.Size', 'width': w, 'height': h}


def set_pos(i, x, y):
    a = d[i]['_trs']['array']
    a[0] = x; a[1] = y; a[2] = 0


def set_anchor(i, x, y):
    d[i]['_anchorPoint'] = {'__type__': 'cc.Vec2', 'x': x, 'y': y}


def set_color(i, r, g, b, a=255):
    d[i]['_color'] = {'__type__': 'cc.Color', 'r': r, 'g': g, 'b': b, 'a': a}


def set_widget(cid, flags, top=0, bottom=0, left=0, right=0, hc=0, vc=0, ow=0, oh=0, enabled=True):
    w = d[cid]
    w['_enabled'] = enabled
    w['_alignFlags'] = flags
    w['_top'] = top; w['_bottom'] = bottom; w['_left'] = left; w['_right'] = right
    w['_horizontalCenter'] = hc; w['_verticalCenter'] = vc
    w['_originalWidth'] = ow; w['_originalHeight'] = oh
    for k in ('_isAbsLeft', '_isAbsRight', '_isAbsTop', '_isAbsBottom', '_isAbsHorizontalCenter', '_isAbsVerticalCenter'):
        w[k] = True


def set_sprite(cid, uuid, typ=0, size_mode=0, enabled=True):
    s = d[cid]
    s['_enabled'] = enabled
    s['_spriteFrame'] = {'__uuid__': uuid, '__expectedType__': 'cc.SpriteFrame'}
    s['_type'] = typ
    s['_sizeMode'] = size_mode


def set_label(cid, string, fs, lh, al, ov=2, wrap=False, color=None):
    l = d[cid]
    l['_string'] = string
    l['_N$string'] = string
    l['_fontSize'] = fs
    l['_lineHeight'] = lh
    l['_N$horizontalAlign'] = al
    l['_N$overflow'] = ov
    l['_enableWrapText'] = wrap
    if color is not None:
        d[l['node']['__id__']]['_color'] = {'__type__': 'cc.Color', 'r': color[0], 'g': color[1], 'b': color[2], 'a': 255}


def mk_sprite(node_id, uuid, typ=0, size_mode=0, enabled=True):
    return {
        '__type__': 'cc.Sprite', '_name': '', '_objFlags': 0, 'node': nid(node_id), '_enabled': enabled,
        '_materials': [{'__uuid__': MATERIAL}], '_srcBlendFactor': 770, '_dstBlendFactor': 771,
        '_spriteFrame': {'__uuid__': uuid, '__expectedType__': 'cc.SpriteFrame'},
        '_type': typ, '_sizeMode': size_mode, '_fillType': 0,
        '_fillCenter': {'__type__': 'cc.Vec2', 'x': 0, 'y': 0}, '_fillStart': 0, '_fillRange': 0,
        '_isTrimmedMode': False, '_atlas': None, '_id': ''
    }


def mk_label_comp(node_id, string, fs, lh, al, ov=2, wrap=False):
    return {
        '__type__': 'cc.Label', '_name': '', '_objFlags': 0, 'node': nid(node_id), '_enabled': True,
        '_materials': [{'__uuid__': MATERIAL}], '_srcBlendFactor': 770, '_dstBlendFactor': 771,
        '_string': string, '_N$string': string, '_fontSize': fs, '_lineHeight': lh, '_enableWrapText': wrap,
        '_N$file': {'__uuid__': FONT_UUID}, '_isSystemFontUsed': False, '_spacingX': 0,
        '_batchAsBitmap': False, '_styleFlags': 0, '_underlineHeight': 0,
        '_N$horizontalAlign': al, '_N$verticalAlign': 1, '_N$fontFamily': 'Arial', '_N$overflow': ov,
        '_N$cacheMode': 0, '_id': ''
    }


def mk_outline_comp(node_id, color=(26, 8, 10, 190), width=1):
    return {
        '__type__': 'cc.LabelOutline', '_name': '', '_objFlags': 0, 'node': nid(node_id), '_enabled': True,
        '_color': {'__type__': 'cc.Color', 'r': color[0], 'g': color[1], 'b': color[2], 'a': color[3]},
        '_width': width, '_id': ''
    }


def mk_widget_comp(node_id, flags, top=0, bottom=0, left=0, right=0, hc=0, vc=0, ow=0, oh=0, enabled=True):
    return {
        '__type__': 'cc.Widget', '_name': '', '_objFlags': 0, 'node': nid(node_id), '_enabled': enabled,
        'alignMode': 1, '_target': None, '_alignFlags': flags,
        '_left': left, '_right': right, '_top': top, '_bottom': bottom,
        '_verticalCenter': vc, '_horizontalCenter': hc,
        '_isAbsLeft': True, '_isAbsRight': True, '_isAbsTop': True, '_isAbsBottom': True,
        '_isAbsHorizontalCenter': True, '_isAbsVerticalCenter': True,
        '_originalWidth': ow, '_originalHeight': oh, '_id': ''
    }


def mk_node(name, parent, w, h, x, y, anchor=(0.5, 0.5), color=(255, 255, 255), active=True):
    node = {
        '__type__': 'cc.Node', '_name': name, '_objFlags': 0, '_parent': nid(parent), '_children': [],
        '_active': active, '_components': [], '_prefab': None, '_opacity': 255,
        '_color': {'__type__': 'cc.Color', 'r': color[0], 'g': color[1], 'b': color[2], 'a': 255},
        '_contentSize': {'__type__': 'cc.Size', 'width': w, 'height': h},
        '_anchorPoint': {'__type__': 'cc.Vec2', 'x': anchor[0], 'y': anchor[1]},
        '_trs': {'__type__': 'TypedArray', 'ctor': 'Float64Array', 'array': [x, y, 0, 0, 0, 0, 1, 1, 1, 1]},
        '_eulerAngles': {'__type__': 'cc.Vec3', 'x': 0, 'y': 0, 'z': 0},
        '_skewX': 0, '_skewY': 0, '_is3DNode': False, '_groupIndex': 0, 'groupIndex': 0, '_id': ''
    }
    ni = add(node)
    pi = add({'__type__': 'cc.PrefabInfo', 'root': nid(1), 'asset': nid(0), 'fileId': new_file_id(), 'sync': False})
    d[ni]['_prefab'] = nid(pi)
    d[parent]['_children'].append(nid(ni))
    return ni


def detach(node_id):
    d[node_id]['_active'] = False
    for c in d[node_id].get('_components', []):
        d[c['__id__']]['_enabled'] = False
    d[node_id]['_parent'] = None


def add_child(parent, child):
    d[parent]['_children'].append(nid(child))
    d[child]['_parent'] = nid(parent)


def rebuild_children(parent, ids):
    d[parent]['_children'] = [nid(i) for i in ids]
    for i in ids:
        d[i]['_parent'] = nid(parent)


# ---------------- 根 ----------------
set_size(1, 750, 1624)
d[d[1]['_components'][1]['__id__']]['_originalWidth'] = 750
d[d[1]['_components'][1]['__id__']]['_originalHeight'] = 1624

# ---------------- 背景 ----------------
set_size(2, 750, 1624); set_pos(2, 0, 0); set_color(2, 255, 255, 255)
set_sprite(3, SP_BG, 0, 0, True)
set_widget(4, 45, 0, 0, 0, 0, 0, 0, 750, 1624, True)

# ---------------- 标题栏 ----------------
set_size(89, 750, 120); set_pos(89, 0, QH - 60)
set_sprite(98, SP_TOPBAR, 0, 0, True)
set_widget(99, 17, top=0, hc=0, ow=750, oh=120, enabled=True)

# 关闭圆钮
set_size(90, 64, 64); set_pos(90, -311, 0); set_color(90, 255, 255, 255)
set_sprite(94, HL_BACK, 0, 0, True)
set_widget(96, 18, hc=-311, vc=0, ow=100, oh=84, enabled=True)

# 标题字（复用旧「标题」节点 105）
d[105]['_name'] = '标题字'
for c in d[105]['_components']:
    d[c['__id__']]['_enabled'] = False
SP_TITLE = add(mk_sprite(105, T_EP_TITLE, 0, 0, True))
d[105]['_components'] = [nid(SP_TITLE)]
set_size(105, 295, 52); set_pos(105, 0, -3); set_anchor(105, 0.5, 0.5); set_color(105, 255, 255, 255)
d[105]['_active'] = True
rebuild_children(89, [90, 105])

# ---------------- 汇总卡（复用旧「汇总」节点 109） ----------------
d[109]['_name'] = '汇总卡'
for c in d[109]['_components']:
    d[c['__id__']]['_enabled'] = False
CARD_X = 26; CARD_Y = 142; CARD_W = 698; CARD_H = 96
set_size(109, CARD_W, CARD_H); set_pos(109, 0, QH - (CARD_Y + CARD_H / 2.0)); set_anchor(109, 0.5, 0.5); set_color(109, 255, 255, 255)
SP_CARD = add(mk_sprite(109, QG_HEAD, 1, 0, True))
WD_CARD = add(mk_widget_comp(109, 17, top=CARD_Y, hc=0, ow=CARD_W, oh=CARD_H))
d[109]['_components'] = [nid(SP_CARD), nid(WD_CARD)]
d[109]['_active'] = True
d[109]['_children'] = []

outline_dark = (26, 8, 10, 190)

# 联盟名
n = mk_node('联盟名', 109, 150, 36, -273, 0, color=(232, 200, 138))
lc = add(mk_label_comp(n, '星辰联盟', 26, 30, 1, 2, False))
oc = add(mk_outline_comp(n, (30, 10, 8, 180), 1))
d[n]['_components'] = [nid(lc), nid(oc)]
# 联盟分隔（写进名字的脚本按 联盟名/联盟分隔 一起控制显隐）
sep = mk_node('联盟分隔', 109, 1, 72, -197, 0)
sc = add(mk_sprite(sep, EP_CARDSEP, 0, 0, True))
d[sep]['_components'] = [nid(sc)]

COL_W = (CARD_W - 152 - 10) / 4.0
stats = [('今日应扣', '应扣', '1280 元'), ('到账', '到账', '1266 元'), ('笔数', '笔数', '12 笔'), ('人数', '人数', '9 人')]
for i, (lab, key, val) in enumerate(stats):
    cx = CARD_X + 152 + 10 + COL_W * (i + 0.5) - 375.0
    lt = mk_node(key + '_标题', 109, 110, 24, cx, 18, color=(190, 154, 110))
    l1 = add(mk_label_comp(lt, lab, 18, 22, 1, 2, False))
    o1 = add(mk_outline_comp(lt, outline_dark, 1))
    d[lt]['_components'] = [nid(l1), nid(o1)]
    vt = mk_node(key + '值', 109, 130, 36, cx, -15, color=(246, 222, 172))
    l2 = add(mk_label_comp(vt, val, 28, 32, 1, 2, False))
    o2 = add(mk_outline_comp(vt, outline_dark, 1))
    d[vt]['_components'] = [nid(l2), nid(o2)]

# ---------------- 表头 ----------------
HX_T = 256
set_size(6, 698, 64); set_pos(6, 0, QH - HX_T - 32); set_color(6, 255, 255, 255); d[6]['_active'] = True
set_sprite(7, QG_HEAD, 1, 0, True)
set_widget(8, 17, top=HX_T, hc=0, ow=698, oh=64, enabled=True)

set_size(140, 698, 64); set_pos(140, 0, QH - HX_T - 32); set_color(140, 255, 255, 255); d[140]['_active'] = True
set_sprite(141, T_EP_HEAD, 0, 0, True)
set_widget(142, 17, top=HX_T, hc=0, ow=698, oh=64, enabled=True)

# ---------------- 列表 ----------------
LIST_T = 334; LIST_B = 120
LIST_H = 1624 - LIST_T - LIST_B  # 1170
set_size(35, 698, LIST_H); set_pos(35, 0, QH - LIST_T - LIST_H / 2.0)
set_widget(44, 45, top=LIST_T, bottom=LIST_B, left=26, right=26, hc=0, vc=0, ow=698, oh=LIST_H, enabled=True)
d[45]['_enabled'] = False  # 旧列表底图关闭

set_size(36, 698, LIST_H); set_pos(36, 0, 0)
set_widget(41, 45, top=0, bottom=0, left=0, right=0, hc=0, vc=0, ow=698, oh=LIST_H, enabled=True)
set_size(37, 698, 100); set_pos(37, 0, LIST_H / 2.0 - 50)
set_widget(38, 41, top=0, left=0, right=0, hc=0, ow=698, oh=0, enabled=True)
d[39]['_N$spacingY'] = 10
d[39]['_N$spacingX'] = 0
d[39]['_resize'] = 1
d[39]['_N$layoutType'] = 2
d[39]['_layoutSize'] = {'__type__': 'cc.Size', 'width': 698, 'height': 100}

# ---------------- 分页 ----------------
set_size(48, 750, 76); set_pos(48, 0, -(1624 / 2 - 44 - 38))
set_widget(85, 20, bottom=44, hc=0, ow=750, oh=76, enabled=True)
d[86]['_enabled'] = False  # 关闭旧水平 Layout，按效果图固定坐标

buttons = [(49, 53, -269, QG_FIRST), (56, 60, -157, QG_PREV), (63, 67, 157, QG_NEXT), (70, 74, 269, QG_LAST)]
for nid_b, sid, bx, arrow_uuid in buttons:
    set_size(nid_b, 76, 76); set_pos(nid_b, bx, 0); set_color(nid_b, 255, 255, 255)
    set_sprite(sid, QG_BTN, 0, 0, True)
    # 清理旧子节点里的箭头，如果之前已加过则跳过
    has_arrow = any(d[c['__id__']].get('_name') == '箭头' for c in d[nid_b]['_children'])
    if not has_arrow:
        a = mk_node('箭头', nid_b, 30, 30, 0, 0)
        asc = add(mk_sprite(a, arrow_uuid, 0, 0, True))
        d[a]['_components'] = [nid(asc)]

set_size(77, 170, 64); set_pos(77, 0, 0); set_color(77, 255, 255, 255)
set_sprite(78, QG_PILL, 0, 0, True)

set_size(80, 127.5, 76); set_pos(80, 0, 0); set_color(80, 58, 22, 10)
set_label(81, '1/1', 30, 34, 1, 2, False)
# 去掉旧的蓝色描边
d[82]['_enabled'] = False
d[80]['_components'] = [c for c in d[80]['_components'] if c['__id__'] != 82]

# ---------------- 根的子节点顺序 ----------------
# 清理旧扁平残留节点（113~132 的旧表头文字等）
for old in (113, 117, 121, 125, 129):
    detach(old)
    d[old]['_parent'] = None
for i, o in enumerate(d):
    if isinstance(o, dict) and o.get('__type__') == 'cc.Node':
        ch = [c['__id__'] for c in o.get('_children', [])]
        if any(x in ch for x in (113, 117, 121, 125, 129)) and i != 1:
            o['_children'] = [c for c in o.get('_children', []) if c['__id__'] not in (113, 117, 121, 125, 129)]

rebuild_children(1, [2, 89, 109, 6, 140, 35, 48])

json.dump(d, open(P, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('panel patched, objects =', len(d))