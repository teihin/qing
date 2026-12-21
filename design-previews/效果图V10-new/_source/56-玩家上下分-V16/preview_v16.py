# -*- coding: utf-8 -*-
"""读取 patched panelClubGoldPad.prefab 近似渲染 750x1624 预览，与参考图并排对比。"""
import os, json
from PIL import Image, ImageDraw, ImageFont
ROOT="/Volumes/SSD/qing"
SRC=os.path.join(ROOT,"design-previews/效果图V10-new/_source/56-玩家上下分-V16")
PREV=os.path.join(ROOT,"design-previews/效果图V10-new/56-玩家上下分-V16")
ASSETS=os.path.join(ROOT,"assets/V10/56-玩家上下分-V16")
FONT=os.path.join(ROOT,"assets/font/PingFF.ttf")
IDS=json.load(open(os.path.join(SRC,"updown_ids_v16.json"),encoding="utf-8"))["ids"]
SF2NAME={v["sf"]:k for k,v in IDS.items()}
d=json.load(open(os.path.join(ROOT,"assets/resources/UI/panelClubGoldPad.prefab"),encoding="utf-8"))
def R(x): return d[x["__id__"]] if isinstance(x,dict) and "__id__" in x else None
_cache={}
def asset(name):
    if name not in _cache: _cache[name]=Image.open(os.path.join(ASSETS,name+".png")).convert("RGBA")
    return _cache[name]
def draw9(dst,im,x,y,w,h,b):
    t,bo,l,r=b
    if sum(b)==0 or (w<=l+r or h<=t+bo):
        dst.alpha_composite(im.resize((max(1,int(w)),max(1,int(h))),Image.LANCZOS),(int(round(x)),int(round(y)))); return
    iw,ih=im.size
    xs=[(0,l,0,l),(l,iw-r,l,w-r),(iw-r,iw,w-r,w)]
    ys=[(0,t,0,t),(t,ih-bo,t,h-bo),(ih-bo,ih,h-bo,h)]
    for sy0,sy1,dy0,dy1 in ys:
        for sx0,sx1,dx0,dx1 in xs:
            if sx1<=sx0 or sy1<=sy0 or dx1<=dx0 or dy1<=dy0: continue
            piece=im.crop((sx0,sy0,sx1,sy1)).resize((max(1,int(round(dx1-dx0))),max(1,int(round(dy1-dy0)))),Image.LANCZOS)
            dst.alpha_composite(piece,(int(round(x+dx0)),int(round(y+dy0))))
def render(scale=1):
    W,H=750,1624
    canvas=Image.new("RGBA",(W,H),(0,0,0,255))
    # root
    def walk(ni,px,py,box=None):
        n=d[ni]
        ax=n.get("_anchorPoint",{}).get("x",0.5); ay=n.get("_anchorPoint",{}).get("y",0.5)
        w=n["_contentSize"]["width"]; h=n["_contentSize"]["height"]
        trs=n.get("_trs",{}).get("array",[0,0,0,0,0,0,1,1,1,1])
        if ni==1:
            cx,cy,w,h=375,812,750,1624
        else:
            cx=px+trs[0]; cy=py-trs[1]
        # widget 相对父节点内容框
        if box is not None:
            pl,pt,pw,ph=box
            for c in n.get("_components",[]):
                cc=R(c)
                if cc and cc.get("__type__")=="cc.Widget" and cc.get("_enabled"):
                    f=cc.get("_alignFlags",0)
                    if (f&1) and (f&4):
                        L=cc.get("_left",0); Rr=cc.get("_right",0); w=pw-L-Rr; cx=pl+L+w*ax
                    elif (f&4): cx=pl+pw-cc.get("_right",0)-w*(1-ax)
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
                fs=cc.get("_fontSize",28); col=cc.get("_color",{"r":255,"g":255,"b":255,"a":255})
                f=ImageFont.truetype(FONT,fs)
                ha=cc.get("_N$horizontalAlign",0); va=cc.get("_N$verticalAlign",1)
                tx=left if ha==0 else (left+w/2 if ha==1 else left+w)
                ty=top+h/2 if va==1 else (top if va==0 else top+h)
                anchor={0:"l",1:"m",2:"r"}[ha]+"m"
                tmp=Image.new("RGBA",(W,H),(0,0,0,0))
                dr=ImageDraw.Draw(tmp)
                # 描边
                ol=None
                for c2 in n.get("_components",[]):
                    c3=R(c2)
                    if c3 and c3.get("__type__")=="cc.LabelOutline" and c3.get("_enabled"):
                        ol=c3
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
    im.save(os.path.join(PREV,"preview_updown_1624.png"))
    ref=Image.open(os.path.join(SRC,"ref_updown.jpg")).convert("RGB").resize((750,1624),Image.LANCZOS)
    cmp=Image.new("RGB",(1510,1624),(0,0,0)); cmp.paste(ref,(0,0)); cmp.paste(im,(760,0))
    cmp.save(os.path.join(PREV,"06-对比-玩家上下分-左参考右预览.png"))
    print("saved preview")
