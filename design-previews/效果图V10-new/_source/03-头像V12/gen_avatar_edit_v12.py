# -*- coding: utf-8 -*-
"""更换头像界面 V12 黑红风格素材生成（基于效果图裁切 + 程序化玻璃边框）"""
from PIL import Image, ImageDraw, ImageFilter
import numpy as np, os, json, uuid

ROOT = "/Volumes/SSD/qing"
MOCK = os.path.join(ROOT, "design-previews/效果图V10-new/03-头像V12/更换头像界面效果图.png")
OUT = os.path.join(ROOT, "assets/resources/UI/avatar_edit")
os.makedirs(OUT, exist_ok=True)

mock_orig = Image.open(MOCK).convert("RGB")
# 效果图四周带深灰画框；标准内容区在原图坐标 (17,45)-(1017,2231) = 1000x2186
CONTENT_BOX = (17, 45, 1017, 2231)
mock = mock_orig.crop(CONTENT_BOX).resize((750, 1624), Image.LANCZOS)

def crop_norm(x0, y0, x1, y1):
    """按 750x1624 标准坐标从原图内容区裁切，保留原始分辨率"""
    sx = (CONTENT_BOX[2] - CONTENT_BOX[0]) / 750.0
    sy = (CONTENT_BOX[3] - CONTENT_BOX[1]) / 1624.0
    box = (int(round(CONTENT_BOX[0] + x0 * sx)), int(round(CONTENT_BOX[1] + y0 * sy)),
           int(round(CONTENT_BOX[0] + x1 * sx)), int(round(CONTENT_BOX[1] + y1 * sy)))
    return mock_orig.crop(box)

def write_meta(png_path, w, h):
    meta_path = png_path + ".meta"
    raw_uuid = str(uuid.uuid4())
    sub_uuid = str(uuid.uuid4())
    name = os.path.splitext(os.path.basename(png_path))[0]
    meta = {
        "ver": "2.3.7", "uuid": raw_uuid, "importer": "texture", "type": "sprite",
        "wrapMode": "clamp", "filterMode": "bilinear", "premultiplyAlpha": False,
        "genMipmaps": False, "packable": False, "width": w, "height": h, "platformSettings": {},
        "subMetas": {name: {
            "ver": "1.0.6", "uuid": sub_uuid, "importer": "sprite-frame",
            "rawTextureUuid": raw_uuid, "trimType": "none", "trimThreshold": 1,
            "rotated": False, "offsetX": 0, "offsetY": 0, "trimX": 0, "trimY": 0,
            "width": w, "height": h, "rawWidth": w, "rawHeight": h,
            "borderTop": 0, "borderBottom": 0, "borderLeft": 0, "borderRight": 0, "subMetas": {}
        }}
    }
    json.dump(meta, open(meta_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    return sub_uuid

def save(png_name, im):
    p = os.path.join(OUT, png_name)
    im.save(p, optimize=True)
    u = write_meta(p, im.width, im.height)
    print(png_name, im.size, im.mode, u)

def rounded_mask(size, rect, radius, scale=1):
    m = Image.new("L", size, 0)
    d = ImageDraw.Draw(m)
    d.rounded_rectangle([v*scale for v in rect], radius=radius*scale, fill=255)
    return m


# 0) 黑红压暗版页面背景：基于现有酒吧背景图调成黑红夜色，不使用效果图整图
def make_bg():
    src = Image.open(os.path.join(ROOT, "assets/V7/announcement_detail_plain_bg_v8.png")).convert("RGB")
    # 居中裁成 750:1624 并 resize
    tw, th = 750, 1624
    sw, sh = src.size
    scale = max(tw/sw, th/sh)
    nw, nh = int(round(sw*scale)), int(round(sh*scale))
    im = src.resize((nw,nh), Image.LANCZOS).crop(((nw-tw)//2,(nh-th)//2,(nw-tw)//2+tw,(nh-th)//2+th))
    arr = np.array(im).astype(np.float32)/255.0
    lum = arr[:,:,0]*0.299 + arr[:,:,1]*0.587 + arr[:,:,2]*0.114
    # 保留少量原色但压成暗暖色
    arr = arr*0.22 + np.stack([lum*0.52, lum*0.30, lum*0.28], axis=2)*0.55
    arr = np.clip(arr, 0, 1)
    out = Image.fromarray((arr*255).astype(np.uint8), "RGB").convert("RGBA")
    yy, xx = np.mgrid[0:th, 0:tw]
    # 顶部和底部红色暗角
    top_glow = np.exp(-((yy-0)/95.0)**2)[:,:,None]*np.array([68, 12, 14, 0],dtype=np.float32)
    bot_glow = np.exp(-((th-yy)/220.0)**2)[:,:,None]*np.array([62, 10, 12, 0],dtype=np.float32)
    glow = Image.fromarray(np.clip(top_glow+bot_glow,0,255).astype(np.uint8), "RGBA")
    out = Image.alpha_composite(out, glow)
    # 四周暗角
    v = np.clip(((xx-tw/2)/(tw/2))**2*0.28 + ((yy-th/2)/(th/2))**2*0.30, 0, 0.6)
    vig = np.zeros((th,tw,4),dtype=np.uint8); vig[:,:,3] = (v*255).astype(np.uint8)
    out = Image.alpha_composite(out, Image.fromarray(vig,"RGBA"))
    return out.convert("RGB")
save("ae_bg.png", make_bg())

# 1) 顶部栏（含返回箭头），按标准内容区裁切；逻辑 750x102
top = crop_norm(0, 0, 750, 102).resize((1500, 204), Image.LANCZOS).convert("RGBA")
save("ae_topbar.png", top)

# 2) 顶部当前头像红色光环 210x210，中间透明（程序化，避免带入旧背景）
def make_avatar_ring():
    logical = 200; W = logical*2; SS=2; cw=W*SS; S=4; C=cw/2
    canvas = Image.new("RGBA",(cw,cw),(0,0,0,0))
    # 红色外发光
    glow = Image.new("RGBA",(cw,cw),(0,0,0,0)); gd = ImageDraw.Draw(glow)
    gd.ellipse([C-90*S,C-90*S,C+90*S,C+90*S], outline=(255,42,50,205), width=6*S)
    glow = glow.filter(ImageFilter.GaussianBlur(5*S)); canvas.alpha_composite(glow)
    glow2 = Image.new("RGBA",(cw,cw),(0,0,0,0)); g2 = ImageDraw.Draw(glow2)
    g2.ellipse([C-88*S,C-88*S,C+88*S,C+88*S], outline=(255,86,78,170), width=2*S)
    glow2 = glow2.filter(ImageFilter.GaussianBlur(1.5*S)); canvas.alpha_composite(glow2)
    d = ImageDraw.Draw(canvas)
    r_out = 87.0*S; r_in = 82.0*S
    d.ellipse([C-r_out,C-r_out,C+r_out,C+r_out], fill=(12,8,9,255))
    d.ellipse([C-r_out,C-r_out,C+r_out,C+r_out], outline=(214,172,106,255), width=int(2.4*S))
    rr = r_out-2.4*S
    d.ellipse([C-rr,C-rr,C+rr,C+rr], outline=(118,80,42,255), width=max(1,int(1.0*S)))
    d.arc([C-r_out,C-r_out,C+r_out,C+r_out], start=20, end=160, fill=(255,88,78,200), width=int(1.8*S))
    arr = np.array(canvas)
    yy,xx = np.mgrid[0:cw,0:cw]
    rd = np.sqrt((xx-C)**2+(yy-C)**2)
    arr[rd < r_in-0.5, 3] = 0
    band = (rd >= r_in-0.5) & (rd < r_in+0.5)
    arr[band,3] = (arr[band,3]*(rd[band]-(r_in-0.5))).astype(np.uint8)
    return Image.fromarray(arr,"RGBA").resize((W,W), Image.LANCZOS)
save("ae_avatar_ring.png", make_avatar_ring())

# 3) 昵称输入框 566x96（2x 输出）
def make_name_box():
    W,H = 586*2, 96*2
    SS=2
    cw,ch = W*SS, H*SS
    S=2*SS  # 4x logical
    glow = Image.new("RGBA",(cw,ch),(0,0,0,0))
    gd = ImageDraw.Draw(glow)
    rect = [6*S,6*S,(586-6)*S,(96-6)*S]
    gd.rounded_rectangle(rect, radius=22*S, fill=(255,45,55,190))
    glow = glow.filter(ImageFilter.GaussianBlur(8*S))
    canvas = Image.new("RGBA",(cw,ch),(0,0,0,0))
    canvas.alpha_composite(glow)
    # 黑玻璃底
    mask = rounded_mask((cw,ch),(6,6,580,90),22,S)
    grad = Image.new("RGBA",(cw,ch),(0,0,0,0))
    ga = np.zeros((ch,cw,4), dtype=np.uint8)
    t = np.linspace(0,1,ch)[:,None]
    ga[:,:,0] = (22*(1-t)+7*t).astype(np.uint8)
    ga[:,:,1] = (14*(1-t)+5*t).astype(np.uint8)
    ga[:,:,2] = (15*(1-t)+6*t).astype(np.uint8)
    ga[:,:,3] = 252
    grad = Image.fromarray(ga,"RGBA")
    grad.putalpha(mask)
    canvas.alpha_composite(grad)
    d = ImageDraw.Draw(canvas)
    # 暗红内发光 + 金边
    d.rounded_rectangle(rect, radius=22*S, outline=(255,55,62,95), width=max(1,int(2.2*S)))
    inset = 2*S
    r2 = [rect[0]+inset, rect[1]+inset, rect[2]-inset, rect[3]-inset]
    d.rounded_rectangle(r2, radius=20*S, outline=(176,134,78,255), width=max(1,int(1.6*S)))
    # 顶部高光细线
    d.line([(40*S,9*S),(546*S,9*S)], fill=(255,110,105,85), width=max(1,int(0.8*S)))
    return canvas.resize((W,H), Image.LANCZOS)
save("ae_name_box.png", make_name_box())

# 4) 换一批头像 胶囊底 190x56（2x 输出）
def make_batch_btn():
    W,H=190*2,56*2; SS=2; cw,ch=W*SS,H*SS; S=2*SS
    glow=Image.new("RGBA",(cw,ch),(0,0,0,0)); gd=ImageDraw.Draw(glow)
    rect=[4*S,4*S,(190-4)*S,(56-4)*S]
    gd.rounded_rectangle(rect,radius=25*S,fill=(255,38,45,150))
    glow=glow.filter(ImageFilter.GaussianBlur(5*S))
    canvas=Image.new("RGBA",(cw,ch),(0,0,0,0)); canvas.alpha_composite(glow)
    mask=rounded_mask((cw,ch),(4,4,186,52),25,S)
    t=np.linspace(0,1,ch)[:,None]
    ga=np.zeros((ch,cw,4),dtype=np.uint8)
    ga[:,:,0]=(62*(1-t)+12*t).astype(np.uint8)
    ga[:,:,1]=(14*(1-t)+6*t).astype(np.uint8)
    ga[:,:,2]=(16*(1-t)+7*t).astype(np.uint8)
    ga[:,:,3]=252
    grad=Image.fromarray(ga,"RGBA"); grad.putalpha(mask); canvas.alpha_composite(grad)
    d=ImageDraw.Draw(canvas)
    d.rounded_rectangle(rect,radius=25*S,outline=(192,105,68,255),width=max(1,int(1.6*S)))
    d.rounded_rectangle([7*S,7*S,(190-7)*S,(56-7)*S],radius=22*S,outline=(255,65,70,95),width=max(1,int(1.2*S)))
    d.line([(24*S,6*S),(166*S,6*S)],fill=(255,170,130,120),width=max(1,int(1*S)))
    return canvas.resize((W,H),Image.LANCZOS)
save("ae_batch_btn.png", make_batch_btn())

# 5) 头像选择面板：从标准内容区裁外框并清空内部头像与底部按钮文字
PX0,PY0,PX1,PY1 = 51,528,698,1286  # 647x758
panel = crop_norm(PX0,PY0,PX1,PY1).resize(((PX1-PX0)*2,(PY1-PY0)*2), Image.LANCZOS).convert("RGBA")
W,H = (PX1-PX0)*2, (PY1-PY0)*2
# 干净内部纹理：取面板中下部空白区域（2x 图内坐标）
src = panel.crop((60, 1000, 60+586*2, 1000+130*2)).resize((586*2, 703*2), Image.LANCZOS)
panel.paste(src, (60, 60))
# 边缘柔和透明蒙版 + 外发光（内缩保留边框）
base_mask = Image.new("L",(W,H),0)
ImageDraw.Draw(base_mask).rounded_rectangle([7*2,13*2,(W//2-7)*2,(H//2-13)*2], radius=22*2, fill=255)
glow = Image.new("RGBA",(W,H),(0,0,0,0))
ImageDraw.Draw(glow).rounded_rectangle([7*2,13*2,(W//2-7)*2,(H//2-13)*2], radius=22*2, outline=(255,36,42,150), width=6*2)
glow = glow.filter(ImageFilter.GaussianBlur(7*2))
out = Image.new("RGBA",(W,H),(0,0,0,0))
out.alpha_composite(glow)
panel.putalpha(base_mask)
out.alpha_composite(panel)
save("ae_panel.png", out)

# 6) 确认修改按钮（含锁图标和文字），按标准内容区裁切
bx0,by0,bx1,by1 = 212,1188,532,1264  # 320x76 逻辑，含少量留白
oc = crop_norm(bx0,by0,bx1,by1).resize(((bx1-bx0)*2,(by1-by0)*2), Image.LANCZOS).convert("RGBA")
cw2,ch2 = oc.size
m = Image.new("L",(cw2,ch2),0)
ImageDraw.Draw(m).rounded_rectangle([4,4,cw2-4,ch2-4], radius=30, fill=255)
m = m.filter(ImageFilter.GaussianBlur(2.0))
oc.putalpha(m)
save("ae_confirm_btn.png", oc)

# 7) 圆形头像槽位普通金边 + 选中红色霓虹光环（2x 输出）
def make_slot_ring(sel):
    logical = 114 if sel else 104
    W=logical*2
    SS=2; cw=W*SS; S=4  # 4x logical
    C=cw/2
    canvas=Image.new("RGBA",(cw,cw),(0,0,0,0))
    r_in = 44.0*S
    r_out = 47.5*S if not sel else 48.5*S
    # 外发光
    glow=Image.new("RGBA",(cw,cw),(0,0,0,0)); gd=ImageDraw.Draw(glow)
    if sel:
        gd.ellipse([C-53*S,C-53*S,C+53*S,C+53*S],outline=(255,40,48,235),width=10*S)
        glow=glow.filter(ImageFilter.GaussianBlur(6*S))
        canvas.alpha_composite(glow)
        glow2=Image.new("RGBA",(cw,cw),(0,0,0,0)); g2=ImageDraw.Draw(glow2)
        g2.ellipse([C-51*S,C-51*S,C+51*S,C+51*S],outline=(255,80,70,190),width=4*S)
        glow2=glow2.filter(ImageFilter.GaussianBlur(2*S)); canvas.alpha_composite(glow2)
    else:
        gd.ellipse([C-51*S,C-51*S,C+51*S,C+51*S],outline=(190,40,45,105),width=5*S)
        glow=glow.filter(ImageFilter.GaussianBlur(4*S)); canvas.alpha_composite(glow)
    d=ImageDraw.Draw(canvas)
    # 暗底圈
    d.ellipse([C-r_out,C-r_out,C+r_out,C+r_out], fill=(10,7,8,255))
    # 金/红描边环
    ring_w = 3.2*S if not sel else 3.6*S
    if sel:
        d.ellipse([C-r_out,C-r_out,C+r_out,C+r_out], outline=(255,110,90,255), width=int(ring_w))
        rr=r_out-2.4*S
        d.ellipse([C-rr,C-rr,C+rr,C+rr], outline=(255,232,205,255), width=max(1,int(1.4*S)))
    else:
        d.ellipse([C-r_out,C-r_out,C+r_out,C+r_out], outline=(188,146,86,255), width=int(ring_w))
        rr=r_out-2.4*S
        d.ellipse([C-rr,C-rr,C+rr,C+rr], outline=(104,78,44,255), width=max(1,int(1.2*S)))
    # 中心扣空
    hole=Image.new("RGBA",(cw,cw),(0,0,0,0)); hd=ImageDraw.Draw(hole)
    hd.ellipse([C-r_in,C-r_in,C+r_in,C+r_in],fill=(0,0,0,0))
    arr=np.array(canvas)
    yy,xx=np.mgrid[0:cw,0:cw]
    rr=np.sqrt((xx-C)**2+(yy-C)**2)
    arr[rr<r_in-0.5,3]=0
    # 内缘抗锯齿
    band=(rr>=r_in-0.5)&(rr<r_in+0.5)
    arr[band,3]=(arr[band,3]*(rr[band]-(r_in-0.5))).astype(np.uint8)
    return Image.fromarray(arr,"RGBA").resize((W,W),Image.LANCZOS)
save("ae_slot_ring.png", make_slot_ring(False))
save("ae_slot_ring_sel.png", make_slot_ring(True))

# 8) 清除 X 按钮 44x44（2x 输出）
def make_clear_x():
    logical=44; W=logical*2; SS=2; cw=W*SS; S=4
    canvas=Image.new("RGBA",(cw,cw),(0,0,0,0)); d=ImageDraw.Draw(canvas)
    C=cw/2
    d.ellipse([C-19*S,C-19*S,C+19*S,C+19*S], fill=(20,12,10,235), outline=(185,145,88,255), width=int(1.8*S))
    d.ellipse([C-16.5*S,C-16.5*S,C+16.5*S,C+16.5*S], outline=(92,44,30,255), width=int(1.0*S))
    for a,b in [((-7,-7),(7,7)),((-7,7),(7,-7))]:
        d.line([(C+a[0]*S,C+a[1]*S),(C+b[0]*S,C+b[1]*S)], fill=(236,205,150,255), width=int(2.6*S))
    return canvas.resize((W,W),Image.LANCZOS)
save("ae_clear_x.png", make_clear_x())
