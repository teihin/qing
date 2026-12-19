# -*- coding: utf-8 -*-
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from render_previews_v10 import *
OUTD = '/tmp/batch42'
os.makedirs(OUTD, exist_ok=True)

def find_root_child(d, name):
    for c in d[1].get('_children', []):
        if d[c['__id__']].get('_name') == name:
            return c['__id__']
    raise KeyError(name)

def render_node(prefab, idx, out, backdrop=None, overrides=None, skip=None, extra=None, active_set=None):
    d = json.load(open(prefab, encoding='utf-8'))
    d[idx]['_active'] = True
    if active_set:
        for nm, on in active_set.items():
            i = find_idx(d, idx, nm)
            if i is not None: d[i]['_active'] = bool(on)
    if skip:
        for nm in skip:
            i = find_idx(d, idx, nm)
            if i is not None: d[i]['_active'] = False
    lo = {}
    for nm, val in (overrides or {}).items():
        i = find_idx(d, idx, nm)
        if i is None: print('WARN label missing', out, nm)
        else: lo[i] = val
    cv = backdrop.copy() if backdrop is not None else Image.new('RGBA', (750, 1624), (0, 0, 0, 255))
    rd = Renderer(d, cv, idx, 375, 812, label_override=lo)
    rd.render()
    if extra: extra(cv)
    cv.convert('RGB').save(os.path.join(OUTD, out))
    print('saved', out)

def design_bg(code, dim=0.35):
    im = Image.open('/Users/yy/Downloads/%s.PNG' % code).convert('RGB').resize((750, 1624), Image.LANCZOS)
    return im.convert('RGBA')

# 1. 我的战绩
render_node(os.path.join(ROOT, 'assets/resources/UI/panelRecordList.prefab'), 1, 'prev_1_record.png',
            overrides={'总局数': '10', '总手数': '1465'})
# 2. 兑换钻石 (黑底测试)
ex = os.path.join(ROOT, 'assets/resources/UI/panelExchangeStone.prefab')
d = json.load(open(ex, encoding='utf-8'))
print('exchange root/name', d[1].get('_name'), d[1].get('_contentSize'))
render_node(ex, 1, 'prev_2_exchange.png', backdrop=Image.new('RGBA', (750, 1624), (28, 10, 10, 255)),
            overrides={'昵称': '旺旺', 'ID': 'ID: 337525', '数量': '1000'})
# 3. 金币流向
PM = os.path.join(ROOT, 'assets/resources/UI/panelMain.prefab')
render_node(PM, 3175, 'prev_3_coinflow.png', overrides={'页码': '1/2'})
# 4. 赠送记录
render_node(PM, 2159, 'prev_4_gift.png', overrides={'页码': '0'})
# 5. 加入房间
render_node(PM, 3421, 'prev_5_joinroom.png', backdrop=base_bg(750, 1624, dim=0.55, blur=2))
# 6. 加入俱乐部
render_node(PM, 3583, 'prev_6_joinclub.png', backdrop=base_bg(750, 1624, dim=0.55, blur=2))
# 7. 创建俱乐部
render_node(PM, 3533, 'prev_7_createclub.png', backdrop=base_bg(750, 1624, dim=0.55, blur=2),
            overrides={'费用提示': '创建需消耗10000钻石（当前余额184990）'},
            skip=['TEXT_LABEL'])
# 8. 游戏推广
render_node(PM, 1617, 'prev_8_promo.png',
            overrides={'V7推广ID': '610906', 'V7推广链接': 'http://72679781.tjkdplus.com.cname\nhcnamedns.com:28800/webhome/'})
