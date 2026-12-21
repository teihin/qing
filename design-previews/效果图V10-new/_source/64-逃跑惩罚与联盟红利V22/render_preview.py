# -*- coding: utf-8 -*-
import json, os, glob
from PIL import Image, ImageDraw, ImageFont, ImageFilter
ROOT='/Volumes/SSD/qing'
D='assets/V10/64-逃跑惩罚与联盟红利V22'
# build sf uuid -> png
SFMAP={}
for meta in glob.glob(os.path.join(ROOT,D,'*.png.meta')):
    m=json.load(open(meta))
    for k,v in m.get('subMetas',{}).items():
        SFMAP[v['uuid']]=meta[:-5]
FONT_CACHE={}
def font(px,bold=False):
    key=(px,bold)
    if key not in FONT_CACHE:
        try: FONT_CACHE[key]=ImageFont.truetype(os.path.join(ROOT,'assets/font/PingFF.ttf'),px)
        except Exception: FONT_CACHE[key]=ImageFont.load_default()
    return FONT_CACHE[key]
def color_tuple(n):
    c=n.get('_color') or {}
    return (c.get('r',255),c.get('g',255),c.get('b',255),c.get('a',255))
def get_comp(d,n,typ):
    for c in n.get('_components',[]):
        o=d[c['__id__']]
        if o.get('__type__')==typ: return o
    return None
def render(d, root_idx, canvas, parent_anchor=None, overrides=None, debug=False):
    # root center at canvas center
    if parent_anchor is None:
        parent_anchor=(canvas.width/2, canvas.height/2)
    def rec(idx, anchor_screen, inherited_alpha=1.0):
        n=d[idx]
        if not n.get('_active',True): return
        if idx==root_idx:
            # root centered on canvas
            cx,cy=canvas.width/2,canvas.height/2
            ax,ay=n['_anchorPoint']['x'],n['_anchorPoint']['y']
        else:
            trs=n['_trs']['array']; ax,ay=n['_anchorPoint']['x'],n['_anchorPoint']['y']
            aw,ah=anchor_screen
            cx=aw+trs[0]; cy=ah-trs[1]
        w=n['_contentSize']['width']; h=n['_contentSize']['height']
        left=cx-ax*w; top=cy-(1-ay)*h
        # own components
        sp=get_comp(d,n,'cc.Sprite')
        if sp and sp.get('_enabled',True) and sp.get('_spriteFrame'):
            u=sp['_spriteFrame'].get('__uuid__')
            path=SFMAP.get(u)
            if path and os.path.exists(path):
                im=Image.open(path).convert('RGBA')
                tw,th=max(1,int(round(w))),max(1,int(round(h)))
                if im.size!=(tw,th): im=im.resize((tw,th),Image.LANCZOS)
                canvas.alpha_composite(im,(int(round(left)),int(round(top))))
        lb=get_comp(d,n,'cc.Label')
        if lb and lb.get('_enabled',True):
            txt=lb.get('_string','')
            if overrides and idx in overrides: txt=overrides[idx]
            if txt:
                fs=int(lb.get('_fontSize',24)); lh=lb.get('_lineHeight',int(fs*1.2))
                col=color_tuple(n)
                f=font(fs)
                # use label outline comp
                ol=get_comp(d,n,'cc.LabelOutline')
                sh=get_comp(d,n,'cc.LabelShadow')
                tmp=Image.new('RGBA',(canvas.width,canvas.height),(0,0,0,0)); td=ImageDraw.Draw(tmp)
                align=lb.get('_N$horizontalAlign',1)
                # draw text horizontally
                try: tw=td.textlength(txt,font=f)
                except Exception: tw=len(txt)*fs
                if align==0: tx=left
                elif align==1: tx=cx-tw/2
                else: tx=left+w-tw
                ty=cy-lh/2
                if sh:
                    sc=sh['_color']; off=sh['_offset']
                    shim=Image.new('RGBA',(canvas.width,canvas.height),(0,0,0,0)); sd=ImageDraw.Draw(shim)
                    sd.text((tx+off['x'],ty+off['y']),txt,font=f,fill=(sc['r'],sc['g'],sc['b'],sc['a']))
                    shim=shim.filter(ImageFilter.GaussianBlur(max(0.3,sh.get('_blur',1)*0.5)))
                    canvas.alpha_composite(shim)
                if ol:
                    oc=ol['_color']; wd=max(1,int(round(ol.get('_width',1))))
                    for dx in range(-wd,wd+1):
                        for dy in range(-wd,wd+1):
                            if dx or dy: td.text((tx+dx,ty+dy),txt,font=f,fill=(oc['r'],oc['g'],oc['b'],oc['a']))
                td.text((tx,ty),txt,font=f,fill=(col[0],col[1],col[2],255))
                canvas.alpha_composite(tmp)
        # children
        for ch in n.get('_children',[]):
            rec(ch['__id__'],(cx,cy))
    rec(root_idx,(canvas.width/2,canvas.height/2))
    return canvas

def render_panel(prefab_path,out_path,bg=(0,0,0,255)):
    d=json.load(open(prefab_path)); c=Image.new('RGBA',(750,1624),bg)
    render(d,1,c)
    c.convert('RGB').save(out_path); return c
if __name__=='__main__':
    render_panel(os.path.join(ROOT,'assets/resources/UI/panelEscapePenalty.prefab'),'/tmp/v22/prev_escape.png')
    render_panel(os.path.join(ROOT,'assets/resources/UI/panelQuotaGrantRecord.prefab'),'/tmp/v22/prev_quota.png')
    render_panel(os.path.join(ROOT,'assets/resources/UI/panelUnionHongli.prefab'),'/tmp/v22/prev_union.png')
    print('rendered')
