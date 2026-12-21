# -*- coding: utf-8 -*-
"""把 V16 切图/布局写入 panelClubGoldPad.prefab（保留业务节点名/按钮/EditBox 引用）。"""
import os, json, copy
ROOT="/Volumes/SSD/qing"
SRC=os.path.join(ROOT,"design-previews/效果图V10-new/_source/56-玩家上下分-V16")
IDS=json.load(open(os.path.join(SRC,"updown_ids_v16.json"),encoding="utf-8"))["ids"]
PREFAB=os.path.join(ROOT,"assets/resources/UI/panelClubGoldPad.prefab")
FONT="fd7307b2-666e-4c26-963d-59f787cad6fb"
ASSET_UUID="f9f2b5d6-0f7a-4d47-b4c1-7b3f2d9a6e80"
d=json.load(open(PREFAB,encoding="utf-8"))
byid={i:o for i,o in enumerate(d) if isinstance(o,dict)}
def ref(x): return byid[x["__id__"]] if isinstance(x,dict) and "__id__" in x else None
def comps(node): return [ref(c) for c in node.get("_components",[]) if ref(c)]
def find_comp(node,t):
    for c in comps(node):
        if c.get("__type__")==t: return c
    return None
def setpos(node,x,y):
    arr=node["_trs"]["array"]; arr[0]=x; arr[1]=y
def setsize(node,w,h):
    node["_contentSize"]["width"]=w; node["_contentSize"]["height"]=h
def setsprite(node,name,sliced=False):
    sp=find_comp(node,"cc.Sprite")
    assert sp, node.get("_name")
    sp["_spriteFrame"]={"__uuid__":IDS[name]["sf"]}
    sp["_type"]=1 if sliced else 0
    sp["_sizeMode"]=0
    sp["_isTrimmedMode"]=False
    return sp
def setcolor(o,r,g,b,a=255): o._set if False else None
def color(r,g,b,a=255): return {"__type__":"cc.Color","r":r,"g":g,"b":b,"a":a}
def setlabel(lbl,fs=None,lh=None,col=None,align=None,valign=1,wrap=False,overflow=None):
    if fs is not None: lbl["_fontSize"]=fs
    if lh is not None: lbl["_lineHeight"]=lh
    if fs is not None: lbl["_N$file"]={"__uuid__":FONT}; lbl["_isSystemFontUsed"]=False
    if col is not None:
        lbl["_color"]=color(*col)
        _n=byid.get(lbl.get("node",{}).get("__id__"))
        if _n is not None: _n["_color"]=color(*col)
    if align is not None: lbl["_N$horizontalAlign"]=align
    if valign is not None: lbl["_N$verticalAlign"]=valign
    lbl["_enableWrapText"]=wrap
    if overflow is not None: lbl["_N$overflow"]=overflow
def add_outline(node_node_idx,node,rgb,width=1):
    # 已有则不重复加
    for c in comps(node):
        if c.get("__type__")=="cc.LabelOutline":
            c["_enabled"]=True; c["_color"]=color(*rgb); c["_width"]=width; return
    idx=len(d)
    d.append({"__type__":"cc.LabelOutline","_name":"","_objFlags":0,"node":{"__id__":node_node_idx},"_enabled":True,
              "_color":color(*rgb),"_width":width,"_id":""})
    node["_components"].append({"__id__":idx})

# 找到 bk 与子节点
bk=None; bk_idx=None
for i,o in enumerate(d):
    if isinstance(o,dict) and o.get("__type__")=="cc.Node" and o.get("_name")=="bk": bk=o; bk_idx=i
assert bk
children={}
for ch in bk["_children"]:
    cn=byid[ch["__id__"]]; children[cn.get("_name")]=ch["__id__"]
def child(name):
    i=children[name]; return i,byid[i]

# ---- bk 底板 ----
setsize(bk,750,866); setpos(bk,0,45); setsprite(bk,"ud_panel_v16")
w=find_comp(bk,"cc.Widget")
if w: w["_enabled"]=False

def add_sprite_component(node_idx,node,name,sliced=False):
    idx=len(d)
    d.append({"__type__":"cc.Sprite","_name":"","_objFlags":0,"_enabled":True,
              "_materials":[{"__uuid__":"eca5d2f2-8ef6-41c2-bbe6-f9c79d09c432"}],
              "_srcBlendFactor":770,"_dstBlendFactor":771,
              "_spriteFrame":{"__uuid__":IDS[name]["sf"]},"_type":1 if sliced else 0,"_sizeMode":0,
              "_fillType":0,"_fillCenter":{"__type__":"cc.Vec2","x":0,"y":0},"_fillStart":0,"_fillRange":0,
              "_isTrimmedMode":False,"_atlas":None,"_id":"","node":{"__id__":node_idx}})
    node["_components"].append({"__id__":idx})

# ---- 标题（标签停用，子节点贴透明金字图；不能与 Label 共用同一节点）----
def add_sprite_child(parent_idx,parent,name,w,h,asset,file_id):
    if any(byid[c["__id__"]].get("_name")==name for c in parent["_children"]): return
    pidx=len(d); d.append({"__type__":"cc.PrefabInfo","root":{"__id__":1},"asset":{"__uuid__":ASSET_UUID},"fileId":file_id,"sync":False})
    nidx=len(d)
    d.append({"__type__":"cc.Node","_name":name,"_objFlags":0,"_parent":{"__id__":parent_idx},"_children":[],"_active":True,
              "_components":[],"_prefab":{"__id__":pidx},"_opacity":255,"_color":color(255,255,255),
              "_contentSize":{"__type__":"cc.Size","width":w,"height":h},
              "_anchorPoint":{"__type__":"cc.Vec2","x":0.5,"y":0.5},
              "_trs":{"__type__":"TypedArray","ctor":"Float64Array","array":[0,0,0,0,0,0,1,1,1,1]},
              "_eulerAngles":{"__type__":"cc.Vec3","x":0,"y":0,"z":0},"_skewX":0,"_skewY":0,"_is3DNode":False,"_groupIndex":0,"groupIndex":0,"_id":""})
    sidx=len(d)
    d.append({"__type__":"cc.Sprite","_name":"","_objFlags":0,"_enabled":True,
              "_materials":[{"__uuid__":"eca5d2f2-8ef6-41c2-bbe6-f9c79d09c432"}],
              "_srcBlendFactor":770,"_dstBlendFactor":771,
              "_spriteFrame":{"__uuid__":IDS[asset]["sf"]},"_type":0,"_sizeMode":0,
              "_fillType":0,"_fillCenter":{"__type__":"cc.Vec2","x":0,"y":0},"_fillStart":0,"_fillRange":0,
              "_isTrimmedMode":False,"_atlas":None,"_id":"","node":{"__id__":nidx}})
    d[nidx]["_components"].append({"__id__":sidx})
    parent["_children"].append({"__id__":nidx})
for nm,asset,fid in [("标题","ud_title_updown_v16","udTitleImgV16aQxJz0mN"),("标题-赠送","ud_title_give_v16","udTitleImgV16bQxJz0mN")]:
    i,n=child(nm)
    lbl=find_comp(n,"cc.Label"); lbl["_enabled"]=False
    setsize(n,214,48); setpos(n,2,370)
    add_sprite_child(i,n,"标题图",214,48,asset,fid)

# ---- 关闭圆钮 ----
i,n=child("关闭"); setsize(n,64,64); setpos(n,308.5,375); setsprite(n,"ud_close_v16")
w=find_comp(n,"cc.Widget")
if w: w["_enabled"]=False

# ---- 饰线-上 隐藏（底板已烘焙标题红线/菱形） ----
i,n=child("饰线-上"); n["_active"]=False
# ---- 饰线-中 改新分隔线 ----
i,n=child("饰线-中"); setsize(n,632,3); setpos(n,3,202); setsprite(n,"ud_divider_v16")

# ---- 操作玩家 / 玩家名 ----
i,n=child("目标标题"); setsize(n,220,26); setpos(n,-293,285)
setlabel(find_comp(n,"cc.Label"),20,26,(224,219,214),0)
i,n=child("目标"); setsize(n,300,42); setpos(n,-293,238.5)
setlabel(find_comp(n,"cc.Label"),34,42,(248,244,238),0)
add_outline(i,n,(248,244,238),1)

# ---- 数额 / 交易密码 标题（竖条+文字） ----
def style_title_block(parent_name,bar_y,text_center_y,bar_h=34):
    pi,p=child(parent_name)
    setpos(p,-312,bar_y)
    for c in p["_children"]:
        ci=c["__id__"]; cn=byid[ci]
        if cn.get("_name")=="竖条":
            setsize(cn,7,bar_h); setpos(cn,0,0); setsprite(cn,"ud_bar_v16")
        elif cn.get("_name")=="文字":
            setsize(cn,180,36); setpos(cn,19.5,text_center_y-bar_y)
            setlabel(find_comp(cn,"cc.Label"),29,35,(244,238,230),0)
            add_outline(ci,cn,(244,238,230),0.8)
style_title_block("金额标题",149.5,148.5)
style_title_block("密码标题",70,69.5)

# ---- 输入框 ----
def style_input(name,pos,placeholder,is_pwd=False):
    i,n=child(name)
    setsize(n,453,62); setpos(n,*pos)
    for c in n["_children"]:
        ci=c["__id__"]; cn=byid[ci]; nm=cn.get("_name")
        if nm=="BACKGROUND_SPRITE":
            setsize(cn,453,62); setpos(cn,0,0); setsprite(cn,"ud_input_v16",True)
        elif nm in ("TEXT_LABEL","PLACEHOLDER_LABEL"):
            setsize(cn,400,34); setpos(cn,-204,0)
            wid=find_comp(cn,"cc.Widget")
            if wid:
                wid["_enabled"]=True
                wid["_alignFlags"]=45 if False else wid.get("_alignFlags",45)
                wid["_left"]=22; wid["_right"]=22; wid["_top"]=4; wid["_bottom"]=4
                wid["_isAbsLeft"]=True; wid["_isAbsRight"]=True; wid["_isAbsTop"]=True; wid["_isAbsBottom"]=True
            lbl=find_comp(cn,"cc.Label")
            if nm=="TEXT_LABEL":
                setlabel(lbl,28,36,(248,242,232),0,overflow=0)
            else:
                lbl["_string"]=placeholder; lbl["_N$string"]=placeholder
                setlabel(lbl,28,36,(206,200,194),0,overflow=0)
    eb=find_comp(n,"cc.EditBox")
    if eb:
        for k in ("_N$fontSize","fontSize","_N$placeholderFontSize","placeholderFontSize"):
            eb[k]=28
        for k in ("_N$fontColor","fontColor"): eb[k]=color(246,238,226)
        for k in ("_N$placeholderFontColor","placeholderFontColor"): eb[k]=color(214,208,202)
    return i,n
style_input("金额",(91.5,148),"请输入金币数量")
pw_i,pw_n=style_input("密码",(91.5,68),"请输入交易密码",True)
# 密码框右侧眼睛图标（新建子节点）
if not any(byid[c["__id__"]].get("_name")=="眼睛" for c in pw_n["_children"]):
    pidx=len(d); d.append({"__type__":"cc.PrefabInfo","root":{"__id__":1},"asset":{"__uuid__":ASSET_UUID},"fileId":"udEyeV16kQxJz0mNpL3aB","sync":False})
    nidx=len(d)
    d.append({"__type__":"cc.Node","_name":"眼睛","_objFlags":0,"_parent":{"__id__":pw_i},"_children":[],"_active":True,
              "_components":[],"_prefab":{"__id__":pidx},"_opacity":255,"_color":color(255,255,255),
              "_contentSize":{"__type__":"cc.Size","width":48,"height":32},
              "_anchorPoint":{"__type__":"cc.Vec2","x":0.5,"y":0.5},
              "_trs":{"__type__":"TypedArray","ctor":"Float64Array","array":[200.5,0,0,0,0,0,1,1,1,1]},
              "_eulerAngles":{"__type__":"cc.Vec3","x":0,"y":0,"z":0},"_skewX":0,"_skewY":0,"_is3DNode":False,"_groupIndex":0,"groupIndex":0,"_id":""})
    sidx=len(d)
    d.append({"__type__":"cc.Sprite","_name":"","_objFlags":0,"_enabled":True,
              "_materials":[{"__uuid__":"eca5d2f2-8ef6-41c2-bbe6-f9c79d09c432"}],
              "_srcBlendFactor":770,"_dstBlendFactor":771,
              "_spriteFrame":{"__uuid__":IDS["ud_eye_v16"]["sf"]},"_type":0,"_sizeMode":0,
              "_fillType":0,"_fillCenter":{"__type__":"cc.Vec2","x":0,"y":0},"_fillStart":0,"_fillRange":0,
              "_isTrimmedMode":False,"_atlas":None,"_id":"","node":{"__id__":nidx}})
    d[nidx]["_components"].append({"__id__":sidx})
    pw_n["_children"].append({"__id__":nidx})

# ---- 提示 ----
i,n=child("提示"); setsize(n,560,28); setpos(n,0,-8)
setlabel(find_comp(n,"cc.Label"),23,29,(232,227,222),1,overflow=0)
add_outline(i,n,(232,227,222),0.6)

# ---- 快捷金额按钮 ----
xs=[-210.5,2.5,216.0]; ys=[-74.5,-147.5,-222.5]
vals=[100,200,500,1000,2000,5000,10000,20000,50000]
for k,v in enumerate(vals):
    nm="金额_%d"%v
    i,n=child(nm)
    setsize(n,194,58); setpos(n,xs[k%3],ys[k//3])
    setsprite(n,"ud_amt_btn_v16",True)
    for c in n["_children"]:
        ci=c["__id__"]; cn=byid[ci]
        if cn.get("_name")=="文字":
            setsize(cn,180,50); setpos(cn,0,0)
            setlabel(find_comp(cn,"cc.Label"),29,35,(255,224,154),1,overflow=0)
            add_outline(ci,cn,(255,214,136),1)

# ---- 底部按钮 ----
def style_btn(nm,pos,w,h,asset,text_fs,text_col,outline=None,txt_size=(160,50)):
    i,n=child(nm)
    setsize(n,w,h); setpos(n,*pos)
    setsprite(n,asset,True)
    for c in n["_children"]:
        ci=c["__id__"]; cn=byid[ci]
        if cn.get("_name")=="文字":
            cn["_active"]=True; setsize(cn,*txt_size); setpos(cn,0,0)
            setlabel(find_comp(cn,"cc.Label"),text_fs,text_fs+6,text_col,1,overflow=0)
            if outline: add_outline(ci,cn,outline,1)
    return i,n
style_btn("上分",(-163.5,-331),316,80,"ud_btn_gold_v16",34,(40,24,8),outline=(40,24,8))
style_btn("下分",(169,-331),310,80,"ud_btn_dark_v16",34,(250,247,242),outline=(250,247,242))
style_btn("确认赠送",(0,-331),316,80,"ud_btn_gold_v16",32,(40,24,8),outline=(40,24,8),txt_size=(190,50))

json.dump(d,open(PREFAB,"w",encoding="utf-8"),ensure_ascii=False,indent=2)
print("patched panelClubGoldPad objects",len(d))
