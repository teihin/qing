# -*- coding: utf-8 -*-
"""把牌背选项改为红色第一（默认）并同步 prefab/场景：牌背1(红) 左、牌背0(蓝) 中、牌背2(绿) 右。"""
import json, os

ROOT = "/Volumes/SSD/qing"
FILES = [
    os.path.join(ROOT, "assets/resources/UI/panelGameView.prefab"),
    os.path.join(ROOT, "assets/Scenes/drh8.fire"),
]


def child(d, idx, name):
    for c in d[idx].get("_children", []) or []:
        if d[c["__id__"]].get("_name") == name:
            return c["__id__"]
    return None


def path(d, root, p):
    cur = root
    for seg in p.split("/"):
        cur = child(d, cur, seg)
        if cur is None:
            return None
    return cur


def find_panel(d):
    for i, o in enumerate(d):
        if isinstance(o, dict) and o.get("__type__") == "cc.Node" and o.get("_name") == "panelGameView":
            return i
    return None


def find_comp(d, idx, typ):
    for cr in d[idx].get("_components", []) or []:
        if d[cr["__id__"]].get("__type__") == typ:
            return cr["__id__"]
    return None


def set_checked(d, tg_idx, checked):
    ci = find_comp(d, tg_idx, "cc.Toggle")
    if ci is not None:
        d[ci]["_N$isChecked"] = bool(checked)
    ck = child(d, tg_idx, "checkmark")
    if ck is not None:
        d[ck]["_active"] = bool(checked)


for fn in FILES:
    d = json.load(open(fn, encoding="utf-8"))
    panel = 1 if fn.endswith(".prefab") else find_panel(d)
    assert panel is not None, fn
    back = path(d, panel, "系统设置/设置/牌背")
    assert back is not None, (fn, "牌背 not found")
    n_red = child(d, back, "牌背1")   # 牌背1.png = 红色
    n_blue = child(d, back, "牌背0")  # 牌背0.png = 蓝色
    n_green = child(d, back, "牌背2")
    assert n_red and n_blue and n_green, fn
    # 取现有槽位：左 -156、中 0、右 156，保持 y
    y_red = d[n_red]["_trs"]["array"][1]
    y_blue = d[n_blue]["_trs"]["array"][1]
    xs = sorted([d[n_red]["_trs"]["array"][0], d[n_blue]["_trs"]["array"][0], d[n_green]["_trs"]["array"][0]])
    x_left, x_mid, x_right = float(xs[0]), float(xs[1]), float(xs[2])
    d[n_red]["_trs"]["array"][0] = x_left;   # 红第一
    d[n_red]["_trs"]["array"][1] = y_red
    d[n_blue]["_trs"]["array"][0] = x_mid;   # 蓝第二
    d[n_blue]["_trs"]["array"][1] = y_blue
    d[n_green]["_trs"]["array"][0] = x_right
    # 层级顺序：红在蓝前，选中态默认红
    kids = d[back]["_children"]
    ids = [c["__id__"] for c in kids]
    if n_red in ids and n_blue in ids:
        i_blue = next(k for k, c in enumerate(kids) if c["__id__"] == n_blue)
        i_red = next(k for k, c in enumerate(kids) if c["__id__"] == n_red)
        if i_blue < i_red:
            kids[i_blue], kids[i_red] = kids[i_red], kids[i_blue]
    set_checked(d, n_red, True)
    set_checked(d, n_blue, False)
    set_checked(d, n_green, False)
    json.dump(d, open(fn, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("patched", os.path.relpath(fn, ROOT), "back order: 牌背1(红) 牌背0(蓝) 牌背2(绿)")
