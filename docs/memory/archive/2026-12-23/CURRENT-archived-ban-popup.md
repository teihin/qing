# 2026-12-23 归档：CURRENT 精简条目（封号弹窗换肤）

## 2026-12-22 牌局回顾/结算回顾与返回修正（待 Creator/真机验证）
- 牌桌内回顾：`drh8.fire` 内嵌列表 Layout `spacingY`=2（覆盖预制体，必须改场景）；`回顾对象.prefab` 行高160、牌80×106；`牌组1/2` Layout `spacingX`=6，组中心 -77/+95、卡 ±43（间距均6）。结算内回顾：`回顾对象2.prefab` 牌80×106、Layout `spacingX`=6、组中心 ±86、`line` y=-57；`panelGameView.ts` 宽行分支 ±86。
- `panelRecordInfo.prefab` 回顾返回热区校准到烘焙箭头中心 (-315,-54)、84×84；非牌桌场景 `关闭`/`关闭上上层` 统一 `closePanelByName`（不再只隐藏回顾子页把结算主页留在上面），并给战绩/回顾异步回调加面板销毁保护。TS 转译与 Prefab 数值检查通过，未提交。见[交接1](handoffs/2026-12-22-review-hand-card-v35d.md)、[交接2](handoffs/2026-12-22-review-settle-return-v36.md)。
