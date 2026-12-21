import json, copy, os, base64
ROOT='/Volumes/SSD/qing'
manifest=json.load(open('/tmp/flip/manifest.json'))
SF_UUID=manifest['sprite']
k=750/851.0
W=664*k; H=452*k
MSG_Y=(926-886.75)*k
CANCEL_X=(294.5-430)*k; CONFIRM_X=(563.5-430)*k; BTN_Y=(926-1046.5)*k
CANCEL_W=236*k; CONFIRM_W=244*k; BTN_H=76*k
used_files=set()
def new_fileid():
    while True:
        s=base64.b64encode(os.urandom(16)).decode().rstrip('=')
        if len(s)>=22 and s not in used_files:
            used_files.add(s); return s[:22]
for path in ['assets/resources/UI/panelGameView.prefab','assets/Scenes/drh8.fire']:
    fp=os.path.join(ROOT,path)
    d=json.load(open(fp,encoding='utf-8'))
    assert not any(isinstance(o,dict) and o.get('__type__')=='cc.Node' and o.get('_name')=='翻牌确认弹窗' for o in d), path
    for o in d:
        if isinstance(o,dict) and o.get('__type__')=='cc.PrefabInfo' and 'fileId' in o: used_files.add(o['fileId'])
    cut=next(i for i,o in enumerate(d) if isinstance(o,dict) and o.get('__type__')=='cc.Node' and o.get('_name')=='切牌确认弹窗')
    def child(n,name):
        for c in d[n]['_children']:
            if d[c['__id__']]['_name']==name: return c['__id__']
        raise KeyError(name)
    def comp(n,typ):
        for c in d[n]['_components']:
            if d[c['__id__']].get('__type__')==typ: return c['__id__']
        raise KeyError(typ)
    root_idx=d[cut]['_parent']['__id__']
    styles={}
    styles['root']=cut; styles['mask']=child(cut,'V8遮罩'); styles['panel']=child(cut,'面板')
    styles['bg']=child(styles['panel'],'面板底图'); styles['cancel']=child(styles['panel'],'切牌取消'); styles['confirm']=child(styles['panel'],'切牌确认')
    tpl_node={k2: copy.deepcopy(d[v]) for k2,v in styles.items()}
    tpl_root_widget=copy.deepcopy(d[comp(styles['root'],'cc.Widget')])
    tpl_mask_sprite=copy.deepcopy(d[comp(styles['mask'],'cc.Sprite')])
    tpl_mask_widget=copy.deepcopy(d[comp(styles['mask'],'cc.Widget')])
    tpl_panel_widget=copy.deepcopy(d[comp(styles['panel'],'cc.Widget')])
    tpl_bg_sprite=copy.deepcopy(d[comp(styles['bg'],'cc.Sprite')])
    tpl_label=copy.deepcopy(d[comp(child(styles['panel'],'文案第2行'),'cc.Label')])
    tpl_btn_sprite=copy.deepcopy(d[comp(styles['cancel'],'cc.Sprite')])
    tpl_btn=copy.deepcopy(d[comp(styles['cancel'],'cc.Button')])
    tpl_pinfo=copy.deepcopy(d[styles['root']]['_prefab']['__id__'] and d[d[styles['root']]['_prefab']['__id__']])
    def append(o):
        d.append(o); return len(d)-1
    def new_pinfo():
        pi=copy.deepcopy(tpl_pinfo); pi['fileId']=new_fileid(); pi['root']={'__id__':root_idx}
        return append(pi)
    def clone_node(tpl_name, name, parent_idx, size, anchor, pos, active=True, color=None, opacity=255):
        nd=copy.deepcopy(tpl_node[tpl_name])
        nd['_name']=name; nd['_parent']={'__id__':parent_idx}; nd['_children']=[]; nd['_components']=[]; nd['_active']=active
        nd['_opacity']=opacity
        nd['_color']=color if color is not None else {'__type__':'cc.Color','r':255,'g':255,'b':255,'a':255}
        nd['_contentSize']={'__type__':'cc.Size','width':size[0],'height':size[1]}
        nd['_anchorPoint']={'__type__':'cc.Vec2','x':anchor[0],'y':anchor[1]}
        nd['_trs']={'__type__':'TypedArray','ctor':'Float64Array','array':[pos[0],pos[1],0,0,0,0,1,1,1,1]}
        nd['_eulerAngles']={'__type__':'cc.Vec3','x':0,'y':0,'z':0}
        nd['_prefab']=None
        idx=append(nd)
        nd['_prefab']={'__id__':new_pinfo()}
        return idx
    def add_comp(node_idx, tpl, typ, name=''):
        cp=copy.deepcopy(tpl); cp['node']={'__id__':node_idx}; cp['_name']=name
        idx=append(cp); d[node_idx]['_components'].append({'__id__':idx}); return idx
    # nodes
    n_root=clone_node('root','翻牌确认弹窗',root_idx,(750,1334),(0.5,0.5),(0,0),active=False)
    w=copy.deepcopy(tpl_root_widget); w['node']={'__id__':n_root}; w['_alignFlags']=45; w['_originalWidth']=750; w['_originalHeight']=1334
    w['_left']=w['_right']=w['_top']=w['_bottom']=0
    idx=append(w); d[n_root]['_components'].append({'__id__':idx})
    mask_color={'__type__':'cc.Color','r':0,'g':10,'b':22,'a':255}
    n_mask=clone_node('mask','V8遮罩',n_root,(750,1334),(0.5,0.5),(0,0),active=True,color=mask_color,opacity=190)
    sp=copy.deepcopy(tpl_mask_sprite); sp['node']={'__id__':n_mask}; idx=append(sp); d[n_mask]['_components'].append({'__id__':idx})
    wg=copy.deepcopy(tpl_mask_widget); wg['node']={'__id__':n_mask}; wg['_alignFlags']=45; wg['_originalWidth']=750; wg['_originalHeight']=1334
    wg['_left']=wg['_right']=wg['_top']=wg['_bottom']=0; idx=append(wg); d[n_mask]['_components'].append({'__id__':idx})
    n_panel=clone_node('panel','面板',n_root,(W,H),(0.5,0.5),(0,0),active=True)
    wg=copy.deepcopy(tpl_panel_widget); wg['node']={'__id__':n_panel}; wg['_alignFlags']=18; wg['_verticalCenter']=0; wg['_horizontalCenter']=0
    wg['_originalWidth']=W; wg['_originalHeight']=H; idx=append(wg); d[n_panel]['_components'].append({'__id__':idx})
    n_bg=clone_node('bg','面板底图',n_panel,(W,H),(0.5,0.5),(0,0),active=True)
    sp=copy.deepcopy(tpl_bg_sprite); sp['node']={'__id__':n_bg}; sp['_spriteFrame']={'__uuid__':SF_UUID}; sp['_type']=0; sp['_sizeMode']=0
    idx=append(sp); d[n_bg]['_components'].append({'__id__':idx})
    msg_color={'__type__':'cc.Color','r':245,'g':245,'b':245,'a':255}
    n_msg=clone_node('bg','msg',n_panel,(450,104),(0.5,0.5),(0,MSG_Y),active=True,color=msg_color)
    lb=copy.deepcopy(tpl_label); lb['node']={'__id__':n_msg}
    txt='确认消耗500钻石翻开本局所有牌吗？'
    lb['_string']=txt; lb['_N$string']=txt
    lb['_fontSize']=32; lb['_lineHeight']=41; lb['_enableWrapText']=True; lb['_styleFlags']=0
    lb['_N$horizontalAlign']=1; lb['_N$verticalAlign']=1; lb['_N$fontFamily']='PingFF'; lb['_N$overflow']=2
    idx=append(lb); d[n_msg]['_components'].append({'__id__':idx})
    def make_btn(tpl_key,node_name,parent,size,pos,opacity):
        n=clone_node(tpl_key,node_name,parent,size,(0.5,0.5),pos,active=True,opacity=opacity)
        sp=copy.deepcopy(tpl_btn_sprite); sp['node']={'__id__':n}; sp['_spriteFrame']={'__uuid__':'a23235d1-15db-4b95-8439-a2e005bfff91'}
        sp['_type']=0; idx=append(sp); d[n]['_components'].append({'__id__':idx})
        bt=copy.deepcopy(tpl_btn); bt['node']={'__id__':n}; bt['clickEvents']=[]; bt['_N$target']=None
        idx=append(bt); d[n]['_components'].append({'__id__':idx})
        return n
    n_cancel=make_btn('cancel','翻牌取消',n_panel,(CANCEL_W,BTN_H),(CANCEL_X,BTN_Y),0)
    n_confirm=make_btn('confirm','翻牌确认',n_panel,(CONFIRM_W,BTN_H),(CONFIRM_X,BTN_Y),0)
    # link children
    d[n_root]['_children']=[{'__id__':n_mask},{'__id__':n_panel}]
    d[n_panel]['_children']=[{'__id__':n_bg},{'__id__':n_msg},{'__id__':n_cancel},{'__id__':n_confirm}]
    d[root_idx]['_children'].append({'__id__':n_root})
    json.dump(d,open(fp,'w',encoding='utf-8'),ensure_ascii=False,indent=2)
    print(path,'added',n_root,'objs',len(d),'W,H',round(W,2),round(H,2),'msgY',round(MSG_Y,2),'btns',round(CANCEL_W,1),round(CONFIRM_W,1),round(BTN_H,1),round(CANCEL_X,1),round(CONFIRM_X,1),round(BTN_Y,1))
