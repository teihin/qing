# -*- coding: utf-8 -*-
"""按 panelMain.prefab 实际字段在 750x1624 运行时画布上合成大厅预览，用于 1:1 核对。"""
import json, os, glob, math
from PIL import Image, ImageDraw, ImageFont, ImageOps
ROOT="/Volumes/SSD/qing"
P=json.load(open(os.path.join(ROOT,"assets/resources/UI/panelMain.prefab")))
W,H=750,1624
DESIGN=Image.open("/tmp/lob50/design750.png").convert("RGB")
FONT_M="/System/Library/Fonts/STHeiti Medium.ttc"
FONT_L="/System/Library/Fonts/STHeiti Light.ttc"
# uuid -> png path (lobby assets)
UU={}
for mf in glob.glob(os.path.join(ROOT,"assets/V10/02-大厅/*.meta")):
    m=json.load(open(mf))
    p=mf[:-5]
    for sm in m.get("subMetas",{}).values():
        UU[sm["uuid"]]=p
IMG_CACHE={}
def load_img(path):
    if path not in IMG_CACHE: IMG_CACHE[path]=Image.open(path).convert("RGBA")
    return IMG_CACHE[path]
def cid(c): return c['__id__'] if isinstance(c,dict) else c
def comp(i,t):
    for c in P[i].get('_components',[]):
        d=P[cid(c)]
        if d.get('__type__','').split('/')[-1]==t: return d
    return None
def comps(i,t):
    out=[]
    for c in P[i].get('_components',[]):
        d=P[cid(c)]
        if d.get('__type__','').split('/')[-1]==t: out.append(d)
    return out
def screen_rect(i,parent_rect):
    """parent_rect=(x0,y0,x1,y1) in screen(top-left y-down)."""
    n=P[i]; w=float(n['_contentSize']['width']); h=float(n['_contentSize']['height'])
    ax=n['_anchorPoint']['x']; ay=n['_anchorPoint']['y']
    wg=comp(i,'cc.Widget')
    if wg is not None and wg.get('_enabled',True):
        fl=wg.get('_alignFlags',0)
        px0,py0,px1,py1=parent_rect; pw=px1-px0; ph=py1-py0
        L=wg.get('_left',0); R=wg.get('_right',0); T=wg.get('_top',0); B=wg.get('_bottom',0)
        hasL=bool(fl&8); hasR=bool(fl&32); hasT=bool(fl&1); hasB=bool(fl&4)
        if hasL and hasR:
            x0=px0+L; x1=px1-R; w=x1-x0
        elif hasL:
            x0=px0+L; x1=x0+w
        elif hasR:
            x1=px1-R; x0=x1-w
        else:
            x0=(px0+px1-w)/2; x1=x0+w
        if hasT and hasB:
            y0=py0+T; y1=py1-B; h=y1-y0
        elif hasT:
            y0=py0+T; y1=y0+h
        elif hasB:
            y1=py1-B; y0=y1-h
        else:
            y0=(py0+py1-h)/2; y1=y0+h
        return (x0,y0,x1,y1)
    # relative to parent origin
    px0,py0,px1,py1=parent_rect
    p=P[cid(n['_parent'])] if 'parent' in n else None
    # parent handled by caller via parent_origin passed? We use stored global from recursion instead.
    return None

def rect_with_parent(i,parent_rect,parent_origin):
    n=P[i]; w=float(n['_contentSize']['width']); h=float(n['_contentSize']['height'])
    ax=n['_anchorPoint']['x']; ay=n['_anchorPoint']['y']
    wg=comp(i,'cc.Widget')
    if wg is not None and wg.get('_enabled',True):
        fl=wg.get('_alignFlags',0)
        px0,py0,px1,py1=parent_rect; pw=px1-px0; ph=py1-py0
        L=wg.get('_left',0); R=wg.get('_right',0); T=wg.get('_top',0); B=wg.get('_bottom',0)
        hasL=bool(fl&8); hasR=bool(fl&32); hasT=bool(fl&1); hasB=bool(fl&4)
        if hasL and hasR: x0=px0+L; x1=px1-R; w=x1-x0
        elif hasL: x0=px0+L; x1=x0+w
        elif hasR: x1=px1-R; x0=x1-w
        else: x0=(px0+px1-w)/2; x1=x0+w
        if hasT and hasB: y0=py0+T; y1=py1-B; h=y1-y0
        elif hasT: y0=py0+T; y1=y0+h
        elif hasB: y1=py1-B; y0=y1-h
        else: y0=(py0+py1-h)/2; y1=y0+h
        return (x0,y0,x1,y1)
    # node origin in parent coords
    x=n['_trs']['array'][0]; y=n['_trs']['array'][1]
    ox=parent_origin[0]+x; oy=parent_origin[1]-y
    return (ox-ax*w, oy-(1-ay)*h, ox+(1-ax)*w, oy+ay*h)

def draw_node(i,parent_rect,parent_origin,out):
    n=P[i]
    if not n.get('_active',True): return
    r=rect_with_parent(i,parent_rect,parent_origin)
    ax=n['_anchorPoint']['x']; ay=n['_anchorPoint']['y']
    x0,y0,x1,y1=r
    origin=(x0+ax*(x1-x0), y0+(1-ay)*(y1-y0))
    w=x1-x0; h=y1-y0
    # Sprite
    sp=comp(i,'cc.Sprite')
    if sp is not None and sp.get('_enabled',True):
        sf=sp.get('_spriteFrame')
        if sf and sf.get('__uuid__') in UU:
            im=load_img(UU[sf['__uuid__']])
            tw=max(1,int(round(w))); th=max(1,int(round(h)))
            im2=im.resize((tw,th),Image.LANCZOS)
            pos=(int(round(x0)),int(round(y0)))
            if im2.width>0 and im2.height>0:
                tmp=Image.new('RGBA',out.size,(0,0,0,0))
                tmp.paste(im2,pos)
                out.alpha_composite(tmp)
    # Label
    lb=comp(i,'cc.Label')
    if lb is not None and lb.get('_enabled',True):
        txt=str(lb.get('_string',''))
        if txt:
            fs=int(round(float(lb.get('_fontSize',20))))
            font_path=FONT_L if fs<=22 else FONT_M
            try: font=ImageFont.truetype(font_path,fs)
            except Exception: font=ImageFont.load_default()
            col=n.get('_color',{'r':255,'g':255,'b':255})
            col=(int(col.get('r',255)),int(col.get('g',255)),int(col.get('b',255)),255)
            dr=ImageDraw.Draw(out)
            lines=txt.split('\n')
            lh=float(lb.get('_lineHeight',fs+2))
            total_h=lh*len(lines)
            align=lb.get('_N$horizontalAlign',1)
            cx=(x0+x1)/2 if align==1 else (x0 if align==0 else x1)
            top=(y0+y1)/2 - total_h/2
            for li,line in enumerate(lines):
                bb=dr.textbbox((0,0),line,font=font)
                tw=bb[2]-bb[0]; th=bb[3]-bb[1]
                if align==1: tx=cx-tw/2
                elif align==0: tx=x0
                else: tx=x1-tw
                ty=top + li*lh + (lh-th)/2 - bb[1]
                dr.text((tx,ty),line,font=font,fill=col)
    for c in n.get('_children',[]):
        draw_node(cid(c),r,origin,out)

# background + root tree（Down 导航移到房间卡片之上单独绘制，保证透明抠图后的筹码/徽章/玻璃条正确遮挡卡片）
import os as _os
DEMO=_os.environ.get("LOBBY_DEMO","0")=="1"
out=Image.new('RGBA',(W,H),(0,0,0,255))
root_rect=(0,0,W,H); root_origin=(W/2,H/2)
_SKIP={1567}
_orig_draw_node=draw_node
def draw_node(i,parent_rect,parent_origin,out,skip=None):
    if (skip and i in skip) or i in _SKIP: return
    n=P[i]
    if not n.get('_active',True): return
    r=rect_with_parent(i,parent_rect,parent_origin)
    ax=n['_anchorPoint']['x']; ay=n['_anchorPoint']['y']
    x0,y0,x1,y1=r
    origin=(x0+ax*(x1-x0), y0+(1-ay)*(y1-y0))
    w=x1-x0; h=y1-y0
    sp=comp(i,'cc.Sprite')
    if sp is not None and sp.get('_enabled',True):
        sf=sp.get('_spriteFrame')
        if sf and sf.get('__uuid__') in UU:
            im=load_img(UU[sf['__uuid__']]); tw=max(1,int(round(w))); th=max(1,int(round(h)))
            im2=im.resize((tw,th),Image.LANCZOS); pos=(int(round(x0)),int(round(y0)))
            if im2.width>0 and im2.height>0:
                tmp=Image.new('RGBA',out.size,(0,0,0,0)); tmp.paste(im2,pos); out.alpha_composite(tmp)
    lb=comp(i,'cc.Label')
    if lb is not None and lb.get('_enabled',True):
        txt=str(lb.get('_string',''))
        if txt:
            fs=int(round(float(lb.get('_fontSize',20))))
            font_path=FONT_L if fs<=22 else FONT_M
            try: font=ImageFont.truetype(font_path,fs)
            except Exception: font=ImageFont.load_default()
            col=n.get('_color',{'r':255,'g':255,'b':255})
            col=(int(col.get('r',255)),int(col.get('g',255)),int(col.get('b',255)),255)
            dr=ImageDraw.Draw(out); lines=txt.split('\n'); lh=float(lb.get('_lineHeight',fs+2)); total_h=lh*len(lines)
            align=lb.get('_N$horizontalAlign',1)
            cx=(x0+x1)/2 if align==1 else (x0 if align==0 else x1)
            top=(y0+y1)/2-total_h/2
            for li,line in enumerate(lines):
                bb=dr.textbbox((0,0),line,font=font); tw=bb[2]-bb[0]; th=bb[3]-bb[1]
                if align==1: tx=cx-tw/2
                elif align==0: tx=x0
                else: tx=x1-tw
                ty=top+li*lh+(lh-th)/2-bb[1]
                dr.text((tx,ty),line,font=font,fill=col)
    for c in n.get('_children',[]):
        draw_node(cid(c),r,origin,out)
draw_node(1,root_rect,root_origin,out)

# ---- 4 张房间卡片（模板字段直接读取） ----
card_i=156
def child_of(i,name):
    for c in P[i].get('_children',[]):
        j=cid(c)
        if P[j]['_name']==name: return j
    return None
def card_child(name, parent=None):
    return child_of(card_i if parent is None else parent, name)
def draw_sprite_at(i,cx,cy,out):
    n=P[i]; w=float(n['_contentSize']['width']); h=float(n['_contentSize']['height'])
    sp=comp(i,'cc.Sprite')
    if sp is None or not sp.get('_enabled',True): return
    sf=sp.get('_spriteFrame')
    if not sf or sf.get('__uuid__') not in UU: return
    im=load_img(UU[sf['__uuid__']]).resize((max(1,int(round(w))),max(1,int(round(h)))),Image.LANCZOS)
    a=P[i]['_trs']['array']; ax=n['_anchorPoint']['x']; ay=n['_anchorPoint']['y']
    px=cx+a[0]+ax*w-w*ax; py=cy-a[1]
    # rect top-left: origin=(cx+x, cy-y); top-left=origin - (ax*w, (1-ay)*h)
    ox=cx+a[0]; oy=cy-a[1]
    tl=(int(round(ox-ax*w)),int(round(oy-(1-ay)*h)))
    tmp=Image.new('RGBA',out.size,(0,0,0,0)); tmp.paste(im,tl); out.alpha_composite(tmp)

def draw_label_at(i,cx,cy,out,string=None):
    n=P[i]; lb=comp(i,'cc.Label')
    if lb is None or not lb.get('_enabled',True): return
    txt=string if string is not None else str(lb.get('_string',''))
    if not txt: return
    w=float(n['_contentSize']['width']); h=float(n['_contentSize']['height'])
    a=P[i]['_trs']['array']; ax=n['_anchorPoint']['x']; ay=n['_anchorPoint']['y']
    ox=cx+a[0]; oy=cy-a[1]
    x0=ox-ax*w; x1=x0+w; y0=oy-(1-ay)*h; y1=y0+h
    fs=int(round(float(lb.get('_fontSize',20)))); lh=float(lb.get('_lineHeight',fs+2))
    font=ImageFont.truetype(FONT_L if fs<=22 else FONT_M,fs)
    col=n.get('_color',{'r':255,'g':255,'b':255}); col=(col.get('r',255),col.get('g',255),col.get('b',255),255)
    dr=ImageDraw.Draw(out); lines=txt.split('\n'); total=lh*len(lines)
    align=lb.get('_N$horizontalAlign',1)
    top=(y0+y1)/2-total/2
    for li,line in enumerate(lines):
        bb=dr.textbbox((0,0),line,font=font); tw=bb[2]-bb[0]; th=bb[3]-bb[1]
        if align==1: tx=(x0+x1)/2-tw/2
        elif align==0: tx=x0
        else: tx=x1-tw
        ty=top+li*lh+(lh-th)/2-bb[1]
        dr.text((tx,ty),line,font=font,fill=col)

def render_card(origin, data, out):
    ox,oy=origin; cx=ox+177.5; cy=oy+200.5
    draw_sprite_at(card_i,cx,cy,out)  # card bg
    # 房间号
    draw_label_at(card_child('房间号'),cx,cy,out,data['room'])
    # 底皮底+底皮
    draw_sprite_at(card_child('底皮底'),cx,cy,out)
    draw_label_at(card_child('底皮'),cx,cy,out,data['pi'])
    draw_label_at(card_child('时长人数'),cx,cy,out,data['time'])
    draw_label_at(card_child('玩法'),cx,cy,out,data['play'])
    draw_label_at(card_child('剩余'),cx,cy,out,data['remain'])
    # 状态
    st_i=card_child('状态_'+data['status_key'])
    draw_sprite_at(st_i,cx,cy,out)
    draw_label_at(card_child('状态文字'),cx,cy,out,data['status_text'])
    # 槽位
    slot_xy=[(-138.5,137.5),(-138.5,36.5),(-138.5,-50.0),(-138.5,-134.5),
             (139.0,137.5),(139.0,37.5),(139.0,-50.0),(139.0,-136.5)]
    for s in range(8):
        sx=cx+slot_xy[s][0]; sy=cy-slot_xy[s][1]
        if data['players'][s] is None:
            # 空位图标
            sl=card_child('玩家'+str(s+1)); emp=card_child('空位图标',sl)
            draw_sprite_at(emp,sx,sy,out)
        else:
            # 设计稿圆形头像裁剪占位 + 头像环
            pdata=data['players'][s]
            ph=DESIGN.crop((pdata[0]-27,pdata[1]-27,pdata[0]+27,pdata[1]+27)).resize((44,44),Image.LANCZOS).convert('RGBA')
            mask=Image.new('L',(44,44),0); ImageDraw.Draw(mask).ellipse((0,0,43,43),fill=255)
            tmp=Image.new('RGBA',(W,H),(0,0,0,0)); tmp.paste(ph,(int(sx-22),int(sy-22)),mask); out.alpha_composite(tmp)
            # 头像环
            sl=card_child('玩家'+str(s+1)); ring=card_child('头像环',sl)
            draw_sprite_at(ring,sx,sy,out)
            # 名字
            nl=card_child('名字',sl)
            # 临时替换文本
            lb=comp(nl,'cc.Label'); old=lb.get('_string'); lb['_string']=pdata[2]
            draw_label_at(nl,sx,sy,out); lb['_string']=old

# 采样设计上的头像与名字位置（card1/2/3/4）
# 用设计稿中的实际位置来自动用作预览占位
card_data=[
 dict(origin=(15,477),room='876819',pi='20皮',time='30分钟 · 2/8人',play='标准局\n可休\n地九王',remain='剩余 9962分钟',status_key='进行中',status_text='进行中',
      players=[None,None,None,(15+38.5,477+335,'归鹤鸣'),None,(15+316.5,477+163,'暮烟疏雨之...'),None,None]),
 dict(origin=(380,477),room='369789',pi='20皮',time='30分钟 · 4/8人',play='标准局\n可休\n地九王',remain='剩余 9977分钟',status_key='进行中',status_text='进行中',
      players=[None,(380+39,477+164,'洁子霖'),None,None,(380+316.5,477+63,'陆野竹'),None,None,(380+316.5,477+250.5,'欲望失宠')]),
 dict(origin=(15,890),room='493690',pi='20皮',time='30分钟 · 4/8人',play='标准局\n可休\n地九王',remain='剩余 9989分钟',status_key='进行中',status_text='进行中',
      players=[(15+39,890+63,'陆青雷'),None,None,(15+38.5,890+335,'沉沉'),(15+316.5,890+63,'月色朦胧'),None,None,None]),
 dict(origin=(380,890),room='820410',pi='20皮',time='30分钟 · 3/8人',play='标准局\n可休\n地九王',remain='剩余 9999分钟',status_key='等待中',status_text='等待中',
      players=[None,(380+39,890+164,'不羁的风'),None,None,None,(380+316.5,890+163,'德高望重'),None,(380+316.5,890+337,'清欢')]),
]
if DEMO:
    card_data=card_data+[
     dict(origin=(15,1303),room='383356',pi='1皮',time='30分钟 · 3/8人',play='标准局\n可休\n地九王',remain='剩余 9983分钟',status_key='进行中',status_text='进行中',players=[None]*8),
     dict(origin=(380,1303),room='615702',pi='1皮',time='30分钟 · 4/8人',play='标准局\n可休\n地九王',remain='剩余 9995分钟',status_key='进行中',status_text='进行中',players=[None]*8),
    ]
cards=Image.new('RGBA',(W,H),(0,0,0,0))
for cd in card_data: render_card(cd['origin'],cd,cards)
# 裁剪到房间列表 view 矩形（底边 = 当前 Widget bottom 139 -> 屏幕 y=1485）
list_rect=rect_with_parent(147,root_rect,root_origin)
clipmask=Image.new('L',(W,H),0)
ImageDraw.Draw(clipmask).rectangle((0,int(round(list_rect[1])),W,int(round(list_rect[3]))),fill=255)
from PIL import ImageChops
cards.putalpha(ImageChops.multiply(cards.getchannel('A'),clipmask))
out.alpha_composite(cards)
# 最后按真实节点层级绘制 Down（底部导航 RGBA 覆盖在卡片之上）
_SKIP.discard(1567)
draw_node(1567,root_rect,root_origin,out)

out.convert("RGB").save("/tmp/lob50/preview_demo.png" if DEMO else "/tmp/lob50/preview.png")
# side by side
comp_img=Image.new("RGB",(W*2+10,H),(30,30,30))
comp_img.paste(DESIGN,(0,0)); comp_img.paste(out.convert("RGB"),(W+10,0))
comp_img.save("/tmp/lob50/preview_demo_vs_design.png" if DEMO else "/tmp/lob50/preview_vs_design.png")
print("rendered")
