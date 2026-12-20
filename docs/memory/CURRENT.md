# qing 当前状态

## 2026-12-20 排行榜 V13 新美术 1:1 落地
- 按最新效果图重做排行榜：独立切图 `topbar_rank`、含 NG logo 的 `rank_info_bg`、九宫格 `rank_table_bg`、10 张 `rank_tierN_on/off` 与暗红 `rank_row_*`；保留原 UUID，未把效果图当整屏背景。
- `排行榜.prefab`/`排行榜对象.prefab` 按 750×1624（1334 兼容 Widget+九宫格）重排；动态 Label 加同色 LabelOutline 0.6/0.8 加粗并修正组件顺序。`panelPaihangbang.ts` 的 `条件` 单榜/无榜时隐藏，仅多榜显示。第2轮：面板/列表拉到底(10/30)、清 V9 残留行+关 content Widget 修滚动、三榜 TAB 换 `rank_tab_*_{on,off}.png` 为与手数胶囊同高同风格胶囊体(节点204×76/胶囊体172×54)，下方整体下移60。PIL 预览 `12-排行榜-V13/`；待 Creator/真机确认，未提交。见[交接](handoffs/2026-12-20-rank-v13.md)。

## 2026-12-20 桌面 LOGO 独立透明贴图层
- 新增 `assets/resources/zuotype/logo/table_logo_1~5.png`（500×162 RGBA 透明贴图，按桌面材质分 5 色）；复用 `panelGameView.prefab`/`drh8.fire` 的 `BK/img` 节点为独立叠加层（250×81，Widget `_top=959.5` 居中，默认引用 logo_1，预制体 pos y=-333）；`panelGameView.ts` `UpdateTableImg()` 随桌面 1~5 切换 `zuotype/logo/table_logo_N`。位置/缩放/透明度可在编辑器直接改；预览见 `design-previews/效果图V10-new/53-桌面LOGO/`，待 Creator/真机验收，未提交。见[交接](handoffs/2026-12-20-table-logo.md)。

## 2026-12-20 更换头像界面 V12 1:1 + 王者荣耀头像替换
- 按确认效果图 `design-previews/效果图V10-new/03-头像V12/更换头像界面效果图.png` 重做「修改个人信息2」页：新增 `assets/resources/UI/avatar_edit/` 10 张切图（背景压暗黑红版/去灰框顶栏/头像光环/输入框/换一批/面板/确认按钮/槽位环/清除X），`panelMain.prefab` 按 750×1624 标准内容坐标修正（顶栏 102/头像中心(375,220)/面板647×758@top528/确认按钮320×76@top1188，保留输入框 hc32.861 对齐），`panelMain.ts` 槽位列距121.5/行距112.7/列中心132..618/行中心600..938；`头像01~20` 已替换为王者荣耀英雄风格圆形头像（保留 UUID）。Pillow 合成预览对照见 `design-previews/效果图V10-new/03-头像V12/更换头像界面实现预览-1624.png`；待 Creator 导入/编译与真机确认，未提交。见[交接](handoffs/2026-12-20-avatar-edit-v12.md)。


## 2026-12-20 牌局回顾 / 文字牌谱 V11 1:1 落地
- 按 IMG_5162/5163 参考图重做切图（半透红霓虹面板/暖灰细边/粗体标题/56×44 徽章/64 头像环）与 Prefab/脚本/`drh8.fire`；文字牌谱顶268宽599、行高60；回顾分数下注居中 670.5、翻牌 122×60。预览 `design-previews/效果图V10-new/34-牌局回顾V10/`。2026-12-20 修复文字牌谱第二/三轮不可见：去掉折叠逻辑，所有有数据轮次始终展开；修复 `回顾对象`/`文字牌谱对象`/`panelGameView`/`drh8.fire` LabelOutline/LabelShadow 与 Label 销毁顺序避免 `_renderFlag` 报错；修复 `Paipu()` 重复 destroy（第三轮前重置 `arrayDel`）。待 Creator 刷新编译/真机确认，未提交。见[交接](handoffs/2026-12-20-review-v11.md)。
- 2026-12-20 搓牌窗口「看牌」按钮改 `cuo_confirm_btn_v13.png` 新风格，待确认。

## 2026-12-20 实时战绩 V11 1:1 落地
- 按参考图 849×1851 逐像素量测重做 `assets/V10/19-实时战绩/record_*_v10.png` 13 张切图（半透黑玻璃 580×1492、标题+黑桃+红线、表头 544×58、行 544×66/距 9、分隔 544×54、围观卡 544×144、接牌+102×40 开关），改 `panelGameView.prefab`/`带入记录.prefab`/`观战对象.prefab`/`drh8.fire` 与 `panelGameView.ts`（分隔行/分数色/滑块/已结算行）。已出 1624/1334 预览，待 Creator/真机确认；未提交。见[交接](handoffs/2026-12-20-realtime-record-v11.md)。

## 2026-12-20 玩家信息 / 表情弹窗 V11 1:1 落地
- 按两版效果图重建 `panelUserInfo.prefab`、新增 `panelEmote.prefab` 及对应脚本（`userinfo_v11_*` 16 张切图；Widget 兼容 1334/1624；4 性格随机、表情 Tab 开道具弹窗并接扣钻流程），待 Creator/真机验证。见[交接](handoffs/2026-12-20-playerinfo-emote-v11.md)。

## 2026-12-20 牌局回顾背景半透明
- 游戏内右上角「牌局回顾」全屏底板 `牌局回顾/BG2` 的 `_opacity` 255→120，`drh8.fire` 与 `panelGameView.prefab` 同步；底图 `review_bg_ingame_v10.png` 不改，回顾列表/文字牌谱共用该半透明底板，可透出后方牌桌，行卡与文字保持原样。待 Creator 确认；未提交。

## 2026-12-20 牌局菜单紧凑版 1:1 落地
- 按用户确认的紧凑版效果图重做 `assets/V10/13-牌局菜单/menu/`：`menu_panel_4/5.png` 改为黑玻璃+红色霓虹描边、居中标题，右上角不设关闭按钮（1087×1548 / 1087×1842）；9 个 `btn_*.png` 改为 290×290 圆形玻璃按钮（含三角色 `解散房间`）；同名覆盖并更新 `.meta` 宽高，UUID 不变。
- `drh8.fire` 与 `panelGameView.prefab` 的 `ConfigMain` 同步：按确认效果图整体放大 1.4 倍，可见面板 448×658（节点 497.42×708.38，含外发光透明边，Widget left -11.71 / top 74.83 保持面板可见左缘 13、顶缘 100）；Layout GRID cell 132.71、左 padding 101.16 / 右 98.16（右侧留 3px 余量，防浮点边界把 2 列折成 1 列）、上 119.44、下 52.63、列距 162.4、行距 134.54；按钮节点 132.71×132.71，`红点` 移到 [46.2,43.4]、28×28/fs26；保留全部节点名、隐藏 `解散房间`、按钮事件与 8/9 按钮动态 4/5 行底板切换逻辑。另修 `RefreshConfigMainSize()`：每次先 `widget.updateAlignment()` 再取 `topY`，删除 `configMainTopY` 旧缓存，避免 750×1624 实机首次缓存设计态旧 y、第二次点左上角按钮时菜单下移一截。仅静态/PIL 合成校验，待 Creator 导入与真机确认；未提交。

## 2026-12-20 牌背替换为 H1~H3
- 按 H1→牌背0、H2→牌背1、H3→牌背2 顺序，将 `assets/resources/zuotype/牌背0~2.png` 与 `搓背0~2.png` 替换为 600×828 RGBA（沿用原 alpha 圆角蒙版；H1 裁掉底部黑边后缩放，H3 清理角部白底）；同步更新 `assets/V10/15-牌局设置/pset_card_blue/red/green_v10.png` 缩略图；保留原 `.meta`/UUID；待 Creator 导入与真机确认。

## 2026-12-20 牌桌 HUD 调整
- `drh8.fire`/`panelGameView.prefab`：隐藏 `RoomFrame/表情`；`切牌` 移到左侧（-324,-469，Widget bottom 155.5/left 8.5，与右侧盾牌同 y）并默认隐藏，`label` 移到图标上方（0,56）不再重叠；`安全卫士入口` 与 `盾牌` 104→85 并右/底对齐（right 8.5、bottom 155.5、y -469）。`DrhLogicMgr.ts` 玩家列表刷新时仅在 running 且自己已入座才保留切牌入口，旁观/等待/结算收起；`panelGameView.ts` 自己头像弹 `panelTalk`，其他人保持原逻辑。待 Creator/真机确认。

## 2026-12-20 游戏内桌面背景替换
- 按 b1~b5 顺序替换 `assets/resources/zuotype/1~5`：1 黑皮金边、2 沙滩、3 冰雪、4 绿绒、5 深蓝（2026-12-20 按用户提供蓝色桌面图替换，同步更新 `assets/V10/15-牌局设置/settings_table_purple.png`、`pset_table_purple_v10.png` 与 `table_logo_5` 透明贴图）；1~3 由 png 转 jpg（保留并改名 `.meta`/UUID，更新宽高），全部 JPEG q95 4:4:4，总体积约 3.1MB→2.0MB；同步重做 `assets/V10/15-牌局设置/pset_table_*_v10.png` 与 `settings_table_*.png` 五个入口缩略图；待 Creator 导入与真机确认。

## 2026-12-19 及更早条目

- 2026-12-19 批量界面/大厅/弹窗等记录已归档：[2026-12-20 CURRENT-history](archive/2026-12-20/CURRENT-history.md)。

## 历史条目

- 2026-12-17 及之前的当前状态条目已归档至[归档](archive/2026-12-19/CURRENT-history.md)。

更新时间：2026-12-19

## 更早批次

见 [`handoffs/`](handoffs/)：11-23~11-25 的自动化通道、客服站、自动输赢平衡等历史交接。
## 本轮实时核对：记忆整理

## 最近报告的 UI 状态

## 待核实项与工作边界

- 2026-09 原文见[归档](archive/2026-11-06/current-sep-consolidation.md)；待验证项不构成执行授权，动手前重新核实未提交差异。
