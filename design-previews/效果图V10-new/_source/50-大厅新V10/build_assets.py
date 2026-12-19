# -*- coding: utf-8 -*-
"""大厅 V10-new（IMG_5086）1:1 切图生成：从 2x 设计稿裁切并清理动态区域，保留原 png.meta/UUID。"""
import os, json, math
import numpy as np, cv2
from PIL import Image, ImageDraw

ROOT = "/Volumes/SSD/qing"
DESIGN = "/Users/yy/Downloads/IMG_5086.PNG"
OUT = os.path.join(ROOT, "assets/V10/02-大厅")
os.makedirs(OUT, exist_ok=True)
D = Image.open(DESIGN).convert("RGB").resize((1500, 3248), Image.LANCZOS)
DA = np.array(D)  # 2x, (x,y) -> DA[2*y,2*x]

def crop(x0, y0, x1, y1):
    """logical 750 coords -> 2x crop"""
    return D.crop((int(x0*2), int(y0*2), int(x1*2), int(y1*2)))

def inpaint_patch(img, rects, radius=6, scale=2):
    """在 img(PIL 2x, 已放大) 上按逻辑坐标矩形 inpaint。rects 使用逻辑 750 坐标。"""
    arr = np.array(img)
    h, w = arr.shape[:2]
    small = cv2.resize(arr, (w//scale, h//scale), interpolation=cv2.INTER_AREA)
    mask = np.zeros(small.shape[:2], np.uint8)
    for (x0,y0,x1,y1) in rects:
        sx0, sy0, sx1, sy1 = int(x0), int(y0), int(x1), int(y1)
        mask[max(0,sy0):max(0,sy1), max(0,sx0):max(0,sx1)] = 255
    filled = cv2.inpaint(small, mask, 5, cv2.INPAINT_TELEA)
    filled = cv2.resize(filled, (w, h), interpolation=cv2.INTER_CUBIC)
    # 只在 mask 区域替换，带一点羽化（mask/small 为逻辑分辨率）
    m = cv2.resize(mask, (w, h), interpolation=cv2.INTER_LINEAR).astype(np.float32)/255.0
    m = cv2.GaussianBlur(m, (0,0), 1.2)[...,None]
    out = (arr.astype(np.float32)*(1-m) + filled.astype(np.float32)*m).clip(0,255).astype(np.uint8)
    return Image.fromarray(out)

def clean_rects_hfill(img, rects):
    """逐行从左右边缘内部取样做水平线性插值（保留竖向高光/渐变，适合胶囊内部文字）。"""
    arr = np.array(img).astype(np.float32)
    H, W = arr.shape[:2]
    for (x0,y0,x1,y1) in rects:
        px0,py0,px1,py1 = int(round(x0*2)),int(round(y0*2)),int(round(x1*2)),int(round(y1*2))
        px0=max(2,px0); py0=max(0,py0); px1=min(W-2,px1); py1=min(H,py1)
        left = arr[py0:py1, px0-2:px0].mean(axis=1)
        right = arr[py0:py1, px1:px1+2].mean(axis=1)
        k = np.linspace(0,1,px1-px0,dtype=np.float32)[None,:,None]
        arr[py0:py1, px0:px1] = left[:,None,:]*(1-k) + right[:,None,:]*k
    return Image.fromarray(arr.clip(0,255).astype(np.uint8))

def clean_inpaint_full(img, rects=None, circles=None, radius=10):
    """在 2x 全分辨率上直接 inpaint（rects/circles 为逻辑坐标）。"""
    arr = np.array(img)
    H, W = arr.shape[:2]
    mask = np.zeros((H, W), np.uint8)
    for (x0,y0,x1,y1) in (rects or []):
        mask[max(0,int(y0*2)):min(H,int(y1*2)), max(0,int(x0*2)):min(W,int(x1*2))] = 255
    for (cx,cy,r) in (circles or []):
        yy, xx = np.mgrid[0:H, 0:W]
        m = ((xx/2-cx)**2 + (yy/2-cy)**2) <= r*r
        mask[m] = 255
    out = cv2.inpaint(arr, mask, radius, cv2.INPAINT_TELEA)
    return Image.fromarray(out)

def clean_rects_linear(img, rects, mode="v"):
    """在 2x 图上按逻辑坐标矩形做线性插值清理（mode=v 垂直方向插值，mode=h 水平方向插值），保留周围渐变。"""
    arr = np.array(img).astype(np.float32)
    H, W = arr.shape[:2]
    for (x0,y0,x1,y1) in rects:
        px0, py0, px1, py1 = int(round(x0*2)), int(round(y0*2)), int(round(x1*2)), int(round(y1*2))
        px0=max(1,px0); py0=max(1,py0); px1=min(W-1,px1); py1=min(H-1,py1)
        if px1<=px0 or py1<=py0: continue
        if mode == "v":
            top = arr[max(0,py0-4):py0, px0:px1].mean(axis=0)
            bot = arr[py1:min(H,py1+4), px0:px1].mean(axis=0)
            k = np.linspace(0,1,py1-py0, dtype=np.float32)[:,None,None]
            arr[py0:py1, px0:px1] = top[None,:,:]*(1-k) + bot[None,:,:]*k
        else:
            left = arr[py0:py1, max(0,px0-4):px0].mean(axis=1)
            right = arr[py0:py1, px1:min(W,px1+4)].mean(axis=1)
            k = np.linspace(0,1,px1-px0, dtype=np.float32)[None,:,None]
            arr[py0:py1, px0:px1] = left[:,None,:]*(1-k) + right[:,None,:]*k
    return Image.fromarray(arr.clip(0,255).astype(np.uint8))

def circle_mask_alpha(img, cx, cy, r, mode="inside", feather=1.5):
    """img 为 2x 局部图，cx/cy/r 为同图像素坐标（2x）。"""
    arr = np.array(img.convert("RGBA"))
    h, w = arr.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    d = np.sqrt((xx-cx)**2 + (yy-cy)**2)
    if mode == "inside":   # 圆内不透明，圆外透明
        a = np.clip((r + feather - d) / (2*feather), 0, 1)
    else:                  # 圆外环：r 为内半径，外半径 outer
        raise ValueError
    arr[...,3] = (arr[...,3].astype(np.float32)*a).astype(np.uint8)
    return Image.fromarray(arr)

def alpha_from_dark_text(img, box2, radius=0.7, bias=0.0):
    """从深色背景提取白色文字/图标 RGBA（alpha 取亮度）。box2 为 2x 像素框。"""
    sub = np.array(img.crop(box2).convert("RGB")).astype(np.float32)
    lum = sub.max(axis=2)
    mn = sub.min(axis=2)
    # 白色/灰色文字
    a = np.clip((lum - 70.0) / 150.0, 0, 1)
    if bias:
        a = np.clip(a + bias, 0, 1)
    out = np.zeros((sub.shape[0], sub.shape[1], 4), np.uint8)
    out[...,0] = sub[...,0]; out[...,1] = sub[...,1]; out[...,2] = sub[...,2]
    out[...,3] = (a*255).astype(np.uint8)
    return Image.fromarray(out)

def overwrite_png(name, img):
    path = os.path.join(OUT, name + ".png")
    img.save(path)
    meta_path = path + ".meta"
    if os.path.exists(meta_path):
        m = json.load(open(meta_path))
        w, h = img.size
        m["width"] = w; m["height"] = h
        for sm in m.get("subMetas", {}).values():
            if "rawWidth" in sm:
                sm["rawWidth"] = w; sm["rawHeight"] = h
                sm["width"] = w; sm["height"] = h
        json.dump(m, open(meta_path, "w"), ensure_ascii=False, indent=2)
    else:
        raise RuntimeError("missing meta for " + name)

def make_meta(name, w, h):
    """新资源 meta（当前未新增资源时不用）。"""
    raise NotImplementedError

# ---------- 1. 背景：擦除所有叠层（在 1x 逻辑坐标系做 mask/inpaint，再 2x 输出） ----------
# 之前把 2x 图缩到 1/4 后仍按逻辑坐标 //4 映射，实际只擦掉了左上半屏，右半/下半卡片仍烘焙在背景里。
d1 = np.array(D.resize((750, 1624), Image.LANCZOS))
mask = np.zeros((1624, 750), np.uint8)
rects = [
    (4, 50, 364, 180),        # 顶部品牌牌匾
    (8, 154, 742, 334),       # 资料卡
    (8, 316, 742, 404),       # 额度条
    (10, 386, 380, 462),      # 全/小/中/大 胶囊
    (370, 402, 428, 460),     # 有空位 复选框
    (435, 410, 514, 452),     # 有空位 文字
    (516, 384, 736, 460),     # 加入房间 按钮
    (0, 456, 750, 1304),      # 房间列表整区（含卡片外发光）
    (0, 1278, 750, 1582),     # 底部筹码 + NG 徽章 + 导航
]
for (x0, y0, x1, y1) in rects:
    mask[y0:y1, x0:x1] = 255
# 背景被 UI 遮住的区域在设计稿里基本是纯黑（实测 RGB≈1~3）；大区域直接填近黑并羽化边界，
# 不用 TELEA inpaint（全宽大 mask 会把卡片亮边传播成亮条纹）。
fill2 = np.full((3248, 1500, 3), 2, np.float32)
m2 = cv2.resize(mask, (1500, 3248), interpolation=cv2.INTER_NEAREST).astype(np.float32) / 255.0
m2 = cv2.GaussianBlur(m2, (0, 0), 4)[..., None]
bg2 = (DA.astype(np.float32) * (1 - m2) + fill2 * m2).clip(0, 255).astype(np.uint8)
overwrite_png("lobby_bg", Image.fromarray(bg2))

# ---------- 2. 品牌牌匾 ----------
overwrite_png("lobby_brand", crop(16,67,352,166))

# ---------- 3. 资料卡 ----------
prof = crop(20,168,730,322)  # 710x154 logical; 局部2x 原点(20,168)
prof = clean_inpaint_full(prof, rects=[
    (140,44,222,84),       # name
    (140,96,265,120),      # id
    (290,90,322,122),      # copy icon
], radius=8)
prof = clean_rects_hfill(prof, [
    (470,34,586,60),       # gold 数字
    (470,86,586,116),      # stone 数字
])
# 头像内圈：保留红金环，只把内部照片清成深色（动态头像 84px 盖在上层）
pa = np.array(prof).astype(np.float32)
pyy, pxx = np.mgrid[0:pa.shape[0], 0:pa.shape[1]]
pdd = np.sqrt((pxx/2-75.0)**2 + (pyy/2-77.0)**2)
mask_in = np.clip((44.2 - pdd)/0.9, 0, 1)[...,None]
pa = pa*(1-mask_in) + np.array([9,5,7], dtype=np.float32)*mask_in
prof = Image.fromarray(pa.clip(0,255).astype(np.uint8))
overwrite_png("lobby_profile_bg", prof)

# 复制图标（圆内透明底）
icon = crop(306,258,341,293)  # 35x35 逻辑
# 2x 局部内中心 (17.5*2,17*2)? 设计中心(323.5,275.5) -> (17.5,17.5)
arr = np.array(icon).astype(np.float32)
hh, ww = arr.shape[:2]
yy, xx = np.mgrid[0:hh, 0:ww]
dd = np.sqrt((xx/2-17.5)**2 + (yy/2-17.5)**2)
# 只保留圆内（半径 13.5）并羽化
a = np.clip((14.2 - dd)/1.6, 0, 1)
rgba = np.dstack([arr.astype(np.uint8), (a*255).astype(np.uint8)])
overwrite_png("lobby_copy_icon", Image.fromarray(rgba))

# ---------- 4. 额度条 ----------
quota = crop(20,326,730,394)  # 710x68 原点(20,326)
quota = clean_inpaint_full(quota, rects=[(67,39,99,52),(427,39,459,52)], radius=6)
overwrite_png("lobby_quota_bg", quota)

# ---------- 5. 筛选条 ----------
# tabs_bg: 346x54 原点(22,398)
tabs = crop(22,398,368,452)
tabs_orig = tabs.copy()
# 仅清掉红色选中胶囊（圆角矩形 mask），用深色玻璃渐变覆盖，保留四个字与药丸外框
ta = np.array(tabs).astype(np.float32)
H, W = ta.shape[:2]
yy, xx = np.mgrid[0:H, 0:W]
lx = xx/2; ly = yy/2
cx0, cy0, cx1, cy1 = 7, 4, 101, 54
rx, ry = 47, 25
qx = np.abs(lx - (cx0+cx1)/2) - (rx - ry)
qy = np.abs(ly - (cy0+cy1)/2)
dist = np.sqrt(np.maximum(qx,0)**2 + qy**2) + np.minimum(np.maximum(qx,qy),0) - ry
capmask = dist < 0.3
alpha = np.clip((-dist+0.3)/1.4 + 0.5, 0, 1)[...,None]
# 与未选中标签一致的深色玻璃：上略亮下略暗
tgrad = np.clip((ly - 10.0)/40.0, 0, 1)[...,None]
fillcol = np.array([12,10,11],dtype=np.float32)*(1-tgrad) + np.array([5,5,6],dtype=np.float32)*tgrad
ta = ta*(1-alpha) + fillcol*alpha
tabs = Image.fromarray(ta.clip(0,255).astype(np.uint8))
capmask = dist < 0.5
# 恢复胶囊区域内原始白字“全”
ta=np.array(tabs); to=np.array(tabs_orig)
lum=to.max(axis=2); mn=to.min(axis=2)
wm=capmask & (lum>150) & ((lum.astype(int)-mn.astype(int))<70)
ta[wm]=to[wm]
tabs=Image.fromarray(ta)
overwrite_png("lobby_tabs_bg", tabs)

# tab_on 红色胶囊 88x44 原点(32,405)，中心挖掉“全”白字，叠在任何 tab 上都能透出底图文字
cap = crop(32,405,120,449).convert("RGBA")
ca = np.array(cap).astype(np.float32)
ch, cw = ca.shape[:2]
rgb = ca[...,:3]
lum = rgb.max(axis=2); mn = rgb.min(axis=2)
white = (lum > 150) & ((lum-mn) < 70)
# 圆心区域 30x30 内白色字挖洞
yy, xx = np.mgrid[0:ch, 0:cw]
white = white & (np.abs(xx/2-44) < 24) & (np.abs(yy/2-22) < 22)
alpha = np.ones((ch,cw), np.float32)*255
alpha[white] = 0
# 胶囊圆角外透明
d_shadow = np.minimum(np.minimum(xx, cw-1-xx)/2.0, np.minimum(yy, ch-1-yy)/2.0)
# 用椭圆圆角遮罩：半径 22
rx, ry = 44.0, 22.0
qx = np.abs(xx/2 - 44.0) - (rx - ry)
qy = np.abs(yy/2 - 22.0)
dist = np.sqrt(np.maximum(qx,0)**2 + qy**2) + np.minimum(np.maximum(qx,qy),0) - ry
shape = np.clip((-dist)/1.2 + 0.5, 0, 1)
alpha = alpha * shape
ca[...,3] = alpha
overwrite_png("lobby_tab_on", Image.fromarray(ca.astype(np.uint8)))

# 勾选框 34x34 原点(382,414) 中心(399,431)
chk = crop(382,414,416,448)
overwrite_png("lobby_check_off", chk)
# 选中态：同框叠红色对勾（尽量贴近红金风格）
chk2 = chk.copy().convert("RGBA")
dr = ImageDraw.Draw(chk2)
sc = 2
dr.line([(8*sc,17*sc),(14*sc,24*sc),(26*sc,11*sc)], fill=(255,238,230,255), width=3*sc)
overwrite_png("lobby_check_on", chk2)

# 加入房间按钮 198x54 原点(528,396)
overwrite_png("lobby_join", crop(528,396,726,450))

# ---------- 6. 房间卡片 355x401 ----------
card = crop(15,477,370,878)  # 原点(15,477)
# 8 槽 + 名字、文字区
slots = [(39,63),(39,164),(39,250.5),(38.5,335),(316.5,63),(316.5,163),(317,250.5),(316.5,337)]
slot_rects = []
name_rects = []
for (cx,cy) in slots:
    slot_rects.append((cx-28, cy-28, cx+28, cy+28))
    name_rects.append((cx-36, cy+18, cx+36, min(399, cy+46)))
card = clean_inpaint_full(card, circles=[(c[0],c[1],28) for c in slots], rects=name_rects, radius=10)
card = clean_inpaint_full(card, rects=[
    (118,72,240,102),    # 房间号
    (119,173,238,196),   # 时长人数
    (138,196,218,272),   # 玩法三行
    (119,272,240,297),   # 剩余
], radius=8)
card = clean_rects_hfill(card, [
    (146,112,210,141),   # 20皮（胶囊内部横向插值，保竖向高光）
    (157,331,240,362),   # 状态文字（保留圆点）
])
overwrite_png("lobby_card_bg", card)

# 空位圆：卡片 R1 空位中心(316.5,63) -> 设计坐标(331.5,540)
seat = crop(305,514,358,567)  # 53x53 中心 (331.5,540.5)
arr = np.array(seat.convert("RGBA")).astype(np.float32)
hh, ww = arr.shape[:2]
yy, xx = np.mgrid[0:hh, 0:ww]
dd = np.sqrt((xx/2-26.5)**2 + (yy/2-26.5)**2)
a = np.clip((24.5 - dd)/1.4, 0, 1)
arr[...,3] = a*255
overwrite_png("lobby_seat_empty", Image.fromarray(arr.astype(np.uint8)))

# 头像环：取卡片2(380,477) R2 有人槽中心 local(316.5,163) -> 设计(711.5? 380+316.5=696.5, 640)
ring = crop(696.5-29, 640-29, 696.5+29, 640+29)  # 58x58
arr = np.array(ring.convert("RGBA")).astype(np.float32)
hh, ww = arr.shape[:2]
yy, xx = np.mgrid[0:hh, 0:ww]
dd = np.sqrt((xx/2-29)**2 + (yy/2-29)**2)
# 只保留环（内径 20.5，外径 27）及羽化；圆内透出动态头像
a_in = np.clip((dd - 19.5)/1.0, 0, 1)
a_out = np.clip((22.8 - dd)/1.0, 0, 1)
arr[...,3] = a_in*a_out*255
overwrite_png("lobby_avatar_ring_slot", Image.fromarray(arr.astype(np.uint8)))
# 资料卡头像环备用（不显示，保留占位）
overwrite_png("lobby_avatar_ring_profile", crop(46,196,146,296))

# 底皮胶囊 135x37 原点 local(110,108) -> 设计(125,585)
cap2 = crop(125,585,260,622)  # 135x37
cap2 = clean_rects_hfill(cap2, [(42,8,98,34)])  # 擦 20皮 文字
overwrite_png("lobby_stake_capsule", cap2)

# 状态胶囊：进行中（卡片1 local 104,325..266,369 -> 设计 119,802..281,846）
live = crop(119,802,281,846)  # 162x44
live = clean_rects_hfill(live, [(50,8,120,36)])  # 擦文字(文字local x56..109)，左右取样点留在文字外，保留白点
# 注意白点 local x 135? 设计白点 x=15+149=164 -> 胶囊局部 x=164-119=45；文字从 local 162-104=58 到 238-104=134
overwrite_png("lobby_status_live", live)

# 等待中：卡片4 origin(380,890) 同区域 local(104,325)-(266,369) -> 设计(484,1215)-(646,1259)
wait = crop(484,1215,646,1259)
wait = clean_rects_hfill(wait, [(50,8,120,36)])
overwrite_png("lobby_status_wait", wait)
# 已满：等待中胶囊去色 + 压暗
wa = np.array(wait).astype(np.float32)
gray = wa.mean(axis=2, keepdims=True)
wa = (wa*0.35 + gray*0.65) * np.array([0.95,0.98,1.05])
overwrite_png("lobby_status_full", Image.fromarray(wa.clip(0,255).astype(np.uint8)))

# 私密角标（沿用旧设计比例，裁小图占位）
overwrite_png("lobby_private", crop(20,482,80,510))

# ---------- 7. AI 艺术字/导航（整体烘焙） ----------
# 筹码装饰（单独资源保留，但 prefab 节点会隐藏）
overwrite_png("lobby_chips", crop(8,1290,200,1450))
# 底部整体：筹码+徽章+四按钮（不含卡片底边，从 y=1292 起）
# 顶部空白区（local y<140，即设计 y<1432）背景改为透明，仅保留左上筹码与中央 NG 徽章，
# 让房间列表可以延伸到 dock 玻璃条上沿（list bottom = 设计 y1432），卡片可从筹码/徽章后面穿过。
nav_rgb = np.array(crop(0,1292,750,1572).convert("RGB")).astype(np.float32)
NH, NW = nav_rgb.shape[:2]
na = np.zeros((NH, NW), np.uint8)
na[280:, :] = 255                       # 2x y=280 -> 逻辑 y=140：dock 玻璃条及以下不透明
nyy, nxx = np.mgrid[0:NH, 0:NW]
badge = (np.sqrt((nxx - 748) ** 2 + (nyy - 325) ** 2) <= 146).astype(np.uint8) * 255  # 逻辑圆心(374,162.5) r73，完整包含徽章外圈高光
mx = nav_rgb.max(axis=2)
# 筹码按亮度取软 alpha（无黑底光晕，暗部缝隙可透出卡片），只保留左上筹码区域（2x x<376, y<290）
chip_a = np.clip((mx - 8) / 28.0, 0, 1) * 255.0
chip_a = np.where((nxx < 376) & (nyy < 290), chip_a, 0)
na = np.maximum(na, np.maximum(badge.astype(np.float32), chip_a))
na = cv2.GaussianBlur(na.astype(np.float32), (0, 0), 1.2)
nav_rgba = np.dstack([nav_rgb, np.clip(na, 0, 255)]).astype(np.uint8)
overwrite_png("lobby_nav_bg", Image.fromarray(nav_rgba, "RGBA"))
# 旧分件资源用同等尺寸占位避免缺图（prefab 中禁用）
overwrite_png("lobby_nav_center", crop(300,1376,450,1526))
for nm in ["service","promo","club","mine"]:
    overwrite_png("lobby_nav_"+nm, crop(0,0,10,10))
    overwrite_png("lobby_nav_"+nm+"_on", crop(0,0,10,10))
overwrite_png("lobby_tab_off", crop(0,0,10,10))
overwrite_png("lobby_rank", crop(0,0,10,10))
overwrite_png("lobby_icon_settings_hd", crop(0,0,10,10))

print("done")
