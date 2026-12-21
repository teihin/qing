# -*- coding: utf-8 -*-
"""按 Prefab 实际节点渲染 750×1624 / 750×1334 预览（钻石流向 + 入会申请）。"""
import os, json
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT="/Volumes/SSD/qing"; SRC=os.path.join(ROOT,"design-previews/效果图V10-new/_source/55-入会与钻石流向-V15")
OUT=os.path.join(ROOT,"design-previews/效果图V10-new/55-入会与钻石流向-V15")
ASSET=os.path.join(ROOT,"assets/V10/55-入会与钻石流向-V15")
IDS=json.load(open(os.path.join(SRC,"clubstone_ids_v15.json"),encoding="utf-8"))["ids"]
BY_SF={v["sf"]:k for k,v in IDS.items()}
FONT=os.path.join(ROOT,"assets/font/PingFF.ttf")
TOP,CENTER,BOTTOM,LEFT,HCENTER,RIGHT=1,2,4,8,16,32

class Renderer:
    def __init__(self, prefab, W, H, samples=None, root=None, backdrop=None):
        self.d=json.load(open(prefab,encoding="utf-8")); self.W=W; self.H=H
        self.samples=samples or {}; self.cache={}
        if root is None:
            self.root=next(i for i,o in enumerate(self.d) if o.get("__type__")=="cc.Node" and i>0 and not o.get("_parent"))
        else: self.root=root
        self.canvas=backdrop.copy() if backdrop is not None else Image.new("RGBA",(W,H),(5,2,3,255))
    def asset(self,n):
        if n not in self.cache: self.cache[n]=Image.open(os.path.join(ASSET,n+".png")).convert("RGBA")
        return self.cache[n]
    def widget_layout(self,o,pw,ph):
        w=None
        for c in o.get("_components",[]) or []:
            co=self.d[c["__id__"]]
            if co.get("__type__")=="cc.Widget" and co.get("_enabled"): w=co; break
        wow=float(o["_contentSize"]["width"]); h0=float(o["_contentSize"]["height"])
        ox,oy=o["_trs"]["array"][0],o["_trs"]["array"][1]
        ax=o["_anchorPoint"]["x"]; ay=o["_anchorPoint"]["y"]
        if w:
            f=w.get("_alignFlags",0); L,R,T,B=w.get("_left",0),w.get("_right",0),w.get("_top",0),w.get("_bottom",0)
            if (f&LEFT) and (f&RIGHT): wow=pw-L-R; ox=-pw/2.0+L+wow*ax
            elif f&LEFT: ox=-pw/2.0+L+wow*ax
            elif f&RIGHT: ox=pw/2.0-R-wow*(1-ax)
            elif f&HCENTER: ox=w.get("_horizontalCenter",0)+(0.5-ax)*wow
            if (f&TOP) and (f&BOTTOM): h0=ph-T-B; oy=ph/2.0-T-h0*(1-ay)
            elif f&TOP: oy=ph/2.0-T-h0*(1-ay)
            elif f&BOTTOM: oy=-ph/2.0+B+h0*ay
            elif f&CENTER: oy=w.get("_verticalCenter",0)+(ay-0.5)*h0
        return ox,oy,wow,h0
    def draw(self,i,px,py,pw,ph,depth=0):
        o=self.d[i]
        if not o.get("_active",True): return
        ox,oy,nw,nh=self.widget_layout(o,pw,ph)
        cx=px+ox; cy=py-oy
        for c in o.get("_components",[]) or []:
            co=self.d[c["__id__"]]; t=co.get("__type__")
            if t=="cc.Sprite" and co.get("_enabled"):
                s=co.get("_spriteFrame")
                if isinstance(s,dict) and s.get("__uuid__") in BY_SF:
                    nm=BY_SF[s["__uuid__"]]; im=self.asset(nm)
                    x0=cx-nw*o["_anchorPoint"]["x"]; y0=cy-nh*(1-o["_anchorPoint"]["y"])
                    if co.get("_type")==1 and IDS[nm]["border"]!=[0,0,0,0]:
                        self.draw_slice(im,int(round(x0)),int(round(y0)),int(round(nw)),int(round(nh)),IDS[nm]["border"])
                    else:
                        r=im.resize((max(1,int(round(nw))),max(1,int(round(nh)))),Image.LANCZOS)
                        self.canvas.alpha_composite(r,(int(round(x0)),int(round(y0))))
            elif t=="cc.Label" and co.get("_enabled"):
                fs=int(round(co.get("_fontSize",24))); font=ImageFont.truetype(FONT,fs)
                txt=self.samples.get(o.get("_name"),co.get("_string",""))
                col=co.get("_color") or {"r":255,"g":255,"b":255,"a":255}
                if o.get("_name")=="count" and "_count_color" in self.samples:
                    cc_=self.samples["_count_color"]; col={"r":cc_[0],"g":cc_[1],"b":cc_[2],"a":255}
                x0=cx-nw*o["_anchorPoint"]["x"]; y0=cy-nh*(1-o["_anchorPoint"]["y"])
                dr=ImageDraw.Draw(self.canvas)
                ha=co.get("_N$horizontalAlign",1); bb=dr.textbbox((0,0),txt,font=font); tw=bb[2]-bb[0]; th=bb[3]-bb[1]
                if ha==1: tx=x0+(nw-tw)/2-bb[0]
                elif ha==2: tx=x0+nw-tw-bb[0]
                else: tx=x0-bb[0]
                va=co.get("_N$verticalAlign",1)
                ty=y0+(nh-th)/2-bb[1] if va==1 else (y0 if va==0 else y0+nh-th-bb[1])
                dr.text((tx,ty),txt,font=font,fill=(col["r"],col["g"],col["b"],col.get("a",255)))
        for c in o.get("_children",[]) or []: self.draw(c["__id__"],cx,cy,nw,nh,depth+1)
    def draw_slice(self,im,x,y,w,h,border):
        t,b,l,r=border; iw,ih=im.size; kx=w/float(iw); ky=h/float(ih)
        bl,br,bt,bb=int(round(l*kx)),int(round(r*kx)),int(round(t*ky)),int(round(b*ky))
        if bl+br>w: k=w/float(bl+br); bl=int(bl*k); br=w-bl
        if bt+bb>h: k=h/float(bt+bb); bt=int(bt*k); bb=h-bt
        xs=[(0,l,0,bl),(l,iw-r,bl,w-br),(iw-r,iw,w-br,w)]
        ys=[(0,t,0,bt),(t,ih-b,bt,h-bb),(ih-b,ih,h-bb,h)]
        for (sx0,sx1,dx0,dx1) in xs:
            for (sy0,sy1,dy0,dy1) in ys:
                if sx1<=sx0 or sy1<=sy0 or dx1<=dx0 or dy1<=dy0: continue
                part=im.crop((sx0,sy0,sx1,sy1)).resize((dx1-dx0,dy1-dy0),Image.LANCZOS)
                self.canvas.alpha_composite(part,(x+dx0,y+dy0))

def render_row(W,H,samples):
    r=Renderer(os.path.join(ROOT,"assets/resources/Prefabs/钻石流向对象.prefab"),W,H,samples=samples)
    r.draw(r.root,W/2.0,H/2.0,W,H)
    return r.canvas

def stone(H):
    ref=Image.open(os.path.join(SRC,"ref_stone.jpg")).convert("RGB")
    backdrop=None
    if H==1334:
        bg=Image.open(os.path.join(ASSET,"sw_bg_v15.png")).convert("RGBA").resize((750,1624))
        # 现场由 prefab root/背景 widget 铺满，用透明底即可
        backdrop=Image.new("RGBA",(750,H),(4,1,2,255))
    r=Renderer(os.path.join(ROOT,"assets/resources/UI/panelStoneWater.prefab"),750,H,
               samples={"页码":"1/1"}, backdrop=backdrop)
    r.draw(r.root,750/2.0,H/2.0,750,H)
    # 行（模拟 1 条，与效果图一致）
    row=render_row(710,82,{"time":"12/19 14:44","type":"提现","count":"-20","now":"617050",
                           "_count_color":(139,242,73)})
    # 手动重绘 count 颜色为绿色：直接对预览行复制覆盖过；改为在 Renderer 中用 samples 颜色
    x=(750-710)//2; y=305+8
    r.canvas.alpha_composite(row,(x,y))
    r.canvas.convert("RGB").save(os.path.join(OUT,"preview_stone_%d.png"%H))
    print("saved stone",H)

# 给 count 颜色支持
class RowRenderer(Renderer):
    pass
def render_row2(W,H,samples):
    r=Renderer(os.path.join(ROOT,"assets/resources/Prefabs/钻石流向对象.prefab"),W,H,samples=samples)
    # 临时在 draw 前改颜色：复用自定义循环略
    r.draw(r.root,W/2.0,H/2.0,W,H)
    return r.canvas

def join(H):
    # 背景：效果图整体高斯模糊，仅预览用，不代表游戏资产
    bg=Image.open(os.path.join(SRC,"ref_join.jpg")).convert("RGB").resize((750,H),Image.LANCZOS).filter(ImageFilter.GaussianBlur(14)).convert("RGBA")
    ov=Image.new("RGBA",(750,H),(4,2,3,150)); bg.alpha_composite(ov)
    r=Renderer(os.path.join(ROOT,"assets/resources/UI/panelMain.prefab"),750,H,
               samples={"俱乐部信息":"测试（邀请码:288897）","统计":"待审批 0 人","页码":"1 / 1","空状态":"暂无入会申请"},backdrop=bg)
    d=r.d; root=next(i for i,o in enumerate(d) if o.get("__type__")=="cc.Node" and o.get("_name")=="俱乐部申请弹窗")
    d[root]["_active"]=True
    r.draw(root,750/2.0,H/2.0,750,H)
    r.canvas.convert("RGB").save(os.path.join(OUT,"preview_join_%d.png"%H))
    print("saved join",H)

if __name__=="__main__":
    for H in (1624,1334):
        stone(H); join(H)
