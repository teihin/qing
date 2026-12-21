# -*- coding: utf-8 -*-
import sys, json, copy, os
sys.path.insert(0,'/tmp/v22')
from prefab_lib import *
ROOT='/Volumes/SSD/qing'
MAN=json.load(open('/tmp/v22/manifest_all.json'))
def sf(n): return MAN[n]['sf']
S=750/850.0; H=1624
P=os.path.join(ROOT,'assets/resources/UI/panelQuotaGrantRecord.prefab')
od=json.load(open(P))
oldroot_script=None
for c in od[1]['_components']:
    o=od[c['__id__']]
    if not o['__type__'].startswith('cc.'): oldroot_script=o; break
sv_tpl=od[find_comp(od,35,'0d83fc3wRhLQ5psw1ZE2ymI')]
pg_tpl=od[find_comp(od,48,'e5505goZe9Jt5n5drSPXovA')]

b=Builder('panelQuotaGrantRecord',root_script=oldroot_script)
bg=b.node(1,'背景',750,H,0,0); b.sprite(bg,sf('qg_bg')); b.widget(bg,45,0,0,0,0)
# 标题栏
th=162*S; tb=b.node(1,'标题栏',750,th,0,H/2-th/2)
b.sprite(tb,sf('qg_titlebar')); b.widget(tb,17,top=0)
cl=b.node(tb,'关闭',96,96,(-375+73*S), th/2-77*S); b.button(cl)
# 横幅
bh=352*S; bt=150*S; bn=b.node(1,'横幅',750,bh,0,H/2-(bt+bh/2))
b.sprite(bn,sf('qg_banner')); b.widget(bn,17,top=bt)
# 分节标题
sh=77*S; st=495*S; sn=b.node(1,'分节标题',750,sh,0,H/2-(st+sh/2))
b.sprite(sn,sf('qg_section')); b.widget(sn,17,top=st)
# 表头
hh=117*S; ht=565*S; hd=b.node(1,'表头',750,hh,0,H/2-(ht+hh/2))
b.sprite(hd,sf('qg_header')); b.widget(hd,17,top=ht)
# 列表
lt=682*S; lb=H-1638*S; lh=H-lt-lb; ly=H/2-(lt+lh/2)
lst=b.node(1,'列表',702,lh,0,ly)
b.widget(lst,45,top=lt,bottom=lb,left=24,right=24)
sv=b.add_raw_copy(lst,sv_tpl)
vw=b.node(lst,'view',702,lh,0,0); b.widget(vw,45,0,0,0,0); b.mask(vw)
ct=b.node(vw,'content',702,96,0,lh/2,ax=0.5,ay=1.0); b.widget(ct,41,top=0,left=0,right=0); b.layout_vertical(ct,spacing=10,resize=1)
b.d[sv]['_N$content']={'__id__':ct}; b.d[sv]['content']={'__id__':ct}
# 分页
ph=213*S; pg=b.node(1,'分页',750,ph,0,-H/2+ph/2)
b.sprite(pg,sf('qg_pager')); b.widget(pg,4,bottom=0)
pe=b.add_raw_copy(pg,pg_tpl); b.d[sv]['page']={'__id__':pe}
for nm,sx,ww in [('首页',99,96),('上一页',236,96),('下一页',614,96),('尾页',750,96)]:
    nd=b.node(pg,nm,ww,92,(sx-425)*S,5); b.button(nd)
b.node(pg,'V8页码底框',210,64,0,5)
pt=b.node(pg,'页码',220,64,0,5); b.label(pt,'0',fs=34,lh=40,color=(58,22,10,255),font=None)
b.save(P,pretty=False); print('quota saved',len(b.d))
