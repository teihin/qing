# -*- coding: utf-8 -*-
import sys, json, os
sys.path.insert(0,'/tmp/v22')
from prefab_lib import *
ROOT='/Volumes/SSD/qing'
MAN=json.load(open('/tmp/v22/manifest_all.json'))
def sf(n): return MAN[n]['sf']
CREAM=(239,225,194,255); GOLD=(232,200,138,255); OUTL=(22,8,6,170,1)

def build_escape_row():
    p=os.path.join(ROOT,'assets/resources/Prefabs/逃跑惩罚记录对象.prefab')
    b=Builder('逃跑惩罚记录对象',width=702,height=96)
    b.sprite(1,sf('ep_row'))
    b.widget(1,40,left=0,right=0)
    cols=[('time',-284.1,120,24,'—',CREAM),('name',-140.3,160,24,'—',CREAM),('money',5.3,140,24,'—',(167,231,29,255)),
          ('club',149.1,150,22,'—',GOLD),('room',287.6,150,22,'—',GOLD)]
    for nm,x,w,fs,txt,col in cols:
        nd=b.node(1,nm,w,32,x,0)
        b.label(nd,txt,fs=fs,lh=30,color=col,outline=OUTL)
    pnd=b.node(1,'待结转',150,20,149.1,-19,active=False)
    b.label(pnd,'待结转',fs=17,lh=20,color=(216,168,112,255),outline=OUTL)
    for x in [-211.8,-66.2,77.6,220.6]:
        nd=b.node(1,'V8列分隔',4,56,x,0)
        b.sprite(nd,sf('row_sep'))
    b.save(p,pretty=False); print('escape row saved',len(b.d))

def build_quota_row():
    p=os.path.join(ROOT,'assets/resources/Prefabs/额度授权记录对象.prefab')
    b=Builder('额度授权记录对象',width=702,height=96)
    b.sprite(1,sf('qg_row_new'))
    b.widget(1,40,left=0,right=0)
    # 时间 / 归属人(主+副) / 变动额 / 余额
    C1=-276.6; C2=-88.7; C3=112.1; C4=285.9
    nd=b.node(1,'time',140,30,C1,0); b.label(nd,'—',fs=22,lh=28,color=CREAM,outline=OUTL)
    nd=b.node(1,'type',160,30,C2,13); b.label(nd,'—',fs=23,lh=28,color=GOLD,outline=OUTL)
    nd=b.node(1,'typelabel',190,22,C2,-16); b.label(nd,'—',fs=17,lh=22,color=(206,176,128,255),outline=OUTL)
    nd=b.node(1,'count',150,36,C3,0); b.label(nd,'—',fs=24,lh=30,color=(255,90,72,255),outline=OUTL)
    nd=b.node(1,'now',140,32,C4,0); b.label(nd,'—',fs=23,lh=28,color=(238,226,204,255),outline=OUTL)
    for x in [-193.2,4.4,210.0]:
        nd=b.node(1,'V8列分隔',4,54,x,0); b.sprite(nd,sf('row_sep'))
    # 图标节点保留契约但透明（脚本会把 quota 置为 active）
    for k in ['in','out','quota','game']:
        nd=b.node(1,'V8类型图标_'+k,4,4,0,0,active=False)
    b.save(p,pretty=False); print('quota row saved',len(b.d))

build_escape_row()
if '--quota' in sys.argv: build_quota_row()
