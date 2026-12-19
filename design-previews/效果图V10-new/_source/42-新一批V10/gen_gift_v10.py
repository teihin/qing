# -*- coding: utf-8 -*-
import os, json, sys
sys.path.insert(0, os.path.dirname(__file__))
from v10_batch_utils import *

D = load_design("IMG_5067")
plate = D.copy()
# 擦除三个输入框的占位文案（动态 EditBox 承载），逐列纵向插值避免色块与边界黑线
plate = inpaint_h_smooth(plate, (300, 450, 470, 489), 6)
plate = inpaint_h_smooth(plate, (302, 542, 498, 580), 6)
plate = inpaint_h_smooth(plate, (302, 635, 500, 673), 6)
IDS = {"plate": make_asset("gf_plate", plate)}

# 干净页码金底（保留设计高光，仅抹掉示例数字 0），运行时作为 页码底 覆盖在 plate 原位置
pill = crop(D, (283, 1428, 468, 1508))
pill = clean_h_avg(pill, (62, 16, 124, 72), 5)
IDS["pill"] = make_asset("gf_pill", pill)
json.dump(IDS, open(os.path.join(os.path.dirname(__file__), "gift_asset_uuids.json"), "w"))
print("gift done")
