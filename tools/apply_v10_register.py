#!/usr/bin/env python3
# V10 registration popup skin for panelLogin.prefab.
# Generates 2x PNGs in assets/V10/01-登录界面 and patches the existing prefab.
import json, math, random, shutil, uuid
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path('/Volumes/SSD/qing')
OUT = ROOT / 'assets/V10/01-登录界面'
LIB = ROOT / 'library/imports'
PREFAB = ROOT / 'assets/resources/UI/panelLogin.prefab'
FONT_PATH = ROOT / 'assets/font/PingFF.ttf'
FONT_UUID = 'fd7307b2-666e-4c26-963d-59f787cad6fb'
U = 4  # supersample factor; final is 2x logical

# palette
RED = (223, 31, 41, 255)
DEEP_RED = (145, 18, 29, 255)
GOLD = (226, 188, 119, 255)
GOLD_DIM = (160, 124, 71, 255)
WHITE = (242, 243, 240, 255)
MUTED = (139, 148, 162, 255)
DARK = (9, 12, 17, 255)

def font(size, path=FONT_PATH):
    return ImageFont.truetype(str(path), int(size))

def fs(size):
    return font(int(size * U))

def vertical_gradient(w, h, top, bottom):
    img = Image.new('RGBA', (w, h))
    px = img.load()
    for y in range(h):
        t = y / max(1, h - 1)
        r = int(top[0] + (bottom[0] - top[0]) * t)
        g = int(top[1] + (bottom[1] - top[1]) * t)
        b = int(top[2] + (bottom[2] - top[2]) * t)
        a = int(top[3] + (bottom[3] - top[3]) * t) if len(top) > 3 else 255
        for x in range(w):
            px[x, y] = (r, g, b, a)
    return img

def rounded_mask(w, h, radius):
    m = Image.new('L', (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), radius=radius, fill=255)
    return m

def glow_layer(w, h, center, radius, color, peak=110):
    small = 512
    g = Image.new('RGBA', (small, small), (0, 0, 0, 0))
    d = ImageDraw.Draw(g)
    cx, cy = int(center[0] * small), int(center[1] * small)
    rr = int(radius * small)
    for i in range(18, 0, -1):
        a = int(peak * (1 - i / 20) ** 2)
        r = int(rr * i / 18)
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(color[0], color[1], color[2], a))
    g = g.filter(ImageFilter.GaussianBlur(24)).resize((w, h), Image.Resampling.LANCZOS)
    return g

def outline_round(d, box, radius, color, width):
    d.rounded_rectangle(box, radius=radius, outline=color, width=width)

def text_center(d, xy, s, fnt, fill, anchor='mm'):
    d.text(xy, s, font=fnt, fill=fill, anchor=anchor)

def hline_gradient(d, x1, y, x2, c1, c2, width):
    n = max(1, x2 - x1)
    for i in range(n):
        t = i / max(1, n - 1)
        c = tuple(int(c1[k] + (c2[k] - c1[k]) * t) for k in range(4))
        d.line((x1 + i, y, x1 + i + 1, y), fill=c, width=width)

def make_panel():
    W, H = 654 * U, 1108 * U
    img = vertical_gradient(W, H, (47, 35, 43, 255), (25, 29, 38, 255))
    img.alpha_composite(glow_layer(W, H, (0.10, 0.02), 0.75, (232, 37, 49), 140))
    img.alpha_composite(glow_layer(W, H, (0.92, 1.02), 0.45, (214, 159, 75), 48))
    mask = rounded_mask(W, H, 24 * U)
    img.putalpha(mask)
    d = ImageDraw.Draw(img)
    outline_round(d, (2 * U, 2 * U, W - 2 * U, H - 2 * U), 24 * U, (193, 88, 97, 225), 2 * U)
    hline_gradient(d, 28 * U, 5 * U, W - 28 * U, (255, 105, 116, 210), (235, 192, 126, 200), 1 * U)
    d.line((W // 2 - 23 * U, 5 * U, W // 2 + 23 * U, 5 * U), fill=(255, 120, 130, 230), width=2 * U)
    c = (240, 195, 128, 125)
    for x1, y1, x2, y2, x3, y3 in [
        (17 * U, 17 * U, 53 * U, 17 * U, 17 * U, 53 * U),
        (W - 17 * U, 17 * U, W - 53 * U, 17 * U, W - 17 * U, 53 * U),
        (17 * U, H - 17 * U, 53 * U, H - 17 * U, 17 * U, H - 53 * U),
        (W - 17 * U, H - 17 * U, W - 53 * U, H - 17 * U, W - 17 * U, H - 53 * U),
    ]:
        d.line((x1, y1, x2, y2), fill=c, width=2 * U)
        d.line((x1, y1, x3, y3), fill=c, width=2 * U)
    d.line((30 * U, 27 * U, W - 30 * U, 27 * U), fill=(255, 255, 255, 28), width=1 * U)
    img = img.resize((W // 2, H // 2), Image.Resampling.LANCZOS)
    return img

def icon_person(d, cx, cy, u, color):
    r = 8.0 * u
    d.ellipse((cx - 5.2 * u, cy - 10.8 * u, cx + 5.2 * u, cy - 0.4 * u), outline=color, width=int(1.65 * u))
    d.arc((cx - 10 * u, cy + 1.5 * u, cx + 10 * u, cy + 14 * u), 200, 340, fill=color, width=int(1.65 * u))

def icon_account(d, cx, cy, u, color):
    d.rounded_rectangle((cx - 11 * u, cy - 7 * u, cx + 11 * u, cy + 7 * u), radius=3.2 * u, outline=color, width=int(1.6 * u))
    d.line((cx - 7 * u, cy - 3 * u, cx - 1 * u, cy - 3 * u), fill=color, width=int(1.5 * u))
    d.line((cx - 7 * u, cy + 1 * u, cx + 5 * u, cy + 1 * u), fill=color, width=int(1.5 * u))
    d.ellipse((cx + 6 * u, cy + 3.4 * u, cx + 8.2 * u, cy + 5.6 * u), fill=color)

def icon_lock(d, cx, cy, u, color):
    d.rounded_rectangle((cx - 10 * u, cy - 1.2 * u, cx + 10 * u, cy + 11 * u), radius=3 * u, outline=color, width=int(1.6 * u))
    d.arc((cx - 7 * u, cy - 11 * u, cx + 7 * u, cy + 4 * u), 180, 360, fill=color, width=int(1.6 * u))
    d.ellipse((cx - 1.4 * u, cy + 4.0 * u, cx + 1.4 * u, cy + 6.8 * u), fill=color)
    d.line((cx, cy + 6.5 * u, cx, cy + 8.4 * u), fill=color, width=int(1.3 * u))

def icon_shield(d, cx, cy, u, color, check=True):
    pts = [(cx, cy - 11*u), (cx + 9*u, cy - 7.5*u), (cx + 9*u, cy + 2.0*u),
           (cx + 5.7*u, cy + 7.5*u), (cx, cy + 10.5*u), (cx - 5.7*u, cy + 7.5*u),
           (cx - 9*u, cy + 2.0*u), (cx - 9*u, cy - 7.5*u)]
    d.line(pts + [pts[0]], fill=color, width=int(1.6*u))
    if check:
        d.line((cx - 4.3*u, cy + 0.2*u, cx - 0.5*u, cy + 4.0*u, cx + 5.0*u, cy - 3.2*u), fill=color, width=int(1.6*u))

def make_row(name, kind, hint, hint_gold=False):
    W, H = 576 * U, 72 * U
    img = vertical_gradient(W, H, (43, 52, 65, 255), (27, 34, 45, 255))
    mask = rounded_mask(W, H, 14 * U)
    img.putalpha(mask)
    d = ImageDraw.Draw(img)
    outline_round(d, (1*U, 1*U, W-1*U, H-1*U), 14*U, (78, 91, 110, 255), 1*U)
    d.line((16*U, 2*U, W-16*U, 2*U), fill=(255,255,255,24), width=1*U)
    bx, by, bs = 17*U, 17*U, 38*U
    d.rounded_rectangle((bx, by, bx+bs, by+bs), radius=9*U, fill=(64, 54, 39, 190), outline=(221, 177, 105, 105), width=1*U)
    cx, cy = bx + bs/2, by + bs/2
    if kind == 'nickname': icon_person(d, cx, cy, U, (225, 188, 120, 255))
    elif kind == 'account': icon_account(d, cx, cy, U, (225, 188, 120, 255))
    elif kind == 'password': icon_lock(d, cx, cy, U, (225, 188, 120, 255))
    else: icon_shield(d, cx, cy, U, (225, 188, 120, 255))
    f = fs(18)
    text_center(d, (W - 17*U, H/2), hint, f, (233, 195, 128, 255) if hint_gold else (194, 205, 221, 255), 'rm')
    return img.resize((W//2, H//2), Image.Resampling.LANCZOS)

def make_toggle_row():
    W, H = 576*U, 68*U
    img = vertical_gradient(W, H, (43, 52, 65, 235), (25, 31, 40, 220))
    img.putalpha(rounded_mask(W, H, 14*U))
    d = ImageDraw.Draw(img)
    outline_round(d, (1*U, 1*U, W-1*U, H-1*U), 14*U, (91, 103, 120, 185), 1*U)
    d.line((16*U,2*U,W-16*U,2*U), fill=(255,255,255,22), width=1*U)
    bx, by, bs = 15*U, 14*U, 32*U
    d.rounded_rectangle((bx,by,bx+bs,by+bs), radius=8*U, fill=(38,45,56,235), outline=(210,170,102,95), width=1*U)
    icon_shield(d, bx+bs/2, by+bs/2, U*0.8, (227,191,124,255), False)
    return img.resize((W//2,H//2), Image.Resampling.LANCZOS)

def make_toggle(on=False):
    W,H = 58*U, 32*U
    img = Image.new('RGBA',(W,H),(0,0,0,0)); d=ImageDraw.Draw(img)
    track = (60, 47, 27, 255) if on else (52, 62, 77, 255)
    border = (220, 176, 104, 235) if on else (96, 108, 126, 255)
    d.rounded_rectangle((1*U,1*U,W-1*U,H-1*U), radius=16*U, fill=track, outline=border, width=1*U)
    d.line((6*U,3*U,W-6*U,3*U), fill=(255,255,255,28 if on else 14), width=1*U)
    kx = (W - 27*U) if on else 4*U
    d.ellipse((kx, 4*U, kx+24*U, 28*U), fill=(231,190,112,255) if on else (178,187,202,255), outline=(255,246,220,145) if on else (45,51,62,255), width=1*U)
    f = fs(11)
    text_center(d, (11*U if on else W-8*U, H/2), 'ON' if on else 'OFF', f, (255,241,211,255) if on else (226,233,242,255), 'lm' if on else 'rm')
    return img.resize((W//2,H//2), Image.Resampling.LANCZOS)

def make_button():
    W,H = 576*U, 76*U
    img = vertical_gradient(W,H,(255,231,167,255),(220,157,52,255))
    img.putalpha(rounded_mask(W,H,15*U))
    d=ImageDraw.Draw(img)
    d.rounded_rectangle((1*U,1*U,W-1*U,H-1*U), radius=15*U, outline=(145,93,18,85), width=1*U)
    d.line((3*U,2*U,W-3*U,2*U), fill=(255,255,255,115), width=1*U)
    return img.resize((W//2,H//2), Image.Resampling.LANCZOS)

def make_status():
    W,H=576*U,40*U
    img=vertical_gradient(W,H,(77,20,28,220),(34,26,32,205))
    img.putalpha(rounded_mask(W,H,9*U))
    d=ImageDraw.Draw(img)
    d.rectangle((1*U,1*U,3*U,H-1*U), fill=(239,91,103,190))
    d.line((10*U,1*U,W-10*U,1*U), fill=(255,111,122,70), width=1*U)
    return img.resize((W//2,H//2),Image.Resampling.LANCZOS)

def make_dot():
    S=14*U; img=Image.new('RGBA',(S,S),(0,0,0,0)); d=ImageDraw.Draw(img)
    d.ellipse((2*U,2*U,S-2*U,S-2*U), fill=(215,168,93,255))
    d.ellipse((1*U,1*U,S-1*U,S-1*U), outline=(255,218,147,80), width=1*U)
    return img.resize((S//2,S//2),Image.Resampling.LANCZOS)

def make_ring():
    W=100*U; img=Image.new('RGBA',(W,W),(0,0,0,0)); d=ImageDraw.Draw(img)
    # soft red halo outside the gold ring
    g=Image.new('RGBA',(W,W),(0,0,0,0)); gd=ImageDraw.Draw(g)
    gd.ellipse((2*U,2*U,W-2*U,W-2*U), outline=(210,30,46,150), width=4*U)
    g=g.filter(ImageFilter.GaussianBlur(3*U))
    img.alpha_composite(g)
    d.ellipse((2*U,2*U,W-2*U,W-2*U), outline=(228,188,119,225), width=int(2.0*U))
    d.ellipse((6*U,6*U,W-6*U,W-6*U), outline=(137,94,40,145), width=int(1.0*U))
    d.arc((2*U,2*U,W-2*U,W-2*U), 205, 335, fill=(255,234,188,235), width=int(2.0*U))
    return img.resize((W//2,W//2),Image.Resampling.LANCZOS)

def make_arrow(direction):
    W=38*U; img=Image.new('RGBA',(W,W),(0,0,0,0)); d=ImageDraw.Draw(img)
    d.ellipse((1*U,1*U,W-1*U,W-1*U), fill=(20,24,31,235), outline=(159,129,82,120), width=1*U)
    d.arc((2*U,2*U,W-2*U,W-2*U), 205, 335, fill=(255,255,255,18), width=1*U)
    col=(189,167,127,255); w=int(2.0*U)
    if direction=='left':
        d.line((24*U,11*U,14*U,19*U,24*U,27*U), fill=col, width=w)
    else:
        d.line((14*U,11*U,24*U,19*U,14*U,27*U), fill=col, width=w)
    return img.resize((W//2,W//2),Image.Resampling.LANCZOS)

def make_close():
    W=48*U; img=Image.new('RGBA',(W,W),(0,0,0,0)); d=ImageDraw.Draw(img)
    d.ellipse((1*U,1*U,W-1*U,W-1*U), fill=(18,22,29,235), outline=(184,151,94,110), width=1*U)
    d.arc((3*U,3*U,W-3*U,W-3*U), 205, 335, fill=(255,255,255,20), width=1*U)
    d.line((17*U,17*U,31*U,31*U), fill=(183,161,124,255), width=int(1.5*U))
    d.line((31*U,17*U,17*U,31*U), fill=(183,161,124,255), width=int(1.5*U))
    return img.resize((W//2,W//2),Image.Resampling.LANCZOS)

def draw_spaced(d, xy, text, fnt, fill, spacing=0, anchor='la'):
    x,y=xy
    for ch in text:
        d.text((x,y),ch,font=fnt,fill=fill,anchor='ls')
        x += d.textlength(ch,font=fnt)+spacing
    return x

def make_brand():
    W,H=300*U,48*U
    img=Image.new('RGBA',(W,H),(0,0,0,0)); d=ImageDraw.Draw(img)
    d.rounded_rectangle((0,0,42*U,42*U), radius=9*U, fill=(213,20,29,255), outline=(255,116,120,120), width=1*U)
    d.line((3*U,2*U,39*U,2*U), fill=(255,255,255,70), width=1*U)
    text_center(d,(21*U,21*U),'NG',fs(23),(255,255,255,255),'mm')
    draw_spaced(d,(53*U, 25*U),'POKER',fs(18),(255,255,254,255),5*U,'ls')
    d.text((53*U, 44*U),'PRIVATE CLUB',font=fs(11),fill=(211,219,231,255),anchor='ls')
    return img.resize((W//2,H//2),Image.Resampling.LANCZOS)

def make_mask():
    W,H=1500,3248
    img=Image.new('RGBA',(W,H),(3,4,8,185))
    g=glow_layer(W,H,(0.5,0.02),0.55,(190,20,35),42)
    img.alpha_composite(g)
    d=ImageDraw.Draw(img)
    d.rectangle((0,H*0.62,W,H), fill=(2,3,6,20))
    return img

# ---------- assets ----------
def tex_uuid(name): return str(uuid.uuid5(uuid.NAMESPACE_URL, 'ngpoker/v10/register/texture/' + name))
def sf_uuid(name): return str(uuid.uuid5(uuid.NAMESPACE_URL, 'ngpoker/v10/register/sprite/' + name))

def save_asset(name, img):
    path=OUT/(name+'.png'); path.parent.mkdir(parents=True,exist_ok=True)
    img.save(path, 'PNG', optimize=True)
    tu=tex_uuid(name); su=sf_uuid(name)
    meta={
      'ver':'2.3.7','uuid':tu,'importer':'texture','type':'sprite','wrapMode':'clamp','filterMode':'bilinear',
      'premultiplyAlpha':False,'genMipmaps':False,'packable':True,'width':img.width,'height':img.height,
      'platformSettings':{},
      'subMetas':{name:{'ver':'1.0.6','uuid':su,'importer':'sprite-frame','rawTextureUuid':tu,
        'trimType':'custom','trimThreshold':1,'rotated':False,'offsetX':0,'offsetY':0,'trimX':0,'trimY':0,
        'width':img.width,'height':img.height,'rawWidth':img.width,'rawHeight':img.height,
        'borderTop':0,'borderBottom':0,'borderLeft':0,'borderRight':0,'subMetas':{}}}
    }
    (OUT/(name+'.png.meta')).write_text(json.dumps(meta,ensure_ascii=False,indent=2),'utf-8')
    # library preview cache
    d=LIB/tu[:2]; d.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(path, d/(tu+'.png'))
    (d/(tu+'.json')).write_text(json.dumps({'__type__':'cc.Texture2D','content':'0,9729,9729,33071,33071,0,0,1'}),'utf-8')
    sd=LIB/su[:2]; sd.mkdir(parents=True,exist_ok=True)
    (sd/(su+'.json')).write_text(json.dumps({'__type__':'cc.SpriteFrame','content':{'name':name,'texture':tu,'atlas':'',
      'rect':[0,0,img.width,img.height],'offset':[0,0],'originalSize':[img.width,img.height],'capInsets':[0,0,0,0]}},ensure_ascii=False),'utf-8')
    return su, img.size

assets={}
assets['register_panel']=make_panel()
assets['register_brand']=make_brand()
for key,kind,hint,gold in [
    ('nickname','nickname','1–32 字符',False),
    ('account','account','登录账号',True),
    ('password','password','6–32 位',False),
    ('confirm','confirm','需与上方一致',False)]:
    assets['register_row_'+key]=make_row(key,kind,hint,gold)
assets['register_toggle_row']=make_toggle_row()
assets['register_toggle_off']=make_toggle(False)
assets['register_toggle_on']=make_toggle(True)
assets['register_button']=make_button()
assets['register_status_bg']=make_status()
assets['register_status_dot']=make_dot()
assets['register_avatar_ring']=make_ring()
assets['register_arrow_left']=make_arrow('left')
assets['register_arrow_right']=make_arrow('right')
assets['register_close']=make_close()
assets['register_mask']=make_mask()

sf={}; sizes={}
for k,v in assets.items(): sf[k],sizes[k]=save_asset(k,v)

# ---------- prefab ----------
p=json.loads(PREFAB.read_text('utf-8'))
def node_by_name(name, parent=None):
    candidates=[o for o in p if isinstance(o,dict) and o.get('_name')==name]
    if parent is not None:
        candidates=[o for o in p if o.get('_name')==name and o.get('_parent') and o['_parent'].get('__id__')==parent]
    if not candidates: raise KeyError(name)
    return candidates[0]

def find_child(n,name):
    for r in n.get('_children',[]):
        c=p[r['__id__']]
        if c.get('_name')==name: return c
    raise KeyError(str(n.get('_name'))+'/'+name)

def comp(n,typ):
    for r in n.get('_components',[]):
        c=p[r['__id__']]
        if c.get('__type__')==typ: return c
    raise KeyError(str(n.get('_name'))+' '+typ)

def set_size(n,w,h):
    n['_contentSize']={'__type__':'cc.Size','width':w,'height':h}

def set_pos(n,x,y):
    a=n['_trs']['array']; a[0]=x; a[1]=y; n['_trs']['array']=a

def set_anchor(n,x,y):
    n['_anchorPoint']={'__type__':'cc.Vec2','x':x,'y':y}

def set_color(n,c):
    n['_color']={'__type__':'cc.Color','r':c[0],'g':c[1],'b':c[2],'a':c[3] if len(c)>3 else 255}

def set_op(n,a): n['_opacity']=a

def set_widget(n, flags=None, top=None,bottom=None,left=None,right=None,vc=None,hc=None,ow=None,oh=None,enabled=None):
    w=comp(n,'cc.Widget')
    if flags is not None: w['_alignFlags']=flags
    if top is not None: w['_top']=top
    if bottom is not None: w['_bottom']=bottom
    if left is not None: w['_left']=left
    if right is not None: w['_right']=right
    if vc is not None: w['_verticalCenter']=vc
    if hc is not None: w['_horizontalCenter']=hc
    if ow is not None: w['_originalWidth']=ow
    if oh is not None: w['_originalHeight']=oh
    if enabled is not None: w['_enabled']=enabled

def sprite(n,key,enabled=True):
    s=comp(n,'cc.Sprite'); s['_spriteFrame']={'__uuid__':sf[key]}; s['_sizeMode']=0; s['_enabled']=enabled
    return s

def label(n,text,size,line,color,h=1,spacing=0,font_uuid=FONT_UUID, system=False):
    n['_active']=True
    l=comp(n,'cc.Label'); l['_enabled']=True; l['_string']=text; l['_N$string']=text
    l['_fontSize']=size; l['_lineHeight']=line
    if system:
        l['_N$file']=None; l['_isSystemFontUsed']=True; l['_N$fontFamily']='Arial'
    else:
        l['_N$file']={'__uuid__':font_uuid}; l['_isSystemFontUsed']=False
    l['_N$horizontalAlign']=0 if h==0 else 1 if h==1 else 2
    l['_N$verticalAlign']=1; l['_N$overflow']=1; l['_enableWrapText']=False; l['_spacingX']=spacing
    set_color(n,color); set_op(n,255)

card=node_by_name('注册资料框')
# card position + panel
set_size(card,654,1108); set_pos(card,0,22); set_anchor(card,0.5,0.5)
set_widget(card, flags=18, top=0,bottom=0,left=0,right=0,vc=22,hc=0,ow=654,oh=1108)
sprite(card,'register_panel')

# mask
mask_node=node_by_name('遮罩')
set_size(mask_node,750,1624); set_widget(mask_node, flags=45, top=0,bottom=0,left=0,right=0,ow=750,oh=1624)
sprite(mask_node,'register_mask'); set_op(mask_node,255)

# header brand + title + subtitle
brand=None
for r in card['_children']:
    c=p[r['__id__']]
    if c.get('_name')=='8L徽标': brand=c; break
if brand is None: brand=node_by_name('8L徽标')
brand['_active']=True; set_size(brand,300,48); set_pos(brand,-138,495); set_anchor(brand,0.5,0.5); sprite(brand,'register_brand')

title=find_child(card,'注册标题'); title['_active']=True; set_size(title,576,52); set_pos(title,0,425); set_anchor(title,0.5,0.5)
comp(title,'cc.Sprite')['_enabled']=False
label(title,'新用户注册',48,52,(255,255,254,255),0, system=True)

sub=find_child(card,'注册副标题'); sub['_active']=True; set_size(sub,576,26); set_pos(sub,0,382); set_anchor(sub,0.5,0.5)
label(sub,'创建你的专属牌局身份 · 即刻入座',22,26,(215,222,233,255),0)

# old decorative art off
for nm in ('V7注册标题分隔','V7注册标题美术','V7注册副标题美术','V7注册安全提示美术'):
    try: find_child(card,nm)['_active']=False
    except KeyError: pass

# close
close=find_child(card,'关闭注册'); close['_active']=True; set_size(close,48,48); set_pos(close,264,494); set_anchor(close,0.5,0.5)
set_widget(close,flags=18,top=0,bottom=0,left=0,right=0,vc=494,hc=264,ow=48,oh=48)
ci=find_child(close,'关闭图标'); ci['_active']=True; set_size(ci,48,48); set_pos(ci,0,0); set_anchor(ci,0.5,0.5); sprite(ci,'register_close')

# avatar group
av=find_child(card,'头像选择'); av['_active']=True; set_size(av,576,134); set_pos(av,0,304); set_anchor(av,0.5,0.5)
set_widget(av,flags=18,top=0,bottom=0,left=0,right=0,vc=304,hc=0,ow=576,oh=134)
comp(av,'cc.Sprite')['_enabled']=False
preview=find_child(av,'头像预览'); set_size(preview,94,94); set_pos(preview,0,12); set_anchor(preview,0.5,0.5)
ring=find_child(av,'V7头像圆环'); ring['_active']=True; set_size(ring,100,100); set_pos(ring,0,12); set_anchor(ring,0.5,0.5); sprite(ring,'register_avatar_ring')
for nm,key in (('上一头像','register_arrow_left'),('下一头像','register_arrow_right')):
    b=find_child(av,nm); set_size(b,38,38); set_pos(b,-151 if nm.startswith('上一') else 151,12); set_anchor(b,0.5,0.5)
    art=find_child(b,'V7头像箭头美术'); art['_active']=True; set_size(art,38,38); set_pos(art,0,0); set_anchor(art,0.5,0.5); sprite(art,key)
    try: find_child(b,'箭头')['_active']=False
    except KeyError: pass
seq=find_child(av,'头像序号'); set_pos(seq,0,-52); set_size(seq,576,28); set_anchor(seq,0.5,0.5); label(seq,'点击更换头像 · 左右切换',22,28,(244,208,138,255),1)

# field rows
rows=[('昵称','register_row_nickname','昵称','NICKNAME',171,'请输入昵称'),
      ('账号','register_row_account','账号','ACCOUNT',56,'6–16 位字母或数字'),
      ('密码','register_row_password','密码','PASSWORD',-59,'设置登录密码'),
      ('确认密码','register_row_confirm','确认密码','CONFIRM',-174,'请再次输入密码')]
for rname,asset,cn,en,ry,ph in rows:
    r=find_child(card,rname); r['_active']=True; set_size(r,576,72); set_pos(r,0,ry); set_anchor(r,0.5,0.5)
    set_widget(r,flags=18,top=0,bottom=0,left=0,right=0,vc=ry,hc=0,ow=576,oh=72)
    sprite(r,asset); set_color(r,(255,255,255,255)); set_op(r,255)
    # label above
    fl=find_child(r,'字段名称'); fl['_active']=True; set_size(fl,120,26); set_pos(fl,-288,52); set_anchor(fl,0,0.5)
    label(fl,'—  '+cn,22,26,(241,243,246,255),0)
    sep=find_child(r,'分割线'); sep['_active']=True; set_size(sep,130,26); set_pos(sep,(-160 if rname == '确认密码' else -200),52); set_anchor(sep,0,0.5)
    label(sep,en,13.5,26,(185,196,212,255),0)
    # input
    inp=find_child(r,'输入'); set_size(inp,480,72); set_pos(inp,0,0); set_anchor(inp,0.5,0.5)
    txt=find_child(inp,'TEXT_LABEL'); set_size(txt,480,72); set_pos(txt,-212,0); set_anchor(txt,0,0.5)
    label(txt,'',32,38,(255,255,254,255),0)
    pl=find_child(inp,'PLACEHOLDER_LABEL'); pl['_active']=True; set_size(pl,480,72); set_pos(pl,-212,0); set_anchor(pl,0,0.5)
    label(pl,ph,24,30,(166,177,193,255),0)
    # placeholder is controlled by EditBox; keep its node active
    # hint is baked into row art

# invite code stays hidden
try:
    inv=find_child(card,'邀请码'); inv['_active']=False
except KeyError: pass

# anti-theft row
tg=find_child(card,'防盗号'); tg['_active']=True; set_size(tg,576,68); set_pos(tg,0,-262); set_anchor(tg,0.5,0.5)
set_widget(tg,flags=18,top=0,bottom=0,left=0,right=0,vc=-262,hc=0,ow=576,oh=60); sprite(tg,'register_toggle_row',True)
tt=find_child(tg,'防盗号文字'); tt['_active']=True; set_size(tt,320,28); set_pos(tt,-229,11); set_anchor(tt,0,0.5)
label(tt,'防盗号保护',22,28,(255,255,254,255),0)
td=find_child(tg,'防盗号说明'); td['_active']=True; set_size(td,340,20); set_pos(td,-229,-19); set_anchor(td,0,0.5)
label(td,'开启后仅当前设备可登录',16,20,(184,194,210,255),0)
sw=find_child(tg,'防盗号开关'); set_size(sw,58,32); set_pos(sw,244,0); set_anchor(sw,0.5,0.5)
for cname,key in (('Background','register_toggle_off'),('checkmark','register_toggle_on')):
    ch=find_child(sw,cname); set_size(ch,58,32); set_pos(ch,0,0); set_anchor(ch,0.5,0.5); sprite(ch,key,True)
find_child(sw,'checkmark')['_opacity']=0

# status
st=find_child(card,'V7注册动态状态底'); st['_active']=True; set_size(st,576,40); set_pos(st,0,-326); set_anchor(st,0.5,0.5); sprite(st,'register_status_bg')
sl=find_child(card,'注册状态'); set_size(sl,500,34); set_pos(sl,-254,-326); set_anchor(sl,0,0.5)
set_widget(sl,enabled=False)
label(sl,'请完整填写注册资料',24,30,(255,214,140,255),0)
si=find_child(card,'V7注册状态图标'); si['_active']=True; set_size(si,14,14); set_pos(si,-274,-326); set_anchor(si,0.5,0.5); set_widget(si,enabled=False); sprite(si,'register_status_dot')

# submit button
btn=find_child(card,'确认注册'); btn['_active']=True; set_size(btn,576,76); set_pos(btn,0,-400); set_anchor(btn,0.5,0.5)
set_widget(btn,flags=18,top=0,bottom=0,left=0,right=0,vc=-400,hc=0,ow=576,oh=76); sprite(btn,'register_button')
bl=find_child(btn,'确认注册文字'); bl['_active']=True; set_size(bl,500,60); set_pos(bl,0,0); set_anchor(bl,0.5,0.5)
label(bl,'确认注册',36,42,(43,23,3,255),1,8)

# footer safety
try:
    foot=find_child(card,'注册安全提示'); foot['_active']=True; set_size(foot,576,24); set_pos(foot,0,-515); set_anchor(foot,0.5,0.5)
    label(foot,'请勿使用与其他平台相同的密码',19,24,(208,186,147,255),1)
except KeyError: pass

# save prefab
PREFAB.write_text(json.dumps(p,ensure_ascii=False,separators=(',',':')),'utf-8')
# sync prefab library for preview
prefab_uuid='8b8c1ea7-5863-4d51-a8aa-08a1959d80c7'
d=LIB/prefab_uuid[:2]; d.mkdir(parents=True,exist_ok=True)
shutil.copyfile(PREFAB,d/(prefab_uuid+'.json'))
print('assets written:',len(assets))
for k,v in sf.items(): print(k,v,sizes[k])
print('prefab patched')
