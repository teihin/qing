# -*- coding: utf-8 -*-
"""大厅 V10-new（IMG_5086）1:1 Prefab 布局补丁：保留全部节点名、脚本、UUID、动态契约。"""
import json, os
ROOT = "/Volumes/SSD/qing"
PATH = os.path.join(ROOT, "assets/resources/UI/panelMain.prefab")
P = json.load(open(PATH))

def cid(c): return c['__id__'] if isinstance(c, dict) else c
def node(i):
    n = P[i]
    return n
def ch(i, name):
    n = P[i]
    for c in n.get('_children', []):
        if P[cid(c)]['_name'] == name:
            return cid(c)
    raise KeyError(f"{n['_name']} missing child {name}")
def trs(i, x, y):
    a = P[i]['_trs']['array']; a[0] = float(x); a[1] = float(y)
def size(i, w, h):
    P[i]['_contentSize']['width'] = float(w); P[i]['_contentSize']['height'] = float(h)
def active(i, v):
    P[i]['_active'] = bool(v)
def comp(i, typ):
    for c in P[i].get('_components', []):
        d = P[cid(c)]
        t = d.get('__type__', '')
        if t == typ or t.endswith('/' + typ):
            return d
    return None
def comps(i, typ):
    out = []
    for c in P[i].get('_components', []):
        d = P[cid(c)]
        t = d.get('__type__', '')
        if t == typ or t.endswith('/' + typ):
            out.append(d)
    return out
def widget(i, flags, left=0, right=0, top=0, bottom=0, ow=None, oh=None):
    w = comp(i, 'cc.Widget')
    assert w is not None, P[i]['_name']
    w['_alignFlags'] = flags
    w['_left'] = float(left); w['_right'] = float(right)
    w['_top'] = float(top); w['_bottom'] = float(bottom)
    if ow is not None: w['_originalWidth'] = float(ow)
    if oh is not None: w['_originalHeight'] = float(oh)
def label(i, fs=None, lh=None, s=None, color=None):
    l = comp(i, 'cc.Label')
    assert l is not None, ('no label', P[i]['_name'])
    if fs is not None: l['_fontSize'] = float(fs)
    if lh is not None: l['_lineHeight'] = float(lh)
    if s is not None: l['_string'] = s
    if color is not None: l['_N$string'] = s
def disable_sprite(i):
    for sp in comps(i, 'cc.Sprite'):
        sp['_enabled'] = False

# ===== 1. 顶栏：隐藏旧排行榜/设置入口 =====
active(488, False)
active(508, False)

# ===== 2. 背景 =====
widget(112, 45, 0, 0, 0, 0, 750, 1624)
size(112, 750, 1624); trs(112, 0, 0)
# 旧筹码装饰隐藏（新底部整体烘焙）
active(127, False)

# ===== 3. 品牌牌匾 =====
b = 513
size(b, 336, 99)
widget(b, 9, 16, 0, 67, 0, 336, 99)
trs(b, 16 + 168 - 375, 667 - (67 + 49.5))

# ===== 4. 资料卡 =====
p = 517
size(p, 710, 154)
widget(p, 17, 0, 0, 168, 0, 710, 154)
trs(p, 0, 667 - (168 + 77))

av = ch(p, '头像'); trs(av, -279.5, 0); size(av, 96, 96)
mk = ch(av, 'mask'); trs(mk, 0, 0); size(mk, 88, 88)
im = ch(mk, 'img'); trs(im, 0, 0); size(im, 88, 88)
front = ch(av, 'V8头像前框'); active(front, False); disable_sprite(front)
nm = ch(p, 'name'); trs(nm, -212, 14); size(nm, 190, 40); label(nm, 30, 36)
idn = ch(p, 'id'); trs(idn, -212, -30.5); size(idn, 190, 28); label(idn, 20, 24)
cp = ch(p, '复制ID'); trs(cp, -51.5, -30.5); size(cp, 34, 34)
g = ch(p, 'gold'); trs(g, 119, 30.5); size(g, 140, 30); label(g, 26, 30)
st = ch(p, 'stone'); trs(st, 119, -26); size(st, 140, 30); label(st, 26, 30)
vip = ch(p, 'VIP文字'); active(vip, False)

# ===== 5. 额度条 =====
q = 131
size(q, 710, 68)
widget(q, 17, 0, 0, 326, 0, 710, 68)
trs(q, 0, 667 - (326 + 34))
q1 = ch(q, '俱乐部额度值'); trs(q1, -284, -11.5); size(q1, 180, 26); label(q1, 22, 26)
q2 = ch(q, '联盟池值'); trs(q2, 76, -11.5); size(q2, 180, 26); label(q2, 22, 26)

# ===== 6. 筛选条 =====
f = 381
size(f, 346, 54)
widget(f, 9, 22, 0, 398, 0, 346, 54)
trs(f, 22 + 173 - 375, 667 - (398 + 27))

join = ch(f, '加入房间'); trs(join, 432, 2); size(join, 198, 54)
# Tabs：全 / 小 / 中 / 大
tab_pos = {'全': (-120, -1), '小': (-30.5, -4.5), '中': (48, -4.5), '大': (125.5, -4.5)}
for tname, (tx, ty) in tab_pos.items():
    tn = ch(f, tname)
    trs(tn, tx, ty); size(tn, 88, 46)
    bg = ch(tn, 'Background'); active(bg, False); disable_sprite(bg)
    for sub in list(P[tn]['_children']):
        si = cid(sub); sn = P[si]['_name']
        if sn.endswith('未选中') or sn.endswith('选中') or sn.endswith('文字'):
            active(si, False); disable_sprite(si)
    ck = ch(tn, 'checkmark'); size(ck, 88, 44); trs(ck, 0, 0)
# 有空位
cond = ch(f, '空位条件'); trs(cond, 0, 0)
chk = ch(cond, '有空位'); trs(chk, 204, -5); size(chk, 34, 34)
cbg = ch(chk, 'Background'); trs(cbg, 0, 0); size(cbg, 34, 34); active(cbg, True)
cck = ch(chk, 'checkmark'); trs(cck, 0, 0); size(cck, 34, 34); active(cck, False)
clb = ch(chk, '空位文字'); trs(clb, 48, -1); size(clb, 84, 26); label(clb, 17, 22)

# ===== 7. 房间列表 =====
rl = 147
size(rl, 750, 825)
widget(rl, 45, 0, 0, 468.5, 139, 750, 825)
trs(rl, 0, 667 - (468.5 + 825/2))
view = ch(rl, 'view'); size(view, 750, 825)
widget(view, 45, 0, 0, 0, 0, 750, 825)
trs(view, 0, 0)
content = ch(view, 'content'); size(content, 750, 825)
widget(content, 45, 0, 0, 0, 0, 750, 825)
P[content]['_anchorPoint']['x'] = 0.5; P[content]['_anchorPoint']['y'] = 1.0
trs(content, 0, 0)
# scrollview2 配置组件（379）
sv2 = P[379]
assert 'itemHeight' in sv2
sv2['itemPrefab'] = {'__id__': 156}
sv2['itemHeight'] = 401
sv2['paddingTop'] = 0
sv2['paddingBottom'] = 0
sv2['spaceY'] = 12
sv2['spaceX'] = 10
sv2['columns'] = 2
sv2['view'] = {'__id__': 148}
sv2['content'] = {'__id__': 149}

# ===== 8. 房间卡片模板 房间对象 =====
card = 156
size(card, 355, 401)
# 房间号
rnum = ch(card, '房间号'); trs(rnum, 0, 111.5); size(rnum, 240, 44); label(rnum, 32, 38)
# 底皮底 + 底皮
stbg = ch(card, '底皮底'); trs(stbg, 0, 74); size(stbg, 135, 37)
stlb = ch(card, '底皮'); trs(stlb, 0, 75.5); size(stlb, 140, 34); label(stlb, 26, 30)
# 时长人数 / 玩法 / 剩余
tstr = ch(card, '时长人数'); trs(tstr, 0, 16.5); size(tstr, 220, 26); label(tstr, 18, 24)
play = ch(card, '玩法'); trs(play, 0, -36.7); size(play, 190, 84); label(play, 22, 24)
rem = ch(card, '剩余'); trs(rem, 0, -84.5); size(rem, 220, 24); label(rem, 18, 24); active(rem, True)
# 状态胶囊 + 状态文字
for sname in ['状态_进行中', '状态_等待中', '状态_已满']:
    sn = ch(card, sname); trs(sn, 7.5, -146.5); size(sn, 162, 44)
stx = ch(card, '状态文字'); trs(stx, 9.0, -144.5); size(stx, 130, 30); label(stx, 20, 24)
# 玩家槽 1~8：左列 4 个 / 右列 4 个
slot_xy = [(-138.5, 137.5), (-138.5, 36.5), (-138.5, -50.0), (-138.5, -134.5),
           (139.0, 137.5), (139.0, 37.5), (139.0, -50.0), (139.0, -136.5)]
for k in range(1, 9):
    slot = ch(card, '玩家' + str(k))
    x, y = slot_xy[k-1]
    trs(slot, x, y); size(slot, 72, 84)
    sm = ch(slot, 'mask'); trs(sm, 0, 0); size(sm, 44, 44)
    simg = ch(sm, 'img'); trs(simg, 0, 0); size(simg, 44, 44)
    ring = ch(slot, '头像环'); trs(ring, 0, 0); size(ring, 58, 58)
    emp = ch(slot, '空位图标'); trs(emp, 0, 0); size(emp, 48, 48)
    nl = ch(slot, '名字'); trs(nl, 0, -32); size(nl, 68, 16); label(nl, 13, 16)

# ===== 9. 底部 Down：整体烘焙导航图，透明热区 + 红点 =====
d = 1567
size(d, 750, 280)
widget(d, 20, 0, 0, 0, -1.202, 750, 280)
trs(d, 0, -1.202 + 140 - 667)
# 修正 Widget flags 20 的 bottom 语义与 pos 一致（底部锚定，bottom=52）
# 子节点位置：相对 Down 中心（屏幕设计中心 (375,1420)）
btn_pos = {
    '客服': (101, 1498, 122, 108),
    '推广': (236, 1498, 122, 108),
    '发现': (375, 1458, 142, 142),
    '俱乐部': (523, 1498, 122, 108),
    '我的': (656, 1498, 122, 108),
}
for bn, (sx, sy, bw, bh) in btn_pos.items():
    bi = ch(d, bn)
    size(bi, bw, bh)
    if bn == '发现':
        # 发现按钮无 Widget 用绝对位置；父 Down 中心为 (375,1420)
        trs(bi, sx - 375, 1420 - sy)
    else:
        trs(bi, sx - 375, 1420 - sy)
    disable_sprite(bi)
for cname in ['俱乐部', '推广', '我的']:
    bi = ch(d, cname)
    for subname in ['Background', 'checkmark']:
        try:
            si = ch(bi, subname)
        except KeyError:
            continue
        active(si, False); disable_sprite(si)
# 红点保持在按钮右上（相对按钮中心）
for bn, subn in [('客服', '红点'), ('我的', '红点')]:
    try:
        ri = ch(ch(d, bn), subn)
        trs(ri, 38, 38)
    except KeyError:
        pass

# ===== 文字颜色与设计稿取色 1:1 对齐 =====
def set_color(i, rgb):
    P[i]['_color'] = {'__type__':'cc.Color','r':rgb[0],'g':rgb[1],'b':rgb[2],'a':255}
for i, rgb in [
    (157,(214,212,212)), (168,(238,208,100)), (172,(247,244,240)), (176,(238,208,100)),
    (164,(252,246,246)), (189,(255,249,244)), (534,(255,255,255)), (538,(173,172,171)),
    (550,(252,238,224)), (554,(238,246,250)), (132,(202,201,201)), (136,(197,195,197)),
]:
    set_color(i, rgb)
for n in P:
    if n.get('__type__') == 'cc.Node' and n.get('_name') == '名字':
        n['_color'] = {'__type__':'cc.Color','r':205,'g':205,'b':205,'a':255}
        break

# ===== 写回（Cocos prefab 单行压缩 JSON） =====
with open(PATH, 'w', encoding='utf-8') as fp:
    json.dump(P, fp, ensure_ascii=False, indent=2)
print('prefab patched')
