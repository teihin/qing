#!/usr/bin/env python3
"""把 V10 素版登录效果图写入 panelLogin.prefab（编辑器可见，不改运行逻辑）。"""
from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSET = ROOT / "assets/V10/01-登录界面"
PREFAB = ROOT / "assets/resources/UI/panelLogin.prefab"
MAT = "eca5d2f2-8ef6-41c2-bbe6-f9c79d09c432"
FONT = "fd7307b2-666e-4c26-963d-59f787cad6fb"   # PingFF.ttf

GOLD_L = {"__type__": "cc.Color", "r": 217, "g": 174, "b": 98, "a": 255}
GOLD_R = {"__type__": "cc.Color", "r": 235, "g": 197, "b": 127, "a": 255}
WHITE = {"__type__": "cc.Color", "r": 242, "g": 243, "b": 245, "a": 255}
PH = {"__type__": "cc.Color", "r": 203, "g": 210, "b": 218, "a": 255}
VER = {"__type__": "cc.Color", "r": 93, "g": 99, "b": 109, "a": 255}
ICON_A = {"__type__": "cc.Color", "r": 141, "g": 148, "b": 158, "a": 255}
ICON_B = {"__type__": "cc.Color", "r": 154, "g": 160, "b": 168, "a": 255}

data = json.loads(PREFAB.read_text(encoding="utf-8"))

def frame(name: str) -> str:
    m = json.loads((ASSET / f"{name}.png.meta").read_text(encoding="utf-8"))
    return m["subMetas"][name]["uuid"]

def node(path: str) -> int:
    parts = [p for p in path.split("/") if p]
    cur = root
    if data[cur]["_name"] == parts[0]:
        parts.pop(0)
    for part in parts:
        ch = [r["__id__"] for r in data[cur].get("_children", [])]
        cur = next(i for i in ch if data[i]["_name"] == part)
    return cur

def comp(i: int, t: str):
    for r in data[i].get("_components", []):
        if data[r["__id__"]]["__type__"] == t:
            return r["__id__"], data[r["__id__"]]
    return None, None

def size(i: int, w: float, h: float):
    data[i]["_contentSize"].update({"width": w, "height": h})

def pos(i: int, x: float, y: float):
    data[i]["_trs"]["array"][0:2] = [x, y]

def widget(i: int, flags: int, *, top=None, left=None, right=None, bottom=None,
           hcenter=0, vcenter=0, enabled=True):
    cid, w = comp(i, "cc.Widget")
    if w is None:
        raise RuntimeError(f"node {data[i]['_name']} has no widget")
    w.update({"_enabled": enabled, "alignMode": 1, "_alignFlags": flags,
              "_left": left or 0, "_right": right or 0,
              "_top": top or 0, "_bottom": bottom or 0,
              "_verticalCenter": vcenter, "_horizontalCenter": hcenter,
              "_originalWidth": data[i]["_contentSize"]["width"],
              "_originalHeight": data[i]["_contentSize"]["height"]})

def sprite(i: int, asset: str):
    cid, s = comp(i, "cc.Sprite")
    if s is None:
        return
    s["_enabled"] = True
    s["_spriteFrame"] = {"__uuid__": frame(asset)}
    s["_type"] = 0
    s["_sizeMode"] = 0
    s["_isTrimmedMode"] = False

def label(i: int, text: str, fs: float, lh: float, color: dict, align: int):
    cid, c = comp(i, "cc.Label")
    if c is None:
        raise RuntimeError(f"node {data[i]['_name']} has no label")
    c.update({"_enabled": True, "_string": text, "_N$string": text,
              "_fontSize": fs, "_lineHeight": lh, "_enableWrapText": False,
              "_isSystemFontUsed": False, "_N$file": {"__uuid__": FONT},
              "_N$horizontalAlign": align, "_N$verticalAlign": 1,
              "_N$overflow": 1, "_spacingX": 0})
    data[i]["_color"] = dict(color)

root = next(i for i, o in enumerate(data) if o.get("__type__") == "cc.Node" and o.get("_parent") is None)
BASE_W, BASE_H = 750, 1334

# 1. 背景
bg = node("V8登录背景")
size(bg, 750, 1624)
sprite(bg, "login_bg")
widget(bg, 45, left=0, right=0, top=0, bottom=0)
pos(bg, 0, 0)
data[bg]["_color"] = {"__type__": "cc.Color", "r": 255, "g": 255, "b": 255, "a": 255}

# 2. 版本号
ver = node("ver")
size(ver, 100, 30)
pos(ver, -337, 611)
widget(ver, 9, left=38, top=41)
label(ver, "ver 1.0", 20, 30, VER, 0)

# 3. 品牌（NG+POKER 透明图，节点含阴影留白）
logo = node("登录LOGO")
size(logo, 200, 280)
pos(logo, 0, BASE_H / 2 - 387 - 140)
widget(logo, 17, top=387, hcenter=0)
sprite(logo, "login_logo")
data[logo]["_color"] = {"__type__": "cc.Color", "r": 255, "g": 255, "b": 255, "a": 255}

# 4. 两个输入底板
for path, t, h in (("BACKGROUND_SPRITE", 750, 117), ("BACKGROUND_SPRITE2", 882, 118)):
    pass

row_a = data[root]["_children"][5]["__id__"]   # 第一块 BACKGROUND_SPRITE
row_b = data[root]["_children"][7]["__id__"]   # 第二块 BACKGROUND_SPRITE
for i, t, h in ((row_a, 750, 117), (row_b, 882, 118)):
    size(i, 654, h)
    pos(i, 0, BASE_H / 2 - t - h / 2)
    widget(i, 17, top=t, hcenter=0)
    sprite(i, "login_input_row")
    data[i]["_color"] = {"__type__": "cc.Color", "r": 255, "g": 255, "b": 255, "a": 255}

# 5. 账号 / 密码 EditBox
for name, t, h in (("手机号", 750, 117), ("密码", 882, 118)):
    eb = node(name)
    size(eb, 654, h)
    pos(eb, 0, BASE_H / 2 - t - h / 2)
    widget(eb, 17, top=t, hcenter=0)

# 账号
u = node("手机号")
size(u, 654, 117); pos(u, 0, BASE_H / 2 - 750 - 58.5)
# 占位美术隐藏但保留名字/显隐逻辑（panelLogin.ts 会切换 active）
for p in ("手机号/V7账号占位美术字", "密码/V7密码占位美术字"):
    n = node(p); data[n]["_opacity"] = 0
# 图标
for p, asset, color in (("手机号/sj", "login_icon_person", ICON_A),
                        ("密码/mm", "login_icon_lock", ICON_B)):
    n = node(p); data[n]["_active"] = True; size(n, 36, 36); pos(n, -289, 0)
    sprite(n, asset); data[n]["_color"] = dict(color); data[n]["_opacity"] = 255

# 占位/输入标签
for p, text, color, active in (
    ("手机号/PLACEHOLDER_LABEL", "请输入账号", PH, True),
    ("密码/PLACEHOLDER_LABEL", "请输入密码", PH, True),
    ("手机号/TEXT_LABEL", "", WHITE, False),
    ("密码/TEXT_LABEL", "", WHITE, False),
):
    n = node(p); data[n]["_active"] = active
    data[n]["_anchorPoint"]["x"] = 0
    size(n, 500, 117 if "手机号" in p else 118)
    pos(n, -237, 0)
    label(n, text, 30, 38, color, 0)
    data[n]["_color"] = dict(color)
# 清空按钮移到输入框右内侧，图标仍隐藏
for p in ("手机号/清除用户", "密码/清除密码"):
    n = node(p); data[n]["_components"] = data[n]["_components"]
    size(n, 52, 117); pos(n, 301, 0)

# 6. 链接（沿用现有按钮节点名：忘记密码 / 注册账号）
reset = node("忘记密码")
size(reset, 200, 39)
pos(reset, -375 + 48 + 100, BASE_H / 2 - 1033 - 19.5)
widget(reset, 9, left=48, top=1033)
comp(reset, "cc.Sprite")[1]["_enabled"] = False
nl = node("忘记密码/New Label")
data[nl]["_active"] = True; size(nl, 200, 39); pos(nl, 0, 0)
label(nl, "重置密码", 26, 32, GOLD_L, 0)
ul = node("忘记密码/忘记密码")
data[ul]["_active"] = True; size(ul, 42, 2); pos(ul, -48, -19.5)
sprite(ul, "login_underline")
data[ul]["_color"] = dict(GOLD_L); data[ul]["_opacity"] = 140

reg = node("注册账号")
size(reg, 200, 39)
pos(reg, 375 - 48 - 100, BASE_H / 2 - 1033 - 19.5)
widget(reg, 33, right=48, top=1033)
comp(reg, "cc.Sprite")[1]["_enabled"] = False
rl = node("注册账号/注册账号文字")
data[rl]["_active"] = True; size(rl, 200, 39); pos(rl, 0, 0)
label(rl, "快速注册", 26, 32, GOLD_R, 2)
ru = node("注册账号/注册按钮遮字底")
data[ru]["_active"] = True; size(ru, 42, 2); pos(ru, 48, -19.5)
sprite(ru, "login_underline")
data[ru]["_color"] = dict(GOLD_R); data[ru]["_opacity"] = 140

# 7. 登录按钮
btn = node("登陆")
size(btn, 654, 126)
pos(btn, 0, BASE_H / 2 - 1118 - 63)
widget(btn, 17, top=1118, hcenter=0)
sprite(btn, "login_button")
data[btn]["_color"] = {"__type__": "cc.Color", "r": 255, "g": 255, "b": 255, "a": 255}

# 8. 关闭旧展示元素
for p in ("label", "toggle", "内网", "外网", "db2", "bottom"):
    try:
        data[node(p)]["_active"] = False
    except Exception:
        pass

PREFAB.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("已写入 V10 素版登录预制体。")
