# -*- coding: utf-8 -*-
"""游戏设置 V13 新美术切图：按 3 张效果图拆切、去字补底，不整图当背景。"""
import os, json, uuid, math
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFilter

ROOT = "/Volumes/SSD/qing"
SRC = os.path.join(ROOT, "design-previews/效果图V10-new/_source/11-游戏设置-V13")
OUT = os.path.join(ROOT, "assets/V10/11-游戏设置/settings_v13")
PREV = os.path.join(ROOT, "design-previews/效果图V10-new/11-游戏设置-V13")
os.makedirs(OUT, exist_ok=True); os.makedirs(PREV, exist_ok=True)
NS = uuid.UUID("6f1e8d1a-4a5b-4c7d-9e8f-20261216aa02")
IDS = {"ids": {}}

def det_uuid(name, kind):
    return str(uuid.uuid5(NS, "v10-settings-v13/%s/%s" % (kind, name)))

def save_asset(name, img, border=(0,0,0,0)):
    t,b,l,r = border
    img.save(os.path.join(OUT, name + ".png"))
    w,h = img.size
    info = {"uuid": det_uuid(name,"tex"), "sf": det_uuid(name,"sf"), "w": w, "h": h, "border":[t,b,l,r]}
    IDS["ids"][name] = info
    meta = {"ver":"2.3.7","uuid":info["uuid"],"importer":"texture","type":"sprite",
            "wrapMode":"clamp","filterMode":"bilinear","premultiplyAlpha":False,
            "genMipmaps":False,"packable":False,"width":w,"height":h,"platformSettings":{},
            "subMetas":{name:{"ver":"1.0.6","uuid":info["sf"],"importer":"sprite-frame",
                "rawTextureUuid":info["uuid"],"trimType":"none","trimThreshold":1,
                "rotated":False,"offsetX":0,"offsetY":0,"trimX":0,"trimY":0,
                "width":w,"height":h,"rawWidth":w,"rawHeight":h,
                "borderTop":t,"borderBottom":b,"borderLeft":l,"borderRight":r,"subMetas":{}}}}
    json.dump(meta, open(os.path.join(OUT, name+".png.meta"),"w",encoding="utf-8"), ensure_ascii=False, indent=2)

def load(name):
    return Image.open(os.path.join(SRC, name)).convert("RGB")

R1 = load("ref_create.jpg")   # 1086x1448
R2 = load("ref_pool.jpg")     # 850x1850
R3 = load("ref_rules.jpg")    # 849x1852
A1, A2, A3 = [np.asarray(x).astype(np.float32) for x in (R1,R2,R3)]

def crop_arr(src, box):
    x0,y0,x1,y1 = box
    return src[y0:y1, x0:x1].copy()

def clean_rows(arr, boxes, sample_cols, feather=3):
    """按行取参照列中位色，填充去字区；保留纵向渐变/高光/底光。"""
    out = arr.copy()
    H,W = out.shape[:2]
    for (x0,y0,x1,y1) in boxes:
        x0=max(0,x0); y0=max(0,y0); x1=min(W,x1); y1=min(H,y1)
        sx0,sx1 = sample_cols
        sx0=max(0,sx0); sx1=min(W,sx1)
        w=x1-x0; h=y1-y0
        if w<=0 or h<=0: continue
        patch = np.zeros((h,w,3), np.float32)
        for yy in range(h):
            sy = min(H-1, max(0, y0+yy))
            med = np.median(out[sy, sx0:sx1], axis=0)
            patch[yy,:,:] = med
        # 边缘羽化
        if feather>0:
            m = np.zeros((h,w), np.float32); m[:]=1.0
            f=min(feather, w//3, h//3)
            if f>0:
                ramp = np.linspace(0,1,f+1)[1:]
                m[:f,:]*=ramp[:,None]; m[-f:,:]*=ramp[::-1][:,None]
                m[:,:f]*=ramp[None,:]; m[:,-f:]*=ramp[::-1][None,:]
            out[y0:y1,x0:x1] = out[y0:y1,x0:x1]*(1-m[...,None]) + patch*m[...,None]
        else:
            out[y0:y1,x0:x1]=patch
    return out

def clean_flat(arr, boxes, feather=6):
    """用四周环形中位色填块。"""
    out=arr.copy(); H,W=out.shape[:2]
    for (x0,y0,x1,y1) in boxes:
        x0=max(0,x0); y0=max(0,y0); x1=min(W,x1); y1=min(H,y1)
        ring=14
        rx0=max(0,x0-ring); ry0=max(0,y0-ring); rx1=min(W,x1+ring); ry1=min(H,y1+ring)
        patch=out[ry0:ry1,rx0:rx1].copy()
        m=np.ones(patch.shape[:2], bool); m[y0-ry0:y1-ry0, x0-rx0:x1-rx0]=False
        col=np.median(patch[m],axis=0)
        fill=np.broadcast_to(col,(y1-y0,x1-x0,3)).astype(np.float32)
        out[y0:y1,x0:x1]=fill
    return out

def resize_by_scale(arr, w, h):
    img = Image.fromarray(np.clip(arr,0,255).astype(np.uint8))
    return img.resize((int(round(w)), int(round(h))), Image.LANCZOS)

def rounded_mask(size, radius, inset=0, feather=0):
    w,h=size
    m=Image.new("L",(w,h),0); d=ImageDraw.Draw(m)
    d.rounded_rectangle([inset,inset,w-1-inset,h-1-inset], radius=radius, fill=255)
    if feather>0: m=m.filter(ImageFilter.GaussianBlur(feather))
    return np.asarray(m).astype(np.float32)/255.0

def extract_rgba_glow(arr, box, logical_w, logical_h, radius_ref, pad_ref=0):
    """裁切带圆角贴片，保留外部红色光晕 alpha。box 为贴片主体；外部 pad 用亮度生成 glow。"""
    x0,y0,x1,y1=box
    x0-=pad_ref; y0-=pad_ref; x1+=pad_ref; y1+=pad_ref
    crop=crop_arr(arr,(max(0,x0),max(0,y0),min(arr.shape[1],x1),min(arr.shape[0],y1)))
    ch,cw=crop.shape[:2]
    # 主体矩形相对 crop
    inset_x = pad_ref + (box[0]-max(0,x0))
    inset_y = pad_ref + (box[1]-max(0,y0))
    bw=box[2]-box[0]; bh=box[3]-box[1]
    mask=np.zeros((ch,cw),np.float32)
    r=int(round(radius_ref))
    m=np.zeros((ch,cw),np.float32)
    m[inset_y:inset_y+bh, inset_x:inset_x+bw]=1
    # 用 PIL rounded rect 生成抗锯齿内区
    pm=Image.new("L",(cw,ch),0); ImageDraw.Draw(pm).rounded_rectangle([inset_x,inset_y,inset_x+bw-1,inset_y+bh-1], radius=r, fill=255)
    pm=pm.filter(ImageFilter.GaussianBlur(0.8))
    inner=np.asarray(pm).astype(np.float32)/255.0
    # 外部光晕（只保留较亮部分）
    lum=crop.max(axis=2)
    outer=np.clip((lum-28)/210.0,0,0.9)
    alpha=np.maximum(inner, outer*(1-inner))
    # 去掉远离贴片的微弱噪声
    alpha[alpha<0.04]=0
    rgba=np.dstack([crop, alpha*255]).astype(np.uint8)
    img=Image.fromarray(rgba,"RGBA").resize((int(round(logical_w*2)),int(round(logical_h*2))),Image.LANCZOS)
    return img


def plate_rgba_from_arr(crop, logical_w, logical_h, radius_ref, inset=2):
    """把已去字的矩形贴片转成 RGBA：内部圆角不透明，外圈亮部保留红霓虹光晕。"""
    ch,cw = crop.shape[:2]
    pm=Image.new("L",(cw,ch),0)
    ImageDraw.Draw(pm).rounded_rectangle([inset,inset,cw-1-inset,ch-1-inset], radius=max(2,int(round(radius_ref))), fill=255)
    pm=pm.filter(ImageFilter.GaussianBlur(0.8))
    inner=np.asarray(pm).astype(np.float32)/255.0
    lum=crop.max(axis=2)
    outer=np.clip((lum-26)/210.0,0,0.9)
    alpha=np.maximum(inner, outer*(1-inner))
    alpha[alpha<0.04]=0
    rgba=np.dstack([crop, alpha*255]).astype(np.uint8)
    return Image.fromarray(rgba,"RGBA").resize((int(round(logical_w*2)),int(round(logical_h*2))),Image.LANCZOS)

def matte_text(arr, box, scale=2, thresh=38, gain=1.25):
    """黑底文字提取为 RGBA（金渐变大字）。"""
    x0,y0,x1,y1=box
    crop=crop_arr(arr,(x0,y0,x1,y1))
    lum=crop.max(axis=2)
    # 背景估计为边缘中位色
    border=np.concatenate([crop[0],crop[-1],crop[:,0],crop[:,-1]],axis=0)
    bg=np.median(border,axis=0); bgl=bg.max()
    alpha=np.clip((lum-bgl-10)/(230-bgl)*gain,0,1)
    # 平滑 alpha 一丢丢
    rgba=np.dstack([crop, alpha*255]).astype(np.uint8)
    w=int(round((x1-x0)*scale)); h=int(round((y1-y0)*scale))
    return Image.fromarray(rgba,"RGBA").resize((w,h),Image.LANCZOS)

# ============================================================== page bg / topbar
# topbar strip：游戏设置标题+返回+顶部红弧（裁切，不整屏当底）
top_strip = R3.crop((0,0,849,148)).resize((750,131), Image.LANCZOS)
save_asset("topbar_settings_v13", top_strip)
# 全屏底：纯黑 + 底部红弧（来自效果图底部）+ 右上装饰弧线
bg = Image.new("RGB",(750,1624),(4,2,3))
# 底部红弧：取 screen3 底部 wave 区 (y 1758..1852)
bot = R3.crop((0,1756,849,1852)).resize((750,81), Image.LANCZOS)
# 用亮度屏到 bg 底部
ba=np.asarray(bot).astype(np.float32)
bga=np.asarray(bg).astype(np.float32)
bga[1543:1624]=np.maximum(bga[1543:1624], ba)
# 加一点右上方暗红弧光（tabs 右侧区域 y 110..220）
ov=Image.new("RGBA",(750,1624),(0,0,0,0)); dr=ImageDraw.Draw(ov)
for (pts,col,wd) in [([(430,128),(560,150),(660,170),(748,184)],(190,20,36,150),2), ([(470,140),(600,168),(710,190),(749,198)],(120,10,26,100),7)]:
    dr.line(pts,fill=col,width=wd,joint="curve")
ov=ov.filter(ImageFilter.GaussianBlur(4))
bgi=Image.fromarray(np.clip(bga,0,255).astype(np.uint8)).convert("RGBA")
bgi=Image.alpha_composite(bgi,ov).convert("RGB")
bgi.save(os.path.join(PREV,"bg_page_preview.png"))
save_asset("bg_settings_v13", bgi)

# ============================================================== panel (shared 9-slice)
# screen3 主面板 bbox: x24..828, y245..1758；清理内部内容
pb=(24,245,828,1758)
parr=crop_arr(A3,pb)
ph,pw=parr.shape[:2]
# 保留最外圈 16px 红霓虹边框，内部填近黑底色（仅底部极轻微红晕），避免旧内容/红雾残留
inner=np.tile(np.array([7,4,5],np.float32),(ph,pw,1))
for yy in range(ph):
    t=yy/max(1,ph-1)
    inner[yy,:,:]=np.array([7,4,5],np.float32)+np.array([5,0,1],np.float32)*max(0,(t-0.86)/0.14)*2.0
m=np.zeros((ph,pw),np.float32)
m[16:ph-14, 14:pw-14]=1.0
m=cv2.GaussianBlur(m,(0,0),4)
parr2=parr*(1-m[...,None])+inner*m[...,None]
panel=resize_by_scale(parr2, 708*2, 1335*2)
# 9-slice border raw px = logical*2
save_asset("panel_settings_v13", panel, border=(150,180,84,84))

# ============================================================== star badge (from screen2, ~44px)
badge=R2.crop((64,232,114,282)).resize((88,88),Image.LANCZOS)
save_asset("star_badge_v13", badge)

# ============================================================== tabs
# screen2 tab 主体：规则 x25..197,y123..187；奖池 x210..395,y123..187
ton = crop_arr(A2,(205,117,401,193))  # 196x76 (含 pad)
# 文字区域 local：贴片主体 offset 6,6 -> 主体 184x66；清掉中间文字
ton = clean_rows(ton, [(30,16,166,60)], (14,26), feather=3)
tab_on = plate_rgba_from_arr(ton, 164, 60, 27, inset=7)
toff = crop_arr(A2,(19,117,203,193)) # 184x76
toff = clean_rows(toff, [(26,16,158,60)], (13,24), feather=3)
tab_off = plate_rgba_from_arr(toff, 154, 60, 27, inset=7)
save_asset("tab_on_v13", tab_on); save_asset("tab_off_v13", tab_off)

# ============================================================== toggles (from image1)
# 直接用 ref_create 干净胶囊裁切 + 圆角蒙版，避免把邻近行边框/反光切进来
def build_toggle(box, glow_rgb, glow_a):
    W,H,PW,PH = 256,108,236,100
    px,py = (W-PW)//2,(H-PH)//2
    crop = R1.crop(box).resize((PW,PH),Image.LANCZOS)
    big = Image.new("L",(W*4,H*4),0)
    ImageDraw.Draw(big).rounded_rectangle([px*4,py*4,(px+PW)*4-1,(py+PH)*4-1],radius=PH*2,fill=255)
    mask = big.resize((W,H),Image.LANCZOS)
    blur = mask.filter(ImageFilter.GaussianBlur(2.2))
    ga = np.asarray(blur).astype(np.float32)/255.0*glow_a
    canvas = np.zeros((H,W,4),np.float32)
    for c in range(3): canvas[:,:,c]=glow_rgb[c]
    canvas[:,:,3]=ga*255
    top = Image.new("RGBA",(W,H),(0,0,0,0)); top.paste(crop,(px,py)); top.putalpha(mask)
    arr = np.asarray(top).astype(np.float32); m = arr[:,:,3:4]/255.0
    out = np.zeros((H,W,4),np.float32)
    ca = canvas[:,:,3:4]/255.0
    a_out = m + (1-m)*ca
    for c in range(3):
        out[:,:,c] = np.where(a_out[:,:,0]>1e-4,(arr[:,:,c]*m[:,:,0]+canvas[:,:,c]*ca[:,:,0]*(1-m[:,:,0]))/np.maximum(a_out[:,:,0],1e-4),0)
    out[:,:,3] = a_out[:,:,0]*255
    return Image.fromarray(np.clip(out,0,255).astype(np.uint8),"RGBA")

tog_on = build_toggle((840,430,1016,514),(205,20,35),0.42)
tog_off= build_toggle((858,860,1016,935),(150,15,28),0.30)
save_asset("toggle_on_v13", tog_on); save_asset("toggle_off_v13", tog_off)

# ============================================================== row plates (screen2)
# 池总开关行: x52..801, y342..424
swrow = crop_arr(A2,(52,342,801,424))  # 749x82
# 清掉文字/开关：保留边距，中间用空列 (local x 380..460) 按行填
swrow = clean_rows(swrow, [(8,0,733,82)], (360,440), feather=3)
save_asset("row_switch_v13", resize_by_scale(swrow,660*2,72*2), border=(50,50,60,60))

# 牌型/底皮行: x52..801, y508..600
row = crop_arr(A2,(52,508,801,600))  # 749x92
# 空列 local x 260..420，填掉内容 local 44..736（保留边缘红霓虹）
row = clean_rows(row, [(8,0,729,92)], (250,400), feather=3)
save_asset("row_bg_v13", resize_by_scale(row,660*2,81*2), border=(50,50,60,60))

# 小数值框 (牌型比例): 从牌型行裁 x610..735,y516..590
vbox = crop_arr(A2,(650,514,793,581))  # 143x67
vbox = clean_rows(vbox, [(10,5,133,62)], (15,27), feather=3)
save_asset("value_box_small_v13", resize_by_scale(vbox,122*2,56*2), border=(36,36,36,36))

# 大数值框 (底皮奖池): 从底皮行裁 x560..787,y1107..1192
pbox = crop_arr(A2,(560,1098,778,1173))  # 218x75
pbox = clean_rows(pbox, [(10,5,208,70)], (18,32), feather=3)
save_asset("value_box_pool_v13", resize_by_scale(pbox,190*2,62*2), border=(44,44,44,44))

# ============================================================== rule row bg (screen3)
def _sstep(a,b,x):
    t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
def _round_depth(W,H,rect,r):
    yy,xx=np.mgrid[0:H,0:W].astype(np.float32)
    cx=(rect[0]+rect[2])/2.0; cy=(rect[1]+rect[3])/2.0
    hw=(rect[2]-rect[0])/2.0; hh=(rect[3]-rect[1])/2.0
    qx=np.abs(xx-cx)-(hw-r); qy=np.abs(yy-cy)-(hh-r)
    sdf=np.sqrt(np.maximum(qx,0)**2+np.maximum(qy,0)**2)+np.minimum(np.maximum(qx,qy),0)-r
    return -sdf,xx,yy
def _over(bg_rgb,bg_a,fg_rgb,fg_a):
    a=fg_a+bg_a*(1-fg_a)
    rgb=(fg_rgb*fg_a[...,None]+bg_rgb*(bg_a*(1-fg_a))[...,None])/np.maximum(a[...,None],1e-5)
    return rgb,a
# 规则行：干净重绘暗玻璃+红霓虹圆角（不再从效果图带字/带旧删除按钮区域裁切）
W,H=1320,476
depth,xx,yy=_round_depth(W,H,(3,3,W-3,H-3),46)
alpha=_sstep(0,1.3,depth); t=yy/H
top=np.array([19.,10.,13.]); mid=np.array([8.,4.,6.]); bot=np.array([15.,6.,9.])
rgb=np.zeros((H,W,3),np.float32)
for c in range(3):
    rgb[:,:,c]=np.where(t<0.45,top[c]+(mid[c]-top[c])*(t/0.45),mid[c]+(bot[c]-mid[c])*((t-0.45)/0.55))
rgb+= (np.clip((yy-(H-105))/105,0,1)**2)[...,None]*np.array([150.,14.,30.])*0.42
rgb+= (np.clip((xx-(W-110))/110,0,1)**2)[...,None]*np.array([140.,12.,28.])*0.26
rgb+= (np.clip((75-yy)/75,0,1)**2)[...,None]*np.array([42.,24.,27.])*0.5
rgb*= (1.0-0.28*(1-_sstep(0,9,depth)))[...,None]
rim=1.0-_sstep(1.4,3.2,depth)
w_bot=_sstep(H-85,H,yy); w_r=_sstep(W-85,W,xx); w_top=1-_sstep(0,75,yy)
red_w=np.maximum(np.clip(np.maximum(w_bot,np.maximum(w_r*0.78,w_top*0.22*w_r)),0,1),np.clip((w_r+w_top-0.8)*1.2,0,0.7))
silver=np.array([115.,92.,94.]); red=np.array([255.,68.,84.])
k=np.clip(0.40+0.75*np.maximum(w_bot,w_r),0.35,1.05)
rim_rgb=np.zeros((H,W,3),np.float32)
for c in range(3): rim_rgb[:,:,c]=(silver[c]*(1-red_w)+red[c]*red_w)*k
rim_rgb+=(np.exp(-(((xx-560)/110)**2))*w_bot*0.35)[...,None]*np.array([255.,185.,190.])
rgb=np.clip(rgb*(1-rim[...,None])+rim_rgb*rim[...,None],0,255)
ga=np.exp(-np.maximum(-depth,0)/4.2)*0.35*np.clip(np.maximum(w_bot,w_r),0,1)*(1-alpha)
grgb=np.zeros((H,W,3),np.float32); grgb[:]=[195.,16.,36.]
orgb,oa=_over(np.zeros((H,W,3),np.float32),np.zeros((H,W),np.float32),grgb,ga)
orgb,oa=_over(orgb,oa,rgb,alpha)
rrow_v13=Image.fromarray(np.dstack([np.clip(orgb,0,255),np.clip(oa*255,0,255)]).astype(np.uint8),"RGBA")
save_asset("rule_row_bg_v13", rrow_v13, border=(70,70,70,70))

# 删除按钮：重新绘制红色玻璃胶囊（文字由 Label 叠加）
W,H=220,88
depth,xx,yy=_round_depth(W,H,(3,3,W-3,H-3),30)
alpha=_sstep(0,1.15,depth); t=yy/H
top=np.array([232.,40.,54.]); mid=np.array([186.,12.,26.]); bot=np.array([136.,5.,18.])
rgb=np.zeros((H,W,3),np.float32)
for c in range(3):
    rgb[:,:,c]=np.where(t<0.42,top[c]+(mid[c]-top[c])*(t/0.42),mid[c]+(bot[c]-mid[c])*((t-0.42)/0.58))
rgb+=(np.exp(-(((yy-17)/11)**2)))[...,None]*np.array([62.,42.,44.])*0.9
rgb+=(np.clip((yy-(H-24))/24,0,1)**2)[...,None]*np.array([145.,34.,40.])*0.7
rim=1.0-_sstep(1.0,2.8,depth); bw=_sstep(H-34,H,yy)
k=np.clip(0.86+0.24*bw,0.8,1.12)
rim_rgb=np.zeros((H,W,3),np.float32); cl=np.array([255.,196.,196.]); cb=np.array([255.,72.,84.])
for c in range(3): rim_rgb[:,:,c]=(cl[c]*(1-bw)+cb[c]*bw)*k
rgb=np.clip(rgb*(1-rim[...,None])+rim_rgb*rim[...,None],0,255)
ga=np.exp(-np.maximum(-depth,0)/3.6)*0.36*(1-alpha)
grgb=np.zeros((H,W,3),np.float32); grgb[:]=[190.,12.,28.]
orgb,oa=_over(np.zeros((H,W,3),np.float32),np.zeros((H,W),np.float32),grgb,ga)
orgb,oa=_over(orgb,oa,rgb,alpha)
delbtn_v13=Image.fromarray(np.dstack([np.clip(orgb,0,255),np.clip(oa*255,0,255)]).astype(np.uint8),"RGBA")
save_asset("btn_delete_v13", delbtn_v13, border=(42,42,42,42))

# 抽水胶囊 (screen3 x250..605,y575..636)
pill = crop_arr(A3,(250,575,605,636))
pill = clean_rows(pill, [(86,10,270,52)], (28,72), feather=3)
save_asset("water_pill_v13", plate_rgba_from_arr(pill,312,52,26,inset=2), border=(52,52,52,52))

# 创建游戏规则金色按钮（带烘焙文字，静态；圆角蒙版去外部红底残留）
cbtn = R3.crop((48,1626,802,1729)).resize((660*2,88*2),Image.LANCZOS)
depth,xx,yy=_round_depth(1320,176,(2.0,1.5,1318.5,173.5),40)
ca=np.asarray(cbtn).astype(np.float32)
cbtn_v13=Image.fromarray(np.dstack([ca,np.clip(_sstep(0,1.25,depth)*255,0,255)]).astype(np.uint8),"RGBA")
save_asset("btn_create_gold_v13", cbtn_v13)

# 细分隔线（画一条带中间高光、两端渐隐的细线）
lw,lh=600,8
line=Image.new("RGBA",(lw,lh),(0,0,0,0)); ld=ImageDraw.Draw(line)
for x in range(lw):
    a=int(140*(1-abs((x-lw/2)/(lw/2))**2))
    ld.point((x,3),fill=(170,150,130,a)); ld.point((x,4),fill=(120,100,90,int(a*0.6)))
line.save(os.path.join(OUT,"line_h_v13.png"))
save_asset("line_h_v13", line.resize((lw*2,lh*2),Image.LANCZOS))

# ============================================================== titles (alpha)
# 奖池设置标题 from screen2 (x142..318,y235..284)
t_pool = matte_text(A2,(140,233,322,286),2)
save_asset("title_pool_v13", t_pool)
# 游戏规则标题 from screen3 (x118..278,y270..314)
t_rules= matte_text(A3,(116,268,282,318),2)
save_asset("title_rules_v13", t_rules)
# 创建游戏规则 title from image1 (x340..746,y60..138)
t_create=matte_text(A1,(336,58,750,142),2,gain=1.35)
save_asset("title_create_v13", t_create)

# ============================================================== dialog (image1)
# 面板 bbox x23..1062,y23..1345
db=(23,23,1062,1345)
darr=crop_arr(A1,db); dh,dw=darr.shape[:2]
inner=darr.copy()
for yy in range(dh):
    t=yy/max(1,dh-1)
    c=np.array([8,4,5],np.float32)+np.array([4,0,2],np.float32)*max(0,t-0.85)*3
    inner[yy,:,:]=c
m=np.zeros((dh,dw),np.float32); m[46:dh-44, 44:dw-44]=1
m=cv2.GaussianBlur(m,(0,0),7)
darr2=darr*(1-m[...,None])+inner*m[...,None]
dimg=resize_by_scale(darr2, 714*2,914*2)
save_asset("dialog_bg_v13", dimg)

# 弹窗内玻璃行 (地九王行 x62..1036,y402..524)
drow=crop_arr(A1,(62,402,1036,524)) # 974x122
drow=clean_rows(drow,[(8,0,958,122)],(500,700),feather=3)
save_asset("dialog_row_v13", resize_by_scale(drow,668*2,84*2), border=(60,60,64,64))

# 自动信息三栏条 (x56..1031,y958..1056)
stats=crop_arr(A1,(56,958,1031,1056)) # 975x98
# 清三栏文字，保留竖分隔线：local 分隔线约 x360 和 x688 (ref abs 416,744)
stats=clean_rows(stats,[(8,0,326,98),(344,0,638,98),(656,0,967,98)],(270,320),feather=3)
save_asset("dialog_stats_bg_v13", resize_by_scale(stats,668*2,68*2), border=(50,50,30,30))

# 底皮 chip on (x68..255,y271..381) / off (x270..456,y271..381)
chip_on=crop_arr(A1,(68,271,256,382)) # 188x111
chip_on=clean_rows(chip_on,[(22,10,166,100)],(12,24),feather=3)
save_asset("chip_on_v13", plate_rgba_from_arr(chip_on,128,76,18,inset=2), border=(48,48,48,48))
chip_off=crop_arr(A1,(270,271,457,382))
chip_off=clean_rows(chip_off,[(22,10,166,100)],(12,24),feather=3)
save_asset("chip_off_v13", plate_rgba_from_arr(chip_off,128,76,18,inset=2), border=(48,48,48,48))

# 抽水快捷 on (5% x648..826,y706..787) / off (0% x77..252,y706..787)
q_on=crop_arr(A1,(648,706,826,787))
q_on=clean_rows(q_on,[(20,10,158,72)],(10,22),feather=3)
save_asset("quick_on_v13", plate_rgba_from_arr(q_on,122,54,16,inset=2), border=(40,40,40,40))
q_off=crop_arr(A1,(77,706,253,787))
q_off=clean_rows(q_off,[(20,10,156,72)],(10,22),feather=3)
save_asset("quick_off_v13", plate_rgba_from_arr(q_off,122,54,16,inset=2), border=(40,40,40,40))

# 步进按钮 (减 x84..204,y602..694)
step=crop_arr(A1,(84,602,205,695)) # 121x93
step=clean_rows(step,[(28,20,94,74)],(10,24),feather=3)
save_asset("step_btn_v13", plate_rgba_from_arr(step,82,62,18,inset=2), border=(36,36,36,36))

# 宽数值框 (x264..829,y602..694)
wide=crop_arr(A1,(264,602,830,695)) # 566x93
wide=clean_rows(wide,[(150,14,420,80)],(30,110),feather=4)
save_asset("value_box_wide_v13", plate_rgba_from_arr(wide,388,62,18,inset=2), border=(60,60,60,60))

# 取消按钮 (x60..524,y1171..1291) / 创建并开房 (x563..1034,y1171..1291)
cancel=crop_arr(A1,(60,1171,525,1291)) # 465x120
cancel=clean_rows(cancel,[(130,20,335,100)],(36,110),feather=4)
save_asset("btn_cancel_v13", plate_rgba_from_arr(cancel,320,82,24,inset=2), border=(64,64,64,64))
gold=crop_arr(A1,(563,1171,1035,1291)) # 472x120
gold=clean_rows(gold,[(96,20,385,101)],(30,80),feather=4)
save_asset("btn_gold_v13", plate_rgba_from_arr(gold,322,82,24,inset=2), border=(64,64,64,64))

json.dump(IDS, open(os.path.join(SRC,"settings_ids_v13.json"),"w",encoding="utf-8"), ensure_ascii=False, indent=2)

# ============================================================== contact sheet
_sheet_names=["topbar_settings_v13","panel_settings_v13","tab_on_v13","tab_off_v13","toggle_on_v13","toggle_off_v13","row_switch_v13","row_bg_v13","value_box_small_v13","value_box_pool_v13","rule_row_bg_v13","btn_delete_v13","water_pill_v13","btn_create_gold_v13","title_pool_v13","title_rules_v13","title_create_v13","dialog_bg_v13","dialog_row_v13","dialog_stats_bg_v13","chip_on_v13","chip_off_v13","quick_on_v13","quick_off_v13","step_btn_v13","value_box_wide_v13","btn_cancel_v13","btn_gold_v13","star_badge_v13"]
files=[(n, Image.open(os.path.join(OUT,n+".png"))) for n in _sheet_names]
# 缩略图拼板
cols=4; cell_w=420; cell_h=360
sheet=Image.new("RGB",(cols*cell_w, math.ceil(len(files)/cols)*cell_h),(24,24,28))
sdr=ImageDraw.Draw(sheet)
for i,(nm,im) in enumerate(files):
    im2=im.convert("RGBA")
    sc=min((cell_w-20)/im2.width,(cell_h-40)/im2.height,1.0)
    im3=im2.resize((max(1,int(im2.width*sc)),max(1,int(im2.height*sc))),Image.LANCZOS)
    cx=(i%cols)*cell_w+(cell_w-im3.width)//2; cy=(i//cols)*cell_h+28+(cell_h-30-im3.height)//2
    sheet.paste(im3,(cx,cy),im3)
    sdr.text(((i%cols)*cell_w+8,(i//cols)*cell_h+6),nm,fill=(220,220,220))
sheet.save(os.path.join(PREV,"assets_sheet.png"))
print("done", len(files), "assets")
