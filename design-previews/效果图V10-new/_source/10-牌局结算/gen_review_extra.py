# -*- coding: utf-8 -*-
import os, json, uuid, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
ROOT="/Volumes/SSD/qing"
SRC=os.path.join(ROOT,"design-previews/效果图V10-new/_source/10-牌局结算")
OUT=os.path.join(ROOT,"assets/V10/10-牌局结算/review")
FONT=os.path.join(ROOT,"assets/font/PingFF.ttf")
IDS=json.load(open(os.path.join(SRC,"review_ids.json"),encoding="utf-8"))["ids"]
S=3
def vgrad(size, stops):
    w,h=size; arr=np.zeros((h,w,4),dtype=np.uint8); ys=np.linspace(0,1,h)
    for i in range(len(stops)-1):
        t0,c0=stops[i]; t1,c1=stops[i+1]; m=(ys>=t0)&(ys<=t1); k=(ys[m]-t0)/max(1e-6,t1-t0)
        a0=c0[3] if len(c0)>3 else 255; a1=c1[3] if len(c1)>3 else 255
        for ch,(v0,v1) in enumerate([(c0[0],c1[0]),(c0[1],c1[1]),(c0[2],c1[2]),(a0,a1)]):
            arr[m,:,ch]=(v0+(v1-v0)*k)[:,None]
    return Image.fromarray(arr,"RGBA")
def panel(cv, box, radius, stops, border=None, bw=2.0, glow=None):
    x0,y0,x1,y1=[int(round(v*S)) for v in box]; w,h=x1-x0,y1-y0
    if glow:
        col,al,blur,pad=glow; gp=int((pad+blur*2)*S)
        gm=Image.new("RGBA",(w+gp*2,h+gp*2),(0,0,0,0))
        ImageDraw.Draw(gm).rounded_rectangle((gp,gp,gp+w-1,gp+h-1),int(radius*S),outline=(col[0],col[1],col[2],al),width=int(bw*S))
        cv.alpha_composite(gm.filter(ImageFilter.GaussianBlur(blur*S)),(x0-gp,y0-gp))
    m=Image.new("L",(w,h),0); ImageDraw.Draw(m).rounded_rectangle((0,0,w-1,h-1),int(radius*S),fill=255)
    lay=Image.new("RGBA",(w,h),(0,0,0,0)); lay.paste(vgrad((w,h),stops),(0,0),m)
    if border:
        bm=Image.new("L",(w,h),0); ImageDraw.Draw(bm).rounded_rectangle((0,0,w-1,h-1),int(radius*S),outline=255,width=int(bw*S))
        bd=Image.new("RGBA",(w,h),(0,0,0,0)); bd.paste(vgrad((w,h),border),(0,0),bm); lay.alpha_composite(bd)
    cv.alpha_composite(lay,(x0,y0))
from PIL import ImageFilter
def make(name, txt, w, h):
    cv=Image.new("RGBA",(w*S,h*S),(0,0,0,0))
    panel(cv,(0,0,w,h),h/2,
          [(0,(46,20,26,244)),(0.5,(24,12,18,244)),(1,(11,8,12,244))],
          border=[(0,(255,174,170)),(0.45,(224,52,64)),(1,(108,16,26))], bw=2.0,
          glow=((255,48,60),75,3,0))
    if txt:
        font=ImageFont.truetype(FONT,int(round(22*S)))
        ImageDraw.Draw(cv).text((w*S/2,h*S/2),txt,font=font,fill=(255,244,240,255),anchor="mm")
    out=cv.resize((w,h),Image.LANCZOS)
    out.save(os.path.join(OUT,name+".png"))
    info={"uuid":str(uuid.uuid4()),"sf":str(uuid.uuid4()),"w":w,"h":h}
    IDS[name]=info
    meta={"ver":"2.3.7","uuid":info["uuid"],"importer":"texture","type":"sprite","wrapMode":"clamp",
          "filterMode":"bilinear","premultiplyAlpha":False,"genMipmaps":False,"packable":False,
          "width":w,"height":h,"platformSettings":{},"subMetas":{name:{
          "ver":"1.0.6","uuid":info["sf"],"importer":"sprite-frame","rawTextureUuid":info["uuid"],
          "trimType":"none","trimThreshold":1,"rotated":False,"offsetX":0,"offsetY":0,
          "trimX":0,"trimY":0,"width":w,"height":h,"rawWidth":w,"rawHeight":h,
          "borderTop":0,"borderBottom":0,"borderLeft":0,"borderRight":0,"subMetas":{}}}}
    json.dump(meta,open(os.path.join(OUT,name+".png.meta"),"w",encoding="utf-8"),ensure_ascii=False,indent=2)
make("review_report_btn","举报",104,44)
make("review_flip_btn","",116,52)
json.dump({"ids":IDS},open(os.path.join(SRC,"review_ids.json"),"w",encoding="utf-8"),ensure_ascii=False,indent=2)
print("extra done")
