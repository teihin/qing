# -*- coding: utf-8 -*-
import os, json, sys
sys.path.insert(0, os.path.dirname(__file__))
from v10_batch_utils import *
import numpy as np
from PIL import Image, ImageDraw

D = load_design("IMG_5066")
plate = D.copy()
# 抹掉示例列表区（ScrollView 行承载）
plate = inpaint_v(plate, (24, 542, 727, 1336), 536, 1342)
IDS = {"plate": make_asset("cf_plate", plate)}

# 干净页码金底（保留设计高光，仅抹掉示例 1/2），运行时覆盖 plate 原位置
pill = crop(D, (283, 1416, 466, 1498))
pill = clean_h_avg(pill, (54, 16, 126, 74), 5)
IDS["pill"] = make_asset("cf_pill", pill)

# 行底板：取第一行，用无内容的竖向玻璃渐变干净条带平铺内部，保留胶囊边框与底光
row = crop(D, (29, 548, 719, 632))
ra = np.array(row)
strip = ra[16:148, 302:330, :]  # 2x：逻辑 x180..194、y8..74 的干净玻璃列（时间与分隔线之间）
for x in range(22, 1358):
    ra[16:148, x, :] = strip[:, (x - 22) % strip.shape[1], :]
row = Image.fromarray(ra)
overwrite_png(os.path.join(ROOT, "assets/V10/04-我的/coinflow/cf_row.png"), row)

# 类型圆图标：从第一行圆形图标裁切并做圆形透明蒙版，覆盖四个类型图标
ic = crop(D, (208, 561, 260, 613)).convert("RGBA")
w, h = ic.size
mask = Image.new("L", (w * 4, h * 4), 0)
ImageDraw.Draw(mask).ellipse((2, 2, w * 4 - 3, h * 4 - 3), fill=255)
mask = mask.resize((w, h), Image.LANCZOS)
ic.putalpha(mask)
for nm in ("ic_cf_in", "ic_cf_out", "ic_cf_gift", "ic_cf_game"):
    overwrite_png(os.path.join(ROOT, "assets/V10/04-我的/coinflow/%s.png" % nm), ic)

json.dump(IDS, open(os.path.join(os.path.dirname(__file__), "coinflow_asset_uuids.json"), "w"))
print("coinflow done")
