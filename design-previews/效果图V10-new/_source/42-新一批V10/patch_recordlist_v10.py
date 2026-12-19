# -*- coding: utf-8 -*-
import json, os
ROOT = "/Volumes/SSD/qing"
P = os.path.join(ROOT, "assets/resources/UI/panelRecordList.prefab")
d = json.load(open(P, encoding="utf-8"))
def name(i): return d[i].get("_name", "")
def kids(i): return [c["__id__"] for c in d[i].get("_children", [])]
def child(i, nm):
    for c in kids(i):
        if name(c) == nm: return c
    raise KeyError(nm + " under " + name(i))
def path(i, p):
    for s in p.split("/"): i = child(i, s)
    return i
def comp(i, t):
    for c in d[i].get("_components", []):
        co = d[c["__id__"]]
        if co.get("__type__") == t: return co
    return None
def size(i, w, h): d[i]["_contentSize"]["width"] = w; d[i]["_contentSize"]["height"] = h
def pos(i, x, y): a = d[i]["_trs"]["array"]; a[0] = x; a[1] = y
def active(i, v): d[i]["_active"] = v
def widget_off(i):
    for c in d[i].get("_components", []):
        co = d[c["__id__"]]
        if co.get("__type__") == "cc.Widget":
            co["_enabled"] = False
def sprite_off(i):
    co = comp(i, "cc.Sprite")
    if co is not None: co["_enabled"] = False; d[i]["_color"]["a"] = 0
def label(i, **kw):
    co = comp(i, "cc.Label"); o = d[i]
    if "fs" in kw:
        co["_fontSize"] = kw["fs"]; co["_lineHeight"] = kw.get("lh", kw["fs"] + 4)
    if "color" in kw:
        o["_color"] = {"__type__": "cc.Color", "r": kw["color"][0], "g": kw["color"][1], "b": kw["color"][2], "a": kw.get("a", 255)}
    if "align" in kw: co["_N$horizontalAlign"] = kw["align"]
    if "bold" in kw and "enableBold" in co: co["enableBold"] = kw["bold"]

root = 1
ids_all = json.load(open(os.path.join(ROOT, "design-previews/效果图V10-new/_source/42-新一批V10/recordlist_asset_uuids.json")))
bg = path(root, "bg")
sp = comp(bg, "cc.Sprite"); sp["_spriteFrame"] = {"__uuid__": ids_all["plate"]["sf"], "__expectedType__": "cc.SpriteFrame"}
size(bg, 750, 1624); pos(bg, 0, 0)
sprite_off(child(root, "横幅"))
stat = child(root, "统计"); sprite_off(stat); widget_off(stat); pos(stat, 0, 377.5); active(child(stat, "局数手数"), False)
for nm, x in (("总局数", -147.5), ("总手数", 167.5)):
    ln = child(stat, nm); pos(ln, x, 0); size(ln, 240, 46); label(ln, fs=34, lh=42, color=(247, 218, 152))

cond = child(root, "条件"); sprite_off(cond); widget_off(cond); pos(cond, 0, 296)
lay = comp(cond, "cc.Layout")
if lay: lay["_enabled"] = False
tabs = [("0", -215, 224, "rp_tab_off_today"), ("-1", 7.5, 204, "rp_tab_off_yest"), ("-2", 226, 214, "rp_tab_off_before")]
for nm, x, w, _ in tabs:
    t = child(cond, nm); size(t, w, 66); pos(t, x, 0)
    for ch in ("Background", "checkmark"):
        c = child(t, ch); size(c, w, 66); pos(c, 0, 0)
        v8 = next((k for k in kids(c) if name(k) == "V8日期文字"), None)
        if v8 is not None: active(v8, False)

active(child(root, "V8战绩列表底框"), False)
active(child(root, "V8保留提示"), False)
head = child(root, "标题"); active(head, False)

# 列表
lst = child(root, "战绩列表"); widget_off(lst); size(lst, 698, 744); pos(lst, 0, -208); sprite_off(lst)
view = child(lst, "view"); size(view, 698, 744); pos(view, 0, 0)
content = child(view, "content"); size(content, 698, 744); pos(content, 0, 372)
lay = comp(content, "cc.Layout")
if lay:
    lay["_layoutSize"]["width"] = 698; lay["_layoutSize"]["height"] = 744
    lay["_N$cellSize"]["width"] = 698; lay["_N$cellSize"]["height"] = 120
    lay["_N$spacingX"] = 0; lay["_N$spacingY"] = 4
    lay["_N$paddingTop"] = 0; lay["_N$paddingBottom"] = 0; lay["_N$paddingLeft"] = 0; lay["_N$paddingRight"] = 0

# 分页
pg = child(root, "分页"); sprite_off(pg); widget_off(pg); pos(pg, 0, -633); size(pg, 760, 76)
lay = comp(pg, "cc.Layout")
if lay: lay["_enabled"] = False
ids = json.load(open(os.path.join(ROOT, "design-previews/效果图V10-new/_source/42-新一批V10/recordlist_asset_uuids.json")))
for nm, x, key in (("首页", -253, "first"), ("上一页", -144, "prev"), ("下一页", 145, "next"), ("尾页", 254, "last")):
    b = child(pg, nm); size(b, 102, 68); pos(b, x, 0)
    sp = comp(b, "cc.Sprite"); sp["_spriteFrame"] = {"__uuid__": ids[key]["sf"], "__expectedType__": "cc.SpriteFrame"}
    for k in kids(b): active(k, False)
pill = child(pg, "V8页码底框"); size(pill, 180, 64); pos(pill, 0, 0)
pnum = child(pg, "页码"); size(pnum, 180, 64); pos(pnum, 0, 0)
label(pnum, fs=30, lh=36, color=(64, 32, 12))
ol = comp(pnum, "cc.LabelOutline")
if ol is not None: ol["_enabled"] = False

# 顶栏：隐藏旧样式，只保留「关闭」按钮点击区覆盖在设计返回圆钮上
title = child(root, "title"); sprite_off(title); widget_off(title); size(title, 750, 120); pos(title, 0, 760)
active(child(title, "我的战绩"), False)
active(child(title, "客服"), False)
close = child(title, "关闭"); sprite_off(close); size(close, 70, 70); pos(close, -327, 0)
for k in kids(close): active(k, False)

json.dump(d, open(P, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("panelRecordList patched")
