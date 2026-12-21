# qing CURRENT 归档（2026-12-21 UI）

## 2026-12-20 更换头像界面 V12 1:1 + 王者荣耀头像替换
- 新增 `assets/resources/UI/avatar_edit/` 10 张切图并重排 `panelMain.prefab`/`panelMain.ts` 槽位；`头像01~20` 替换为王者荣耀英雄头像（保留 UUID）。预览 `03-头像V12/`；待 Creator/真机确认，未提交。见[交接](handoffs/2026-12-20-avatar-edit-v12.md)。


## 2026-12-20 牌局回顾 / 文字牌谱 V11 1:1 落地
- 重做切图与 Prefab/脚本/`drh8.fire`；修文字牌谱展开与 Label 销毁顺序、`Paipu()` 重复 destroy；搓牌「看牌」按钮改 `cuo_confirm_btn_v13.png`。预览 `34-牌局回顾V10/`；待 Creator/真机确认，未提交。见[交接](handoffs/2026-12-20-review-v11.md)。

## 2026-12-20 实时战绩 V11
- 重做 `assets/V10/19-实时战绩/record_*_v10.png` 13 张切图并改 `panelGameView`/场景与脚本。待 Creator/真机确认；未提交。见[交接](handoffs/2026-12-20-realtime-record-v11.md)。

## 2026-12-20 玩家信息 / 表情弹窗 V11 1:1 落地
- 按两版效果图重建 `panelUserInfo.prefab`、新增 `panelEmote.prefab` 及对应脚本（`userinfo_v11_*` 16 张切图；Widget 兼容 1334/1624；4 性格随机、表情 Tab 开道具弹窗并接扣钻流程），待 Creator/真机验证。见[交接](handoffs/2026-12-20-playerinfo-emote-v11.md)。

## 2026-12-20 入会申请与钻石流向 V15
- `assets/V10/55-入会与钻石流向-V15/` 20 张切图（UUID 表见 `_source/55-入会与钻石流向-V15/clubstone_ids_v15.json`）；`panelStoneWater.prefab/.ts` 换皮并把行模板改为新建 `assets/resources/Prefabs/钻石流向对象.prefab`（圆角+三列线烘焙在 `sw_row_v15` 九宫格内，避免左右拉伸变形）；`panelMain.prefab` 的「俱乐部申请弹窗」子树与 `ClubManagementView.ts` 的 `applyDialogLayout` 改为 702×906 面板、空态列表与分页/刷新布局。入会 4 个胶囊按钮改为 1x 满圆胶囊切图（`club_btn_pill_v15` 216×62 与新增 `club_btn_small_v15` 202×55，节点 160/202/216×55~62，Label 加金色描边），详见[交接](handoffs/2026-12-20-clubstone-v15.md)。仅 PIL 预览对照（1624/1334），待 Creator 导入与真机确认；未提交。

## 2026-12-20 牌局回顾背景半透明
- 游戏内右上角「牌局回顾」全屏底板 `牌局回顾/BG2` 的 `_opacity` 255→120，`drh8.fire` 与 `panelGameView.prefab` 同步；底图 `review_bg_ingame_v10.png` 不改，回顾列表/文字牌谱共用该半透明底板，可透出后方牌桌，行卡与文字保持原样。待 Creator 确认；未提交。

## 2026-12-20 牌局菜单紧凑版 1:1 落地
- 重做 `13-牌局菜单/menu/` 面板与圆形按钮切图（保留 UUID）；`drh8.fire`/`panelGameView.prefab` 的 `ConfigMain` 放大 1.4 倍并重调 Layout GRID 参数，修 `RefreshConfigMainSize()` 缓存旧 y 问题。仅静态校验，待 Creator/真机确认；未提交。

## 2026-12-20 牌背替换为 H1~H3
- 按 H1→牌背0、H2→牌背1、H3→牌背2 顺序，将 `assets/resources/zuotype/牌背0~2.png` 与 `搓背0~2.png` 替换为 600×828 RGBA（沿用原 alpha 圆角蒙版；H1 裁掉底部黑边后缩放，H3 清理角部白底）；同步更新 `assets/V10/15-牌局设置/pset_card_blue/red/green_v10.png` 缩略图；保留原 `.meta`/UUID；待 Creator 导入与真机确认。

## 2026-12-20 牌桌 HUD 调整
- `drh8.fire`/`panelGameView.prefab`：隐藏 `RoomFrame/表情`；`切牌` 移到左侧（-324,-469，Widget bottom 155.5/left 8.5，与右侧盾牌同 y）并默认隐藏，`label` 移到图标上方（0,56）不再重叠；`安全卫士入口` 与 `盾牌` 104→85 并右/底对齐（right 8.5、bottom 155.5、y -469）。`DrhLogicMgr.ts` 玩家列表刷新时仅在 running 且自己已入座才保留切牌入口，旁观/等待/结算收起；`panelGameView.ts` 自己头像弹 `panelTalk`，其他人保持原逻辑。待 Creator/真机确认。

## 2026-12-20 游戏内桌面背景替换
- 按 b1~b5 顺序替换 `assets/resources/zuotype/1~5`：1 黑皮金边、2 沙滩、3 冰雪、4 绿绒、5 深蓝（2026-12-20 按用户提供蓝色桌面图替换，同步更新 `assets/V10/15-牌局设置/settings_table_purple.png`、`pset_table_purple_v10.png` 与 `table_logo_5` 透明贴图）；1~3 由 png 转 jpg（保留并改名 `.meta`/UUID，更新宽高），全部 JPEG q95 4:4:4，总体积约 3.1MB→2.0MB；同步重做 `assets/V10/15-牌局设置/pset_table_*_v10.png` 与 `settings_table_*.png` 五个入口缩略图；待 Creator 导入与真机确认。
