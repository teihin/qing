# -*- coding: utf-8 -*-
"""在 V16 修复版 panelClubGoldPad.prefab 上补充 V17 赠送金币形态节点（保留 updown 形态）。可重跑：基于 base 备份恢复后重建。"""
import json, os, shutil
ROOT="/Volumes/SSD/qing"
SRC=os.path.join(ROOT,"design-previews/效果图V10-new/_source/57-赠送金币-V17")
PREF=os.path.join(ROOT,"assets/resources/UI/panelClubGoldPad.prefab")
BASE=os.path.join(SRC,"panelClubGoldPad.v17base.prefab")
if not os.path.exists(BASE):
    shutil.copy2(PREF,BASE)
d=json.load(open(BASE,encoding="utf-8"))
ids=json.load(open(os.path.join(SRC,"give_ids_v17.json"),encoding="utf-8"))["ids"]
BK=11
FONT={"__uuid__":"fd7307b2-666e-4c26-963d-59f787cad6fb"}
BASE_MAT=[{"__uuid__":"eca5d2f2-8ef6-41c2-bbe6-f9c79d09c432"}]
def sf_uuid(name): return ids[name]["sf"]

def add_node(name,pos,size,anchor=(0.5,0.5),color=(255,255,255),active=True):
    # prefab info first, then node appended (ids resolved at end)
    pi_idx=len(d)
    d.append({"__type__":"cc.PrefabInfo","root":{"__id__":1},"asset":{"__uuid__":"f9f2b5d6-0f7a-4d47-b4c1-7b3f2d9a6e80"},
                "fileId":"giveV17_%04d_%s"%(len(d),name),"sync":False})
    n_idx=len(d)
    node={"__type__":"cc.Node","_name":name,"_objFlags":0,"_parent":{"__id__":BK},"_children":[],"_active":active,
          "_components":[],"_prefab":{"__id__":pi_idx},"_opacity":255,
          "_color":{"__type__":"cc.Color","r":color[0],"g":color[1],"b":color[2],"a":255},
          "_contentSize":{"__type__":"cc.Size","width":size[0],"height":size[1]},
          "_anchorPoint":{"__type__":"cc.Vec2","x":anchor[0],"y":anchor[1]},
          "_trs":{"__type__":"TypedArray","ctor":"Float64Array","array":[pos[0],pos[1],0,0,0,0,1,1,1,1]},
          "_eulerAngles":{"__type__":"cc.Vec3","x":0,"y":0,"z":0},"_skewX":0,"_skewY":0,"_is3DNode":False,"_groupIndex":0,"groupIndex":0,"_id":""}
    d.append(node)
    d[BK]["_children"].append({"__id__":n_idx})
    return n_idx

def add_sprite(node_idx,asset,stype=0):
    c_idx=len(d)
    d.append({"__type__":"cc.Sprite","_name":"","_objFlags":0,"_enabled":True,"_materials":BASE_MAT,
              "_srcBlendFactor":770,"_dstBlendFactor":771,"_spriteFrame":{"__uuid__":sf_uuid(asset)},
              "_type":stype,"_sizeMode":0,"_fillType":0,"_fillCenter":{"__type__":"cc.Vec2","x":0,"y":0},
              "_fillStart":0,"_fillRange":0,"_isTrimmedMode":False,"_atlas":None,"_id":"","node":{"__id__":node_idx}})
    d[node_idx]["_components"].append({"__id__":c_idx})
    return c_idx

def add_label(node_idx,text,fs,lh,color,style=0):
    c_idx=len(d)
    d.append({"__type__":"cc.Label","_name":"","_objFlags":0,"_enabled":True,"_materials":BASE_MAT,
              "_srcBlendFactor":770,"_dstBlendFactor":771,
              "_string":text,"_N$string":text,"_fontSize":fs,"_lineHeight":lh,"_enableWrapText":False,
              "_N$file":FONT,"_isSystemFontUsed":False,"_spacingX":0,"_batchAsBitmap":False,
              "_styleFlags":style,"_underlineHeight":0,"_N$horizontalAlign":0,"_N$verticalAlign":1,
              "_N$fontFamily":"Arial","_N$overflow":0,"_N$cacheMode":0,"_id":"","node":{"__id__":node_idx},
              "_color":{"__type__":"cc.Color","r":color[0],"g":color[1],"b":color[2],"a":255}})
    d[node_idx]["_components"].append({"__id__":c_idx})
    return c_idx

def set_node(i,pos=None,size=None,active=None,color=None,anchor=None):
    o=d[i]
    if pos is not None: o["_trs"]["array"][0]=pos[0]; o["_trs"]["array"][1]=pos[1]
    if size is not None: o["_contentSize"]["width"]=size[0]; o["_contentSize"]["height"]=size[1]
    if active is not None: o["_active"]=active
    if color is not None: o["_color"]={"__type__":"cc.Color","r":color[0],"g":color[1],"b":color[2],"a":255}
    if anchor is not None: o["_anchorPoint"]={"__type__":"cc.Vec2","x":anchor[0],"y":anchor[1]}

# 1) 已有赠送标题/确认按钮改为 V17 造型（这两者在 updown 形态均隐藏，不影响 V16 上下分）
set_node(18,pos=(4,328),size=(198,64))
set_node(178,size=(198,64)); d[179]["_spriteFrame"]={"__uuid__":sf_uuid("ud_title_give_v17")}
set_node(162,pos=(0,-269.5),size=(630,89))
d[164]["_spriteFrame"]={"__uuid__":sf_uuid("ud_btn_gold_give_v17")}; d[164]["_type"]=0; d[164]["_sizeMode"]=0
set_node(166,size=(260,54),color=(36,18,6))
for li in (173,):
    d[li]["_string"]="确定赠送"; d[li]["_N$string"]="确定赠送"; d[li]["_fontSize"]=38; d[li]["_lineHeight"]=44
    d[li]["_color"]={"__type__":"cc.Color","r":36,"g":18,"b":6,"a":255}
d[198]["_color"]={"__type__":"cc.Color","r":36,"g":18,"b":6,"a":255}

# 2) V17 赠送专用模板与节点（初始均不激活，由脚本 ApplyMode 切换）
i=add_node("底板-赠送",(0,0),(750,866),active=False); add_sprite(i,"ud_panel_give_v17",0)
i=add_node("模板-关闭赠送",(0,0),(72,72),active=False); add_sprite(i,"ud_close_give_v17",0)
i=add_node("模板-输入框赠送",(0,0),(452,68),active=False); add_sprite(i,"ud_input_give_v17",1)
i=add_node("模板-饰线赠送",(0,0),(632,3),active=False); add_sprite(i,"ud_divider_give_v17",0)
i=add_node("头像",(-210,104.5),(180,180),active=False); add_sprite(i,"ud_avatar_give_v17",0)
i=add_node("赠送对象",(-285,228.5),(240,34),anchor=(0,0.5),color=(250,247,242),active=False); add_label(i,"赠送对象",28,34,(250,247,242),1)
i=add_node("目标ID标题",(-84,90),(90,31),anchor=(0,0.5),color=(244,204,118),active=False); add_label(i,"ID：",27,31,(252,208,112),1)
i=add_node("目标ID",(-19,90),(260,31),anchor=(0,0.5),color=(176,168,160),active=False); add_label(i,"974573",27,31,(176,168,160),0)

json.dump(d,open(PREF,"w",encoding="utf-8"),ensure_ascii=False,indent=2)
print("prefab objects",len(d))
