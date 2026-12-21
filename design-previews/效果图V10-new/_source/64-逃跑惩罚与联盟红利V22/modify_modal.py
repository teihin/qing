# -*- coding: utf-8 -*-
import sys, json, copy, os, random, string
sys.path.insert(0,'/tmp/v22')
from prefab_lib import MATERIAL, PINGFF, _rand_id, load_json, save_json
ROOT='/Volumes/SSD/qing'
MAN=json.load(open('/tmp/v22/manifest_all.json'))
def sf(n): return MAN[n]['sf']
P=os.path.join(ROOT,'assets/resources/UI/panelMain.prefab')
d,pretty=load_json(P)
assert pretty
# confirm ids
N_PANEL=4781; N_TITLE=4785; N_CLOSE=4788; N_HINT=4792; N_EDIT=4795; N_TEXT=4796; N_PH=4799; N_CANCEL=4805; N_CONFIRM=4812
assert d[N_PANEL]['_name']=='面板' and d[N_EDIT]['_name']=='玩家设置输入框'
def add(o):
    d.append(o); return len(d)-1
def set_size(n,w,h): d[n]['_contentSize']={"__type__":"cc.Size","width":w,"height":h}
def set_pos(n,x,y): d[n]['_trs']['array'][0]=x; d[n]['_trs']['array'][1]=y
def set_anchor(n,ax,ay): d[n]['_anchorPoint']={"__type__":"cc.Vec2","x":ax,"y":ay}
def get_comp(n,t):
    for c in d[n].get('_components',[]):
        o=d[c['__id__']]
        if o.get('__type__')==t: return c['__id__'],o
    return None,None
def make_sprite_node(parent,name,sf_uuid,w,h,x,y,active=True):
    idx=len(d)
    node={"__type__":"cc.Node","_name":name,"_objFlags":0,"_parent":{"__id__":parent},"_children":[],"_active":active,"_components":[],"_prefab":None,
      "_opacity":255,"_color":{"__type__":"cc.Color","r":255,"g":255,"b":255,"a":255},
      "_contentSize":{"__type__":"cc.Size","width":w,"height":h},"_anchorPoint":{"__type__":"cc.Vec2","x":0.5,"y":0.5},
      "_trs":{"__type__":"TypedArray","ctor":"Float64Array","array":[x,y,0,0,0,0,1,1,1,1]},
      "_eulerAngles":{"__type__":"cc.Vec3","x":0,"y":0,"z":0},"_skewX":0,"_skewY":0,"_is3DNode":False,"_groupIndex":0,"groupIndex":0,"_id":""}
    # append and use returned index
    d.append(node); idx=len(d)-1
    pi=add({"__type__":"cc.PrefabInfo","root":{"__id__":1},"asset":{"__id__":0},"fileId":_rand_id(),"sync":False})
    d[idx]['_prefab']={"__id__":pi}
    sc=add({"__type__":"cc.Sprite","_name":"","_objFlags":0,"node":{"__id__":idx},"_enabled":True,"_materials":[{"__uuid__":MATERIAL}],
      "_srcBlendFactor":770,"_dstBlendFactor":771,"_spriteFrame":{"__uuid__":sf_uuid,"__expectedType__":"cc.SpriteFrame"},
      "_type":0,"_sizeMode":0,"_fillType":0,"_fillCenter":{"__type__":"cc.Vec2","x":0,"y":0},"_fillStart":0,"_fillRange":0,
      "_isTrimmedMode":False,"_atlas":None,"_id":""})
    d[idx]['_components'].append({"__id__":sc})
    wc=add({"__type__":"cc.Widget","_name":"","_objFlags":0,"node":{"__id__":idx},"_enabled":True,"alignMode":1,"_target":None,
      "_alignFlags":18,"_left":0,"_right":0,"_top":0,"_bottom":0,"_verticalCenter":0,"_horizontalCenter":0,
      "_isAbsLeft":True,"_isAbsRight":True,"_isAbsTop":True,"_isAbsBottom":True,"_isAbsHorizontalCenter":True,"_isAbsVerticalCenter":True,
      "_originalWidth":w,"_originalHeight":h,"_id":""})
    d[idx]['_components'].append({"__id__":wc})
    return idx
S=750/1199.0
PW=1120*S; PH=900*S
# 面板
set_size(N_PANEL,PW,PH); set_pos(N_PANEL,0,0)
_,sp=get_comp(N_PANEL,'cc.Sprite'); sp['_spriteFrame']={"__uuid__":sf('dlg_panel_base'),"__expectedType__":"cc.SpriteFrame"}; sp['_isTrimmedMode']=False; sp['_type']=0; sp['_sizeMode']=0
# add Widget 18 on panel
if get_comp(N_PANEL,'cc.Widget')[0] is None:
    wc=add({"__type__":"cc.Widget","_name":"","_objFlags":0,"node":{"__id__":N_PANEL},"_enabled":True,"alignMode":1,"_target":None,
      "_alignFlags":18,"_left":0,"_right":0,"_top":0,"_bottom":0,"_verticalCenter":0,"_horizontalCenter":0,
      "_isAbsLeft":True,"_isAbsRight":True,"_isAbsTop":True,"_isAbsBottom":True,"_isAbsHorizontalCenter":True,"_isAbsVerticalCenter":True,
      "_originalWidth":PW,"_originalHeight":PH,"_id":""})
    d[N_PANEL]['_components'].append({"__id__":wc})
# 变体框子节点（最先绘制）
vq=make_sprite_node(N_PANEL,'面板_额度',sf('dlg_panel_quota'),PW,PH,0,0,active=False)
vp=make_sprite_node(N_PANEL,'面板_比例',sf('dlg_panel_percent'),PW,PH,0,0,active=False)
d[N_PANEL]['_children']=[{'__id__':vq},{'__id__':vp}]+d[N_PANEL]['_children']
# 标题 label
set_size(N_TITLE,420,56); set_pos(N_TITLE,0,-(314-630)*S)  # ≈197.7
d[N_TITLE]['_color']={"__type__":"cc.Color","r":247,"g":201,"b":122,"a":255}
_,lb=get_comp(N_TITLE,'cc.Label')
lb.update({'_string':'设置','_N$string':'设置','_fontSize':36,'_lineHeight':44,'_enableWrapText':False,
  '_N$file':{"__uuid__":PINGFF},'_isSystemFontUsed':False,'_styleFlags':1,'_N$horizontalAlign':1,'_N$verticalAlign':1,'_N$overflow':2})
if get_comp(N_TITLE,'cc.LabelOutline')[0] is None:
    oc=add({"__type__":"cc.LabelOutline","_name":"","_objFlags":0,"node":{"__id__":N_TITLE},"_enabled":True,
      "_color":{"__type__":"cc.Color","r":52,"g":20,"b":6,"a":210},"_width":2,"_id":""})
    d[N_TITLE]['_components'].append({"__id__":oc})
# 关闭
set_size(N_CLOSE,64,64); set_pos(N_CLOSE,(984-600)*S,-(415-630)*S)
ci,cs=get_comp(N_CLOSE,'cc.Sprite'); cs['_enabled']=False
bi,bb=get_comp(N_CLOSE,'cc.Button'); bb['_N$target']=None
# 提示（保留隐藏）
set_pos(N_HINT,0,-28)
# 输入框
FW=(985-215)*S; FH=(660-550)*S
set_size(N_EDIT,FW,FH); set_pos(N_EDIT,0,-(605-630)*S)
ei,es=get_comp(N_EDIT,'cc.Sprite'); es['_enabled']=False
# 文字 & 提示子 label
for nid,is_ph in [(N_TEXT,False),(N_PH,True)]:
    set_anchor(nid,0,0.5); set_pos(nid,-214,0); set_size(nid,440,48)
    d[nid]['_color']={"__type__":"cc.Color","r":244 if not is_ph else 190,"g":226 if not is_ph else 160,"b":190 if not is_ph else 120,"a":255}
    _,l=get_comp(nid,'cc.Label')
    l.update({'_fontSize':34,'_lineHeight':42,'_enableWrapText':False,'_N$file':{"__uuid__":PINGFF},'_isSystemFontUsed':False,
      '_styleFlags':0,'_N$horizontalAlign':0,'_N$verticalAlign':1,'_N$overflow':1})
    if is_ph: l['_string']='请输入额度'; l['_N$string']='请输入额度'
# 取消/确认
set_size(N_CANCEL,252,84); set_pos(N_CANCEL,-134.5,-142.0)
set_size(N_CONFIRM,252,84); set_pos(N_CONFIRM,131.4,-142.0)
for nid in (N_CANCEL,N_CONFIRM):
    si,so=get_comp(nid,'cc.Sprite'); so['_enabled']=False
    bi,bo=get_comp(nid,'cc.Button'); bo['_N$target']=None
    for ch in d[nid].get('_children',[]):
        d[ch['__id__']]['_active']=False
save_json(P,d,pretty=True)
print('modal updated, objs',len(d),'PW',PW,'PH',PH)
