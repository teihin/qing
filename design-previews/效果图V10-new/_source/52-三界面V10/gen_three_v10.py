# -*- coding: utf-8 -*-
"""52 三界面 V10（我的成员 / 玩家信息 / 我的红利）—— 底板与切图生成。"""
import os, sys, json
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, "/Volumes/SSD/qing/design-previews/效果图V10-new/_source/42-新一批V10")
from v10_batch_utils import (ROOT, S, px, box2, load_design, crop, inpaint_h_smooth, make_asset)

OUT = os.path.join(ROOT, "assets/V10/52-三界面V10")
os.makedirs(OUT, exist_ok=True)
IDS = {}

def save(name, im, key=None):
    info = make_asset(name, im, OUT)
    IDS[key or name] = info
    return info

def fill_between(im, box, top_band, bot_band):
    """纵向在两条干净横带之间逐列线性补齐，保留横向渐变与底部红光。"""
    a = np.array(im).astype(np.float32)
    x0, y0, x1, y1 = box2(box)
    t0, t1 = box2((0, top_band[0], 0, top_band[1]))[1::2]
    b0, b1 = box2((0, bot_band[0], 0, bot_band[1]))[1::2]
    ct = a[t0:t1, x0:x1, :3].mean(axis=0)
    cb = a[b0:b1, x0:x1, :3].mean(axis=0)
    n = max(1, y1 - y0)
    for y in range(y0, y1):
        t = (y - y0 + 1) / (n + 1)
        a[y, x0:x1, :3] = np.clip(ct * (1 - t) + cb * t, 0, 255)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")

def fill_black(im, box, val=0):
    """纯黑填充（用于列表/分页区；两稿该区域底色几乎为 0）。"""
    a = np.array(im)
    x0, y0, x1, y1 = box2(box)
    a[y0:y1, x0:x1, :3] = val
    return Image.fromarray(a, "RGBA")

def fill_dark_circle(im, box, radius, color=(14, 12, 13)):
    """把圆形头像底图擦成深色，保留外圈红环。"""
    a = np.array(im)
    d = Image.new("L", (a.shape[1], a.shape[0]), 0)
    x0, y0, x1, y1 = box2(box)
    ImageDraw.Draw(d).ellipse([x0, y0, x1, y1], fill=255)
    from PIL import ImageFilter
    d = d.filter(ImageFilter.GaussianBlur(px(1.2)))
    m = np.array(d).astype(np.float32) / 255.0
    for c in range(3):
        a[:, :, c] = (a[:, :, c] * (1 - m) + color[c] * m).astype(np.uint8)
    return Image.fromarray(a, "RGBA")

def round_mask(im, radius, feather=1.2):
    """给裁下来的图加圆角透明蒙版（逻辑半径，按 2x 画布计算）。"""
    w, h = im.size
    r = radius * S
    scale = 4
    m = Image.new("L", (w * scale, h * scale), 0)
    d = ImageDraw.Draw(m)
    d.rounded_rectangle([0, 0, w * scale - 1, h * scale - 1], radius=int(r * scale), fill=255)
    m = m.resize((w, h), Image.LANCZOS)
    if feather > 0:
        from PIL import ImageFilter
        m = m.filter(ImageFilter.GaussianBlur(feather * S / 2))
    out = im.copy(); out.putalpha(m)
    return out

def circle_mask(im, feather=1.2):
    w, h = im.size
    scale = 4
    m = Image.new("L", (w * scale, h * scale), 0)
    ImageDraw.Draw(m).ellipse([0, 0, w * scale - 1, h * scale - 1], fill=255)
    m = m.resize((w, h), Image.LANCZOS)
    if feather > 0:
        from PIL import ImageFilter
        m = m.filter(ImageFilter.GaussianBlur(feather * S / 2))
    out = im.copy(); out.putalpha(m)
    return out

# ============================================================
# 载入三张设计（2x 画布 1500x3248）
# ============================================================
mem = load_design("IMG_5114")
pi  = load_design("IMG_5112")
hl  = load_design("IMG_5111")

# ============================================================
# 1) 通用资源：分页按钮/页码底 / 胶囊 / 行底板 / 按钮
# ============================================================
# 分页图标从我的红利稿裁切（设计四个圆钮中心 x=204/282/470/548, y=1425）
for key, cx in (("pg_first", 204), ("pg_prev", 282), ("pg_next", 470), ("pg_last", 548)):
    a = crop(hl, (cx - 31, 1425 - 31, cx + 31, 1425 + 31))
    a = circle_mask(a, 1.0)
    save(key, a, key)

# 页码胶囊：先擦掉内部 "1 / 7" 再整块裁出
hl = inpaint_h_smooth(hl, (337, 1408, 414, 1443), pad=4)
a = crop(hl, (312, 1394, 439, 1458))
a = round_mask(a, 27, 1.2)
save("pg_pill", a, "pg_pill")

# 顶部胶囊：从玩家信息稿裁 群主 / 在线 两枚，擦掉内部文字与圆点
# 群主 pill: x183..264 y299..345
pi_r = pi.copy()
pi_r = inpaint_h_smooth(pi_r, (190, 306, 258, 338), pad=4)
a = crop(pi_r, (178, 294, 270, 350))
a = round_mask(a, 23, 1.2)
save("pill_role", a, "pill_role")
# 在线 pill: x281..388 y299..345 （内部字与绿点擦除用横向邻近色，注意需在原稿副本上处理）
pi_tmp = pi.copy()
pi_tmp = inpaint_h_smooth(pi_tmp, (292, 306, 378, 338), pad=4)
a = crop(pi_tmp, (276, 294, 393, 350))
a = round_mask(a, 23, 1.2)
save("pill_wide", a, "pill_wide")

# 玩家信息「上下分」按钮（含美术字，静态；整块圆角裁切）
a = crop(pi, (553, 279, 715, 353))
a = round_mask(a, 30, 1.2)
save("pi_updown_btn", a, "pi_updown_btn")

# 我的成员「对话」按钮（含美术字）
a = crop(mem, (612, 637, 718, 687))
a = round_mask(a, 12, 1.0)
save("mem_chat_btn", a, "mem_chat_btn")

# 我的成员 行底板：从第一行卡片（无右下对话按钮）裁出，擦除整块内部内容
mem_tmp = mem.copy()
# 第一行卡片 x29..721 y392..543；内部 x35..715 y398..538 用左右干净列横向插值
mem_tmp = inpaint_h_smooth(mem_tmp, (35, 398, 715, 538), pad=3)
row_len = crop(mem_tmp, (29, 392, 721, 543))  # 692 x 151
save("mem_row_bg", row_len, "mem_row_bg")

# 玩家信息 行底板：从第一行「备注」卡 x37..713 y585..660 裁出，擦除文字
pi_tmp2 = pi.copy()
pi_tmp2 = inpaint_h_smooth(pi_tmp2, (50, 606, 178, 650), pad=4)
pi_tmp2 = inpaint_h_smooth(pi_tmp2, (208, 606, 340, 650), pad=4)
row_pi = crop(pi_tmp2, (37, 585, 713, 661))  # 676 x 76
save("pi_row_bg", row_pi, "pi_row_bg")

# 我的红利 行底板：从第二行卡片 x29..721 y703..785 裁出，逐列擦除四列文字（保留列分隔线）
hl_tmp = hl.copy()
hl_tmp = inpaint_h_smooth(hl_tmp, (50, 718, 208, 772), pad=4)
hl_tmp = inpaint_h_smooth(hl_tmp, (265, 718, 380, 772), pad=4)
hl_tmp = inpaint_h_smooth(hl_tmp, (425, 718, 517, 772), pad=4)
hl_tmp = inpaint_h_smooth(hl_tmp, (575, 718, 697, 772), pad=1)
row_hl = crop(hl_tmp, (29, 703, 721, 786))  # 692 x 83
save("hl_row_bg", row_hl, "hl_row_bg")

# 我的红利 页签胶囊（含「我的红利」美术字）
a = crop(hl, (24, 149, 245, 217))
a = round_mask(a, 27, 1.2)
save("hl_tab_on", a, "hl_tab_on")

# 我的成员 钻石池胶囊（含设计底框，擦除内部文字）
mem_pool = mem.copy()
mem_pool = inpaint_h_smooth(mem_pool, (450, 140, 558, 178), pad=2)
a = crop(mem_pool, (424, 128, 574, 186))
a = round_mask(a, 25, 1.2)
save("mem_pool_pill", a, "mem_pool_pill")

# ============================================================
# 2) 我的成员 底板（擦除俱乐部信息/钻石池文字/输入提示/汇总数值/列表/设计分页）
# ============================================================
mem_plate = mem.copy()
# 俱乐部名+邀请码（动态）
mem_plate = inpaint_h_smooth(mem_plate, (24, 138, 315, 182), pad=6)
# 钻石池胶囊整块擦除（节点层重新铺胶囊 + 动态文字；该处背景为近纯黑）
mem_plate = fill_black(mem_plate, (420, 124, 578, 190))
# 搜索输入框内的提示文字（保留输入框底）
mem_plate = inpaint_h_smooth(mem_plate, (44, 205, 310, 235), pad=5)
# 汇总两列数值
mem_plate = inpaint_h_smooth(mem_plate, (100, 300, 350, 360), pad=8)
mem_plate = inpaint_h_smooth(mem_plate, (448, 300, 690, 360), pad=6)
# 列表 6 行 + 设计分页区域纯黑清空（设计该区底色为 0，底部红纹保留在 1422 以下）
mem_plate = fill_black(mem_plate, (18, 382, 732, 1422))
save("mem_plate", mem_plate, "mem_plate")

# ============================================================
# 3) 玩家信息 底板（擦除姓名/ID/胶囊/上下分/积分值/三行设置）
# ============================================================
pi_plate = pi.copy()
# 头像内部底图擦成深色（保留外圈红环；运行时动态头像覆盖）
pi_plate = fill_dark_circle(pi_plate, (46, 212, 158, 334), 0)
# 姓名 + ID 文本（保留右边复制图标；纵向插值）
pi_plate = fill_black(pi_plate, (176, 210, 322, 292))
# 身份/状态胶囊（纵向插值）
pi_plate = fill_black(pi_plate, (172, 292, 398, 354))
# 上下分按钮（纵向插值）
pi_plate = fill_between(pi_plate, (548, 278, 720, 356), (266, 278), (356, 368))
# 积分数值
pi_plate = inpaint_h_smooth(pi_plate, (306, 396, 452, 454), pad=5)
# 备注/比例/合伙人三行整体黑填充
pi_plate = fill_black(pi_plate, (30, 578, 724, 838))
# 三枚页签按钮（改为节点切换激活态，底板清空按钮区）
pi_plate = fill_black(pi_plate, (32, 478, 720, 568))


# 玩家信息 三枚页签按钮（激活/未激活；底板上的按钮随后清掉，交给节点切换状态）
def make_tab_off(im):
    arr = np.array(im).astype(np.float32)
    rgb = arr[..., :3]; lum = rgb @ np.array([0.299, 0.587, 0.114], dtype=np.float32)
    h, w = lum.shape
    inside = np.zeros_like(lum, dtype=bool)
    inside[int(h * 0.22):int(h * 0.76), int(w * 0.11):int(w * 0.89)] = True
    text = inside & (lum < 95) & (arr[..., 3] > 220)
    base = (lum[..., None] * 0.20 + rgb * 0.10)
    base[..., 0] *= 1.12; base[..., 1] *= 0.95; base[..., 2] *= 0.78
    base = np.clip(base, 0, 255)
    base[text] = np.array([238, 214, 160], dtype=np.float32)
    arr[..., :3] = base
    return Image.fromarray(arr.astype(np.uint8), "RGBA")

for key, box in (
    ("pi_tab_member", (37, 483, 251, 562)),
    ("pi_tab_downline", (269, 483, 483, 562)),
    ("pi_tab_records", (501, 483, 715, 562)),
):
    tab = round_mask(crop(pi, box), 34, 1.4)
    save(key + "_on", tab, key + "_on")
    save(key + "_off", make_tab_off(tab), key + "_off")

# 裁掉顶部 90 逻辑像素空白（左侧返回箭头烘焙在顶栏，裁掉后仅保留标题与右侧关闭）
pi_plate = pi_plate.crop((0, px(90), pi_plate.width, pi_plate.height))
save("pi_plate", pi_plate, "pi_plate")

# ============================================================
# 4) 我的红利 底板（擦除页签/三统计数值/未领取数值/列表/设计分页）
# ============================================================
hl_plate = hl.copy()
# 顶部页签胶囊（要在擦掉前已裁好 hl_tab_on，这里 hl 已经擦过 pagination 文本但页签还在）
hl_plate = inpaint_h_smooth(hl_plate, (18, 144, 252, 224), pad=10)
# 三张统计卡数值（逐行横向插值，保留卡片玻璃渐变与红边）
hl_plate = inpaint_h_smooth(hl_plate, (42, 312, 235, 358), pad=4)
hl_plate = inpaint_h_smooth(hl_plate, (275, 312, 460, 358), pad=4)
hl_plate = inpaint_h_smooth(hl_plate, (508, 312, 700, 358), pad=4)
# 未领取红利数值
hl_plate = inpaint_h_smooth(hl_plate, (110, 458, 305, 502), pad=4)
# 列表 9 行 + 设计分页区域纯黑清空
hl_plate = fill_black(hl_plate, (18, 617, 732, 1372))
hl_plate = fill_black(hl_plate, (140, 1386, 610, 1470))
save("hl_plate", hl_plate, "hl_plate")

json.dump(IDS, open(os.path.join(OUT, "asset_uuids.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("done", len(IDS))