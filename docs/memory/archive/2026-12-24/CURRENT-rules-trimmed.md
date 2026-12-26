# 2026-12-24 持续规则任务归档条目

## 2026-12-21 结算页牌局回顾 / 文字牌谱 V19 1:1 落地
- 按两张参考图切出 25 张 3x 贴图（`assets/V10/59-牌局结算回顾-V19/`）及 4 张决策徽章（`resources/other/牌谱V19/`）；重建 `panelRecordInfo.prefab` 的 `牌局回顾`（背景/标题/徽标/信息条/回顾列表/文字牌谱/分页，Widget 兼容 1334/1624），重做 `回顾对象2.prefab` 与 `文字牌谱对象2.prefab`。
- `panelRecordInfo.ts` 增加 V19 双态视觉切换、牌谱手风琴、信息条刷新与徽章路径；`panelGameView.ts` 增加结算行状态文字/手牌布局/`LayoutSettlePaipu`。轮次盒 `settle_paipu_round_bg_v19.png` 改为 1x 704×160 九宫格（meta border 40/40/36/36，保留原图左右红边/圆角/底部红光，擦净“▶ 第二轮”）；Cocos 2.4 SLICED 按逻辑像素用 border，3x/2x 贴图配同倍率 border 会放大圆角，故改 1x。文字牌谱三轮固定全展开。游戏内（`panelGameView`）文字牌谱轮次框 `assets/V10/20-牌局回顾与文字牌谱/review_round_bg_v10.png` 同样由 2x 1198×240 改 1x 599×120（border 26/27），修复运行时圆角放大。赢家正分颜色改为红色 `(255,74,84)`。待 Creator 导入与实机确认；未提交。见[交接](handoffs/2026-12-21-settle-review-v19.md)。

## 2026-12-21 带入积分弹窗 V23 1:1 落地
- 按 1111×1416 效果图新增 `assets/V10/65-带入积分V23/` 10 张切图（底图烘焙标题/关闭/固定美术字并擦动态区、金额框、落座胶囊、汇总卡、取消/确认、滑杆底/填充/旋钮、钻石前缀），同步改造 `panelGameView.prefab` 与 `drh8.fire` 的 `带入窗口`，重排动态 Label/滑块/按钮并加 LabelOutline；`BuyinDisplay.ts` 钻石余额/落座钻石 Label 改为仅输出数字（前缀烘焙进切图）。JSON/引用静态校验通过，PIL 预览见 `design-previews/效果图V10-new/66-带入积分V23/`；滑块 Fill 已改左端对齐滑轨并加深圆头切图（SLICED），待 Creator 导入、TS 编译与真机确认，未提交。见[交接](handoffs/2026-12-21-buyin-v23.md)。
