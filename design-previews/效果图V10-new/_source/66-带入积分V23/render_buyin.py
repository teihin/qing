# -*- coding: utf-8 -*-
import sys, json, glob, os
sys.path.insert(0,'/tmp/v22')
from render_preview import *
ROOT='/Volumes/SSD/qing'
for meta in glob.glob(os.path.join(ROOT,'assets/**/*.meta'),recursive=True):
    try:
        m=json.load(open(meta))
        for k,v in m.get('subMetas',{}).items(): SFMAP[v['uuid']]=meta[:-5]
    except Exception: pass
p=ROOT+'/assets/resources/UI/panelGameView.prefab'
d=json.load(open(p))
root=next(i for i,o in enumerate(d) if isinstance(o,dict) and o.get('_name')=='带入窗口' and any(d[c['__id__']].get('_name')=='Slider' for c in o.get('_children',[])))
d[root]['_active']=True
def find(n,name):
    for c in d[n].get('_children',[]):
        if d[c['__id__']].get('_name')==name: return c['__id__']
    return None
# activate relevant
for nm,act in [('V10提示',False),('V8标题',False),('V8_selection',False),('V8_amount',False),('V8_balance',False),('余额不足提示',False),('sit',False),('V8_caption',False),('V8_already',False),('V8_balance_label',False),('V8_minimum',False),('V8_maximum',False),('V8_hint',False),('编辑',False)]:
    n=find(root,nm)
    if n is not None: d[n]['_active']=act
pill=find(root,'实时扣钻石'); d[pill]['_active']=True
dr=find(root,'钻石余额'); d[dr]['_active']=True
# hide Fill at progress 0
sl=find(root,'Slider'); fill=find(sl,'Fill'); d[fill]['_active']=False
# hide old sprite in 数值底框
# render
c=Image.new('RGBA',(750,1624),(0,0,0,255))
# dim background
c.alpha_composite(Image.new('RGBA',(750,1624),(18,14,16,255)))
# custom render root centered mapping: render() expects canvas and draws at canvas.center
render(d,root,c)
c.convert('RGB').save('/tmp/buyin/prev.png')
# compare side by side with source scaled
src=Image.open('/tmp/buyin/src.jpg').convert('RGB').resize((750,956),Image.LANCZOS)
cmp=Image.new('RGB',(750*2+20,1624),(20,20,20))
cmp.paste(src,(0,334))
cmp.paste(c.convert('RGB'),(770,0))
cmp.save('/tmp/buyin/cmp.jpg',quality=92)
print('ok')
