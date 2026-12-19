# -*- coding: utf-8 -*-
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from render_previews_v10 import *
PM = os.path.join(ROOT, 'assets/resources/UI/panelMain.prefab')
RP = os.path.join(ROOT, 'assets/resources/Prefabs/金币流向对象.prefab')
# 底板
d = json.load(open(PM, encoding='utf-8'))
S = 3175; d[S]['_active'] = True
lo = {}
i = find_idx(d, S, '页码'); lo[i] = '1/2'
cv = Image.new('RGBA', (750, 1624), (0, 0, 0, 255))
Renderer(d, cv, S, 375, 812, label_override=lo).render()
rows = [
    ('12/19 12:48', '惩罚收入', '+222', '1326686'),
    ('12/19 00:13', '惩罚收入', '+1224', '1326464'),
    ('12/18 22:40', '惩罚收入', '+378', '1325240'),
    ('12/18 21:11', '惩罚收入', '+139', '1324862'),
    ('12/18 21:11', '结算', '+1327', '1324723'),
    ('12/18 21:10', '带入', '-1000', '1323396'),
    ('12/18 21:06', '结算', '+900', '1324396'),
    ('12/18 21:05', '带入', '-1000', '1323496'),
]
for idx, (tm, tp, ct, nw) in enumerate(rows):
    r = json.load(open(RP, encoding='utf-8'))
    r[1]['_active'] = True
    # 激活 game 图标
    ic = find_idx(r, 1, 'V8类型图标_game'); r[ic]['_active'] = True
    lo = {}; lc = {}
    lo[find_idx(r, 1, 'time')] = tm
    lo[find_idx(r, 1, 'type')] = tp
    lo[find_idx(r, 1, 'count')] = ct
    lo[find_idx(r, 1, 'now')] = nw
    lc[find_idx(r, 1, 'count')] = (255, 90, 72) if ct.startswith('+') else (167, 231, 29)
    rc = Image.new('RGBA', (690, 84), (0, 0, 0, 0))
    Renderer(r, rc, 1, 345, 42, label_override=lo, label_color=lc).render()
    x = 30; y = 549 + idx * int(round(84 + 11.5))
    cv.alpha_composite(rc, (x, y))
    v = 765  # unused
cv.convert('RGB').save('/tmp/batch42/prev_3_coinflow_rows.png')
print('ok')
