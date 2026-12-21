# -*- coding: utf-8 -*-
import sys, json, os
sys.path.insert(0,'/tmp/v22')
from render_preview import *
ROOT='/Volumes/SSD/qing'
def render_state(p,out,ov=None,activate=(),hide=()):
    d=json.load(open(p)); c=Image.new('RGBA',(750,1624),(0,0,0,255))
    for i,o in enumerate(d):
        if o.get('__type__')=='cc.Node':
            if o.get('_name') in activate: o['_active']=True
            if o.get('_name') in hide: o['_active']=False
    render(d,1,c,overrides=ov or {})
    c.convert('RGB').save(out)
# escape
p=os.path.join(ROOT,'assets/resources/UI/panelEscapePenalty.prefab'); d=json.load(open(p))
ov={}
for i,o in enumerate(d):
    if o.get('__type__')=='cc.Node' and o.get('_name')=='联盟名': ov[i]='别人'
render_state(p,'/tmp/v22/prev_escape.png',ov)
# quota
p=os.path.join(ROOT,'assets/resources/UI/panelQuotaGrantRecord.prefab')
render_state(p,'/tmp/v22/prev_quota.png')
# union empty
p=os.path.join(ROOT,'assets/resources/UI/panelUnionHongli.prefab'); d=json.load(open(p)); ov={}
for i,o in enumerate(d):
    if o.get('__type__')=='cc.Node':
        if o.get('_name') in ('今日红利','昨日红利','累计红利','未领取红利'):
            for ch in o['_children']:
                cn=d[ch['__id__']]
                if cn['_name']=='num': ov[ch['__id__']]='0'
        if o.get('_name')=='页码': ov[i]='1 / 1'
        if o.get('_name')=='提示': ov[i]=''
render_state(p,'/tmp/v22/prev_union_empty.png',ov,activate=('空态图',))
# union loading (initial placeholder)
render_state(p,'/tmp/v22/prev_union.png')
print('final previews')
