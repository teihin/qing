# -*- coding: utf-8 -*-
"""逃跑惩罚记录对象.prefab → V10 行模板（698x100，对齐 06-逃跑惩罚统计.png）。"""
import json, random, string

P = '/Volumes/SSD/qing/assets/resources/Prefabs/逃跑惩罚记录对象.prefab'
d = json.load(open(P, encoding='utf-8'))

QG_ROW = '1c21417d-ac46-4d39-bfdd-20c617d3184b'
EP_SEP = '7a9e2d94-3d6a-41c1-9011-add4b4d2c17f'
MATERIAL = 'eca5d2f2-8ef6-41c2-bbe6-f9c79d09c432'
FONT_UUID = 'fd7307b2-666e-4c26-963d-59f787cad6fb'
OUTLINE = (26, 8, 10, 190)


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


def set_sprite(cid, uuid, typ=0, size_mode=0, enabled=True):
    s = d[cid]
    s['_enabled'] = enabled
    s['_spriteFrame'] = {'__uuid__': uuid, '__expectedType__': 'cc.SpriteFrame'}
    s['_type'] = typ
    s['_sizeMode'] = size_mode


def set_label(cid, string, fs, lh, al, ov=2, wrap=False):
    l = d[cid]
    l['_string'] = string
    l['_N$string'] = string
    l['_fontSize'] = fs
    l['_lineHeight'] = lh
    l['_N$horizontalAlign'] = al
    l['_N$overflow'] = ov
    l['_enableWrapText'] = wrap


def set_outline(cid, color=OUTLINE, width=1):
    o = d[cid]
    o['_enabled'] = True
    o['_color'] = {'__type__': 'cc.Color', 'r': color[0], 'g': color[1], 'b': color[2], 'a': color[3]}
    o['_width'] = width


def mk_sprite(node_id, uuid):
    return {
        '__type__': 'cc.Sprite', '_name': '', '_objFlags': 0, 'node': nid(node_id), '_enabled': True,
        '_materials': [{'__uuid__': MATERIAL}], '_srcBlendFactor': 770, '_dstBlendFactor': 771,
        '_spriteFrame': {'__uuid__': uuid, '__expectedType__': 'cc.SpriteFrame'},
        '_type': 0, '_sizeMode': 0, '_fillType': 0,
        '_fillCenter': {'__type__': 'cc.Vec2', 'x': 0, 'y': 0}, '_fillStart': 0, '_fillRange': 0,
        '_isTrimmedMode': False, '_atlas': None, '_id': ''
    }


def mk_label(node_id, string, fs, lh, al, ov=2, wrap=False):
    return {
        '__type__': 'cc.Label', '_name': '', '_objFlags': 0, 'node': nid(node_id), '_enabled': True,
        '_materials': [{'__uuid__': MATERIAL}], '_srcBlendFactor': 770, '_dstBlendFactor': 771,
        '_string': string, '_N$string': string, '_fontSize': fs, '_lineHeight': lh, '_enableWrapText': wrap,
        '_N$file': {'__uuid__': FONT_UUID}, '_isSystemFontUsed': False, '_spacingX': 0,
        '_batchAsBitmap': False, '_styleFlags': 0, '_underlineHeight': 0,
        '_N$horizontalAlign': al, '_N$verticalAlign': 1, '_N$fontFamily': 'Arial', '_N$overflow': ov,
        '_N$cacheMode': 0, '_id': ''
    }


def mk_outline(node_id, color=(24, 8, 10, 160), width=1):
    return {
        '__type__': 'cc.LabelOutline', '_name': '', '_objFlags': 0, 'node': nid(node_id), '_enabled': True,
        '_color': {'__type__': 'cc.Color', 'r': color[0], 'g': color[1], 'b': color[2], 'a': color[3]},
        '_width': width, '_id': ''
    }


def mk_node(name, parent, w, h, x, y, color=(255, 255, 255), active=True):
    node = {
        '__type__': 'cc.Node', '_name': name, '_objFlags': 0, '_parent': nid(parent), '_children': [],
        '_active': active, '_components': [], '_prefab': None, '_opacity': 255,
        '_color': {'__type__': 'cc.Color', 'r': color[0], 'g': color[1], 'b': color[2], 'a': 255},
        '_contentSize': {'__type__': 'cc.Size', 'width': w, 'height': h},
        '_anchorPoint': {'__type__': 'cc.Vec2', 'x': 0.5, 'y': 0.5},
        '_trs': {'__type__': 'TypedArray', 'ctor': 'Float64Array', 'array': [x, y, 0, 0, 0, 0, 1, 1, 1, 1]},
        '_eulerAngles': {'__type__': 'cc.Vec3', 'x': 0, 'y': 0, 'z': 0},
        '_skewX': 0, '_skewY': 0, '_is3DNode': False, '_groupIndex': 0, 'groupIndex': 0, '_id': ''
    }
    ni = add(node)
    pi = add({'__type__': 'cc.PrefabInfo', 'root': nid(1), 'asset': nid(0), 'fileId': new_file_id(), 'sync': False})
    d[ni]['_prefab'] = nid(pi)
    d[parent]['_children'].append(nid(ni))
    return ni


# ---------------- 根 ----------------
set_size(1, 698, 100); set_pos(1, 0, 0); set_anchor(1, 0.5, 0.5); set_color(1, 255, 255, 255)
set_sprite(24, QG_ROW, 1, 0, True)

# ---------------- 文本 ----------------
# name [6]
set_size(6, 150, 32); set_pos(6, -163, 0); set_anchor(6, 0.5, 0.5); set_color(6, 239, 225, 194)
set_label(7, '—', 25, 30, 1, 2, False)
set_outline(25)

# money [9]（右对齐，右边缘 43）
set_size(9, 140, 36); set_pos(9, 43, 0); set_anchor(9, 1.0, 0.5); set_color(9, 167, 231, 29)
set_label(14, '—', 30, 34, 2, 2, False)
set_outline(26)

# club [16]
set_size(16, 142, 28); set_pos(16, 129, 0); set_anchor(16, 0.5, 0.5); set_color(16, 239, 225, 194)
set_label(17, '—', 22, 26, 1, 2, False)
set_outline(27)

# time [19]
set_size(19, 100, 30); set_pos(19, -294, 0); set_anchor(19, 0.5, 0.5); set_color(19, 222, 196, 160)
set_label(20, '—', 24, 28, 1, 2, False)
set_outline(28)

# room [43]
set_size(43, 124, 28); set_pos(43, 276, 0); set_anchor(43, 0.5, 0.5); set_color(43, 222, 196, 160)
set_label(44, '—', 22, 26, 1, 2, False)
set_outline(45)

# ---------------- 待结转（副行，默认隐藏） ----------------
sub = mk_node('待结转', 1, 140, 20, 129, -16, color=(232, 176, 110), active=False)
sl = add(mk_label(sub, '待结转', 15, 18, 1, 2, False))
so = add(mk_outline(sub, (24, 8, 10, 170), 1))
d[sub]['_components'] = [nid(sl), nid(so)]

# ---------------- 列分隔线（4 条） ----------------
sep_ids = [46, 48, 50, 52]
sep_x = [-239, -87, 55, 203]
for sid, x in zip(sep_ids, sep_x):
    d[sid]['_active'] = True
    set_size(sid, 1, 56); set_pos(sid, x, 0); set_anchor(sid, 0.5, 0.5); set_color(sid, 255, 255, 255)
    set_sprite(d[sid]['_components'][0]['__id__'], EP_SEP, 0, 0, True)

# 旧的多余分隔 37/39/41 停用
for sid in (37, 39, 41):
    d[sid]['_active'] = False
    for c in d[sid].get('_components', []):
        d[c['__id__']]['_enabled'] = False

# 根子节点顺序：name, money(含小金币), club, time, room, 待结转, 4 条分隔
d[1]['_children'] = [nid(6), nid(9), nid(16), nid(19), nid(43), nid(sub), nid(46), nid(48), nid(50), nid(52)]
for cid in (6, 9, 16, 19, 43, sub, 46, 48, 50, 52):
    d[cid]['_parent'] = nid(1)
d[2]['_active'] = False
for old in (29, 31, 33, 35):
    d[old]['_active'] = False

json.dump(d, open(P, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('row patched, objects =', len(d))