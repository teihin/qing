# -*- coding: utf-8 -*-
import json, shutil, os, copy
ROOT='/Volumes/SSD/qing'
frame=json.load(open('/tmp/buyin/manifest.json'))
def U(k): return frame[k]['sprite']
k=750/1111.0
def lx(x): return round((x-555.5)*k,2)
def ly(y): return round((708-y)*k,2)

def find_root(d):
    for i,o in enumerate(d):
        if isinstance(o,dict) and o.get('_name')=='带入窗口':
            # ensure has Slider descendant
            names=set()
            def w(n):
                names.add(d[n].get('_name'))
                for c in d[n].get('_children',[]): w(c['__id__'])
            w(i)
            if 'Slider' in names and '实时扣钻石' in names: return i
    raise RuntimeError('root not found')

def patch(path):
    shutil.copyfile(path,'/tmp/buyin/orig_'+os.path.basename(path))
    d=json.load(open(path,encoding='utf-8'))
    root=find_root(d)
    def child(n,name,idx=None,has_child=None):
        cand=[c['__id__'] for c in d[n].get('_children',[]) if d[c['__id__']].get('_name')==name]
        if has_child is not None:
            cand=[c for c in cand if any(d[x['__id__']].get('_name')==has_child for x in d[c].get('_children',[]))]
        if idx is not None: return cand[idx]
        assert len(cand)==1,(path,n,name,cand)
        return cand[0]
    def comp(n,t):
        for c in d[n].get('_components',[]):
            co=d[c['__id__']]
            if isinstance(co,dict) and co.get('__type__')==t: return co
        return None
    def pos(n,x,y):
        tr=d[n].get('_trs')
        if tr is None or 'array' not in tr:
            d[n]['_trs']={'__type__':'TypedArray','ctor':'Float64Array','array':[x,y,0,0,0,0,1,1,1,0]}
        else:
            tr['array'][0]=x; tr['array'][1]=y
    def size(n,w,h):
        d[n]['_contentSize']={'__type__':'cc.Size','width':round(w,2),'height':round(h,2)}
    def anchor(n,x,y):
        d[n]['_anchorPoint']={'__type__':'cc.Vec2','x':x,'y':y}
    def color(n,r,g,b,a=255):
        d[n]['_color']={'__type__':'cc.Color','r':r,'g':g,'b':b,'a':a}
    def sprite(n,key,w,h,x,y,widget=None,active=True):
        sp=comp(n,'cc.Sprite'); assert sp is not None,(path,n,d[n].get('_name'))
        sp['_spriteFrame']={'__uuid__':U(key)}
        sp['_type']=0; sp['_sizeMode']=0
        sp['_isTrimmedMode']=False
        sp['_enabled']=True
        size(n,w,h); pos(n,x,y)
        d[n]['_active']=active
        if widget is not None:
            wg=comp(n,'cc.Widget')
            if wg:
                wg['_enabled']=True
                wg['_alignFlags']=18
                wg['_left']=0; wg['_right']=0; wg['_top']=0; wg['_bottom']=0
                wg['_horizontalCenter']=x
                wg['_verticalCenter']=y
    def label(n,text,fs,lh,ha,va,style,col,shadow=True):
        lb=comp(n,'cc.Label'); assert lb is not None,(path,n,d[n].get('_name'))
        lb['_string']=text; lb['_N$string']=text
        lb['_fontSize']=fs; lb['_lineHeight']=lh
        lb['_N$horizontalAlign']=ha; lb['_N$verticalAlign']=va
        lb['_styleFlags']=style
        lb['_enableWrapText']=False
        lb.pop('_actualFontSize',None)
        color(n,*col)
        if shadow:
            sh=comp(n,'cc.LabelShadow')
            if sh:
                sh['_enabled']=True
                sh['_color']={'__type__':'cc.Color','r':28,'g':8,'b':10,'a':210}
                sh['_offset']={'__type__':'cc.Vec2','x':0,'y':-2}
                sh['_blur']=2.0
        else:
            sh=comp(n,'cc.LabelShadow')
            if sh: sh['_enabled']=False

    bk=child(root,'bk')
    # --- panel bg ---
    panel=child(bk,'V8底板')
    sprite(panel,'buyin_v23_panel',750,956,0,0)
    d[panel]['_name']='V23面板底'
    title=child(bk,'V8标题'); d[title]['_active']=False
    close=child(bk,'关闭上上层')
    pos(close,lx(1008),ly(166)); size(close,72,72)
    clsp=comp(close,'cc.Sprite')
    if clsp: clsp['_enabled']=False   # 关闭按钮烘焙在面板底图，节点仅作点击热区

    # hide obsolete V8/V10 visuals
    for nm in ['V8_selection','V8_amount','V8_balance','V10提示','V8_caption','V8_already','V8_balance_label','V8_minimum','V8_maximum','V8_hint','编辑']:
        n=child(root,nm); d[n]['_active']=False

    # amount box + amount label
    ab=child(root,'V10金额底框')
    sprite(ab,'buyin_v23_amount_box',886*k,206*k,lx((112+998)/2),ly((264+470)/2),widget=True)
    msg=child(root,'msg')
    size(msg,520,110); pos(msg,lx(557.5),ly(362.5))
    label(msg,'500',94,104,1,1,1,(255,214,120),True)

    # stone pill
    pill=child(root,'实时扣钻石')
    sprite(pill,'buyin_v23_stone_pill',586*k,124*k,lx(557),ly(502))
    # 不随动的旧 widget 禁用
    for c in list(d[pill].get('_components',[])):
        co=d[c['__id__']]
        if co.get('__type__')=='cc.Widget': co['_enabled']=False
    cost=child(pill,'扣钻石数')
    pos(cost,lx(692)-lx(557),ly(505)-ly(502)); size(cost,160,44); anchor(cost,0,0.5)
    label(cost,'50',31,40,0,1,1,(248,222,140),True)
    for c in list(d[cost].get('_components',[])):
        co=d[c['__id__']]
        if co.get('__type__')=='cc.Widget': co['_enabled']=False
    oldic=child(pill,'钻石图标'); d[oldic]['_active']=False

    # slider
    sl=child(root,'Slider')
    pos(sl,lx(562),ly(587)); size(sl,552,50)
    slc=comp(sl,'cc.Slider'); slc['progress']=0; slc['_N$progress']=0
    pbc=comp(sl,'cc.ProgressBar'); pbc['_N$totalLength']=552; pbc['_N$progress']=0
    bg=child(sl,'Background')
    sprite(bg,'buyin_v23_slider_track',878*k,74*k,lx((124+1002)/2)-lx(562),ly(587)-ly(587))
    for c in list(d[bg].get('_components',[])):
        co=d[c['__id__']]
        if co.get('__type__')=='cc.Widget': co['_enabled']=False
    fill=child(sl,'Fill')
    sp=comp(fill,'cc.Sprite'); sp['_spriteFrame']={'__uuid__':U('buyin_v23_slider_fill')}; sp['_type']=0; sp['_sizeMode']=0; sp['_isTrimmedMode']=False
    size(fill,552,27); anchor(fill,0,0.5); pos(fill,-276,0); d[fill]['_active']=True
    sc=child(sl,'SliderCopy'); d[sc]['_active']=False
    hd=child(sl,'Handle')
    hs=comp(hd,'cc.Sprite'); hs['_spriteFrame']={'__uuid__':U('buyin_v23_handle')}; hs['_type']=0; hs['_sizeMode']=0; hs['_isTrimmedMode']=False
    size(hd,54,54); pos(hd,-276,0.7)
    lg=child(hd,'lg1'); d[lg]['_active']=False

    # min / max
    mn=child(root,'V8最低值'); pos(mn,lx(223),ly(650.5)); size(mn,120,40); anchor(mn,0,0.5)
    label(mn,'500',28,36,0,1,0,(245,240,232),True)
    mx=child(root,'V8最高值'); pos(mx,lx(990),ly(653.5)); size(mx,140,40); anchor(mx,1,0.5)
    label(mx,'8,000',30,38,2,1,0,(245,240,232),True)

    # summary card + values
    card=child(root,'V10积分底框')
    sprite(card,'buyin_v23_summary_card',944*k,212*k,lx(554),ly(796),widget=True)
    al=child(root,'已带入')
    pos(al,lx(885),ly(761)); size(al,220,44); anchor(al,1,0.5)
    label(al,'2,000',34,42,2,1,1,(255,255,255),True)
    gd=child(root,'gold')
    pos(gd,lx(885),ly(851)); size(gd,220,44); anchor(gd,1,0.5)
    label(gd,'8,331',34,42,2,1,1,(255,255,255),True)
    # old sprite under first value hidden
    old1=child(child(root,'数值底框',idx=1),'已带入'); d[old1]['_active']=False

    # diamond balance row (container node 3119 carries dynamic value label; child is baked icon+prefix)
    dr=child(root,'钻石余额')
    pos(dr,lx(647),ly(954.5)); size(dr,180,46); anchor(dr,0,0.5)
    label(dr,'19,990',34,42,0,1,1,(248,222,140),True)
    pre=child(dr,'钻石图标'); d[pre]['_name']='余额前缀'
    spr=comp(pre,'cc.Sprite'); spr['_spriteFrame']={'__uuid__':U('buyin_v23_diamond_prefix')}; spr['_type']=0; spr['_sizeMode']=0; spr['_isTrimmedMode']=False; spr['_enabled']=True
    size(pre,346*k,74*k); pos(pre,lx(469)-lx(647),ly(947)-ly(954.5)); d[pre]['_active']=True
    for c in list(d[pre].get('_components',[])):
        co=d[c['__id__']]
        if co.get('__type__')=='cc.Widget': co['_enabled']=False

    # buttons
    cf=child(root,'确认带入')
    sprite(cf,'buyin_v23_btn_confirm',484*k,158*k,lx(798),ly(1183),widget=True)
    cn=child(root,'关闭上层')
    sprite(cn,'buyin_v23_btn_cancel',482*k,158*k,lx(313),ly(1183),widget=True)
    d[cf]['_active']=True; d[cn]['_active']=True
    json.dump(d,open(path,'w',encoding='utf-8'),indent=2,ensure_ascii=False)
    print(path,'patched; root',root)

patch(ROOT+'/assets/resources/UI/panelGameView.prefab')
patch(ROOT+'/assets/Scenes/drh8.fire')
