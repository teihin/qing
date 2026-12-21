# -*- coding: utf-8 -*-
import json, os
ROOT='/Volumes/SSD/qing'
k=750/1111.0
def lx(x): return round((x-555.5)*k,2)
def ly(y): return round((708-y)*k,2)
TARGETS=[ROOT+'/assets/resources/UI/panelGameView.prefab',ROOT+'/assets/Scenes/drh8.fire']
def patch(path):
    d=json.load(open(path,encoding='utf-8'))
    root=next(i for i,o in enumerate(d) if isinstance(o,dict) and o.get('_name')=='带入窗口' and any(d[c['__id__']].get('_name')=='Slider' for c in o.get('_children',[])))
    def child(n,name,idx=None):
        cand=[c['__id__'] for c in d[n].get('_children',[]) if d[c['__id__']].get('_name')==name]
        if idx is not None: return cand[idx]
        assert len(cand)==1,(name,cand); return cand[0]
    def comp(n,t):
        for c in d[n].get('_components',[]):
            co=d[c['__id__']]
            if isinstance(co,dict) and co.get('__type__')==t: return co,c['__id__']
        return None,None
    def pos(n,x,y): d[n]['_trs']['array'][0]=x; d[n]['_trs']['array'][1]=y
    def size(n,w,h): d[n]['_contentSize']={'__type__':'cc.Size','width':round(w,2),'height':round(h,2)}
    def lab(n,fs,lh=None,style=0):
        lb,_=comp(n,'cc.Label'); lb['_fontSize']=fs
        if lh: lb['_lineHeight']=lh
        lb['_styleFlags']=style
    def outline(n,col,width):
        ol,oid=comp(n,'cc.LabelOutline')
        if ol is None:
            idx=len(d)
            d.append({'__type__':'cc.LabelOutline','_name':'','_objFlags':0,'node':{'__id__':n},'_enabled':True,'_color':{'__type__':'cc.Color','r':col[0],'g':col[1],'b':col[2],'a':col[3]},'_width':width,'_id':''})
            d[n]['_components'].append({'__id__':idx})
        else:
            ol['_enabled']=True
            ol['_color']={'__type__':'cc.Color','r':col[0],'g':col[1],'b':col[2],'a':col[3]}
            ol['_width']=width
    msg=child(root,'msg'); lab(msg,88,98,0); outline(msg,(255,206,98,255),2)
    pill=child(root,'实时扣钻石'); cost=child(pill,'扣钻石数')
    pos(cost,lx(698)-lx(557),ly(505)-ly(502)); lab(cost,33,42,0); outline(cost,(248,222,140,255),1)
    mn=child(root,'V8最低值'); lab(mn,27,34,0)
    mx=child(root,'V8最高值'); pos(mx,lx(990),ly(653.5)); lab(mx,28,36,0)
    al=child(root,'已带入'); lab(al,33,41,0); outline(al,(255,255,255,255),1)
    gd=child(root,'gold'); lab(gd,33,41,0); outline(gd,(255,255,255,255),1)
    dr=child(root,'钻石余额'); lab(dr,34,42,0); outline(dr,(248,222,140,255),1)
    json.dump(d,open(path,'w',encoding='utf-8'),indent=2,ensure_ascii=False)
    print('tuned',path)
for p in TARGETS: patch(p)
