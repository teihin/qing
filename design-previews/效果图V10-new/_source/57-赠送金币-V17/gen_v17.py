# -*- coding: utf-8 -*-
"""V17 赠送金币（panelClubGoldPad give 模式）：按效果图拆切/重绘 1x 切图，不整图当底图。"""
import os, json, uuid
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT="/Volumes/SSD/qing"
SRC=os.path.join(ROOT,"design-previews/效果图V10-new/_source/57-赠送金币-V17")
OUT=os.path.join(ROOT,"assets/V10/57-赠送金币-V17")
PREV=os.path.join(ROOT,"design-previews/效果图V10-new/57-赠送金币-V17")
os.makedirs(OUT,exist_ok=True); os.makedirs(PREV,exist_ok=True)
NS=uuid.UUID("6f1e8d1a-4a5b-4c7d-9e8f-20261220d017")
IDS={"ids":{}}
FONT=os.path.join(ROOT,"assets/font/PingFF.ttf")

def uid(name,kind): return str(uuid.uuid5(NS,"v10-give-v17/%s/%s"%(kind,name)))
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
def diamond(d,cx,cy,rx,ry,fill): d.polygon([(cx-rx,cy),(cx,cy-ry),(cx+rx,cy),(cx,cy+ry)],fill=fill)

REF=Image.open(os.path.join(SRC,"ref_give.jpg")).convert("RGB").resize((750,1624),Image.LANCZOS)

# ================= 1. 弹窗底板 750x866（面板 707x731 居中） =================
SS=2; W,H=750*SS,866*SS
img=Image.new("RGBA",(W,H),(0,0,0,0))
PX0,PX1=20.5,728.0
PY0,PY1=65.5,795.5      # 参考屏 y447..1177（绘制整体下移2.5px 补偿节点中心）
OX=0; OY=PY0-447        # -381.5
def MX(x): return x+OX
def MY(y): return y+OY+2.5
ox0,oy0,ox1,oy1=PX0*SS,PY0*SS,PX1*SS,PY1*SS
# 外发光（红光，整体较克制，热点/底部更强）
glow=Image.new("RGBA",(W,H),(255,26,52,0)); gd=ImageDraw.Draw(glow)
gd.rounded_rectangle((ox0-1*SS,oy0-1*SS,ox1+1*SS,oy1+1*SS),radius=31*SS,outline=(255,22,48,225),width=5*SS)
glow=glow.filter(ImageFilter.GaussianBlur(5.0*SS))
# 底部/热点局部红光
gd2=ImageDraw.Draw(glow)
for cx,cy,rx,ry in [(374,MY(1177),110,16),(20.5,MY(695),18,45),(727.5,MY(695),18,45),(20.5,MY(1152),16,26),(727.5,MY(1152),16,26)]:
    gd2.ellipse(((cx-rx)*SS,(cy-ry)*SS,(cx+rx)*SS,(cy+ry)*SS),fill=(255,36,60,200))
glow=glow.filter(ImageFilter.GaussianBlur(6*SS))
img.alpha_composite(glow)

# 面板填充
depth,xx,yy=rrect_depth(W,H,(ox0-0.5,oy0-0.5,ox1+0.5,oy1+0.5),31*SS)
alpha=sstep(0,0.8*SS,depth)
py=(yy-oy0)/(oy1-oy0); px=(xx-ox0)/(ox1-ox0)
t=np.clip(py,0,1)
rgb=np.zeros((H,W,3),np.float32)
for c,(a0,a1) in enumerate([(17,14),(5,4),(5,4)]):
    rgb[:,:,c]=a0+(a1-a0)*t
g=np.exp(-(((xx-375*SS)/(190*SS))**2+((yy-(oy0+72*SS))/(62*SS))**2))*0.95
rgb+=g[...,None]*np.array([48,0,6],np.float32)
img.alpha_composite(rgba(rgb,alpha))

# 面板描边（约 2px 亮线：顶部白、上部粉、下部暗红；侧边热点白）
rim=1-sstep(2.0*SS,3.0*SS,depth)
wtop=1-sstep(0.0,0.045,t); wbot=sstep(0.90,1.0,t)
cxfl=np.exp(-((px-0.5)/0.12)**2)
leftm=(px<0.5)
sc_up=np.where(leftm[...,None],np.array([228.,132.,134.],np.float32),np.array([222.,108.,110.],np.float32))
sc_dn=np.where(leftm[...,None],np.array([190.,68.,76.],np.float32),np.array([208.,78.,88.],np.float32))
smix=np.clip((py-0.60)/0.25,0,1)
sidec=sc_up*(1-smix[...,None])+sc_dn*smix[...,None]
prof=0.62+0.38*sstep(0.015,0.17,py)+0.18*sstep(0.80,0.92,py)
sidec=sidec*np.clip(prof,0,1.12)[...,None]
softglow=0.85*np.exp(-((py-0.345)/0.075)**2)
sidec=sidec*(1-softglow[...,None])+np.array([255.,224.,226.],np.float32)*softglow[...,None]
topc=np.array([255.,252.,246.],np.float32)
botp=np.array([255.,152.,154.],np.float32); hotc=np.array([255.,253.,253.],np.float32)
rr=np.zeros((H,W,3),np.float32)
for c in range(3):
    up=sidec[:,:,c]*(1-wtop)+topc[c]*wtop
    low=botp[c]*(1-cxfl)+hotc[c]*cxfl
    rr[:,:,c]=up*(1-wbot)+low*wbot
rgb2=np.clip(rgb*(1-rim[...,None])+rr*rim[...,None],0,255)
img=Image.fromarray(np.dstack([rgb2,np.clip(alpha*255,0,255)]).astype(np.uint8),"RGBA")
# 侧边热点（y≈680-712、1142-1168 亮白粉）：饱和红晕 + 边框内紧贴白芯
gh=Image.new("RGBA",(W,H),(255,24,48,0)); gd=ImageDraw.Draw(gh)
for yc,ry,rx in [(691,32,4.2)]:
    for xc in (ox0,ox1):
        gd.ellipse((xc-rx*SS,MY(yc-ry)*SS,xc+rx*SS,MY(yc+ry)*SS),fill=(255,26,50,255))
        gd.ellipse((xc-rx*2.0*SS,MY(yc-ry*0.78)*SS,xc+rx*2.0*SS,MY(yc+ry*0.78)*SS),fill=(255,22,44,95))
gh=gh.filter(ImageFilter.GaussianBlur(2.2*SS))
img.alpha_composite(gh)
hot=Image.new("RGBA",(W,H),(255,252,248,0)); hd=ImageDraw.Draw(hot)
for ya,yb in [(672,712)]:
    for xa,ins in [(ox0,True),(ox1,False)]:
        if ins: hd.rectangle((xa+0.5*SS,MY(ya)*SS,xa+2.7*SS,MY(yb)*SS),fill=(255,252,248,255))
        else:   hd.rectangle((xa-2.7*SS,MY(ya)*SS,xa-0.5*SS,MY(yb)*SS),fill=(255,252,248,255))
hot=hot.filter(ImageFilter.GaussianBlur(0.7*SS))
img.alpha_composite(hot)

# 内框内容卡：ref x33.5..715.5, y540..1150 -> 图内 y158.5..768.5
ix0,iy0,ix1,iy1=33.5*SS,MY(540)*SS,715.5*SS,MY(1150)*SS
idepth,ixx,iyy=rrect_depth(W,H,(ix0-0.5,iy0-0.5,ix1+0.5,iy1+0.5),18*SS)
ialpha=sstep(0,0.8*SS,idepth)
ty=np.clip((iyy-iy0)/(iy1-iy0),0,1)
ig=np.zeros((H,W,3),np.float32)
for c,(c0,c1) in enumerate([(14,3),(4,1),(4,1)]):
    ig[:,:,c]=c0+(c1-c0)*ty**0.8
# 内框顶部暗红光晕
g2=np.exp(-(ty/0.13)**1.2)
ig+=g2[...,None]*np.array([34,2,5],np.float32)*(0.45+0.55*np.exp(-((ixx-(ix0+ix1)/2)/((ix1-ix0)*0.42))**2))[...,None]
# 内框描边 1.5px
irim=1-sstep(1.6*SS,2.8*SS,idepth)
itop=1-sstep(0.0,0.05,ty)
icx=np.exp(-((ixx-(ix0+ix1)/2)/((ix1-ix0)*0.16))**2)
irgb=np.zeros((H,W,3),np.float32)
itopc=np.array([150.,80.,84.]); isidec=np.array([50.,26.,28.])
for c in range(3):
    topv=itopc[c]*(0.6+0.4*icx)+np.array([190.,120.,122.])[c]*(1-(0.6+0.4*icx))
    irgb[:,:,c]=topv*itop+isidec[c]*(1-itop)
ig2=np.clip(ig*(1-irim[...,None])+irgb*irim[...,None],0,255)
img.alpha_composite(Image.fromarray(np.dstack([ig2,np.clip(ialpha*255,0,255)]).astype(np.uint8),"RGBA"))
# 内框顶中央白亮短线 + 红晕（ref x375：y534..547 红晕，539..542 白芯）
fl=Image.new("RGBA",(W,H),(255,40,64,0)); fd=ImageDraw.Draw(fl)
fd.ellipse(((375-84)*SS,(MY(540)-11)*SS,(375+84)*SS,(MY(540)+11)*SS),fill=(255,44,68,165))
fl=fl.filter(ImageFilter.GaussianBlur(4.2*SS)); img.alpha_composite(fl)
fl2=Image.new("RGBA",(W,H),(255,250,250,0)); fd=ImageDraw.Draw(fl2)
fd.ellipse(((375-64)*SS,(MY(540)-4.6)*SS,(375+64)*SS,(MY(540)+4.6)*SS),fill=(255,84,104,225))
fd.ellipse(((375-34)*SS,(MY(540)-2.8)*SS,(375+34)*SS,(MY(540)+2.8)*SS),fill=(255,255,255,255))
img.alpha_composite(fl2.filter(ImageFilter.GaussianBlur(1.4*SS)))

# 标题两侧菱形+红线（ref 菱形中心 (231.5,492.5)/(522.5,492.5)）
orn=Image.new("RGBA",(W,H),(0,0,0,0)); od=ImageDraw.Draw(orn)
for x0,x1 in [(142,214),(540,612)]:
    od.line((MX(x0)*SS,MY(492.5)*SS,MX(x1)*SS,MY(492.5)*SS),fill=(250,98,106,235),width=int(2.0*SS))
    od.line((MX(x0)*SS,MY(491.9)*SS,MX(x1)*SS,MY(491.9)*SS),fill=(255,200,190,170),width=int(0.8*SS))
for cx in (231.5,522.5):
    diamond(od,MX(cx)*SS,MY(492.5)*SS,22*SS,20*SS,fill=(255,28,48,170))
    diamond(od,MX(cx)*SS,MY(492.5)*SS,17*SS,15.5*SS,fill=(255,46,62,190))
orn=orn.filter(ImageFilter.GaussianBlur(2.0*SS)); img.alpha_composite(orn)
dia=Image.new("RGBA",(W,H),(0,0,0,0)); dd=ImageDraw.Draw(dia)
for cx in (231.5,522.5):
    cX=MX(cx)*SS; cY=MY(492.5)*SS
    diamond(dd,cX,cY,16.5*SS,15.5*SS,(120,2,14,255))
    diamond(dd,cX,cY,14.0*SS,13.1*SS,(252,40,58,255))
    dd.polygon([(cX-14.0*SS,cY),(cX,cY-13.1*SS),(cX+0.4*SS,cY)],fill=(255,104,112,95))
    diamond(dd,cX-1.6*SS,cY+1.6*SS,2.8*SS,2.4*SS,(255,150,150,135))
img.alpha_composite(dia)
# 标题下红晕
lg=Image.new("RGBA",(W,H),(0,0,0,0)); ld=ImageDraw.Draw(lg)
ld.ellipse(((MX(378)-120)*SS,MY(508)*SS,(MX(378)+120)*SS,MY(524)*SS),fill=(255,30,48,90))
img.alpha_composite(lg.filter(ImageFilter.GaussianBlur(6*SS)))
# 顶/底 白色热光（最后叠在描边上）
hot=Image.new("RGBA",(W,H),(255,238,234,0)); hd=ImageDraw.Draw(hot)
hd.ellipse(((375-54)*SS,(PY0-3.2)*SS,(375+54)*SS,(PY0+3.4)*SS),fill=(255,236,230,225))
hd.ellipse(((375-46)*SS,(MY(1174)-3.6)*SS,(375+46)*SS,(MY(1174)+3.4)*SS),fill=(255,232,236,250))
hot=hot.filter(ImageFilter.GaussianBlur(2.0*SS))
img.alpha_composite(hot)
save_asset("ud_panel_give_v17",img.resize((750,866),Image.LANCZOS))

# ================= 2. 赠送金币标题（从效果图取透明金字） =================
crop=REF.crop((280,452,478,516))  # 198x64
arr=np.asarray(crop).astype(np.float32)
lum=arr.max(2)
al=sstep(26,122,lum)
_a8=Image.fromarray(np.clip(al*255,0,255).astype(np.uint8),"L")
_dil=np.asarray(_a8.filter(ImageFilter.MaxFilter(3))).astype(np.float32)/255.0
al=np.maximum(al,_dil*0.60)
rgbc=np.clip(arr*np.array([1.04,1.02,1.0],np.float32),0,255)
title=rgba(rgbc,al)
sh=Image.fromarray(np.dstack([rgbc,np.clip(al*255,0,255)]).astype(np.uint8),"RGBA").filter(ImageFilter.GaussianBlur(0.8))
sh_arr=np.asarray(sh).astype(np.float32); sh_arr[...,3]*=0.42
canvas=Image.new("RGBA",(198,64),(0,0,0,0))
canvas.alpha_composite(Image.fromarray(sh_arr.astype(np.uint8),"RGBA"),(0,1))
canvas.alpha_composite(title)
save_asset("ud_title_give_v17",canvas)

# ================= 3. 关闭圆钮 72x72（圆直径 62） =================
S=4; CW=CH=72; ww=hh=CW*S
dep,cxx,cyy=rrect_depth(ww,hh,(5.5*S,5.5*S,66.5*S,66.5*S),30.5*S)
al=sstep(0,1.2*S,dep)
rr2=np.sqrt((cxx-36*S)**2+(cyy-36*S)**2)/(30.5*S)
fill=np.zeros((hh,ww,3),np.float32)
for c,(c0,c1) in enumerate([(36,10),(15,5),(16,6)]):
    fill[:,:,c]=c0+(c1-c0)*np.clip(rr2,0,1)
rimc=1-sstep(0.5*S,1.9*S,dep)
ang=np.arctan2(cyy-36*S,cxx-36*S)
rim=np.zeros((hh,ww,3),np.float32)
w=(np.sin(ang)+1)/2*0.75+0.25*np.clip(1-rr2,0,1)
for c in range(3):
    top=(238,176,156)[c]; bot=(196,76,76)[c]
    rim[:,:,c]=top*(1-w)+bot*w
fill=fill*(1-rimc[...,None])+rim*rimc[...,None]
cimg=rgba(np.clip(fill,0,255),al)
gl=Image.new("RGBA",(ww,hh),(0,0,0,0)); gd=ImageDraw.Draw(gl)
gd.ellipse((5.5*S,5.5*S,66.5*S,66.5*S),outline=(255,48,68,240),width=int(2.4*S))
gl=gl.filter(ImageFilter.GaussianBlur(2.0*S))
base=Image.new("RGBA",(ww,hh),(0,0,0,0)); base.alpha_composite(gl); base.alpha_composite(cimg)
d=ImageDraw.Draw(base)
for pts in [[(22.5,22.5),(49.5,49.5)],[(49.5,22.5),(22.5,49.5)]]:
    d.line([(pts[0][0]*S,pts[0][1]*S),(pts[1][0]*S,pts[1][1]*S)],fill=(255,232,200,255),width=int(2.9*S))
    d.line([(pts[0][0]*S,pts[0][1]*S),(pts[1][0]*S,pts[1][1]*S)],fill=(255,254,240,255),width=int(1.5*S))
save_asset("ud_close_give_v17",base.resize((CW,CH),Image.LANCZOS))

# ================= 4. 头像框 180x180（默认剪影+渐变环+红光） =================
S=3; AW=180; ww=hh=AW*S; C=90*S; R=80.5*S
yy,xx=np.mgrid[0:hh,0:ww].astype(np.float32)
rr3=np.sqrt((xx-C)**2+(yy-C)**2)
gl=Image.new("RGBA",(ww,hh),(255,36,60,0)); gd=ImageDraw.Draw(gl)
gd.ellipse((C-R,C-R,C+R,C+R),outline=(255,36,58,255),width=int(4.0*S))
gd.ellipse((C-22*S,C+26*S,C+62*S,C+86*S),fill=(255,36,58,120))
gd.ellipse((C+30*S,C+42*S,C+62*S,C+74*S),fill=(255,60,78,130))
gl=gl.filter(ImageFilter.GaussianBlur(3.4*S))
disc_a=sstep(0,1.2*S,(R-rr3))
rad=np.clip(rr3/R,0,1)
drgb=np.zeros((hh,ww,3),np.float32)
for c,(c0,c1) in enumerate([(36,22),(20,12),(14,9)]):
    drgb[:,:,c]=c0+(c1-c0)*rad**1.8
deg=np.degrees(np.arctan2(yy-C,xx-C))
cols=[(255,250,236),(255,252,240),(255,246,224),(255,168,158),(255,96,110),(255,120,128),(255,224,200),(255,250,236)]
ts=np.array([-180.,-120.,-35.,10.,55.,100.,145.,180.]); cs=np.array(cols,np.float32)
ringc=np.zeros((hh,ww,3),np.float32)
for c in range(3): ringc[:,:,c]=np.interp(deg,ts,cs[:,c])
edge=R-rr3
ringw=np.clip(1-np.abs(edge-1.9*S)/(2.1*S),0,1)
drgb=drgb*(1-ringw[...,None])+ringc*ringw[...,None]
img2=rgba(np.clip(drgb,0,255),disc_a*0.98)
base=Image.new("RGBA",(ww,hh),(0,0,0,0)); base.alpha_composite(gl); base.alpha_composite(img2)
# 剪影（平滑头+肩，放大贴合参考）
sil=Image.new("RGBA",(ww,hh),(0,0,0,0)); sdw=ImageDraw.Draw(sil)
col=(67,44,32,255)
sdw.rounded_rectangle((C-21*S,C-54*S,C+21*S,C-5*S),radius=15*S,fill=col)   # 圆角头
sdw.ellipse((C-23.5*S,C-29*S,C-19*S,C-19*S),fill=col)                     # 左耳
sdw.ellipse((C+19*S,C-29*S,C+23.5*S,C-19*S),fill=col)                     # 右耳
sdw.rounded_rectangle((C-10*S,C-14*S,C+10*S,C+4*S),radius=6*S,fill=col)   # 颈
sdw.rounded_rectangle((C-43*S,C+7*S,C+43*S,C+46*S),radius=26*S,fill=col)  # 肩
sil.putalpha(Image.fromarray(np.minimum(np.asarray(sil.split()[3]),np.clip(disc_a*255,0,255).astype(np.uint8))))
sil=sil.filter(ImageFilter.GaussianBlur(0.8*S))
base.alpha_composite(sil)
save_asset("ud_avatar_give_v17",base.resize((AW,AW),Image.LANCZOS))

# ================= 5. 金色大按钮 630x89（固定尺寸） =================
S=3; BW,BH=630,89; ww,hh=BW*S,BH*S
dep,xx,yy=rrect_depth(ww,hh,(1.0*S,1.0*S,(BW-1.0)*S,(BH-1.0)*S),20*S)
al=sstep(0,1.3*S,dep)
t=np.clip(yy/hh,0,1)
stops=[(0.0,(255,244,208)),(0.07,(255,238,196)),(0.22,(248,212,136)),(0.46,(238,182,88)),(0.72,(226,160,72)),(0.88,(218,152,66)),(0.955,(232,178,92)),(1.0,(255,226,156))]
ts=np.array([s[0] for s in stops]); cs=np.array([s[1] for s in stops],np.float32)
g=np.zeros((hh,3),np.float32)
for c in range(3): g[:,c]=np.interp(t[:,0],ts,cs[:,c])
rgb=np.repeat(g[:,None,:],ww,axis=1)
rgb*=(0.95+0.05*(1-np.abs(xx-ww/2)/(ww/2)))[...,None]
# 顶部弧形高光带
hi=np.exp(-((yy-3.0*S)/(3.4*S))**2)*np.exp(-((xx-ww*0.42)/(ww*0.42))**2)*0.16
rgb+=hi[...,None]*np.array([255,253,242],np.float32)
# 底部亮线
bl=np.exp(-((yy-(hh-5.0*S))/(2.2*S))**2)*0.55
rgb+=bl[...,None]*np.array([255,228,160],np.float32)
rim=1-sstep(1.0*S,2.6*S,dep)
wtop=1-sstep(0.0,0.30,yy/hh)
rimc=np.zeros((hh,ww,3),np.float32)
tcs=(255,248,230); bcs=(224,170,92); bcs2=(176,96,40)
for c in range(3):
    tc=tcs[c]; bc=(bcs[c],bcs2[c])[c==2]
    rimc[:,:,c]=bc*(1-wtop)+tc*wtop
rgb=np.clip(rgb*(1-rim[...,None])+rimc*rim[...,None],0,255)
# 外发光（底部中央偏白粉、其余暖金）
gl=Image.new("RGBA",(ww,hh),(0,0,0,0)); gd=ImageDraw.Draw(gl)
gd.rounded_rectangle((2*S,2*S,(BW-2)*S,(BH-2)*S),radius=20*S,outline=(255,170,84,120),width=2*S)
gd.line((ww*0.30,hh-1.5*S,ww*0.70,hh-1.5*S),fill=(255,236,220,180),width=int(2*S))
gl=gl.filter(ImageFilter.GaussianBlur(1.6*S))
base=Image.new("RGBA",(ww,hh),(0,0,0,0)); base.alpha_composite(gl); base.alpha_composite(rgba(rgb,al))
save_asset("ud_btn_gold_give_v17",base.resize((BW,BH),Image.LANCZOS))

# ================= 6. 输入框 452x68 九宫格 =================
S=4; BW,BH=452,68; ww,hh=BW*S,BH*S
dep,xx,yy=rrect_depth(ww,hh,(1.0*S,1.0*S,(BW-1.0)*S,(BH-1.0)*S),17*S)
al=sstep(0,1.3*S,dep)
t=np.clip(yy/hh,0,1)
stops=[(0.0,(70,44,44)),(0.14,(46,28,29)),(0.40,(21,12,13)),(0.70,(10,5,7)),(1.0,(7,3,5))]
ts=np.array([s[0] for s in stops]); cs=np.array([s[1] for s in stops],np.float32)
g=np.zeros((hh,3),np.float32)
for c in range(3): g[:,c]=np.interp(t[:,0],ts,cs[:,c])
rgb=np.repeat(g[:,None,:],ww,axis=1)
hi=np.exp(-((yy-2.5*S)/(3.0*S))**2)*np.exp(-((xx-ww/2)/(ww*0.40))**2)*0.18
rgb+=hi[...,None]*np.array([255,180,170],np.float32)
rim=1-sstep(1.2*S,3.6*S,dep)
wtop=1-sstep(0,0.42,yy/hh)
cxw=np.exp(-((xx-ww/2)/(ww*0.32))**2)
topc=np.array([196.,136.,134.]); sidec=np.array([128.,74.,80.]); botc=np.array([150.,78.,86.])
rr4=np.zeros((hh,ww,3),np.float32)
for c in range(3):
    up=topc[c]*(0.55+0.45*cxw)+sidec[c]*(1-(0.55+0.45*cxw))
    rr4[:,:,c]=up*(1-wtop)+botc[c]*wtop
rgb=np.clip(rgb*(1-rim[...,None])+rr4*rim[...,None],0,255)
save_asset("ud_input_give_v17",rgba(rgb,al).resize((BW,BH),Image.LANCZOS),border=(20,20,22,22))

# ================= 7. 分隔线 632x3（中间亮粉白，两端渐隐） =================
DW,DH=632,3
dx=np.arange(DW,dtype=np.float32); t=np.abs(dx-DW/2)/(DW/2)
al=np.clip(1-t**2.2,0,1)**1.1
al*=(1-sstep(0.90,1.0,t))
ctr=np.exp(-((t)/0.10)**2)
rgbd=np.zeros((DH,DW,3),np.float32)
for c,(end,mid) in enumerate([(255,255),(158,246),(160,246)]):
    rgbd[:,:,c]=end*(1-ctr)+mid*ctr
arr=np.zeros((DH,DW,4),np.float32)
arr[:,:,:3]=np.clip(rgbd,0,255); arr[:,:,3]=al*255
arr[0,:,3]*=0.9; arr[2,:,3]*=0.9
save_asset("ud_divider_give_v17",Image.fromarray(arr.astype(np.uint8),"RGBA"))

json.dump(IDS,open(os.path.join(SRC,"give_ids_v17.json"),"w",encoding="utf-8"),ensure_ascii=False,indent=2)
print("generated",len(IDS["ids"]),"assets")
