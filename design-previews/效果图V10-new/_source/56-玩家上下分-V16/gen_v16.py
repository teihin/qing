# -*- coding: utf-8 -*-
"""V16 玩家上下分弹窗：按效果图拆切/重绘 1x 切图，不整图当底图。"""
import os, json, uuid, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT="/Volumes/SSD/qing"
SRC=os.path.join(ROOT,"design-previews/效果图V10-new/_source/56-玩家上下分-V16")
OUT=os.path.join(ROOT,"assets/V10/56-玩家上下分-V16")
PREV=os.path.join(ROOT,"design-previews/效果图V10-new/56-玩家上下分-V16")
os.makedirs(OUT,exist_ok=True); os.makedirs(PREV,exist_ok=True)
NS=uuid.UUID("6f1e8d1a-4a5b-4c7d-9e8f-20261220d001")
IDS={"ids":{}}
FONT=os.path.join(ROOT,"assets/font/PingFF.ttf")

def uid(name,kind): return str(uuid.uuid5(NS,"v10-updown-v16/%s/%s"%(kind,name)))
def save_asset(name,img,border=(0,0,0,0)):
    t,b,l,r=border
    img.save(os.path.join(OUT,name+".png"))
    w,h=img.size
    info={"uuid":uid(name,"tex"),"sf":uid(name,"sf"),"w":w,"h":h,"border":[t,b,l,r]}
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

def sstep(a,b,x):
    t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
def rrect_depth(W,H,rect,r):
    yy,xx=np.mgrid[0:H,0:W].astype(np.float32)
    cx=(rect[0]+rect[2])/2.0; cy=(rect[1]+rect[3])/2.0
    hw=(rect[2]-rect[0])/2.0; hh=(rect[3]-rect[1])/2.0
    qx=np.abs(xx-cx)-(hw-r); qy=np.abs(yy-cy)-(hh-r)
    sdf=np.sqrt(np.maximum(qx,0)**2+np.maximum(qy,0)**2)+np.minimum(np.maximum(qx,qy),0)-r
    return -sdf,xx,yy
def rgba(rgb,a):
    return Image.fromarray(np.dstack([np.clip(rgb,0,255),np.clip(a*255,0,255)]).astype(np.uint8),"RGBA")

REF=Image.open(os.path.join(SRC,"ref_updown.jpg")).convert("RGB").resize((750,1624),Image.LANCZOS)

# ============ 1. 弹窗底板（2x 超采样后缩到 1x：750x866，面板 700x826 @ img(25,20)） ============
SS=2
W,H=750*SS,866*SS
img=Image.new("RGBA",(W,H),(0,0,0,0))
# 面板几何（设计像素 -> *SS）
PX0,PY0,PX1,PY1=25,20,725,846
ox0,oy0,ox1,oy1=PX0*SS,PY0*SS,PX1*SS,PY1*SS
# 外发光（面板外红晕：顶部中央、左右侧条、底部中央）
glow=Image.new("RGBA",(W,H),(0,0,0,0)); gd=ImageDraw.Draw(glow)
gd.rounded_rectangle((ox0,oy0,ox1,oy1),radius=30*SS,outline=(255,30,54,25),width=2*SS)
glow=glow.filter(ImageFilter.GaussianBlur(4*SS))
# 侧边竖向红光带（参考 x=26 y≈498..684 / 1130..1151 等）
side=Image.new("RGBA",(W,H),(0,0,0,0)); sd=ImageDraw.Draw(side)
for yy0,yy1 in [(498,684),(1118,1156)]:
    sd.rectangle((ox0-3*SS,(yy0-354+PY0)*SS,ox0+5*SS,(yy1-354+PY0)*SS),fill=(255,36,58,225))
for yy0,yy1 in [(547,707),(1118,1156)]:
    sd.rectangle((ox1-5*SS,(yy0-354+PY0)*SS,ox1+3*SS,(yy1-354+PY0)*SS),fill=(255,36,58,215))
side=side.filter(ImageFilter.GaussianBlur(5*SS))
# 顶部/底部中央白色热光
hot=Image.new("RGBA",(W,H),(0,0,0,0)); hd=ImageDraw.Draw(hot)
hd.ellipse(((375-42)*SS,(PY0-4)*SS,(375+42)*SS,(PY0+8)*SS),fill=(255,210,210,225))
hd.ellipse(((350-40)*SS,(PY1-4)*SS,(350+40)*SS,(PY1+2)*SS),fill=(255,104,110,200))
hot=hot.filter(ImageFilter.GaussianBlur(3*SS))
img.alpha_composite(glow); img.alpha_composite(side); img.alpha_composite(hot)

# 外框面板本体
depth,xx,yy=rrect_depth(W,H,(ox0,oy0,ox1,oy1),31*SS)
alpha=sstep(0,1.6*SS,depth)
py=(yy-PY0*SS)/((PY1-PY0)*SS); px=(xx-PX0*SS)/((PX1-PX0)*SS)
# 底色：上部微暖黑，中部近纯黑
rgb=np.zeros((H,W,3),np.float32)
t=np.clip(py,0,1)
for c,(a0,a1,a2) in enumerate([(19,7,3),(8,3,1),(4,1,1)]):
    rgb[:,:,c]=np.where(t<0.22,a0+(a1-a0)*(t/0.22),np.where(t<0.65,a1+(a2-a1)*((t-0.22)/0.43),a2))
# 顶部中央暗红氛围
g=np.exp(-(((xx-375*SS)/(150*SS))**2+((yy-(PY0+6)*SS)/(110*SS))**2))*0.55
rgb+=g[...,None]*np.array([34,3,7],np.float32)
# 底部红氛围（向底边增强）
gb=sstep(0.93,1.0,py)*np.exp(-((px-0.5)/0.20)**2)
rgb+=gb[...,None]*np.array([20,1,3],np.float32)
# 面板内左下右下暗红角
for cx in (0.02,0.98):
    g2=np.exp(-(((px-cx)/0.16)**2+((py-0.995)/0.06)**2))*0.5
    rgb+=g2[...,None]*np.array([12,1,2],np.float32)
# 外框描边：顶部香槟粉白亮、两侧粉红、底部红→中央粉白
rim=1-sstep(1.1*SS,3.5*SS,depth)
wtop=1-sstep(0.0,0.24,py); wbot=sstep(0.80,1.0,py)
cxfl=np.exp(-((px-0.5)/0.085)**2)
topc=np.array([252.,224.,220.]); sidec=np.array([224.,104.,118.]); botc=np.array([86.,24.,30.]); hotc=np.array([255.,244.,242.])
rr=np.zeros((H,W,3),np.float32)
sideboost=0.78+0.22*np.exp(-((py-0.30)/0.12)**2)+0.16*np.exp(-((py-0.92)/0.05)**2)
for c in range(3):
    base=sidec[c]*sideboost
    up=topc[c]*(0.72+0.28*cxfl) + base*(1-(0.72+0.28*cxfl))
    low=botc[c]*(1-cxfl)+hotc[c]*cxfl*0.95
    rr[:,:,c]=up*(1-wbot)+low*wbot
rr*=np.clip(0.95+0.28*wtop+0.05*wbot,0.85,1.32)[...,None]
rgb=np.clip(rgb*(1-rim[...,None])+rr*rim[...,None],0,255)
img.alpha_composite(rgba(rgb,alpha))

# 内框（内容卡）：img x=38..713, y=442..1150 -> 设计 675x708；面板 rel (13,88)
OX,OY=-1,-334
ix0,iy0,ix1,iy1=(38+OX)*SS,(442+OY)*SS,(713+OX)*SS,(1150+OY)*SS
idepth,ixx,iyy=rrect_depth(W,H,(ix0,iy0,ix1,iy1),18*SS)
ialpha=sstep(0,1.4*SS,idepth)
ty=(iyy-iy0)/(iy1-iy0)
ig=np.zeros((H,W,3),np.float32)
for c,(c0,c1) in enumerate([(6,2),(3,1),(2,1)]):
    ig[:,:,c]=c0+(c1-c0)*ty
# 内框底部红氛围
igh=sstep(0.82,1.0,ty)*np.exp(-((ixx-(ix0+ix1)/2)/((ix1-ix0)*0.42))**2)*0.0
# 内框描边：上沿稍亮暖灰、中央顶部红光；左右/底部暗暖灰
irim=1-sstep(1.0*SS,2.7*SS,idepth)
itop=1-sstep(0.0,0.10,ty)
icx=np.exp(-((ixx-(ix0+ix1)/2)/((ix1-ix0)*0.13))**2)
ic=np.array([64.,48.,48.],np.float32)
irgb=np.zeros((H,W,3),np.float32)
for c in range(3):
    irgb[:,:,c]=ic[c]*(0.62+0.40*itop+0.25*icx*itop)
# 内框顶中央红flare（y442 中央白粉亮线）
sub=rgba(ig,ialpha)
img.alpha_composite(Image.fromarray(np.dstack([np.clip(ig+irgb*irim[...,None],0,255),np.clip(ialpha*255,0,255)]).astype(np.uint8),"RGBA"))
# 内框顶中央flare叠层
fl=Image.new("RGBA",(W,H),(0,0,0,0)); fd=ImageDraw.Draw(fl)
fd.ellipse(((375+OX-104)*SS,(442+OY-5)*SS,(375+OX+104)*SS,(442+OY+7)*SS),fill=(255,76,92,185))
fd.ellipse(((375+OX-48)*SS,(442+OY-3.2)*SS,(375+OX+48)*SS,(442+OY+5)*SS),fill=(255,240,236,240))
fl=fl.filter(ImageFilter.GaussianBlur(2.2*SS))
# 只把 flare 压在内框线附近（水平中央）
img.alpha_composite(fl)

# 标题两侧红菱形+细线（烘在底板上：左菱形中心 ref(225,400.5) 右(535,400.5)）
def diamond(cx,cy,rx,ry,fill,layer):
    d=ImageDraw.Draw(layer)
    d.polygon([((cx-rx)*SS,(cy-0)*SS),((cx)*SS,(cy-ry)*SS),((cx+rx)*SS,(cy)*SS),((cx)*SS,(cy+ry)*SS)],fill=fill)
orn=Image.new("RGBA",(W,H),(0,0,0,0)); od=ImageDraw.Draw(orn)
# 线（由菱形向外渐隐）
for x0,x1,yy0 in [(156,214,400.5),(546,606,400.5)]:
    x0+=OX; x1+=OX; yy0+=OY
    od.line((x0*SS,yy0*SS,x1*SS,yy0*SS),fill=(240,104,94,220),width=int(1.7*SS))
    od.line((x0*SS,(yy0-0.6)*SS,x1*SS,(yy0-0.6)*SS),fill=(255,196,176,150),width=int(0.7*SS))
# 菱形红晕
for cx in (225,535):
    cxx=cx+OX; cyy=400.5+OY
    diamond(cxx,cyy,20,18,(255,30,50,150),orn)
    diamond(cxx,cyy,15,13.5,(255,40,58,170),orn)
orn=orn.filter(ImageFilter.GaussianBlur(2.4*SS))
img.alpha_composite(orn)
dia=Image.new("RGBA",(W,H),(0,0,0,0)); dd=ImageDraw.Draw(dia)
for cx in (225,535):
    # 深红外轮廓 + 亮红芯 + 上部浅色高光面
    csx=cx+OX; csy=400.5+OY
    diamond(csx,csy,14.5,13.5,(130,4,14,255),dia)
    diamond(csx,csy,12.5,11.5,(248,34,50,255),dia)
    dd.polygon([((csx-12.5)*SS,csy*SS),(csx*SS,(csy-11.5)*SS),((csx+1.2)*SS,csy*SS)],fill=(255,132,128,165))
    diamond(csx-1.6,csy+1.6,3.6,3.2,(255,206,198,175),dia)
img.alpha_composite(dia)
# 中心标题下沿的红光晕（烘在底板上，标题字本身单独切图）
lg=Image.new("RGBA",(W,H),(0,0,0,0)); ld=ImageDraw.Draw(lg)
ld.ellipse(((375+OX-105)*SS,(408+OY)*SS,(375+OX+105)*SS,(424+OY)*SS),fill=(255,34,50,90))
img.alpha_composite(lg.filter(ImageFilter.GaussianBlur(6*SS)))

out=img.resize((750,866),Image.LANCZOS)
save_asset("ud_panel_v16",out)

# ============ 2. 标题（“玩家上下分”从效果图取透明金字；“赠送金币”同风格重绘） ============
crop=REF.crop((270,373,484,421))  # 214x48
arr=np.asarray(crop).astype(np.float32)
lum=arr.max(2)
al=sstep(24,118,lum)
_a8=Image.fromarray(np.clip(al*255,0,255).astype(np.uint8),"L")
_dil=np.asarray(_a8.filter(ImageFilter.MaxFilter(3))).astype(np.float32)/255.0
al=np.maximum(al,_dil*0.62)
# 轻微提亮字色
rgb=np.clip(arr*np.array([1.05,1.03,0.99],np.float32),0,255)
# 暗红描边/投影：向外扩 1px 的深色半透明
from PIL import Image as I2
a0=(al*255).astype(np.uint8)
title=rgba(rgb,al)
# 柔化投影
sh=Image.fromarray(np.dstack([rgb,np.clip(al*255,0,255)]).astype(np.uint8),"RGBA")
sh=sh.filter(ImageFilter.GaussianBlur(0.8))
sh_arr=np.asarray(sh).astype(np.float32); sh_arr[...,3]*=0.45
canvas=Image.new("RGBA",(214,48),(0,0,0,0))
canvas.alpha_composite(Image.fromarray(sh_arr.astype(np.uint8),"RGBA"),(0,1))
canvas.alpha_composite(title)
save_asset("ud_title_updown_v16",canvas)

# 赠送金币（PingFF 4x 渲染，竖向金色渐变 + 深色投影）
TW,TH=214,48; TS=4
f=ImageFont.truetype(FONT,42*TS)
mask=Image.new("L",(TW*TS,TH*TS),0); md=ImageDraw.Draw(mask)
bbox=md.textbbox((0,0),"赠送金币",font=f)
tw,th=bbox[2]-bbox[0],bbox[3]-bbox[1]
md.text(((TW*TS-tw)//2-bbox[0],(TH*TS-th)//2-bbox[1]),"赠送金币",font=f,fill=255)
ma=np.asarray(mask).astype(np.float32)/255.0
yyg=np.linspace(0,1,TH*TS)[:,None]
stops=[(0.0,(255,246,214)),(0.28,(255,224,164)),(0.55,(250,196,116)),(0.82,(232,158,80)),(1.0,(214,136,64))]
ts=np.array([s[0] for s in stops]); cs=np.array([s[1] for s in stops],np.float32)
gcol=np.zeros((TH*TS,3),np.float32)
for c in range(3): gcol[:,c]=np.interp(yyg[:,0],ts,cs[:,c])
grgb=np.repeat(gcol[:,None,:],TW*TS,axis=1)
# 阴影
shm=Image.fromarray((np.clip(ma*255,0,255)).astype(np.uint8),"L").filter(ImageFilter.GaussianBlur(1.2*TS))
sha=np.asarray(shm).astype(np.float32)/255.0
base=Image.new("RGBA",(TW*TS,TH*TS),(0,0,0,0))
dark=np.zeros((TH*TS,TW*TS,3),np.float32)+np.array([58,12,10],np.float32)
base.alpha_composite(rgba(dark,sha*0.8))
titleg=rgba(grgb,ma)
# 顶部高光
base.alpha_composite(titleg)
outg=base.resize((TW,TH),Image.LANCZOS)
save_asset("ud_title_give_v16",outg)

# ============ 3. 关闭圆钮 64x64（圆直径54） ============
S=4; CW,CH=64,64
W2,H2=CW*S,CH*S
dep,cxx,cyy=rrect_depth(W2,H2,(5*S,5*S,59*S,59*S),27*S)
al=sstep(0,1.2*S,dep)
rr=np.sqrt((cxx-32*S)**2+(cyy-32*S)**2)/(27*S)
fill=np.zeros((H2,W2,3),np.float32)
for c,(c0,c1) in enumerate([(34,8),(15,4),(16,5)]):
    fill[:,:,c]=c0+(c1-c0)*np.clip(rr,0,1)
rim=(1-sstep(0.8*S,2.4*S,dep))
ang=np.arctan2(cyy-32*S,cxx-32*S)
rimc=np.zeros((H2,W2,3),np.float32)
w=(np.sin(ang)+1)/2*0.6+0.2*np.clip(1-rr,0,1)
for c,(top,bot) in enumerate([(244,214),(150,84),(92,92)]):
    rimc[:,:,c]=top*(1-w)+bot*w
fill=fill*(1-rim[...,None])+rimc*rim[...,None]
cimg=rgba(np.clip(fill,0,255),al)
# 外红光
gl=Image.new("RGBA",(W2,H2),(0,0,0,0)); gd=ImageDraw.Draw(gl)
gd.ellipse((5*S,5*S,59*S,59*S),outline=(255,44,64,220),width=int(1.6*S))
gl=gl.filter(ImageFilter.GaussianBlur(1.8*S))
base=Image.new("RGBA",(W2,H2),(0,0,0,0)); base.alpha_composite(gl); base.alpha_composite(cimg)
# X 金色
d=ImageDraw.Draw(base)
for pts in [[(23,23),(41,41)],[(41,23),(23,41)]]:
    d.line([(pts[0][0]*S,pts[0][1]*S),(pts[1][0]*S,pts[1][1]*S)],fill=(255,222,188,255),width=int(2.6*S))
    d.line([(pts[0][0]*S,pts[0][1]*S),(pts[1][0]*S,pts[1][1]*S)],fill=(255,248,234,255),width=int(1.0*S))
save_asset("ud_close_v16",base.resize((CW,CH),Image.LANCZOS))

# ============ 4. 输入框 453x62 九宫格 ============
def make_input():
    S=4; W,H=453,62; ww,hh=W*S,H*S
    dep,xx,yy=rrect_depth(ww,hh,(0.8*S,0.8*S,(W-0.8)*S,(H-0.8)*S),16*S)
    al=sstep(0,1.3*S,dep)
    t=np.clip(yy/H,0,1)
    stops=[(0.0,(66,42,42)),(0.14,(44,27,28)),(0.40,(20,12,13)),(0.70,(10,6,7)),(1.0,(7,4,5))]
    ts=np.array([s[0] for s in stops]); cs=np.array([s[1] for s in stops],np.float32)
    g=np.zeros((hh,3),np.float32)
    for c in range(3): g[:,c]=np.interp(t[:,0],ts,cs[:,c])
    rgb=np.repeat(g[:,None,:],ww,axis=1)
    # 上沿内高光
    hi=np.exp(-((yy-2.5*S)/(3.2*S))**2)*np.exp(-((xx-ww/2)/(ww*0.42))**2)*0.25
    rgb+=hi[...,None]*np.array([255,170,150],np.float32)
    rim=1-sstep(1.0*S,3.3*S,dep)
    wtop=1-sstep(0,0.45,yy/hh)
    cxw=np.exp(-((xx-ww/2)/(ww*0.30))**2)
    topc=np.array([255.,218.,206.]); sidec=np.array([172.,98.,100.]); botc=np.array([190.,96.,104.])
    rr=np.zeros((hh,ww,3),np.float32)
    for c in range(3):
        up=topc[c]*(0.62+0.38*cxw)+sidec[c]*(1-(0.62+0.38*cxw))
        rr[:,:,c]=up*(1-wtop)+botc[c]*wtop
    rgb=np.clip(rgb*(1-rim[...,None])+rr*rim[...,None],0,255)
    save_asset("ud_input_v16",rgba(rgb,al).resize((W,H),Image.LANCZOS),border=(18,18,20,20))
make_input()

# ============ 5. 快捷金额按钮 194x58 九宫格 ============
def make_amt():
    S=4; W,H=194,58; ww,hh=W*S,H*S
    dep,xx,yy=rrect_depth(ww,hh,(0.8*S,0.8*S,(W-0.8)*S,(H-0.8)*S),14*S)
    al=sstep(0,1.3*S,dep)
    t=np.clip(yy/hh,0,1)
    stops=[(0.0,(64,44,40)),(0.07,(38,24,22)),(0.20,(17,9,10)),(0.44,(7,3,5)),(0.76,(6,2,4)),(0.92,(10,3,5)),(0.985,(34,4,8)),(1.0,(30,3,7))]
    ts=np.array([s[0] for s in stops]); cs=np.array([s[1] for s in stops],np.float32)
    g=np.zeros((hh,3),np.float32)
    for c in range(3): g[:,c]=np.interp(t[:,0],ts,cs[:,c])
    rgb=np.repeat(g[:,None,:],ww,axis=1)
    # 右下角偏红
    cor_x=sstep(0.30,1.0,xx/ww); cor_y=sstep(0.66,1.0,yy/hh)
    rgb+= (cor_x*cor_y)[...,None]*np.array([58,3,8],np.float32)
    rim=1-sstep(0.9*S,2.9*S,dep)
    wtop=1-sstep(0.0,0.44,yy/hh); wbot=sstep(0.60,1.0,yy/hh)
    cxw=np.exp(-((xx-ww/2)/(ww*0.38))**2)
    topc=np.array([255.,240.,228.]); sidec=np.array([158.,102.,96.]); redc=np.array([255.,92.,104.]); hot=np.array([255.,196.,186.])
    rr=np.zeros((hh,ww,3),np.float32)
    for c in range(3):
        up=topc[c]*(0.50+0.50*cxw)+sidec[c]*(1-(0.50+0.50*cxw))
        low=redc[c]*(0.35+0.65*cor_x)+hot[c]*(0.30*cor_x)
        rr[:,:,c]=up*(1-wbot)+low*wbot
    rr*=np.clip(0.92+0.30*wtop+0.10*wbot,0.85,1.30)[...,None]
    rgb=np.clip(rgb*(1-rim[...,None])+rr*rim[...,None],0,255)
    # 右下角红光（集中于底边右侧）
    redglow=np.exp(-((yy-(hh-2.2*S))/(2.4*S))**2)*(sstep(0.05,0.95,xx/ww)**1.6)
    rgb=np.clip(rgb+redglow[...,None]*np.array([225.,42.,56.],np.float32),0,255)
    corner=sstep(0.68,1.0,xx/ww)*sstep(0.70,1.0,yy/hh)
    rgb=np.clip(rgb+corner[...,None]*np.array([92.,6.,14.],np.float32),0,255)
    gl=Image.new("RGBA",(ww,hh),(0,0,0,0)); gd=ImageDraw.Draw(gl)
    gd.line((ww*0.48,hh-1.6*S,ww-4*S,hh-1.6*S),fill=(255,44,64,150),width=int(1.4*S))
    gl=gl.filter(ImageFilter.GaussianBlur(1.0*S))
    base=Image.new("RGBA",(ww,hh),(0,0,0,0)); base.alpha_composite(gl); base.alpha_composite(rgba(rgb,al))
    save_asset("ud_amt_btn_v16",base.resize((W,H),Image.LANCZOS),border=(16,16,18,18))
make_amt()

# ============ 6. 金色主按钮 316x80 九宫格 ============
def make_gold():
    S=4; W,H=316,80; ww,hh=W*S,H*S
    dep,xx,yy=rrect_depth(ww,hh,(0.8*S,0.8*S,(W-0.8)*S,(H-0.8)*S),16*S)
    al=sstep(0,1.3*S,dep)
    t=np.clip(yy/hh,0,1)
    stops=[(0.0,(255,250,228)),(0.05,(255,240,188)),(0.16,(253,222,146)),(0.44,(245,198,114)),(0.72,(229,166,80)),(0.90,(214,148,62)),(0.975,(234,180,92)),(1.0,(250,210,124))]
    ts=np.array([s[0] for s in stops]); cs=np.array([s[1] for s in stops],np.float32)
    g=np.zeros((hh,3),np.float32)
    for c in range(3): g[:,c]=np.interp(t[:,0],ts,cs[:,c])
    rgb=np.repeat(g[:,None,:],ww,axis=1)
    # 横向轻微中间亮
    rgb*= (0.96+0.04*(1-np.abs(xx-ww/2)/(ww/2)))[...,None]
    # 上缘内高光、底部亮线
    hi=np.exp(-((yy-2.2*S)/(1.9*S))**2)*np.exp(-((xx-ww*0.46)/(ww*0.40))**2)*0.45
    rgb+=hi[...,None]*np.array([255,252,238],np.float32)
    bl=np.exp(-((yy-(hh-6.5*S))/(2.0*S))**2)*0.45
    rgb+=bl[...,None]*np.array([255,226,150],np.float32)
    rim=1-sstep(1.0*S,3.4*S,dep)
    wtop=1-sstep(0.0,0.35,yy/hh)
    rimc=np.zeros((hh,ww,3),np.float32)
    for c,(tc,bc) in enumerate([(255,246),(221,168),(186,92)]):
        rimc[:,:,c]=bc*(1-wtop)+tc*wtop
    rgb=np.clip(rgb*(1-rim[...,None])+rimc*rim[...,None],0,255)
    # 外侧微金晕（底部）
    gl=Image.new("RGBA",(ww,hh),(0,0,0,0)); gd=ImageDraw.Draw(gl)
    gd.line((ww*0.08,hh-1.5*S,ww*0.92,hh-1.5*S),fill=(255,180,80,150),width=int(2*S))
    gl=gl.filter(ImageFilter.GaussianBlur(1.2*S))
    base=Image.new("RGBA",(ww,hh),(0,0,0,0)); base.alpha_composite(gl); base.alpha_composite(rgba(rgb,al))
    save_asset("ud_btn_gold_v16",base.resize((W,H),Image.LANCZOS),border=(24,24,34,34))
make_gold()

# ============ 7. 暗色主按钮 310x80 九宫格 ============
def make_dark():
    S=4; W,H=310,80; ww,hh=W*S,H*S
    dep,xx,yy=rrect_depth(ww,hh,(0.8*S,0.8*S,(W-0.8)*S,(H-0.8)*S),16*S)
    al=sstep(0,1.3*S,dep)
    t=np.clip(yy/hh,0,1)
    stops=[(0.0,(40,26,26)),(0.07,(22,13,14)),(0.18,(10,5,6)),(0.42,(5,2,4)),(0.76,(5,2,3)),(0.90,(9,3,4)),(0.965,(26,4,8)),(0.995,(40,4,9)),(1.0,(32,3,8))]
    ts=np.array([s[0] for s in stops]); cs=np.array([s[1] for s in stops],np.float32)
    g=np.zeros((hh,3),np.float32)
    for c in range(3): g[:,c]=np.interp(t[:,0],ts,cs[:,c])
    rgb=np.repeat(g[:,None,:],ww,axis=1)
    # 左下略亮红 + 右下角高光
    cor=sstep(0.30,1.0,xx/ww)*sstep(0.62,1.0,yy/hh)
    rgb+=cor[...,None]*np.array([62,3,8],np.float32)
    rim=1-sstep(1.0*S,3.6*S,dep)
    wtop=1-sstep(0.0,0.38,yy/hh); wbot=sstep(0.58,1.0,yy/hh)
    cxw=np.exp(-((xx-ww/2)/(ww*0.36))**2)
    topc=np.array([254.,238.,228.]); sidec=np.array([150.,94.,88.]); redc=np.array([255.,90.,102.]); hot=np.array([255.,190.,180.])
    rr=np.zeros((hh,ww,3),np.float32)
    for c in range(3):
        up=topc[c]*(0.48+0.52*cxw)+sidec[c]*(1-(0.48+0.52*cxw))
        low=redc[c]*(0.32+0.68*cor)+hot[c]*(0.28*cor)
        rr[:,:,c]=up*(1-wbot)+low*wbot
    rr*=np.clip(0.62+0.55*wtop+0.08*wbot,0.62,1.28)[...,None]
    rgb=np.clip(rgb*(1-rim[...,None])+rr*rim[...,None],0,255)
    redglow=np.exp(-((yy-(hh-2.3*S))/(2.6*S))**2)*(sstep(0.08,0.96,xx/ww)**1.6)
    rgb=np.clip(rgb+redglow[...,None]*np.array([228.,42.,56.],np.float32),0,255)
    corner=sstep(0.70,1.0,xx/ww)*sstep(0.72,1.0,yy/hh)
    rgb=np.clip(rgb+corner[...,None]*np.array([105.,7.,15.],np.float32),0,255)
    gl=Image.new("RGBA",(ww,hh),(0,0,0,0)); gd=ImageDraw.Draw(gl)
    gd.line((ww*0.46,hh-1.6*S,ww-4*S,hh-1.6*S),fill=(255,44,64,155),width=int(1.4*S))
    gl=gl.filter(ImageFilter.GaussianBlur(1.0*S))
    base=Image.new("RGBA",(ww,hh),(0,0,0,0)); base.alpha_composite(gl); base.alpha_composite(rgba(rgb,al))
    save_asset("ud_btn_dark_v16",base.resize((W,H),Image.LANCZOS),border=(26,26,32,34))
make_dark()

# ============ 8. 金色竖条 6x28 / 8x32（放大3x出图，1x显示） ============
def make_bar():
    S=4; W,H=7,34; ww,hh=W*S,H*S
    dep,xx,yy=rrect_depth(ww,hh,(0.3*S,0.3*S,(W-0.3)*S,(H-0.3)*S),3*S)
    al=sstep(0,1.2*S,dep)
    t=np.clip(yy/hh,0,1)
    stops=[(0.0,(255,248,214)),(0.22,(255,228,160)),(0.55,(248,196,112)),(0.85,(224,154,74)),(1.0,(205,132,58))]
    ts=np.array([s[0] for s in stops]); cs=np.array([s[1] for s in stops],np.float32)
    g=np.zeros((hh,3),np.float32)
    for c in range(3): g[:,c]=np.interp(t[:,0],ts,cs[:,c])
    rgb=np.repeat(g[:,None,:],ww,axis=1)*(0.86+0.14*(1-np.abs(xx-ww/2)/(ww/2)))[...,None]
    save_asset("ud_bar_v16",rgba(np.clip(rgb,0,255),al).resize((W,H),Image.LANCZOS))
make_bar()

# ============ 9. 密码眼睛图标 48x32 ============
def make_eye():
    S=6; W,H=48,32; ww,hh=W*S,H*S
    img=Image.new("RGBA",(ww,hh),(0,0,0,0)); d=ImageDraw.Draw(img)
    col=(244,236,222,255)
    cx,cy=24*S,16*S
    # 杏仁形眼眶（两段弧：用椭圆弧近似）
    d.arc((5*S,3.5*S,43*S,34*S),200,340,fill=col,width=int(2.4*S))
    d.arc((5*S,-2*S,43*S,28.5*S),20,160,fill=col,width=int(2.4*S))
    d.ellipse((cx-5.2*S,cy-5.2*S,cx+5.2*S,cy+5.2*S),outline=col,width=int(2.3*S))
    d.ellipse((cx-2.2*S,cy-2.2*S,cx+2.2*S,cy+2.2*S),fill=col)
    # 斜杠（先画暗底再画亮线，制造压盖感）
    d.line(((6*S,4*S),(42*S,29*S)),fill=(8,3,4,255),width=int(4.6*S))
    d.line(((6*S,4*S),(42*S,29*S)),fill=col,width=int(2.4*S))
    # 轻微发光
    gl=img.filter(ImageFilter.GaussianBlur(0.8*S))
    base=Image.new("RGBA",(ww,hh),(0,0,0,0)); base.alpha_composite(gl); base.alpha_composite(img)
    save_asset("ud_eye_v16",base.resize((W,H),Image.LANCZOS))
make_eye()

# ============ 10. 分隔线（名字下）632x3，中间红亮向两端渐隐 ============
def make_div():
    S=4; W,H=632,3; ww,hh=W*S,H*S
    xx=np.mgrid[0:hh,0:ww][1].astype(np.float32)
    t=np.abs(xx-(ww-1)/2.0)/(ww/2.0)
    a=np.clip(1-t,0,1)**0.85
    core=np.exp(-((np.mgrid[0:hh,0:ww][0].astype(np.float32)-(hh/2.0-0.5*S))/(0.9*S))**2)
    rgb=np.zeros((hh,ww,3),np.float32)+np.array([214.,64.,58.],np.float32)
    rgb=rgb*(1-core[...,None]*0.45)+np.array([255.,150.,120.],np.float32)*core[...,None]*0.45
    save_asset("ud_divider_v16",rgba(rgb,a).resize((W,H),Image.LANCZOS))
make_div()

json.dump(IDS,open(os.path.join(SRC,"updown_ids_v16.json"),"w",encoding="utf-8"),ensure_ascii=False,indent=2)
print("generated",len(IDS["ids"]),"assets")
