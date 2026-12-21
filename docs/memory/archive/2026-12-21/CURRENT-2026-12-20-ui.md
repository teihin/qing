# CURRENT 历史条目：2026-12-20 玩家弹窗 / 金币 / 结算 / HUD UI 批次

> 2026-12-21 从 `docs/memory/CURRENT.md` 归档；内容按原文保留，Markdown 链接改为相对 `docs/memory` 根路径。

## 2026-12-20 玩家信息弹窗对齐修复
- `panelClubPlayerInfo.prefab`/`panelMain.prefab` 与 `ClubManagementView.ts`：玩家姓名/ID 统一左对齐（x=-192，锚点 0），身份/状态胶囊 y 522 上移，不再贴住积分条；待 Creator/真机确认，未提交。

## 2026-12-20 赠送金币 V17（panelClubGoldPad give 模式）
- `assets/V10/57-赠送金币-V17/` 7 张 1x 切图；`panelClubGoldPad.prefab` 223 对象（新增 give 专用节点/模板）；`panelClubGoldPad.ts` 增加 give/updown 双形态 `ApplyMode()` 切换；PIL 对比见 `57-赠送金币-V17/07-对比-赠送金币-左参考右预览.png`，静态校验通过，待 Creator/真机确认，未提交。见[交接](../../handoffs/2026-12-20-give-v17.md)。

## 2026-12-20 玩家上下分 V16 1:1 落地
- `assets/V10/56-玩家上下分-V16/` 11 张 1x 切图；`panelClubGoldPad.prefab` 重排，Label 改 PingFF，`关闭`/`bk` 禁旧 Widget，密码框加 `眼睛`，脚本未改；PIL 预览见 `56-玩家上下分-V16/`，待 Creator/真机确认，未提交。见[交接](../../handoffs/2026-12-20-updown-v16.md)。

## 2026-12-20 大厅右上角入口恢复按规则显隐
- `panelMain.ts`：`ApplyLeaderboardEntry` 恢复 `node.active = show`、`RefreshGameSettingsEntry` 恢复 `entry.active = show`（撤销大厅 V10 的常驻显示）；`panelMain.prefab` 中 `Main/发现/排行榜`、`Main/发现/游戏设置入口` 默认 `_active=false`。排行榜仍按俱乐部/联盟哈希 key=1、游戏设置仍按大盟主或未入盟俱乐部创建者判定。未在 Creator/真机复验，未提交。

## 2026-12-20 游戏内 5 个 HUD 图标换新（用户新图）
- 覆盖 `assets/V10/16-游戏内图标/hud_icon_{menu,cards,list,mic,play}.png`（340×340，保留原 UUID/meta 与 prefab/场景引用）：menu=菜单(ConfigBT)、cards=切牌、list=实时战绩(记录按钮)、mic=语音(SayBT)、play=牌局回顾(信息按钮)；`smile` 表情保持旧图。源与脚本 `_source/16-游戏内图标/source_5icons.png`、`cut_hud_icons_v2.py`；预览 `16-游戏内图标/03-游戏内图标V2-切图预览.png`。未在 Creator/真机复验，未提交。

## 2026-12-20 牌局结算 V18 1:1 落地
- `assets/V10/58-牌局结算-V18/` 20 张切图；`panelRecordInfo.prefab`（563 对象）/`战绩玩家对象.prefab`（103 对象，新增光_赢/光_输/分值_红/分值_绿）/`panelRecordInfo.ts` 按效果图重排与配色（表头 538 首行、步距 94、行字与分数对齐）；保留牌局回顾子视图；预览见 `58-牌局结算-V18/08-对比-牌局结算-左参考右预览.png`，待 Creator/真机确认，未提交。见[交接](../../handoffs/2026-12-20-settle-v18.md)。
- 2026-12-20 复盘修正（用户实机截图）：① MVP 头像 mask/img 200→220（垫到环下），`ring_mvp` 内缘深色背景带清透明，消除亮色头像时的环内黑缝；② `分值_红` 改引用新切图 `settle_v18_score_glow_red`（190×84 红色柔光，与绿光同形），替代原红色胶囊。③ 表头 `settle_v18_header` 改为直接取效果图 (22,450)-(728,520) 条带（静态列标题 玩家信息/带入/手数/输赢 连同金色选中胶囊一起烘焙，1:1 还原），并隐藏原 202/206/210/214 四个 Label 节点。均未在 Creator/真机复验，未提交。

## 补充归档：2026-12-20 战绩 / 设置 / 排行榜 V13

## 2026-12-20 我的战绩 V14 新美术 1:1 落地
- 按 851×1848 效果图重绘/拆切 17 张切图到 `assets/V10/54-我的战绩-V14/record/`；重排 `panelRecordList.prefab` 与 `战绩对象.prefab`（全 Widget 兼容 1334/1624，统计框/日期胶囊页签/表头/表行/分页/底部霓虹弧线按参考量测，列表保持 ScrollViewEx 垂直滚动），改 `panelRecordList.ts`（页签选中/未选文字与描边联动、输赢红绿及描边联动）。PIL 双档预览与对比图在 `54-我的战绩-V14/`；待 Creator 导入/编译与真机确认，未提交。见[交接](../../handoffs/2026-12-20-record-v14.md)。

## 2026-12-20 游戏设置 V13 三界面 1:1 换肤
- 按 3 张效果图完成奖池设置/游戏规则/创建游戏规则（含修改/删除弹窗换皮）：`assets/V10/11-游戏设置/settings_v13/` 30 张切图；重排 `panelGameSettings.prefab`（全 Widget 兼容 1334/1624，奖池页补创建按钮、列表可滚，规则行高 238、去掉旧暗抽组与残影）并改 `panelGameSettings.ts`（独立 chip/quick 贴图、提示互斥、文案修正）。PIL 双档预览 `11-游戏设置-V13/`；待 Creator 导入/编译与真机确认，未提交。见[交接](../../handoffs/2026-12-20-settings-v13.md)。

## 2026-12-20 排行榜 V13 新美术 1:1 落地
- 重做切图并保留 UUID；`排行榜.prefab`/`排行榜对象.prefab` 按 750×1624 重排，列表拉到底、修滚动、三榜 TAB 改胶囊体。PIL 预览 `12-排行榜-V13/`；待 Creator/真机确认，未提交。见[交接](../../handoffs/2026-12-20-rank-v13.md)。

## 2026-12-20 桌面 LOGO 独立透明贴图层
- 新增 `assets/resources/zuotype/logo/table_logo_1~5.png`（500×162 RGBA 透明贴图，按桌面材质分 5 色）；复用 `panelGameView.prefab`/`drh8.fire` 的 `BK/img` 节点为独立叠加层（250×81，Widget `_top=959.5` 居中，默认引用 logo_1，预制体 pos y=-333）；`panelGameView.ts` `UpdateTableImg()` 随桌面 1~5 切换 `zuotype/logo/table_logo_N`。位置/缩放/透明度可在编辑器直接改；预览见 `design-previews/效果图V10-new/53-桌面LOGO/`，待 Creator/真机验收，未提交。见[交接](../../handoffs/2026-12-20-table-logo.md)。

