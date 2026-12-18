#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 NG 品牌样式统一效果图（总览板 + 登录界面落位示意）。"""
import os
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../.."))
SRC = os.path.join(ROOT, "design-previews/效果图V10-new/_source/25-NG品牌统一")
OUT = os.path.join(ROOT, "design-previews/效果图V10-new/25-NG品牌统一")
os.makedirs(OUT, exist_ok=True)

ASSETS = os.path.join(ROOT, "assets/V10")
LOGIN = os.path.join(ASSETS, "01-登录界面/login_logo.png")
REG = os.path.join(ASSETS, "01-登录界面/register_brand.png")
BRAND = os.path.join(ASSETS, "02-大厅/lobby_brand.png")
NAV = os.path.join(ASSETS, "02-大厅/lobby_nav_center.png")
ST = os.path.join(ASSETS, "07-弹窗/settings/st_logo.png")
MASTER = os.path.join(ROOT, "build-templates/jsb-link/frameworks/runtime-src/proj.ios_mac/ios/Images.xcassets/AppIcon.appiconset/Icon-1024.png")

def font(size, bold=True):
    for p in ["/System/Library/Fonts/PingFang.ttc", "/System/Library/Fonts/STHeiti Medium.ttc", "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"]:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size, index=0)
            except Exception:
                try: return ImageFont.truetype(p, size)
                except Exception: pass
    return ImageFont.load_default()

def cjk(size,bold=False):
    for p in ["/System/Library/Fonts/PingFang.ttc","/System/Library/Fonts/STHeiti Medium.ttc","/System/Library/Fonts/Hiragino Sans GB.ttc"]:
        if os.path.exists(p):
            try: return ImageFont.truetype(p,size)
            except Exception: pass
    return font(size)

def resized(path,w,h):
    im=Image.open(path).convert("RGBA")
    return im.resize((w,h),Image.LANCZOS)

def overview():
    W,H=1500,1080
    bg=Image.new("RGB",(W,H),(10,10,13))
    a=np.zeros((H,W,3),dtype=np.float32)
    yy,xx=np.mgrid[0:H,0:W]
    for cx,cy,rad,color in [(0,0,650,(58,8,11)),(W,H,650,(40,6,9)),(W//2,0,700,(22,5,8))]:
        d0=np.sqrt((xx-cx)**2+(yy-cy)**2)
        g=np.clip(1-d0/rad,0,1)**2
        for i in range(3): a[:,:,i]+=g*color[i]
    bg=Image.fromarray(np.clip(np.array(bg)+a,0,255).astype('uint8'))
    d=ImageDraw.Draw(bg)

    d.text((64,46),"NG POKER  ·  NG LOGO 样式统一",font=cjk(42),fill=(255,244,232))
    d.text((64,110),"所有界面 NG 标识统一为 Android / iOS 应用图标样式：黑色圆角底 + 红色 NG 徽标 + 白色 POKER",font=cjk(21),fill=(198,182,172))
    d.line([(64,156),(W-64,156)],fill=(255,255,255,26),width=1)

    # 左：母版
    d.rounded_rectangle((64,196,470,820),radius=26,fill=(18,16,19),outline=(255,255,255,26),width=1)
    d.text((94,222),"应用图标母版（Android / iOS）",font=cjk(22),fill=(244,224,204))
    ref=resized(MASTER,310,310)
    bg.paste(ref,(112,292),ref)
    d.text((94,634),"Icon-1024.png",font=font(25),fill=(255,255,255))
    d.text((94,684),"所有界面标识均取自该图标：",font=cjk(20),fill=(196,181,170))
    d.text((94,722),"红黑 NG 徽标 + 白色 POKER 字体",font=cjk(19),fill=(178,163,153))
    d.text((94,758),"黑色圆角底，全部位置保持 1:1 一致",font=cjk(19),fill=(178,163,153))

    def card_box(x,y,w,h,title,sub):
        d.rounded_rectangle((x,y,x+w,y+h),radius=22,fill=(17,15,18),outline=(255,255,255,26),width=1)
        d.text((x+24,y+18),title,font=cjk(22),fill=(255,238,220))
        d.text((x+24,y+h-42),sub,font=cjk(17),fill=(160,148,140))

    def pane(x,y,w,h,bgcolor,im,ix=None,iy=None,radius=16):
        p=Image.new("RGBA",(w,h),bgcolor+(255,))
        if im is not None:
            px=(w-im.width)//2 if ix is None else ix
            py=(h-im.height)//2 if iy is None else iy
            p.alpha_composite(im,(px,py))
        bg.paste(p.convert("RGB"),(x,y))
        d.rounded_rectangle((x,y,x+w,y+h),radius=radius,outline=(255,255,255,22),width=1)

    # 先画卡片底
    card_box(510,196,430,290,"登录界面 / 更新界面主标识","login_logo.png · 显示 200×200，Prefab 位置不变")
    card_box(960,196,476,290,"系统设置 / 密码弹窗品牌","st_logo.png · 显示 226×226，Prefab 尺寸不变")
    card_box(510,498,430,250,"大厅顶部品牌标识","lobby_brand.png · 显示 92×92 应用图标")
    card_box(960,498,476,250,"大厅底部 BAR 居中图标","lobby_nav_center.png · 显示 108×108")
    card_box(510,760,430,260,"注册 / 重置弹窗横向品牌","register_brand.png · 显示 190×38")
    card_box(960,760,476,260,"Web 加载层标识","内联图标替换为应用图标，去除重复品牌字")

    # 登录/更新：显示 200×280 节点中的 200×200 图标（位于 canvas 垂直居中）
    lg_im=Image.open(LOGIN).convert("RGBA").crop((0,80,400,480)).resize((154,154),Image.LANCZOS)
    pane(510+(430-170)//2,246,170,170,(12,15,22),lg_im)

    st_im=Image.open(ST).convert("RGBA").crop((0,6,226,232)).resize((154,154),Image.LANCZOS)
    pane(960+(476-170)//2,246,170,170,(24,17,18),st_im)

    pane(510+(430-360)//2,548,360,92,(42,8,10),resized(BRAND,92,92))
    pane(960+(476-420)//2,548,420,92,(46,8,9),resized(NAV,92,92))
    pane(510+(430-340)//2,812,340,82,(40,24,24),resized(REG,190,38))
    pane(960+(476-300)//2,810,300,92,(24,9,10),resized(NAV,92,92))

    bg.save(os.path.join(OUT,"01-NG品牌-应用图标风格统一.png"),optimize=True)
    print("saved overview")

def login_preview():
    # 用原登录效果图底色补齐旧标识区域，再放新标识
    src=Image.open(os.path.join(ROOT,"design-previews/效果图V10-new/01-登录界面/02-登录界面-素版.png")).convert("RGB")
    a=np.array(src,dtype=np.float32)
    # 旧标识+字区域约 x 250..500, y 380..640；按行左右边界横向插值补底
    y1,y2,xa,xb=365,655,175,585
    left=a[:,xa-8:xa,:].mean(axis=1,keepdims=True)
    right=a[:,xb:xb+8,:].mean(axis=1,keepdims=True)
    for y in range(y1,y2):
        t=np.linspace(0,1,xb-xa)[None,:,None]
        a[y,xa:xb,:]=left[y,:,:]*(1-t)+right[y,:,:]*t
    out=Image.fromarray(np.clip(a,0,255).astype('uint8'))
    # 新图标：200×200 居中放在旧组合的位置（原图标顶部 401 左右）
    icon=Image.open(LOGIN).convert("RGBA").crop((0,80,400,480)).resize((200,200),Image.LANCZOS)
    cx,cy=375,496
    out.paste(icon,(cx-100,cy-100),icon)
    out.save(os.path.join(OUT,"02-登录界面-新标识效果.png"),optimize=True)
    print("saved login preview")

def lobby_top_preview():
    # 在原始 V10 大厅效果图上替换顶部 NG 标识：放大为统一应用图标 92×92，左 30 / 上 30
    src=Image.open(os.path.join(ROOT,"design-previews/效果图V10-new/02-大厅房间列表/01-大厅房间列表.png")).convert("RGB")
    a=np.array(src,dtype=np.float32)
    # 旧标识区域约 x 20..245, y 38..106，按行左右边界插值补背景
    y1,y2,xa,xb=34,112,14,252
    left=a[:,xa-6:xa,:].mean(axis=1,keepdims=True)
    right=a[:,xb:xb+6,:].mean(axis=1,keepdims=True)
    for y in range(y1,y2):
        t=np.linspace(0,1,xb-xa)[None,:,None]
        a[y,xa:xb,:]=left[y,:,:]*(1-t)+right[y,:,:]*t
    out=Image.fromarray(np.clip(a,0,255).astype('uint8'))
    # 左上柔和暗角，模拟顶部品牌区自然压暗并隐藏旧标识背景修补痕迹
    ov=Image.new("RGBA",out.size,(0,0,0,0)); od=ImageDraw.Draw(ov)
    for x in range(0,400):
        if x<=260:
            al=215
        else:
            al=int(215*(1-(x-260)/140)**1.6)
        od.line([(x,0),(x,170)],fill=(10,1,2,al))
    out=Image.alpha_composite(out.convert("RGBA"),ov).convert("RGB")
    icon=Image.open(BRAND).convert("RGBA").resize((92,92),Image.LANCZOS)
    out.paste(icon,(30,30),icon)
    top=out.crop((0,0,750,170))
    # 上下加导出留边与标签
    canvas=Image.new("RGB",(790,250),(12,12,15))
    canvas.paste(top,(20,52))
    d=ImageDraw.Draw(canvas)
    d.text((24,14),"大厅顶部新标识落位 · 统一应用图标 92×92（左 30 / 上 30）",font=cjk(20),fill=(244,226,206))
    canvas.save(os.path.join(OUT,"03-大厅顶部-新标识效果.png"),optimize=True)
    print("saved lobby top preview")

if __name__=="__main__":
    overview(); login_preview(); lobby_top_preview()
