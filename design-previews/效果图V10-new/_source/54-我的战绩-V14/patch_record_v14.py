# -*- coding: utf-8 -*-
"""把 panelRecordList.prefab + 战绩对象.prefab 按 V14 效果图重排（保留脚本节点契约）。"""
import os, json, copy, hashlib, base64

ROOT = "/Volumes/SSD/qing"
SRC = os.path.join(ROOT, "design-previews/效果图V10-new/_source/54-我的战绩-V14")
PANEL = os.path.join(ROOT, "assets/resources/UI/panelRecordList.prefab")
ROW = os.path.join(ROOT, "assets/resources/Prefabs/战绩对象.prefab")
IDS = json.load(open(os.path.join(SRC, "record_ids_v14.json"), encoding="utf-8"))["ids"]

PN = 0  # 当前文件 namespace


def load(path):
    d = json.load(open(path, encoding="utf-8"))
    root = next(i for i, o in enumerate(d) if o.get("__type__") == "cc.Node" and i > 0 and (d[i].get("_parent") is None or d[i].get("_parent").get("__id__") == i))
    return d, root


class Doc:
    def __init__(self, path, root_name):
        self.path = path
        self.d = json.load(open(path, encoding="utf-8"))
        self.root = next(i for i, o in enumerate(self.d) if o.get("__type__") == "cc.Node" and o.get("_name") == root_name)
        self.root_uuid = None
        meta = json.load(open(path + ".meta", encoding="utf-8"))
        self.root_uuid = meta["uuid"]
        self.seq = 0

    def ref(self, i): return {"__id__": i}
    def nm(self, i): return self.d[i].get("_name", "")

    def find(self, path, start=None):
        cur = self.root if start is None else start
        for part in [p for p in path.split("/") if p]:
            nxt = None
            for c in self.d[cur].get("_children", []) or []:
                if self.nm(c["__id__"]) == part:
                    nxt = c["__id__"]; break
            if nxt is None: raise KeyError("missing %s under %s (at %s)" % (path, self.nm(cur), part))
            cur = nxt
        return cur
    def N(self, path): return self.find(path)

    def comps(self, i, t):
        return [self.d[c["__id__"]] for c in self.d[i].get("_components", []) or [] if self.d[c["__id__"]].get("__type__") == t]
    def comp(self, i, t):
        cs = self.comps(i, t); return cs[0] if cs else None
    def add_comp(self, i, co):
        ci = len(self.d); self.d.append(co); self.d[i].setdefault("_components", []).append(self.ref(ci)); return ci

    def set_size(self, i, w, h):
        self.d[i]["_contentSize"] = {"__type__": "cc.Size", "width": w, "height": h}
    def set_pos(self, i, x, y):
        a = self.d[i]["_trs"]["array"]; a[0] = x; a[1] = y
    def set_anchor(self, i, x, y):
        self.d[i]["_anchorPoint"] = {"__type__": "cc.Vec2", "x": x, "y": y}
    def set_active(self, i, v): self.d[i]["_active"] = v
    def set_color(self, i, r, g, b, a=255):
        self.d[i]["_color"] = {"__type__": "cc.Color", "r": r, "g": g, "b": b, "a": a}
        for co in self.comps(i, "cc.Label"):
            co["_color"] = {"__type__": "cc.Color", "r": r, "g": g, "b": b, "a": a}

    def set_sprite(self, i, asset, sliced=False):
        sps = self.comps(i, "cc.Sprite")
        if not sps: raise RuntimeError("no Sprite comp on %s" % self.nm(i))
        for s in sps:
            s["_enabled"] = True
            s["_spriteFrame"] = {"__uuid__": IDS[asset]["sf"]}
            s["_type"] = 1 if sliced else 0
            s["_sizeMode"] = 0
            s["_isTrimmedMode"] = False
            s["_color"] = {"__type__": "cc.Color", "r": 255, "g": 255, "b": 255, "a": 255}

    def set_label(self, i, font=None, line=None, color=None, text=None, ha=None, wrap=False, enabled=True):
        for l in self.comps(i, "cc.Label"):
            l["_enabled"] = enabled
            if font is not None: l["_fontSize"] = font
            if line is not None: l["_lineHeight"] = line
            elif font is not None: l["_lineHeight"] = int(round(font * 1.18))
            if text is not None:
                l["_string"] = text; l["_N$string"] = text
            if ha is not None: l["_N$horizontalAlign"] = ha
            l["_enableWrapText"] = wrap
            l["_N$verticalAlign"] = 1
        if color is not None: self.set_color(i, *color)
    def ensure_outline(self, i):
        cs = self.comps(i, "cc.LabelOutline")
        if cs: return cs[0]
        tmpl = copy.deepcopy(self.comp(self.N("分页/页码"), "cc.LabelOutline"))
        tmpl["node"] = self.ref(i); tmpl["_enabled"] = True; tmpl["_width"] = 1.0
        self.add_comp(i, tmpl); return tmpl

    def set_outline(self, i, width=1.0, color=(30, 10, 8), enabled=True):
        if enabled: self.ensure_outline(i)
        for o in self.comps(i, "cc.LabelOutline"):
            o["_enabled"] = enabled; o["_width"] = width
            o["_color"] = {"__type__": "cc.Color", "r": color[0], "g": color[1], "b": color[2], "a": 255}

    def set_widget(self, i, flags, left=None, right=None, top=None, bottom=None, hc=None, vc=None):
        w = self.comp(i, "cc.Widget")
        if not w:
            w = {"__type__": "cc.Widget", "_name": "", "_objFlags": 0, "_enabled": True, "node": self.ref(i),
                 "_target": None, "alignMode": 1, "_alignFlags": flags, "_left": 0, "_right": 0, "_top": 0, "_bottom": 0,
                 "_verticalCenter": 0, "_horizontalCenter": 0, "_isAbsLeft": True, "_isAbsRight": True, "_isAbsTop": True,
                 "_isAbsBottom": True, "_isAbsHorizontalCenter": True, "_isAbsVerticalCenter": True,
                 "_originalWidth": 0, "_originalHeight": 0, "_id": ""}
            self.add_comp(i, w)
        w["_enabled"] = True; w["_alignFlags"] = flags
        for k, v in (("_left", left), ("_right", right), ("_top", top), ("_bottom", bottom),
                     ("_horizontalCenter", hc), ("_verticalCenter", vc)):
            if v is not None: w[k] = v
        for k in ("_isAbsLeft", "_isAbsRight", "_isAbsTop", "_isAbsBottom"):
            if k not in w: w[k] = True

    def new_fileid(self, tag):
        self.seq += 1
        raw = hashlib.md5(("%s/%s/%d" % (self.root_uuid, tag, self.seq)).encode("utf-8")).digest()
        return base64.b64encode(raw).decode("ascii").rstrip("=")

    def clone_node(self, src_idx, parent_idx, name):
        src = self.d[src_idx]
        n = copy.deepcopy(src)
        n["_name"] = name; n["_parent"] = self.ref(parent_idx); n["_children"] = []; n["_components"] = []
        ni = len(self.d); self.d.append(n)
        pfo = copy.deepcopy(self.d[src["_prefab"]["__id__"]]) if src.get("_prefab") else {}
        pfo["root"] = self.ref(self.root)
        pfo["asset"] = {"__uuid__": self.root_uuid} if pfo.get("asset", {}).get("__uuid__") else {"__id__": 0}
        pfo["fileId"] = self.new_fileid(name)
        pfi = len(self.d); self.d.append(pfo); n["_prefab"] = self.ref(pfi)
        for c in src.get("_components", []) or []:
            co = copy.deepcopy(self.d[c["__id__"]]); co["node"] = self.ref(ni)
            ci = len(self.d); self.d.append(co); n["_components"].append(self.ref(ci))
        self.d[parent_idx].setdefault("_children", []).append(self.ref(ni))
        return ni

    def save(self):
        json.dump(self.d, open(self.path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        print("saved", self.path, "objects", len(self.d))


# ================================================================ panelRecordList.prefab
q = Doc(PANEL, "panelRecordList")
d = q.d
root = q.root

# 根 / 背景
q.set_size(root, 750, 1334)
q.set_widget(root, 45, left=0, right=0, top=0, bottom=0)
bg = q.N("bg")
q.set_sprite(bg, "bg_record_v14", sliced=False)
q.set_size(bg, 750, 1624); q.set_pos(bg, 0, 0)
q.set_widget(bg, 45, left=0, right=0, top=0, bottom=0)

# 顶栏（烘焙标题 + 返回圆钮；关闭为热区按钮）
title = q.N("title")
q.set_active(title, True)
q.set_sprite(title, "topbar_record_v14", sliced=False)
q.set_size(title, 750, 114); q.set_pos(title, 0, 755)
q.set_widget(title, 41, left=0, right=0, top=0)
q.set_active(q.N("title/客服"), False)
q.set_active(q.N("title/我的战绩"), False)
close = q.N("title/关闭")
q.set_size(close, 92, 92); q.set_pos(close, -326, 0)
q.set_widget(close, 17, hc=-326, top=11)
q.set_active(q.N("title/关闭/关闭"), False)

# 主卡片底板（复用 V8战绩列表底框）
panel = q.N("V8战绩列表底框")
q.set_active(panel, True)
q.set_sprite(panel, "panel_record_v14", sliced=True)
q.set_size(panel, 724, 1440); q.set_pos(panel, 0, -20)
q.set_widget(panel, 45, left=13, right=13, top=112, bottom=72)

# 底部霓虹弧线（复用 V8战绩中下背景 节点壳）
sweep = q.N("V8战绩中下背景")
q.set_active(sweep, True)
q.set_sprite(sweep, "sweep_record_v14", sliced=False)
q.set_size(sweep, 330, 200); q.set_pos(sweep, 196, -644)
q.set_widget(sweep, 36, right=14, bottom=68)

# 顶部插画（复用 横幅）
hero = q.N("横幅")
q.set_active(hero, True)
q.set_sprite(hero, "hero_record_v14", sliced=False)
q.set_size(hero, 702, 236); q.set_pos(hero, 0, 570)
q.set_widget(hero, 41, left=24, right=24, top=124)
q.set_active(q.N("横幅/客服"), False)
q.set_active(q.N("横幅/关闭"), False)
q.set_active(q.N("横幅/我的战绩"), False)

# 统计框
stats = q.N("统计")
q.set_sprite(stats, "stats_record_v14", sliced=False)
q.set_size(stats, 654, 102); q.set_pos(stats, 0, 392)
q.set_widget(stats, 41, left=48, right=48, top=369)
q.set_active(q.N("统计/局数手数"), False)
v_tot = q.N("统计/总局数")
q.set_anchor(v_tot, 0.5, 0.5); q.set_size(v_tot, 260, 46); q.set_pos(v_tot, -154.5, -12)
q.set_label(v_tot, font=39, line=45, color=(255, 214, 132), ha=1)
q.set_outline(v_tot, 1.0, (255, 214, 132))
v_hands = q.N("统计/总手数")
q.set_anchor(v_hands, 0.5, 0.5); q.set_size(v_hands, 260, 46); q.set_pos(v_hands, 168, -12)
q.set_label(v_hands, font=39, line=45, color=(255, 214, 132), ha=1)
q.set_outline(v_hands, 1.0, (255, 214, 132))
for nm_title, tx in (("标题总局数", -154.5), ("标题总手数", 168)):
    t = q.clone_node(v_tot, stats, nm_title)
    q.set_anchor(t, 0.5, 0.5); q.set_size(t, 260, 30); q.set_pos(t, tx, 23)
    q.set_label(t, font=23, line=28, color=(244, 238, 228), text=nm_title[2:], ha=1)
    q.set_outline(t, 0.9, (244, 238, 228))

# 日期页签 条件：三个 Toggle 名必须保持 0 / -1 / -2
cond = q.N("条件")
q.set_size(cond, 750, 76); q.set_pos(cond, 0, 287.5)
q.set_widget(cond, 41, left=0, right=0, top=486.5)
q.set_active(q.N("条件/V8昨日文字"), False)
tabs = (("-2", "前日", 237, False), ("-1", "昨日", 4, True), ("0", "今日", -230, False))
for tname, label_text, tx, checked in tabs:
    tg = q.N("条件/" + tname)
    q.set_size(tg, 216, 76); q.set_pos(tg, tx, 0)
    tog = q.comp(tg, "cc.Toggle")
    tog["_N$isChecked"] = checked
    bgc = q.find("Background", tg); ckc = q.find("checkmark", tg)
    q.set_size(bgc, 220, 78); q.set_pos(bgc, 0, 0)
    q.set_sprite(bgc, "tab_off_record_v14", sliced=False)
    q.set_size(ckc, 220, 78); q.set_pos(ckc, 0, 0)
    q.set_sprite(ckc, "tab_on_record_v14", sliced=False)
    q.set_active(ckc, checked)
    # 旧 V8 日期文字保持隐藏
    for c in q.d[ckc].get("_children", []) or []:
        if q.nm(c["__id__"]) == "V8日期文字": q.set_active(c["__id__"], False)
    lab = q.clone_node(v_tot, tg, "文字")
    q.set_anchor(lab, 0.5, 0.5); q.set_size(lab, 216, 76); q.set_pos(lab, 0, 0)
    q.set_label(lab, font=31, line=38, color=(58, 34, 12) if checked else (255, 244, 224), text=label_text, ha=1)
    q.set_outline(lab, enabled=False)

# 表头
head = q.N("标题")
q.set_active(head, True)
q.set_sprite(head, "table_head_record_v14", sliced=False)
q.set_size(head, 708, 74); q.set_pos(head, 0, 185)
q.set_widget(head, 41, left=21, right=21, top=590)
for c in q.d[head].get("_children", []) or []:
    q.set_active(c["__id__"], False)

# 列表
sv = q.N("战绩列表")
q.set_size(sv, 708, 782); q.set_pos(sv, 0, -133)
q.set_widget(sv, 45, left=21, right=21, top=664, bottom=178)
for sp in q.comps(sv, "cc.Sprite"): sp["_enabled"] = False
view = q.find("view", sv)
q.set_widget(view, 45, left=0, right=0, top=0, bottom=0)
content = q.find("view/content", sv)
q.set_anchor(content, 0.5, 1); q.set_size(content, 708, 782); q.set_pos(content, 0, 391)
q.set_widget(content, 41, left=0, right=0, top=0)
lay = q.comp(content, "cc.Layout")
lay["_enabled"] = True
lay["_N$layoutType"] = 2
lay["_resize"] = 1
lay["_N$paddingTop"] = 12; lay["_N$paddingBottom"] = 20
lay["_N$paddingLeft"] = 0; lay["_N$paddingRight"] = 0
lay["_N$spacingX"] = 0; lay["_N$spacingY"] = 14
lay["_N$verticalDirection"] = 1
sve = q.d[95]  # ScrollViewEx
sve["_enabled"] = True; sve["horizontal"] = False; sve["vertical"] = True

# 分页
pager = q.N("分页")
q.set_size(pager, 708, 68); q.set_pos(pager, 0, -678)
q.set_widget(pager, 20, bottom=100, hc=0)
for nm_btn, asset, px in (("首页", "page_first_record_v14", -266), ("上一页", "page_prev_record_v14", -154),
                          ("下一页", "page_next_record_v14", 154), ("尾页", "page_last_record_v14", 265)):
    b = q.N("分页/" + nm_btn)
    q.set_size(b, 84, 60); q.set_pos(b, px, 0)
    q.set_sprite(b, asset, sliced=False)
    for c in q.d[b].get("_children", []) or []: q.set_active(c["__id__"], False)
pb = q.N("分页/V8页码底框")
q.set_active(pb, True)
q.set_sprite(pb, "page_pill_record_v14", sliced=False)
q.set_size(pb, 184, 68); q.set_pos(pb, 0, 0)
pn = q.N("分页/页码")
q.set_size(pn, 184, 68); q.set_pos(pn, 0, 0)
q.set_label(pn, font=34, line=40, color=(58, 28, 8), ha=1)
q.set_outline(pn, 0.9, (58, 28, 8), True)

# 根子节点绘制顺序（后绘制在上）
order = ["bg", "V8战绩列表底框", "V8战绩中下背景", "横幅", "统计", "条件", "标题", "战绩列表", "V8保留提示", "分页", "title"]
by_name = {q.nm(c["__id__"]): c["__id__"] for c in d[root]["_children"]}
assert set(order) == set(by_name), (set(order) ^ set(by_name))
d[root]["_children"] = [q.ref(by_name[n]) for n in order]
q.save()

# ================================================================ 战绩对象.prefab
r = Doc(ROW, "战绩对象")
rd = r.d
rr = r.root
r.set_size(rr, 708, 84); r.set_pos(rr, 0, 0)
r.set_sprite(rr, "row_bg_record_v14", sliced=True)
# 标签
for name, px, fs, color in (("房间号", -165, 26, (246, 242, 236)), ("底皮", -10, 25, (246, 242, 236)), ("带入", 138.5, 26, (246, 242, 236))):
    n = r.N(name)
    r.set_anchor(n, 0.5, 0.5); r.set_size(n, 200, 48); r.set_pos(n, px, 0)
    r.set_label(n, font=fs, line=36, color=color, ha=1)
    r.set_outline(n, 0.9, (255, 250, 242), True)
score = r.N("输赢")
r.set_anchor(score, 0.5, 0.5); r.set_size(score, 170, 52); r.set_pos(score, 246, 0)
r.set_label(score, font=33, line=40, color=(245, 48, 52), ha=2)
r.set_outline(score, 0.9, (245, 48, 52), True)
# 播放圆钮（复用 V8查看回放 节点）
play = r.N("V8查看回放")
r.set_active(play, True)
r.set_sprite(play, "play_icon_record_v14", sliced=False)
r.set_size(play, 46, 46); r.set_pos(play, -315, 0)
# 回放文字（新建）
replay = r.clone_node(r.N("房间号"), rr, "回放")
r.set_anchor(replay, 0.5, 0.5); r.set_size(replay, 64, 32); r.set_pos(replay, -268, 0)
r.set_label(replay, font=17, line=22, color=(255, 211, 122), text="回放", ha=1)
r.set_outline(replay, 0.8, (255, 211, 122), True)
# 列分隔线（新建，clone 任意 sprite 节点后替换）
for k, lx in enumerate((-85, 47, 203), 1):
    ln = r.clone_node(play, rr, "分隔线%d" % k)
    r.set_size(ln, 3, 44); r.set_pos(ln, lx, 0)
    r.set_sprite(ln, "col_line_record_v14", sliced=False)
    w = r.comp(ln, "cc.Widget")
    if w: w["_enabled"] = False
r.save()
