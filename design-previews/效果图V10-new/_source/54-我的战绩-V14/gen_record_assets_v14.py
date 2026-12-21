# -*- coding: utf-8 -*-
"""我的战绩 V14 新美术切图：按效果图拆切/重绘，不整图当底图。"""
import os, json, uuid, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT="/Volumes/SSD/qing"
SRC=os.path.join(ROOT,"design-previews/效果图V10-new/_source/54-我的战绩-V14")
OUT=os.path.join(ROOT,"assets/V10/54-我的战绩-V14/record")
PREV=os.path.join(ROOT,"design-previews/效果图V10-new/54-我的战绩-V14")
os.makedirs(OUT,exist_ok=True); os.makedirs(PREV,exist_ok=True)
NS=uuid.UUID("6f1e8d1a-4a5b-4c7d-9e8f-20261220b001")
IDS={"ids":{}}

def det_uuid(name,kind): return str(uuid.uuid5(NS,"v10-record-v14/%s/%s"%(kind,name)))
def save_asset(name,img,border=(0,0,0,0)):
    t,b,l,r=border
    img.save(os.path.join(OUT,name+".png"))
    w,h=img.size
    info={"uuid":det_uuid(name,"tex"),"sf":det_uuid(name,"sf"),"w":w,"h":h,"border":[t,b,l,r]}
    IDS["ids"][name]=info
    meta={"ver":"2.3.7","uuid":info["uuid"],"importer":"texture","type":"sprite",
          "wrapMode":"clamp","filterMode":"bilinear","premultiplyAlpha":False,
          "genMipmaps":False,"packable":False,"width":w,"height":h,"platformSettings":{},
          "subMetas":{name:{"ver":"1.0.6","uuid":info["sf"],"importer":"sprite-frame",
              "rawTextureUuid":info["uuid"],"trimType":"none","trimThreshold":1,
              "rotated":False,"offsetX":0,"offsetY":0,"trimX":0,"trimY":0,
              "width":w,"height":h,"rawWidth":w,"rawHeight":h,
              "borderTop":t,"borderBottom":b,"borderLeft":l,"borderRight":r,"subMetas":{}}}}
    json.dump(meta,open(os.path.join(OUT,name+".png.meta"),"w",encoding="utf-8"),ensure_ascii=False,indent=2)

R=Image.open(os.path.join(SRC,"ref_record.jpg")).convert("RGB")

def sstep(a,b,x):
    t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
def round_depth(W,H,rect,r):
    yy,xx=np.mgrid[0:H,0:W].astype(np.float32)
    cx=(rect[0]+rect[2])/2.0; cy=(rect[1]+rect[3])/2.0
    hw=(rect[2]-rect[0])/2.0; hh=(rect[3]-rect[1])/2.0
    qx=np.abs(xx-cx)-(hw-r); qy=np.abs(yy-cy)-(hh-r)
    sdf=np.sqrt(np.maximum(qx,0)**2+np.maximum(qy,0)**2)+np.minimum(np.maximum(qx,qy),0)-r
    return -sdf,xx,yy
def over(bg_rgb,bg_a,fg_rgb,fg_a):
    a=fg_a+bg_a*(1-fg_a)
    rgb=(fg_rgb*fg_a[...,None]+bg_rgb*(bg_a*(1-fg_a))[...,None])/np.maximum(a[...,None],1e-5)
    return rgb,a
def to_rgba(rgb,a):
    return Image.fromarray(np.dstack([np.clip(rgb,0,255),np.clip(a*255,0,255)]).astype(np.uint8),"RGBA")
def vgrad(H,y_stops):
    """y_stops: list of (t, (r,g,b)) sorted, t in 0..1"""
    ts=np.array([s[0] for s in y_stops],np.float32)
    cols=np.array([s[1] for s in y_stops],np.float32)
    t=np.linspace(0,1,H,dtype=np.float32)
    out=np.zeros((H,3),np.float32)
    for c in range(3): out[:,c]=np.interp(t,ts,cols[:,c])
    return out

# ---------------- 01 full page background (750x1624)
W,H=750,1624
yy,xx=np.mgrid[0:H,0:W].astype(np.float32)
rgb=np.zeros((H,W,3),np.float32)
# 很暗的底：底部/右下的暗红氛围光
for cx,cy,rad,col,amp in [(620,1500,520,(46,3,7),1.0),(120,1380,460,(30,2,5),0.9),(375,20,420,(22,2,4),0.85),(730,300,300,(18,2,4),0.7)]:
    d=np.sqrt((xx-cx)**2+(yy-cy)**2)
    g=np.exp(-(d/rad)**2)*amp
    rgb+=g[...,None]*np.array(col,np.float32)
# 细小噪点压暗
bg=Image.fromarray(np.clip(rgb,0,255).astype(np.uint8),"RGB")
save_asset("bg_record_v14",bg)

# ---------------- 02 topbar (crop reference header, baked title + back arrow)
W,H=750,114
top=R.crop((0,0,851,129)).resize((W,H),Image.LANCZOS)
save_asset("topbar_record_v14",top)

# ---------------- 03 main card panel 9-slice (1420x2894 raw = 710x1447 design)
W,H=1420,2894
depth,xx,yy=round_depth(W,H,(4,4,W-4,H-4),44)
alpha=sstep(0,1.6,depth)
t=yy/H
rgb=np.zeros((H,W,3),np.float32)
for c in range(3):
    rgb[:,:,c]=np.where(t<0.35,11+(6-11)*(t/0.35),np.where(t<0.75,6+(4-6)*((t-0.35)/0.4),4+(10-4)*((t-0.75)/0.25)))
# 底部左侧与内部暗红光
g1=np.exp(-(((xx-80)/500)**2+((yy-(H-120))/480)**2))*0.55
rgb+=g1[...,None]*np.array([85.,6.,12.])
g2=np.exp(-(((xx-W+110)/420)**2+((yy-(H-180))/360)**2))*0.35
rgb+=g2[...,None]*np.array([90.,5.,12.])
g3=np.exp(-(((xx-W*0.55)/500)**2+((yy-160)/260)**2))*0.28
rgb+=g3[...,None]*np.array([34.,18.,14.])
# 内暗角
rgb*= (1-0.25*(1-sstep(0,16,depth)))[...,None]
# 描边：顶部/左侧暖灰粉，底部/右侧红霓虹
rim=1-sstep(1.8,4.2,depth)
w_top=1-sstep(0,200,yy); w_left=1-sstep(0,180,xx)
w_bot=sstep(H-160,H,yy); w_right=sstep(W-140,W,xx)
red_w=np.clip(np.maximum(w_bot*0.85,w_right*0.75)+ (w_top+w_left)*0.12,0,1)
silver=np.array([150.,120.,118.]); red=np.array([255.,66.,82.])
k=np.clip(0.55+0.55*np.maximum(w_bot,w_right),0.45,1.05)
rim_rgb=np.zeros((H,W,3),np.float32)
for c in range(3): rim_rgb[:,:,c]=(silver[c]*(1-red_w)+red[c]*red_w)*k
rgb=np.clip(rgb*(1-rim[...,None])+rim_rgb*rim[...,None],0,255)
ga=np.exp(-np.maximum(-depth,0)/7.0)*0.30*np.clip(np.maximum(w_bot,w_right),0,1)*(1-alpha)
grgb=np.zeros((H,W,3),np.float32); grgb[:]=[200.,18.,36.]
orgb,oa=over(np.zeros((H,W,3),np.float32),np.zeros((H,W),np.float32),grgb,ga)
orgb,oa=over(orgb,oa,rgb,alpha)
save_asset("panel_record_v14",to_rgba(orgb,oa),border=(100,180,100,100))

# ---------------- 04 bottom-right neon sweep (design 330x200)
W,H=660,400
img=Image.new("RGBA",(W,H),(0,0,0,0))
def bez(p0,p1,p2,n=120):
    pts=[]
    for i in range(n+1):
        t=i/n
        pts.append(((1-t)**2*p0[0]+2*(1-t)*t*p1[0]+t*t*p2[0],(1-t)**2*p0[1]+2*(1-t)*t*p1[1]+t*t*p2[1]))
    return pts
p0,p1,p2=(40,392),(360,340),(660,66)
pts=bez(p0,p1,p2)
for width,blur,col,op in [(26,22,(210,18,38),150),(12,8,(240,38,56),200),(5,2,(250,92,102),190),(2,0,(255,160,160),110)]:
    layer=Image.new("RGBA",(W,H),(0,0,0,0)); d=ImageDraw.Draw(layer)
    d.line(pts,fill=col+(op,),width=width,joint="curve")
    if blur>0: layer=layer.filter(ImageFilter.GaussianBlur(blur))
    img=Image.alpha_composite(img,layer)
# 上方一条暗红细线
pts2=bez((150,360),(420,300),(660,150))
layer=Image.new("RGBA",(W,H),(0,0,0,0)); d=ImageDraw.Draw(layer); d.line(pts2,fill=(220,40,55,90),width=5,joint="curve"); layer=layer.filter(ImageFilter.GaussianBlur(5)); img=Image.alpha_composite(img,layer)
save_asset("sweep_record_v14",img)

# ---------------- 05 hero art (design 702x236, raw 1404x472)
W,H=1404,472
hero=R.crop((27,141,824,410)).resize((W,H),Image.LANCZOS).convert("RGBA")
arr=np.asarray(hero).astype(np.float32)
yy,xx=np.mgrid[0:H,0:W].astype(np.float32)
# top rounded corners (r=44) + bottom fade 34px
d,_,_=round_depth(W,H,(0,0,W-1,H+400),44)
a_top=sstep(0,1.6,d)
a_bot=sstep(0,36,H-yy)
# 左右轻微羽化
a_side=sstep(0,8,xx)*sstep(0,8,W-1-xx)
alpha=np.clip(a_top*a_bot*a_side,0,1)
# 底部压暗便于衔接
shade=1-0.35*(1-sstep(0,50,H-yy))
arr[:,:,:3]*=shade[...,None]
out=np.dstack([arr[:,:,:3],alpha*255]).astype(np.uint8)
save_asset("hero_record_v14",Image.fromarray(out,"RGBA"))

# ---------------- 06 stats box (design 646x102 raw 1292x204)
W,H=1292,204
depth,xx,yy=round_depth(W,H,(4,4,W-4,H-4),54)
alpha=sstep(0,1.5,depth)
col=vgrad(H,[(0,(48,35,32)),(0.28,(26,17,15)),(0.55,(9,4,3)),(0.82,(6,2,2)),(1,(18,4,5))])
rgb=np.zeros((H,W,3),np.float32); rgb[:]=col[:,None,:]
# bottom/right inner red glow
rgb+=(np.clip((yy-(H-52))/52,0,1)**2)[...,None]*np.array([115.,14.,18.])*0.55
rgb+=(np.clip((xx-(W-130))/130,0,1)**2)[...,None]*np.array([120.,14.,18.])*0.45
# divider center
div=(np.abs(xx-W/2)<=1.4)[...,0] if False else (np.abs(xx-W/2)<=1.5)
div_mask=div & (yy>46) & (yy<H-46)
dmask=np.exp(-(((yy-(H/2))/(H*0.30))**4))
rgb=np.where(div_mask[...,None],rgb+np.array([75.,62.,58.])*dmask[...,None]*0.55,rgb)
# rim
rim=1-sstep(1.5,3.4,depth)
w_bot=sstep(H-38,H,yy); w_right=sstep(W-90,W,xx); w_top=1-sstep(0,34,yy); w_left=1-sstep(0,40,xx)
red_w=np.clip(np.maximum(w_bot*0.95,w_right*0.95)+ (w_top+w_left)*0.05,0,1)
silver=np.array([240.,218.,208.]); red=np.array([255.,78.,92.])
k=np.clip(0.78+0.32*np.maximum(w_bot,w_right),0.72,1.10)
rim_rgb=np.zeros((H,W,3),np.float32)
for c in range(3): rim_rgb[:,:,c]=(silver[c]*(1-red_w)+red[c]*red_w)*k
rgb=np.clip(rgb*(1-rim[...,None])+rim_rgb*rim[...,None],0,255)
ga=np.exp(-np.maximum(-depth,0)/4.0)*0.36*np.clip(np.maximum(w_bot,w_right),0,1)*(1-alpha)
grgb=np.zeros((H,W,3),np.float32); grgb[:]=[200.,16.,32.]
orgb,oa=over(np.zeros((H,W,3),np.float32),np.zeros((H,W),np.float32),grgb,ga)
orgb,oa=over(orgb,oa,rgb,alpha)
save_asset("stats_record_v14",to_rgba(orgb,oa))

# ---------------- 07 date tabs (design 216x76 raw 432x152)
W,H=432,152
depth,xx,yy=round_depth(W,H,(4,4,W-4,H-4),70)
def make_tab(gold=False):
    alpha=sstep(0,1.5,depth)
    if gold:
        col=vgrad(H,[(0,(255,246,214)),(0.12,(254,232,178)),(0.28,(253,206,126)),(0.48,(250,181,86)),(0.68,(243,148,56)),(0.80,(250,166,70)),(0.90,(255,244,215)),(0.95,(255,214,136)),(1,(214,128,48))])
        rgb=np.zeros((H,W,3),np.float32); rgb[:]=col[:,None,:]
        # 中间略亮高光
        rgb+=(np.exp(-(((yy-H*0.40)/(H*0.20))**2)))[...,None]*np.array([14.,16.,14.])
        rim=1-sstep(1.6,3.8,depth)
        w_b=sstep(H-26,H,yy); w_t=1-sstep(0,26,yy)
        rim_rgb=np.zeros((H,W,3),np.float32)
        k=np.clip(0.8+0.25*w_b,0.75,1.1)
        for c in range(3):
            rim_rgb[:,:,c]=((np.array([255,248,226])[c]*(1-w_b)+np.array([255,220,140])[c]*w_b))*k
        rgb=np.clip(rgb*(1-rim[...,None])+rim_rgb*rim[...,None],0,255)
        ga=np.exp(-np.maximum(-depth,0)/5.0)*0.38*(1-alpha)
        grgb=np.zeros((H,W,3),np.float32); grgb[:]=[255,150,45.]
    else:
        col=vgrad(H,[(0,(86,68,62)),(0.14,(54,40,36)),(0.42,(30,21,19)),(0.70,(14,9,9)),(0.86,(28,7,9)),(1,(120,14,20))])
        rgb=np.zeros((H,W,3),np.float32); rgb[:]=col[:,None,:]
        rgb+=(np.clip((yy-(H-42))/42,0,1)**2)[...,None]*np.array([120.,12.,18.])*0.35
        rim=1-sstep(1.4,3.2,depth)
        w_bot=sstep(H-28,H,yy); w_right=sstep(W-80,W,xx); w_top=1-sstep(0,24,yy); w_left=1-sstep(0,24,xx)
        red_w=np.clip(np.maximum(w_bot*0.95,w_right*0.85)+(w_top+w_left)*0.08,0,1)
        silver=np.array([215.,190.,178.]); red=np.array([255.,74.,86.])
        k=np.clip(0.82+0.2*np.maximum(w_bot,w_right),0.78,1.08)
        rim_rgb=np.zeros((H,W,3),np.float32)
        for c in range(3): rim_rgb[:,:,c]=(silver[c]*(1-red_w)+red[c]*red_w)*k
        rgb=np.clip(rgb*(1-rim[...,None])+rim_rgb*rim[...,None],0,255)
        ga=np.exp(-np.maximum(-depth,0)/6.0)*0.36*np.clip(np.maximum(w_bot,w_right),0,1)*(1-alpha)
        grgb=np.zeros((H,W,3),np.float32); grgb[:]=[205,16,34.]
    orgb,oa=over(np.zeros((H,W,3),np.float32),np.zeros((H,W),np.float32),grgb,ga)
    orgb,oa=over(orgb,oa,rgb,alpha)
    return to_rgba(orgb,oa)
save_asset("tab_off_record_v14",make_tab(False))
save_asset("tab_on_record_v14",make_tab(True))

# ---------------- 08 table header (crop exact bar, baked headers)
W,H=1416,148
head=R.crop((24,672,826,757)).resize((W,H),Image.LANCZOS).convert("RGBA")
arr=np.asarray(head).astype(np.float32)
d,_,_=round_depth(W,H,(1.5,1.5,W-1.5,H-1.5),32)
arr[:,:,3]=sstep(0,1.5,d)*255
save_asset("table_head_record_v14",Image.fromarray(arr.astype(np.uint8),"RGBA"))

# ---------------- 09 row bg (design 708x84 raw 1416x168) 9-slice
W,H=1416,168
depth,xx,yy=round_depth(W,H,(4,4,W-4,H-4),44)
alpha=sstep(0,1.4,depth)
col=vgrad(H,[(0,(58,42,38)),(0.12,(38,26,24)),(0.34,(18,13,12)),(0.62,(9,6,6)),(0.82,(5,2,2)),(0.93,(18,4,5)),(1,(52,4,7))])
rgb=np.zeros((H,W,3),np.float32); rgb[:]=col[:,None,:]
rgb+=(np.clip((yy-(H-36))/36,0,1)**2)[...,None]*np.array([120.,10.,16.])*0.45
rgb+=(np.clip((xx-(W-160))/160,0,1)**2)[...,None]*np.array([65.,8.,10.])*0.5
rim=1-sstep(1.3,3.1,depth)
w_bot=sstep(H-26,H,yy); w_right=sstep(W-110,W,xx); w_top=1-sstep(0,22,yy); w_left=1-sstep(0,26,xx)
red_w=np.clip(np.maximum(w_bot*0.98,w_right*0.88)+(w_top+w_left)*0.05,0,1)
silver=np.array([248.,228.,214.]); red=np.array([255.,74.,88.])
k=np.clip(0.86+0.26*np.maximum(w_bot,w_right),0.80,1.12)
rim_rgb=np.zeros((H,W,3),np.float32)
for c in range(3): rim_rgb[:,:,c]=(silver[c]*(1-red_w)+red[c]*red_w)*k
rgb=np.clip(rgb*(1-rim[...,None])+rim_rgb*rim[...,None],0,255)
ga=np.exp(-np.maximum(-depth,0)/5.5)*0.42*np.clip(np.maximum(w_bot,w_right),0,1)*(1-alpha)
grgb=np.zeros((H,W,3),np.float32); grgb[:]=[205,16,34.]
orgb,oa=over(np.zeros((H,W,3),np.float32),np.zeros((H,W),np.float32),grgb,ga)
orgb,oa=over(orgb,oa,rgb,alpha)
save_asset("row_bg_record_v14",to_rgba(orgb,oa),border=(96,96,96,96))

# ---------------- 10 column separator (design 3x44 raw 6x88)
W,H=6,88
yy,xx=np.mgrid[0:H,0:W].astype(np.float32)
a=np.exp(-((yy-H/2)/(H*0.30))**4)*np.clip(1-np.abs(xx-(W-1)/2)/1.8,0,1)
rgbc=np.zeros((H,W,3),np.float32); rgbc[:]=[205.,185.,175.]
img=Image.fromarray(np.dstack([rgbc,np.clip(a*165,0,255)]).astype(np.uint8),"RGBA")
save_asset("col_line_record_v14",img)

# ---------------- 11 play icon (design 48x48 raw 96x96)
W,H=96,96
SS=4
big=Image.new("L",(W*SS,H*SS),0); d=ImageDraw.Draw(big)
cx=W*SS/2; cy=H*SS/2
Rout=44*SS; Rim=6.5*SS
d.ellipse([cx-Rout,cy-Rout,cx+Rout,cy+Rout],outline=255,width=int(round(Rim)))
# triangle (solid gold, pointing right)
pts=[(38*SS,28*SS),(38*SS,68*SS),(73*SS,48*SS)]
d.polygon(pts,fill=255)
mask=big.resize((W,H),Image.LANCZOS)
arr=np.zeros((H,W,3),np.float32)
col=vgrad(H,[(0,(255,240,180)),(0.5,(248,210,128)),(1,(205,158,74))])
arr[:]=col[:,None,:]
# subtle warm glow behind
ga=np.asarray(mask.filter(ImageFilter.GaussianBlur(2.5))).astype(np.float32)/255.0*0.35
back=np.zeros((H,W,3),np.float32); back[:]=[255,180,60.]
orgb,oa=over(np.zeros((H,W,3),np.float32),np.zeros((H,W),np.float32),back,ga)
orgb,oa=over(orgb,oa,arr,np.asarray(mask).astype(np.float32)/255.0)
save_asset("play_icon_record_v14",to_rgba(orgb,oa))

# ---------------- 12 pager gold pill (design 184x68 raw 368x136)
W,H=368,136
depth,xx,yy=round_depth(W,H,(4,4,W-4,H-4),52)
alpha=sstep(0,1.5,depth)
col=vgrad(H,[(0,(255,250,235)),(0.08,(253,238,200)),(0.28,(254,218,144)),(0.5,(251,190,90)),(0.72,(246,160,66)),(0.84,(250,170,74)),(0.92,(255,246,214)),(1,(214,128,48))])
rgb=np.zeros((H,W,3),np.float32); rgb[:]=col[:,None,:]
rgb+=(np.exp(-(((yy-H*0.38)/(H*0.20))**2)))[...,None]*np.array([10.,12.,10.])
rim=1-sstep(1.5,3.4,depth)
w_b=sstep(H-20,H,yy)
rim_rgb=np.zeros((H,W,3),np.float32)
k=np.clip(0.8+0.25*w_b,0.75,1.1)
for c in range(3): rim_rgb[:,:,c]=(np.array([255,248,226])[c]*(1-w_b)+np.array([255,220,140])[c]*w_b)*k
rgb=np.clip(rgb*(1-rim[...,None])+rim_rgb*rim[...,None],0,255)
ga=np.exp(-np.maximum(-depth,0)/4.0)*0.34*(1-alpha)
grgb=np.zeros((H,W,3),np.float32); grgb[:]=[255,150,45.]
orgb,oa=over(np.zeros((H,W,3),np.float32),np.zeros((H,W),np.float32),grgb,ga)
orgb,oa=over(orgb,oa,rgb,alpha)
save_asset("page_pill_record_v14",to_rgba(orgb,oa))

# ---------------- 13 four pager buttons (design 92x68 raw 184x136), gold arrows baked
W,H=184,136
def make_pager_btn(kind):
    depth,xx,yy=round_depth(W,H,(4,4,W-4,H-4),30)
    alpha=sstep(0,1.5,depth)
    col=vgrad(H,[(0,(84,66,58)),(0.14,(52,39,34)),(0.42,(28,20,18)),(0.72,(12,8,7)),(0.88,(24,6,7)),(1,(112,14,18))])
    rgb=np.zeros((H,W,3),np.float32); rgb[:]=col[:,None,:]
    rgb+=(np.clip((yy-(H-30))/30,0,1)**2)[...,None]*np.array([110.,12.,16.])*0.35
    rim=1-sstep(1.3,3.0,depth)
    w_b=sstep(H-24,H,yy); w_r=sstep(W-70,W,xx); w_t=1-sstep(0,20,yy); w_l=1-sstep(0,22,xx)
    red_w=np.clip(np.maximum(w_b*0.9,w_r*0.8)+(w_t+w_l)*0.10,0,1)
    silver=np.array([225.,198.,182.]); red=np.array([255.,82.,86.])
    k=np.clip(0.84+0.22*np.maximum(w_b,w_r),0.8,1.08)
    rim_rgb=np.zeros((H,W,3),np.float32)
    for c in range(3): rim_rgb[:,:,c]=(silver[c]*(1-red_w)+red[c]*red_w)*k
    rgb=np.clip(rgb*(1-rim[...,None])+rim_rgb*rim[...,None],0,255)
    ga=np.exp(-np.maximum(-depth,0)/4.0)*0.30*np.clip(np.maximum(w_b,w_r),0,1)*(1-alpha)
    grgb=np.zeros((H,W,3),np.float32); grgb[:]=[205,22,34.]
    orgb,oa=over(np.zeros((H,W,3),np.float32),np.zeros((H,W),np.float32),grgb,ga)
    orgb,oa=over(orgb,oa,rgb,alpha)
    base=to_rgba(orgb,oa)
    # draw arrows on high-res mask
    SS=4; main=Image.new("L",(W*SS,H*SS),0); d=ImageDraw.Draw(main)
    cy=H*SS/2; st=int(10*SS); hw=int(17*SS); hh=int(18*SS)
    def chevron(cx,dirx):
        pts=[(cx+dirx*hw,cy-hh),(cx-dirx*hw,cy),(cx+dirx*hw,cy+hh)]
        d.line(pts,fill=255,width=st,joint="curve")
        r=st/2
        for p in pts: d.ellipse([p[0]-r,p[1]-r,p[0]+r,p[1]+r],fill=255)
    cx=W*SS/2
    if kind=="first":
        chevron(cx-5*SS,1); chevron(cx+17*SS,1)
    elif kind=="prev":
        chevron(cx,1)
    elif kind=="next":
        chevron(cx,-1)
    else:
        chevron(cx+5*SS,-1); chevron(cx-17*SS,-1)
    mask=main.resize((W,H),Image.LANCZOS)
    arr=np.zeros((H,W,3),np.float32)
    gc=vgrad(H,[(0,(255,244,190)),(0.5,(246,214,132)),(1,(208,164,82))])
    arr[:]=gc[:,None,:]
    mm=np.asarray(mask).astype(np.float32)/255.0
    # glow behind arrows
    gl=np.asarray(mask.filter(ImageFilter.GaussianBlur(2.2))).astype(np.float32)/255.0*0.30
    brgb=np.zeros((H,W,3),np.float32); brgb[:]=[255,190,70.]
    orgb,oa=over(np.zeros((H,W,3),np.float32),np.zeros((H,W),np.float32),brgb,gl)
    orgb,oa=over(orgb,oa,arr,mm)
    # 把箭头覆盖到 base 上（straight alpha：箭头在上层）
    ba=np.asarray(base).astype(np.float32)
    ba_a=ba[:,:,3:4]/255.0
    out_a=oa[...,None]+ba_a*(1-oa[...,None])
    out_rgb=(orgb*oa[...,None]+ba[:,:,:3]*ba_a*(1-oa[...,None]))/np.maximum(out_a,1e-4)
    return Image.fromarray(np.dstack([np.clip(out_rgb,0,255),np.clip(out_a[:,:,0]*255,0,255)]).astype(np.uint8),"RGBA")
for k in ("first","prev","next","last"):
    save_asset("page_%s_record_v14"%k,make_pager_btn(k))

json.dump(IDS,open(os.path.join(SRC,"record_ids_v14.json"),"w",encoding="utf-8"),ensure_ascii=False,indent=2)
print("assets generated:",len(IDS["ids"]))
