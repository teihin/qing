#!/usr/bin/env python3
"""V10 启动/热更新界面换皮：生成切图并写入 panelUpdate.prefab。

不修改 panelUpdate.ts 的字段名、节点名和热更逻辑；只换美术、布局和文字。
复用 assets/V10/01-登录界面 的背景、品牌字、下划线，其余切图生成到
assets/V10/00-启动更新。
"""
from __future__ import annotations

import copy
import json
import math
import uuid
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
V10 = ROOT / "assets/V10"
LOGIN = V10 / "01-登录界面"
ASSET = V10 / "00-启动更新"
PREFAB = ROOT / "assets/resources/UI/panelUpdate.prefab"

MAT = "eca5d2f2-8ef6-41c2-bbe6-f9c79d09c432"
FONT = "fd7307b2-666e-4c26-963d-59f787cad6fb"

WHITE = {"__type__": "cc.Color", "r": 244, "g": 242, "b": 239, "a": 255}
GOLD = {"__type__": "cc.Color", "r": 244, "g": 216, "b": 164, "a": 255}
MUTED = {"__type__": "cc.Color", "r": 144, "g": 154, "b": 169, "a": 255}
DARK = {"__type__": "cc.Color", "r": 43, "g": 25, "b": 8, "a": 255}
VER = {"__type__": "cc.Color", "r": 93, "g": 99, "b": 109, "a": 255}


def rgba(hex_color: str, alpha: int = 255):
    h = hex_color.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (alpha,)


def vertical_gradient(w: int, h: int, top: tuple, bottom: tuple) -> Image.Image:
    a = np.zeros((h, w, 4), dtype=np.uint8)
    for y in range(h):
        t = y / max(1, h - 1)
        a[y, :, :3] = [round(top[i] * (1 - t) + bottom[i] * t) for i in range(3)]
        a[y, :, 3] = 255
    return Image.fromarray(a, "RGBA")


def rounded_mask(w: int, h: int, r: int) -> Image.Image:
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), radius=r, fill=255)
    return m


def save_png(img: Image.Image, name: str, border=None):
    ASSET.mkdir(parents=True, exist_ok=True)
    p = ASSET / f"{name}.png"
    img.save(p, "PNG")
    meta_path = ASSET / f"{name}.png.meta"
    stem = name
    if meta_path.exists():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    else:
        meta = {
            "ver": "2.3.7",
            "uuid": str(uuid.uuid4()),
            "importer": "texture",
            "type": "sprite",
            "wrapMode": "clamp",
            "filterMode": "bilinear",
            "premultiplyAlpha": False,
            "genMipmaps": False,
            "packable": False,
            "width": img.width,
            "height": img.height,
            "platformSettings": {},
            "subMetas": {},
        }
        meta["subMetas"][stem] = {
            "ver": "1.0.6",
            "uuid": str(uuid.uuid4()),
            "importer": "sprite-frame",
            "rawTextureUuid": meta["uuid"],
            "trimType": "custom",
            "trimThreshold": 1,
            "rotated": False,
            "offsetX": 0,
            "offsetY": 0,
            "trimX": 0,
            "trimY": 0,
            "width": img.width,
            "height": img.height,
            "rawWidth": img.width,
            "rawHeight": img.height,
            "borderTop": 0,
            "borderBottom": 0,
            "borderLeft": 0,
            "borderRight": 0,
            "subMetas": {},
        }
    meta["width"], meta["height"] = img.width, img.height
    sf = meta["subMetas"][stem]
    sf["width"] = sf["rawWidth"] = img.width
    sf["height"] = sf["rawHeight"] = img.height
    if border:
        sf["borderTop"], sf["borderBottom"], sf["borderLeft"], sf["borderRight"] = border
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def make_panel(w: int, h: int, name: str):
    r = 40
    base = vertical_gradient(w, h, (17, 17, 24), (6, 6, 10))
    mask = rounded_mask(w, h, r)

    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse((w // 2 - w // 2, -h // 3, w // 2 + w // 2, h // 2),
               fill=(150, 18, 25, 34))
    glow = glow.filter(ImageFilter.GaussianBlur(95))
    base = Image.alpha_composite(base, glow).convert("RGBA")
    base.putalpha(mask)

    arr = np.array(base).astype(np.int16)
    noise = np.random.default_rng(7).integers(-2, 3, (h, w, 1))
    arr[:, :, :3] = np.clip(arr[:, :, :3] + noise, 0, 255)
    base = Image.fromarray(arr.clip(0, 255).astype(np.uint8), "RGBA")

    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    d.rounded_rectangle((1, 1, w - 2, h - 2), radius=r, outline=(118, 28, 35, 235), width=2)
    d.rounded_rectangle((3, 3, w - 4, h - 4), radius=r - 2, outline=(255, 255, 255, 14), width=1)
    d.line((34, 3, w - 34, 3), fill=(255, 255, 255, 22), width=1)
    d.line((w // 2 - 150, 2, w // 2 + 150, 2), fill=(214, 38, 50, 180), width=2)
    d.line((40, h - 3, w - 40, h - 3), fill=(138, 24, 31, 45), width=1)
    # 很淡的左右金线，给深色面板一点层次
    d.line((36, 60, 36, h - 60), fill=(198, 157, 94, 22), width=1)
    d.line((w - 37, 60, w - 37, h - 60), fill=(198, 157, 94, 22), width=1)
    base = Image.alpha_composite(base, ov)
    base.putalpha(mask)
    save_png(base, name)


def make_track():
    w, h = 1200, 36
    base = vertical_gradient(w, h, (13, 13, 18), (5, 5, 8))
    mask = rounded_mask(w, h, 18)
    base.putalpha(mask)
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    d.rounded_rectangle((1, 1, w - 2, h - 2), radius=18, outline=(88, 25, 31, 210), width=2)
    d.line((30, 3, w - 30, 3), fill=(255, 255, 255, 18), width=1)
    base = Image.alpha_composite(base, ov)
    base.putalpha(mask)
    save_png(base, "update_progress_track")


def make_fill():
    w, h = 1200, 36
    mask = rounded_mask(w, h, 18)
    base = vertical_gradient(w, h, (255, 107, 93), (164, 12, 25))
    base.putalpha(mask)
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    d.line((18, 3, w - 18, 3), fill=(255, 238, 209, 170), width=2)
    d.line((18, h - 4, w - 18, h - 4), fill=(110, 7, 16, 120), width=2)
    base = Image.alpha_composite(base, ov)

    gold = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(gold)
    gd.rounded_rectangle((w - 22, 0, w - 1, h - 1), radius=18, fill=(255, 216, 157, 240))
    gold.putalpha(ImageChops.multiply(gold.getchannel("A"), mask))
    base = Image.alpha_composite(base, gold)
    base.putalpha(mask)
    save_png(base, "update_progress_fill", border=(0, 0, 36, 36))


def make_button():
    w, h = 600, 168
    mask = rounded_mask(w, h, 24)
    base = vertical_gradient(w, h, (255, 228, 160), (213, 150, 68))
    base.putalpha(mask)
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    d.rounded_rectangle((1, 1, w - 2, h - 2), radius=24, outline=(255, 239, 191, 245), width=2)
    d.line((34, 4, w - 34, 4), fill=(255, 255, 255, 120), width=2)
    d.rounded_rectangle((14, 10, w - 14, h // 2), radius=18, fill=(255, 255, 255, 20))
    d.line((20, h - 5, w - 20, h - 5), fill=(91, 42, 12, 100), width=3)
    base = Image.alpha_composite(base, ov)
    base.putalpha(mask)
    save_png(base, "update_button")


def make_floor_glow():
    w, h = 1500, 520
    a = np.zeros((h, w, 4), dtype=np.uint8)
    yy, xx = np.mgrid[0:h, 0:w]
    fy = (yy / (h - 1)) ** 2
    fx = np.exp(-((xx - w / 2) / (w * 0.46)) ** 2)
    alpha = (fy * fx * 165).clip(0, 165)
    a[:, :, 0] = 178
    a[:, :, 1] = 25
    a[:, :, 2] = 32
    a[:, :, 3] = alpha.astype(np.uint8)
    img = Image.fromarray(a, "RGBA").filter(ImageFilter.GaussianBlur(42))
    save_png(img, "update_floor_glow")


def make_mask():
    img = Image.new("RGBA", (4, 4), (0, 0, 0, 255))
    save_png(img, "update_mask")


def ensure_folder_meta():
    p = ASSET.with_suffix(".meta")
    if not p.exists():
        p.write_text(json.dumps({
            "ver": "1.1.3",
            "uuid": str(uuid.uuid4()),
            "importer": "folder",
            "isBundle": False,
            "bundleName": "",
            "priority": 1,
            "compressionType": {},
            "optimizeHotUpdate": {},
            "inlineSpriteFrames": {},
            "isRemoteBundle": {},
            "subMetas": {},
        }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def frame(name: str) -> str:
    meta = json.loads((ASSET / f"{name}.png.meta").read_text(encoding="utf-8"))
    return meta["subMetas"][name]["uuid"]


def login_frame(name: str) -> str:
    meta = json.loads((LOGIN / f"{name}.png.meta").read_text(encoding="utf-8"))
    return meta["subMetas"][name]["uuid"]


def build_assets():
    ensure_folder_meta()
    if not (ASSET / "update_panel.png").exists():
        make_panel(1308, 640, "update_panel")
        make_panel(1120, 640, "update_modal")
        make_track()
        make_fill()
        make_button()
        make_floor_glow()
        make_mask()


def main():
    build_assets()
    data = json.loads(PREFAB.read_text(encoding="utf-8"))

    def comp(i: int, t: str):
        for r in data[i].get("_components", []):
            if data[r["__id__"]]["__type__"] == t:
                return r["__id__"], data[r["__id__"]]
        return None, None

    def node(path: str) -> int:
        parts = [p for p in path.split("/") if p]
        cur = root
        if data[cur]["_name"] == parts[0]:
            parts.pop(0)
        for part in parts:
            ch = [r["__id__"] for r in data[cur].get("_children", [])]
            cur = next(i for i in ch if data[i]["_name"] == part)
        return cur

    def size(i: int, w: float, h: float):
        data[i]["_contentSize"].update({"width": w, "height": h})

    def pos(i: int, x: float, y: float):
        data[i]["_trs"]["array"][0:2] = [x, y]

    def widget(i: int, flags: int, *, left=None, right=None, top=None, bottom=None,
               hcenter=0, vcenter=0):
        cid, w = comp(i, "cc.Widget")
        w.update({"_enabled": True, "alignMode": 1, "_alignFlags": flags,
                  "_left": left or 0, "_right": right or 0,
                  "_top": top or 0, "_bottom": bottom or 0,
                  "_horizontalCenter": hcenter, "_verticalCenter": vcenter,
                  "_originalWidth": data[i]["_contentSize"]["width"],
                  "_originalHeight": data[i]["_contentSize"]["height"]})

    def set_sprite(i: int, name: str, *, sliced=False, color=None):
        cid, s = comp(i, "cc.Sprite")
        s["_enabled"] = True
        s["_spriteFrame"] = {"__uuid__": frame(name)}
        s["_type"] = 1 if sliced else 0
        s["_sizeMode"] = 0
        s["_isTrimmedMode"] = False
        if color:
            data[i]["_color"] = dict(color)

    def set_login_sprite(i: int, name: str):
        cid, s = comp(i, "cc.Sprite")
        s["_enabled"] = True
        s["_spriteFrame"] = {"__uuid__": login_frame(name)}
        s["_type"] = 0
        s["_sizeMode"] = 0
        s["_isTrimmedMode"] = False
        data[i]["_color"] = {"__type__": "cc.Color", "r": 255, "g": 255, "b": 255, "a": 255}

    def label_node(i: int, text: str, fs: float, lh: float, color: dict,
                   *, width: float, height: float, align: int = 1,
                   spacing: float = 0, overflow: int = 1, wrap: bool = False):
        cid, c = comp(i, "cc.Label")
        c.update({"_enabled": True, "_string": text, "_N$string": text,
                  "_fontSize": fs, "_lineHeight": lh, "_enableWrapText": wrap,
                  "_isSystemFontUsed": False, "_N$file": {"__uuid__": FONT},
                  "_N$horizontalAlign": align, "_N$verticalAlign": 1,
                  "_N$overflow": overflow, "_spacingX": spacing})
        data[i]["_color"] = dict(color)
        size(i, width, height)

    def clone_node(template: int, name: str, parent: int, *, component_types=None) -> int:
        new_id = len(data)
        data.append(copy.deepcopy(data[template]))
        n = data[new_id]
        n["_name"] = name
        n["_parent"] = {"__id__": parent}
        n["_children"] = []
        n["_active"] = True
        n["_components"] = []
        for r in data[template].get("_components", []):
            old = data[r["__id__"]]
            if component_types is not None and old["__type__"] not in component_types:
                continue
            cid = len(data)
            data.append(copy.deepcopy(old))
            data[cid]["node"] = {"__id__": new_id}
            n["_components"].append({"__id__": cid})
        return new_id

    def attach(parent: int, child: int, index: int | None = None):
        if index is None:
            data[parent].setdefault("_children", []).append({"__id__": child})
        else:
            data[parent].setdefault("_children", []).insert(index, {"__id__": child})

    root = next(i for i, o in enumerate(data) if o.get("__type__") == "cc.Node" and o.get("_parent") is None)

    # 背景：直接复用登录素版深色背景
    bg = node("V7启动背景")
    size(bg, 750, 1624)
    set_login_sprite(bg, "login_bg")
    widget(bg, 45, left=0, right=0, top=0, bottom=0)
    pos(bg, 0, 667)

    # 底部红光，补足长屏下方空间
    floor = clone_node(bg, "V10底部红光", root)
    size(floor, 750, 260)
    set_sprite(floor, "update_floor_glow")
    widget(floor, 20, bottom=0, hcenter=0)
    attach(root, floor, 1)

    # 品牌：复用登录 NG 方块和 POKER 字
    brand = clone_node(node("bk"), "V10品牌", root, component_types={"cc.Widget"})
    size(brand, 200, 280)
    widget(brand, 17, top=280, hcenter=0)
    pos(brand, 0, 0)
    attach(root, brand, 2)

    logo = clone_node(node("重启/Background"), "NG方块", brand, component_types={"cc.Sprite"})
    size(logo, 200, 280)
    pos(logo, 0, 0)
    set_login_sprite(logo, "login_logo")
    attach(brand, logo)

    word = clone_node(node("重启/Background"), "POKER字", brand, component_types={"cc.Sprite"})
    size(word, 173, 31)
    pos(word, 0, -79)
    set_login_sprite(word, "login_word")
    attach(brand, word)

    # 进度卡
    card = node("bk")
    size(card, 654, 320)
    widget(card, 17, top=720, hcenter=0)
    pos(card, 0, 0)
    # 给 bk 加面板 Sprite（原节点只有 Widget）
    cid, _ = comp(card, "cc.Sprite")
    if cid is None:
        old = comp(node("网络异常/bk"), "cc.Sprite")[1]
        cid = len(data)
        data.append(copy.deepcopy(old))
        data[cid]["node"] = {"__id__": card}
        data[card]["_components"].append({"__id__": cid})
        s = data[cid]
        s["_spriteFrame"] = {"__uuid__": frame("update_panel")}
        s["_type"] = 0
        s["_sizeMode"] = 0
        s["_isTrimmedMode"] = False
    data[card]["_color"] = {"__type__": "cc.Color", "r": 255, "g": 255, "b": 255, "a": 255}

    kicker = clone_node(node("重启/Background/Label"), "安全更新标题", card, component_types={"cc.Label"})
    label_node(kicker, "S E C U R E   U P D A T E", 14, 18, GOLD,
               width=600, height=24, spacing=2)
    pos(kicker, 0, 132)
    attach(card, kicker)

    title = clone_node(node("重启/Background/Label"), "加载标题", card, component_types={"cc.Label"})
    label_node(title, "正在加载资源", 30, 38, WHITE, width=600, height=40)
    pos(title, 0, 92)
    attach(card, title)

    # 进度条：文件进度（隐藏也要同款）和大小进度
    for progress_name in ("文件进度", "大小进度"):
        p = node("bk/" + progress_name)
        size(p, 600, 18)
        pos(p, 0, -20)
        set_sprite(p, "update_progress_track")
        pb = comp(p, "cc.ProgressBar")[1]
        pb["_N$totalLength"] = 600
        pb["_N$progress"] = 0.62
        bar = node("bk/" + progress_name + "/bar")
        size(bar, 372, 10)
        pos(bar, -300, 0)
        set_sprite(bar, "update_progress_fill", sliced=True)
        data[bar]["_color"] = {"__type__": "cc.Color", "r": 255, "g": 255, "b": 255, "a": 255}

    # 两个计数都位于各自进度节点内
    for count_name in ("文件进度/文件计数", "大小进度/大小计数"):
        n = node("bk/" + count_name)
        label_node(n, "62%", 44, 50, GOLD, width=600, height=56)
        pos(n, 0, 64)

    log = node("bk/日志")
    data[log]["_opacity"] = 255
    label_node(log, "正在检查资源完整性", 20, 26, MUTED,
               width=600, height=54, overflow=2)
    pos(log, 0, -82)

    # 隐藏旧缓存目录
    try:
        data[node("bk/缓存目录")]["_active"] = False
    except Exception:
        pass

    # 版本号：底部右侧，静态兜底；原生 checkUpdate 会覆盖
    ver = node("ver")
    label_node(ver, "ver 1.0", 20, 24, VER, width=120, height=30, align=2)
    widget(ver, 36, right=38, bottom=38)

    # 底部说明
    foot = clone_node(node("ver"), "安全说明", root, component_types={"cc.Label", "cc.Widget"})
    label_node(foot, "安全连接 · 官方版本", 15, 20,
               {"__type__": "cc.Color", "r": 120, "g": 109, "b": 98, "a": 255},
               width=340, height=24, align=1)
    widget(foot, 20, bottom=38, hcenter=0)
    root_children = data[root]["_children"]
    idx = next(k for k, r in enumerate(root_children) if r["__id__"] == node("网络异常"))
    root_children.insert(idx, {"__id__": foot})

    # 网络异常弹层
    err = node("网络异常")
    try:
        data[err]["_active"] = False
    except Exception:
        pass
    msk = node("网络异常/msk")
    size(msk, 750, 1624)
    set_sprite(msk, "update_mask")
    data[msk]["_opacity"] = 232
    widget(msk, 45, left=0, right=0, top=0, bottom=0)

    err_panel = node("网络异常/bk")
    size(err_panel, 560, 320)
    set_sprite(err_panel, "update_modal", sliced=False)
    pos(err_panel, 0, 0)

    msg = node("网络异常/bk/msg")
    label_node(msg, "网络连接异常", 30, 38, WHITE, width=470, height=46, overflow=1)
    pos(msg, 0, 56)

    sub = clone_node(node("网络异常/bk/msg"), "异常副标题", err_panel, component_types={"cc.Label"})
    label_node(sub, "请检查网络后重试", 19, 25, MUTED, width=470, height=30)
    pos(sub, 0, 8)
    attach(err_panel, sub)

    retry = node("网络异常/bk/重试")
    size(retry, 300, 78)
    pos(retry, 0, -100)
    set_sprite(retry, "update_button")
    data[retry]["_color"] = {"__type__": "cc.Color", "r": 255, "g": 255, "b": 255, "a": 255}
    retry_label = clone_node(node("重启/Background/Label"), "重试文字", retry, component_types={"cc.Label"})
    label_node(retry_label, "重试", 28, 36, DARK, width=300, height=78, align=1)
    pos(retry_label, 0, 0)
    attach(retry, retry_label)

    # 旧的重试按钮隐藏，避免两个按钮叠画
    try:
        data[node("网络异常/bk/重试", )]["_active"] = True
    except Exception:
        pass
    # 第二个重复节点（同名）无法用路径区分，按父节点子列表处理
    for r in data[err_panel].get("_children", []):
        ch = r["__id__"]
        if data[ch]["_name"] == "重试" and ch != retry:
            data[ch]["_active"] = False

    # 网络异常整层默认关闭
    data[err]["_active"] = False

    # 隐藏的快捷按钮统一换新按钮底图（不激活，只保证以后启用时风格一致）
    for name in ("重启", "检查更新", "开始更新", "切换"):
        try:
            b = node(name)
            size(b, 220, 70)
            bg_node = node(name + "/Background")
            size(bg_node, 220, 70)
            set_sprite(bg_node, "update_button")
            lbl = node(name + "/Background/Label")
            label_node(lbl, name, 24, 30, DARK, width=220, height=70)
        except Exception:
            pass

    # 旧 V7 启动元素保持隐藏
    for name in ("V7启动盾牌", "V7启动标题", "V7启动副标题", "V7启动分隔", "V7启动安全提示"):
        try:
            data[node(name)]["_active"] = False
        except Exception:
            pass

    PREFAB.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("已写入 panelUpdate V10 启动/更新皮肤")


if __name__ == "__main__":
    main()
