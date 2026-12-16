# -*- coding: utf-8 -*-
"""按正式 panelGameSettings.prefab + V10 切图自绘校验预览（750x1624 / 750x1334）。"""
import os, json, glob, copy
from PIL import Image, ImageDraw, ImageFont

ROOT = "/Volumes/SSD/qing"
FONT = os.path.join(ROOT, "assets/font/PingFF.ttf")
PREFAB_PATH = os.path.join(ROOT, "assets/resources/UI/panelGameSettings.prefab")
BASE = json.load(open(PREFAB_PATH, encoding="utf-8"))

SF = {}  # sf uuid -> (png, meta_sub)
for mp in glob.glob(os.path.join(ROOT, "assets/V10/11-游戏设置/settings/*.png.meta")):
    meta = json.load(open(mp, encoding="utf-8"))
    for sub in meta.get("subMetas", {}).values():
        SF[sub["uuid"]] = (mp[:-5], sub)
SF2 = json.load(open(os.path.join(ROOT, "design-previews/效果图V10-new/_source/11-游戏设置/settings_ids.json"), encoding="utf-8"))["ids"]
for name, info in SF2.items():
    p = os.path.join(ROOT, "assets/V10/11-游戏设置/settings", name + ".png")
    meta = json.load(open(p + ".meta", encoding="utf-8"))
    sub = list(meta["subMetas"].values())[0]
    SF[info["sf"]] = (p, sub)

_img_cache = {}
def load_img(path):
    if path not in _img_cache:
        _img_cache[path] = Image.open(path).convert("RGBA")
    return _img_cache[path]

def draw_9slice(dst, img, meta, x0, y0, w, h):
    w = max(1, int(round(w))); h = max(1, int(round(h)))
    x0 = int(round(x0)); y0 = int(round(y0))
    bt = meta.get("borderTop", 0); bb = meta.get("borderBottom", 0)
    bl = meta.get("borderLeft", 0); br = meta.get("borderRight", 0)
    if not (bt or bb or bl or br):
        dst.alpha_composite(img.resize((w, h), Image.LANCZOS), (max(0, x0), max(0, y0)))
        return
    sw, sh = img.size
    xs = [0, bl, sw - br, sw]; ys = [0, bt, sh - bb, sh]
    dx = [x0, x0 + bl, x0 + w - br, x0 + w]; dy = [y0, y0 + bt, y0 + h - bb, y0 + h]
    # 目标边界若因尺寸小于边框导致负宽高，做夹紧
    for iy in range(3):
        for ix in range(3):
            sx0, sx1 = xs[ix], xs[ix + 1]; sy0, sy1 = ys[iy], ys[iy + 1]
            tx0, tx1 = dx[ix], dx[ix + 1]; ty0, ty1 = dy[iy], dy[iy + 1]
            if sx1 <= sx0 or sy1 <= sy0: continue
            tw = max(0, tx1 - tx0); th = max(0, ty1 - ty0)
            if tw <= 0 or th <= 0: continue
            piece = img.crop((sx0, sy0, sx1, sy1)).resize((int(tw), int(th)), Image.LANCZOS)
            dst.alpha_composite(piece, (int(tx0), int(ty0)))

def comp(d, idx, typ):
    for c in d[idx].get("_components", []) or []:
        o = d[c["__id__"]]
        if o.get("__type__") == typ:
            return o
    return None

def find(d, start, path):
    cur = start
    for part in [p for p in path.split("/") if p]:
        nxt = None
        for c in d[cur].get("_children", []) or []:
            if d[c["__id__"]].get("_name") == part:
                nxt = c["__id__"]; break
        if nxt is None: return None
        cur = nxt
    return cur

def find_all(d, idx, name, out):
    if d[idx].get("_name") == name: out.append(idx)
    for c in d[idx].get("_children", []) or []:
        find_all(d, c["__id__"], name, out)
    return out

def set_label(d, idx, txt):
    l = comp(d, idx, "cc.Label")
    if l: l["_string"] = txt; l["_N$string"] = txt

def set_sprite(d, idx, asset):
    sp = comp(d, idx, "cc.Sprite")
    if not sp: return
    sp["_spriteFrame"] = {"__uuid__": SF2[asset]["sf"]}

def node_rect(d, idx, parent_rect):
    """返回 (left, top, w, h)（以 750xH 画布左上为原点）"""
    n = d[idx]
    pl, pt, pw, ph = parent_rect
    sz = n["_contentSize"]; w = float(sz["width"]); h = float(sz["height"])
    tr = n["_trs"]["array"]; x = float(tr[0]); y = float(tr[1])
    ax = n.get("_anchorPoint", {}).get("x", 0.5); ay = n.get("_anchorPoint", {}).get("y", 0.5)
    # stored center coords relative parent center, screen top-left origin
    cx = pl + pw / 2 + x
    cy = pt + ph / 2 - y
    left = cx - w * ax; top = cy - h * ay
    wt = comp(d, idx, "cc.Widget")
    if wt and wt.get("_enabled", True):
        f = wt.get("_alignFlags", 0)
        def on(bit): return bool(f & bit)
        TOP, MID, BOT, LEFT, CENTER, RIGHT = 1, 2, 4, 8, 16, 32
        if on(TOP) and on(BOT):
            t = wt.get("_top", 0) or 0; b = wt.get("_bottom", 0) or 0
            top = pt + t; h = ph - t - b
        elif on(TOP):
            top = pt + (wt.get("_top", 0) or 0)
        elif on(BOT):
            bottom = wt.get("_bottom", 0) or 0
            top = pt + ph - bottom - h
        elif on(MID):
            top = pt + ph / 2 - (wt.get("_verticalCenter", 0) or 0) - h * ay
        if on(LEFT) and on(RIGHT):
            l = wt.get("_left", 0) or 0; r = wt.get("_right", 0) or 0
            left = pl + l; w = pw - l - r
        elif on(LEFT):
            left = pl + (wt.get("_left", 0) or 0)
        elif on(RIGHT):
            right = wt.get("_right", 0) or 0
            left = pl + pw - right - w
        elif on(CENTER):
            left = pl + pw / 2 + (wt.get("_horizontalCenter", 0) or 0) - w * ax
    return (left, top, w, h)


def render_node(d, idx, canvas, rect, inherited_alpha=1.0, content_override=None, skip_children=()):
    n = d[idx]
    if not n.get("_active", True): return
    alpha = inherited_alpha * (n.get("_opacity", 255) / 255.0)
    if content_override and idx in content_override:
        alpha *= content_override[idx]
    left, top, w, h = rect
    # ScrollView 的 view/content：content 顶对齐视口，宽高按视口宽度铺开
    if n.get("_name") == "view":
        sv = comp(d, idx, "cc.ScrollView")
        if sv:
            act_h = h
            # 用父节点（滚动）高度减去内容区：view 就是自身尺寸
            pass
    # sprite
    sp = comp(d, idx, "cc.Sprite")
    if sp and sp.get("_enabled", True) and sp.get("_spriteFrame"):
        u = sp["_spriteFrame"].get("__uuid__")
        if u in SF:
            path, meta = SF[u]
            img = load_img(path)
            layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
            if sp.get("_type") == 1:
                draw_9slice(layer, img, meta, left, top, w, h)
            else:
                tw, th = max(1, int(round(w))), max(1, int(round(h)))
                tmp = img.resize((tw, th), Image.LANCZOS)
                layer.alpha_composite(tmp, (int(round(left)), int(round(top))))
            # sprite color tint（Node 颜色叠加 Sprite 颜色）
            sc = sp.get("_color") or {"r": 255, "g": 255, "b": 255, "a": 255}
            nc = n.get("_color") or {"r": 255, "g": 255, "b": 255, "a": 255}
            tr = (sc.get("r", 255) * nc.get("r", 255)) / 255.0
            tg = (sc.get("g", 255) * nc.get("g", 255)) / 255.0
            tb = (sc.get("b", 255) * nc.get("b", 255)) / 255.0
            if abs(tr - 255) > 0.5 or abs(tg - 255) > 0.5 or abs(tb - 255) > 0.5:
                r, g, b, a = layer.split()
                r = r.point(lambda v: int(v * tr / 255))
                g = g.point(lambda v: int(v * tg / 255))
                b = b.point(lambda v: int(v * tb / 255))
                layer = Image.merge("RGBA", (r, g, b, a))
            if alpha < 0.999:
                a = layer.split()[3].point(lambda v: int(v * alpha))
                layer.putalpha(a)
            canvas.alpha_composite(layer)
    # label
    lb = comp(d, idx, "cc.Label")
    if lb and lb.get("_enabled", True):
        txt = lb.get("_string", lb.get("_N$string", ""))
        if txt is not None and str(txt) != "":
            nc = n.get("_color") or {"r": 255, "g": 255, "b": 255, "a": 255}
            col = (nc.get("r", 255), nc.get("g", 255), nc.get("b", 255), int(255 * alpha))
            size = lb.get("_fontSize", 24)
            font = ImageFont.truetype(FONT, int(round(size)))
            align = lb.get("_N$horizontalAlign", 1)
            if align == 0: tx, anch = left, "lm"
            elif align == 2: tx, anch = left + w, "rm"
            else: tx, anch = left + w / 2, "mm"
            ty = top + h / 2
            ol = comp(d, idx, "cc.LabelOutline")
            layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
            dr = ImageDraw.Draw(layer)
            if ol and ol.get("_enabled", True):
                oc = ol.get("_color", {})
                ow = max(1, int(round(ol.get("_width", 1))))
                dr.text((tx, ty), str(txt), font=font, fill=(oc.get("r", 30), oc.get("g", 10), oc.get("b", 12), col[3]),
                        anchor=anch, stroke_width=ow, stroke_fill=(oc.get("r", 30), oc.get("g", 10), oc.get("b", 12), col[3]))
            dr.text((tx, ty), str(txt), font=font, fill=col, anchor=anch)
            canvas.alpha_composite(layer)
    # children
    if idx in skip_children: return
    kids = [c["__id__"] for c in n.get("_children", []) or []]
    layout = comp(d, idx, "cc.Layout")
    if layout:
        # 纵向列表：从上到下排布
        lsz = layout.get("_layoutSize", {})
        cursor = 0.0
        sp_y = layout.get("_N$spacingY", 0) or 0
        for k in kids:
            kn = d[k]
            if not kn.get("_active", True): continue
            kh = float(kn["_contentSize"]["height"])
            # 临时设置节点 y 并处理 anchor top
            ay = kn.get("_anchorPoint", {"x": 0.5, "y": 0.5}).get("y", 0.5)
            # layout 排列以节点 top 为基准
            new_cy = top + cursor + kh * ay
            # 转回相对于父中心的 y（原始坐标体系）
            old_trs = kn["_trs"]["array"]
            oldx, oldy = old_trs[0], old_trs[1]
            saved = list(old_trs)
            # 我们在 rect 计算中直接用绝对坐标：给子节点写入相对 y 不现实，改走特殊 rect 覆写
            # 这里把子节点相对父中心的 y 设为对应值
            parent_cy = top + h / 2
            rel_y = parent_cy - (top + cursor + kh / 2)
            old_trs[1] = rel_y
            # 保持水平居中（原始 x 一般 0）
            render_node(d, k, canvas, node_rect(d, k, rect), alpha, content_override, skip_children)
            old_trs[0], old_trs[1] = oldx, oldy
            cursor += kh + sp_y
        return
    mask = comp(d, idx, "cc.Mask")
    if mask:
        layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        for k in kids:
            kn = d[k]
            kr = node_rect(d, k, rect)
            if kn.get("_name") == "content":
                kh = max(float(kn["_contentSize"]["height"]), h)
                kr = (left, top, w, kh)
            render_node(d, k, layer, kr, alpha, content_override, skip_children)
        crop = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        x0, y0 = max(0, int(round(left))), max(0, int(round(top)))
        x1, y1 = min(canvas.width, int(round(left + w))), min(canvas.height, int(round(top + h)))
        if x1 > x0 and y1 > y0:
            crop.paste(layer.crop((x0, y0, x1, y1)), (x0, y0))
        canvas.alpha_composite(crop)
        return
    for k in kids:
        render_node(d, k, canvas, node_rect(d, k, rect), alpha, content_override, skip_children)

def base_root():
    return 1

def render_scene(scene, H, out):
    d = copy.deepcopy(BASE)
    root = base_root()
    rect = (0, 0, 750, H)
    # 激活与数据
    pool = find(d, root, "卡片"); rules = find(d, root, "规则卡片")
    create = find(d, root, "创建规则弹窗"); popup = find(d, root, "弹窗")
    if scene == "rules":
        d[pool]["_active"] = False; d[rules]["_active"] = True; d[create]["_active"] = False; d[popup]["_active"] = False
        # 规则行示例
        row = find(d, rules, "滚动/view/content/规则行")
        d[row]["_active"] = True
        d[row]["_trs"]["array"][1] = -125
        set_label(d, find(d, row, "底皮"), "底皮 1/3")
        set_label(d, find(d, row, "类型"), "地九王")
        set_label(d, find(d, row, "准入"), "准入 50 · 8 人 · 30 分钟")
        set_label(d, find(d, row, "抽水/文字"), "抽水 5%")
        d[find(d, row, "暗抽")]["_active"] = False
        set_label(d, find(d, row, "房间"), "房间 7 个 · 满员/开局自动补房")
        set_label(d, find(d, rules, "汇总"), "已创建 1 条规则 · 7 个房间")
        d[find(d, rules, "空提示")]["_active"] = False
        d[find(d, root, "页签/页签_0/文字")]["_color"] = {"__type__":"cc.Color","r":54,"g":32,"b":10,"a":255}
        d[find(d, root, "页签/页签_1/文字")]["_color"] = {"__type__":"cc.Color","r":222,"g":192,"b":150,"a":255}
    elif scene == "create":
        d[pool]["_active"] = False; d[rules]["_active"] = True; d[create]["_active"] = False; d[popup]["_active"] = False
        row = find(d, rules, "滚动/view/content/规则行")
        d[row]["_active"] = True
        d[row]["_trs"]["array"][1] = -125
        set_label(d, find(d, rules, "汇总"), "已创建 1 条规则 · 7 个房间")
        d[find(d, rules, "空提示")]["_active"] = False
        d[create]["_active"] = True
        panel = find(d, create, "面板")
        # 暗抽关闭收紧（与脚本 applyDarkLayout 一致）
        top_names = ["标题", "副标题", "底皮标题", "底皮说明", "地九王行", "抽水标题", "抽水说明", "抽水右侧",
                     "抽水减", "抽水值", "抽水加", "抽水提示"] + ["底皮_%d" % i for i in range(5)] + ["抽水快捷_%d" % i for i in range(5)]
        bottom_names = ["同步带入钻石行", "自动信息", "创建提示", "房费提示", "创建规则取消", "创建规则确认"]
        for n in top_names:
            idx = find(d, panel, n)
            if idx is not None: d[idx]["_trs"]["array"][1] -= 76
        for n in bottom_names:
            idx = find(d, panel, n)
            if idx is not None: d[idx]["_trs"]["array"][1] += 96
        # 暗抽隐藏
        for i in range(5):
            idx = find(d, panel, "暗抽快捷_%d" % i); d[idx]["_active"] = False
        for n in ["暗抽标题", "暗抽说明", "暗抽右侧", "暗抽减", "暗抽值", "暗抽加", "暗抽提示"]:
            idx = find(d, panel, n)
            if idx is not None: d[idx]["_active"] = False
        # 抽水快捷 5% 选中
        for i in range(5):
            c = find(d, panel, "抽水快捷_%d" % i)
            on = (i == 3)
            set_sprite(d, c, "tab_on" if on else "chip_off")
            lab = find(d, c, "文字")
            d[lab]["_color"] = {"__type__":"cc.Color","r":60 if on else 255,"g":36 if on else 242,"b":12 if on else 224,"a":255}
        # 同步带入钻石关
        sw = find(d, panel, "同步带入钻石行/同步带入钻石开关")
        d[find(d, sw, "开")]["_active"] = False; d[find(d, sw, "关")]["_active"] = True
        set_label(d, find(d, panel, "抽水值/数值"), "5%")
        set_label(d, find(d, panel, "自动信息/准入值"), "50 分")
        set_label(d, find(d, panel, "房费提示"), "房费未开启：开房不扣钻石")
        set_label(d, find(d, panel, "创建提示"), "")
    elif scene == "pool":
        d[pool]["_active"] = True; d[rules]["_active"] = False; d[create]["_active"] = False; d[popup]["_active"] = False
        # 示例：奖池总开关关；牌型全开
        sw = find(d, pool, "池总开关行/池总开关")
        d[find(d, sw, "开")]["_active"] = False; d[find(d, sw, "关")]["_active"] = True
        set_label(d, find(d, pool, "卡片说明"), "各牌型比例与底皮奖池数量 · 俱乐部 487987")
        set_label(d, find(d, pool, "合计"), "奖池 club-487987 · 池未开启：不进池、不派奖，奖池配置不可修改")
        for i in range(5):
            sw = find(d, pool, "滚动/view/content/行_%d/开关_%d" % (i, i))
            d[find(d, sw, "开")]["_active"] = True; d[find(d, sw, "关")]["_active"] = False
        # 前四行底皮可见，20/40 等由滚动裁切
        set_sprite(d, find(d, root, "页签/页签_0"), "tab_off")
        set_sprite(d, find(d, root, "页签/页签_1"), "tab_on")
        d[find(d, root, "页签/页签_0/文字")]["_color"] = {"__type__":"cc.Color","r":222,"g":192,"b":150,"a":255}
        d[find(d, root, "页签/页签_1/文字")]["_color"] = {"__type__":"cc.Color","r":54,"g":32,"b":10,"a":255}
    canvas = Image.new("RGBA", (750, H), (0, 0, 0, 0))
    render_node(d, root, canvas, rect)
    canvas.convert("RGB").save(out)
    print("saved", out)

if __name__ == "__main__":
    for H in (1624, 1334):
        for sc in ("rules", "create", "pool"):
            render_scene(sc, H, "/tmp/settings_v10/prefab_%s_%d.png" % (sc, H))
