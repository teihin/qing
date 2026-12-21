# -*- coding: utf-8 -*-
import sys, json, copy, os
sys.path.insert(0,'/tmp/v22')
from prefab_lib import *
ROOT='/Volumes/SSD/qing'
MAN=json.load(open('/tmp/v22/manifest_all.json'))
def sf(n): return MAN[n]['sf']
S=750/850.0; H=1624
P=os.path.join(ROOT,'assets/resources/UI/panelUnionHongli.prefab')
od=json.load(open(P))
oldroot_script=None
for c in od[1]['_components']:
    o=od[c['__id__']]
    if not o['__type__'].startswith('cc.'): oldroot_script=o; break
sv_tpl=od[find_comp(od,110,'cc.ScrollView')]
claim_idx=find_node(od,'提取红利面板')

def import_subtree(b,od,old_idx,new_parent):
    seen={0,1}; order=[]
    def walk(x):
        if isinstance(x,dict):
            if '__id__' in x and isinstance(x['__id__'],int):
                collect(x['__id__'])
            else:
                for v in x.values(): walk(v)
        elif isinstance(x,list):
            for v in x: walk(v)
    def collect(idx):
        if idx in seen: return
        seen.add(idx); order.append(idx); walk(od[idx])
    collect(old_idx)
    mp={0:0,1:1}
    for old in order:
        mp[old]=len(b.d); b.d.append(copy.deepcopy(od[old]))
    def remap(x):
        if isinstance(x,dict):
            if '__id__' in x and isinstance(x['__id__'],int):
                x['__id__']=mp.get(x['__id__'],x['__id__'])
            else:
                for v in list(x.values()): remap(v)
        elif isinstance(x,list):
            for v in x: remap(v)
    for old in order: remap(b.d[mp[old]])
    root_new=mp[old_idx]
    b.d[root_new]['_parent']={'__id__':new_parent}
    b.d[new_parent]['_children'].append({'__id__':root_new})
    return root_new

b=Builder('panelUnionHongli',root_script=oldroot_script)
b.block_input(1)
CREAM=(239,225,194,255); GOLD=(232,200,138,255); OUTL=(22,8,6,170,1); CREAM2=(246,224,178,255)
# 背景
bg=b.node(1,'背景',750,H,0,0); b.sprite(bg,sf('hl_bg')); b.widget(bg,45,0,0,0,0)
# 标题栏（美术字烘焙）
th=208*S; tb=b.node(1,'标题栏',750,th,0,H/2-th/2)
b.sprite(tb,sf('hl_header')); b.widget(tb,17,top=0)
ret=b.node(tb,'返回',96,96,(-375+73*S), th/2-97*S); b.button(ret)
# 统计（三张卡）
ch=176*S; ct=222*S
stat=b.node(1,'统计',750,ch,0,H/2-(ct+ch/2)); b.widget(stat,17,top=ct)
cards=[('今日红利','hl_card_today',151,241.765,(46-151)*S,46-151),
       ('昨日红利','hl_card_yesterday',429,241.765,(324-429)*S,324-429),
       ('累计红利','hl_card_total',705,240.0,(601-705)*S,601-705)]
for nm,asset,cx_s,w,left_s,left_raw in cards:
    cx=(cx_s-425)*S
    cn=b.node(stat,nm,w,ch,cx,0); b.sprite(cn,sf(asset))
    # 数字：源左对齐起点映射到设计坐标
    lx=left_s + 80  # node width 160, anchor center
    num=b.node(cn,'num',160,62,lx,-(340.5-310)*S)
    b.label(num,'-',fs=50,lh=58,color=(250,229,171,255),outline=(30,12,4,190,2))
# 未领取条
sh=140*S; st=432*S
strip=b.node(1,'未领取底',826*S,sh,0,H/2-(st+sh/2)); b.sprite(strip,sf('hl_strip')); b.widget(strip,17,top=st)
# 未领取红利数值
nw=180; nh=50
nx=(-375+138*S)+nw/2  # 左边缘对齐源 x=138
ny=H/2-516*S
nwrap=b.node(1,'未领取红利',nw,nh,nx,ny); b.widget(nwrap,17,top=(516*S-nh/2),hc=nx)
num=b.node(nwrap,'num',nw,nh,0,0)
b.label(num,'-',fs=34,lh=42,color=(248,228,176,255),halign=0,outline=(30,12,4,190,1))
# 提取红利按钮（美术字烘焙在条上，透明点击区）
bw,bh=262,76
bx=(666-425)*S; btop=(505*S)-bh/2
btn=b.node(1,'提取红利',bw,bh,bx,H/2-(btop+bh/2)); b.button(btn); b.widget(btn,17,top=btop,hc=bx)
# 列表面板（大底板，含表头）
pw=826*S; ptop=586*S; pbot=H-(586+1059)*S; ph=H-ptop-pbot
panel=b.node(1,'列表面板',pw,ph,0,H/2-(ptop+ph/2))
b.sprite(panel,sf('hl_panel')); b.widget(panel,45,top=ptop,bottom=pbot,left=10.588,right=10.588)
# 空壳表头节点（美术表头烘焙在面板内，保留节点名契约）
hdr=b.node(1,'表头',1,1,0,0,active=False)
# 列表 ScrollView
lt=698*S; lb=H-1620*S; ll=24.7; lr=24.7; lw=750-ll-lr; lh=H-lt-lb
lst=b.node(1,'列表',lw,lh,0,H/2-(lt+lh/2))
b.widget(lst,45,top=lt,bottom=lb,left=ll,right=lr)
sv=b.add_raw_copy(lst,sv_tpl)
vw=b.node(lst,'视口',lw,lh,0,0); b.widget(vw,45,0,0,0,0); b.mask(vw)
ctn=b.node(vw,'内容',lw,lh,0,lh/2,ax=0.5,ay=1.0)
b.d[sv]['_N$content']={'__id__':ctn}; b.d[sv]['content']={'__id__':ctn}
# 记录行模板
row=b.node(ctn,'记录行',700,76,0,-38,active=False)
b.sprite(row,sf('hl_row'))
cols=[('玩家',-280.9,160,0,CREAM),('类型',-84.3,160,0,GOLD),('金额',107.6,140,0,(255,120,96,255)),('时间',272.1,190,0,CREAM)]
for nm,x,w,_,col in cols:
    nd=b.node(row,nm,w,32,x,0)
    b.label(nd,'—',fs=22,lh=28,color=col,outline=OUTL)
# 提示 + 空态图
ew,eh=308.824,218.824; etop=952*S; ew2=400; eh2=230
hint=b.node(1,'提示',ew2,eh2,0,H/2-(etop+eh/2)); b.widget(hint,17,top=etop+eh/2-eh2/2)
b.label(hint,'正在加载提取记录…',fs=24,lh=30,color=(232,210,168,255),shadow=(0,8,18,190,1,-2,2))
emp=b.node(hint,'空态图',ew,eh,0,0,active=False); b.sprite(emp,sf('hl_empty'))
# 分页
pgh=211*S; pgy=H/2-pgh/2
pager=b.node(1,'分页',750,pgh,0,-H/2+pgh/2)
b.sprite(pager,sf('hl_pager')); b.widget(pager,4,bottom=0)
for nm,sx in [('首页',196),('上一页',290),('下一页',560),('尾页',654)]:
    nd=b.node(pager,nm,88,88,(sx-425)*S,6); b.button(nd)
b.node(pager,'页码底',200,64,0,6)
pt=b.node(pager,'页码',200,64,0,6)
b.label(pt,'1 / 1',fs=24,lh=30,color=(247,230,190,255),shadow=(0,8,18,190,1,-2,2))
# 提取确认弹窗（效果图外，保留旧实现）
claim_new=import_subtree(b,od,claim_idx,1)
b.save(P,pretty=False)
print('union saved',len(b.d),'claim new idx',claim_new)
