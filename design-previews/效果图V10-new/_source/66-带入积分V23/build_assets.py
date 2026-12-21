# -*- coding: utf-8 -*-
from PIL import Image, ImageDraw, ImageFilter
import numpy as np, json, uuid, os, shutil
SRC='/tmp/buyin/src.jpg'
OUT='/Volumes/SSD/qing/assets/V10/65-带入积分V23'
TMP='/tmp/buyin/out'
os.makedirs(TMP,exist_ok=True)
src=Image.open(SRC).convert('RGB')
A=np.array(src).astype(np.float32)
H,W=A.shape[:2]

def interp_rect(arr,x0,y0,x1,y1,m=3):
    x0=max(0,x0);x1=min(arr.shape[1],x1);y0=max(0,y0);y1=min(arr.shape[0],y1)
    left=arr[y0:y1,max(0,x0-m):max(1,x0)].mean(1)
    right=arr[y0:y1,min(arr.shape[1]-1,x1):min(arr.shape[1],x1+m)].mean(1)
    t=np.linspace(0,1,x1-x0)[None,:,None]
    arr[y0:y1,x0:x1]=left[:,None,:]*(1-t)+right[:,None,:]*t


def diffusion_rect(arr,x0,y0,x1,y1,iters=700):
    sub=arr[y0:y1,x0:x1].copy()
    top=arr[y0-1,x0:x1]; bot=arr[y1,x0:x1]; left=arr[y0:y1,x0-1]; right=arr[y0:y1,x1]
    h,w=sub.shape[:2]
    ty=np.linspace(0,1,h)[:,None,None]; tx=np.linspace(0,1,w)[None,:,None]
    sub=((top[None,:,:]*(1-ty)+bot[None,:,:]*ty)*(1-tx)+
         (left[:,None,:]*(1-tx)+right[:,None,:]*tx)*tx)
    for _ in range(iters):
        sub[1:-1,1:-1]=(sub[:-2,1:-1]+sub[2:,1:-1]+sub[1:-1,:-2]+sub[1:-1,2:])*0.25
    arr[y0:y1,x0:x1]=sub

def rounded_mask(w,h,rect,radius,feather=0):
    # rect=(x0,y0,x1,y1) in local coords; returns L image
    m=Image.new('L',(w,h),0); d=ImageDraw.Draw(m)
    d.rounded_rectangle(rect,radius=radius,fill=255)
    if feather: m=m.filter(ImageFilter.GaussianBlur(feather))
    return m

def save_cut(name,box,mask,arr=None):
    x0,y0,x1,y1=box
    im=Image.fromarray(np.clip(arr[y0:y1,x0:x1] if arr is not None else A[y0:y1,x0:x1],0,255).astype(np.uint8),'RGB').convert('RGBA')
    if mask is not None:
        im.putalpha(mask)
    im.save(os.path.join(TMP,name+'.png'))
    return im

# ---------- mask for panel bg (full image) ----------
mask=Image.new('L',(W,H),0)
m1=rounded_mask(W,H,(10,76,1100,1402),84,feather=5)
m2=rounded_mask(W,H,(232,6,880,184),42,feather=5)
mask=Image.fromarray(np.maximum(np.array(m1),np.array(m2)))
P=A.copy()
# erase close button, slider+knob, pill, diamond row
diffusion_rect(P,108,548,1004,636,500)
interp_rect(P,258,446,858,566,5)
diffusion_rect(P,296,906,826,988,400)
# erase min/max digits only
interp_rect(P,214,626,330,678,5)
interp_rect(P,874,626,1006,678,5)
# clean underlay text under opaque child cuts (amount / summary values)
interp_rect(P,392,290,712,436,8)
interp_rect(P,724,712,922,792,8)
interp_rect(P,724,806,922,888,8)
save_cut('buyin_v23_panel',(0,0,W,H),mask,P)

# ---------- amount box ----------
box=(112,264,998,470); x0,y0,x1,y1=box
B=A.copy(); interp_rect(B,392,290,712,436,8)
m=rounded_mask(x1-x0,y1-y0,(8,10,x1-x0-8,y1-y0-10),50,feather=3)
save_cut('buyin_v23_amount_box',box,m,B)

# ---------- stone pill ----------
box=(264,440,850,564); x0,y0,x1,y1=box
D=A.copy(); interp_rect(D,690,474,772,536,5)
m=rounded_mask(x1-x0,y1-y0,(6,8,x1-x0-6,y1-y0-8),56,feather=3)
save_cut('buyin_v23_stone_pill',box,m,D)

# ---------- summary card ----------
box=(82,690,1026,902); x0,y0,x1,y1=box
C=A.copy()
interp_rect(C,728,716,918,792,6)
interp_rect(C,728,808,918,886,6)
m=rounded_mask(x1-x0,y1-y0,(4,4,x1-x0-4,y1-y0-4),44,feather=3)
save_cut('buyin_v23_summary_card',box,m,C)

# ---------- cancel / confirm ----------
for name,box in [('buyin_v23_btn_cancel',(72,1104,554,1262)),('buyin_v23_btn_confirm',(556,1104,1040,1262))]:
    x0,y0,x1,y1=box
    m=rounded_mask(x1-x0,y1-y0,(8,10,x1-x0-8,y1-y0-10),(y1-y0-20)//2,feather=4)
    save_cut(name,box,m,None)

# ---------- handle ----------
box=(112,546,192,626); x0,y0,x1,y1=box
m=Image.new('L',(x1-x0,y1-y0),0); ImageDraw.Draw(m).ellipse((2,2,x1-x0-3,y1-y0-3),fill=255)
m=m.filter(ImageFilter.GaussianBlur(1.5))
save_cut('buyin_v23_handle',box,m,None)

# ---------- track (erase handle region) ----------
box=(124,550,1002,624); x0,y0,x1,y1=box
T=A.copy()
# rebuild left of x=202 from samples around x=202..230, row by row
for y in range(538,642):
    val=T[y,205:225].mean(0)
    T[y,100:205]=val
m=rounded_mask(x1-x0,y1-y0,(6,10,x1-x0-6,y1-y0-10),28,feather=2)
save_cut('buyin_v23_slider_track',box,m,T)

# ---------- fill gradient ----------
FW,FH=585,27
x=np.linspace(0,1,FW)[None,:,None]; y=np.linspace(0,1,FH)[:,None,None]
stops=[(0.0,(255,236,150)),(0.18,(255,214,92)),(0.55,(255,128,52)),(0.82,(255,48,64)),(1.0,(190,20,38))]
def grad(t):
    out=np.zeros((1,FW,3),np.float32)
    for (t0,c0),(t1,c1) in zip(stops,stops[1:]):
        sel=(t>=t0)&(t<=t1)
        u=((t-t0)/max(1e-6,t1-t0))[sel]
        for k in range(3): out[:,sel,k]=c0[k]*(1-u)+c1[k]*u
    return out
col=grad(np.linspace(0,1,FW))
shade=1.25-0.55*np.abs(y-0.36)*2
shade=np.clip(shade,0.62,1.15)
arr=np.clip(col*shade,0,255).astype(np.uint8)
im=Image.fromarray(arr[:,:,0] if False else np.repeat(arr,FH if arr.shape[0]==1 else 1,axis=0),'RGB').convert('RGBA')
# ensure exact size
im=Image.fromarray(np.broadcast_to(arr,(FH,FW,3)).astype(np.uint8),'RGB').convert('RGBA')
mm=rounded_mask(FW,FH,(0,0,FW,FH),13,feather=1); im.putalpha(mm)
im.save(os.path.join(TMP,'buyin_v23_slider_fill.png'))

# ---------- diamond prefix transparent ----------
def extract_alpha(box,thr_lo=55,thr_hi=140):
    x0,y0,x1,y1=box
    c=A[y0:y1,x0:x1]
    mx=c.max(2)
    alpha=np.clip((mx-thr_lo)/(thr_hi-thr_lo),0,1)
    # keep color; boost alpha slightly for solid glyphs
    alpha=np.clip(alpha*1.25,0,1)
    rg=np.dstack([c,alpha*255]).astype(np.uint8)
    return Image.fromarray(rg,'RGBA')
pre=extract_alpha((296,910,642,984))
pre.save(os.path.join(TMP,'buyin_v23_diamond_prefix.png'))

# compose contact preview on dark bg
names=['buyin_v23_panel','buyin_v23_amount_box','buyin_v23_stone_pill','buyin_v23_summary_card','buyin_v23_btn_cancel','buyin_v23_btn_confirm','buyin_v23_close','buyin_v23_handle','buyin_v23_slider_track','buyin_v23_slider_fill','buyin_v23_diamond_prefix']
for n in names:
    im=Image.open(os.path.join(TMP,n+'.png')); print(n,im.size)
print('done')
