# -*- coding: utf-8 -*-
import os, json, uuid
import numpy as np, cv2
from PIL import Image, ImageDraw

ROOT='/Volumes/SSD/qing'
OUT=os.path.join(ROOT,'assets/V10/64-逃跑惩罚与联盟红利V22')
MAN=json.load(open('/tmp/v22/manifest_screens.json'))
S4=Image.open('/tmp/v22/src4.jpg').convert('RGB')
S5=Image.open('/tmp/v22/src5.jpg').convert('RGB')

def save(name,img):
    p=os.path.join(OUT,name+'.png'); img.save(p)
    tex=str(uuid.uuid4()); sf=str(uuid.uuid4()); w,h=img.size
    meta={"ver":"2.3.7","uuid":tex,"importer":"texture","type":"sprite","wrapMode":"clamp","filterMode":"bilinear",
      "premultiplyAlpha":False,"genMipmaps":False,"packable":False,"width":w,"height":h,"platformSettings":{},
      "subMetas":{name:{"ver":"1.0.6","uuid":sf,"importer":"sprite-frame","rawTextureUuid":tex,"trimType":"none","trimThreshold":1,
        "rotated":False,"offsetX":0,"offsetY":0,"trimX":0,"trimY":0,"width":w,"height":h,"rawWidth":w,"rawHeight":h,
        "borderTop":0,"borderBottom":0,"borderLeft":0,"borderRight":0,"subMetas":{}}}}
    open(p+'.meta','w').write(json.dumps(meta,indent=2,ensure_ascii=False))
    MAN[name]={'uuid':tex,'sf':sf,'w':w,'h':h}; print('saved',name,w,h,img.mode,sf)
    return sf

def harmonic_rect(im, rects, pad=5, iters=900):
    arr=np.array(im).astype(np.float32); h,w=arr.shape[:2]
    for (x0,y0,x1,y1) in rects:
        x0=max(0,x0);y0=max(0,y0);x1=min(w,x1);y1=min(h,y1)
        bx0=max(0,x0-pad);bx1=min(w,x1+pad);by0=max(0,y0-pad);by1=min(h,y1+pad)
        sub=arr[by0:by1,bx0:bx1].copy(); mh,mw=y1-y0,x1-x0; iy0,ix0=y0-by0,x0-bx0
        mask=np.zeros(sub.shape[:2],bool); mask[iy0:iy0+mh,ix0:ix0+mw]=True
        # init from boundary mean
        bd=np.concatenate([sub[iy0,ix0:ix0+mw],sub[iy0+mh-1,ix0:ix0+mw],sub[iy0:iy0+mh,ix0],sub[iy0:iy0+mh,ix0+mw-1]],axis=0)
        sub[iy0:iy0+mh,ix0:ix0+mw]=np.median(bd,axis=0)
        for _ in range(iters):
            upd=(sub[1:-1,1:-1]+sub[1:-1,:-2]+sub[1:-1,2:]+sub[:-2,1:-1]+sub[2:,1:-1])/5.0
            sub[1:-1,1:-1]=np.where(mask[1:-1,1:-1,None],upd,sub[1:-1,1:-1])
        arr[by0:by1,bx0:bx1]=sub
    return Image.fromarray(np.clip(arr,0,255).astype(np.uint8))

def build_alpha(src_im):
    a=np.array(src_im).astype(np.float32); H,W=a.shape[:2]
    # high-res mask
    SS=4; m=Image.new('L',(W*SS,H*SS),0); d=ImageDraw.Draw(m)
    # body rounded rect: x98..1101,y300..1018,r112
    x0,y0,x1,y1,r=98,300,1101,1018,112
    d.rounded_rectangle([x0*SS,y0*SS,x1*SS,y1*SS],radius=r*SS,fill=255)
    # plaque hull from bright border points region
    br=a.max(axis=2)
    sub=br[225:405,250:950]
    ys,xs=np.where(sub>95)
    pts=np.stack([xs+250,ys+225],axis=1).astype(np.int32)
    hull=cv2.convexHull(pts).reshape(-1,2)
    # cv2 hull coordinates -> expand? draw polygon on ImageDraw high-res
    hp=[(int(px*SS),int(py*SS)) for px,py in hull]
    d.polygon(hp,fill=255)
    m=m.resize((W,H),Image.LANCZOS)
    mask=np.array(m).astype(np.float32)/255.0
    # distance outside
    inv=(mask<0.5).astype(np.uint8)*255
    dist=cv2.distanceTransform(inv,cv2.DIST_L2,5)
    bright=np.clip((a.max(axis=2)-16)/150.0,0,1)
    fall=np.clip(1.0-dist/30.0,0,1)**1.7
    alpha=np.maximum(mask, np.minimum(1.0, bright*fall*1.0))
    alpha=cv2.GaussianBlur(alpha,(3,3),0.6)
    rgba=np.dstack([np.array(src_im).astype(np.uint8),(np.clip(alpha,0,1)*255).astype(np.uint8)])
    return Image.fromarray(rgba,'RGBA')


def fill_plaque_smooth(im):
    """Erase baked plaque title via harmonic fill across the plaque interior (continuous, no hard seam)."""
    return harmonic_rect(im, [(394,268,808,356)], pad=10, iters=2000)

CROP=(40,180,1160,1080) # 1120x900

def make_variant(name, src_im, erase_title, input_rect):
    im=src_im.copy()
    im=harmonic_rect(im, [input_rect], pad=6, iters=900)
    if erase_title:
        im=fill_plaque_smooth(im)
    rgba=build_alpha(im).crop(CROP)
    save(name,rgba)
    # preview on checker/dark
    bg=Image.new('RGBA',rgba.size,(12,14,22,255)); bg.alpha_composite(rgba); bg.convert('RGB').save('/tmp/v22/prev_'+name+'.png')

make_variant('dlg_panel_base',S4,True,(258,568,314,640))
make_variant('dlg_panel_quota',S4,False,(258,568,314,640))
make_variant('dlg_panel_percent',S5,False,(256,560,376,630))
json.dump(MAN,open('/tmp/v22/manifest_all.json','w'),indent=1)
print('done')
