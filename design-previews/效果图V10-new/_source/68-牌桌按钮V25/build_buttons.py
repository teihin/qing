# -*- coding: utf-8 -*-
import json, os, shutil, uuid, copy
from PIL import Image
ROOT='/Volumes/SSD/qing'
OUT=ROOT+'/assets/V10/68-牌桌按钮V25'
S1='/var/folders/4h/8yrqskrn1gb07vhmr3lnxhhm0000gn/T/telegram-cloud-document-2-5278479566577381631.jpg'
S2='/var/folders/4h/8yrqskrn1gb07vhmr3lnxhhm0000gn/T/telegram-cloud-document-2-5278479566577381635.jpg'
os.makedirs(OUT,exist_ok=True)
im1=Image.open(S1).convert('RGBA'); im2=Image.open(S2).convert('RGBA')
def crop_circle(im,cx,cy,r,size):
 box=(int(round(cx-r)),int(round(cy-r)),int(round(cx+r)),int(round(cy+r)))
 return im.crop(box).resize((size,size),Image.LANCZOS)
crop_circle(im1,523.1,427.4,349,224).save(OUT+'/btn_force_show_v25.png')
crop_circle(im1,1248.1,427.5,349,224).save(OUT+'/btn_look_remaining_v25.png')
crop_circle(im2,615.4,611.3,595,512).save(OUT+'/btn_invite_v25.png')
# folder meta
folder_uuid=str(uuid.uuid4())
folder_meta={"ver":"1.1.3","uuid":folder_uuid,"importer":"folder","isBundle":False,"bundleName":"","priority":1,"compressionType":{},"optimizeHotUpdate":{},"inlineSpriteFrames":{},"isRemoteBundle":{},"subMetas":{}}
json.dump(folder_meta,open(OUT+'.meta','w',encoding='utf-8'),ensure_ascii=False,indent=2)
def make_meta(png_path):
    name=os.path.splitext(os.path.basename(png_path))[0]
    im=Image.open(png_path); w,h=im.size
    tu=str(uuid.uuid4()); su=str(uuid.uuid4())
    m={"ver":"2.3.7","uuid":tu,"importer":"texture","type":"sprite","wrapMode":"clamp","filterMode":"bilinear","premultiplyAlpha":False,"genMipmaps":False,"packable":False,"width":w,"height":h,"platformSettings":{},"subMetas":{name:{"ver":"1.0.6","uuid":su,"importer":"sprite-frame","rawTextureUuid":tu,"trimType":"none","trimThreshold":1,"rotated":False,"offsetX":0,"offsetY":0,"trimX":0,"trimY":0,"width":w,"height":h,"rawWidth":w,"rawHeight":h,"borderTop":0,"borderBottom":0,"borderLeft":0,"borderRight":0,"subMetas":{}}}}
    json.dump(m,open(png_path+'.meta','w',encoding='utf-8'),ensure_ascii=False,indent=2)
    return su
sf={}
for f in ['btn_force_show_v25.png','btn_look_remaining_v25.png','btn_invite_v25.png']:
    sf[f]=make_meta(OUT+'/'+f)
print('sprite uuids',sf)
# modify atlas yaoqing.png: replace di region, clear font region
ap=ROOT+'/assets/动画/邀请/yaoqing.png'
orig=Image.open('/tmp/btn/yaoqing_orig.png') if os.path.exists('/tmp/btn/yaoqing_orig.png') else Image.open(ap)
if not os.path.exists('/tmp/btn/yaoqing_orig.png'):
    shutil.copyfile(ap,'/tmp/btn/yaoqing_orig.png')
atlas=orig.convert('RGBA')
# di region at (281,96) 167x167 from figure2 crop radius 575
di=crop_circle(im2,615.4,611.3,575,167)
atlas.paste(di,(281,96))
blank=Image.new('RGBA',(450-281,96),(0,0,0,0))
atlas.paste(blank,(281,0))
atlas.save(ap)
print('atlas updated',atlas.size)
# patch prefab/scene
def patch(fp):
    d=json.load(open(fp,encoding='utf-8'))
    # find relevant nodes by name
    byname={}
    for i,o in enumerate(d):
        if isinstance(o,dict) and o.get('__type__')=='cc.Node' and o.get('_name') in ('强制秀牌','看剩余牌','一键邀请'):
            byname[o['_name']]=i
    assert set(byname)=={'强制秀牌','看剩余牌','一键邀请'},byname
    for nm,key in [('强制秀牌','btn_force_show_v25.png'),('看剩余牌','btn_look_remaining_v25.png')]:
        i=byname[nm]; n=d[i]
        n['_contentSize']['width']=108; n['_contentSize']['height']=108
        comps=n['_components']
        for c in comps:
            cp=d[c['__id__']]
            if cp.get('__type__')=='cc.Sprite':
                cp['_spriteFrame']={'__uuid__':sf[key]}
                cp['_sizeMode']=0
    # invite root sprite: new fallback texture, disabled so new Spine di shows without old blue ring
    i=byname['一键邀请']; n=d[i]
    for c in n['_components']:
        cp=d[c['__id__']]
        if cp.get('__type__')=='cc.Sprite':
            cp['_spriteFrame']={'__uuid__':sf['btn_invite_v25.png']}
            cp['_sizeMode']=0
            cp['_enabled']=False
    open(fp,'w',encoding='utf-8').write(json.dumps(d,ensure_ascii=False,indent=2))
    print('patched',fp,{k:(d[v].get('_contentSize'),) for k,v in byname.items()})
patch(ROOT+'/assets/resources/UI/panelGameView.prefab')
patch(ROOT+'/assets/Scenes/drh8.fire')
json.dump(sf,open('/tmp/btn/manifest.json','w'),indent=2)
