# 2026-12-22 成员列表状态配色 V33/V34（预览与游戏落地）

## 目标与范围
- 用户要求「我的成员列表」中在线、离线、游戏中、未知等所有状态使用不同颜色的文字与图标，先看效果图。
- V33 阶段仅产出设计预览；用户确认短款样式后按 V34 落地到游戏资源、Prefab 与脚本。

## 方案
- 基于现有 `design-previews/效果图V10-new/03-俱乐部/02-我的成员.png` 成员列表原图，在 6 行头像下方原位重绘状态徽章，覆盖旧版单色徽章，画面其余内容不变。
- 四态配色与图标：
  - 在线：绿色文字 `#9DFF73` + 发光圆点，深绿底/绿边。
  - 游戏中：金色文字 `#FFD25E` + 游戏手柄图标，深棕底/金边。
  - 离线：灰蓝文字 `#A7B8CA` + 月牙图标，深蓝灰底/灰蓝边。
  - 未知：天蓝文字 `#8FC6FF` + 圆圈问号图标，深蓝底/蓝边。
- 初版徽章 178×48 偏宽且文字靠左；按用户反馈改为自适应短徽章：两字状态 94×44、三字「游戏中」117×44（1500 宽预览图，即设计稿约 47×22 / 58×22），文字 23px 在框内居中，图标在左；位置保持在角色身份名「大盟主/玩家」正下方、与原徽章同基线，留出间距不重叠。

## 产出
- `design-previews/效果图V10-new/76-成员状态配色V33/01-我的成员-状态配色预览.png`（1500×3248）
- `design-previews/效果图V10-new/76-成员状态配色V33/01-我的成员-状态配色预览-750.png`（750×1624）
- `design-previews/效果图V10-new/76-成员状态配色V33/02-状态样式对照.png`（四态放大对照 + 色值）

## V34 游戏落地
- 新增 `assets/V10/77-成员状态V34/` 12 张 PNG + `.meta`：`status_bg_{online,game,offline,unknown}_{2,3}.png`（216×96/264×96 RGBA）与 `status_icon_{online,game,offline,unknown}.png`（56×56 RGBA）。
- `assets/resources/UI/panelMain.prefab` 成员行模板（索引 3813）：`状态底` 默认改 54×24 并指向 `status_bg_online_2`，`状态` 改宽 30 高 20、font14、居中、默认在线绿；追加可见 `状态图标` 与 12 个 `active=false` 的切图引用节点（`状态底_*_{2,3}`、`状态图_*`），模板子节点 49 个、无重名、全部 SpriteFrame UUID 非空。备份 `/tmp/panelMain.prefab.bak`。
- `assets/scripts/UI/ClubManagementView.ts`：新增 `statusSkin(text)`（在线 `#9DFF73`、游戏中 `#FFD25E`、离线 `#A7B8CA`、未知 `#8FC6FF`）与 `statusRefFrame(row,name)`；`fillMemberRow` 按两字 54/三字 66 宽切换 `状态底`、重置 `状态` 样式并定位图标 `(-W/2+11,-56)`、文字 `(-287,-56)`；`status()` 将 online/offline/on/off 等字符串直接归一为「在线/离线」；无 `状态图标` 的旧缓存 prefab 在线文字兜底加 `● `。状态统一位于 `(-295,-56)`（身份名正下方）。
- 校验：`ts.transpileModule` 转译修改后脚本 0 诊断；预制体 JSON 可解析、行模板子节点名唯一、Sprite 引用 UUID 完整。未做 Creator 导入、实机视觉与交互验证；申请列表分支仍复用同一行模板且未调用 `fillMemberRow`，需实机确认默认状态节点是否应隐藏。未提交/推送。