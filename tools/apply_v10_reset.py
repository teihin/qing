#!/usr/bin/env python3
# V10 reset-password popup skin for panelLogin.prefab.
# Generates 2x PNGs in assets/V10/01-登录界面 and patches the existing reset nodes.
import json, uuid, shutil
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path('/Volumes/SSD/qing')
OUT = ROOT / 'assets/V10/01-登录界面'
LIB = ROOT / 'library/imports'
PREFAB = ROOT / 'assets/resources/UI/panelLogin.prefab'
FONT_PATH = ROOT / 'assets/font/PingFF.ttf'
FONT_HELV = '/System/Library/Fonts/Helvetica.ttc'
FONT_BLACK = '/System/Library/Fonts/Supplemental/Arial Black.ttf'
FONT_UUID = 'fd7307b2-666e-4c26-963d-59f787cad6fb'
U = 4

def ft(size, path=FONT_PATH):
    return ImageFont.truetype(str(path), int(size))

def fs(size):
    return ft(size * U)

def hfs(size):
    return ft(size * U, FONT_HELV)

def bfs(size):
    return ft(size * U, FONT_BLACK)

def vgrad(w, h, top, bottom):
    img = Image.new('RGBA', (w, h))
    px = img.load()
    for y in range(h):
        t = y / max(1, h - 1)
        px_row = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(4))
        for x in range(w):
            px[x, y] = px_row
    return img

def rounded_mask(w, h, r):
    m = Image.new('L', (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), radius=r, fill=255)
    return m

def glow(w, h, cx, cy, rx, color, peak=100):
    sw = 512
    g = Image.new('RGBA', (sw, sw), (0, 0, 0, 0))
    d = ImageDraw.Draw(g)
    for i in range(24, 0, -1):
        a = int(peak * (1 - i / 26) ** 2)
        rr = int(rx * sw * i / 24)
        d.ellipse((cx*sw-rr, cy*sw-rr, cx*sw+rr, cy*sw+rr), fill=(color[0], color[1], color[2], a))
    return g.filter(ImageFilter.GaussianBlur(22)).resize((w, h), Image.Resampling.LANCZOS)

def hg(d, x1, y, x2, c1, c2, width):
    n = max(1, x2 - x1)
    for i in range(n):
        t = i / max(1, n - 1)
        c = tuple(int(c1[k] + (c2[k] - c1[k]) * t) for k in range(4))
        d.line((x1 + i, y, x1 + i + 1, y), fill=c, width=width)

def spaced(d, x, y, s, fnt, fill, spacing=0):
    for ch in s:
        d.text((x, y), ch, font=fnt, fill=fill)
        x += d.textlength(ch, font=fnt) + spacing
    return x

def icon_person(d, cx, cy, u, color):
    d.ellipse((cx-5.2*u, cy-10.8*u, cx+5.2*u, cy-0.4*u), outline=color, width=int(1.6*u))
    d.arc((cx-10*u, cy+1.5*u, cx+10*u, cy+14*u), 200, 340, fill=color, width=int(1.6*u))

def icon_lock(d, cx, cy, u, color):
    d.rounded_rectangle((cx-10*u, cy-1.2*u, cx+10*u, cy+11*u), radius=3*u, outline=color, width=int(1.6*u))
    d.arc((cx-7*u, cy-11*u, cx+7*u, cy+4*u), 180, 360, fill=color, width=int(1.6*u))
    d.ellipse((cx-1.4*u, cy+4*u, cx+1.4*u, cy+6.8*u), fill=color)
    d.line((cx, cy+6.5*u, cx, cy+8.4*u), fill=color, width=int(1.3*u))

def icon_shield(d, cx, cy, u, color):
    pts = [(cx, cy-11*u), (cx+9*u, cy-7.5*u), (cx+9*u, cy+2*u),
           (cx+5.7*u, cy+7.5*u), (cx, cy+10.5*u), (cx-5.7*u, cy+7.5*u),
           (cx-9*u, cy+2*u), (cx-9*u, cy-7.5*u)]
    d.line(pts + [pts[0]], fill=color, width=int(1.6*u))
    d.line((cx-4.5*u, cy+1.4*u, cx-1.5*u, cy+4.4*u), fill=color, width=int(1.5*u))
    d.line((cx-1.5*u, cy+4.4*u, cx+4.7*u, cy-2.4*u), fill=color, width=int(1.5*u))

def icon_card(d, cx, cy, u, color):
    d.rounded_rectangle((cx-11*u, cy-7*u, cx+11*u, cy+7*u), radius=3.2*u, outline=color, width=int(1.6*u))
    d.line((cx-7*u, cy-3*u, cx-1*u, cy-3*u), fill=color, width=int(1.5*u))
    d.line((cx-7*u, cy+1*u, cx+5*u, cy+1*u), fill=color, width=int(1.5*u))
    d.ellipse((cx+6*u, cy+3.4*u, cx+8.2*u, cy+5.6*u), fill=color)

def icon_alert(d, cx, cy, u, color):
    pts = [(cx, cy-11*u), (cx+9*u, cy-7.5*u), (cx+9*u, cy+2*u),
           (cx+5.7*u, cy+7.5*u), (cx, cy+10.5*u), (cx-5.7*u, cy+7.5*u),
           (cx-9*u, cy+2*u), (cx-9*u, cy-7.5*u)]
    d.line(pts + [pts[0]], fill=color, width=int(1.6*u))
    d.line((cx, cy-4.5*u, cx, cy+1.2*u), fill=color, width=int(1.7*u))
    d.ellipse((cx-0.9*u, cy+3.3*u, cx+0.9*u, cy+5.1*u), fill=color)

def icon_small_lock(d, cx, cy, u, color):
    d.rounded_rectangle((cx-7*u, cy-1*u, cx+7*u, cy+8*u), radius=2*u, outline=color, width=int(1.4*u))
    d.arc((cx-5*u, cy-8*u, cx+5*u, cy+3*u), 180, 360, fill=color, width=int(1.4*u))

def make_panel():
    W,H=654*U,1008*U
    img=vgrad(W,H,(41,44,52,255),(16,19,26,255))
    img.alpha_composite(glow(W,H,0.08,-0.04,0.76,(255,76,90),105))
    img.alpha_composite(glow(W,H,0.95,1.06,0.48,(210,158,78),36))
    img.putalpha(rounded_mask(W,H,24*U))
    d=ImageDraw.Draw(img)
    d.rounded_rectangle((2*U,2*U,W-2*U,H-2*U), radius=24*U, outline=(170,76,82,215), width=2*U)
    hg(d,30*U,5*U,W-30*U,(255,95,107,205),(238,188,112,200),1*U)
    d.line((W//2-26*U,5*U,W//2+26*U,5*U),fill=(255,92,105,225),width=2*U)
    for x1,y1,x2,y2,x3,y3 in [
        (18*U,18*U,57*U,18*U,18*U,57*U),
        (W-18*U,18*U,W-57*U,18*U,W-18*U,57*U),
        (18*U,H-18*U,57*U,H-18*U,18*U,H-57*U),
        (W-18*U,H-18*U,W-57*U,H-18*U,W-18*U,H-57*U)]:
        d.line((x1,y1,x2,y2),fill=(234,190,120,120),width=2*U)
        d.line((x1,y1,x3,y3),fill=(234,190,120,120),width=2*U)
    # brand
    d.rounded_rectangle((38*U,34*U,80*U,76*U),radius=9*U,fill=(210,20,30,255),outline=(255,116,120,120),width=1*U)
    d.line((41*U,36*U,77*U,36*U),fill=(255,255,255,70),width=1*U)
    d.text((59*U,55*U),'NG',font=bfs(23),fill=(255,255,255,255),anchor='mm')
    x=91*U
    x=spaced(d,x,36*U,'POKER',hfs(14),(245,246,249,255),5*U)
    spaced(d,91*U,54*U,'PRIVATE CLUB',hfs(10),(145,154,168,255),2.1*U)
    # eyebrow
    hg(d,38*U,110*U,64*U,(202,161,98,40),(202,161,98,210),1*U)
    d.text((74*U,103*U),'SECURE ACCOUNT RECOVERY',font=hfs(10),fill=(200,164,110,255))
    # title + subtitle
    d.text((38*U,124*U),'重置密码',font=fs(44),fill=(255,255,255,255))
    sub1='验证账号信息，设置'
    sub2='新的登录密码'
    fsub=fs(18)
    d.text((38*U,182*U),sub1,font=fsub,fill=(188,197,209,255))
    sw=d.textlength(sub1,font=fsub)
    d.text((38*U+sw,182*U),sub2,font=fsub,fill=(215,186,134,255))
    # headline
    y=217*U
    hg(d,38*U,y,W-38*U,(177,132,72,125),(177,132,72,30),1*U)
    d.ellipse((W//2-25*U,y-4*U,W//2+25*U,y+4*U),fill=(255,82,96,65))
    d.line((W//2-23*U,y,W//2+23*U,y),fill=(255,96,107,150),width=1*U)
    # safety at top 766
    sx,sy,sw2,sh=38*U,766*U,576*U,70*U
    safety=vgrad(int(sw2),int(sh),(70,35,39,255),(35,29,35,255))
    safety.putalpha(rounded_mask(int(sw2),int(sh),14*U))
    img.alpha_composite(safety,(sx,sy))
    d.rounded_rectangle((sx,sy,sx+sw2,sy+sh),radius=14*U,outline=(143,73,68,145),width=1*U)
    d.rectangle((sx,sy+15*U,sx+3*U,sy+sh-15*U),fill=(225,139,104,255))
    d.rectangle((sx,sy+15*U,sx+1*U,sy+sh-15*U),fill=(250,155,115,255))
    icon_alert(d,sx+28*U,sy+35*U,2.05*U,(224,174,122,255))
    d.text((sx+50*U,sy+11*U),'安全提醒：请勿使用与其他平台相同密码，',font=fs(15),fill=(224,207,190,255))
    d.text((sx+50*U,sy+36*U),'可降低账号被盗风险！',font=fs(15),fill=(224,207,190,255))
    # footer at top 960
    label='重置成功后请使用新密码登录'
    ff=fs(16)
    tw=d.textlength(label,font=ff)
    total=17*U+8*U+tw
    start=(W-total)//2
    icon_small_lock(d,start+8*U,972*U,1.0*U,(186,155,106,255))
    d.text((start+25*U,960*U),label,font=ff,fill=(169,144,102,255))
    # subtle inner top light
    d.line((30*U,26*U,W-30*U,26*U),fill=(255,255,255,30),width=1*U)
    return img.resize((W//2,H//2),Image.Resampling.LANCZOS)

def make_row(key, cn, en, hint, gold, icon):
    W,H=576*U,109*U
    img=Image.new('RGBA',(W,H),(0,0,0,0)); d=ImageDraw.Draw(img)
    # label
    d.line((0,12*U,15*U,12*U),fill=(216,174,106,180),width=1*U)
    d.text((24*U,24*U),cn,font=fs(21),fill=(240,243,247,255),anchor='ls')
    cnw=d.textlength(cn,font=fs(21))
    d.text((24*U+cnw+10*U,24*U),en,font=hfs(12.5),fill=(142,153,168,255),anchor='ls')
    # row body
    ry=31*U; rh=78*U
    body=vgrad(W,int(rh),(42,50,64,255),(23,30,40,255))
    body.putalpha(rounded_mask(W,int(rh),15*U))
    img.alpha_composite(body,(0,ry))
    d.rounded_rectangle((0,ry,W-1,ry+rh-1),radius=15*U,outline=(70,80,93,255),width=1*U)
    d.line((16*U,ry+1*U,W-16*U,ry+1*U),fill=(255,255,255,26),width=1*U)
    # icon plate
    cx,cy=38*U,70*U
    d.rounded_rectangle((18*U,50*U,58*U,90*U),radius=10*U,fill=(65,52,37,180),outline=(202,163,103,120),width=1*U)
    d.rectangle((20*U,51*U,56*U,52*U),fill=(255,255,255,25))
    if icon=='person': icon_person(d,cx,cy,1.0*U,(209,175,117,255))
    elif icon=='lock': icon_lock(d,cx,cy,1.0*U,(209,175,117,255))
    elif icon=='shield': icon_shield(d,cx,cy,1.0*U,(209,175,117,255))
    else: icon_card(d,cx,cy,1.0*U,(209,175,117,255))
    # hint
    d.text((558*U,70*U),hint,font=fs(18),fill=((199,166,111,255) if gold else (143,154,168,255)),anchor='rm')
    return img.resize((W//2,H//2),Image.Resampling.LANCZOS)

def make_button():
    W,H=576*U,82*U
    img=vgrad(W,H,(255,228,173,255),(185,122,45,255))
    img.putalpha(rounded_mask(W,H,15*U))
    d=ImageDraw.Draw(img)
    d.rounded_rectangle((1*U,1*U,W-1*U,H-1*U),radius=15*U,outline=(145,93,18,85),width=1*U)
    d.line((12*U,6*U,W-12*U,6*U),fill=(255,255,255,90),width=1*U)
    d.line((24*U,8*U,W-24*U,8*U),fill=(255,255,255,25),width=2*U)
    return img.resize((W//2,H//2),Image.Resampling.LANCZOS)

def tex_uuid(name): return str(uuid.uuid5(uuid.NAMESPACE_URL,'ngpoker/v10/reset/texture/'+name))
def sf_uuid(name): return str(uuid.uuid5(uuid.NAMESPACE_URL,'ngpoker/v10/reset/sprite/'+name))

def save_asset(name,img):
    path=OUT/(name+'.png'); path.parent.mkdir(parents=True,exist_ok=True)
    img.save(path,'PNG',optimize=True)
    tu,su=tex_uuid(name),sf_uuid(name)
    meta={'ver':'2.3.7','uuid':tu,'importer':'texture','type':'sprite','wrapMode':'clamp','filterMode':'bilinear',
          'premultiplyAlpha':False,'genMipmaps':False,'packable':True,'width':img.width,'height':img.height,
          'platformSettings':{},'subMetas':{name:{'ver':'1.0.6','uuid':su,'importer':'sprite-frame','rawTextureUuid':tu,
          'trimType':'custom','trimThreshold':1,'rotated':False,'offsetX':0,'offsetY':0,'trimX':0,'trimY':0,
          'width':img.width,'height':img.height,'rawWidth':img.width,'rawHeight':img.height,
          'borderTop':0,'borderBottom':0,'borderLeft':0,'borderRight':0,'subMetas':{}}}}
    (OUT/(name+'.png.meta')).write_text(json.dumps(meta,ensure_ascii=False,indent=2),'utf-8')
    d=LIB/tu[:2]; d.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(path,d/(tu+'.png'))
    (d/(tu+'.json')).write_text(json.dumps({'__type__':'cc.Texture2D','content':'0,9729,9729,33071,33071,0,0,1'}),'utf-8')
    sd=LIB/su[:2]; sd.mkdir(parents=True,exist_ok=True)
    (sd/(su+'.json')).write_text(json.dumps({'__type__':'cc.SpriteFrame','content':{'name':name,'texture':tu,'atlas':'',
      'rect':[0,0,img.width,img.height],'offset':[0,0],'originalSize':[img.width,img.height],'capInsets':[0,0,0,0]}},ensure_ascii=False),'utf-8')
    return su,img.size

assets={}
assets['reset_panel']=make_panel()
assets['reset_row_account']=make_row('account','账号','ACCOUNT','登录账号',False,'person')
assets['reset_row_new']=make_row('new','新密码','NEW PASSWORD','6–32 位',True,'lock')
assets['reset_row_confirm']=make_row('confirm','确认密码','CONFIRM','需与上方一致',False,'shield')
assets['reset_row_trade']=make_row('trade','交易密码','TRADE PASSWORD','身份核验',True,'card')
assets['reset_button']=make_button()
sf={}; sizes={}
for k,v in assets.items(): sf[k],sizes[k]=save_asset(k,v)

# ---------- prefab ----------
p=json.loads(PREFAB.read_text('utf-8'))
def find_by_name(name):
    for o in p:
        if isinstance(o,dict) and o.get('_name')==name: return o
    raise KeyError(name)
def child(n,name):
    for r in n.get('_children',[]):
        c=p[r['__id__']]
        if c.get('_name')==name: return c
    raise KeyError(str(n.get('_name'))+'/'+name)
def comp(n,typ):
    for r in n.get('_components',[]):
        c=p[r['__id__']]
        if c.get('__type__')==typ: return c
    raise KeyError(str(n.get('_name'))+' '+typ)
def size(n,w,h): n['_contentSize']={'__type__':'cc.Size','width':w,'height':h}
def pos(n,x,y):
    a=n['_trs']['array']; a[0]=x; a[1]=y; n['_trs']['array']=a
def anchor(n,x,y): n['_anchorPoint']={'__type__':'cc.Vec2','x':x,'y':y}
def sprite(n,key,enabled=True):
    s=comp(n,'cc.Sprite'); s['_spriteFrame']={'__uuid__':sf[key]}; s['_sizeMode']=0; s['_enabled']=enabled
def label(n,txt,sz,lh,col,h=1,font_uuid=FONT_UUID,system=False):
    n['_active']=True
    l=comp(n,'cc.Label'); l['_enabled']=True; l['_string']=txt; l['_N$string']=txt
    l['_fontSize']=sz; l['_lineHeight']=lh
    if system:
        l['_N$file']=None; l['_isSystemFontUsed']=True; l['_N$fontFamily']='Arial'
    else:
        l['_N$file']={'__uuid__':font_uuid}; l['_isSystemFontUsed']=False
    l['_N$horizontalAlign']=0 if h==0 else 1 if h==1 else 2
    l['_N$verticalAlign']=1; l['_N$overflow']=1; l['_enableWrapText']=False
    n['_color']={'__type__':'cc.Color','r':col[0],'g':col[1],'b':col[2],'a':col[3]}
    n['_opacity']=255
def widget(n,**kw):
    w=comp(n,'cc.Widget')
    for k,v in kw.items(): w['_'+k]=v

root=find_by_name('重置密码弹窗'); size(root,750,1624); root['_opacity']=255
mask=child(root,'遮罩'); size(mask,750,1624); mask['_opacity']=255; widget(mask,alignFlags=45,left=0,right=0,top=0,bottom=0,enabled=True); sprite(mask,'register_mask') if 'register_mask' in sf else None
# mask uses existing register_mask uuid directly
mask_spr=comp(mask,'cc.Sprite'); mask_spr['_spriteFrame']={'__uuid__':'b9b1e4fb-af88-55e8-9e6e-0ce9a04e6f66'} # placeholder replaced below
# resolve actual register_mask via existing prefab sprite frame uuid
for i,o in enumerate(p):
    if isinstance(o,dict) and o.get('_name')=='遮罩' and i!=p.index(mask):
        pass
# register mask uuid from current mask sprite before overwrite is not reliable; use known lookup from register children
register_mask_sf=None
for i,o in enumerate(p):
    if isinstance(o,dict) and o.get('_name')=='注册资料框':
        # find 遮罩? not child. use uuid known from assets meta later
        pass
# known from register: mask sprite uuid is in prefab; fetch by name '遮罩' before overwrite is same node, now overwritten.
# Use asset meta lookup instead
import re
mm=json.loads((OUT/'register_mask.png.meta').read_text('utf-8'))
register_mask_sf=mm['subMetas']['register_mask']['uuid']
comp(mask,'cc.Sprite')['_spriteFrame']={'__uuid__':register_mask_sf}

card=find_by_name('重置资料框'); size(card,654,1008); card['_opacity']=255; pos(card,0,8); anchor(card,0.5,0.5)
widget(card,alignFlags=18,left=0,right=0,top=0,bottom=0,horizontalCenter=0,verticalCenter=8,originalWidth=654,originalHeight=1008,enabled=True)
sprite(card,'reset_panel')
# hide baked-over old header art
for nm in ('徽章','标题','副标题','装饰线','安全提示'):
    try: child(card,nm)['_active']=False
    except KeyError: pass

fields=[('账号','reset_row_account',201.5,'中文、英文或数字','请输入账号'),
        ('新密码','reset_row_new',72.5,'请设置新的登录密码','请设置新的登录密码'),
        ('确认密码','reset_row_confirm',-56.5,'请再次输入新密码','请再次输入新密码'),
        ('交易密码','reset_row_trade',-185.5,'请输入交易密码','请输入交易密码')]
for name,asset,y,ph,ph2 in fields:
    f=child(card,name); f['_active']=True; size(f,576,109); pos(f,0,y); anchor(f,0.5,0.5)
    try:
        w=comp(f,'cc.Widget'); w['_enabled']=False
    except KeyError: pass
    sprite(f,asset)
    for nm in ('字段名称','分割线'):
        try: child(f,nm)['_active']=False
        except KeyError: pass
    inp=child(f,'输入'); size(inp,480,78); pos(inp,0,-15.5); anchor(inp,0.5,0.5)
    txt=child(inp,'TEXT_LABEL'); txt['_active']=True; size(txt,480,78); pos(txt,-215,0); anchor(txt,0,0.5)
    label(txt,'',26,32,(255,255,254,255),0)
    pl=child(inp,'PLACEHOLDER_LABEL'); pl['_active']=True; size(pl,480,78); pos(pl,-215,0); anchor(pl,0,0.5)
    label(pl,ph,24,30,(183,194,209,255),0)
    # editbox font size stays inherited; text labels drive rendering
    eb=comp(inp,'cc.EditBox')
    if '_N$fontSize' in eb: eb['_N$fontSize']=26

close=child(card,'关闭重置'); close['_active']=True; size(close,48,48); pos(close,264,445); anchor(close,0.5,0.5)
try: comp(close,'cc.Widget')['_enabled']=False
except KeyError: pass
try: child(close,'关闭图标')['_active']=False
except KeyError: pass
art=child(card,'关闭美术'); art['_active']=True; size(art,48,48); pos(art,264,445); anchor(art,0.5,0.5)
# use register close sprite uuid; look it up via asset meta
cm=json.loads((OUT/'register_close.png.meta').read_text('utf-8'))
comp(art,'cc.Sprite')['_spriteFrame']={'__uuid__':cm['subMetas']['register_close']['uuid']}

btn=child(card,'确认修改'); btn['_active']=True; size(btn,576,82); pos(btn,0,-397); anchor(btn,0.5,0.5)
try: comp(btn,'cc.Widget')['_enabled']=False
except KeyError: pass
sprite(btn,'reset_button')
bl=child(btn,'确认注册文字'); bl['_active']=True; size(bl,500,60); pos(bl,0,0); anchor(bl,0.5,0.5)
label(bl,'确认修改',32,38,(43,23,3,255),1)

PREFAB.write_text(json.dumps(p,ensure_ascii=False,separators=(',',':')),'utf-8')
prefab_uuid='8b8c1ea7-5863-4d51-a8aa-08a1959d80c7'
d=LIB/prefab_uuid[:2]; d.mkdir(parents=True,exist_ok=True)
shutil.copyfile(PREFAB,d/(prefab_uuid+'.json'))
print('assets:',len(assets))
for k,v in sf.items(): print(k,v,sizes[k])
print('prefab patched')
