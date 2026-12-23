#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""给 BOSS 数据统计面板追加「代理整线输赢设置」入口和弹窗（纯现有贴图/系统字体）。"""
import copy, json, os, random, string, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PREFAB = os.path.join(ROOT, 'assets/resources/UI/panelBossPlayerInfo.prefab')
data = json.load(open(PREFAB, encoding='utf-8'))
PREFAB_ASSET = {'__id__': 0}
FILE_IDS = {x.get('fileId') for x in data if isinstance(x, dict) and x.get('__type__') == 'cc.PrefabInfo'}
rnd = random.Random(20261223)
B64 = string.ascii_letters + string.digits + '+/'
MATERIAL = 'eca5d2f2-8ef6-41c2-bbe6-f9c79d09c432'
BTN_FRAME = 'dc06eaa9-fee3-59d8-aff6-d12c4002d6d9'
POPUP_FRAME = 'dcf0aa39-235d-49dc-b4dc-f84eed44e18f'  # V7/club_settings_panel_v8.png 蓝色圆角面板
INPUT_FRAME = 'fe432b44-cb43-54f2-b789-55682c6c07c3'  # V7/input_slice.png 蓝色内框
BLUE_BTN_FRAME = '61a86a1b-65cd-5ef7-9654-d10381d0bbcb'  # V7/panel_selected_slice.png 亮蓝按钮
TOGGLE_ON = '27793c0e-c314-5ac3-b6d9-b800903bb335'
TOGGLE_OFF = '3a3c4100-4075-5ef0-874c-9f990f592597'

def ref(i): return {'__id__': i}
def new_file_id():
    while True:
        fid = ''.join(rnd.choice(B64) for _ in range(22))
        if fid not in FILE_IDS:
            FILE_IDS.add(fid); return fid

def node_map():
    return {i: o for i, o in enumerate(data) if isinstance(o, dict) and o.get('__type__') == 'cc.Node'}

def find_path(path):
    cur = None
    for i, o in enumerate(data):
        if isinstance(o, dict) and o.get('__type__') == 'cc.Node' and o.get('_name') == 'panelBossPlayerInfo':
            cur = i; break
    if cur is None: raise SystemExit('root node missing')
    for part in path.split('/'):
        nxt = None
        for c in data[cur].get('_children', []):
            if data[c['__id__']].get('_name') == part:
                nxt = c['__id__']; break
        if nxt is None: raise SystemExit('missing path: '+path+' at '+part)
        cur = nxt
    return cur

if any(isinstance(o, dict) and o.get('__type__') == 'cc.Node' and o.get('_name') == '整线设置弹窗' for o in data):
    print('already added; no changes')
    sys.exit(0)

def add_node(name, parent, x, y, w, h, active=True, color=(255,255,255,255)):
    nid = len(data)
    data.append({
        '__type__': 'cc.Node', '_name': name, '_objFlags': 0, '_parent': ref(parent),
        '_children': [], '_active': active, '_components': [], '_prefab': None,
        '_opacity': 255, '_color': {'__type__':'cc.Color','r':color[0],'g':color[1],'b':color[2],'a':color[3]},
        '_contentSize': {'__type__':'cc.Size','width':w,'height':h},
        '_anchorPoint': {'__type__':'cc.Vec2','x':0.5,'y':0.5},
        '_trs': {'__type__':'TypedArray','ctor':'Float64Array','array':[x,y,0,0,0,0,1,1,1,1]},
        '_eulerAngles': {'__type__':'cc.Vec3','x':0,'y':0,'z':0}, '_skewX':0, '_skewY':0,
        '_is3DNode': False, '_groupIndex':0, 'groupIndex':0, '_id':'',
    })
    pid = len(data); data.append({'__type__':'cc.PrefabInfo','root':ref(1),'asset':copy.deepcopy(PREFAB_ASSET),'fileId':new_file_id(),'sync':False})
    data[nid]['_prefab'] = ref(pid)
    data[parent]['_children'].append(ref(nid))
    return nid

def sprite_template():
    return copy.deepcopy(data[find_path('分组弹窗/面板') and [c['__id__'] for c in data[find_path('分组弹窗/面板')]['_components'] if data[c['__id__']]['__type__']=='cc.Sprite'][0]])

def add_sprite(nid, frame, typ=0, size_mode=0):
    c = sprite_template(); c['node'] = ref(nid); c['_spriteFrame'] = {'__uuid__': frame}; c['_type'] = typ; c['_sizeMode'] = size_mode; c['_atlas'] = None
    data.append(c); data[nid]['_components'].append(ref(len(data)-1))

def set_frame(nid, frame):
    for c in data[nid]['_components']:
        comp = data[c['__id__']]
        if comp.get('__type__') == 'cc.Sprite': comp['_spriteFrame'] = {'__uuid__': frame}

def add_widget(nid, flags, l=0, r=0, t=0, b=0, hc=0, vc=0, ow=750, oh=1334):
    mask = find_path('分组弹窗/遮罩')
    tmpl = [c for c in data[mask]['_components'] if data[c['__id__']]['__type__']=='cc.Widget'][0]
    c = copy.deepcopy(data[tmpl['__id__']]); c['node']=ref(nid); c['_alignFlags']=flags; c['_left']=l; c['_right']=r; c['_top']=t; c['_bottom']=b; c['_horizontalCenter']=hc; c['_verticalCenter']=vc; c['_originalWidth']=ow; c['_originalHeight']=oh
    data.append(c); data[nid]['_components'].append(ref(len(data)-1))

def clone_node(old_id, new_parent):
    ids = []
    def collect(n):
        ids.append(n)
        if data[n].get('_prefab'): ids.append(data[n]['_prefab']['__id__'])
        for c in data[n].get('_components', []): ids.append(c['__id__'])
        for c in data[n].get('_children', []): collect(c['__id__'])
    collect(old_id)
    m = {}
    for old in ids:
        m[old] = len(data); data.append(None)
    def remap(x):
        if isinstance(x, dict):
            if len(x)==1 and '__id__' in x: return {'__id__': m.get(x['__id__'], x['__id__'])}
            return {k: remap(v) for k,v in x.items()}
        if isinstance(x, list): return [remap(v) for v in x]
        return x
    for old in ids:
        copied = remap(copy.deepcopy(data[old]))
        data[m[old]] = copied
        if copied.get('__type__') == 'cc.PrefabInfo':
            copied['fileId'] = new_file_id()
    new_root = m[old_id]
    data[new_root]['_parent'] = ref(new_parent)
    data[new_parent]['_children'].append(ref(new_root))
    return new_root

def set_pos_size(nid, x, y, w, h):
    data[nid]['_contentSize'] = {'__type__':'cc.Size','width':w,'height':h}
    tr = data[nid]['_trs']['array']; tr[0]=x; tr[1]=y

def set_color(nid, r,g,b,a=255):
    col = {'__type__':'cc.Color','r':r,'g':g,'b':b,'a':a}
    data[nid]['_color'] = copy.deepcopy(col)
    for c in data[nid].get('_components', []):
        comp = data[c['__id__']]
        if comp.get('__type__') == 'cc.Label': comp['_color'] = copy.deepcopy(col)

def label_comp(nid):
    for c in data[nid].get('_components', []):
        if data[c['__id__']].get('__type__') == 'cc.Label': return data[c['__id__']]
    raise SystemExit('no label in '+str(nid))

def set_label(nid, text, fs=None, lh=None, color=None, w=None, h=None, halign=None, valign=None, wrap=None, overflow=None):
    c = label_comp(nid); c['_string']=text; c['_N$string']=text
    if fs is not None: c['_fontSize']=fs
    if lh is not None: c['_lineHeight']=lh
    if w is not None or h is not None:
        c['_contentSize']={'__type__':'cc.Size','width':w if w is not None else c['_contentSize']['width'],'height':h if h is not None else c['_contentSize']['height']}
    if halign is not None: c['_N$horizontalAlign']=halign
    if valign is not None: c['_N$verticalAlign']=valign
    if wrap is not None: c['_enableWrapText']=wrap
    if overflow is not None: c['_N$overflow']=overflow
    if color is not None: set_color(nid,*color)

LABEL_TMPL_NODE = find_path('分组弹窗/面板/标题')
def add_label(name,parent,x,y,w,h,text,fs,lh,color,halign=1,valign=1,wrap=False,overflow=2):
    nid = add_node(name,parent,x,y,w,h,color=color)
    tmpl = copy.deepcopy(label_comp(LABEL_TMPL_NODE))
    tmpl['node']=ref(nid); tmpl['_materials']=[{'__uuid__':MATERIAL}]; tmpl['_string']=text; tmpl['_N$string']=text; tmpl['_fontSize']=fs; tmpl['_lineHeight']=lh; tmpl['_enableWrapText']=wrap; tmpl['_N$file']=None; tmpl['_isSystemFontUsed']=True; tmpl['_N$fontFamily']='Arial'; tmpl['_N$horizontalAlign']=halign; tmpl['_N$verticalAlign']=valign; tmpl['_N$overflow']=overflow; tmpl['_color']=copy.deepcopy(data[nid]['_color']); tmpl['_contentSize']={'__type__':'cc.Size','width':w,'height':h}; tmpl['node']=ref(nid)
    data.append(tmpl); data[nid]['_components'].append(ref(len(data)-1))
    return nid

# ---- 1) 行模板：整线设置按钮（放在原统计口径团队徽标槽位，代理行显示时隐藏团队徽标） ----
row = find_path('列表/view/content/行模板')
if not any(data[c['__id__']].get('_name')=='整线设置' for c in data[row]['_children']):
    # 左邻「添加到分组/分组名」到 -184，右邻「查看」从 -54 开始；取中点并保留两边约 9px 间距。
    btn = add_node('整线设置', row, -119, -74, 112, 36, active=False)
    add_sprite(btn, BTN_FRAME, typ=1, size_mode=0)
    txt = add_label('文字', btn, 0, 0, 106, 34, '整线设置', 20, 26, (255,238,197,255))
    print('row button added', btn)
# 分组名与「添加到分组」共用左侧槽位，收窄到同一范围（SHRINK 不会截字），避免压到新按钮。
group_tag = find_path('列表/view/content/行模板/分组名')
set_pos_size(group_tag, -259, -74, 150, 36)
label_comp(group_tag)['_contentSize'] = {'__type__':'cc.Size','width':150,'height':36}

# ---- 2) 整线设置弹窗 ----
modal = add_node('整线设置弹窗', 1, 0, 0, 750, 1334, active=False)
add_widget(modal, 45, 0,0,0,0)
mask = clone_node(find_path('分组弹窗/遮罩'), modal)
data[mask]['_name'] = '遮罩'; set_pos_size(mask,0,0,750,1334)
# 克隆出的遮罩 Widget 仍全屏拉伸
panel = add_node('面板', modal, 0, 0, 660, 900)
add_sprite(panel, POPUP_FRAME, typ=1, size_mode=0)
add_widget(panel, 18, hc=0, vc=0, ow=660, oh=900)

title = add_label('标题', panel, 0, 392, 560, 50, '整线输赢设置', 34, 42, (255,231,112,255))
close = clone_node(find_path('分组弹窗/面板/确定'), panel)
data[close]['_name']='整线关闭'; set_pos_size(close, 294, 400, 54, 54); set_frame(close, BLUE_BTN_FRAME)
ctext = data[close]['_children'][0]['__id__']; data[ctext]['_name']='文字'; set_pos_size(ctext,0,0,48,48); set_label(ctext,'×',32,38,(176,226,244,255),48,48)

target = add_label('代理', panel, 0, 334, 610, 40, '代理：—', 24, 32, (255,231,112,255))
summary = add_label('概况', panel, 0, 286, 614, 34, '整线累计 0 · 本级控制块 0 · 整线 1 人', 21, 28, (200,232,245,255))
quota = add_label('额度', panel, 0, 244, 614, 30, '', 19, 26, (148,208,232,255))

add_label('开关标签', panel, -226, 172, 150, 40, '开关', 26, 34, (229,248,252,255))
switch = add_node('整线开关', panel, -32, 172, 136, 68)
add_sprite(switch, INPUT_FRAME, typ=1, size_mode=0)
on_img = add_node('开关_开', switch, 0, 0, 108, 66, active=False)
add_sprite(on_img, TOGGLE_ON, typ=0, size_mode=0)
off_img = add_node('开关_关', switch, 0, 0, 108, 66, active=True)
add_sprite(off_img, TOGGLE_OFF, typ=0, size_mode=0)
sw_state = add_label('开关状态', panel, 92, 172, 130, 36, '已关闭', 23, 30, (160,220,235,255), halign=0)

def make_input(name, y, placeholder):
    inp = clone_node(find_path('分组弹窗/面板/输入框'), panel)
    data[inp]['_name'] = name; data[inp]['_active']=True; set_pos_size(inp, 66, y, 360, 66)
    set_frame(inp, INPUT_FRAME)
    for cr in data[inp]['_children']:
        cid=cr['__id__']; ch=data[cid]; ch['_active']=True; set_pos_size(cid, -166, 16, 336, 32)
        if ch['_name']=='文字': set_label(cid, '', 24, 31, (239,249,255,255), 336, 32, halign=0, overflow=1)
        elif ch['_name']=='提示': set_label(cid, placeholder, 22, 30, (128,185,218,255), 336, 32, halign=0, overflow=1)
    eb = [data[c['__id__']] for c in data[inp]['_components'] if data[c['__id__']]['__type__']=='cc.EditBox'][0]
    eb['maxLength']=12; eb['_N$inputFlag']=5; eb['_N$inputMode']=6; eb['_string']=''
    return inp

add_label('赢金额标签', panel, -226, 88, 160, 38, '赢金额', 25, 32, (229,248,252,255))
win_input = make_input('赢金额输入', 88, '请输入正整数，如 150000')
add_label('输金额标签', panel, -226, 4, 160, 38, '输金额', 25, 32, (229,248,252,255))
loss_input = make_input('输金额输入', 4, '请输入负整数，如 -67000')
add_label('控制概率标签', panel, -226, -80, 160, 38, '控制概率(%)', 24, 32, (229,248,252,255))
chance_input = make_input('控制概率输入', -80, '请输入 1~100 的整数')
notice = add_label('整线提示', panel, 0, -174, 590, 64, '', 21, 28, (255,196,112,255), wrap=True, overflow=2)
confirm = clone_node(find_path('分组弹窗/面板/确定'), panel)
data[confirm]['_name']='整线确定'; set_pos_size(confirm,0,-312,340,84); set_frame(confirm, BLUE_BTN_FRAME)
oktext = data[confirm]['_children'][0]['__id__']; data[oktext]['_name']='文字'; set_pos_size(oktext,0,0,326,72); set_label(oktext,'确定',31,40,(238,249,255,255),326,72)

# ---- 结构校验 ----
N=len(data)
for i,o in enumerate(data):
    # 只校验本次追加的对象：旧 Prefab 中存在历史嵌套 PrefabInfo 的紧凑写法。
    if i >= 504 and isinstance(o,dict) and o.get('__type__')=='cc.Node':
        for r in o.get('_children',[]): assert data[r['__id__']].get('__type__')=='cc.Node',('child',i)
        for r in o.get('_components',[]):
            c=data[r['__id__']]; assert c.get('__type__') not in ('cc.Node','cc.PrefabInfo'),('comp',i); assert c['node']['__id__']==i,('compnode',i,c.get('__type__'))
        assert data[o['_prefab']['__id__']].get('__type__')=='cc.PrefabInfo',('pref',i)
        tr=o['_trs']['array']; assert len(tr)==10
for o in data:
    if isinstance(o,dict) and o.get('__type__')=='cc.PrefabInfo':
        assert o['root']['__id__'] < N and o['asset']['__id__'] < N
fids=[o['fileId'] for o in data if isinstance(o,dict) and o.get('__type__')=='cc.PrefabInfo']
assert len(fids)==len(set(fids)), 'duplicate prefab fileId'
with open(PREFAB,'w',encoding='utf-8') as f:
    f.write(json.dumps(data,ensure_ascii=False,separators=(',',':')))
print('updated',PREFAB,'objects',N,'nodes',sum(1 for x in data if isinstance(x,dict) and x.get('__type__')=='cc.Node'))
print('ids', {'modal':modal,'mask':mask,'panel':panel,'title':title,'toggle':switch,'win':win_input,'loss':loss_input,'chance':chance_input,'notice':notice,'confirm':confirm,'close':close})
