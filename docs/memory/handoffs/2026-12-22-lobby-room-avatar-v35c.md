# 2026-12-22 大厅房间列表头像与名字放大

## 改动
- `assets/resources/UI/panelMain.prefab` 房间对象模板（索引 156，`scrollview2.itemPrefab`）8 个玩家槽位（玩家1～玩家8）：
  - `mask` 与 `mask/img` 44×44 → 54×54，`mask` Widget 四边偏移改为 left/right 9、top/bottom 15（父槽位 72×84），`img` Widget 归零；
  - `头像环` 58×58 → 66×66；`空位图标` 48×48 → 56×56；
  - `名字` Label 字号 13→16、行高 16→20、节点 68×16 → 80×20、位置 y -32→-38，保持居中与描边；
  - 侧边两列槽位 x 由左 -138.5 / 右 139 内收为 ±134，避免 80 宽名字贴卡片边缘，竖向位置不变（137.5/36.5/-50/-134.5 与右侧 137.5/37.5/-50/-136.5）。
- `assets/scripts/common/ScrollItem.ts`：`FormatPlayerName` 的 maxWidth 11→9、注释同步为节点宽 80，避免放大字号后长名字被 SHRINK 缩得过小。
- 备份：`/tmp/panelMain.prefab.before-room-avatar`；未改 `resources/Prefabs/房间对象.prefab`（旧版未参与虚拟列表）。

## 验证与未完成
- 已做：`ScrollItem.ts` TS 转译 0 诊断；Prefab JSON 可解析、8 槽位目标尺寸/位置核对；按 Prefab 参数合成 `355×401 @2x` 房间卡片预览，确认头像/名字放大且相邻槽位、卡片边缘无重叠。
- 未做：Creator 导入/运行态实机确认；未提交/推送。


## 追加放大（用户要求“头像可以再大一点”）
- 头像 mask/img 54→**64×64**（mask Widget：left/right 4、top/bottom 10，父槽位 72×84；img Widget 四边 0）；头像环 66→**80×80**；空位图标 56→**68×68**。
- 两侧槽位 x 保持 ±134，四行 y 统一均分为 **134 / 42 / -50 / -142**（左右一致），名字节点 y -38→**-43**、字号 16 / 80×20 不变。
- 已用同一套 Prefab 参数重绘 `355×401 @2x` 合成预览：头像明显放大，相邻行名字与下一行头像环无重叠，底部仍在卡片内。备份 `/tmp/panelMain.prefab.before-room-avatar2`；未提交。
