# -*- coding: utf-8 -*-
from PIL import Image, ImageDraw, ImageFont
import numpy as np
ROOT='/Volumes/SSD/qing'
OUT='/tmp/btn'
def add_rgb(img, layer, op=1.0):
    b=np.array(img.convert('RGB')).astype(np.float32); t=np.array(layer).astype(np.float32)
    a=t[...,3:4]/255.0*op
    b=np.clip(b+t[...,:3]*a,0,255)
    return Image.fromarray(b.astype(np.uint8),'RGB')
def invite_frame(angle=0, scale=1.0, qa=0.68, di2a=0.0, S=4, W=120, H=114):
    # no root blue ring; Spine 298x278 scaled 0.4
    bg=Image.new('RGBA',(W*S,H*S),(10,18,28,255))
    atlas=Image.open(ROOT+'/assets/动画/邀请/yaoqing.png').convert('RGBA')
    f=0.4*S; SW,SH=int(298*f),int(278*f)
    ox2=W*S//2-SW//2; oy2=H*S//2-SH//2
    q=atlas.crop((2,2,2+277,2+261)).resize((int(277*f),int(261*f)),Image.LANCZOS).rotate(angle,resample=Image.BICUBIC)
    qa_img=Image.new('RGBA',(SW,SH),(0,0,0,0)); qa_img.alpha_composite(q,(int(11*f),int(8*f)))
    comp=np.array(bg).astype(np.float32)
    qarr=np.array(qa_img).astype(np.float32)
    comp[oy2:oy2+SH,ox2:ox2+SW,:3]=np.clip(comp[oy2:oy2+SH,ox2:ox2+SW,:3]+qarr[...,:3]*(qarr[...,3:4]/255*qa),0,255)
    img=Image.fromarray(comp.astype(np.uint8),'RGBA')
    di=atlas.crop((281,96,281+167,96+167)).resize((int(171*f*scale),int(171*f*scale)),Image.LANCZOS)
    dx=ox2+(SW-di.width)//2; dy=oy2+(SH-di.height)//2
    img.alpha_composite(di,(dx,dy))
    if di2a>0:
        base=np.array(img.convert('RGB')).astype(np.float32); da=np.array(di).astype(np.float32)
        tmp=np.zeros_like(base); tmp[dy:dy+di.height,dx:dx+di.width]=da[...,:3]*(da[...,3:4]/255*di2a)
        img=Image.fromarray(np.clip(base+tmp,0,255).astype(np.uint8),'RGB')
    return img.convert('RGB')
# frames
fr=[invite_frame(0,1.0,0.68,0.0), invite_frame(-30,0.95,0.9,0.2), invite_frame(-45,0.92,1.0,0.33)]
Wf=fr[0].width; Hf=fr[0].height
sheet=Image.new('RGB',(Wf*3+20,Hf),(0,0,0))
for i,f in enumerate(fr): sheet.paste(f,(i*(Wf+10),0))
sheet.save(OUT+'/invite_frames.jpg',quality=94)
invite_frame(0,1.0,0.68,0.0,S=4).save(OUT+'/invite_frame0.png')
# source fig2 vs new frame big
src2=Image.open('/var/folders/4h/8yrqskrn1gb07vhmr3lnxhhm0000gn/T/telegram-cloud-document-2-5278479566577381635.jpg').convert('RGBA')
src2=(lambda bg:(bg.alpha_composite(src2.resize((480,480),Image.LANCZOS)),bg)[1])(Image.new('RGBA',(480,480),(10,18,28,255))).convert('RGB')
newbig=invite_frame(0,1.0,0.68,0.0,S=4).resize((480,int(480*114/120)),Image.LANCZOS)
cmp=Image.new('RGB',(480*2+20,480),(0,0,0)); cmp.paste(src2,(0,0)); cmp.paste(newbig,(500,(480-newbig.height)//2)); cmp.save(OUT+'/compare_invite.jpg',quality=94)
# table buttons preview at 3x: bar 300x220 logical
font=ImageFont.truetype(ROOT+'/assets/font/PingFF.ttf',25*3)
W,H=340,300; S=3
canvas=Image.new('RGB',(W*S,H*S),(10,18,28))
# game camera: cmd6 origin maps to (W/2, 165) in canvas? nodes at y 160 => up; PIL y down => center y = H/2 - 40*S? choose center mapping: cmd6 local origin at (W/2, H-20)
ox=W*S//2; oy=H*S-30*S
for name,pos,key,label,labpos,lstr in [('强制秀牌',(-56,160.671),'btn_force_show_v25.png','label',(1.59,66.212),'5'),('看剩余牌',(56,162.115),'btn_look_remaining_v25.png','label copy',(2.46,64.768),'1')]:
    img=Image.open(ROOT+'/assets/V10/68-牌桌按钮V25/'+key).convert('RGBA').resize((108*S,108*S),Image.LANCZOS)
    cx=ox+int(pos[0]*S); cy=oy-int(pos[1]*S)
    canvas.paste(img,(cx-54*S,cy-54*S),img)
    dr=ImageDraw.Draw(canvas); tx=cx+int(labpos[0]*S); ty=cy-int(labpos[1]*S)
    bb=dr.textbbox((0,0),lstr,font=font); tw=bb[2]-bb[0]; th=bb[3]-bb[1]
    dr.text((tx-tw/2+2,ty-th/2-bb[1]+2),lstr,font=font,fill=(0,0,0))
    dr.text((tx-tw/2,ty-th/2-bb[1]),lstr,font=font,fill=(255,255,255))
canvas.save(OUT+'/table_buttons_3x.png')
# source fig1 crop vs table button preview comparison sheet
src1=Image.open('/var/folders/4h/8yrqskrn1gb07vhmr3lnxhhm0000gn/T/telegram-cloud-document-2-5278479566577381631.jpg').convert('RGBA')
srcbg=Image.new('RGBA',(960,480),(10,18,28,255))
srcbg.alpha_composite(src1.resize((960,int(960*887/1774)),Image.LANCZOS),(0,60))
cmp1=Image.new('RGB',(max(960,canvas.width),480+canvas.height+20),(0,0,0)); cmp1.paste(srcbg.convert('RGB'),((cmp1.width-960)//2,0)); cmp1.paste(canvas,((cmp1.width-canvas.width)//2,500))
cmp1.save(OUT+'/compare_buttons.jpg',quality=94)
print('previews done',canvas.size)
