# -*- coding: utf-8 -*-
import os, sys, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
SRC='/Volumes/SSD/qing/design-previews/效果图V10-new/_source'
sys.path.insert(0, SRC)
import v10_redraw_utils as u
u.S = 1.44
S = u.S
ROOT=u.ROOT
from v10_redraw_utils import canvas, vgrad, comp_panel, text_on, diamond, radial_glow, FONT

XINGKAI = "/System/Library/AssetsV2/com_apple_MobileAsset_Font8/13b8ce423f920875b28b551f9406bf1014e0a656.asset/AssetData/Xingkai.ttc"
ARIAL_UNI = "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"
AV_DIR = os.path.join(ROOT,'assets/resources/avatars')
TABLE_BG = os.path.join(ROOT,'design-previews/效果图V10-new/18-桌面元素重设计/01-桌面元素-实机效果.png')
OUT = '/Volumes/SSD/qing/design-previews/效果图V10-new/40-实时战绩V10/04-实时战绩V11-效果图.png'

GOLD=[(0.0,(255,248,226)),(0.30,(248,216,158)),(0.58,(212,162,94)),(0.82,(246,208,148)),(1.0,(178,120,60))]
CREAM=[(0.0,(255,245,228)),(0.55,(240,221,190)),(1.0,(208,182,142))]

# ---------------- background ----------------
def build_bg(W=750,H=1624):
    cv = Image.new('RGBA',(int(round(W*S)),int(round(H*S))),(4,7,10,255))
    b = Image.open(TABLE_BG).convert('RGB').resize(cv.size, Image.LANCZOS)
    b = b.filter(ImageFilter.GaussianBlur(0.8*S))
    arr = np.asarray(b,dtype=np.float32)/255.0
    # 深色压低，保留牌桌与玩家轮廓
    arr = arr * 0.68
    # 冷黑压暗 + 保留红桌微光
    tint = arr[...,0]*0.78 + arr[...,1]*0.10 + arr[...,2]*0.12
    out = np.stack([arr[...,0]*0.80 + tint*0.16, arr[...,1]*0.86 + tint*0.10, arr[...,2]*0.96 + tint*0.12],axis=-1)
    b = Image.fromarray(np.clip(out*255,0,255).astype(np.uint8),'RGB').convert('RGBA')
    cv.alpha_composite(b)
    # 全屏暗幕
    veil = Image.new('RGBA',cv.size,(2,5,9,55))
    cv.alpha_composite(veil)
    return cv

# ---------------- panel ----------------
def build_panel(cv):
    PW0,PH0 = 16,30
    PW,PH = 581,1504
    stops=[(0.0,(15,13,15,198)),(0.35,(10,9,11,182)),(0.70,(9,8,10,180)),(1.0,(17,10,12,198))]
    border=[(0.0,(250,222,178,235)),(0.25,(206,160,104,200)),(0.55,(140,100,66,180)),
            (0.82,(226,150,104,215)),(1.0,(255,190,140,240))]
    comp_panel(cv,(PW0,PH0,PW0+PW,PH0+PH),28,stops,border_stops=border,bw=1.5,top_hi=True,
               outer_glow=((176,30,30),120,5),shadow=True)
    # 内侧细线
    lay=Image.new('RGBA',cv.size,(0,0,0,0)); d=ImageDraw.Draw(lay)
    d.rounded_rectangle(((PW0+5)*S,(PH0+5)*S,(PW0+PW-5)*S,(PH0+PH-5)*S),24*S,outline=(232,196,146,30),width=max(1,int(0.8*S)))
    cv.alpha_composite(lay)
    # 顶部红光 / 底部红光 / 右下斜楔
    radial_glow(cv,PW0+PW/2,PH0+6,210,46,(150,24,24),78)
    radial_glow(cv,PW0+PW*0.45,PH0+PH-8,230,42,(176,36,30),112)
    u.clip_layer(cv,lambda dr: dr.polygon([((PW0+PW-300)*S,(PH0+PH)*S),((PW0+PW)*S,(PH0+PH-200)*S),((PW0+PW)*S,(PH0+PH)*S)],fill=(126,18,24,34)),mask_rrect=(PW0,PH0,PW0+PW,PH0+PH,28))
    # 底部流光
    lay=Image.new('RGBA',cv.size,(0,0,0,0)); d=ImageDraw.Draw(lay)
    d.line([((PW0+PW-320)*S,(PH0+PH-16)*S),((PW0+PW-14)*S,(PH0+PH-160)*S)],fill=(196,42,34,92),width=int(2.2*S))
    cv.alpha_composite(lay.filter(ImageFilter.GaussianBlur(3*S)))
    return PW0,PH0,PW,PH

# ---------------- title ----------------
def build_title(cv,cx,cy):
    txt="实时战绩"
    f=ImageFont.truetype(XINGKAI,int(62*S))
    tw=f.getlength(txt)/S
    # 底部红光与细线
    radial_glow(cv,cx,cy+31,150,15,(255,72,42),170)
    lay=Image.new('RGBA',cv.size,(0,0,0,0)); d=ImageDraw.Draw(lay)
    d.line([(cx-105)*S,(cy+30)*S,(cx+105)*S,(cy+30)*S],fill=(255,112,64,255),width=int(1.9*S))
    cv.alpha_composite(lay.filter(ImageFilter.GaussianBlur(1.1*S)))
    lay=Image.new('RGBA',cv.size,(0,0,0,0)); d=ImageDraw.Draw(lay)
    d.line([(cx-72)*S,(cy+29.4)*S,(cx+72)*S,(cy+29.4)*S],fill=(255,214,160,255),width=int(1.0*S))
    cv.alpha_composite(lay.filter(ImageFilter.GaussianBlur(0.25*S)))
    # 两侧黑桃 + 渐隐线 + 菱形
    sp_off=tw/2+27
    fsp=ImageFont.truetype(ARIAL_UNI,int(34*S))
    lay=Image.new('RGBA',cv.size,(0,0,0,0)); d=ImageDraw.Draw(lay)
    for sgn in (-1,1):
        sx=cx+sgn*sp_off
        d.text((sx*S,(cy-3)*S),"♠",font=fsp,fill=(246,224,186,255),anchor='mm',stroke_width=max(1,int(0.6*S)),stroke_fill=(66,24,16,255))
        # 外侧横线 + 菱形
        x_start=sx+sgn*24; x_end=cx+sgn*255
        steps=100
        for k in range(steps):
            t0=k/steps; t1=(k+1)/steps
            xa=x_start+(x_end-x_start)*t0; xb=x_start+(x_end-x_start)*t1
            a=int(130*(1-t0*0.75))
            d.line([(xa*S,cy*S),(xb*S,cy*S)],fill=(212,184,140,a),width=max(1,int(0.9*S)))
        diamond(cv,cx+sgn*(sp_off+20),cy,3.2,(226,196,148,190))
    cv.alpha_composite(lay)
    # 标题字：立体投影 + 金色渐变
    tx=(cx*S)-tw/2*S; ty=(cy-2)*S
    mask=Image.new('L',cv.size,0); md=ImageDraw.Draw(mask)
    md.text((tx,ty),txt,font=f,fill=255,anchor='lm')
    sh=Image.new('RGBA',cv.size,(0,0,0,0)); sd=ImageDraw.Draw(sh)
    for off in [(2.0,3.2),(1.4,2.4),(0.7,1.4)]:
        sd.text((tx+off[0]*S,ty+off[1]*S),txt,font=f,fill=(28,8,8,235),anchor='lm',stroke_width=max(1,int(1.2*S)),stroke_fill=(28,8,8,235))
    cv.alpha_composite(sh.filter(ImageFilter.GaussianBlur(0.7*S)))
    grad=vgrad(cv.width,cv.height,GOLD)
    gl=Image.new('RGBA',cv.size,(0,0,0,0)); gl.paste(grad,(0,0))
    edge=mask.filter(ImageFilter.MaxFilter(3))
    ed=Image.new('RGBA',cv.size,(78,40,18,255))
    ed.putalpha(edge)
    cv.alpha_composite(ed)
    gl.putalpha(mask); cv.alpha_composite(gl)
    hi=Image.new('RGBA',cv.size,(0,0,0,0)); hd=ImageDraw.Draw(hi)
    hd.text((tx-0.5*S,ty-1.0*S),txt,font=f,fill=(255,252,236,155),anchor='lm')
    hi.putalpha(Image.fromarray((np.array(hi.getchannel('A'),dtype=np.float32)*np.array(mask,dtype=np.float32)/255.0).astype(np.uint8)))
    cv.alpha_composite(hi)

# ---------------- close ----------------
def build_close(cv,cx,cy,r=22):
    radial_glow(cv,cx,cy,r*1.35,r*1.35,(196,42,36),90)
    lay=Image.new('RGBA',cv.size,(0,0,0,0)); d=ImageDraw.Draw(lay)
    d.ellipse(((cx-r)*S,(cy-r)*S,(cx+r)*S,(cy+r)*S),fill=(20,11,12,250))
    cv.alpha_composite(lay)
    lay=Image.new('RGBA',cv.size,(0,0,0,0)); d=ImageDraw.Draw(lay)
    d.ellipse(((cx-r)*S,(cy-r)*S,(cx+r)*S,(cy+r)*S),outline=(238,194,146,255),width=max(2,int(1.7*S)))
    d.arc(((cx-r+3)*S,(cy-r+3)*S,(cx+r-3)*S,(cy+r-3)*S),190,330,fill=(255,244,220,240),width=max(1,int(1.0*S)))
    k=r*0.42
    d.line([((cx-k)*S,(cy-k)*S),((cx+k)*S,(cy+k)*S)],fill=(248,224,186,255),width=max(2,int(2.0*S)))
    d.line([((cx+k)*S,(cy-k)*S),((cx-k)*S,(cy+k)*S)],fill=(248,224,186,255),width=max(2,int(2.0*S)))
    cv.alpha_composite(lay)

# ---------------- reusable rounded helpers ----------------
def shadow_rrect(cv,box,radius,blur,color,off=(0,2)):
    x0,y0,x1,y1=box
    lay=Image.new('RGBA',cv.size,(0,0,0,0)); d=ImageDraw.Draw(lay)
    d.rounded_rectangle(((x0+off[0])*S,(y0+off[1])*S,(x1+off[0])*S,(y1+off[1])*S),int(radius*S),fill=color)
    cv.alpha_composite(lay.filter(ImageFilter.GaussianBlur(blur*S)))

def rounded_grad(cv,box,radius,stops,border=None,bw=1.2,shadow=True,inner_hi=True):
    x0,y0,x1,y1=box
    if shadow: shadow_rrect(cv,box,radius,5,(0,0,0,110),(0,2))
    px0,py0,px1,py1=int(x0*S),int(y0*S),int(x1*S),int(y1*S)
    w,h=px1-px0,py1-py0
    m=Image.new('L',(w,h),0); ImageDraw.Draw(m).rounded_rectangle((0,0,w-1,h-1),int(radius*S),fill=255)
    layer=Image.new('RGBA',(w,h),(0,0,0,0)); layer.paste(vgrad(w,h,stops),(0,0),m)
    if inner_hi:
        hi=Image.new('RGBA',(w,h),(0,0,0,0))
        ImageDraw.Draw(hi).rounded_rectangle((int(1.1*S),int(1.1*S),w-int(1.1*S),int(1.6*S)),int(radius*S),outline=(255,232,206,48),width=max(1,int(0.9*S)))
        layer=Image.alpha_composite(layer,Image.composite(hi,Image.new('RGBA',(w,h),(0,0,0,0)),m))
    if border:
        bm=Image.new('L',(w,h),0)
        ImageDraw.Draw(bm).rounded_rectangle((0,0,w-1,h-1),int(radius*S),outline=255,width=max(1,int(bw*S)))
        bd=Image.new('RGBA',(w,h),(0,0,0,0)); bd.paste(vgrad(w,h,border),(0,0),bm)
        layer=Image.alpha_composite(layer,bd)
    cv.alpha_composite(layer,(px0,py0))

def red_glow_right(cv,box,radius,strength=82):
    x0,y0,x1,y1=box
    px0,py0,px1,py1=int(x0*S),int(y0*S),int(x1*S),int(y1*S)
    w,h=px1-px0,py1-py0
    xs=np.arange(w,dtype=np.float32)/max(1,w-1)
    arow=(np.clip((xs-0.72)/0.28,0,1)**1.8*strength).astype(np.uint8)
    arr=np.zeros((h,w,4),np.uint8); arr[...,0]=184; arr[...,1]=32; arr[...,2]=30; arr[...,3]=arow[None,:]
    glow=Image.fromarray(arr,'RGBA')
    rm=Image.new('L',(w,h),0); ImageDraw.Draw(rm).rounded_rectangle((0,0,w-1,h-1),int(radius*S),fill=255)
    glow.putalpha(Image.composite(glow.getchannel('A'),Image.new('L',(w,h),0),rm))
    cv.alpha_composite(glow,(px0,py0))

# ---------------- header ----------------
COLS=(116,267,403,524)
LINE_X=(200,335,471)
def build_header(cv,x0,y0,x1,y1):
    rounded_grad(cv,(x0,y0,x1,y1),17,
                 [(0.0,(34,29,28,238)),(0.5,(22,19,19,236)),(1.0,(15,13,13,240))],
                 border=[(0.0,(220,188,144,170)),(0.5,(150,116,80,115)),(1.0,(206,152,108,150))],
                 bw=1.2,shadow=True)
    # top edge red glow
    lay=Image.new('RGBA',cv.size,(0,0,0,0)); d=ImageDraw.Draw(lay)
    d.line([((x0+70)*S,y0*S),((x1-90)*S,y0*S)],fill=(226,60,48,130),width=int(1.4*S))
    cv.alpha_composite(lay.filter(ImageFilter.GaussianBlur(1.6*S)))
    lay=Image.new('RGBA',cv.size,(0,0,0,0)); d=ImageDraw.Draw(lay)
    for sx in LINE_X:
        d.line([(sx*S,(y0+15)*S),(sx*S,(y1-15)*S)],fill=(224,202,170,112),width=max(1,int(1.0*S)))
    cv.alpha_composite(lay)
    for cx,txt in zip(COLS,("昵称","带入","积分","倒计时")):
        text_on(cv,(cx,(y0+y1)/2-1),txt,19.5,grad=CREAM,anchor='mm')

# ---------------- avatar ----------------
def paste_avatar(cv,avatar_name,cx,cy,r,ring=True):
    p=os.path.join(AV_DIR,avatar_name)
    dia=int(round(2*r*S))
    im=Image.open(p).convert('RGBA').resize((dia*2,dia*2),Image.LANCZOS)
    # circle mask supersampled
    m=Image.new('L',(dia*2,dia*2),0); ImageDraw.Draw(m).ellipse((0,0,dia*2-1,dia*2-1),fill=255)
    im=im.resize((dia,dia),Image.LANCZOS); m=m.resize((dia,dia),Image.LANCZOS)
    base=Image.new('RGBA',(dia,dia),(0,0,0,0)); base.paste(im,(0,0),m)
    # subtle inner shade
    if ring:
        radial_glow(cv,cx,cy,r*1.12,r*1.12,(160,116,64),55)
    cv.alpha_composite(base,(int(round((cx-r)*S)),int(round((cy-r)*S))))
    if ring:
        lay=Image.new('RGBA',(dia,dia),(0,0,0,0)); d=ImageDraw.Draw(lay)
        d.ellipse((1*S,1*S,dia-1*S,dia-1*S),outline=(235,200,148,255),width=max(2,int(1.9*S)))
        d.arc((3*S,3*S,dia-3*S,dia-3*S),195,330,fill=(255,244,218,255),width=max(1,int(1.1*S)))
        cv.alpha_composite(lay,(int(round((cx-r)*S)),int(round((cy-r)*S))))

# ---------------- row ----------------
def build_row(cv,x0,y0,x1,y1,avatar,name,buyin,score,score_color,timer,sold=False):
    h=y1-y0; cy=(y0+y1)/2
    if sold:
        stops=[(0.0,(34,24,24,230)),(0.45,(22,16,17,228)),(1.0,(16,12,13,232))]
        border=[(0.0,(180,144,108,120)),(0.5,(120,92,68,80)),(1.0,(196,128,102,115))]
    else:
        stops=[(0.0,(32,27,27,232)),(0.42,(21,18,19,228)),(1.0,(15,13,14,234))]
        border=[(0.0,(226,190,144,175)),(0.5,(154,114,82,105)),(1.0,(232,152,116,170))]
    rounded_grad(cv,(x0,y0,x1,y1),21,stops,border=border,bw=1.15,shadow=True)
    red_glow_right(cv,(x0,y0,x1,y1),21,48 if not sold else 40)
    # dividers
    lay=Image.new('RGBA',cv.size,(0,0,0,0)); d=ImageDraw.Draw(lay)
    for sx in LINE_X:
        d.line([(sx*S,(y0+17)*S),(sx*S,(y1-17)*S)],fill=(222,202,172,38),width=max(1,int(0.9*S)))
    cv.alpha_composite(lay)
    if not sold:
        # 左侧红色竖条 + 光晕
        radial_glow(cv,x0+10,cy,20,32,(255,68,58),95)
        lay=Image.new('RGBA',cv.size,(0,0,0,0)); d=ImageDraw.Draw(lay)
        d.rounded_rectangle(((x0+6)*S,(cy-21)*S,(x0+10.5)*S,(cy+21)*S),int(2.2*S),fill=(255,84,72,255))
        cv.alpha_composite(lay)
    # avatar
    paste_avatar(cv,avatar,x0+44,cy,27,ring=True)
    # text
    text_on(cv,(x0+82,cy-1),name,21,fill=(242,232,214,255),anchor='lm',shadow=((0.8,1.2),(0,0,0,170)))
    text_on(cv,(COLS[1],cy-1),buyin,19.5,fill=(236,226,208,255),anchor='mm')
    text_on(cv,(COLS[2],cy-1),score,20,fill=score_color,anchor='mm')
    text_on(cv,(COLS[3],cy-1),timer,19.5,fill=(236,226,208,255),anchor='mm')

# ---------------- divider text ----------------
def build_note(cv,text,cy):
    f=ImageFont.truetype(FONT,int(19.5*S))
    tw=f.getlength(text)/S
    cx=306.5
    text_on(cv,(cx,cy),text,19.5,grad=CREAM,anchor='mm')
    # diamonds and lines
    for sgn in (-1,1):
        xd=cx+sgn*(tw/2+22)
        diamond(cv,xd,cy,3.6,(230,200,152,235))
        xs=xd+sgn*14; xe=cx+sgn*262
        lay=Image.new('RGBA',cv.size,(0,0,0,0)); d=ImageDraw.Draw(lay)
        steps=80
        for k in range(steps):
            t0=k/steps; t1=(k+1)/steps
            xa=xs+(xe-xs)*t0; xb=xs+(xe-xs)*t1
            a=int(110*(1-t0)**1.3)
            d.line([(xa*S,cy*S),(xb*S,cy*S)],fill=(202,174,132,a),width=max(1,int(0.85*S)))
        cv.alpha_composite(lay)

# ---------------- watch ----------------
def build_watch(cv):
    x0,y0,x1,y1=36,1170,578,1323
    rounded_grad(cv,(x0,y0,x1,y1),20,
                 [(0.0,(30,25,24,232)),(0.45,(17,15,16,226)),(1.0,(17,11,12,232))],
                 border=[(0.0,(224,190,146,165)),(0.5,(146,114,82,95)),(1.0,(206,148,108,140))],
                 bw=1.2,shadow=True)
    red_glow_right(cv,(x0,y0,x1,y1),20,52)
    # bottom inner glow
    radial_glow(cv,x1-50,y1-10,150,46,(150,26,28),72)
    # spade watermark
    lay=Image.new('RGBA',cv.size,(0,0,0,0)); d=ImageDraw.Draw(lay)
    fsp=ImageFont.truetype(ARIAL_UNI,int(68*S))
    d.text(((x1-48)*S,(y0+120)*S),'♠',font=fsp,fill=(0,0,0,150),anchor='mm')
    cv.alpha_composite(lay)
    # header 围观
    text_on(cv,(x0+24,y0+28),'围观',26,grad=GOLD,anchor='lm',stroke=0.35,stroke_fill=(84,58,32,160))
    lay=Image.new('RGBA',cv.size,(0,0,0,0)); d=ImageDraw.Draw(lay)
    d.line([((x0+86)*S,(y0+28)*S),((x1-52)*S,(y0+28)*S)],fill=(202,174,130,120),width=max(1,int(0.9*S)))
    diamond(cv,x1-40,y0+28,4.0,(230,200,152,235))
    d.line([((x0+16)*S,(y0+51)*S),((x1-16)*S,(y0+51)*S)],fill=(214,184,138,48),width=max(1,int(0.8*S)))
    cv.alpha_composite(lay)
    # avatar + name
    paste_avatar(cv,'头像06.png',x0+50,y0+104,28,ring=True)
    text_on(cv,(x0+92,y0+103),'摸鱼',21,fill=(240,230,212,255),anchor='lm',shadow=((0.8,1.2),(0,0,0,170)))

# ---------------- bottom control ----------------
def build_bottom(cv):
    cy=1431
    text_on(cv,(52,cy),'接牌',29,grad=GOLD,anchor='lm',stroke=0.4,stroke_fill=(84,58,32,160))
    diamond(cv,126,cy,4.2,(230,200,152,235))
    lay=Image.new('RGBA',cv.size,(0,0,0,0)); d=ImageDraw.Draw(lay)
    for k in range(160):
        t0=k/160; xa=136+(342-136)*t0; a=int(125*(1-t0)**1.2)
        d.line([(xa*S,cy*S),((xa+1.8)*S,cy*S)],fill=(202,174,132,a),width=max(1,int(0.85*S)))
    cv.alpha_composite(lay)
    # toggle track
    tc_x,tc_y=410,cy
    w,h=98,40
    radial_glow(cv,tc_x,tc_y,w*0.72,h*0.85,(216,46,42),88)
    rounded_grad(cv,(tc_x-w/2,tc_y-h/2,tc_x+w/2,tc_y+h/2),20,
                 [(0.0,(190,50,48,255)),(0.5,(116,26,30,255)),(1.0,(66,14,18,255))],
                 border=[(0.0,(255,156,134,235)),(0.5,(218,68,64,215)),(1.0,(255,116,104,225))],
                 bw=1.4,shadow=False)
    # knob
    kr=17
    kx=tc_x+w/2-kr-2
    radial_glow(cv,kx,tc_y,kr*1.35,kr*1.35,(255,108,94),85)
    lay=Image.new('RGBA',cv.size,(0,0,0,0)); d=ImageDraw.Draw(lay)
    d.ellipse(((kx-kr)*S,(tc_y-kr+1.5)*S,(kx+kr)*S,(tc_y+kr+1.5)*S),fill=(0,0,0,130))
    cv.alpha_composite(lay.filter(ImageFilter.GaussianBlur(1.8*S)))
    dia=int(round(2*kr*S))
    m=Image.new('L',(dia,dia),0); ImageDraw.Draw(m).ellipse((0,0,dia-1,dia-1),fill=255)
    g=vgrad(dia,dia,[(0.0,(255,255,252)),(0.5,(244,239,230)),(1.0,(198,188,174))])
    ball=Image.new('RGBA',(dia,dia),(0,0,0,0)); ball.paste(g,(0,0),m)
    cv.alpha_composite(ball,(int(round((kx-kr)*S)),int(round((tc_y-kr)*S))))
    lay=Image.new('RGBA',cv.size,(0,0,0,0)); d=ImageDraw.Draw(lay)
    d.ellipse(((kx-kr+1)*S,(tc_y-kr+1)*S,(kx+kr-1)*S,(tc_y+kr-1)*S),outline=(255,250,238,220),width=max(1,int(1.0*S)))
    cv.alpha_composite(lay)
    # labels right
    text_on(cv,(482,cy-11),'已开启',20.5,fill=(242,232,214,255),anchor='lm')
    text_on(cv,(482,cy+18),'20 轮/次',15.5,fill=(190,176,158,255),anchor='lm')

def main():
    cv=build_bg()
    px0,py0,pw,ph=build_panel(cv)
    cx=px0+pw/2
    build_title(cv,cx,108)
    build_close(cv,px0+pw-28,py0+58,22)
    build_header(cv,32,190,578,252)
    rows=[
        ('头像01.png','陆野竹','5,000','+1,666',(255,82,74,255),'00:21',False),
        ('头像02.png','洛子霜','2,000','+78',(255,82,74,255),'17:19',False),
        ('头像03.png','沈子川','5,000','-258',(118,232,92,255),'04:38',False),
        ('头像05.png','归鹤鸣','1,000','-560',(118,232,92,255),'27:11',False),
        ('头像04.png','欲望失宠','5,000','-4,700',(118,232,92,255),'01:48',False),
    ]
    top=270
    for i,(av,nm,bi,sc,col,tm,sold) in enumerate(rows):
        build_row(cv,32,top,578,top+74,av,nm,bi,sc,col,tm,sold)
        top+=79
    build_note(cv,'以下为已结算记录',702)
    build_row(cv,32,718,578,792,'头像05.png','归鹤鸣','1,000','+3,574',(255,82,74,255),'—',True)
    build_note(cv,'没有更多记录',830)
    build_watch(cv)
    build_bottom(cv)
    cv.convert('RGB').save(OUT,quality=95)
    print('saved',OUT,cv.size)

if __name__=='__main__':
    main()
