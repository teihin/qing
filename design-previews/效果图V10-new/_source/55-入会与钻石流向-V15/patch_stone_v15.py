# -*- coding: utf-8 -*-
import json, os, copy, uuid
ROOT="/Volumes/SSD/qing"; SRC=os.path.join(ROOT,"design-previews/效果图V10-new/_source/55-入会与钻石流向-V15")
IDS=json.load(open(os.path.join(SRC,"clubstone_ids_v15.json"),encoding="utf-8"))["ids"]
def sf(n): return {"__uuid__":IDS[n]["sf"]}
def comp(d,node,t): return [co:=d[c["__id__"]] for c in d[node].get("_components",[]) or [] if d[c["__id__"]].get("__type__")==t]
def setsize(d,i,w,h=None):
    cs=d[i]["_contentSize"]; cs["width"]=w
    if h is not None: cs["height"]=h
def setpos(d,i,x,y=None):
    a=d[i]["_trs"]["array"]; a[0]=x
    if y is not None: a[1]=y
def setsprite(d,i,name,typ=0,enabled=True):
    sp=comp(d,i,"cc.Sprite")[0]; sp["_spriteFrame"]=sf(name); sp["_type"]=typ; sp["_sizeMode"]=0; sp["_enabled"]=enabled; sp["_isTrimmedMode"]=False
def setwidget(d,i,**kw):
    w=comp(d,i,"cc.Widget")[0]
    for k,v in kw.items(): w[k]=v

def patch_panel():
    f=os.path.join(ROOT,"assets/resources/UI/panelStoneWater.prefab")
    d=json.load(open(f,encoding="utf-8"))
    byname={o.get("_name"):i for i,o in enumerate(d) if o.get("__type__")=="cc.Node"}
    # bg
    setsprite(d,byname["背景"],"sw_bg_v15"); setsize(d,byname["背景"],750,1624); setpos(d,byname["背景"],0,0)
    # topbar
    tb=byname["标题栏"]; setsprite(d,tb,"sw_topbar_v15"); setsize(d,tb,750,114); setpos(d,tb,0,755)
    setwidget(d,tb,_alignFlags=17,_top=0,_horizontalCenter=0,_originalWidth=750,_originalHeight=114)
    d[byname["标题字"]]["_active"]=False
    cl=next(d[c["__id__"]] for c in d[tb]["_children"] if d[c["__id__"]].get("_name")=="关闭")["__id__"] if False else next(c["__id__"] for c in d[tb]["_children"] if d[c["__id__"]].get("_name")=="关闭")
    comp(d,cl,"cc.Sprite")[0]["_enabled"]=False
    setsize(d,cl,64,64); setpos(d,cl,-317,0)
    for c in d[cl]["_children"]: d[c["__id__"]]["_active"]=False
    # section
    sec=byname["分节标题"]; setsprite(d,sec,"sw_section_v15"); setsize(d,sec,750,66); setpos(d,sec,0,641)
    setwidget(d,sec,_alignFlags=17,_top=138,_horizontalCenter=0,_originalWidth=750,_originalHeight=66)
    # head
    hd=byname["表头"]; setsprite(d,hd,"sw_head_v15",typ=1); setsize(d,hd,710,62); setpos(d,hd,0,560)
    setwidget(d,hd,_alignFlags=17,_top=221,_horizontalCenter=0,_originalWidth=710,_originalHeight=62)
    for c in d[hd]["_children"]:
        nm=d[c["__id__"]].get("_name")
        if nm=="表头字": d[c["__id__"]]["_active"]=False
    # labels 说明/收支/流向后/时间 inside 表头
    cfg={"说明":(-74,fs:=(29),140,44),"收支":(125,29,130,44),"流向后":(285,29,140,44),"时间":(-266,29,150,44)}
    for c in d[hd]["_children"]:
        nd=d[c["__id__"]]; nm=nd.get("_name")
        if nm in cfg and comp(d,c["__id__"],"cc.Label"):
            nd["_active"]=True
            x,fsize,w,h=cfg[nm]; setpos(d,c["__id__"],x,0); setsize(d,c["__id__"],w,h)
            lb=comp(d,c["__id__"],"cc.Label")[0]
            lb["_enabled"]=True; lb["_fontSize"]=fsize; lb["_lineHeight"]=36; lb["_N$horizontalAlign"]=1; lb["_N$verticalAlign"]=1
            lb["_N$overflow"]=2; lb["_color"]={"__type__":"cc.Color","r":255,"g":231,"b":172,"a":255}
            if nm=="收支": lb["_string"]="收支"; lb["_N$string"]="收支"
            for ol in comp(d,c["__id__"],"cc.LabelOutline"): ol["_enabled"]=False
    # list
    ls=byname["列表"]; comp(d,ls,"cc.Sprite")[0]["_enabled"]=False
    setsize(d,ls,710,1169); setpos(d,ls,0,-77.5)
    setwidget(d,ls,_alignFlags=45,_left=20,_right=20,_top=305,_bottom=150,_originalWidth=710,_originalHeight=1169)
    view=byname["view"]; setsize(d,view,710,1169); setpos(d,view,0,0)
    ct=byname["content"]; ctid=ct; setsize(d,ct,710,100); setpos(d,ct,0,584.5)
    setwidget(d,ct,_alignFlags=41,_left=0,_right=0,_top=0,_originalWidth=710)
    lay=comp(d,ct,"cc.Layout")[0]; lay["_enabled"]=True; lay["_N$layoutType"]=2; lay["_resize"]=1
    lay["_N$layoutSize"]={"__type__":"cc.Size","width":710,"height":100}
    lay["_N$paddingTop"]=8; lay["_N$paddingBottom"]=12; lay["_N$spacingY"]=14
    # pager
    pg=byname["分页"]; setsize(d,pg,750,76); setpos(d,pg,0,-694)
    setwidget(d,pg,_alignFlags=20,_bottom=80,_originalWidth=750,_originalHeight=76)
    comp(d,pg,"cc.Layout")[0]["_enabled"]=False
    for nm,asset,x in [("首页","sw_pg_first_v15",-266),("上一页","sw_pg_prev_v15",-149),("下一页","sw_pg_next_v15",149),("尾页","sw_pg_last_v15",266)]:
        ni=byname[nm]; setsprite(d,ni,asset); setsize(d,ni,72,62); setpos(d,ni,x,0)
        for c in d[ni]["_children"]: d[c["__id__"]]["_active"]=False
    pill=byname["V8页码底框"]; setsprite(d,pill,"sw_pg_pill_v15"); setsize(d,pill,172,66); setpos(d,pill,0,0)
    pn=byname["页码"]; setsize(d,pn,172,66); setpos(d,pn,0,0)
    lb=comp(d,pn,"cc.Label")[0]; lb["_fontSize"]=31; lb["_lineHeight"]=36; lb["_N$horizontalAlign"]=1; lb["_N$verticalAlign"]=1; lb["_N$overflow"]=2
    lb["_color"]={"__type__":"cc.Color","r":58,"g":34,"b":12,"a":255}
    for ol in comp(d,pn,"cc.LabelOutline"): ol["_enabled"]=False
    json.dump(d,open(f,"w",encoding="utf-8"),ensure_ascii=False,indent=2)
    print("patched panelStoneWater")

def patch_row():
    src=os.path.join(ROOT,"assets/resources/Prefabs/金币流向对象.prefab")
    d=json.load(open(src,encoding="utf-8"))
    byname={o.get("_name"):i for i,o in enumerate(d) if o.get("__type__")=="cc.Node"}
    d[1]["_name"]="钻石流向对象"; setsize(d,1,710,82)
    setsprite(d,1,"sw_row_v15",typ=1)
    # separators & line off (baked into plate)
    for nm in ("line","V8列分隔0","V8列分隔1","V8列分隔2"): d[byname[nm]]["_active"]=False
    # labels
    for nm,x,w,h,fs in [("time",-263,190,44,26),("type",-66,120,44,27),("count",127,150,46,32),("now",285,160,44,29)]:
        i=byname[nm]; setsize(d,i,w,h); setpos(d,i,x,0); d[i]["_anchorPoint"]={"__type__":"cc.Vec2","x":0.5,"y":0.5}
        lb=comp(d,i,"cc.Label")[0]
        lb["_fontSize"]=fs; lb["_lineHeight"]=fs+5; lb["_N$horizontalAlign"]=1; lb["_N$verticalAlign"]=1; lb["_N$overflow"]=2; lb["_enabled"]=True
        lb["_color"]={"__type__":"cc.Color","r":245,"g":236,"b":220,"a":255}
        for ol in comp(d,i,"cc.LabelOutline"): ol["_enabled"]=False
    # icons
    for nm in ("V8类型图标_in","V8类型图标_out","V8类型图标_gift","V8类型图标_game"):
        i=byname[nm]; setsize(d,i,46,46); setpos(d,i,-134,0)
    setsprite(d,byname["V8类型图标_out"],"sw_icon_out_v15"); d[byname["V8类型图标_out"]]["_active"]=True
    setsprite(d,byname["V8类型图标_game"],"sw_icon_game_v15"); d[byname["V8类型图标_game"]]["_active"]=False
    for nm in ("V8类型图标_in","V8类型图标_gift"):
        d[byname[nm]]["_active"]=False
        sp=comp(d,byname[nm],"cc.Sprite")
        if sp: sp[0]["_enabled"]=False
    # remove old 小金币 child under count? keep inactive
    if d[byname["count"]].get("_children"):
        for c in d[byname["count"]]["_children"]: d[c["__id__"]]["_active"]=False
    out=os.path.join(ROOT,"assets/resources/Prefabs/钻石流向对象.prefab")
    json.dump(d,open(out,"w",encoding="utf-8"),ensure_ascii=False,indent=2)
    mu=str(uuid.uuid5(uuid.UUID("6f1e8d1a-4a5b-4c7d-9e8f-20261220c001"),"prefab/钻石流向对象"))
    json.dump({"ver":"1.3.2","uuid":mu,"importer":"prefab","optimizationPolicy":"AUTO","asyncLoadAssets":False,"readonly":False,"subMetas":{}},open(out+".meta","w",encoding="utf-8"),ensure_ascii=False,indent=2)
    print("built 钻石流向对象.prefab",mu)

patch_panel(); patch_row()
