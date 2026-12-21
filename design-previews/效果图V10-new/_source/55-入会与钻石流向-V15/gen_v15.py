# -*- coding: utf-8 -*-
"""V15 钻石流向 + 入会申请：按效果图拆切/重绘切图，不整图当底图。"""
import os, json, uuid, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT="/Volumes/SSD/qing"
SRC=os.path.join(ROOT,"design-previews/效果图V10-new/_source/55-入会与钻石流向-V15")
OUT=os.path.join(ROOT,"assets/V10/55-入会与钻石流向-V15")
PREV=os.path.join(ROOT,"design-previews/效果图V10-new/55-入会与钻石流向-V15")
os.makedirs(OUT,exist_ok=True); os.makedirs(PREV,exist_ok=True)
NS=uuid.UUID("6f1e8d1a-4a5b-4c7d-9e8f-20261220c001")
IDS={"ids":{}}
FONT=os.path.join(ROOT,"assets/font/PingFF.ttf")

def uid(name,kind): return str(uuid.uuid5(NS,"v10-clubstone-v15/%s/%s"%(kind,name)))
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
def vgrad(H,y_stops):
    ts=np.array([s[0] for s in y_stops],np.float32); cols=np.array([s[1] for s in y_stops],np.float32)
    t=np.linspace(0,1,H,dtype=np.float32); out=np.zeros((H,3),np.float32)
    for c in range(3): out[:,c]=np.interp(t,ts,cols[:,c])
    return out
def rgba(rgb,a):
    return Image.fromarray(np.dstack([np.clip(rgb,0,255),np.clip(a*255,0,255)]).astype(np.uint8),"RGBA")
def glow_under(img, layer, blur, opacity=1.0):
    gl=layer.filter(ImageFilter.GaussianBlur(blur))
    if opacity!=1.0:
        gl.putalpha(gl.getchannel("A").point(lambda v:int(v*opacity)))
    gl.alpha_composite(img)
    return gl

REF_JOIN=Image.open(os.path.join(SRC,"ref_join.jpg")).convert("RGB").resize((750,1624),Image.LANCZOS)
REF_STONE=Image.open(os.path.join(SRC,"ref_stone.jpg")).convert("RGB").resize((750,1624),Image.LANCZOS)

# ============ 1. 钻石流向全屏背景 ============
W,H=750,1624
yy,xx=np.mgrid[0:H,0:W].astype(np.float32)
rgb=np.zeros((H,W,3),np.float32)
rgb[:,:,0]=3.0; rgb[:,:,1]=0.8; rgb[:,:,2]=1.2
for cx,cy,rad,col,amp in [(735,1520,250,(55,4,9),0.55),(55,1590,220,(30,3,6),0.5),(375,300,380,(6,1,2),0.6)]:
    d=np.sqrt((xx-cx)**2+(yy-cy)**2); g=np.exp(-(d/rad)**2)*amp
    rgb+=g[...,None]*np.array(col,np.float32)
bg=Image.fromarray(np.clip(rgb,0,255).astype(np.uint8),"RGB").convert("RGBA")

def bez_pts(p0,p1,p2,n=200):
    return [((1-t)**2*p0[0]+2*(1-t)*t*p1[0]+t*t*p2[0],(1-t)**2*p0[1]+2*(1-t)*t*p1[1]+t*t*p2[1]) for t in [i/n for i in range(n+1)]]
def draw_neon(base, p0,p1,p2, layers):
    lay=Image.new("RGBA",base.size,(0,0,0,0)); dr=ImageDraw.Draw(lay)
    pts=bez_pts(p0,p1,p2)
    for width,blur,col,op in layers:
        l=Image.new("RGBA",base.size,(0,0,0,0)); d=ImageDraw.Draw(l)
        d.line(pts,fill=col+(op,),width=width,joint="curve")
        if blur: l=l.filter(ImageFilter.GaussianBlur(blur))
        base.alpha_composite(l)
# 右下双弧
draw_neon(bg,(520,1626),(660,1608),(750,1440),[(30,22,(190,14,30),110),(14,10,(232,32,48),185),(6,3,(248,78,90),230),(2,0,(255,165,165),190)])
draw_neon(bg,(-20,1600),(170,1568),(480,1624),[(26,20,(180,12,26),90),(12,9,(228,30,46),160),(5,3,(246,78,92),200),(2,0,(255,158,160),140)])
# 顶部右上扫光（标题栏下方）
draw_neon(bg,(520,118),(680,80),(770,20),[(20,16,(200,16,34),70),(9,7,(235,35,52),120),(3,1,(250,90,100),130)])
save_asset("sw_bg_v15",bg.convert("RGB"))

# ============ 2. 顶栏 / 分节标题（裁自效果图的无拉伸切片） ============
save_asset("sw_topbar_v15",REF_STONE.crop((0,0,750,114)))
save_asset("sw_section_v15",REF_STONE.crop((0,138,750,204)))

# ============ 3. 表头底板 ============
W,H=1420,124
depth,xx,yy=rrect_depth(W,H,(4,4,W-4,H-8),32)
alpha=sstep(0,1.6,depth)
g=vgrad(H,[(0,(64,52,46)),(0.35,(38,29,26)),(0.72,(19,13,12)),(1,(13,9,9))])
rgb=np.repeat(g[:,None,:],W,axis=1).copy()
# 两侧略暗
rgb*= (0.82+0.18*(1-np.abs(xx-W/2)/(W/2)))[...,None]
rim=(1-sstep(2.0,5.6,depth))
wtop=1-sstep(0,80,yy); wbot=sstep(50,124,yy)
red_w=np.clip(wbot*1.0 + (1-wtop)*0.15 + (1-sstep(0,35,yy))*0.05,0,1)
silver=np.array([196.,172.,154.]); red=np.array([255.,46.,62.])
k_top=np.clip(0.55+0.45*(1-np.abs(xx-W/2)/(W/2)),0,1)
bot_boost=1.0+0.5*np.exp(-((xx-W*0.36)/(W*0.16))**2)+0.45*np.exp(-((xx-W*0.965)/(W*0.06))**2)
rim_rgb=np.zeros((H,W,3),np.float32)
for c in range(3): rim_rgb[:,:,c]=silver[c]*(1-red_w)+red[c]*red_w
rim_rgb*=np.where(wbot>0.01,np.clip(bot_boost,1.2,2.5),np.clip(0.72+0.4*k_top,0.7,1.1))[...,None]
rgb=np.clip(rgb*(1-rim[...,None])+rim_rgb*rim[...,None],0,255)
img=rgba(rgb,alpha)
# 外发光(底部红)
gl=Image.new("RGBA",(W,H),(0,0,0,0)); gd=ImageDraw.Draw(gl)
gd.rounded_rectangle((12,H-26,W-12,H-9),radius=12,fill=(252,40,58,235))
img=glow_under(img,gl,12,0.95)
img.alpha_composite(glow_under(Image.new("RGBA",(W,H),(0,0,0,0)),gl,3,0.85))
# 烘焙列分隔
dr=ImageDraw.Draw(img)
for dx in (356,737,1095):
    for y in range(38,86):
        a=int(110*(1-abs(y-62)/34)**0.7)
        dr.line((dx-1,y,dx+1,y),fill=(160,145,135,a))
save_asset("sw_head_v15",img,border=(52,52,52,52))

# ============ 4. 列表行底板（九宫格，圆角/左右不变形） ============
W,H=1420,164
depth,xx,yy=rrect_depth(W,H,(6,8,W-6,H-12),46)
alpha=sstep(0,1.8,depth)
g=vgrad(H,[(0,(78,64,54)),(0.22,(52,41,35)),(0.6,(30,22,20)),(1,(17,11,11))])
rgb=np.repeat(g[:,None,:],W,axis=1).copy()
rgb*= (0.88+0.12*(1-np.abs(xx-W/2)/(W/2)))[...,None]
rim=(1-sstep(2.2,6.0,depth))
wtop=1-sstep(0,90,yy)
wbot=sstep(80,H,yy)
wleft=1-sstep(0,60,xx); wright=sstep(W-70,W,xx)
red_w=np.clip(wbot*0.98 + wright*0.62*(1-wtop) + wleft*0.28*(1-wtop) + 0.08,0,1)
silver=np.array([196.,174.,158.]); red=np.array([255.,42.,58.])
bright=1.0+0.25*np.exp(-((xx-W*0.08)/(W*0.2))**2)
rnb=1.0+0.9*np.exp(-((xx-W*0.95)/(W*0.1))**2)+1.15*np.exp(-((yy-H+8)/(H*0.28))**2)*np.exp(-((xx-W*0.93)/(W*0.13))**2)
rim_rgb=np.zeros((H,W,3),np.float32)
for c in range(3): rim_rgb[:,:,c]=silver[c]*(1-red_w)+red[c]*red_w
rim_rgb*=np.clip(bright*(0.72+0.3*(1-wtop))+rnb*wbot,0.7,3.0)[...,None]
rgb=np.clip(rgb*(1-rim[...,None])+rim_rgb*rim[...,None],0,255)
img=rgba(rgb,alpha)
# 右下外发光
gl=Image.new("RGBA",(W,H),(0,0,0,0)); gd=ImageDraw.Draw(gl)
gd.line((W-320,H-15,W-34,H-15),fill=(252,42,60,210),width=7)
gd.line((W-28,H-30,W-17,H-92),fill=(252,42,60,170),width=5)
img.alpha_composite(gl.filter(ImageFilter.GaussianBlur(12)))
img.alpha_composite(gl.filter(ImageFilter.GaussianBlur(3)))
# 底部细霓虹中段
gl2=Image.new("RGBA",(W,H),(0,0,0,0)); g2=ImageDraw.Draw(gl2)
g2.line((70,H-18,W-160,H-18),fill=(210,28,44,120),width=3)
img.alpha_composite(gl2.filter(ImageFilter.GaussianBlur(2)))
# 烘焙列分隔（位置与表头一致）
dr=ImageDraw.Draw(img)
for dx in (356,737,1095):
    for y in range(40,132):
        a=int(125*(1-abs(y-86)/46)**0.7)
        dr.line((dx-1,y,dx+1,y),fill=(165,152,144,a))
save_asset("sw_row_v15",img,border=(70,70,70,70))

# ============ 5. 图标 ============
def make_ring_icon(name, kind):
    S=92
    yy,xx=np.mgrid[0:S,0:S].astype(np.float32)
    cx=cy=S/2.0; r=np.sqrt((xx-cx)**2+(yy-cy)**2)
    out=np.zeros((S,S,4),np.float32)
    gold=np.array([255.,224.,150.])[None,None,:]*(1-0.45*sstep(30,88,yy))[...,None]+np.array([235.,150.,54.])[None,None,:]*(0.45*sstep(30,88,yy))[...,None]
    # 外环
    ring=np.clip((r-31.5)/1.2,0,1)*np.clip((40.5-r)/1.2,0,1)
    # 可做渐变透明度
    a=ring
    # 中心菱形（带方孔）
    dx=np.abs(xx-cx); dy=np.abs(yy-cy)
    dia=dx+dy
    body=np.clip((23.5-dia)/1.0,0,1)
    hole=np.clip((8.0-dia)/1.0,0,1)
    aa=np.maximum(a,body*(1-hole))
    # 阴影
    sh=np.clip((42.5-r)/3.0,0,1)*0.35
    # combine
    a2=np.maximum(aa,sh)
    rgb=np.broadcast_to(gold,(S,S,3)).copy()
    rgb*= (0.72+0.28*(1-np.abs(xx-cx)/46))[...,None]
    out[:,:,:3]=rgb; out[:,:,3]=a2*255
    img=Image.fromarray(np.clip(out,0,255).astype(np.uint8),"RGBA")
    # 用滤镜柔化边缘
    img=img.filter(ImageFilter.GaussianBlur(0.6))
    save_asset(name,img)
make_ring_icon("sw_icon_out_v15","out")
make_ring_icon("sw_icon_game_v15","game")

# ============ 6. 分页 ============
def make_pg_btn(name, kind):
    W,H=144,124
    # 底板
    img=Image.new("RGBA",(W,H),(0,0,0,0))
    gl=Image.new("RGBA",(W,H),(0,0,0,0)); gd=ImageDraw.Draw(gl)
    gd.rounded_rectangle((12,64,W-12,H-18),radius=28,fill=(245,40,58,175))
    img.alpha_composite(gl.filter(ImageFilter.GaussianBlur(10)))
    base=Image.new("RGBA",(W,H),(0,0,0,0))
    depth,xx,yy=rrect_depth(W,H,(10,8,W-10,H-16),34)
    alpha=sstep(0,1.5,depth)
    g=vgrad(H,[(0,(58,43,38)),(0.35,(30,19,18)),(0.75,(16,10,10)),(1,(13,8,8))])
    rgb=np.repeat(g[:,None,:],W,axis=1).copy()
    rim=(1-sstep(1.3,3.4,depth))
    wtop=1-sstep(0,62,yy); wbot=sstep(62,H,yy)
    red_w=np.clip(wbot*0.95+0.18,0,1)
    silver=np.array([224.,202.,188.]); red=np.array([255.,58.,74.])
    rr=np.zeros((H,W,3),np.float32)
    for c in range(3): rr[:,:,c]=silver[c]*(1-red_w)+red[c]*red_w
    rr*=np.clip(0.8+0.3*wtop+0.55*wbot,0.8,1.45)[...,None]
    rgb=np.clip(rgb*(1-rim[...,None])+rr*rim[...,None],0,255)
    base=rgba(rgb,alpha)
    img.alpha_composite(base)
    # 箭头
    dr=ImageDraw.Draw(img)
    gold=(255,214,138,255); shadow=(70,25,14,190); col2=(255,236,182,255)
    def chev(cx,cy,dir,w=9,h=20,sw=7):
        pts=[(cx-dir*w,cy-h),(cx+dir*w*0.35,cy),(cx-dir*w,cy+h)]
        dr.line(pts,fill=shadow,width=sw+2,joint="curve")
        dr.line(pts,fill=gold,width=sw,joint="curve")
        dr.line([(pts[0][0]+1,pts[0][1]+1),(pts[1][0]+1,pts[1][1]+1)],fill=col2,width=2)
    cy=(8+H-16)//2+1
    if kind=="first":
        chev(54,cy,-1); chev(76,cy,-1)
    elif kind=="prev":
        chev(72,cy,-1)
    elif kind=="next":
        chev(72,cy,1)
    else:
        chev(68,cy,1); chev(90,cy,1)
    img=img.resize((W,H),Image.LANCZOS)
    save_asset(name,img)
for k in ("first","prev","next","last"): make_pg_btn("sw_pg_%s_v15"%k,k)

def make_pill():
    W,H=344,132
    img=Image.new("RGBA",(W,H),(0,0,0,0))
    depth,xx,yy=rrect_depth(W,H,(8,6,W-8,H-10),56)
    alpha=sstep(0,1.6,depth)
    g=vgrad(H,[(0,(255,230,158)),(0.28,(255,203,116)),(0.62,(249,172,80)),(1,(244,153,58))])
    rgb=np.repeat(g[:,None,:],W,axis=1).copy()
    # 两侧略暗带立体感
    rgb*= (0.9+0.1*(1-np.abs(xx-W/2)/(W/2)))[...,None]
    rim=(1-sstep(1.2,3.4,depth))
    wtop=1-sstep(0,26,yy); wbot=sstep(H-36,H,yy)
    hi=np.array([255.,247.,214.]); lo=np.array([255.,224.,150.])
    rr=np.zeros((H,W,3),np.float32)
    for c in range(3): rr[:,:,c]=lo[c]*(1-wtop)+hi[c]*wtop
    rgb=np.clip(rgb*(1-rim[...,None]*0.75)+rr*rim[...,None]*0.75,0,255)
    base=rgba(rgb,alpha)
    # 外发光淡金
    gl=Image.new("RGBA",(W,H),(0,0,0,0)); gd=ImageDraw.Draw(gl)
    gd.rounded_rectangle((12,24,W-12,H-24),radius=50,fill=(255,190,90,80))
    img.alpha_composite(gl.filter(ImageFilter.GaussianBlur(8)))
    img.alpha_composite(base)
    save_asset("sw_pg_pill_v15",img)
make_pill()

# ============ 7. 入会申请弹窗面板/头部/按钮/关闭/列表底 ============
W,H=1420,1816
depth,xx,yy=rrect_depth(W,H,(4,4,W-4,H-4),54)
alpha=sstep(0,1.8,depth)
t=yy/H
rgb=np.zeros((H,W,3),np.float32)
for c in range(3):
    rgb[:,:,c]=np.where(t<0.28,15+(7-15)*(t/0.28),np.where(t<0.72,7+(5-7)*((t-0.28)/0.44),5+(8-5)*((t-0.72)/0.28)))
# 底部两个角落的暗红氛围光（不要铺满整条底边）
for cx,cy,rad,col,amp in [(175,H-60,300,(82,6,13),0.36),(W-175,H-60,300,(78,6,12),0.30)]:
    g=np.exp(-(((xx-cx)/rad)**2+((yy-cy)/(rad*0.8))**2))*amp
    rgb+=g[...,None]*np.array(col,np.float32)
rgb*= (1-0.30*(1-sstep(0,18,depth)))[...,None]
rim=1-sstep(2.2,5.4,depth)
w_top=1-sstep(0,180,yy)
w_bot=sstep(H-150,H,yy)
w_side=np.minimum(sstep(80,0,xx),sstep(W-80,W,xx))  # 距左右边越近越大
side_red=0.48+sstep(H-620,H,yy)*0.4
corner=np.exp(-((xx-110)/260)**2)+np.exp(-((xx-(W-110))/260)**2)
red_w=np.clip(w_bot*(0.72+0.28*corner)*0.95 + w_side*side_red + (1-w_top)*0.10,0,1)
silver=np.array([196.,162.,154.]); red=np.array([255.,54.,70.])
k=np.clip(0.62+0.34*w_bot+0.28*w_bot*corner+0.15*(1-w_top),0.55,1.55)
rim_rgb=np.zeros((H,W,3),np.float32)
for c in range(3): rim_rgb[:,:,c]=(silver[c]*(1-red_w)+red[c]*red_w)*k
rgb=np.clip(rgb*(1-rim[...,None])+rim_rgb*rim[...,None],0,255)
img=rgba(rgb,alpha)
# 外发光只在底部两角
gl=Image.new("RGBA",(W,H),(0,0,0,0)); gd=ImageDraw.Draw(gl)
gd.ellipse((50,H-100,290,H-4),fill=(245,38,58,175))
gd.ellipse((W-290,H-100,W-50,H-4),fill=(245,38,58,170))
img2=Image.new("RGBA",(W,H),(0,0,0,0)); img2.alpha_composite(gl.filter(ImageFilter.GaussianBlur(22))); img2.alpha_composite(img)
# 左下小弧线
arc=Image.new("RGBA",(W,H),(0,0,0,0)); ad=ImageDraw.Draw(arc)
pts=bez_pts((70,H-70),(150,H-28),(330,H-12),120)
ad.line(pts,fill=(255,120,130,105),width=3); img2.alpha_composite(arc.filter(ImageFilter.GaussianBlur(1.5)))
save_asset("club_panel_v15",img2,border=(150,150,150,150))

# --- 头部底板 + 标题 ---
crop=REF_JOIN.crop((24,338,726,414)).resize((1400,152),Image.LANCZOS)
arr=np.asarray(crop).astype(np.float32).copy()
# 1) 擦除标题文字区域 raw x 528..880, y 10..136 (留出 diamond 之外)
x0,x1,y0,y1=520,884,8,140
for y in range(y0,y1):
    l=arr[y,x0-6]; r=arr[y,x1+6]
    for x in range(x0,x1):
        u=(x-x0)/(x1-x0)
        # 上方更暗，底部带红光
        arr[y,x]=l*(1-u)+r*u
# 边界羽化，避免硬边
for y in range(y0-8,y1+8):
    for x in list(range(x0-10,x0+8))+list(range(x1-8,x1+10)):
        if 0<=x<1400:
            yy2=np.clip(y,0,151); xx2=x0-12 if x<x0 else x1+12
            u=np.clip((x-(x0-10))/18,0,1) if x<x0 else np.clip(((x1+10)-x)/18,0,1)
            arr[y,x]=arr[y,xx2]*u+arr[y,x]*(1-u)
# 2) 擦除右上关闭按钮区域 (raw x 1215..1390, y 4..150)
cx0,cx1,cy0,cy1=1206,1396,2,150
for y in range(cy0,cy1):
    src=arr[y,1180]
    for x in range(cx0,cx1):
        u=np.clip((x-cx0)/26,0,1)*np.clip((cx1-x)/26,0,1)*np.clip((y-cy0)/16,0,1)*np.clip((cy1-y)/16,0,1)
        arr[y,x]=src*u+arr[y,x]*(1-u)
head=Image.fromarray(np.clip(arr,0,255).astype(np.uint8),"RGB")
save_asset("club_head_v15",head)

# 标题：入会申请（从效果图提取金色字形透明图层）
tc=REF_JOIN.crop((285,341,468,410)).convert("RGB")
ta=np.asarray(tc).astype(np.float32)
lum=ta.max(axis=2)
al=np.clip((lum-36)/120.0,0,1)
# 只保留高亮字形像素，边缘柔化
ti=np.dstack([ta,np.clip(al*255,0,255)]).astype(np.uint8)
timg=Image.fromarray(ti,"RGBA")
bbox=timg.getbbox(); timg=timg.crop(bbox)
timg=timg.resize((timg.width*2,timg.height*2),Image.LANCZOS)
save_asset("club_title_join_v15",timg)

def make_title(name,text):
    fs=84
    f=ImageFont.truetype(FONT,fs)
    tmp=Image.new("RGBA",(20,20),(0,0,0,0)); d=ImageDraw.Draw(tmp)
    bb=d.textbbox((0,0),text,font=f,stroke_width=1)
    w=bb[2]-bb[0]+24; h=bb[3]-bb[1]+24
    mask=Image.new("L",(w,h),0); md=ImageDraw.Draw(mask)
    md.text((12-bb[0],12-bb[1]),text,font=f,fill=255,stroke_width=1,stroke_fill=255)
    ma=np.asarray(mask).astype(np.float32)/255.0
    yy2=np.mgrid[0:h,0:w][0].astype(np.float32)
    tn=np.clip((yy2-10)/(h-20),0,1)
    top=np.array([255.,244.,208.]); mid=np.array([248.,208.,140.]); bot=np.array([190.,132.,72.])
    g=np.where(tn[...,None]<0.55,top+(mid-top)*(tn[...,None]/0.55),mid+(bot-mid)*((tn[...,None]-0.55)/0.45))
    # 暗影
    sh=mask.filter(ImageFilter.GaussianBlur(2))
    shn=np.asarray(sh).astype(np.float32)/255.0
    out=np.zeros((h,w,4),np.float32)
    out[:,:,:3]=g; out[:,:,3]=ma*255
    res=Image.fromarray(np.clip(out,0,255).astype(np.uint8),"RGBA")
    save_asset(name,res)
make_title("club_title_union_v15","入盟申请")
make_title("club_title_allies_v15","盟友管理")

# --- 关闭按钮 ---
W=H=120
img=Image.new("RGBA",(W,H),(0,0,0,0))
depth,xx,yy=rrect_depth(W,H,(8,8,W-8,H-8),52)
depth=np.minimum(depth,55-np.sqrt((xx-60)**2+(yy-60)**2))  # 圆形覆盖
depth=55-np.sqrt((xx-60)**2+(yy-60)**2)
alpha=sstep(0,1.5,depth)
g=vgrad(H,[(0,(74,55,48)),(0.4,(38,24,22)),(1,(18,10,10))])
rgb=np.repeat(g[:,None,:],W,axis=1).copy()
rim=(1-sstep(1.2,3.2,depth)); wtop=1-sstep(0,62,yy)
silver=np.array([235.,205.,188.]); red=np.array([255.,78.,92.])
rr=np.zeros((H,W,3),np.float32)
for c in range(3): rr[:,:,c]=silver[c]*(1-(1-wtop)*0.8)+red[c]*((1-wtop)*0.8)
rr*=np.clip(0.8+0.5*wtop,0.8,1.3)[...,None]
rgb=np.clip(rgb*(1-rim[...,None])+rr*rim[...,None],0,255)
img=rgba(rgb,alpha)
dr=ImageDraw.Draw(img)
for pts in [[(46,46),(74,74)],[(74,46),(46,74)]]:
    dr.line(pts,fill=(88,46,26,190),width=8,joint="curve")
    dr.line(pts,fill=(255,226,160,255),width=5,joint="curve")
save_asset("club_close_v15",img)

# --- 按钮 pill 九宫格（1x 设计像素：满圆胶囊 + 下缘红内发光 + 香槟粉白边 + 底部红光） ---
def make_club_btn(name,W,H,bt,bb,bl,br,bottom_pad=3.2):
    SS=4; WW,HH=W*SS,H*SS
    top=0.6*SS; bot=HH-bottom_pad*SS
    xl=0.5*SS; xr=WW-0.5*SS
    r=(bot-top)/2.0
    rect=(xl,top,xr,bot)
    depth,xx,yy=rrect_depth(WW,HH,rect,r)
    alpha=sstep(0,1.4,depth)
    # 内部纵向渐变（对照效果图取色：顶部暖棕黑 → 近黑 → 下缘酒红亮线）
    stops=[(0.0,(118,58,56)),(0.03,(82,45,46)),(0.07,(62,35,35)),(0.13,(47,24,24)),(0.21,(36,17,16)),
           (0.30,(24,9,7)),(0.40,(19,5,3)),(0.55,(17,5,2)),(0.68,(14,4,2)),(0.77,(11,3,2)),
           (0.80,(16,1,2)),(0.83,(27,1,3)),(0.87,(47,3,5)),(0.90,(76,7,11)),(0.93,(132,13,21)),
           (0.955,(205,32,46)),(0.975,(246,86,90)),(0.992,(196,58,64))]
    t_all=np.clip((yy-top)/(bot-top),0,1)
    ts=np.array([a[0] for a in stops],np.float32); cols=np.array([a[1] for a in stops],np.float32)
    g=np.zeros((HH,3),np.float32)
    for c in range(3): g[:,c]=np.interp(t_all[:,0],ts,cols[:,c])
    rgb=np.repeat(g[:,None,:],WW,axis=1).copy()
    # 两侧下部内红光（贴近侧边圆角）
    side=np.exp(-(depth/(5.5*SS))**2)*sstep(0.55,0.98,t_all)
    rgb+=side[...,None]*np.array([130,10,18],np.float32)
    # 顶部中央一点暖光
    ts_=np.exp(-((yy-top)/(HH*0.07))**2)*np.exp(-((xx-WW/2)/(WW*0.32))**2)*0.18
    rgb+=ts_[...,None]*np.array([255,160,130],np.float32)
    rgb=np.clip(rgb,0,255)
    base=rgba(rgb,alpha)
    # 底部外侧红光晕（在胶囊下沿，柔和扩散）
    halo=Image.new("RGBA",(WW,HH),(0,0,0,0)); hd=ImageDraw.Draw(halo)
    hd.ellipse((WW*0.10,bot-2.6*SS,WW*0.90,bot+1.6*SS),fill=(255,34,58,240))
    hd.ellipse((WW*0.26,bot-1.6*SS,WW*0.74,bot+1.1*SS),fill=(255,125,118,215))
    halo=halo.filter(ImageFilter.GaussianBlur(1.5*SS))
    img=Image.new("RGBA",(WW,HH),(0,0,0,0)); img.alpha_composite(halo); img.alpha_composite(base)
    # 描边：上缘香槟粉白、侧面暖棕红、下缘红→中心粉白高光
    rim=(1-sstep(0.5*SS,1.85*SS,depth))
    wtop=1-sstep(top,bot*0.72,yy)
    wbot=sstep(bot-2.2*SS,bot-0.4*SS,yy)
    cxw=np.exp(-((xx-WW/2)/(WW*0.245))**2)
    warm=np.array([255.,205.,195.],np.float32)
    dim=np.array([170.,72.,64.],np.float32)
    redb=np.array([250.,98.,102.],np.float32)
    hot=np.array([253.,224.,218.],np.float32)
    rr=np.zeros((HH,WW,3),np.float32)
    for c in range(3):
        upper=warm[c]*(0.66+0.34*cxw)+dim[c]*(1-(0.66+0.34*cxw))
        lower=redb[c]*(1-cxw*0.85)+hot[c]*(cxw*0.85)
        rr[:,:,c]=upper*(1-wbot)+lower*wbot
    rr*=np.clip(0.86+0.22*wtop*(0.5+0.5*cxw)+0.16*wbot,0.8,1.18)[...,None]
    img.alpha_composite(rgba(np.clip(rr,0,255),rim*alpha))
    out=img.resize((W,H),Image.LANCZOS)
    save_asset(name,out,border=(bt,bb,bl,br))
make_club_btn("club_btn_pill_v15",216,62,30,32,36,36,3.4)
make_club_btn("club_btn_small_v15",202,55,26,29,31,31,3.0)

# --- 列表底框 ---
W,H=1328,996
depth,xx,yy=rrect_depth(W,H,(4,4,W-4,H-4),44)
alpha=sstep(0,1.5,depth)
g=vgrad(H,[(0,(16,8,10)),(0.5,(8,4,5)),(1,(9,4,5))])
rgb=np.repeat(g[:,None,:],W,axis=1).copy()
rgb*= (0.9+0.1*(1-np.abs(xx-W/2)/(W/2)))[...,None]
rim=(1-sstep(2.0,4.8,depth))
wtop=1-sstep(0,90,yy)
col=np.array([122.,50.,46.])
rr=np.broadcast_to(col,(H,W,3)).copy()
rr=np.clip(rr*(0.5+0.35*wtop)[...,None],0,255)
rgb=np.clip(rgb*(1-rim[...,None]*0.9)+rr*rim[...,None]*0.9,0,255)
save_asset("club_list_bg_v15",rgba(rgb,alpha),border=(72,72,72,72))

json.dump(IDS,open(os.path.join(SRC,"clubstone_ids_v15.json"),"w",encoding="utf-8"),ensure_ascii=False,indent=1)
print("generated",len(IDS["ids"]),"assets")
