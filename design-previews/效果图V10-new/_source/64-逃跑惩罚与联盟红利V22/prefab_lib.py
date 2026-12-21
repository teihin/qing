# -*- coding: utf-8 -*-
import json, copy, random, string

PINGFF='fd7307b2-666e-4c26-963d-59f787cad6fb'
MATERIAL='eca5d2f2-8ef6-41c2-bbe6-f9c79d09c432'

def _rand_id(n=22):
    chars=string.ascii_letters+string.digits+'+/'
    return ''.join(random.choice(chars) for _ in range(n))

def load_json(path):
    s=open(path).read()
    return json.loads(s), ('\n' in s[:200])

def save_json(path,d,pretty=False):
    if pretty:
        out=json.dumps(d,indent=2,ensure_ascii=False)
    else:
        out=json.dumps(d,separators=(',',':'),ensure_ascii=False)
    open(path,'w').write(out)

class Builder:
    def __init__(self, root_name, width=750, height=1624, root_script=None):
        self.d=[
            {"__type__":"cc.Prefab","_name":"","_objFlags":0,"_native":"","data":{"__id__":1},"optimizationPolicy":0,"asyncLoadAssets":False,"readonly":False},
        ]
        self.root=1
        n=self._new_node_raw(root_name,None,width,height,0,0,0.5,0.5,True)
        self.d.append(n)
        n['_prefab']={"__id__":self._add({"__type__":"cc.PrefabInfo","root":{"__id__":1},"asset":{"__id__":0},"fileId":"","sync":False})}
        self.nodes=[1]
        if root_script: self.add_comp(1,copy.deepcopy(root_script))
        self.widget(1,45,0,0,0,0)
    def _add(self,o):
        self.d.append(o); return len(self.d)-1
    def _new_node_raw(self,name,parent,w,h,x,y,ax,ay,active,scale=1):
        return {
            "__type__":"cc.Node","_name":name,"_objFlags":0,"_parent":None if parent is None else {"__id__":parent},"_children":[],
            "_active":active,"_components":[],"_prefab":None,"_opacity":255,
            "_color":{"__type__":"cc.Color","r":255,"g":255,"b":255,"a":255},
            "_contentSize":{"__type__":"cc.Size","width":w,"height":h},
            "_anchorPoint":{"__type__":"cc.Vec2","x":ax,"y":ay},
            "_trs":{"__type__":"TypedArray","ctor":"Float64Array","array":[x,y,0,0,0,0,1,scale,scale,1]},
            "_eulerAngles":{"__type__":"cc.Vec3","x":0,"y":0,"z":0},
            "_skewX":0,"_skewY":0,"_is3DNode":False,"_groupIndex":0,"groupIndex":0,"_id":""
        }
    def node(self,parent,name,w,h,x=0,y=0,ax=0.5,ay=0.5,active=True,scale=1):
        idx=len(self.d)
        n=self._new_node_raw(name,parent,w,h,x,y,ax,ay,active,scale)
        self.d.append(n)
        pidx=self._add({"__type__":"cc.PrefabInfo","root":{"__id__":1},"asset":{"__id__":0},"fileId":_rand_id(),"sync":False})
        n['_prefab']={"__id__":pidx}
        if parent is not None:
            self.d[parent]['_children'].append({"__id__":idx})
        return idx
    def add_comp(self,node,obj):
        obj['node']={"__id__":node}
        idx=self._add(obj)
        self.d[node]['_components'].append({"__id__":idx})
        return idx
    def set_size(self,node,w,h):
        self.d[node]['_contentSize']={"__type__":"cc.Size","width":w,"height":h}
    def set_pos(self,node,x,y):
        self.d[node]['_trs']['array'][0]=x; self.d[node]['_trs']['array'][1]=y
    def set_anchor(self,node,ax,ay):
        self.d[node]['_anchorPoint']={"__type__":"cc.Vec2","x":ax,"y":ay}
    def set_color(self,node,r,g,b,a=255):
        self.d[node]['_color']={"__type__":"cc.Color","r":r,"g":g,"b":b,"a":a}
    def sprite(self,node,sf,type=0,sizeMode=0,trimmed=False,enabled=True):
        o={"__type__":"cc.Sprite","_name":"","_objFlags":0,"node":None,"_enabled":enabled,
           "_materials":[{"__uuid__":MATERIAL}],"_srcBlendFactor":770,"_dstBlendFactor":771,
           "_spriteFrame":{"__uuid__":sf,"__expectedType__":"cc.SpriteFrame"} if sf else None,
           "_type":type,"_sizeMode":sizeMode,"_fillType":0,"_fillCenter":{"__type__":"cc.Vec2","x":0,"y":0},
           "_fillStart":0,"_fillRange":0,"_isTrimmedMode":trimmed,"_atlas":None,"_id":""}
        return self.add_comp(node,o)
    def widget(self,node,flags=17,top=0,bottom=0,left=0,right=0,hc=0,vc=0,enabled=True):
        n=self.d[node]; sz=n['_contentSize']
        o={"__type__":"cc.Widget","_name":"","_objFlags":0,"node":None,"_enabled":enabled,"alignMode":1,"_target":None,
           "_alignFlags":flags,"_left":left,"_right":right,"_top":top,"_bottom":bottom,"_verticalCenter":vc,"_horizontalCenter":hc,
           "_isAbsLeft":True,"_isAbsRight":True,"_isAbsTop":True,"_isAbsBottom":True,"_isAbsHorizontalCenter":True,"_isAbsVerticalCenter":True,
           "_originalWidth":sz['width'],"_originalHeight":sz['height'],"_id":""}
        return self.add_comp(node,o)
    def label(self,node,text,fs=24,lh=None,color=(238,226,204,255),halign=1,valign=1,overflow=2,font=PINGFF,wrap=False,outline=None,shadow=None,style=0):
        n=self.d[node]; n['_color']={"__type__":"cc.Color","r":color[0],"g":color[1],"b":color[2],"a":color[3]}
        o={"__type__":"cc.Label","_name":"","_objFlags":0,"node":None,"_enabled":True,"_materials":[{"__uuid__":MATERIAL}],
           "_useOriginalSize":False,"_string":text,"_N$string":text,"_fontSize":fs,"_lineHeight":lh if lh else round(fs*1.2),
           "_enableWrapText":wrap,"_N$file":{"__uuid__":font} if font else None,"_isSystemFontUsed":font is None,
           "_spacingX":0,"_batchAsBitmap":False,"_styleFlags":style,"_underlineHeight":0,"_N$horizontalAlign":halign,"_N$verticalAlign":valign,
           "_N$fontFamily":"Arial","_N$overflow":overflow,"_N$cacheMode":0,"_id":""}
        self.add_comp(node,o)
        if outline:
            r,g,b,a,w=outline
            self.add_comp(node,{"__type__":"cc.LabelOutline","_name":"","_objFlags":0,"node":None,"_enabled":True,
                "_color":{"__type__":"cc.Color","r":r,"g":g,"b":b,"a":a},"_width":w,"_id":""})
        if shadow:
            r,g,b,a,ox,oy,blur=shadow
            self.add_comp(node,{"__type__":"cc.LabelShadow","_name":"","_objFlags":0,"node":None,"_enabled":True,
                "_color":{"__type__":"cc.Color","r":r,"g":g,"b":b,"a":a},"_offset":{"__type__":"cc.Vec2","x":ox,"y":oy},"_blur":blur,"_id":""})
        return node
    def button(self,node,interactable=True,zoom=0.9):
        o={"__type__":"cc.Button","_name":"","_objFlags":0,"node":None,"_enabled":True,
           "_normalMaterial":{"__uuid":MATERIAL},"_grayMaterial":None,"duration":0.1,"zoomScale":zoom,"clickEvents":[],
           "_N$interactable":interactable,"_N$enableAutoGrayEffect":False,"_N$transition":3,"transition":3,
           "_N$normalColor":{"__type__":"cc.Color","r":255,"g":255,"b":255,"a":255},
           "_N$pressedColor":{"__type__":"cc.Color","r":211,"g":211,"b":211,"a":255},
           "pressedColor":{"__type__":"cc.Color","r":211,"g":211,"b":211,"a":255},
           "_N$hoverColor":{"__type__":"cc.Color","r":255,"g":255,"b":255,"a":255},
           "hoverColor":{"__type__":"cc.Color","r":255,"g":255,"b":255,"a":255},
           "_N$disabledColor":{"__type__":"cc.Color","r":124,"g":124,"b":124,"a":255},
           "_N$normalSprite":None,"_N$pressedSprite":None,"pressedSprite":None,"_N$hoverSprite":None,"hoverSprite":None,
           "_N$disabledSprite":None,"_N$target":None,"_id":""}
        return self.add_comp(node,o)
    def mask(self,node,enabled=True):
        o={"__type__":"cc.Mask","_name":"view<Mask>","_objFlags":0,"node":None,"_enabled":enabled,
           "_materials":[{"__uuid":MATERIAL}],"_spriteFrame":None,"_type":0,"_segments":64,"_N$alphaThreshold":0,"_N$inverted":False,"_id":""}
        return self.add_comp(node,o)
    def layout_vertical(self,node,spacing=10,resize=1,width=0):
        n=self.d[node]; sz=n['_contentSize']
        o={"__type__":"cc.Layout","_name":"","_objFlags":0,"node":None,"_enabled":True,
           "_layoutSize":{"__type__":"cc.Size","width":width or sz['width'],"height":sz['height']},"_resize":resize,
           "_N$layoutType":2,"_N$cellSize":{"__type__":"cc.Size","width":40,"height":40},"_N$startAxis":0,
           "_N$paddingLeft":0,"_N$paddingRight":0,"_N$paddingTop":0,"_N$paddingBottom":0,
           "_N$spacingX":0,"_N$spacingY":spacing,"_N$verticalDirection":1,"_N$horizontalDirection":0,"_N$affectedByScale":False,"_id":""}
        return self.add_comp(node,o)
    def block_input(self,node):
        return self.add_comp(node,{"__type__":"cc.BlockInputEvents","_name":"","_objFlags":0,"node":None,"_enabled":True,"_id":""})
    def add_raw_copy(self,node,template,updates=None):
        o=copy.deepcopy(template)
        if updates:
            for k,v in updates.items(): o[k]=v
        return self.add_comp(node,o)
    def save(self,path,pretty=False):
        save_json(path,self.d,pretty=pretty)

def find_node(d,name):
    for i,o in enumerate(d):
        if o.get('__type__')=='cc.Node' and o.get('_name')==name: return i
    return None

def find_comp(d,node_idx,comp_type):
    for c in d[node_idx].get('_components',[]):
        o=d[c['__id__']]
        if o.get('__type__')==comp_type: return c['__id__']
    return None
