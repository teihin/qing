# -*- coding: utf-8 -*-
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from render_previews_v10 import *
from PIL import Image, ImageDraw, ImageFont
cv = Image.open('/tmp/batch42/prev_2_exchange.png').convert('RGBA')
card_off = Image.open(os.path.join(ROOT,'assets/V10/07-弹窗/ex_card.png')).convert('RGBA').resize((152,163), Image.LANCZOS)
card_sel = Image.open(os.path.join(ROOT,'assets/V10/07-弹窗/ex_card_sel.png')).convert('RGBA').resize((152,163), Image.LANCZOS)
gem = Image.open(os.path.join(ROOT,'assets/V10/07-弹窗/gem_diamond.png')).convert('RGBA').resize((76,61), Image.LANCZOS)
fontpath = os.path.join(ROOT,'assets/font/PingFF.ttf')
vals=[100,200,500,1000,2000,5000,10000,20000]
for i,v in enumerate(vals):
    col=i%4; row=i//4
    cx=135+166*col; cy=723+179*row
    base=card_sel if i==0 else card_off
    cv.alpha_composite(base,(cx-76,cy-82))
    cv.alpha_composite(gem,(cx-38,cy-23-30))
    s=str(v); fs=19 if len(s)>=5 else (23 if len(s)==4 else 26)
    f=ImageFont.truetype(fontpath, int(round(fs*2)))
    tmp=Image.new('RGBA',(8,8)); d=ImageDraw.Draw(tmp)
    tw=d.textbbox((0,0),s,font=f)[2]-d.textbbox((0,0),s,font=f)[0]
    total=20+7+tw   # 2x
    left=(cv.width/2)*0  # unused
    gx=cx - (total/2)/2 + 10  # glyph center in logical px
    tx=cx - (total/2)/2 + 20 + 7 + tw/2/2
    sg=gem.resize((20,16), Image.LANCZOS)
    cv.alpha_composite(sg,(int(round(gx-10)), int(round(cy+40-8))))
    d2=ImageDraw.Draw(cv)
    d2.text((int(round(tx)), int(round(cy+40))), s, font=ImageFont.truetype(fontpath, fs-2), fill=(247,226,184,255), anchor='mm')
cv.convert('RGB').save('/tmp/batch42/prev_2_exchange_cards.png')
print('ok')
