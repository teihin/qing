# -*- coding: utf-8 -*-
"""V13：把新翻页组件（4 按钮 + 无字胶囊底 + 圆点光线）与翻牌提示/按钮落地到 panelGameView.prefab 和 drh8.fire。"""
import json, os

ROOT = "/Volumes/SSD/qing"
PREFAB = os.path.join(ROOT, "assets/resources/UI/panelGameView.prefab")
SCENE = os.path.join(ROOT, "assets/Scenes/drh8.fire")
SRCDIR = os.path.join(ROOT, "design-previews/效果图V10-new/_source/34-牌局回顾V10")
IDS = json.load(open(os.path.join(SRCDIR, "review_v13_ids.json"), encoding="utf-8"))
SF = {k: v["sf"] for k, v in IDS.items()}

SAVEH = 1334.0
PH = 1624.0


def find_root(d):
    for i, n in enumerate(d):
        if not isinstance(n, dict) or n.get("__type__") != "cc.Node" or n.get("_name") != "牌局回顾":
            continue
        par = d[n["_parent"]["__id__"]] if n.get("_parent") else {}
        if par.get("_name") != "panelGameView":
            continue
        names = [d[c["__id__"]].get("_name") for c in n.get("_children", [])]
        if "分页" in names and "翻牌" in names:
            return i
    raise RuntimeError("牌局回顾 root not found")


def patch(d, path):
    R = find_root(d)

    def child(idx, name):
        for c in d[idx].get("_children", []) or []:
            if d[c["__id__"]].get("_name") == name:
                return c["__id__"]
        raise KeyError(f"child {name} of {d[idx].get('_name')} not found")

    def comp(idx, t):
        for c in d[idx].get("_components", []) or []:
            o = d[c["__id__"]]
            if o is not None and o.get("__type__") == t:
                return o
        return None

    def comp_id(idx, t):
        for c in d[idx].get("_components", []) or []:
            o = d[c["__id__"]]
            if o is not None and o.get("__type__") == t:
                return c["__id__"]
        return None

    def set_pos(idx, x, y):
        a = d[idx]["_trs"]["array"]; a[0] = x; a[1] = y
        d[idx]["_trs"]["array"] = a

    def set_size(idx, w, h):
        d[idx]["_contentSize"]["width"] = w; d[idx]["_contentSize"]["height"] = h
        for c in d[idx].get("_components", []) or []:
            o = d[c["__id__"]]
            if o is not None and o.get("__type__") == "cc.Sprite":
                o["_sizeMode"] = 0

    def set_sf(idx, sf):
        sp = comp(idx, "cc.Sprite"); assert sp is not None, d[idx].get("_name")
        sp["_spriteFrame"] = {"__uuid__": sf}
        sp["_sizeMode"] = 0

    def set_widget(idx, flags=None, l=None, r=None, t=None, b=None):
        w = comp(idx, "cc.Widget"); assert w is not None
        if flags is not None: w["_alignFlags"] = flags
        if l is not None: w["_left"] = l
        if r is not None: w["_right"] = r
        if t is not None: w["_top"] = t
        if b is not None: w["_bottom"] = b

    def set_label(idx, s=None, fs=None, lh=None, color=None, align=None, bold=None):
        lb = comp(idx, "cc.Label"); assert lb is not None, d[idx].get("_name")
        if s is not None:
            lb["_string"] = s; lb["_N$string"] = s
        if fs is not None: lb["_fontSize"] = fs
        if lh is not None: lb["_lineHeight"] = lh
        if color is not None:
            c = {"__type__": "cc.Color", "r": color[0], "g": color[1], "b": color[2], "a": color[3]}
            lb["_color"] = c; d[idx]["_color"] = c
        if align is not None: lb["_N$horizontalAlign"] = align
        if bold is not None: lb["_styleFlags"] = 1 if bold else 0

    def label_to_sprite(idx, sf, tmpl_idx):
        """把翻牌提示节点上的 Label 组件原位换成 Sprite，去掉 LabelShadow，保留 Widget。"""
        cid = comp_id(idx, "cc.Label")
        if cid is None:
            sp = comp(idx, "cc.Sprite"); assert sp is not None, d[idx].get("_name")
            sp["_spriteFrame"] = {"__uuid__": sf}; sp["_sizeMode"] = 0
            d[idx]["_color"] = {"__type__": "cc.Color", "r": 255, "g": 255, "b": 255, "a": 255}
            return
        tmpl_cid = comp_id(tmpl_idx, "cc.Sprite"); assert tmpl_cid is not None
        tmpl = json.loads(json.dumps(d[tmpl_cid]))
        old = d[cid]
        tmpl["node"] = {"__id__": idx}
        tmpl["_enabled"] = True
        tmpl["_spriteFrame"] = {"__uuid__": sf}
        tmpl["_sizeMode"] = 0
        tmpl["_id"] = old.get("_id", "")
        d[cid] = tmpl
        # 移除 LabelShadow，保留 Sprite + Widget（原数组顺序）
        new_comps = []
        for c in d[idx]["_components"]:
            o = d[c["__id__"]]
            if o is not None and o.get("__type__") == "cc.LabelShadow":
                o["_enabled"] = False
                continue
            new_comps.append(c)
        d[idx]["_components"] = new_comps
        d[idx]["_color"] = {"__type__": "cc.Color", "r": 255, "g": 255, "b": 255, "a": 255}

    # ---------- 分页：收进右侧面板（646 宽），整体 0.91 缩放保持原图比例 ----------
    SC = 0.91
    pager = child(R, "分页")
    set_size(pager, 646, 112)
    set_widget(pager, flags=44, l=104, r=0, b=52)  # LEFT|RIGHT|BOTTOM，左右对齐面板 104..750
    set_pos(pager, 52, -(SAVEH / 2) + 52 + 56)
    pl = comp(pager, "cc.Layout")
    if pl is not None: pl["_enabled"] = False
    # 4 个圆钮（91x91）
    for nm, ox, sfn in [
        ("首页", -291.33 * SC, "review_pg_first_v13"),
        ("上一页", -193.33 * SC, "review_pg_prev_v13"),
        ("下一页", 192.67 * SC, "review_pg_next_v13"),
        ("尾页", 291.0 * SC, "review_pg_last_v13"),
    ]:
        n = child(pager, nm); set_size(n, 100 * SC, 100 * SC); set_pos(n, ox, 0); set_sf(n, SF[sfn])
    # 胶囊 + 圆点光线（271.18x108.59），相对按钮中心下移 10.62
    pill = child(pager, "V8页码底框")
    set_size(pill, 298 * SC, 119.33 * SC); set_pos(pill, 0.33 * SC, -11.67 * SC); set_sf(pill, SF["review_page_pill_v13"])
    # 动态页码（只留运行时 Label，底图已擦除 8/8）
    pnum = child(pager, "页码")
    set_size(pnum, 200, 40); set_pos(pnum, 0, 4.67 * SC)
    set_label(pnum, s="13 / 91", fs=33, lh=37, color=(239, 204, 162, 255), align=1, bold=True)

    # 旧页脚装饰隐藏（圆点已并入新胶囊底图）
    foot = child(R, "V10页脚装饰")
    d[foot]["_active"] = False

    # ---------- 翻牌提示：烘焙字图（343x77，原 Widget 左 146 中心线不变） ----------
    tip = child(R, "翻牌提示")
    pager_pill = child(pager, "V8页码底框")
    label_to_sprite(tip, SF["review_flip_tip_v13"], pager_pill)
    set_size(tip, 343, 77)
    set_widget(tip, flags=12, l=120.7, b=267.7)
    set_pos(tip, 120.7 + 171.5 - 375, -(SAVEH / 2) + 267.7 + 38.5)
    d[tip]["_active"] = True
    d[tip]["_opacity"] = 255

    tipd = child(R, "翻牌提示装饰")
    d[tipd]["_opacity"] = 0
    d[tipd]["_active"] = False

    # ---------- 翻牌按钮：200x96 底图（内文已擦除），动态标题/价格/钻石叠放 ----------
    flip = child(R, "翻牌")
    set_sf(flip, SF["review_flip_btn_v13"])
    set_size(flip, 200, 96)
    set_widget(flip, flags=36, r=15, b=256)
    set_pos(flip, 375 - 15 - 100, -(SAVEH / 2) + 256 + 48)
    ttl = child(flip, "标题")
    set_label(ttl, s="翻牌", fs=23, lh=28, color=(247, 208, 94, 255), align=1, bold=True)
    set_size(ttl, 90, 28); set_pos(ttl, 7.8, 15.0)
    price = child(flip, "价格")
    set_label(price, s="500钻", fs=22, lh=26, color=(245, 202, 76, 255), align=1, bold=True)
    set_size(price, 100, 28); set_pos(price, 12.7, -11.7)
    gem = child(flip, "钻标")
    set_size(gem, 16, 16); set_pos(gem, -34.0, -11.7); set_sf(gem, SF["review_flip_gem_v13"])

    print("patched", path, "R=", R)


for path in (PREFAB, SCENE):
    data = json.load(open(path, encoding="utf-8"))
    patch(data, path)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def ensure_resource_frame(d, path, name, sf_uuid, w=200, h=96):
    """在 牌局回顾/V10资源 下登记换肤用 SpriteFrame（已存在则只更新贴图）。"""
    import uuid, base64, copy
    R = find_root(d)

    def ch(idx, nm):
        for c in d[idx].get("_children", []) or []:
            if d[c["__id__"]].get("_name") == nm:
                return c["__id__"]
        return None

    res = ch(R, "V10资源")
    assert res is not None
    ex = ch(res, name)
    if ex is not None:
        for c in d[ex].get("_components", []):
            o = d[c["__id__"]]
            if o.get("__type__") == "cc.Sprite":
                o["_spriteFrame"] = {"__uuid__": sf_uuid}
        return
    tpl_node_id = d[res]["_children"][0]["__id__"]
    tpl_node = d[tpl_node_id]
    tpl_comp_id = tpl_node["_components"][0]["__id__"]
    tpl_info_id = tpl_node["_prefab"]["__id__"]
    node_i = len(d); comp_i = len(d) + 1; info_i = len(d) + 2
    nd = copy.deepcopy(tpl_node)
    nd["_name"] = name
    nd["_parent"] = {"__id__": res}
    nd["_children"] = []
    nd["_components"] = [{"__id__": comp_i}]
    nd["_prefab"] = {"__id__": info_i}
    nd["_contentSize"]["width"] = w; nd["_contentSize"]["height"] = h
    arr = nd["_trs"]["array"]; arr[0] = 0; arr[1] = 0; arr[2] = 0
    cp = copy.deepcopy(d[tpl_comp_id])
    cp["node"] = {"__id__": node_i}
    cp["_spriteFrame"] = {"__uuid__": sf_uuid}
    cp["_sizeMode"] = 0
    info = copy.deepcopy(d[tpl_info_id])
    info["fileId"] = base64.b64encode(uuid.uuid4().bytes).decode().rstrip("=")
    d.append(nd); d.append(cp); d.append(info)
    d[res]["_children"].append({"__id__": node_i})
    print("added resource frame", name, "to", path)


if __name__ == "__main__" or True:
    for path in (PREFAB, SCENE):
        data = json.load(open(path, encoding="utf-8"))
        ensure_resource_frame(data, path, "翻牌已翻", SF["review_flip_btn_opened_v13"])
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
