# -*- coding: utf-8 -*-
"""V10 安全卫士 / 实时战绩 / 游戏内消息 实机落地预览（PIL 模拟 Cocos 2.4 渲染）。"""
import os, json, copy, glob
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = '/Volumes/SSD/qing'
OUT = os.path.join(ROOT, 'design-previews/效果图V10-new/_source/preview_tmp')
os.makedirs(OUT, exist_ok=True)

FONT_PATH = os.path.join(ROOT, 'assets/font/PingFF.ttf')
FONT_BOLD = FONT_PATH

SF2PNG = {}
for meta in glob.glob(os.path.join(ROOT, 'assets/**/*.meta'), recursive=True):
    try:
        j = json.load(open(meta, encoding='utf-8'))
    except Exception:
        continue
    png = meta[:-5]
    if not os.path.exists(png):
        continue
    for k, sm in (j.get('subMetas') or {}).items():
        if sm.get('importer') != 'sprite-frame':
            continue
        u = sm.get('uuid', '')
        if u:
            SF2PNG[u] = png

_font_cache = {}
def get_font(size, bold=False):
    key = (int(round(size)), bold)
    if key not in _font_cache:
        path = FONT_BOLD if bold else FONT_PATH
        try:
            _font_cache[key] = ImageFont.truetype(path, key[0])
        except Exception:
            _font_cache[key] = ImageFont.truetype(FONT_PATH, key[0])
    return _font_cache[key]

def load_rgba(path):
    return Image.open(path).convert('RGBA')

class Renderer:
    def __init__(self, data, canvas, root_idx, ox, oy, skip=None, label_override=None, label_color=None, label_size=None,
                 backdrop=None, root_active=True, backdrop_xy=None):
        self.d = data
        self.cv = canvas
        self.root = root_idx
        self.ox, self.oy = ox, oy
        self.skip = set(skip or [])
        self.label_override = label_override or {}
        self.label_color = label_color or {}
        self.label_size = label_size or {}
        self.backdrop = backdrop  # PIL RGBA image drawn between root bg and children? not used
        self.root_active = root_active

    def comp_components(self, idx, typ):
        out = []
        for c in self.d[idx].get('_components', []):
            co = self.d[c['__id__']]
            if co.get('__type__') == typ:
                out.append(co)
        return out

    def draw_sprite(self, idx, cx, cy):
        comps = self.comp_components(idx, 'cc.Sprite')
        if not comps:
            return
        sp = comps[0]
        if sp.get('_enabled') is False:
            return
        sf = sp.get('_spriteFrame') or {}
        png = SF2PNG.get(sf.get('__uuid__', ''))
        if not png:
            return
        n = self.d[idx]
        w = n['_contentSize']['width']; h = n['_contentSize']['height']
        if w <= 0 or h <= 0:
            return
        img = load_rgba(png)
        # 九宫格拉伸近似：直接缩放
        img = img.resize((max(1, int(round(w))), max(1, int(round(h)))), Image.LANCZOS)
        op = sp.get('_opacity', 255)
        nop = n.get('_opacity', 255)
        if nop is not None and nop < 255:
            op = int((op if op is not None else 255) * nop / 255)
        if op is not None and op < 255:
            a = img.getchannel('A').point(lambda v: int(v * op / 255))
            img.putalpha(a)
        ax = n.get('_anchorPoint', {}).get('x', 0.5); ay = n.get('_anchorPoint', {}).get('y', 0.5)
        # 颜色 tint（仅白色/深色遮罩）
        col = sp.get('_color') or {}
        if isinstance(col, dict) and col:
            r, g, b, a = col.get('r', 255), col.get('g', 255), col.get('b', 255), col.get('a', 255)
            if (r, g, b) != (255, 255, 255):
                px = img.load()
                # 仅当不是遮罩色时跳过（遮罩节点由外部处理）
        left = int(round(self.ox + cx - ax * w))
        top = int(round(self.oy - cy - (1 - ay) * h))
        self.cv.alpha_composite(img, (left, top)) if left >= 0 and top >= 0 else self.cv.paste(img, (left, top), img)

    def draw_label(self, idx, cx, cy):
        comps = self.comp_components(idx, 'cc.Label')
        if not comps:
            return
        lb = comps[0]
        n = self.d[idx]
        key = (n.get('_name', ''), idx)
        s = self.label_override.get(idx, lb.get('_string', '') or '')
        if s is None or s == '':
            return
        fs = self.label_size.get(idx, lb.get('_fontSize', 20))
        col = self.label_color.get(idx)
        if col is None:
            c = n.get('_color') or {'r': 255, 'g': 255, 'b': 255, 'a': 255}
            col = (c.get('r', 255), c.get('g', 255), c.get('b', 255), c.get('a', 255))
        elif len(col) == 3:
            col = tuple(col) + (255,)
        font = get_font(fs)
        # 行高
        lh = lb.get('_lineHeight', fs + 4)
        lines = s.split('\n')
        overflow = lb.get('_N$overflow', lb.get('_overflow', 0))
        w = n['_contentSize']['width']; h = n['_contentSize']['height']
        ax = n.get('_anchorPoint', {}).get('x', 0.5); ay = n.get('_anchorPoint', {}).get('y', 0.5)
        align = lb.get('_N$horizontalAlign', lb.get('_horizontalAlign', 1))
        tmp = Image.new('RGBA', (8, 8))
        dr = ImageDraw.Draw(tmp)
        # 字体宽度
        def tw(t):
            bb = dr.textbbox((0, 0), t, font=font)
            return bb[2] - bb[0]
        if overflow == 0:
            # NONE 自适应宽度：框宽=文字宽，按锚点定位
            maxw = max(tw(t) for t in lines)
            left = self.ox + cx - ax * maxw
        elif overflow == 2:
            # SHRINK
            maxw = max(tw(t) for t in lines)
            if maxw > w and maxw > 0:
                fs2 = max(8, fs * w / maxw)
                font = get_font(fs2)
                maxw = max(tw(t) for t in lines)
            left = self.ox + cx - ax * w
        else:
            left = self.ox + cx - ax * w
        total_h = len(lines) * lh
        top_y = self.oy - cy - (1 - ay) * h
        # 垂直居中于行框
        dr = ImageDraw.Draw(self.cv)
        for li, t in enumerate(lines):
            tt = tw(t)
            if overflow == 0:
                lx = left
            elif align == 0:
                lx = left
            elif align == 1:
                lx = left + (w - tt) / 2
            else:
                lx = left + w - tt
            ly = top_y + li * lh + (lh - fs) / 2 - 1
            # 轻微暗影
            dr.text((lx + 1, ly + 1), t, font=font, fill=(0, 0, 0, 150))
            dr.text((lx, ly), t, font=font, fill=col)

    def walk(self, idx, px, py, parent_active=True):
        n = self.d[idx]
        nm = n.get('_name', '')
        if nm in self.skip:
            return
        act = n.get('_active', True) if idx != self.root else (self.root_active and n.get('_active', True))
        if not act:
            return
        if idx == self.root:
            x, y = 0.0, 0.0
        else:
            tr = n.get('_trs', {}).get('array', [0, 0]) if '_trs' in n else (n.get('_position') or {})
            if isinstance(tr, dict):
                x, y = tr.get('x', 0), tr.get('y', 0)
            else:
                x, y = tr[0], tr[1]
        cx, cy = px + x, py + y
        self.draw_sprite(idx, cx, cy)
        self.draw_label(idx, cx, cy)
        for c in n.get('_children', []):
            self.walk(c['__id__'], cx, cy)

    def render(self):
        self.walk(self.root, 0, 0)

def find_idx(d, i, name):
    if d[i].get('_name') == name:
        return i
    for c in d[i].get('_children', []):
        z = find_idx(d, c['__id__'], name)
        if z is not None:
            return z
    return None

def ancestors_active(d, idx):
    cur = idx
    while True:
        n = d[cur]
        if not n.get('_active', True):
            return False
        par = n.get('_parent')
        if not par or par.get('__id__', 0) == 0:
            return True
        cur = par['__id__']

def set_label(d, idx, string=None, color=None, size=None):
    for c in d[idx].get('_components', []):
        co = d[c['__id__']]
        if co.get('__type__') == 'cc.Label':
            if string is not None:
                co['_string'] = string
            if size is not None:
                co['_fontSize'] = size

def clone_subtree(d, src):
    new_idx = len(d)
    node = copy.deepcopy(d[src])
    node['_parent'] = {'__id__': 0}
    node['_children'] = []
    d.append(node)
    comps = []
    for c in d[src].get('_components', []):
        co = copy.deepcopy(d[c['__id__']])
        co['node'] = {'__id__': new_idx}
        ci = len(d); d.append(co); comps.append({'__id__': ci})
    d[new_idx]['_components'] = comps
    kids = []
    for ch in d[src].get('_children', []):
        ni = clone_subtree(d, ch['__id__'])
        d[ni]['_parent'] = {'__id__': new_idx}
        kids.append({'__id__': ni})
    d[new_idx]['_children'] = kids
    return new_idx

def base_bg(W, H, dim=0.35, blur=3.0):
    bg = Image.open(os.path.join(ROOT, 'design-previews/效果图V10-new/18-桌面元素重设计/01-桌面元素-实机效果.png')).convert('RGBA')
    bg = bg.resize((750, 1624), Image.LANCZOS)
    if H != 1624:
        # 上下裁切保持中心
        top = (1624 - H) // 2
        bg = bg.crop((0, top, 750, top + H))
    bg = bg.filter(ImageFilter.GaussianBlur(blur))
    px = bg.load()
    for y in range(H):
        for x in range(750):
            r, g, b, a = px[x, y]
            px[x, y] = (int(r * dim), int(g * dim), int(b * dim), 255)
    return bg

def paste_prefab_row(prefab_path, W, H, overrides=None, active_off=None, active_on=None, label_color=None):
    d = json.load(open(prefab_path, encoding='utf-8'))
    r = 1
    if active_off:
        for nm in active_off:
            i = find_idx(d, r, nm)
            if i is not None: d[i]['_active'] = False
    if active_on:
        for nm in active_on:
            i = find_idx(d, r, nm)
            if i is not None: d[i]['_active'] = True
    lo = {}; lc = {}
    for nm, val in (overrides or {}).items():
        i = find_idx(d, r, nm)
        if i is None:
            print('WARN missing node', prefab_path, nm); continue
        lo[i] = val
    for nm, col in (label_color or {}).items():
        i = find_idx(d, r, nm)
        if i is None: continue
        lc[i] = col
    cv = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    rd = Renderer(d, cv, r, W / 2.0, H / 2.0, label_override=lo, label_color=lc)
    rd.render()
    return cv

def add_avatar(cv, cx, cy, d=44, ring=True):
    dr = ImageDraw.Draw(cv)
    dr.ellipse([cx - d / 2, cy - d / 2, cx + d / 2, cy + d / 2], fill=(46, 39, 34, 255))
    # 简易人形剪影
    dr.ellipse([cx - d * 0.14, cy - d * 0.28, cx + d * 0.14, cy - d * 0.0], fill=(112, 96, 78, 255))
    dr.ellipse([cx - d * 0.30, cy + d * 0.04, cx + d * 0.30, cy + d * 0.34], fill=(112, 96, 78, 255))

def add_mask(img, alpha=140):
    ov = Image.new('RGBA', img.size, (6, 5, 5, alpha))
    img.alpha_composite(ov)