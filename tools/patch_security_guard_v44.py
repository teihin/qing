import json, uuid, base64, os
from pathlib import Path

ROOT = Path('/Volumes/SSD/qing')
CUT_DIR = ROOT / 'assets/V10/83-安全卫士V44'
PINGFF = 'fd7307b2-666e-4c26-963d-59f787cad6fb'
FONT_MAT = 'eca5d2f2-8ef6-41c2-bbe6-f9c79d09c432'
SKEL_UUID = '4e83c100-6a1a-4590-86c1-e3c889a73edf'

def sf_uuid(name):
    meta = json.load(open(CUT_DIR / (name + '.png.meta'), encoding='utf-8'))
    subs = meta.get('subMetas', {})
    return subs[name]['uuid']

ASSETS = {n: sf_uuid(n) for n in ['sg2_panel_bg','sg2_tabs_bg','sg2_tab0_on','sg2_tab0_off','sg2_tab1_on','sg2_tab1_off','sg2_main_static','sg2_list_static','sg2_row_bg','sg2_avatar','sg2_reason_pill']}

def nid22():
    return base64.b64encode(uuid.uuid4().bytes).decode().rstrip('=')

def color(r,g,b,a=255):
    return {'__type__':'cc.Color','r':r,'g':g,'b':b,'a':a}

def find_node(arr, name, root_name=None):
    nodes = {i:d for i,d in enumerate(arr) if isinstance(d,dict) and d.get('__type__')=='cc.Node'}
    parents = {}
    for i,n in nodes.items():
        for c in n.get('_children',[]):
            parents[c['__id__']] = i
    hits = [i for i,n in nodes.items() if n.get('_name')==name]
    if root_name is not None:
        filtered=[]
        for h in hits:
            cur=h
            while cur in parents:
                cur=parents[cur]
                if nodes.get(cur,{}).get('_name')==root_name:
                    filtered.append(h); break
        hits=filtered
    if len(hits)!=1:
        raise RuntimeError(f'node {name} under {root_name} hits={hits}')
    return hits[0]

def comp(arr, node_idx, type_name):
    n = arr[node_idx]
    for c in n.get('_components',[]):
        co = arr[c['__id__']]
        if co.get('__type__') == type_name:
            return c['__id__'], co
    return None, None

def set_pos(arr, idx, x=None, y=None, sx=None, sy=None):
    t = arr[idx]['_trs']['array']
    if x is not None: t[0]=x
    if y is not None: t[1]=y
    if sx is not None: t[7]=sx
    if sy is not None: t[8]=sy

def set_size(arr, idx, w, h):
    arr[idx]['_contentSize'] = {'__type__':'cc.Size','width':w,'height':h}

def set_sprite(arr, idx, asset_name):
    _, sp = comp(arr, idx, 'cc.Sprite')
    sp['_spriteFrame'] = {'__uuid__': ASSETS[asset_name]}
    sp['_type'] = 0
    sp['_sizeMode'] = 0
    sp['_isTrimmedMode'] = False

def set_label(arr, idx, text=None, font_size=None, line_height=None, h_align=None, overflow=None, color_rgba=None, shadow=None, node_color=None):
    if text is not None:
        _, lb = comp(arr, idx, 'cc.Label')
        lb['_string'] = text
        lb['_N$string'] = text
    if font_size is not None:
        _, lb = comp(arr, idx, 'cc.Label'); lb['_fontSize']=font_size
    if line_height is not None:
        _, lb = comp(arr, idx, 'cc.Label'); lb['_lineHeight']=line_height
    if h_align is not None:
        _, lb = comp(arr, idx, 'cc.Label'); lb['_N$horizontalAlign']=h_align
    if overflow is not None:
        _, lb = comp(arr, idx, 'cc.Label'); lb['_N$overflow']=overflow
    if node_color is not None:
        arr[idx]['_color'] = color(*node_color)
    if shadow is not None:
        _, sh = comp(arr, idx, 'cc.LabelShadow')
        if sh is not None:
            sh['_color'] = color(*shadow[0])
            sh['_offset'] = {'__type__':'cc.Vec2','x':shadow[1][0],'y':shadow[1][1]}
            sh['_blur'] = shadow[2]

def add_label(arr, parent_idx, name, x, y, w, h, text, font_size, line_height, node_color, h_align=1, anchor=(0.5,0.5), overflow=2, prefab_root=None, asset_ref=None, bold=False, shadow=None):
    node_idx = len(arr)
    pi_idx = node_idx + 1
    lsh_idx = node_idx + 2
    lb_idx = node_idx + 3
    line_id = '' if asset_ref is None and prefab_root == {'__id__':1} else nid22()
    node = {
        '__type__':'cc.Node','_name':name,'_objFlags':0,'_parent':{'__id__':parent_idx},'_children':[],
        '_active':True,'_components':[{'__id__':lb_idx}],'_prefab':{'__id__':pi_idx},
        '_opacity':255,'_color':color(*node_color),
        '_contentSize':{'__type__':'cc.Size','width':w,'height':h},
        '_anchorPoint':{'__type__':'cc.Vec2','x':anchor[0],'y':anchor[1]},
        '_trs':{'__type__':'TypedArray','ctor':'Float64Array','array':[x,y,0,0,0,0,1,1,1,1]},
        '_eulerAngles':{'__type__':'cc.Vec3','x':0,'y':0,'z':0},'_skewX':0,'_skewY':0,'_is3DNode':False,'_groupIndex':0,'groupIndex':0,'_id':line_id
    }
    pinfo = {'__type__':'cc.PrefabInfo','root':prefab_root,'asset':asset_ref,'fileId':nid22(),'sync':False}
    comps = [lb_idx]
    arr.append(node); arr.append(pinfo)
    if shadow is not None:
        arr.append({'__type__':'cc.LabelShadow','_name':'','_objFlags':0,'node':{'__id__':node_idx},'_enabled':True,
            '_color':color(*shadow[0]),'_offset':{'__type__':'cc.Vec2','x':shadow[1][0],'y':shadow[1][1]},'_blur':shadow[2],'_id':line_id})
        comps.insert(0, lsh_idx)
        lb_idx = node_idx + 4
    else:
        # reserve index alignment
        arr.append({'__type__':'__placeholder__'})
        lb_idx = node_idx + 3
    # recompute because shadow changes indexes; easier rebuild node with correct component ids
    node['_components'] = [{'__id__':c} for c in comps]
    arr[node_idx] = node
    return node_idx, lb_idx

def patch_file(path, is_scene):
    arr = json.load(open(path, encoding='utf-8'))
    # root entry button + spine shield
    entry = find_node(arr, '安全卫士入口')
    shield = find_node(arr, '盾牌', '安全卫士入口')
    set_size(arr, entry, 96, 96)
    set_pos(arr, entry, 324, -469)
    _, w = comp(arr, entry, 'cc.Widget')
    if w is not None:
        w['_alignFlags'] = 36
        w['_right'] = 3
        w['_bottom'] = 150
        w['_originalWidth'] = 96
        w['_originalHeight'] = 96
    set_size(arr, shield, 96, 108)
    set_pos(arr, shield, 0, 0, 0.71, 0.71)
    sp_idx, _ = comp(arr, shield, 'cc.Sprite')
    if sp_idx is not None:
        arr[sp_idx] = {
            '__type__':'sp.Skeleton','_name':'','_objFlags':0,'node':{'__id__':shield},'_enabled':True,
            '_materials':[{'__uuid__':'7afd064b-113f-480e-b793-8817d19f63c3'}],
            'paused':False,'defaultSkin':'default','defaultAnimation':'animation','_preCacheMode':0,
            'loop':True,'premultipliedAlpha':False,'timeScale':1,'_accTime':0,'_playCount':0,
            '_frameCache':None,'_curFrame':None,'_skeletonCache':None,'_animationName':'animation',
            '_animationQueue':[],'_headAniInfo':None,'_playTimes':0,'_isAniComplete':True,
            '_N$skeletonData':{'__uuid__':SKEL_UUID},'_N$_defaultCacheMode':0,'_N$debugSlots':False,
            '_N$debugBones':False,'_N$debugMesh':False,'_N$useTint':False,'_N$enableBatch':False,'_id':''
        } if is_scene else {
            '__type__':'sp.Skeleton','_name':'','_objFlags':0,'node':{'__id__':shield},'_enabled':True,
            '_materials':[{'__uuid__':'7afd064b-113f-480e-b793-8817d19f63c3'}],
            'defaultSkin':'default','defaultAnimation':'animation','loop':True,'premultipliedAlpha':False,'timeScale':1,
            '_N$skeletonData':{'__uuid__':SKEL_UUID},'_accTime':0,'_playCount':0,'_frameCache':None,'_curFrame':None,
            '_skeletonCache':None,'_animationName':'animation','_animationQueue':[],'_headAniInfo':None,'_playTimes':0,
            '_isAniComplete':True,'_N$_defaultCacheMode':0,'_N$debugSlots':False,'_N$debugBones':False,
            '_N$debugMesh':False,'_N$useTint':False,'_N$enableBatch':False,'_id':''
        }
    # popup
    root = find_node(arr, '安全卫士')
    panel = find_node(arr, '面板', '安全卫士')
    set_size(arr, panel, 614, 770)
    set_sprite(arr, panel, 'sg2_panel_bg')
    _, pw = comp(arr, panel, 'cc.Widget')
    if pw is not None:
        pw['_verticalCenter'] = 0
        pw['_originalWidth'] = 614
        pw['_originalHeight'] = 770
    main_tab = find_node(arr, '主Tab', '安全卫士')
    list_tab = find_node(arr, '名单Tab', '安全卫士')
    set_size(arr, main_tab, 614, 770); set_size(arr, list_tab, 614, 770)
    main_bg = find_node(arr, '主底图', '安全卫士')
    list_bg = find_node(arr, '名单底图', '安全卫士')
    set_size(arr, main_bg, 614, 770); set_sprite(arr, main_bg, 'sg2_main_static')
    set_size(arr, list_bg, 614, 770); set_sprite(arr, list_bg, 'sg2_list_static')
    # tabs
    tab_base = find_node(arr, 'Tab底', '安全卫士')
    set_pos(arr, tab_base, 0, 308); set_size(arr, tab_base, 554, 78); set_sprite(arr, tab_base, 'sg2_tabs_bg')
    for tab_name, x, on_asset, off_asset in [('安全卫士Tab0', -137, 'sg2_tab0_on', 'sg2_tab0_off'), ('安全卫士Tab1', 137, 'sg2_tab1_on', 'sg2_tab1_off')]:
        tab = find_node(arr, tab_name, '安全卫士')
        set_pos(arr, tab, x, 308); set_size(arr, tab, 270, 70)
        for child_name, asset, active in [('选中图', on_asset, tab_name.endswith('0')), ('未选图', off_asset, not tab_name.endswith('0'))]:
            ch = find_node(arr, child_name, tab_name)
            set_size(arr, ch, 270, 70); set_sprite(arr, ch, asset); arr[ch]['_active'] = active
    close = find_node(arr, '安全卫士关闭', '安全卫士')
    arr[close]['_opacity'] = 0
    set_pos(arr, close, 289, 336); set_size(arr, close, 60, 60)
    # main labels
    label30 = find_node(arr, '近30天数', '安全卫士')
    label3 = find_node(arr, '近3天数', '安全卫士')
    set_pos(arr, label30, -144, -309); set_size(arr, label30, 200, 50)
    set_label(arr, label30, '0', 42, 52, 1, 2, node_color=(255,56,60,255),
              shadow=((60,8,10,180),(0,-2),3))
    set_pos(arr, label3, 142, -309); set_size(arr, label3, 200, 50)
    set_label(arr, label3, '0', 42, 52, 1, 2, node_color=(255,56,60,255),
              shadow=((60,8,10,180),(0,-2),3))
    # add title labels if not exist
    try:
        t30 = find_node(arr, '近30天标题', '主Tab')
    except Exception:
        t30, _ = add_label(arr, main_tab, '近30天标题', -144, -251, 220, 34, '近 30 天封禁人数', 24, 30, (143,142,152,255), 1, (0.5,0.5), 4,
            {'__id__': 1} if not is_scene else {'__id__': 6},
            {'__id__': 0} if not is_scene else {'__uuid__':'1c485fb2-99c7-499b-a5e1-395955406b76'},
            shadow=((10,6,12,200),(0,-1),2))
        arr[main_tab]['_children'].append({'__id__': t30})
    try:
        t3 = find_node(arr, '近3天标题', '主Tab')
    except Exception:
        t3, _ = add_label(arr, main_tab, '近3天标题', 142, -251, 220, 34, '近 3 天封禁人数', 24, 30, (143,142,152,255), 1, (0.5,0.5), 4,
            {'__id__': 1} if not is_scene else {'__id__': 6},
            {'__id__': 0} if not is_scene else {'__uuid__':'1c485fb2-99c7-499b-a5e1-395955406b76'},
            shadow=((10,6,12,200),(0,-1),2))
        arr[main_tab]['_children'].append({'__id__': t3})
    # list scroll area
    scroll = find_node(arr, '名单滚动', '安全卫士')
    set_pos(arr, scroll, 0, -30); set_size(arr, scroll, 552, 584)
    view = find_node(arr, 'view', '安全卫士')
    set_size(arr, view, 552, 584)
    _, vw = comp(arr, view, 'cc.Widget')
    if vw is not None:
        vw['_originalWidth'] = 552; vw['_originalHeight'] = 584
    content = find_node(arr, 'content', '安全卫士')
    set_size(arr, content, 552, 584)
    set_pos(arr, content, 0, 292)  # anchor top, top at +584/2
    # layout width
    _, lay = comp(arr, content, 'cc.Layout')
    if lay is not None:
        lay['_layoutSize'] = {'__type__':'cc.Size','width':552,'height':0}
        lay['_N$cellSize'] = {'__type__':'cc.Size','width':552,'height':108}
        lay['_N$spacingY'] = 8
    row = find_node(arr, '行模板', '安全卫士')
    set_size(arr, row, 552, 108)
    set_pos(arr, row, 0, 0)
    # row children
    row_bg = find_node(arr, '行底', '安全卫士')
    set_size(arr, row_bg, 552, 108); set_pos(arr, row_bg, 0, 0); set_sprite(arr, row_bg, 'sg2_row_bg')
    avatar = find_node(arr, '头像', '安全卫士')
    set_size(arr, avatar, 70, 70); set_pos(arr, avatar, -228, 6); set_sprite(arr, avatar, 'sg2_avatar')
    pill = find_node(arr, '原因底', '安全卫士')
    set_size(arr, pill, 86, 30); set_pos(arr, pill, -137, -25); set_sprite(arr, pill, 'sg2_reason_pill')
    nick = find_node(arr, '昵称', '安全卫士')
    arr[nick]['_anchorPoint'] = {'__type__':'cc.Vec2','x':0,'y':0.5}
    set_size(arr, nick, 300, 40); set_pos(arr, nick, -180, 18)
    set_label(arr, nick, '玩家***01', 29, 36, 0, 2, node_color=(244,244,246,255),
              shadow=((10,4,10,150),(0,-1),2))
    # rename ID -> 日期
    date = find_node(arr, 'ID', '安全卫士')
    arr[date]['_name'] = '日期'
    arr[date]['_anchorPoint'] = {'__type__':'cc.Vec2','x':1,'y':0.5}
    set_size(arr, date, 180, 32); set_pos(arr, date, 260, 18)
    set_label(arr, date, '', 24, 30, 2, 1, node_color=(152,150,160,255), shadow=None)
    # rename 封禁天数 -> 状态
    status = find_node(arr, '封禁天数', '安全卫士')
    arr[status]['_name'] = '状态'
    arr[status]['_anchorPoint'] = {'__type__':'cc.Vec2','x':1,'y':0.5}
    set_size(arr, status, 180, 32); set_pos(arr, status, 260, -24)
    set_label(arr, status, '冻结', 26, 32, 2, 2, node_color=(242,242,244,255),
              shadow=((40,8,10,150),(0,-1),2))
    reason = find_node(arr, '原因', '安全卫士')
    arr[reason]['_anchorPoint'] = {'__type__':'cc.Vec2','x':0,'y':0.5}
    set_size(arr, reason, 52, 30); set_pos(arr, reason, -149, -25)
    set_label(arr, reason, '伙牌', 20, 26, 0, 2, node_color=(255,90,130,255), shadow=None)
    empty = find_node(arr, '空提示', '安全卫士')
    set_pos(arr, empty, 0, -30)
    set_label(arr, empty, '暂无封禁记录', 26, 34, 1, 2, node_color=(184,179,192,255),
              shadow=((20,4,8,160),(0,-1),2))
    json.dump(arr, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    print('patched', path, 'objects', len(arr))

for path, is_scene in [('/Volumes/SSD/qing/assets/resources/UI/panelGameView.prefab', False), ('/Volumes/SSD/qing/assets/Scenes/drh8.fire', True)]:
    patch_file(path, is_scene)
