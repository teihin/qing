# -*- coding: utf-8 -*-
import json, os
from PIL import Image, ImageDraw, ImageFont
ROOT='/Volumes/SSD/qing'
d=json.load(open(ROOT+'/assets/resources/UI/panelGameView.prefab'))
def node(name,parent=None):
    for i,o in enumerate(d):
        if isinstance(o,dict) and o.get('__type__')=='cc.Node' and o.get('_name')==name:
            if parent is None or o.get('_parent',{}).get('__id__')==parent: return i
    raise KeyError(name)
root=node('翻牌确认弹窗'); panel=node('面板',root); bg=node('面板底图',panel); msg=node('msg',panel)
def comp(n,typ):
    for c in d[n]['_components']:
        cp=d[c['__id__']]
        if cp.get('__type__')==typ: return cp
    return None
lb=comp(msg,'cc.Label'); sp=comp(bg,'cc.Sprite')
sfuuid=sp['_spriteFrame']['__uuid__']; PNG=ROOT+'/assets/V10/66-翻牌确认弹窗V24/flip_confirm_popup_bg_v24.png'
def font(px): return ImageFont.truetype(ROOT+'/assets/font/PingFF.ttf',px)
def draw_popup(canvas, cx, cy, text, scale=1.0):
    W=panel_w=d[panel]['_contentSize']['width']; H=d[panel]['_contentSize']['height']
    im=Image.open(PNG).convert('RGBA').resize((int(round(W)),int(round(H))),Image.LANCZOS)
    canvas.alpha_composite(im,(int(round(cx-W/2)),int(round(cy-H/2))))
    fs=int(lb['_fontSize']); lh=int(lb['_lineHeight']); boxw=int(d[msg]['_contentSize']['width'])
    f=font(fs); my=cy-d[msg]['_trs']['array'][1]
    # greedy wrap
    lines=[]; cur=''
    for ch in text:
        if f.getlength(cur+ch)>boxw and cur: lines.append(cur); cur=ch
        else: cur+=ch
    if cur: lines.append(cur)
    dr=ImageDraw.Draw(canvas); col=(245,245,245,255)
    total=lh*len(lines); y0=my-total/2 + (lh-fs)/2 - 2
    for i,line in enumerate(lines):
        tw=f.getlength(line); dr.text((cx-tw/2, y0+i*lh), line, font=f, fill=col)
def render(w,h,text,bgcol=(11,19,28,255)):
    c=Image.new('RGBA',(w,h),bgcol)
    scrim=Image.new('RGBA',(w,h),(0,10,22,int(255*190/255)))
    c.alpha_composite(scrim)
    draw_popup(c,w/2,h/2,text)
    return c
if __name__=='__main__':
    for w,h,t,out in [(750,1624,'确认消耗500钻石翻开本局所有牌吗？','/tmp/flip/prev_1624.png'),
                      (750,1334,'确认消耗500钻石翻开本局所有牌吗？','/tmp/flip/prev_1334.png'),
                      (750,1624,'确认翻开本局所有牌吗？','/tmp/flip/prev_free.png')]:
        c=render(w,h,t); c.convert('RGB').save(out)
    # closeup 2x and side-by-side source crop
    c=render(750,1624,'确认消耗500钻石翻开本局所有牌吗？')
    box=(int(375-330),int(812-230),int(375+330),int(812+230))
    cl=c.crop(box).convert('RGB').resize((660*2,460*2),Image.LANCZOS); cl.save('/tmp/flip/prev_closeup.png')
    src=Image.open('/tmp/flip/src.jpg').convert('RGB').crop((425-340,924-237,425+340,924+237)).resize((660*2,460*2),Image.LANCZOS)
    cmp=Image.new('RGB',(660*2*2+20,460*2),(20,20,20)); cmp.paste(src,(0,0)); cmp.paste(cl,(660*2+20,0)); cmp.save('/tmp/flip/compare.jpg',quality=93)
    print('rendered')
