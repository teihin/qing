# -*- coding: utf-8 -*-
"""从原效果图高分辨率母版重建 4/5 行干净菜单底板：保留原版顶部标题/关闭/金属边框与底框，
按钮区域用鲁棒二次曲面拟合还原深酒红玻璃渐变，避免旧底板的硬拼接和按钮残影。"""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SRC = "/tmp/menu_v3.png"
OUT4 = "/tmp/panel_clean4.png"
OUT5 = "/tmp/panel_clean5.png"
W, H4, H5 = 880, 1216, 1456

# 源母版 1043x2259 中面板外框范围（含金属边框）
SX0, SY0, SX1, SY1 = 42, 286, 1003, 1703

def fit_bg(arr, button_boxes):
    h, w, _ = arr.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    # 归一化坐标，便于数值稳定
    xn = (xx / (w - 1)) * 2 - 1
    yn = (yy / (h - 1)) * 2 - 1
    terms = [np.ones_like(xn), xn, yn, xn*xn, xn*yn, yn*yn,
             xn**3, xn*xn*yn, xn*yn*yn, yn**3]
    A = np.stack([t.ravel() for t in terms], axis=1)
    valid = np.zeros((h, w), bool)
    # 仅取内部区域（避开外框）；随后排除按钮矩形
    valid[18:h-18, 34:w-34] = True
    for (x0, y0, x1, y1) in button_boxes:
        valid[max(0,y0):min(h,y1), max(0,x0):min(w,x1)] = False
    # 头部渐变区顶部 0..185 不参与（保留原图），底部框不参与
    valid[:185, :] = False
    valid[h-34:, :] = False
    sel = valid.copy()
    out = np.zeros_like(arr, dtype=np.float64)
    for it in range(5):
        idx = np.where(sel.ravel())[0]
        # 采样控制规模
        if len(idx) > 120000:
            idx = idx[::max(1, len(idx)//120000)]
        Ai = A[idx]
        keep_global = None
        coefs = []
        for c in range(3):
            y = arr.reshape(-1, 3)[idx, c]
            coef, *_ = np.linalg.lstsq(Ai, y, rcond=None)
            pred = Ai @ coef
            res = y - pred
            thr = max(4.0, 2.2 * np.std(res))
            if it < 4:
                keep = np.abs(res) <= thr
                # 回写掩码：只剔除离群
                if c == 0:
                    keep_global = keep
                else:
                    keep_global &= keep
            coefs.append(coef)
        # 对全部像素预测并更新 sel
        for c in range(3):
            out[..., c] = (A @ coefs[c]).reshape(h, w)
        if it < 4:
            resid = np.sqrt(((arr.astype(np.float64) - out) ** 2).mean(axis=2))
            # 梯度大的边缘也不参与
            sel = valid & (resid < 18.0)
    return out

def make():
    src = Image.open(SRC).convert("RGB")
    panel = src.crop((SX0, SY0, SX1, SY1)).resize((W, H4), Image.LANCZOS)
    O = np.asarray(panel).astype(np.float64)

    # 4 行按钮区域（2x 像素）：cell 197x110 design -> 394x220；spacing 10/10 -> 20/20；pad 18/18/104/34
    CELL_W, CELL_H = 394, 220
    PAD_L, PAD_T, SP_X, SP_Y = 36, 208, 20, 20
    boxes = []
    for r in range(4):
        for c in range(2):
            x0 = PAD_L + c * (CELL_W + SP_X)
            y0 = PAD_T + r * (CELL_H + SP_Y)
            boxes.append((x0-14, y0-16, x0+CELL_W+14, y0+CELL_H+18))

    # 参考原版取色：深酒红玻璃基底（上方稍亮、向底部渐深）
    RING_L, RING_R, RING_B = 34, 34, 44
    yy, xx = np.mgrid[0:H4, 0:W].astype(np.float64)
    stops_y = [160, 260, 420, 800, 1100, H4]
    stops_c = [(31, 19, 21), (27, 17, 19), (23, 15, 17), (21, 13, 15), (20, 11, 14), (22, 11, 14)]
    base = np.zeros((H4, W, 3), dtype=np.float64)
    for c in range(3):
        base[..., c] = np.interp(yy, stops_y, [sc[c] for sc in stops_c])

    # 顶部中央红色霓虹余晖
    top_glow = np.exp(-(((xx - W / 2) / 270.0) ** 2 + ((yy - 40) / 115.0) ** 2))
    base[..., 0] += top_glow * 26
    base[..., 1] += top_glow * 5
    base[..., 2] += top_glow * 7

    # 底部中央暖红光晕（与底框霓虹高光衔接）
    bot_glow = np.exp(-(((xx - W / 2) / 250.0) ** 2 + ((yy - H4) / 95.0) ** 2))
    base[..., 0] += bot_glow * 44
    base[..., 1] += bot_glow * 9
    base[..., 2] += bot_glow * 11

    # 左右金属边框内缘的暖色反光
    dl_edge = np.exp(-(np.clip(xx - RING_L, 0, None)) / 30.0)
    dr_edge = np.exp(-(np.clip((W - RING_R) - xx, 0, None)) / 30.0)
    side_glow = (dl_edge + dr_edge) * np.clip((yy - 120) / 160.0, 0, 1)
    base[..., 0] += side_glow * 13
    base[..., 1] += side_glow * 5
    base[..., 2] += side_glow * 5

    # 中央微弱的柔和提亮，避免大面积死黑
    center_glow = np.exp(-(((xx - W / 2) / 330.0) ** 2 + ((yy - H4 * 0.48) / 360.0) ** 2))
    base[..., 0] += center_glow * 5
    base[..., 1] += center_glow * 2
    base[..., 2] += center_glow * 2

    # 细微玻璃颗粒
    rng = np.random.default_rng(20261216)
    noise = rng.normal(0, 1.1, size=(H4, W, 1))
    base += noise

    # 边缘内阴影，增强玻璃进深
    dl = np.clip((xx - RING_L) / 42.0, 0, 1)
    dr = np.clip((W - RING_R - xx) / 42.0, 0, 1)
    db = np.clip((H4 - RING_B - yy) / 56.0, 0, 1)
    dt = np.clip((yy - 150) / 74.0, 0, 1)
    dt = np.where(yy > 150, dt, 1.0)
    inner = np.ones((H4, W), bool)
    inner[:, :RING_L] = False; inner[:, W-RING_R:] = False; inner[H4-RING_B:, :] = False
    shade = 0.80 + 0.20 * (dl * dr * db * dt)
    for c in range(3):
        base[..., c] = np.where(inner, base[..., c] * shade, base[..., c])

    # 头部保留原图（标题/关闭/分隔线/顶部红霓虹/上边框），在 FADE 区间平滑融化进玻璃体
    HEAD_CUT, FADE = 174, 26
    for y in range(0, HEAD_CUT + FADE):
        if y < HEAD_CUT:
            a = 1.0
        else:
            t = (y - HEAD_CUT) / float(FADE)
            a = 1.0 - (t * t * (3 - 2 * t))
        base[y] = O[y] * a + base[y] * (1 - a)

    # 叠回原版外金属边框（左/右/底），与头部边框无缝衔接
    ring = np.zeros((H4, W), bool)
    ring[:, :RING_L] = True
    ring[:, W - RING_R:] = True
    ring[H4 - RING_B:, :] = True
    base[ring] = O[ring]

    base = np.clip(base, 0, 255).astype(np.uint8)
    out = Image.fromarray(base, "RGB").convert("RGBA")

    # 切角透明外轮廓（与金属切角匹配）+ 抗锯齿
    CUT = 34
    scale = 4
    mask = Image.new("L", (W * scale, H4 * scale), 0)
    d = ImageDraw.Draw(mask)
    pts = [(CUT, 0), (W - CUT, 0), (W, CUT), (W, H4 - CUT), (W - CUT, H4), (CUT, H4), (0, H4 - CUT), (0, CUT)]
    d.polygon([(x * scale, y * scale) for x, y in pts], fill=255)
    mask = mask.resize((W, H4), Image.LANCZOS)
    out.putalpha(mask)
    out.save(OUT4)

    # 5 行：拉长主体中段，保持头部和底框原样
    TOP_KEEP = 250           # 头部及上边
    BOT_KEEP = 150           # 底部边框与内阴影
    mid_src_h = H4 - TOP_KEEP - BOT_KEEP
    mid_dst_h = H5 - TOP_KEEP - BOT_KEEP
    top = out.crop((0, 0, W, TOP_KEEP))
    mid = out.crop((0, TOP_KEEP, W, H4 - BOT_KEEP)).resize((W, mid_dst_h), Image.LANCZOS)
    bot = out.crop((0, H4 - BOT_KEEP, W, H4))
    out5 = Image.new("RGBA", (W, H5), (0, 0, 0, 0))
    out5.paste(top, (0, 0))
    out5.paste(mid, (0, TOP_KEEP))
    out5.paste(bot, (0, TOP_KEEP + mid_dst_h))
    out5.save(OUT5)
    print("saved", OUT4, "and", OUT5)

if __name__ == "__main__":
    make()
