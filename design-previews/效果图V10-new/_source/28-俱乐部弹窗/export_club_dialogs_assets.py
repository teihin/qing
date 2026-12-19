from PIL import Image, ImageDraw, ImageFilter, ImageFont
import numpy as np, json, uuid
ROOT="/Volumes/SSD/qing"; OUT=f"{ROOT}/assets/V10/28-俱乐部弹窗"

def rounded_mask(size,radius):
    m=Image.new("L",size,0); ImageDraw.Draw(m).rounded_rectangle([0,0,size[0]-1,size[1]-1],radius=radius,fill=255); return m
def grad_img(size,radius,top,bottom,alpha=255):
    w,h=size; arr=np.zeros((h,w,4),dtype=np.uint8)
    for c in range(3): arr[:,:,c]=np.linspace(top[c],bottom[c],h).astype(np.uint8)[:,None]
    arr[:,:,3]=alpha
    im=Image.fromarray(arr,"RGBA"); im.putalpha(rounded_mask(size,radius)); return im
def save_asset(img,name):
    p=f"{OUT}/{name}.png"; img.save(p); w,h=img.size
    tu=str(uuid.uuid4()); su=str(uuid.uuid4())
    meta={"ver":"2.3.7","uuid":tu,"importer":"texture","type":"sprite","wrapMode":"clamp","filterMode":"bilinear","premultiplyAlpha":False,"genMipmaps":False,"packable":False,"width":w,"height":h,"platformSettings":{},"subMetas":{name:{"ver":"1.0.6","uuid":su,"importer":"sprite-frame","rawTextureUuid":tu,"trimType":"none","trimThreshold":1,"rotated":False,"offsetX":0,"offsetY":0,"trimX":0,"trimY":0,"width":w,"height":h,"rawWidth":w,"rawHeight":h,"borderTop":0,"borderBottom":0,"borderLeft":0,"borderRight":0,"subMetas":{}}}}
    open(p+".meta","w").write(json.dumps(meta,ensure_ascii=False,indent=2)+"\n")
    return su
uuids={}

def make_panel(pw,ph,bottom_ornament=False):
    W,H=pw*2,ph*2
    img=Image.new("RGBA",(W,H),(0,0,0,0))
    img.alpha_composite(grad_img((W,H),72,(38,13,19,255),(11,4,6,255)))
    tg=np.zeros((H,W,4),dtype=np.uint8)
    for y in range(H):
        t=y/H; tg[y,:,:]=[120,18,30,int(90*(1-t)**2.2)]
    tgim=Image.fromarray(tg,"RGBA")
    tgim.putalpha(Image.composite(Image.fromarray(tg[:,:,3],"L"),Image.new("L",(W,H),0),rounded_mask((W,H),72)))
    img.alpha_composite(tgim)
    sheen=Image.new("RGBA",(W,H),(0,0,0,0)); sd=ImageDraw.Draw(sheen)
    sd.ellipse([-400,-560,860,440],fill=(255,205,160,16))
    sheen=sheen.filter(ImageFilter.GaussianBlur(120))
    sheen.putalpha(Image.composite(sheen.getchannel("A"),Image.new("L",(W,H),0),rounded_mask((W,H),72)))
    img.alpha_composite(sheen)
    d=ImageDraw.Draw(img)
    d.rounded_rectangle([0,0,W-1,H-1],radius=72,outline=(176,124,74,255),width=4)
    d.rounded_rectangle([10,10,W-11,H-11],radius=62,outline=(68,43,37,255),width=2)
    def corner(x,y,sx,sy):
        col=(236,196,132,255); ln=52
        d.line([(x,y+sy*ln),(x,y),(x+sx*ln,y)],fill=col,width=4)
        d.ellipse([x-6,y-6,x+6,y+6],fill=(245,211,154,255))
    ins=36
    corner(ins,ins,1,1); corner(W-ins,ins,-1,1); corner(ins,H-ins,1,-1); corner(W-ins,H-ins,-1,-1)
    cx=W//2; ey=84
    d.line([(cx-132,ey),(cx-30,ey)],fill=(112,82,58,255),width=2)
    d.line([(cx+30,ey),(cx+132,ey)],fill=(112,82,58,255),width=2)
    d.polygon([(cx,ey-12),(cx+12,ey),(cx,ey+12),(cx-12,ey)],fill=(238,198,134,255))
    if bottom_ornament:
        by=H-44
        d.line([(cx-80,by),(cx-20,by)],fill=(102,74,52,255),width=2)
        d.line([(cx+20,by),(cx+80,by)],fill=(102,74,52,255),width=2)
        d.polygon([(cx,by-6),(cx+6,by),(cx,by+6),(cx-6,by)],fill=(212,168,108,255))
    return img

def make_input(w,h):
    W,H=w*2,h*2
    img=Image.new("RGBA",(W,H),(0,0,0,0))
    img.alpha_composite(grad_img((W,H),32,(9,3,4,255),(28,9,12,255)))
    d=ImageDraw.Draw(img)
    d.rounded_rectangle([0,0,W-1,H-1],radius=32,outline=(148,101,60,255),width=4)
    d.rounded_rectangle([6,6,W-7,H-7],radius=26,outline=(66,44,36,255),width=2)
    return img

def make_button(w,h):
    W,H=w*2,h*2; r=36
    img=Image.new("RGBA",(W,H),(0,0,0,0))
    arr=np.zeros((H,W,4),dtype=np.uint8)
    top=(252,232,190); mid=(234,190,122); bot=(197,144,78)
    for y in range(H):
        t=y/max(1,H-1)
        if t<0.5:
            u=t/0.5; c=[int(top[k]*(1-u)+mid[k]*u) for k in range(3)]
        else:
            u=(t-0.5)/0.5; c=[int(mid[k]*(1-u)+bot[k]*u) for k in range(3)]
        arr[y,:,:]=[*c,255]
    gim=Image.fromarray(arr,"RGBA"); gim.putalpha(rounded_mask((W,H),r))
    img.alpha_composite(gim)
    d=ImageDraw.Draw(img)
    d.rounded_rectangle([0,0,W-1,H-1],radius=r,outline=(255,238,200,255),width=4)
    ov=Image.new("RGBA",(W,H),(0,0,0,0)); od=ImageDraw.Draw(ov)
    od.rounded_rectangle([10,10,W-10,52],radius=26,fill=(255,255,255,38))
    img.alpha_composite(ov)
    return img

def make_key(special=False):
    W,H=328,152; r=32
    img=Image.new("RGBA",(W,H),(0,0,0,0))
    top,bot=((38,12,16),(19,6,9)) if special else ((46,15,21),(22,7,10))
    img.alpha_composite(grad_img((W,H),r,(*top,255),(*bot,255)))
    d=ImageDraw.Draw(img)
    d.rounded_rectangle([0,0,W-1,H-1],radius=r,outline=(160,111,66,255),width=4)
    ov=Image.new("RGBA",(W,H),(0,0,0,0)); od=ImageDraw.Draw(ov)
    od.rounded_rectangle([8,8,W-8,54],radius=24,fill=(255,225,190,13))
    od.line([(36,10),(W-36,10)],fill=(255,229,190,46),width=2)
    od.line([(48,H-6),(W-48,H-6)],fill=(196,35,52,95),width=4)
    img.alpha_composite(ov)
    return img

def make_close():
    W=H=108
    img=Image.new("RGBA",(W,H),(0,0,0,0))
    d=ImageDraw.Draw(img)
    d.ellipse([8,8,W-9,H-9],fill=(30,8,12,255),outline=(203,151,93,255),width=4)
    o=17; c=W//2
    d.line([(c-o,c-o),(c+o,c+o)],fill=(244,216,172,255),width=6)
    d.line([(c+o,c-o),(c-o,c+o)],fill=(244,216,172,255),width=6)
    return img

uuids["create_panel"]=save_asset(make_panel(620,450,bottom_ornament=True),"club_create_panel_bg")
uuids["join_panel"]=save_asset(make_panel(620,790,bottom_ornament=False),"club_join_panel_bg")
uuids["create_input"]=save_asset(make_input(500,76),"club_create_input_bg")
uuids["join_input"]=save_asset(make_input(510,76),"club_join_input_bg")
uuids["create_btn"]=save_asset(make_button(380,72),"club_create_btn_gold")
uuids["join_btn"]=save_asset(make_button(450,74),"club_join_btn_gold")
uuids["key"]=save_asset(make_key(False),"club_key_bg")
uuids["key_special"]=save_asset(make_key(True),"club_key_special_bg")
uuids["close"]=save_asset(make_close(),"club_close_btn")
open(f"{ROOT}/design-previews/效果图V10-new/_source/28-俱乐部弹窗/club_dialog_asset_uuids.json","w").write(json.dumps(uuids,indent=2))
print(json.dumps(uuids,indent=2))
