# -*- coding: utf-8 -*-
"""读取 panelClubGoldPad.prefab 并按 panelClubGoldPad.ts 的 give 模式切换规则近似渲染 750x1624 预览。"""
import os, json, copy
from PIL import Image, ImageDraw, ImageFont
ROOT="/Volumes/SSD/qing"
SRC=os.path.join(ROOT,"design-previews/效果图V10-new/_source/57-赠送金币-V17")
PREV=os.path.join(ROOT,"design-previews/效果图V10-new/57-赠送金币-V17")
A16=os.path.join(ROOT,"assets/V10/56-玩家上下分-V16")
A17=os.path.join(ROOT,"assets/V10/57-赠送金币-V17")
FONT=os.path.join(ROOT,"assets/font/PingFF.ttf")
I16=json.load(open(os.path.join(ROOT,"design-previews/效果图V10-new/_source/56-玩家上下分-V16/updown_ids_v16.json"),encoding="utf-8"))["ids"]
I17=json.load(open(os.path.join(SRC,"give_ids_v17.json"),encoding="utf-8"))["ids"]
SF2NAME={}; ASSETDIR={}
for k,v in I16.items(): SF2NAME[v["sf"]]=k; ASSETDIR[k]=A16
for k,v in I17.items(): SF2NAME[v["sf"]]=k; ASSETDIR[k]=A17
IDS={**I16,**I17}
d=json.load(open(os.path.join(ROOT,"assets/resources/UI/panelClubGoldPad.prefab"),encoding="utf-8"))
d=copy.deepcopy(d)
def R(x): return d[x["__id__"]] if isinstance(x,dict) and "__id__" in x else None
# ---------- 按脚本 ApplyMode(give=true) 覆盖 prefab 状态 ----------
def find(path):
    if path=="bk": return 11
    cur=11
    for part in path.split("/"):
        nxt=None
        for ch in d[cur].get("_children",[]):
            if d[ch["__id__"]].get("_name")==part: nxt=ch["__id__"]; break
        if nxt is None: return None
        cur=nxt
    return cur
def comp(i,t):
    for c in d[i].get("_components",[]):
        cc=d[c["__id__"]]
        if cc.get("__type__")==t: return cc
    return None
def setn(i,pos=None,size=None,active=None,color=None,anchor=None):
    n=d[i]
    if pos is not None: n["_trs"]["array"][0]=pos[0]; n["_trs"]["array"][1]=pos[1]
    if size is not None: n["_contentSize"]["width"]=size[0]; n["_contentSize"]["height"]=size[1]
    if active is not None: n["_active"]=active
    if color is not None:
        n["_color"]={"__type__":"cc.Color","r":color[0],"g":color[1],"b":color[2],"a":255}
        l=comp(i,"cc.Label")
        if l: l["_color"]=dict(n["_color"],__type__="cc.Color")
    if anchor is not None: n["_anchorPoint"]={"__type__":"cc.Vec2","x":anchor[0],"y":anchor[1]}
def setlbl(i,text=None,fs=None,lh=None,color=None):
    l=comp(i,"cc.Label")
    if l:
        if text is not None: l["_string"]=text; l["_N$string"]=text
        if fs is not None: l["_fontSize"]=fs
        if lh is not None: l["_lineHeight"]=lh
    if color is not None: setn(i,color=color)
def setsf(i,name):
    s=comp(i,"cc.Sprite")
    if s: s["_spriteFrame"]={"__uuid__":I17[name]["sf"]}
USER="欲望失宠"; UID="974573"
bk=find("bk")
setn(bk,pos=(0,0),size=(750,866))
comp(bk,"cc.Sprite")["_spriteFrame"]={"__uuid__":I17["ud_panel_give_v17"]["sf"]}
setn(find("标题"),active=False); setn(find("标题-赠送"),active=True)
setn(find("上分"),active=False); setn(find("下分"),active=False)
setn(find("确认赠送"),active=True); setn(find("提示"),active=False)
for ch in [d[c["__id__"]]["_name"] for c in d[bk]["_children"]]:
    if ch.startswith("金额_"): setn(find(ch),active=False)
for nm in ("头像","目标ID标题","目标ID","赠送对象"): setn(find(nm),active=True)
cl=find("关闭"); setsf(cl,"ud_close_give_v17"); setn(cl,pos=(311,323),size=(72,72))
tt=find("目标标题"); setn(tt,active=False)
tg=find("目标"); setn(tg,pos=(-85,139.5),size=(300,44)); setlbl(tg,USER,36,44,(250,247,242))
setlbl(find("目标ID标题"),"ID：",27,31,(252,208,112))
setlbl(find("目标ID"),UID,27,31,(176,168,160))
dv=find("饰线-中"); setn(dv,pos=(1,35),size=(632,3)); setsf(dv,"ud_divider_give_v17")
at=find("金额标题"); setn(at,pos=(-308,-49.5))
att=find("金额标题/文字"); setn(att,pos=(23,-2.5)); setlbl(att,"赠送金额",29,35,(244,238,230))
pt=find("密码标题"); setn(pt,pos=(-308,-145.5))
ptt=find("密码标题/文字"); setn(ptt,pos=(23,-2)); setlbl(ptt,"交易密码",29,35,(244,238,230))
am=find("金额"); setn(am,pos=(89,-51.5),size=(452,68))
abg=find("金额/BACKGROUND_SPRITE"); setn(abg,size=(452,68)); comp(abg,"cc.Sprite")["_spriteFrame"]={"__uuid__":I17["ud_input_give_v17"]["sf"]}
setlbl(find("金额/PLACEHOLDER_LABEL"),"请输入整数",28,36,(192,186,180))
setlbl(find("金额/TEXT_LABEL"),"",28,36,(250,245,238))
for pth in ("金额/TEXT_LABEL","金额/PLACEHOLDER_LABEL"):
    w=comp(find(pth),"cc.Widget"); w["_left"]=29; w["_right"]=29
eb=comp(am,"cc.EditBox"); eb["fontSize"]=28; eb["_N$fontSize"]=28; eb["placeholderFontSize"]=28; eb["_N$placeholderFontSize"]=28
pw=find("密码"); setn(pw,pos=(89,-142.5),size=(452,68))
pbg=find("密码/BACKGROUND_SPRITE"); setn(pbg,size=(452,68)); comp(pbg,"cc.Sprite")["_spriteFrame"]={"__uuid__":I17["ud_input_give_v17"]["sf"]}
setlbl(find("密码/PLACEHOLDER_LABEL"),"请输入交易密码",28,36,(192,186,180))
setlbl(find("密码/TEXT_LABEL"),"",28,36,(250,245,238))
for pth in ("密码/TEXT_LABEL","密码/PLACEHOLDER_LABEL"):
    w=comp(find(pth),"cc.Widget"); w["_left"]=29; w["_right"]=29
eb2=comp(pw,"cc.EditBox"); eb2["fontSize"]=28; eb2["_N$fontSize"]=28; eb2["placeholderFontSize"]=28; eb2["_N$placeholderFontSize"]=28
eye=find("密码/眼睛"); setn(eye,pos=(192,0),size=(52,36))

# ---------- 渲染 ----------
_cache={}
def asset(name):
    if name not in _cache: _cache[name]=Image.open(os.path.join(ASSETDIR[name],name+".png")).convert("RGBA")
    return _cache[name]
def draw9(dst,im,x,y,w,h,b):
    t,bo,l,r=b
    if sum(b)==0 or (w<=l+r or h<=t+bo):
        dst.alpha_composite(im.resize((max(1,int(round(w))),max(1,int(round(h)))),Image.LANCZOS),(int(round(x)),int(round(y)))); return
    iw,ih=im.size
    xs=[(0,l,0,l),(l,iw-r,l,w-r),(iw-r,iw,w-r,w)]
    ys=[(0,t,0,t),(t,ih-bo,t,h-bo),(ih-bo,ih,h-bo,h)]
    for sy0,sy1,dy0,dy1 in ys:
        for sx0,sx1,dx0,dx1 in xs:
            if sx1<=sx0 or sy1<=sy0 or dx1<=dx0 or dy1<=dy0: continue
            piece=im.crop((sx0,sy0,sx1,sy1)).resize((max(1,int(round(dx1-dx0))),max(1,int(round(dy1-dy0)))),Image.LANCZOS)
            dst.alpha_composite(piece,(int(round(x+dx0)),int(round(y+dy0))))
def render():
    W,H=750,1624
    canvas=Image.new("RGBA",(W,H),(0,0,0,255))
    def walk(ni,px,py,box=None):
        n=d[ni]
        ax=n.get("_anchorPoint",{}).get("x",0.5); ay=n.get("_anchorPoint",{}).get("y",0.5)
        w=n["_contentSize"]["width"]; h=n["_contentSize"]["height"]
        trs=n.get("_trs",{}).get("array",[0,0,0,0,0,0,1,1,1,1])
        if ni==1: cx,cy,w,h=375,812,750,1624
        else: cx=px+trs[0]; cy=py-trs[1]
        if box is not None:
            pl,pt,pw_,ph=box
            for c in n.get("_components",[]):
                cc=R(c)
                if cc and cc.get("__type__")=="cc.Widget" and cc.get("_enabled"):
                    f=cc.get("_alignFlags",0)
                    if (f&1) and (f&4):
                        L=cc.get("_left",0); Rr=cc.get("_right",0); w=pw_-L-Rr; cx=pl+L+w*ax
                    elif (f&4): cx=pl+pw_-cc.get("_right",0)-w*(1-ax)
                    elif (f&1): cx=pl+cc.get("_left",0)+w*ax
                    if (f&8) and (f&2):
                        T=cc.get("_top",0); B=cc.get("_bottom",0); h=ph-T-B; cy=pt+T+h*(1-ay)
                    elif (f&2): cy=pt+ph-cc.get("_bottom",0)-h*ay
                    elif (f&8): cy=pt+cc.get("_top",0)+h*(1-ay)
        left=cx-w*ax; top=cy-h*(1-ay)
        if not n.get("_active",True): return
        for c in n.get("_components",[]):
            cc=R(c)
            if not cc or cc.get("_enabled") is False: continue
            t=cc.get("__type__")
            if t=="cc.Sprite":
                sf=cc.get("_spriteFrame") or {}
                nm=SF2NAME.get(sf.get("__uuid__"))
                if not nm: continue
                im=asset(nm); b=IDS[nm]["border"] if cc.get("_type")==1 else (0,0,0,0)
                draw9(canvas,im,left,top,w,h,b)
            elif t=="cc.Label":
                s=cc.get("_string","") or ""
                if not s: continue
                fs=cc.get("_fontSize",28)
                col=n.get("_color",{"r":255,"g":255,"b":255,"a":255})
                f=ImageFont.truetype(FONT,fs)
                ha=cc.get("_N$horizontalAlign",0); va=cc.get("_N$verticalAlign",1)
                tx=left if ha==0 else (left+w/2 if ha==1 else left+w)
                ty=top+h/2 if va==1 else (top if va==0 else top+h)
                anchor={0:"l",1:"m",2:"r"}[ha]+"m"
                tmp=Image.new("RGBA",(W,H),(0,0,0,0)); dr=ImageDraw.Draw(tmp)
                ol=None
                for c2 in n.get("_components",[]):
                    c3=R(c2)
                    if c3 and c3.get("__type__")=="cc.LabelOutline" and c3.get("_enabled"): ol=c3
                if ol:
                    oc=ol["_color"]; ow=int(round(ol.get("_width",1) or 1))
                    for dx,dy in [(-ow,0),(ow,0),(0,-ow),(0,ow),(-1,-1),(1,1)]:
                        dr.text((tx+dx,ty+dy),s,font=f,fill=(oc["r"],oc["g"],oc["b"],oc["a"]),anchor=anchor)
                dr.text((tx,ty),s,font=f,fill=(col.get("r",255),col.get("g",255),col.get("b",255),col.get("a",255)),anchor=anchor)
                canvas.alpha_composite(tmp)
        for ch in n.get("_children",[]):
            walk(ch["__id__"],cx,cy,(left,top,w,h))
    walk(1,0,0,None)
    return canvas.convert("RGB")
if __name__=="__main__":
    im=render()
    im.save(os.path.join(PREV,"preview_give_1624.png"))
    ref=Image.open(os.path.join(SRC,"ref_give.jpg")).convert("RGB").resize((750,1624),Image.LANCZOS)
    cmp=Image.new("RGB",(1510,1624),(0,0,0)); cmp.paste(ref,(0,0)); cmp.paste(im,(760,0))
    cmp.save(os.path.join(PREV,"07-对比-赠送金币-左参考右预览.png"))
    print("saved preview")
