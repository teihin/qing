from PIL import Image, ImageDraw, ImageFilter
import numpy as np, os
SRC='/tmp/flip/src.jpg'
OUT='/tmp/flip/out'; os.makedirs(OUT,exist_ok=True)
im=Image.open(SRC).convert('RGB')
A=np.array(im).astype(np.float32)
x0,y0,x1,y1=98,700,762,1152
C=A[y0:y1,x0:x1].copy(); H,W=C.shape[:2]
# ---- erase runtime message text ----
ex0,ey0,ex1,ey1=172-x0,834-y0,692-x0,942-y0
top=C[ey0-4:ey0, ex0:ex1].mean(axis=0); bot=C[ey1:ey1+4, ex0:ex1].mean(axis=0)
h=ey1-ey0
for j in range(h):
    t=(j+1)/(h+1); C[ey0+j, ex0:ex1]=top*(1-t)+bot*t
for k in range(5):
    a=k/5.0
    for yy in range(ey0,ey1):
        u=(yy-ey0)/(h-1)
        C[yy, ex0+k] = C[yy,ex0+k]*a + (top[k]*(1-u)+bot[k]*u)*(1-a)
        C[yy, ex1-1-k] = C[yy,ex1-1-k]*a + (top[-1-k]*(1-u)+bot[-1-k]*u)*(1-a)
rng=np.random.default_rng(7)
C[ey0:ey1,ex0:ex1]=np.clip(C[ey0:ey1,ex0:ex1]+rng.normal(0,0.9,(h,ex1-ex0,1)),0,255)
C=np.clip(C,0,255).astype(np.uint8)
# ---- clean translucent-background ghosts inside panel ----
S=4
H2,W2=C.shape[:2]
# source->local helper
sx0,sy0=x0,y0
inner=Image.new('L',(W2*S,H2*S),0)
ImageDraw.Draw(inner).rounded_rectangle((28*S,28*S,636*S,424*S),radius=20*S,fill=255)
inner=inner.resize((W2,H2),Image.LANCZOS)
inner_f=np.array(inner).astype(np.float32)/255.0
prot=Image.new('L',(W2,H2),0); pd=ImageDraw.Draw(prot)
# keep border ring (everything not inner)
# create preserve mask = 1 where NOT inner
outer_ring=Image.fromarray(((1-inner_f)*255).astype(np.uint8),'L')
prot=outer_ring.copy(); pd=ImageDraw.Draw(prot)
def keep_box(sx0_,sy0_,sx1_,sy1_):
    pd.rectangle((sx0_-x0,sy0_-y0,sx1_-x0,sy1_-y0),fill=255)
keep_box(158,998,702,1097)     # buttons
# title/ornaments and corner brackets: keep only bright art strokes, clean ghost background around them
bright=np.zeros((H2,W2),bool)
mx=C.astype(np.float32).max(axis=2)
art_boxes=[(220,740,640,804),(118,717,210,800),(650,717,742,800),(118,1050,210,1132),(650,1050,742,1132)]
for bx0,by0,bx1,by1 in art_boxes:
    lx0,ly0,lx1,ly1=bx0-x0,by0-y0,bx1-x0,by1-y0
    bright[ly0:ly1,lx0:lx1] |= (mx[ly0:ly1,lx0:lx1]>48)
bm=Image.fromarray((bright*255).astype(np.uint8),'L').filter(ImageFilter.MaxFilter(5))
art_p=Image.fromarray(np.maximum(np.array(prot),np.array(bm)),'L')
pres=art_p.filter(ImageFilter.GaussianBlur(1.6))
pres_f=np.array(pres).astype(np.float32)/255.0
# clean background row medians from source interior (text already erased in C)
Cf=C.astype(np.float32)
base=np.median(Cf[120:280,150:520].reshape(-1,3),axis=0)
print('clean bg',base)
B=np.ones((H2,W2,3),np.float32)*base[None,None,:]
B=np.clip(B+rng.normal(0,0.7,(H2,W2,1)),0,255)
keep=(pres_f[:,:,None])
C=np.clip(Cf*keep + B*(1-keep),0,255).astype(np.uint8)
out=Image.fromarray(C,'RGB').convert('RGBA')
arr=np.array(out).astype(np.float32)
# ---- core opaque panel shape (border outer edge) ----
S=4
cm=Image.new('L',(W*S,H*S),0)
ImageDraw.Draw(cm).rounded_rectangle((22*S,22*S,642*S,430*S),radius=28*S,fill=255)
cm=cm.resize((W,H),Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.6))
core=np.array(cm).astype(np.float32)/255.0
# ---- exterior red glow matte from source ----
R,G,B=arr[:,:,0],arr[:,:,1],arr[:,:,2]
red_dom=np.clip((R-np.maximum(G*1.7,B*1.45)-4)/36.0,0,1)
a_ext=np.clip((R-12)/235.0,0,1)*red_dom
# fade mask so crop edges reach zero
om=Image.new('L',(W*S,H*S),0)
ImageDraw.Draw(om).rounded_rectangle((2*S,2*S,662*S,450*S),radius=46*S,fill=255)
om=om.resize((W,H),Image.LANCZOS).filter(ImageFilter.GaussianBlur(5.0))
outer=np.array(om).astype(np.float32)/255.0
a_ext=np.clip(a_ext*outer*1.15,0,1)
glow_rgb=np.zeros_like(arr[:,:,:3]); glow_rgb[:,:,0]=255; glow_rgb[:,:,1]=20; glow_rgb[:,:,2]=30
# interior keeps source; exterior ring uses pure red glow matte
alpha=np.maximum(core, a_ext*(1-core))
rgb=arr[:,:,:3]*(core[:,:,None]) + glow_rgb*(1-core[:,:,None])
rgba=np.dstack([rgb,alpha*255.0]).clip(0,255).astype(np.uint8)
out=Image.fromarray(rgba,'RGBA')
png=os.path.join(OUT,'flip_confirm_popup_bg_v24.png'); out.save(png)
bg=Image.new('RGBA',(W+80,H+80),(10,14,20,255)); bg.alpha_composite(out,(40,40)); bg.convert('RGB').save('/tmp/flip/out/preview_check.png')
print('asset',out.size,'logical',750/851*W,750/851*H)
