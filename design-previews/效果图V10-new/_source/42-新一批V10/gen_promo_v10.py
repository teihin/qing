# -*- coding: utf-8 -*-
import os, json, sys
sys.path.insert(0, os.path.dirname(__file__))
from v10_batch_utils import *

D = load_design("IMG_5070")
plate = D.copy()
# 擦除二维码图案（运行时 cc.Graphics 绘制真实二维码）
# 二维码纸面：直接填均匀米白（运行时 Graphics 绘制真实二维码覆盖）
from PIL import ImageDraw as _ID
_dr = _ID.Draw(plate)
_dr.rectangle(box2((222, 470, 532, 788)), fill=(246, 238, 218, 255))
# 擦除示例邀请码 610906
plate = inpaint_h(plate, (76, 952, 260, 998), 70, 268)
# 擦除示例下载地址两行
plate = inpaint_h(plate, (74, 1062, 480, 1118), 64, 500)
# 擦除「复制」按钮（保留独立切图，便于无俱乐部时整行隐藏）
plate = inpaint_h(plate, (566, 942, 684, 996), 556, 688)
IDS = {"plate": make_asset("pm_plate", plate)}
IDS["copy_btn"] = make_asset("pm_copy_btn", crop(D, (570, 944, 681, 995)))
json.dump(IDS, open(os.path.join(os.path.dirname(__file__), "promo_asset_uuids.json"), "w"))
print("promo done")
