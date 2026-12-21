# -*- coding: utf-8 -*-
import sys, json, copy, os
sys.path.insert(0,'/tmp/v22')
from prefab_lib import *
ROOT='/Volumes/SSD/qing'
MAN=json.load(open('/tmp/v22/manifest_all.json'))
def sf(n): return MAN[n]['sf']
S=750/850.0
OLD=os.path.join(ROOT,'assets/resources/UI/panelEscapePenalty.prefab')
od=json.load(open(OLD))
oldroot_script=None
for c in od[1]['_components']:
    o=od[c['__id__']]
    if not o['__type__'].startswith('cc.'): oldroot_script=o; break
sv_tpl=od[find_comp(od,35,'0d83fc3wRhLQ5psw1ZE2ymI')]
pg_tpl=od[find_comp(od,48,'e5505goZe9Jt5n5drSPXovA')]

b=Builder('panelEscapePenalty',root_script=oldroot_script)
H=1624
# 背景
bg=b.node(1,'背景',750,H,0,0)
b.sprite(bg,sf('ep_bg'))
b.widget(bg,45,0,0,0,0)
# 标题栏
th=200*S; ty=H/2-th/2
tb=b.node(1,'标题栏',750,th,0,ty)
b.sprite(tb,sf('ep_titlebar'))
b.widget(tb,17,top=0)
cl=b.node(tb,'关闭',96,96,(-375+73*S),th/2-98*S)
b.button(cl)
# 汇总卡
sh=167*S; st=198*S; sy=H/2-(st+sh/2)
summ=b.node(1,'汇总卡',750,sh,0,sy)
b.sprite(summ,sf('ep_summary'))
b.widget(summ,17,top=st)
GOLD=(232,200,138,255); VAL=(246,224,178,255)
outl=(28,10,8,190,2)
ln=b.node(summ,'联盟名',160,44,(-425+105)*S, -(272-281.5)*S)
b.label(ln,'星辰联盟',fs=34,lh=40,color=GOLD,outline=outl)
sep=b.node(summ,'联盟分隔',2,72,(-425+185)*S,0,active=False)
b.sprite(sep,sf('row_sep'))
# 4 values
vals=[('应扣值',269.5,'0 元'),('到账值',433,'0 元'),('笔数值',593,'0 笔'),('人数值',751.5,'0 人')]
for nm,cx,tx in vals:
    nd=b.node(summ,nm,130,44,(cx-425)*S, -(291.5-281.5)*S)
    b.label(nd,tx,fs=34,lh=40,color=VAL,outline=outl)
# 表头
hh=110*S; ht=365*S; hy=H/2-(ht+hh/2)
hd=b.node(1,'表头',750,hh,0,hy)
b.sprite(hd,sf('ep_header'))
b.widget(hd,17,top=ht)
# 列表
lt=475*S; lb=H-1638*S; lh=H-lt-lb
ly=H/2-(lt+lh/2)
lst=b.node(1,'列表',702,lh,0,ly)
b.widget(lst,45,top=lt,bottom=lb,left=24,right=24)
sv=b.add_raw_copy(lst,sv_tpl)
# view
vw=b.node(lst,'view',702,lh,0,0)
b.widget(vw,45,0,0,0,0)
b.mask(vw)
# content
ct=b.node(vw,'content',702,96,0,lh/2,ax=0.5,ay=1.0)
b.widget(ct,41,top=0,left=0,right=0)
b.layout_vertical(ct,spacing=10,resize=1)
# fix scrollview refs
b.d[sv]['_N$content']={'__id__':ct}; b.d[sv]['content']={'__id__':ct}
# 分页
ph=213*S; py=H/2-ph/2
pg=b.node(1,'分页',750,ph,0,-H/2+ph/2)
b.sprite(pg,sf('ep_pager'))
b.widget(pg,4,bottom=0)
pe=b.add_raw_copy(pg,pg_tpl)
b.d[sv]['page']={'__id__':pe}
# pager hits
for nm,sx,ww in [('首页',99,96),('上一页',236,96),('下一页',614,96),('尾页',750,96)]:
    nd=b.node(pg,nm,ww,92,(sx-425)*S,5)
    b.button(nd)
pill=b.node(pg,'V8页码底框',210,64,0,5)
pgtext=b.node(pg,'页码',220,64,0,5)
b.label(pgtext,'0',fs=34,lh=40,color=(58,22,10,255),font=None,outline=None)
# save
b.save(OLD,pretty=False)
print('escape saved objs',len(b.d),'sv',sv,'page',pe)
