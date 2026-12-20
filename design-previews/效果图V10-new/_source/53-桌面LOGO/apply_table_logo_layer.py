# -*- coding: utf-8 -*-
"""把 BK/img 改为独立的桌面 LOGO 透明贴图层（Prefab 与 drh8.fire 同步）"""
import json, os, copy

ROOT = "/Volumes/SSD/qing"
TEX = os.path.join(ROOT, "assets/resources/zuotype/logo")
TARGETS = [os.path.join(ROOT, "assets/resources/UI/panelGameView.prefab"),
           os.path.join(ROOT, "assets/Scenes/drh8.fire")]

meta = json.load(open(os.path.join(TEX, "table_logo_1.png.meta"), encoding="utf-8"))
DEFAULT_UUID = meta["subMetas"]["table_logo_1"]["uuid"]

W, H = 250, 81
TOP = 959.5
DESIGN_CENTER_Y = 667  # 750x1334 设计基准
POS_Y = DESIGN_CENTER_Y - (TOP + H / 2)  # 运行时由 Widget 按顶锚点吸附

for path in TARGETS:
    p = json.load(open(path, encoding="utf-8"))
    bk = None
    for n in p:
        if isinstance(n, dict) and n.get("__type__") == "cc.Node" and n.get("_name") == "BK":
            bk = n; break
    assert bk is not None, path
    img = None
    for c in bk["_children"]:
        cn = p[c["__id__"]]
        if cn.get("_name") == "img":
            img = cn; img_id = c["__id__"]; break
    assert img is not None, path
    img["_active"] = True
    img["_contentSize"] = {"__type__": "cc.Size", "width": W, "height": H}
    arr = img["_trs"]["array"]
    arr[0] = 0; arr[1] = POS_Y
    # sprite
    spr = None
    for c in img["_components"]:
        comp = p[c["__id__"]]
        if comp.get("__type__") == "cc.Sprite":
            spr = comp; break
    assert spr is not None, path
    spr["_spriteFrame"] = {"__uuid__": DEFAULT_UUID}
    spr["_sizeMode"] = 0
    spr["_isTrimmedMode"] = False
    # widget
    has_widget = any(p[c["__id__"]].get("__type__") == "cc.Widget" for c in img["_components"])
    if not has_widget:
        wid = len(p)
        widget = {
            "__type__": "cc.Widget", "_name": "", "_objFlags": 0,
            "node": {"__id__": img_id}, "_enabled": True, "alignMode": 1, "_target": None,
            "_alignFlags": 17, "_left": 0, "_right": 0, "_top": TOP, "_bottom": 0,
            "_verticalCenter": 0, "_horizontalCenter": 0,
            "_isAbsLeft": True, "_isAbsRight": True, "_isAbsTop": True, "_isAbsBottom": True,
            "_isAbsHorizontalCenter": True, "_isAbsVerticalCenter": True,
            "_originalWidth": W, "_originalHeight": H, "_id": ""
        }
        p.append(widget)
        img["_components"].append({"__id__": wid})
    else:
        for c in img["_components"]:
            comp = p[c["__id__"]]
            if comp.get("__type__") == "cc.Widget":
                comp.update({"_alignFlags": 17, "_top": TOP, "_horizontalCenter": 0, "_left": 0, "_right": 0, "_bottom": 0,
                             "_originalWidth": W, "_originalHeight": H})
    json.dump(p, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("patched", os.path.relpath(path, ROOT), "img_node", img_id, "POS_Y", POS_Y, "widget", wid if not has_widget else "existing")
