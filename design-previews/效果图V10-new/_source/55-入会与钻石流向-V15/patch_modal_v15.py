# -*- coding: utf-8 -*-
import json, os, copy, uuid, sys
from PIL import Image
ROOT="/Volumes/SSD/qing"; SRC=os.path.join(ROOT,"design-previews/效果图V10-new/_source/55-入会与钻石流向-V15")
IDS=json.load(open(os.path.join(SRC,"clubstone_ids_v15.json"),encoding="utf-8"))["ids"]
def sf(n): return {"__uuid__":IDS[n]["sf"]}
def comps(d,node,t): return [d[c["__id__"]] for c in d[node].get("_components",[]) or [] if d[c["__id__"]].get("__type__")==t]
def setsize(d,i,w,h):
    d[i]["_contentSize"]={"__type__":"cc.Size","width":w,"height":h}
def setpos(d,i,x,y):
    a=d[i]["_trs"]["array"]; a[0]=x; a[1]=y
def setsprite(d,i,name,typ=1,enabled=True):
    sp=comps(d,i,"cc.Sprite")[0]; sp["_spriteFrame"]=sf(name); sp["_type"]=typ; sp["_sizeMode"]=0; sp["_enabled"]=enabled; sp["_isTrimmedMode"]=False
def setlabel(d,i,fs,color,ha=1,line=None):
    lb=comps(d,i,"cc.Label")[0]; lb["_enabled"]=True; lb["_fontSize"]=fs; lb["_lineHeight"]=line or fs+6
    lb["_N$horizontalAlign"]=ha; lb["_N$verticalAlign"]=1; lb["_N$overflow"]=2
    lb["_color"]={"__type__":"cc.Color","r":color[0],"g":color[1],"b":color[2],"a":255}
    for ol in comps(d,i,"cc.LabelOutline"): ol["_enabled"]=False

f=os.path.join(ROOT,"assets/resources/UI/panelMain.prefab")
d=json.load(open(f,encoding="utf-8"))
# locate dialog
dlg=next(i for i,o in enumerate(d) if o.get("__type__")=="cc.Node" and o.get("_name")=="俱乐部申请弹窗")
def child(node,name):
    r=[c["__id__"] for c in d[node].get("_children",[]) or [] if d[c["__id__"]].get("_name")==name]
    assert r, (d[node].get("_name"),name); return r[0]
panel=child(dlg,"面板")
# panel
setsprite(d,panel,"club_panel_v15",typ=1); setsize(d,panel,702,906); setpos(d,panel,0,20)
# 标题底
head=child(panel,"标题底"); setsprite(d,head,"club_head_v15",typ=0); setsize(d,head,702,76); setpos(d,head,0,416)
# title children
for t,asset,w,h,act in [("入会申请","club_title_join_v15",183,69,True),("入盟申请","club_title_union_v15",181,51.5,False),("盟友管理","club_title_allies_v15",181,52,False)]:
    n=child(head,"标题图-"+t); setsprite(d,n,asset,typ=0); setsize(d,n,w,h); setpos(d,n,0,4); d[n]["_active"]=act
for nm in ("标题","联盟徽记"):
    n=child(head,nm); d[n]["_active"]=False
    for lb in comps(d,n,"cc.Label"): lb["_enabled"]=False
# close
cl=child(panel,"管理关闭"); setsprite(d,cl,"club_close_v15",typ=0); setsize(d,cl,56,56); setpos(d,cl,300,413)
# club info
info=child(panel,"俱乐部信息"); setsize(d,info,566,40); setpos(d,info,0,330); setlabel(d,info,28,(248,240,230),1,34)
# back button
btn=child(panel,"管理返回成员"); setsprite(d,btn,"club_btn_pill_v15",typ=1); setsize(d,btn,204,62); setpos(d,btn,-208,270)
lab=child(btn,"文字"); setsize(d,lab,204,62); setpos(d,lab,0,0); setlabel(d,lab,29,(255,226,166),1,35)
art=child(btn,"美术字"); d[art]["_active"]=False
# stats
st=child(panel,"统计"); setsize(d,st,200,40); setpos(d,st,250,270); setlabel(d,st,28,(250,224,170),1,34)
# list: add sprite bg
ls=child(panel,"列表"); setsize(d,ls,678,498); setpos(d,ls,0,-22)
has_sprite=any(d[c["__id__"]].get("__type__")=="cc.Sprite" for c in d[ls].get("_components",[]) or [])
if not has_sprite:
    tpl=copy.deepcopy(comps(d,head,"cc.Sprite")[0])
    newidx=len(d); tpl["node"]={"__id__":ls}; tpl["_spriteFrame"]=sf("club_list_bg_v15"); tpl["_type"]=1; tpl["_sizeMode"]=0; tpl["_enabled"]=True; tpl["_isTrimmedMode"]=False
    d.append(tpl); d[ls].setdefault("_components",[]).append({"__id__":newidx})
else:
    sp=comps(d,ls,"cc.Sprite")[0]; sp["_spriteFrame"]=sf("club_list_bg_v15"); sp["_type"]=1; sp["_enabled"]=True
view=child(ls,"view"); setsize(d,view,678,498); setpos(d,view,0,0)
ct=child(view,"content"); setsize(d,ct,678,498); setpos(d,ct,0,249)
# empty text
emp=child(panel,"空状态"); setsize(d,emp,560,50); setpos(d,emp,0,-24); setlabel(d,emp,28,(241,214,158),1,34)
# pager prev/next/page/refresh
for nm,x in [("管理上一页",-218),("管理下一页",218)]:
    b=child(panel,nm); setsprite(d,b,"club_btn_pill_v15",typ=1); setsize(d,b,168,56); setpos(d,b,x,-320)
    l=child(b,"文字"); setsize(d,l,168,56); setpos(d,l,0,0); setlabel(d,l,28,(255,228,170),1,34)
    a=child(b,"美术字"); d[a]["_active"]=False
pn=child(panel,"页码"); setsize(d,pn,140,50); setpos(d,pn,0,-320); setlabel(d,pn,26,(242,218,168),1,32)
rf=child(panel,"管理刷新"); setsprite(d,rf,"club_btn_pill_v15",typ=1); setsize(d,rf,216,58); setpos(d,rf,0,-391)
l=child(rf,"文字"); setsize(d,l,216,58); setpos(d,l,0,0); setlabel(d,l,29,(255,226,166),1,35)
a=child(rf,"美术字"); d[a]["_active"]=False
# row template: swap row bg to v15 row plate? keep height; use new dark row style for consistency
rt=child(ct,"行模板"); setsprite(d,rt,"sw_row_v15",typ=1); setsize(d,rt,630,164)
# row buttons use new pill sprite
for nm in ("管理拒绝","管理同意"):
    b=child(rt,nm); setsprite(d,b,"club_btn_pill_v15",typ=1)
json.dump(d,open(f,"w",encoding="utf-8"),ensure_ascii=False,indent=2)
print("patched panelMain modal; objs",len(d))
