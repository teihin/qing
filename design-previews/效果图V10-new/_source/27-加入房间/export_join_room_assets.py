from PIL import Image, ImageDraw, ImageFilter, ImageFont
import numpy as np, json, uuid, os
ROOT="/Volumes/SSD/qing"
OUT=f"{ROOT}/assets/V10/27-加入房间"
FONT="/System/Library/Fonts/Hiragino Sans GB.ttc"
def F(sz,bold=False):
    return ImageFont.truetype(FONT, sz, index=1 if bold else 0)

def rounded_mask(size, radius):
    m=Image.new("L",size,0)
    ImageDraw.Draw(m).rounded_rectangle([0,0,size[0]-1,size[1]-1],radius=radius,fill=255)
    return m

def grad_img(size,radius,top,bottom,alpha=255):
    w,h=size
    arr=np.zeros((h,w,4),dtype=np.uint8)
    for c in range(3):
        col=np.linspace(top[c],bottom[c],h).astype(np.uint8)
        arr[:,:,c]=col[:,None]
    arr[:,:,3]=alpha
    im=Image.fromarray(arr,"RGBA")
    im.putalpha(rounded_mask(size,radius))
    return im

def save_asset(img,name):
    p=f"{OUT}/{name}.png"; img.save(p)
    w,h=img.size
    tu=str(uuid.uuid4()); su=str(uuid.uuid4())
    meta={"ver":"2.3.7","uuid":tu,"importer":"texture","type":"sprite","wrapMode":"clamp","filterMode":"bilinear","premultiplyAlpha":False,"genMipmaps":False,"packable":False,"width":w,"height":h,"platformSettings":{},"subMetas":{name:{"ver":"1.0.6","uuid":su,"importer":"sprite-frame","rawTextureUuid":tu,"trimType":"none","trimThreshold":1,"rotated":False,"offsetX":0,"offsetY":0,"trimX":0,"trimY":0,"width":w,"height":h,"rawWidth":w,"rawHeight":h,"borderTop":0,"borderBottom":0,"borderLeft":0,"borderRight":0,"subMetas":{}}}}
    open(p+".meta","w").write(json.dumps(meta,ensure_ascii=False,indent=2)+"\n")
    return su

uuids={}
# ---------------- panel 1200x1380 (600x690 @2x) ----------------
W,H=1200,1380
img=Image.new("RGBA",(W,H),(0,0,0,0))
# base
img.alpha_composite(grad_img((W,H),72,(38,13,19,255),(11,4,6,255)))
# crimson top glow clipped to rounded shape
tg=np.zeros((H,W,4),dtype=np.uint8)
for y in range(H):
    t=y/H; a=int(90*(1-t)**2.2)
    tg[y,:,:]=[120,18,30,a]
tgim=Image.fromarray(tg,"RGBA"); tgim.putalpha(Image.composite(Image.fromarray(tg[:,:,3],"L"),Image.new("L",(W,H),0),rounded_mask((W,H),72)))
img.alpha_composite(tgim)
# top-left warm sheen
sheen=Image.new("RGBA",(W,H),(0,0,0,0)); sd=ImageDraw.Draw(sheen)
sd.ellipse([-360,-520,840,400],fill=(255,205,160,16))
sheen=sheen.filter(ImageFilter.GaussianBlur(120))
sheen.putalpha(Image.composite(sheen.getchannel("A"),Image.new("L",(W,H),0),rounded_mask((W,H),72)))
img.alpha_composite(sheen)
d=ImageDraw.Draw(img)
# border
d.rounded_rectangle([0,0,W-1,H-1],radius=72,outline=(176,124,74,255),width=4)
d.rounded_rectangle([10,10,W-11,H-11],radius=62,outline=(68,43,37,255),width=2)
# corner ornaments
def corner(cx,cy,sx,sy):
    col=(236,196,132,255); ln=52
    d.line([(cx,cy+sy*ln),(cx,cy),(cx+sx*ln,cy)],fill=col,width=4)
    d.ellipse([cx-6,cy-6,cx+6,cy+6],fill=(245,211,154,255))
ins=36
corner(ins,ins,1,1); corner(W-ins,ins,-1,1); corner(ins,H-ins,1,-1); corner(W-ins,H-ins,-1,-1)
# emblem divider (narrow, line around center)
cx=W//2; ey=110
d.line([(cx-132,ey),(cx-30,ey)],fill=(112,82,58,255),width=2)
d.line([(cx+30,ey),(cx+132,ey)],fill=(112,82,58,255),width=2)
d.polygon([(cx,ey-12),(cx+12,ey),(cx,ey+12),(cx-12,ey)],fill=(238,198,134,255))
# title glow + text
title_font=F(90,True)
gl=Image.new("RGBA",(W,H),(0,0,0,0)); ImageDraw.Draw(gl).text((cx,192),"加入房间",font=title_font,fill=(255,180,120,120),anchor="mm")
gl=gl.filter(ImageFilter.GaussianBlur(24)); img.alpha_composite(gl); d=ImageDraw.Draw(img)
d.text((cx,196),"加入房间",font=title_font,fill=(20,5,8,220),anchor="mm")
d.text((cx,192),"加入房间",font=title_font,fill=(248,222,173,255),anchor="mm")
d.text((cx,286),"请输入六位房间号",font=F(42),fill=(209,171,128,255),anchor="mm")
# footer ornament
by=H-64
d.line([(cx-108,by),(cx-24,by)],fill=(102,74,52,255),width=2)
d.line([(cx+24,by),(cx+108,by)],fill=(102,74,52,255),width=2)
d.polygon([(cx,by-8),(cx+8,by),(cx,by+8),(cx-8,by)],fill=(212,168,108,255))
uuids["panel"]=save_asset(img,"join_room_panel_bg")

# ---------------- input 960x168 (480x84 @2x) ----------------
W,H=960,168
img=Image.new("RGBA",(W,H),(0,0,0,0))
img.alpha_composite(grad_img((W,H),36,(9,3,4,250),(28,9,12,250)))
d=ImageDraw.Draw(img)
d.rounded_rectangle([0,0,W-1,H-1],radius=36,outline=(148,101,60,255),width=4)
d.rounded_rectangle([6,6,W-7,H-7],radius=30,outline=(66,44,36,255),width=2)
for i in range(1,6):
    lx=int(W*i/6)
    d.line([(lx,40),(lx,H-40)],fill=(86,62,45,255),width=2)
d.line([(56,H-7),(W-56,H-7)],fill=(178,130,78,255),width=4)
uuids["input"]=save_asset(img,"join_room_input_bg")

# ---------------- keys 344x152 (172x76 @2x) ----------------
def make_key(label, special=False):
    W,H=344,152
    img=Image.new("RGBA",(W,H),(0,0,0,0))
    top,bot=((42,14,18),(21,7,10)) if special else ((46,15,21),(22,7,10))
    # body leave 4px bottom for shadow/depth
    body=grad_img((W,H-8),34,(*top,255),(*bot,255))
    img.alpha_composite(body,(0,0))
    d=ImageDraw.Draw(img)
    d.rounded_rectangle([0,0,W-1,H-9],radius=34,outline=(160,111,66,255),width=4)
    # sheen overlay
    ov=Image.new("RGBA",(W,H-8),(0,0,0,0)); od=ImageDraw.Draw(ov)
    od.rounded_rectangle([8,8,W-8,56],radius=26,fill=(255,225,190,13))
    od.line([(36,10),(W-36,10)],fill=(255,229,190,46),width=2)
    od.line([(48,H-14),(W-48,H-14)],fill=(196,35,52,95),width=4)
    img.alpha_composite(ov,(0,0)); d=ImageDraw.Draw(img)
    # bottom base shadow line
    d.line([(28,H-4),(W-28,H-4)],fill=(45,10,14,255),width=6)
    fs=52 if special else 70
    col=(240,206,160,255) if special else (255,242,219,255)
    ft=F(fs,True)
    d.text((W//2,H//2+2),label,font=ft,fill=(8,2,4,230),anchor="mm")
    d.text((W//2,H//2),label,font=ft,fill=col,anchor="mm")
    return img
for lab in ["1","2","3","4","5","6","7","8","9","0"]:
    uuids[lab]=save_asset(make_key(lab),"join_room_key_"+lab)
for lab,name in [("重置","reset"),("删除","delete")]:
    uuids[name]=save_asset(make_key(lab,special=True),"join_room_key_"+name)

# ---------------- close 96x96 (48x48 @2x) ----------------
W=H=96
img=Image.new("RGBA",(W,H),(0,0,0,0))
d=ImageDraw.Draw(img)
d.ellipse([4,4,W-5,H-5],fill=(30,8,12,255),outline=(203,151,93,255),width=4)
o=16
d.line([(W//2-o,H//2-o),(W//2+o,H//2+o)],fill=(244,216,172,255),width=6)
d.line([(W//2+o,H//2-o),(W//2-o,H//2+o)],fill=(244,216,172,255),width=6)
uuids["close"]=save_asset(img,"join_room_close")

open(f"{ROOT}/design-previews/效果图V10-new/_source/27-加入房间/join_room_asset_uuids.json","w").write(json.dumps(uuids,indent=2))
print(json.dumps(uuids,indent=2))
