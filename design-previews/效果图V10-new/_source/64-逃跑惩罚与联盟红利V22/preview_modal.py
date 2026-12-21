# -*- coding: utf-8 -*-
import sys, json, copy, os
sys.path.insert(0,'/tmp/v22')
from render_preview import *
from PIL import Image
ROOT='/Volumes/SSD/qing'
# 1) union empty state
p=os.path.join(ROOT,'assets/resources/UI/panelUnionHongli.prefab')
d=json.load(open(p))
overrides={}
for i,o in enumerate(d):
    if o.get('__type__')=='cc.Node' and o.get('_name')=='空态图': o['_active']=True
    if o.get('__type__')=='cc.Node' and o.get('_name')=='提示':
        for c in o['_components']:
            if d[c['__id__']]['__type__']=='cc.Label': overrides[c['__id__']]=''
c=Image.new('RGBA',(750,1624),(0,0,0,255)); render(d,1,c,overrides=overrides); c.convert('RGB').save('/tmp/v22/prev_union_empty.png')

# 2) modal variants
mp=os.path.join(ROOT,'assets/resources/UI/panelMain.prefab')
base=json.load(open(mp))
N_PANEL=4781
def find_child(d,parent,name):
    for ch in d[parent]['_children']:
        if d[ch['__id__']]['_name']==name: return ch['__id__']
    return None
def find_by_parent(d,parent,name):
    return find_child(d,parent,name)
out=Image.new('RGB',(750*3,720),(10,10,14))
cases=[('quota','面板_额度','0','增加联盟额度'),('percent','面板_比例','100','调整盟主比例'),('generic',None,'0','设置备注')]
for k,(tag,variant,ival,tstr) in enumerate(cases):
    d=copy.deepcopy(base)
    # disable all variants then enable chosen
    for v in ['面板_额度','面板_比例']:
        n=find_child(d,N_PANEL,v); d[n]['_active']=(v==variant)
    title=find_child(d,N_PANEL,'玩家设置输入标题')
    if variant: d[title]['_active']=False
    edit=find_child(d,N_PANEL,'玩家设置输入框')
    textn=find_child(d,edit,'文字'); phn=find_child(d,edit,'提示')
    ov={}
    ov[textn]=ival; d[textn]['_active']=True
    d[phn]['_active']=False
    if not variant: ov[title]=tstr
    c=Image.new('RGBA',(750,1624),(9,10,14,255))
    render(d,N_PANEL,c,overrides=ov)
    crop=c.crop((0,450,750,1170)).convert('RGB')
    out.paste(crop,(750*k,0))
out.save('/tmp/v22/prev_modal_all.png')
print('previews done')
