# -*- coding: utf-8 -*-
"""实时战绩 V10 1:1 落地：写 assets/V10/19-实时战绩/ 并 patch
panelGameView.prefab / drh8.fire（实时战绩子树）、Prefabs/带入记录.prefab、Prefabs/观战对象.prefab。
保留所有节点名、组件、层级与脚本逻辑入口。"""
import os, json, shutil, uuid

ROOT = "/Volumes/SSD/qing"
SRC = os.path.join(ROOT, "design-previews/效果图V10-new/_source/19-实时战绩")
OUT = os.path.join(ROOT, "assets/V10/19-实时战绩")
TEMPLATE = os.path.join(ROOT, "assets/V10/13-牌局菜单/menu/menu_panel_4.png.meta")
DIR_TEMPLATE = os.path.join(ROOT, "assets/V10/15-牌局设置.meta")
NS = uuid.UUID("6f1e8d1a-4a5b-4c7d-9e8f-20261216cc19")

FILES = [
    ("record_bg_v10.png", "record_bg_v10"),
    ("record_title_v10.png", "record_title_v10"),
    ("record_thead_v10.png", "record_thead_v10"),
    ("record_row_live_v10.png", "record_row_live_v10"),
    ("record_row_sold_v10.png", "record_row_sold_v10"),
    ("record_watch_v10.png", "record_watch_v10"),
    ("record_toggle_track_v10.png", "record_toggle_track_v10"),
    ("record_toggle_knob_v10.png", "record_toggle_knob_v10"),
    ("record_close_v10.png", "record_close_v10"),
    ("record_cuo_title_v10.png", "record_cuo_title_v10"),
    ("record_cuo_line_v10.png", "record_cuo_line_v10"),
    ("record_avatar_ring_v10.png", "record_avatar_ring_v10"),
    ("record_scroll_thumb_v10.png", "record_scroll_thumb_v10"),
    ("record_divide_line_v10.png", "record_divide_line_v10"),
]

os.makedirs(OUT, exist_ok=True)
if not os.path.exists(OUT + ".meta"):
    dm = json.load(open(DIR_TEMPLATE, encoding="utf-8"))
    dm["uuid"] = str(uuid.uuid5(NS, "record-dir"))
    json.dump(dm, open(OUT + ".meta", "w", encoding="utf-8"), ensure_ascii=False, indent=2)

ids = {}
from PIL import Image
for src_name, name in FILES:
    src = os.path.join(SRC, src_name)
    dst = os.path.join(OUT, name + ".png")
    shutil.copyfile(src, dst)
    w, h = Image.open(src).size
    u = str(uuid.uuid5(NS, "rec:" + name))
    sf = str(uuid.uuid5(NS, "rec:" + name + ":sf"))
    m = json.load(open(TEMPLATE, encoding="utf-8"))
    m["uuid"] = u; m["width"] = w; m["height"] = h
    tpl = list(m["subMetas"].values())[0]
    tpl["uuid"] = sf; tpl["rawTextureUuid"] = u
    tpl["width"] = w; tpl["height"] = h; tpl["rawWidth"] = w; tpl["rawHeight"] = h
    m["subMetas"] = {name: tpl}
    json.dump(m, open(dst + ".meta", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    ids[name] = {"uuid": u, "sf": sf, "size": [w, h]}
json.dump(ids, open(os.path.join(SRC, "record_v10_ids.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)


def sf(name): return ids[name]["sf"]
WHITE = {"__type__": "cc.Color", "r": 255, "g": 255, "b": 255, "a": 255}
def col(r, g, b, a=255): return {"__type__": "cc.Color", "r": r, "g": g, "b": b, "a": a}


def load(path_):
    d = json.load(open(path_, encoding="utf-8"))
    return d if isinstance(d, list) else d["__objs__"]


def save(path_, d):
    orig = json.load(open(path_, encoding="utf-8"))
    if isinstance(orig, list):
        json.dump(d, open(path_, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    else:
        orig["__objs__"] = d
        json.dump(orig, open(path_, "w", encoding="utf-8"), ensure_ascii=False, indent=2)


def child(d, idx, name):
    for c in d[idx].get("_children", []) or []:
        if d[c["__id__"]].get("_name") == name:
            return c["__id__"]
    raise RuntimeError("missing child %s under %s" % (name, d[idx].get("_name")))


def find_node(d, name, parent_name=None):
    for i, o in enumerate(d):
        if isinstance(o, dict) and o.get("__type__") == "cc.Node" and o.get("_name") == name:
            if parent_name is None:
                return i
            p = (o.get("_parent") or {}).get("__id__")
            if p is not None and d[p].get("_name") == parent_name:
                return i
    raise RuntimeError("node not found %s" % name)


def comp(d, idx, typ):
    for c in d[idx].get("_components", []) or []:
        o = d[c["__id__"]]
        if o.get("__type__") == typ:
            return o
    return None


def set_pos(d, idx, x, y):
    a = d[idx]["_trs"]["array"]
    a[0] = x; a[1] = y


def set_size(d, idx, w, h):
    d[idx]["_contentSize"]["width"] = w
    d[idx]["_contentSize"]["height"] = h


def set_sprite(d, idx, frame, w, h, size_mode=0):
    sp = comp(d, idx, "cc.Sprite")
    if sp is None:
        raise RuntimeError("no sprite on " + d[idx].get("_name"))
    sp["_enabled"] = True
    sp["_type"] = 0
    sp["_sizeMode"] = size_mode
    sp["_spriteFrame"] = {"__uuid__": frame}
    sp["_color"] = dict(WHITE)
    set_size(d, idx, w, h)


def set_widget(d, idx, top=None, bottom=None, left=None, right=None, ow=None, oh=None):
    w = comp(d, idx, "cc.Widget")
    if w is None:
        return
    flags = w.get("_alignFlags", 0)
    if top is not None:
        w["_top"] = top; flags |= 1
    if bottom is not None:
        w["_bottom"] = bottom; flags |= 4
    if left is not None:
        w["_left"] = left; flags |= 8
    if right is not None:
        w["_right"] = right; flags |= 2
    w["_alignFlags"] = flags
    if ow is not None: w["_originalWidth"] = ow
    if oh is not None: w["_originalHeight"] = oh


def set_label(d, idx, fs=None, color=None, line_h=None, align=None, width=None, height=None, text=None):
    lb = comp(d, idx, "cc.Label")
    if lb is None:
        return
    if fs is not None: lb["_fontSize"] = fs
    if color is not None: lb["_color"] = color
    if line_h is not None: lb["_lineHeight"] = line_h
    if align is not None: lb["_horizontalAlign"] = align
    if text is not None: lb["_string"] = text
    if width is not None or height is not None:
        cs = d[idx]["_contentSize"]
        if width is not None: cs["width"] = width
        if height is not None: cs["height"] = height


def hide(d, idx):
    d[idx]["_active"] = False


def patch_game(path_):
    d = load(path_)
    root = find_node(d, "实时战绩", "panelGameView")
    # 面板底
    bg = child(d, root, "bg")
    set_sprite(d, bg, sf("record_bg_v10"), 594, 1262)
    d[bg]["_opacity"] = 255
    set_pos(d, bg, -73.588, 0)
    # 标题
    title = child(d, root, "战绩标题")
    set_sprite(d, title, sf("record_title_v10"), 594, 176)
    set_pos(d, title, -73.588, 559)
    set_widget(d, title, top=36, ow=594, oh=176)
    # 表头（文字与分隔烘焙进图）
    thead = child(d, root, "表头")
    set_sprite(d, thead, sf("record_thead_v10"), 550, 50)
    set_pos(d, thead, -73.588, 462)
    set_widget(d, thead, top=218, ow=550, oh=50)
    for nm in ["表头昵称", "表头带入", "表头积分", "表头倒计时", "表头分隔1", "表头分隔2", "表头分隔3"]:
        hide(d, child(d, thead, nm))
    # 列表
    lst = child(d, root, "战绩列表")
    set_pos(d, lst, -73.588, 0)
    set_size(d, lst, 552, 690)
    set_widget(d, lst, top=282, bottom=439, ow=552, oh=690)
    content = child(d, child(d, lst, "view"), "content")
    for c in d[content].get("_components", []) or []:
        co = d[c["__id__"]]
        if co.get("__type__") == "cc.Layout":
            co["_N$spacingY"] = 6
    sb = child(d, lst, "V8滚动条")
    d[sb]["_active"] = False
    # 列表空状态
    state = child(d, root, "V8列表状态")
    set_label(d, state, fs=20, color=col(210, 178, 130), line_h=26)
    set_widget(d, state, top=640)
    # 围观
    watch = child(d, root, "围观底板")
    set_sprite(d, watch, sf("record_watch_v10"), 552, 198)
    set_pos(d, watch, -73.588, -420)
    set_widget(d, watch, bottom=208, ow=552, oh=198)
    hider = child(d, root, "title2")
    d[hider]["_active"] = False
    wlist = child(d, root, "围观列表")
    set_pos(d, wlist, -73.588, -400)
    set_size(d, wlist, 500, 122)
    set_widget(d, wlist, bottom=214, ow=500, oh=122)
    # 围观盒右上角动态人数标签（由 onGameWatcherListInfo 写入，不写死数字）
    try:
        cnt = child(d, watch, "V8观战人数")
    except RuntimeError:
        import copy
        cnt = len(d)
        cn = copy.deepcopy(d[state])
        cn["_name"] = "V8观战人数"
        cn["_parent"] = {"__id__": watch}
        cn["_children"] = []
        cn["_active"] = True
        cn["_opacity"] = 255
        cn["_contentSize"] = {"__type__": "cc.Size", "width": 112, "height": 22}
        cn["_anchorPoint"] = {"__type__": "cc.Vec2", "x": 0.5, "y": 0.5}
        cn["_trs"]["array"] = [196, 66, 0, 0, 0, 0, 1, 1, 1, 1]
        cn["_components"] = []
        cn["_prefab"] = None
        cn["_id"] = uuid.uuid5(NS, "rec:watchcnt:node").hex[:22]
        d.append(cn)
        d[watch].setdefault("_children", []).append({"__id__": cnt})
        lb_src = comp(d, state, "cc.Label")
        lbn = copy.deepcopy(lb_src)
        lbn["node"] = {"__id__": cnt}
        lbn["_id"] = uuid.uuid5(NS, "rec:watchcnt:label").hex[:22]
        lbn["_string"] = ""
        lbn["_fontSize"] = 14
        lbn["_lineHeight"] = 20
        lbn["_horizontalAlign"] = 2
        lbn["_verticalAlign"] = 1
        lbn["_color"] = col(222, 184, 126, 210)
        d.append(lbn)
        d[cnt]["_components"].append({"__id__": len(d) - 1})
    # 去掉旧的嵌套观战模板，统一走 Prefabs/观战对象
    wv = child(d, wlist, "view")
    wcontent = child(d, wv, "content")
    d[wcontent]["_children"] = []
    for c in d[wlist].get("_children", []) or []:
        if d[c["__id__"]].get("_name") == "观战对象":
            d[c["__id__"]]["_active"] = False
    # 搓牌
    cuoz = child(d, root, "搓牌字")
    set_sprite(d, cuoz, sf("record_cuo_title_v10"), 80, 54)
    set_pos(d, cuoz, -294, -150)
    set_widget(d, cuoz, bottom=132, ow=80, oh=54)
    cuol = child(d, root, "搓牌线")
    set_sprite(d, cuol, sf("record_cuo_line_v10"), 180, 16)
    set_pos(d, cuol, -140, -150)
    set_widget(d, cuol, bottom=153, ow=180, oh=16)
    sw = child(d, root, "搓牌开关")
    set_pos(d, sw, 16, -190)
    set_size(d, sw, 100, 50)
    set_widget(d, sw, bottom=130, ow=100, oh=50)
    bgsp = child(d, sw, "Background")
    set_sprite(d, bgsp, sf("record_toggle_track_v10"), 96, 48)
    set_pos(d, bgsp, 0, 0)
    d[bgsp]["_trs"]["array"][7] = 1  # scaleX = 1
    d[bgsp]["_trs"]["array"][8] = 1
    hide(d, child(d, sw, "checkmark"))
    knob = child(d, sw, "滑块")
    set_sprite(d, knob, sf("record_toggle_knob_v10"), 40, 40)
    set_pos(d, knob, -24, 0)
    st = child(d, sw, "V8状态")
    set_pos(d, st, 118, 10)
    set_label(d, st, fs=19, color=col(234, 211, 168), line_h=24, width=110, height=28)
    pr = child(d, sw, "V8价格")
    set_pos(d, pr, 118, -14)
    set_label(d, pr, fs=14, color=col(210, 170, 110), line_h=20, width=110, height=22)
    # 全部 Widget 改为 ALWAYS：/自适配手机不同高度与横竖屏变化时底部组件保持贴底、列表保持上下拉伸。
    def _set_widget_always(idx):
        for c in d[idx].get("_components", []) or []:
            co = d[c["__id__"]]
            if co.get("__type__") == "cc.Widget":
                co["_alignMode"] = 2
        for c in d[idx].get("_children", []) or []:
            _set_widget_always(c["__id__"])
    _set_widget_always(root)
    # 关闭按钮
    close = child(d, root, "关闭上层")
    set_sprite(d, close, sf("record_close_v10"), 50, 50)
    set_pos(d, close, 173.4, 580)
    set_widget(d, close, top=70, ow=50, oh=50)
    save(path_, d)
    print("patched", path_)


def patch_row(path_):
    d = load(path_)
    root = find_node(d, "带入记录")
    set_size(d, root, 552, 60)
    base = child(d, root, "底")
    set_sprite(d, base, sf("record_row_live_v10"), 552, 60)
    d[base]["_active"] = True
    selfbg = child(d, root, "V8本人底")
    set_sprite(d, selfbg, sf("record_row_live_v10"), 552, 60)
    sold = child(d, root, "V8结算底")
    set_sprite(d, sold, sf("record_row_sold_v10"), 552, 60)
    # 头像
    head = child(d, root, "head")
    set_pos(d, head, -241, 0); set_size(d, head, 46, 46)
    img = child(d, head, "img")
    set_pos(d, img, 0, 0); set_size(d, img, 46, 46)
    ring = child(d, root, "ring")
    set_sprite(d, ring, sf("record_avatar_ring_v10"), 50, 50)
    set_pos(d, ring, -241, 0)
    # 四列文字
    name = child(d, root, "name")
    set_pos(d, name, -130, 0)
    set_label(d, name, fs=21, color=col(246, 231, 204), line_h=26, width=160, height=34)
    inn = child(d, root, "in")
    set_pos(d, inn, 2, 0)
    set_label(d, inn, fs=21, color=col(240, 218, 180), line_h=26, width=110, height=34)
    score = child(d, root, "score")
    set_pos(d, score, 102, 0)
    set_label(d, score, fs=22, color=col(240, 218, 180), line_h=26, width=120, height=34)
    cd = child(d, root, "countdown")
    set_pos(d, cd, 208, 0)
    set_label(d, cd, fs=21, color=col(245, 227, 194), line_h=26, width=96, height=34)
    sep = child(d, root, "V8分隔")
    sep_sp = comp(d, sep, "cc.Sprite")
    if sep_sp is None:
        import copy
        sep_sp = copy.deepcopy(comp(d, base, "cc.Sprite"))
        sep_sp["node"] = {"__id__": sep}
        sep_sp.pop("_node", None)
        sep_sp["_id"] = uuid.uuid5(NS, "rec:sep:comp").hex[:22]
        d.append(sep_sp)
        d[sep].setdefault("_components", []).append({"__id__": len(d) - 1})
    else:
        sep_sp["node"] = {"__id__": sep}
        sep_sp.pop("_node", None)
        sep_sp["_id"] = uuid.uuid5(NS, "rec:sep:comp").hex[:22]
    set_sprite(d, sep, sf("record_divide_line_v10"), 538, 40)
    d[sep]["_opacity"] = 255
    set_pos(d, sep, 0, 0)
    d[sep]["_active"] = False
    off = child(d, root, "V8离桌")
    set_pos(d, off, -130, -21)
    set_label(d, off, fs=12, color=col(190, 164, 130), line_h=16, width=160, height=18)
    hide(d, child(d, root, "V8本人"))
    save(path_, d)
    print("patched", path_)


def patch_watch_item(path_):
    d = load(path_)
    root = find_node(d, "观战对象")
    set_size(d, root, 150, 64)
    head = child(d, root, "head")
    set_pos(d, head, -44, 0); set_size(d, head, 56, 56)
    img = child(d, head, "img")
    set_pos(d, img, 0, 0); set_size(d, img, 56, 56)
    ring = child(d, root, "V8头像框")
    set_sprite(d, ring, sf("record_avatar_ring_v10"), 60, 60)
    set_pos(d, ring, -44, 0)
    name = child(d, root, "name")
    set_pos(d, name, 34, 0)
    set_label(d, name, fs=19, color=col(244, 228, 200), line_h=24, width=100, height=30)
    save(path_, d)
    print("patched", path_)


if __name__ == "__main__":
    bak = "/tmp/record_v10_pre.bak"
    os.makedirs(bak, exist_ok=True)
    targets = [
        os.path.join(ROOT, "assets/resources/UI/panelGameView.prefab"),
        os.path.join(ROOT, "assets/Scenes/drh8.fire"),
        os.path.join(ROOT, "assets/resources/Prefabs/带入记录.prefab"),
        os.path.join(ROOT, "assets/resources/Prefabs/观战对象.prefab"),
    ]
    for t in targets:
        b = os.path.join(bak, os.path.basename(t))
        if not os.path.exists(b):
            shutil.copyfile(t, b)
    patch_game(targets[0])
    patch_game(targets[1])
    patch_row(targets[2])
    patch_watch_item(targets[3])