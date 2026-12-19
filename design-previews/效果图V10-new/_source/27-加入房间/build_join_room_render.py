from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps
import numpy as np, math, os
ROOT="/Volumes/SSD/qing"
W,H=1500,3248
S=2
def px(v): return int(round(v*S))
FONT="/System/Library/Fonts/Hiragino Sans GB.ttc"
FONT_SERIF="/System/Library/Fonts/Supplemental/Songti.ttc"
def F(sz,bold=False,serif=False):
    if serif:
        try: return ImageFont.truetype(FONT_SERIF, px(sz), index=1)
        except: return ImageFont.truetype(FONT, px(sz), index=1 if bold else 0)
    return ImageFont.truetype(FONT, px(sz), index=1 if bold else 0)

# ---------- backdrop ----------
bg=Image.open(f"{ROOT}/design-previews/效果图V10-new/26-大厅重设计/01-大厅重设计-渲染效果图.png").convert("RGB")
bg=ImageOps.fit(bg,(W,H),method=Image.LANCZOS)
bg=bg.filter(ImageFilter.GaussianBlur(10))
arr=np.asarray(bg).astype(np.float32)
arr*=0.32
# vignette
yy,xx=np.mgrid[0:H,0:W]
d=np.sqrt(((xx-W/2)/(W*0.72))**2+((yy-H/2)/(H*0.62))**2)
v=np.clip(1-d*0.55,0.25,1)[...,None]
arr*=v
bg=Image.fromarray(np.clip(arr,0,255).astype(np.uint8))

# ---------- canvas ----------
img=bg.convert("RGBA")
# popup logical geometry
PW,PH=600,690
p_l=(W-px(PW))//2
p_t=(H-px(PH))//2 + px(6)
p_r=p_l+px(PW); p_b=p_t+px(PH)

# ambient crimson glow behind panel
glow=Image.new("RGBA",(W,H),(0,0,0,0))
gd=ImageDraw.Draw(glow)
gd.rounded_rectangle([p_l-px(26),p_t-px(18),p_r+px(26),p_b+px(24)],radius=px(64),fill=(150,12,30,90))
gd.rounded_rectangle([p_l-px(10),p_t-px(8),p_r+px(10),p_b+px(10)],radius=px(44),fill=(210,60,35,45))
glow=glow.filter(ImageFilter.GaussianBlur(px(42)))
img=Image.alpha_composite(img,glow)

# helper gradient rounded rect mask
def grad_round_mask(size, radius, top, bottom, alpha=255):
    w,h=size
    grad=np.zeros((h,w,4),dtype=np.uint8)
    for y in range(h):
        t=y/max(1,h-1)
        for c in range(3):
            grad[y,:,c]=int(top[c]*(1-t)+bottom[c]*t)
    grad[:,:,3]=alpha
    m=Image.new("L",size,0)
    ImageDraw.Draw(m).rounded_rectangle([0,0,w-1,h-1],radius=radius,fill=255)
    im=Image.fromarray(grad,"RGBA"); im.putalpha(m)
    return im
def place_grad(box,radius,top,bottom,alpha=255):
    global img
    x0,y0,x1,y1=box
    g=grad_round_mask((x1-x0,y1-y0),radius,top,bottom,alpha)
    img.alpha_composite(g,(x0,y0))

# panel shadow
sh=Image.new("RGBA",(W,H),(0,0,0,0))
ImageDraw.Draw(sh).rounded_rectangle([p_l,p_t+px(10),p_r,p_b+px(16)],radius=px(38),fill=(0,0,0,190))
sh=sh.filter(ImageFilter.GaussianBlur(px(28)))
img=Image.alpha_composite(img,sh)

place_grad((p_l,p_t,p_r,p_b),px(36),(36,13,18,246),(11,4,6,250))
# subtle crimson top glow inside panel
inner=Image.new("RGBA",(W,H),(0,0,0,0))
topglow=Image.new("RGBA",(px(PW),px(PH)),(0,0,0,0))
tg=np.zeros((px(PH),px(PW),4),dtype=np.uint8)
for y in range(px(PH)):
    t=y/px(PH)
    a=int(95*(1-t)**2.2)
    tg[y,:,:]=[120,18,30,a]
tm=Image.new("L",(px(PW),px(PH)),0); ImageDraw.Draw(tm).rounded_rectangle([0,0,px(PW)-1,px(PH)-1],radius=px(36),fill=255)
topglow=Image.fromarray(tg,"RGBA"); topglow.putalpha(Image.composite(Image.fromarray(tg[:,:,3],"L"),Image.new("L",(px(PW),px(PH)),0),tm))
inner.alpha_composite(topglow,(p_l,p_t))
# faint radial sheen top-left
sheen=Image.new("RGBA",(px(PW),px(PH)),(0,0,0,0))
sd=ImageDraw.Draw(sheen)
sd.ellipse([-px(180),-px(260),px(420),px(200)],fill=(255,205,160,18))
sheen=sheen.filter(ImageFilter.GaussianBlur(px(60)))
mask=Image.new("L",(px(PW),px(PH)),0); ImageDraw.Draw(mask).rounded_rectangle([0,0,px(PW)-1,px(PH)-1],radius=px(36),fill=255)
sheen.putalpha(Image.composite(sheen.getchannel("A"),Image.new("L",(px(PW),px(PH)),0),mask))
inner.alpha_composite(sheen,(p_l,p_t))
img=Image.alpha_composite(img,inner)

d=ImageDraw.Draw(img)
# outer soft gold border + inner hairline
d.rounded_rectangle([p_l,p_t,p_r,p_b],radius=px(36),outline=(176,124,74),width=px(2))
d.rounded_rectangle([p_l+px(5),p_t+px(5),p_r-px(5),p_b-px(5)],radius=px(31),outline=(68,43,37),width=px(1))
# corner ornaments
def corner(cx,cy,sx,sy):
    col=(236,196,132,190); ln=px(26)
    d.line([(cx,cy+sy*ln),(cx,cy),(cx+sx*ln,cy)],fill=col,width=px(2))
    d.ellipse([cx-px(3),cy-px(3),cx+px(3),cy+px(3)],fill=(245,211,154,230))
ins=px(18)
corner(p_l+ins,p_t+ins,1,1); corner(p_r-ins,p_t+ins,-1,1)
corner(p_l+ins,p_b-ins,1,-1); corner(p_r-ins,p_b-ins,-1,-1)

# ---------- title ----------
cx=(p_l+p_r)//2
def draw_text_center(y,txt,font,fill,glow=None,spacing=0):
    if glow:
        gl=Image.new("RGBA",(W,H),(0,0,0,0)); gdr=ImageDraw.Draw(gl)
        gdr.text((cx,y),txt,font=font,fill=glow,anchor="mm")
        gl=gl.filter(ImageFilter.GaussianBlur(px(10)))
        global img
        img=Image.alpha_composite(img,gl)
        return ImageDraw.Draw(img)
    return d
# small emblem / divider above title
emb_y=p_t+px(55)
d.line([(cx-px(66),emb_y),(cx-px(15),emb_y)],fill=(112,82,58),width=px(1))
d.line([(cx+px(15),emb_y),(cx+px(66),emb_y)],fill=(112,82,58),width=px(1))
d.polygon([(cx,emb_y-px(6)),(cx+px(6),emb_y),(cx,emb_y+px(6)),(cx-px(6),emb_y)],fill=(238,198,134))

title_y=p_t+px(96)
title_font=F(45,True)
gl=Image.new("RGBA",(W,H),(0,0,0,0)); ImageDraw.Draw(gl).text((cx,title_y),"加入房间",font=title_font,fill=(255,180,120,120),anchor="mm")
gl=gl.filter(ImageFilter.GaussianBlur(px(12)))
img=Image.alpha_composite(img,gl)
d=ImageDraw.Draw(img)
# gradient-ish title: shadow + gold text
d.text((cx,title_y+px(2)),"加入房间",font=title_font,fill=(20,5,8,220),anchor="mm")
d.text((cx,title_y),"加入房间",font=title_font,fill=(248,222,173),anchor="mm")
# subtitle
d.text((cx,p_t+px(143)),"请输入六位房间号",font=F(21),fill=(209,171,128),anchor="mm")

# close button
clx=p_r-px(50); cly=p_t+px(48); cr=px(24)
d.ellipse([clx-cr-px(5),cly-cr-px(5),clx+cr+px(5),cly+cr+px(5)],fill=(92,14,22,90))
d.ellipse([clx-cr,cly-cr,clx+cr,cly+cr],fill=(30,8,12,240),outline=(203,151,93,230),width=px(2))
o=px(8)
d.line([(clx-o,cly-o),(clx+o,cly+o)],fill=(244,216,172),width=px(3))
d.line([(clx+o,cly-o),(clx-o,cly+o)],fill=(244,216,172),width=px(3))

# ---------- input field ----------
fx0,fx1=cx-px(240),cx+px(240)
fy0=p_t+px(170); fy1=fy0+px(84)
# shadow
sh2=Image.new("RGBA",(W,H),(0,0,0,0))
ImageDraw.Draw(sh2).rounded_rectangle([fx0,fy0+px(4),fx1,fy1+px(8)],radius=px(20),fill=(0,0,0,150))
sh2=sh2.filter(ImageFilter.GaussianBlur(px(12)))
img=Image.alpha_composite(img,sh2)
place_grad((fx0,fy0,fx1,fy1),px(18),(9,3,4,245),(28,9,12,245))
d=ImageDraw.Draw(img)
d.rounded_rectangle([fx0,fy0,fx1,fy1],radius=px(18),outline=(148,101,60,220),width=px(2))
d.rounded_rectangle([fx0+px(3),fy0+px(3),fx1-px(3),fy1-px(3)],radius=px(15),outline=(66,44,36),width=px(1))
# digits slots
digits="386419"
slot_w=(fx1-fx0)/6
dig_font=F(40,True)
for i,ch in enumerate(digits):
    sx=fx0+slot_w*(i+0.5)
    sy=(fy0+fy1)//2+px(1)
    d.text((sx,sy+px(2)),ch,font=dig_font,fill=(10,2,4,220),anchor="mm")
    d.text((sx,sy),ch,font=dig_font,fill=(255,241,216),anchor="mm")
    if i<5:
        lx=fx0+slot_w*(i+1)
        d.line([(lx,fy0+px(20)),(lx,fy1-px(20))],fill=(86,62,45),width=px(1))
# active cursor slot after 6 digits? hidden; add gold underline glow
d.line([(fx0+px(28),fy1-px(3)),(fx1-px(28),fy1-px(3))],fill=(178,130,78),width=px(2))

# ---------- keypad ----------
kb_top=p_t+px(294)
key_w,key_h=px(172),px(76)
gap_x,gap_y=px(16),px(16)
total_w=key_w*3+gap_x*2
kx0=cx-total_w//2
rows=[["1","2","3"],["4","5","6"],["7","8","9"],["重置","0","删除"]]
for r,row in enumerate(rows):
    for c,lab in enumerate(row):
        x0=kx0+c*(key_w+gap_x)
        y0=kb_top+r*(key_h+gap_y)
        x1=x0+key_w; y1=y0+key_h
        special=r==3 and c!=1
        # bottom shadow
        sdw=Image.new("RGBA",(W,H),(0,0,0,0))
        ImageDraw.Draw(sdw).rounded_rectangle([x0+px(2),y0+px(5),x1-px(2),y1+px(8)],radius=px(18),fill=(0,0,0,140))
        sdw=sdw.filter(ImageFilter.GaussianBlur(px(7)))
        img=Image.alpha_composite(img,sdw)
        if special:
            top,bot=(42,14,18,252),(21,7,10,252)
        else:
            top,bot=(46,15,21,252),(22,7,10,252)
        place_grad((x0,y0,x1,y1),px(17),top,bot)
        d=ImageDraw.Draw(img)
        d.rounded_rectangle([x0,y0,x1,y1],radius=px(17),outline=(160,111,66,225),width=px(2))
        # top sheen / inner specular (proper alpha blend on a local overlay)
        ow,oh=x1-x0,y1-y0
        ov=Image.new("RGBA",(ow,oh),(0,0,0,0)); od=ImageDraw.Draw(ov)
        od.rounded_rectangle([px(4),px(4),ow-px(4),px(28)],radius=px(13),fill=(255,225,190,13))
        od.line([(px(18),px(5)),(ow-px(18),px(5))],fill=(255,229,190,46),width=px(1))
        od.line([(px(24),oh-px(3)),(ow-px(24),oh-px(3))],fill=(196,35,52,95),width=px(2))
        img.alpha_composite(ov,(x0,y0)); d=ImageDraw.Draw(img)
        if lab=="删除":
            fs=26; col=(240,206,160)
        elif lab=="重置":
            fs=26; col=(240,206,160)
        else:
            fs=35; col=(255,242,219)
        ft=F(fs,True)
        midx=(x0+x1)//2; midy=(y0+y1)//2+px(1)
        d.text((midx,midy+px(2)),lab,font=ft,fill=(8,2,4,230),anchor="mm")
        d.text((midx,midy),lab,font=ft,fill=col,anchor="mm")
        if lab=="删除":
            # subtle red x mark before text? put small icon left of text
            pass

# bottom ornament inside panel
by=p_b-px(32)
d.line([(cx-px(54),by),(cx-px(12),by)],fill=(102,74,52),width=px(1))
d.line([(cx+px(12),by),(cx+px(54),by)],fill=(102,74,52),width=px(1))
d.polygon([(cx,by-px(4)),(cx+px(4),by),(cx,by+px(4)),(cx-px(4),by)],fill=(212,168,108))

out=f"{ROOT}/design-previews/效果图V10-new/27-加入房间/01-加入房间-渲染效果图.png"
img.convert("RGB").save(out,quality=95)
print(out)
