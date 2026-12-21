# -*- coding: utf-8 -*-
import os, json, uuid, math, shutil
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT='/Volumes/SSD/qing'
OUT=os.path.join(ROOT,'assets/V10/64-逃跑惩罚与联盟红利V22')
os.makedirs(OUT,exist_ok=True)
S=750/850.0
H=1624
SRC=[None]+[Image.open(f'/tmp/v22/src{i}.jpg').convert('RGB') for i in range(1,6)]
MAN={}

def save(name, img, rgba_ok=True):
    p=os.path.join(OUT,name+'.png')
    if img.mode=='RGBA':
        # save RGBA
        img.save(p)
    else:
        img.convert('RGB').save(p)
    tex=str(uuid.uuid4()); sf=str(uuid.uuid4())
    w,h=img.size
    meta={
      "ver":"2.3.7","uuid":tex,"importer":"texture","type":"sprite","wrapMode":"clamp","filterMode":"bilinear",
      "premultiplyAlpha":False,"genMipmaps":False,"packable":False,"width":w,"height":h,"platformSettings":{},
      "subMetas":{name:{"ver":"1.0.6","uuid":sf,"importer":"sprite-frame","rawTextureUuid":tex,"trimType":"none","trimThreshold":1,
        "rotated":False,"offsetX":0,"offsetY":0,"trimX":0,"trimY":0,"width":w,"height":h,"rawWidth":w,"rawHeight":h,
        "borderTop":0,"borderBottom":0,"borderLeft":0,"borderRight":0,"subMetas":{}}}}
    open(p+'.meta','w').write(json.dumps(meta,indent=2,ensure_ascii=False))
    MAN[name]={'uuid':tex,'sf':sf,'w':w,'h':h}
    print('saved',name,w,h,img.mode,sf)
    return sf

def inpaint(im, rects, r=6, method=cv2.INPAINT_TELEA):
    arr=cv2.cvtColor(np.array(im.convert('RGB')),cv2.COLOR_RGB2BGR)
    mask=np.zeros(arr.shape[:2],np.uint8)
    for (x0,y0,x1,y1) in rects: mask[y0:y1,x0:x1]=255
    out=cv2.inpaint(arr,mask,r,method)
    return Image.fromarray(cv2.cvtColor(out,cv2.COLOR_BGR2RGB))


def fill_rect_smooth(im, rects, pad=4, iters=600):
    """Harmonic (Laplace) fill per rect: smooth 2D interpolation from surrounding boundary, no streaks."""
    arr=np.array(im.convert('RGB')).astype(np.float32)
    h,w=arr.shape[:2]
    for (x0,y0,x1,y1) in rects:
        x0=max(0,x0); y0=max(0,y0); x1=min(w,x1); y1=min(h,y1)
        bx0=max(0,x0-pad); bx1=min(w,x1+pad); by0=max(0,y0-pad); by1=min(h,y1+pad)
        sub=arr[by0:by1,bx0:bx1].copy()
        mh,mw=y1-y0,x1-x0
        iy0,ix0=y0-by0,x0-bx0
        mask=np.zeros(sub.shape[:2],bool); mask[iy0:iy0+mh,ix0:ix0+mw]=True
        # init interior via bilinear between top/bottom/left/right edge means
        for k in range(3):
            ch=sub[...,k]
            top=np.median(ch[max(0,iy0-2):iy0 if iy0>0 else 1, ix0:ix0+mw],axis=0) if iy0>0 else ch[iy0,ix0:ix0+mw]
            bot=np.median(ch[iy0+mh:min(ch.shape[0],iy0+mh+2), ix0:ix0+mw],axis=0) if iy0+mh<ch.shape[0] else ch[iy0+mh-1,ix0:ix0+mw]
            ty=np.linspace(0,1,mh)[:,None]
            ch[iy0:iy0+mh,ix0:ix0+mw]=top[None,:]*(1-ty)+bot[None,:]*ty
        for _ in range(iters):
            upd=(sub[1:-1,1:-1]+sub[1:-1,:-2]+sub[1:-1,2:]+sub[:-2,1:-1]+sub[2:,1:-1])/5.0
            sub[1:-1,1:-1]=np.where(mask[1:-1,1:-1,None],upd,sub[1:-1,1:-1])
        arr[by0:by1,bx0:bx1]=sub
    return Image.fromarray(np.clip(arr,0,255).astype(np.uint8))

def fill_rows_with_dark(im, y0, y1, sample_cols=12):
    """Fill [y0,y1) rows with horizontal median of left/right margin background to keep vertical gradient."""
    arr=np.array(im).astype(np.float32)
    for y in range(y0,y1):
        cols=np.r_[0:sample_cols, arr.shape[1]-sample_cols:arr.shape[1]]
        c=np.median(arr[y,cols],axis=0)
        arr[y,:,:]=c
    return Image.fromarray(np.clip(arr,0,255).astype(np.uint8))

# ---------------- screen 1 ----------------
s1=SRC[1]
# crops
title1=s1.crop((0,0,850,200)); save('ep_titlebar',title1)
sum_oy=198
sum_src=fill_rect_smooth(s1.crop((0,sum_oy,850,365)), [
    (62,246-sum_oy,150,298-sum_oy),      # 别人
    (230,266-sum_oy,310,316-sum_oy),     # 0 元
    (394,266-sum_oy,474,316-sum_oy),     # 0 元
    (554,266-sum_oy,634,316-sum_oy),     # 0 笔
    (712,266-sum_oy,792,316-sum_oy),     # 0 人
])
save('ep_summary',sum_src)
header1=s1.crop((0,365,850,475)); save('ep_header',header1)
pager1_src=fill_rect_smooth(s1.crop((0,1638,850,1851)),[(408,1688-1638,442,1736-1638)])
save('ep_pager',pager1_src)
# background 1: clean UI areas, keep middle neutral + bottom right arc
bg1=s1.copy()
bg1=fill_rows_with_dark(bg1,0,480)
bg1=fill_rows_with_dark(bg1,1638,1851)
# also clean area 480..520? Source has no UI besides subtle glow; keep
# resize uniformly and crop top 1624
bg1=bg1.resize((750,round(1851*S)),Image.LANCZOS).crop((0,0,750,1624))
save('ep_bg',bg1)

# ---------------- screen 2 ----------------
s2=SRC[2]
save('qg_titlebar', s2.crop((0,0,850,162)))
save('qg_banner', s2.crop((0,150,850,502)))
save('qg_section', s2.crop((0,495,850,572)))
save('qg_header', s2.crop((0,565,850,682)))
pager2_src=fill_rect_smooth(s2.crop((0,1638,850,1851)),[(409,1686-1638,442,1734-1638)])
save('qg_pager',pager2_src)
bg2=s2.copy()
bg2=fill_rows_with_dark(bg2,0,690)
bg2=fill_rows_with_dark(bg2,1638,1851)
bg2=bg2.resize((750,round(1851*S)),Image.LANCZOS).crop((0,0,750,1624))
save('qg_bg',bg2)

# ---------------- screen 3 ----------------
s3=SRC[3]
save('hl_header', s3.crop((0,0,850,208)))
# cards
# card1/2/3 crops with padding; clean numbers
card_defs=[('hl_card_today',(14,222,288,398),(46,310,92,370)),
           ('hl_card_yesterday',(292,222,566,398),(324,310,370,370)),
           ('hl_card_total',(569,222,841,398),(601,310,647,370))]
for name,box,rect in card_defs:
    c=s3.crop(box)
    x0,y0,x1,y1=rect
    # convert to local crop coords
    r=(x0-box[0],y0-box[1],x1-box[0],y1-box[1])
    c=fill_rect_smooth(c,[r])
    save(name,c)
# strip
strip_src=fill_rect_smooth(s3.crop((12,432,838,572)),[(138-12,494-432,174-12,540-432)])
save('hl_strip',strip_src)
# panel crop with empty area erased
panel_crop=s3.crop((12,586,838,1645))
# empty region in local coords: global x=250..600,y=952..1200 -> local subtract (12,586)
empty_empty_rect=(238,366,588,614)
panel_clean=inpaint(panel_crop,[empty_empty_rect],r=10)
save('hl_panel',panel_clean)
# empty state opaque crop
empty_crop=s3.crop((250,952,600,1200))
save('hl_empty',empty_crop)
# pager
pager3_src=fill_rect_smooth(s3.crop((0,1640,850,1851)),[(386,1672-1640,464,1716-1640)])
save('hl_pager',pager3_src)
# bg3: clean all bands except maybe bottom? pager covers 1640..1851; keep gaps
bg3=s3.copy()
bg3=fill_rows_with_dark(bg3,0,215)
bg3=fill_rows_with_dark(bg3,215,1645)
bg3=fill_rows_with_dark(bg3,1645,bg3.height)
bg3=bg3.resize((750,round(bg3.height*S)),Image.LANCZOS).crop((0,0,750,1624))
save('hl_bg',bg3)

json.dump(MAN,open('/tmp/v22/manifest_screens.json','w'),indent=1)
print('DONE')
