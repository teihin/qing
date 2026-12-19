from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps
import numpy as np
ROOT="/Volumes/SSD/qing"
W,H=1500,3248
S=2
def px(v): return int(round(v*S))
FONT="/System/Library/Fonts/Hiragino Sans GB.ttc"
def F(sz,bold=False): return ImageFont.truetype(FONT, px(sz), index=1 if bold else 0)

def rounded_mask(size,radius):
    m=Image.new("L",size,0); ImageDraw.Draw(m).rounded_rectangle([0,0,size[0]-1,size[1]-1],radius=radius,fill=255); return m

def grad_img(size,radius,top,bottom,alpha=255):
    w,h=size; arr=np.zeros((h,w,4),dtype=np.uint8)
    for c in range(3): arr[:,:,c]=np.linspace(top[c],bottom[c],h).astype(np.uint8)[:,None]
    arr[:,:,3]=alpha
    im=Image.fromarray(arr,"RGBA"); im.putalpha(rounded_mask(size,radius)); return im

def make_backdrop():
    bg=Image.open(f"{ROOT}/design-previews/效果图V10-new/03-俱乐部/01-俱乐部.png").convert("RGB")
    bg=ImageOps.fit(bg,(W,H),method=Image.LANCZOS).filter(ImageFilter.GaussianBlur(10))
    arr=np.asarray(bg).astype(np.float32)*0.33
    yy,xx=np.mgrid[0:H,0:W]
    d=np.sqrt(((xx-W/2)/(W*0.72))**2+((yy-H/2)/(H*0.62))**2)
    arr*=np.clip(1-d*0.52,0.25,1)[...,None]
    return Image.fromarray(np.clip(arr,0,255).astype(np.uint8)).convert("RGBA")

def draw_panel(img, pw, ph, top_pad=0):
    # panel logical size -> centered; returns (p_l,p_t,p_r,p_b,cx)
    p_l=(W-px(pw))//2; p_t=(H-px(ph))//2 + px(4)
    p_r=p_l+px(pw); p_b=p_t+px(ph); cx=(p_l+p_r)//2
    # ambient glow
    glow=Image.new("RGBA",(W,H),(0,0,0,0)); gd=ImageDraw.Draw(glow)
    gd.rounded_rectangle([p_l-px(26),p_t-px(18),p_r+px(26),p_b+px(24)],radius=px(64),fill=(150,12,30,90))
    gd.rounded_rectangle([p_l-px(10),p_t-px(8),p_r+px(10),p_b+px(10)],radius=px(44),fill=(210,60,35,45))
    glow=glow.filter(ImageFilter.GaussianBlur(px(42))); img.alpha_composite(glow)
    # shadow
    sh=Image.new("RGBA",(W,H),(0,0,0,0))
    ImageDraw.Draw(sh).rounded_rectangle([p_l,p_t+px(10),p_r,p_b+px(16)],radius=px(38),fill=(0,0,0,190))
    sh=sh.filter(ImageFilter.GaussianBlur(px(28))); img.alpha_composite(sh)
    # base gradient
    base=grad_img((px(pw),px(ph)),px(36),(38,13,19,255),(11,4,6,255))
    img.alpha_composite(base,(p_l,p_t))
    # top crimson glow
    tg=np.zeros((px(ph),px(pw),4),dtype=np.uint8)
    for y in range(px(ph)):
        t=y/px(ph); tg[y,:,:]=[120,18,30,int(90*(1-t)**2.2)]
    tgim=Image.fromarray(tg,"RGBA")
    tgim.putalpha(Image.composite(Image.fromarray(tg[:,:,3],"L"),Image.new("L",(px(pw),px(ph)),0),rounded_mask((px(pw),px(ph)),px(36))))
    img.alpha_composite(tgim,(p_l,p_t))
    # warm top-left sheen
    sheen=Image.new("RGBA",(px(pw),px(ph)),(0,0,0,0)); sd=ImageDraw.Draw(sheen)
    sd.ellipse([-px(200),-px(280),px(430),px(220)],fill=(255,205,160,16))
    sheen=sheen.filter(ImageFilter.GaussianBlur(px(60)))
    sheen.putalpha(Image.composite(sheen.getchannel("A"),Image.new("L",(px(pw),px(ph)),0),rounded_mask((px(pw),px(ph)),px(36))))
    img.alpha_composite(sheen,(p_l,p_t))
    d=ImageDraw.Draw(img)
    d.rounded_rectangle([p_l,p_t,p_r,p_b],radius=px(36),outline=(176,124,74,255),width=px(2))
    d.rounded_rectangle([p_l+px(5),p_t+px(5),p_r-px(5),p_b-px(5)],radius=px(31),outline=(68,43,37,255),width=px(1))
    def corner(x,y,sx,sy):
        ln=px(26); col=(236,196,132,255)
        d.line([(x,y+sy*ln),(x,y),(x+sx*ln,y)],fill=col,width=px(2))
        d.ellipse([x-px(3),y-px(3),x+px(3),y+px(3)],fill=(245,211,154,255))
    ins=px(18)
    corner(p_l+ins,p_t+ins,1,1); corner(p_r-ins,p_t+ins,-1,1)
    corner(p_l+ins,p_b-ins,1,-1); corner(p_r-ins,p_b-ins,-1,-1)
    return p_l,p_t,p_r,p_b,cx

def draw_header(img,p_l,p_t,p_r,cx,title,close_y_off=48):
    d=ImageDraw.Draw(img)
    emb_y=p_t+px(42)
    d.line([(cx-px(66),emb_y),(cx-px(15),emb_y)],fill=(112,82,58,255),width=px(1))
    d.line([(cx+px(15),emb_y),(cx+px(66),emb_y)],fill=(112,82,58,255),width=px(1))
    d.polygon([(cx,emb_y-px(6)),(cx+px(6),emb_y),(cx,emb_y+px(6)),(cx-px(6),emb_y)],fill=(238,198,134,255))
    ty=p_t+px(82); tf=F(43,True)
    gl=Image.new("RGBA",(W,H),(0,0,0,0)); ImageDraw.Draw(gl).text((cx,ty),title,font=tf,fill=(255,180,120,120),anchor="mm")
    gl=gl.filter(ImageFilter.GaussianBlur(px(12))); img.alpha_composite(gl); d=ImageDraw.Draw(img)
    d.text((cx,ty+px(2)),title,font=tf,fill=(20,5,8,220),anchor="mm")
    d.text((cx,ty),title,font=tf,fill=(248,222,173,255),anchor="mm")
    # close
    clx=p_r-px(48); cly=p_t+px(close_y_off); cr=px(23)
    d.ellipse([clx-cr,clx*0+cly-cr,clx+cr,cly+cr],fill=(30,8,12,255),outline=(203,151,93,255),width=px(2))
    o=px(7)
    d.line([(clx-o,cly-o),(clx+o,cly+o)],fill=(244,216,172,255),width=px(3))
    d.line([(clx+o,cly-o),(clx-o,cly+o)],fill=(244,216,172,255),width=px(3))
    return d

def draw_input(img,cx,cy,w,h,placeholder):
    x0,x1=cx-px(w)//2,cx+px(w)//2; y0,y1=cy-px(h)//2,cy+px(h)//2
    sh=Image.new("RGBA",(W,H),(0,0,0,0))
    ImageDraw.Draw(sh).rounded_rectangle([x0,y0+px(4),x1,y1+px(8)],radius=px(18),fill=(0,0,0,150))
    sh=sh.filter(ImageFilter.GaussianBlur(px(10))); img.alpha_composite(sh)
    img.alpha_composite(grad_img((x1-x0,y1-y0),px(16),(9,3,4,255),(28,9,12,255)),(x0,y0))
    d=ImageDraw.Draw(img)
    d.rounded_rectangle([x0,y0,x1,y1],radius=px(16),outline=(148,101,60,255),width=px(2))
    d.rounded_rectangle([x0+px(3),y0+px(3),x1-px(3),y1-px(3)],radius=px(13),outline=(66,44,36,255),width=px(1))
    d.text((cx,cy+px(1)),placeholder,font=F(27,True),fill=(190,154,116,255),anchor="mm")
    return x0,y0,x1,y1

def draw_gold_button(img,cx,cy,w,h,text,fs=30):
    x0,x1=cx-px(w)//2,cx+px(w)//2; y0,y1=cy-px(h)//2,cy+px(h)//2; r=px(18)
    glow=Image.new("RGBA",(W,H),(0,0,0,0))
    ImageDraw.Draw(glow).rounded_rectangle([x0-px(6),y0-px(4),x1+px(6),y1+px(9)],radius=r+px(6),fill=(230,170,90,85))
    glow=glow.filter(ImageFilter.GaussianBlur(px(16))); img.alpha_composite(glow)
    sh=Image.new("RGBA",(W,H),(0,0,0,0))
    ImageDraw.Draw(sh).rounded_rectangle([x0,y0+px(5),x1,y1+px(9)],radius=r,fill=(0,0,0,170))
    sh=sh.filter(ImageFilter.GaussianBlur(px(10))); img.alpha_composite(sh)
    # gold gradient body
    ww,hh=x1-x0,y1-y0; arr=np.zeros((hh,ww,4),dtype=np.uint8)
    top=(252,232,190); mid=(234,190,122); bot=(197,144,78)
    for y in range(hh):
        t=y/max(1,hh-1)
        if t<0.5:
            u=t/0.5; c=[int(top[k]*(1-u)+mid[k]*u) for k in range(3)]
        else:
            u=(t-0.5)/0.5; c=[int(mid[k]*(1-u)+bot[k]*u) for k in range(3)]
        arr[y,:,:]=[*c,255]
    gim=Image.fromarray(arr,"RGBA"); gim.putalpha(rounded_mask((ww,hh),r))
    img.alpha_composite(gim,(x0,y0))
    d=ImageDraw.Draw(img)
    d.rounded_rectangle([x0,y0,x1,y1],radius=r,outline=(255,238,200,255),width=px(2))
    # top sheen
    ov=Image.new("RGBA",(ww,hh),(0,0,0,0)); od=ImageDraw.Draw(ov)
    od.rounded_rectangle([px(5),px(5),ww-px(5),px(26)],radius=px(13),fill=(255,255,255,38))
    img.alpha_composite(ov,(x0,y0)); d=ImageDraw.Draw(img)
    ft=F(fs,True)
    d.text((cx,cy+px(2)),text,font=ft,fill=(80,45,20,170),anchor="mm")
    d.text((cx,cy),text,font=ft,fill=(64,34,16,255),anchor="mm")
    return x0,y0,x1,y1

def draw_key(img,x0,y0,w,h,label,special=False):
    Wk,Hk=w,h; r=px(16)
    img.alpha_composite(grad_img((Wk,Hk),r,(*((42,14,18) if special else (46,15,21)),255),(*((21,7,10) if special else (22,7,10)),255)),(x0,y0))
    d=ImageDraw.Draw(img)
    d.rounded_rectangle([x0,y0,x0+Wk-1,y0+Hk-1],radius=r,outline=(160,111,66,255),width=px(2))
    ov=Image.new("RGBA",(Wk,Hk),(0,0,0,0)); od=ImageDraw.Draw(ov)
    od.rounded_rectangle([px(4),px(4),Wk-px(4),px(27)],radius=px(12),fill=(255,225,190,13))
    od.line([(px(18),px(5)),(Wk-px(18),px(5))],fill=(255,229,190,46),width=px(1))
    od.line([(px(24),Hk-px(3)),(Wk-px(24),Hk-px(3))],fill=(196,35,52,95),width=px(2))
    img.alpha_composite(ov,(x0,y0)); d=ImageDraw.Draw(img)
    ft=F(24 if special else 34,True)
    col=(240,206,160,255) if special else (255,242,219,255)
    cxm=x0+Wk//2; cym=y0+Hk//2+px(1)
    d.text((cxm,cym+px(2)),label,font=ft,fill=(8,2,4,230),anchor="mm")
    d.text((cxm,cym),label,font=ft,fill=col,anchor="mm")

# ---------------- Create club ----------------
img=make_backdrop()
pw,ph=620,450
p_l,p_t,p_r,p_b,cx=draw_panel(img,pw,ph)
d=draw_header(img,p_l,p_t,p_r,cx,"创建俱乐部",44)
# fields from top
d.text((cx,p_t+px(132)),"俱乐部名称",font=F(27,True),fill=(244,224,191,255),anchor="mm")
draw_input(img,cx,p_t+px(190),500,76,"请输入俱乐部名称")
d.text((cx,p_t+px(257)),"创建需消耗10000钻石，当前余额3090，钻石不足",font=F(19),fill=(230,151,122,255),anchor="mm")
draw_gold_button(img,cx,p_t+px(321),380,72,"确认创建",30)
d=ImageDraw.Draw(img)
d.text((cx,p_t+px(394)),"创建后可邀请好友加入",font=F(20),fill=(190,158,122,255),anchor="mm")
# small bottom diamond ornament
by=p_b-px(22)
d.line([(cx-px(40),by),(cx-px(10),by)],fill=(102,74,52,255),width=px(1))
d.line([(cx+px(10),by),(cx+px(40),by)],fill=(102,74,52,255),width=px(1))
d.polygon([(cx,by-px(3)),(cx+px(3),by),(cx,by+px(3)),(cx-px(3),by)],fill=(212,168,108,255))
out=f"{ROOT}/design-previews/效果图V10-new/28-俱乐部弹窗/01-创建俱乐部-渲染效果图.png"
img.convert("RGB").save(out)
print(out)

# ---------------- Join club ----------------
img=make_backdrop()
pw,ph=620,790
p_l,p_t,p_r,p_b,cx=draw_panel(img,pw,ph)
d=draw_header(img,p_l,p_t,p_r,cx,"加入俱乐部",44)
draw_input(img,cx,p_t+px(164),510,76,"请输入邀请码")
# keypad 3x4: 164x76 gap16, cols -180/0/180; rows centers from top 250,342,434,526
cols=[-180,0,180]; rows=[250,342,434,526]
names=[["1","2","3"],["4","5","6"],["7","8","9"],["重输","0","删除"]]
kw,kh=164,76
for r,row in enumerate(names):
    for c,name in enumerate(row):
        x0=cx+px(cols[c])-px(kw)//2; y0=p_t+px(rows[r])-px(kh)//2
        draw_key(img,x0,y0,px(kw),px(kh),name,special=(r==3 and c!=1))
# confirm button center from top 663
draw_gold_button(img,cx,p_t+px(663),450,74,"申请加入俱乐部",30)
out2=f"{ROOT}/design-previews/效果图V10-new/28-俱乐部弹窗/02-加入俱乐部-渲染效果图.png"
img.convert("RGB").save(out2)
print(out2)
