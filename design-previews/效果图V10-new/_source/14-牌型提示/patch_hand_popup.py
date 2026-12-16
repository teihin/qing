# -*- coding: utf-8 -*-
"""牌型提示 V10 换皮：只替换 bg 底板与标题牌切图，2.png 牌面节点、位置、尺寸与遮罩均不动。"""
import os, json
ROOT = "/Volumes/SSD/qing"
HERE = os.path.join(ROOT, "design-previews/效果图V10-new/_source/14-牌型提示")
IDS = json.load(open(os.path.join(HERE, "hand_ids.json"), encoding="utf-8"))

def find_node(d, name):
    for i, o in enumerate(d):
        if isinstance(o, dict) and o.get("__type__") == "cc.Node" and o.get("_name") == name:
            return i
    return None

def child(d, idx, name):
    for c in d[idx].get("_children") or []:
        if d[c["__id__"]]["_name"] == name:
            return c["__id__"]
    raise RuntimeError("missing child " + name)

def comp(d, idx, typ):
    for c in d[idx].get("_components") or []:
        o = d[c["__id__"]]
        if o.get("__type__") == typ:
            return c["__id__"], o
    raise RuntimeError("missing comp " + typ)

def set_sprite(d, node_idx, sf_uuid):
    ci, sp = comp(d, node_idx, "cc.Sprite")
    sp["_spriteFrame"] = {"__uuid__": sf_uuid}
    sp["_type"] = 0      # SIMPLE，避免 9 宫格边框参数影响新图
    sp["_sizeMode"] = 0  # CUSTOM
    sp["_fillType"] = 0

def patch(path):
    d = json.load(open(path, encoding="utf-8"))
    root = find_node(d, "牌型提示")
    assert root is not None, path
    rn = d[root]
    assert not rn["_active"]  # 默认隐藏状态保持不变

    bg = child(d, root, "bg")
    set_sprite(d, bg, IDS["hand_panel_bg"]["sf"])
    # 620x1240 与切图 1240x2480 同比例，节点尺寸/位置/Widget 均保持原样

    title = child(d, bg, "New Sprite")
    set_sprite(d, title, IDS["hand_title_plate"]["sf"])
    # 350x76 与切图 700x152 同比例，节点尺寸/位置/Widget 均保持原样

    # 标题文字已烘焙进标题牌，隐藏动态 Label 避免重影（节点与组件保留）
    label_node = child(d, title, "V8文字")
    d[label_node]["_active"] = False

    # 2.png 牌面节点（paixingtishi_03）和 V8遮罩：完全不动
    content = child(d, root, "paixingtishi_03")
    print(path, "content sf", [d[c["__id__"]].get("_spriteFrame") for c in d[content]["_components"] if d[c["__id__"]].get("__type__") == "cc.Sprite"])

    json.dump(d, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("patched", path)

if __name__ == "__main__":
    patch(os.path.join(ROOT, "assets/Scenes/drh8.fire"))
    patch(os.path.join(ROOT, "assets/resources/UI/panelGameView.prefab"))
