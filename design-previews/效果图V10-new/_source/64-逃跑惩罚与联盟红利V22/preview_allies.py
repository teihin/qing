# -*- coding: utf-8 -*-
import sys, json, copy, glob, os
sys.path.insert(0,'/tmp/v22')
from render_preview import *
ROOT='/Volumes/SSD/qing'
# refresh SFMAP to include all assets metas
for meta in glob.glob(os.path.join(ROOT,'assets/**/*.meta'),recursive=True):
    m=json.load(open(meta))
    for k,v in m.get('subMetas',{}).items(): SFMAP[v['uuid']]=meta[:-5]
p=os.path.join(ROOT,'assets/resources/UI/panelMain.prefab')
d=json.load(open(p))
def by_id(i): return d[i]
def clone_subtree(idx,parent_new):
    # deep copy node & its components/prefabinfo; append to d
    src=d[idx]; n=len(d)
    node=copy.deepcopy(src)
    d.append(node)
    comps=[]
    for c in src.get('_components',[]):
        co=copy.deepcopy(d[c['__id__']]); co['node']={'__id__':n}; d.append(co); comps.append({'__id__':len(d)-1})
    node['_components']=comps
    if '_prefab' in src and isinstance(src['_prefab'],dict):
        pi=copy.deepcopy(d[src['_prefab']['__id__']]); d.append(pi); node['_prefab']={'__id__':len(d)-1}
    node['_parent']={'__id__':parent_new}
    kids=[]
    for ch in src.get('_children',[]):
        kids.append({'__id__': clone_subtree(ch['__id__'],n)})
    node['_children']=kids
    return n

root=4051
d[root]['_active']=True; d[root]['_contentSize']={'__type__':'cc.Size','width':750,'height':1624}
# apply runtime layout allies on 1624
panel=4057; half=752
d[panel]['_contentSize']={'__type__':'cc.Size','width':702,'height':1504}; d[panel]['_trs']['array'][0]=0; d[panel]['_trs']['array'][1]=0
d[4058]['_trs']['array'][:2]=[0,half-38]
d[4076]['_trs']['array'][:2]=[300,half-40]
d[4080]['_trs']['array'][:2]=[0,half-123]
d[4083]['_active']=False
d[4093]['_active']=False
listTop=226; lh=1504-listTop-101
d[4096]['_trs']['array'][:2]=[0,half-listTop-lh/2]; d[4096]['_contentSize']={'__type__':'cc.Size','width':678,'height':lh}
d[4097]['_trs']['array'][:2]=[0,0]; d[4097]['_contentSize']={'__type__':'cc.Size','width':678,'height':lh}
d[4098]['_contentSize']={'__type__':'cc.Size','width':678,'height':lh}; d[4098]['_trs']['array'][0]=0; d[4098]['_trs']['array'][1]=lh/2
d[4156]['_active']=False; d[4166]['_active']=False; d[4169]['_active']=False
d[4179]['_trs']['array'][:2]=[0,-half+62]
d[4153]['_active']=False
# hide 标题图 all except 盟友管理
d[4065]['_active']=False; d[4068]['_active']=False; d[4071]['_active']=True
# set header
for c in d[4080]['_components']:
    co=d[c['__id__']]
    if co['__type__']=='cc.Label': co['_string']='观潮洛 联盟池：307559 元'

template=4099
items=[('天天吃嘎嘎','689000','平安健康',3748,100),('西南调度','558022','躲猫猫开始',0,100),('牛皇庙','356459','得得',0,100),('KPC传奇','335950','毒王',0,100),('丁二黄+','298585','丁二皇',0,100)]
# clear content children
d[4098]['_children']=[]
pitch=232; topPad=12
for idx,(nm,cid,owner,quota,pct) in enumerate(items):
    rn=clone_subtree(template,4098)
    r=d[rn]; r['_active']=True; r['_name']='盟友_'+cid
    r['_contentSize']={'__type__':'cc.Size','width':570,'height':220}
    r['_trs']['array'][0]=0; r['_trs']['array'][1]=-(topPad+110)-idx*pitch
    d[4098]['_children'].append({'__id__':rn})
    # find children
    def ch(n,name):
        for k in d[n]['_children']:
            if d[k['__id__']]['_name']==name: return k['__id__']
        return None
    # positions/labels
    avatar=ch(rn,'头像'); d[avatar]['_trs']['array'][:2]=[-226,46]
    name=ch(rn,'姓名'); d[name]['_trs']['array'][:2]=[43,74]; d[name]['_contentSize']={'__type__':'cc.Size','width':386,'height':34}
    pid=ch(rn,'玩家ID'); d[pid]['_trs']['array'][:2]=[43,42]; d[pid]['_contentSize']={'__type__':'cc.Size','width':420,'height':28}
    def setlabel(n,txt,fs=None):
        for c in d[n]['_components']:
            co=d[c['__id__']]
            if co['__type__']=='cc.Label':
                co['_string']=txt
                if fs: co['_fontSize']=fs; co['_lineHeight']=int(fs*1.2)
    setlabel(name,nm+(('（大盟主）' if idx==0 else '')))
    setlabel(pid,f'俱乐部ID: {cid}  盟主：{owner}',22)
    quotaN=ch(rn,'盟友额度'); d[quotaN]['_active']=True; d[quotaN]['_trs']['array'][:2]=[43,10]; d[quotaN]['_contentSize']={'__type__':'cc.Size','width':386,'height':24}; setlabel(quotaN,f'俱乐部额度：{quota} 元',20)
    pctN=ch(rn,'盟友比例'); d[pctN]['_active']=True; d[pctN]['_trs']['array'][:2]=[43,-22]; d[pctN]['_contentSize']={'__type__':'cc.Size','width':386,'height':24}; setlabel(pctN,f'盟主比例：{pct}%',20)
    for bname,bx,txt,artnew in [('管理拒绝',-166,'减少额度','美术字_减少额度'),('管理同意',0,'增加额度','美术字_增加额度')]:
        b=ch(rn,bname); d[b]['_trs']['array'][:2]=[bx,-72]; d[b]['_contentSize']={'__type__':'cc.Size','width':160,'height':54}
        txtN=ch(b,'文字'); d[txtN]['_contentSize']={'__type__':'cc.Size','width':150,'height':44}; setlabel(txtN,txt)
        d[ch(b,'美术字')]['_active']=False
        na=ch(b,artnew)
        if na: d[na]['_active']=True
    adj=ch(rn,'盟友比例调整'); d[adj]['_active']=True; d[adj]['_trs']['array'][:2]=[166,-72]; d[adj]['_contentSize']={'__type__':'cc.Size','width':160,'height':54}
    at=ch(adj,'文字'); d[at]['_contentSize']={'__type__':'cc.Size','width':150,'height':44}; setlabel(at,'调整比例',25)
# render
c=Image.new('RGBA',(750,1624),(25,25,30,255))
render(d,root,c)
c.convert('RGB').save('/tmp/v22/prev_allies.png')
print('rendered')
