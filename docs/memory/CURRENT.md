# qing 当前状态

## 2026-12-21 默认头像 V26 替换
- `assets/resources/other/` 的 `默认头像.png`、`Default_Man_Head.png`、`head.png` 三份旧 BF 头像换成 NG 黑金红圆形头像（256×256 RGBA，原 `.meta`/UUID 不变）；预览 `design-previews/效果图V10-new/69-默认头像V26/`，待 Creator 导入实机确认，未提交。见[交接](handoffs/2026-12-21-default-avatar-v26.md)。

## 2026-12-21 牌桌按钮 V25：强制秀牌 / 看剩余牌 / 一键邀请
- 新增 `assets/V10/68-牌桌按钮V25/` 三张透明切图；`panelGameView.prefab`/`drh8.fire` 两消费按钮改 108×108 + 新 Sprite UUID，`一键邀请` 旧蓝光环 Sprite 换新图并禁用；`assets/动画/邀请/yaoqing.png` 仅换 `di` 区并清空 `font` 区，`q` 光环/`di2` 脉冲/`yaoqing.json` 动画未动；`panelGameView.ts` 缺 Spine 回退不叠旧文字光环。预览 `design-previews/效果图V10-new/68-牌桌按钮V25/`，待 Creator 导入与真机验证，未提交。见[交接](handoffs/2026-12-21-table-buttons-v25.md)。

## 2026-12-21 牌局回顾翻牌确认弹窗 V24 1:1 落地
- 新增 `assets/V10/66-翻牌确认弹窗V24/` 切图；`panelGameView.prefab`/`drh8.fire` 新增 `翻牌确认弹窗`（遮罩+585×398面板+两行动态文案+透明`翻牌取消`/`翻牌确认`命中）；`panelGameView.ts` 翻牌改开新弹窗，确定后 `ConsumeAndFlipReviewCards`，取消仅关闭。预览 `design-previews/效果图V10-new/67-翻牌确认弹窗V24/`，静态校验通过，待 Creator 导入与真机验证，未提交。见[交接](handoffs/2026-12-21-flip-confirm-v24.md)。

## 2026-12-21 带入积分弹窗 V23 1:1 落地
- 按 1111×1416 效果图新增 `assets/V10/65-带入积分V23/` 10 张切图（底图烘焙标题/关闭/固定美术字并擦动态区、金额框、落座胶囊、汇总卡、取消/确认、滑杆底/填充/旋钮、钻石前缀），同步改造 `panelGameView.prefab` 与 `drh8.fire` 的 `带入窗口`，重排动态 Label/滑块/按钮并加 LabelOutline；`BuyinDisplay.ts` 钻石余额/落座钻石 Label 改为仅输出数字（前缀烘焙进切图）。JSON/引用静态校验通过，PIL 预览见 `design-previews/效果图V10-new/66-带入积分V23/`；滑块 Fill 已改左端对齐滑轨并加深圆头切图（SLICED），待 Creator 导入、TS 编译与真机确认，未提交。见[交接](handoffs/2026-12-21-buyin-v23.md)。

## 2026-12-21 盟友管理按钮美术字与列表内边距修复
- 盟友行按钮原误显入盟申请模板的「拒绝 / 同意」美术字：新增 `a_减少额度_25.png`、`a_增加额度_25.png` 并在 `panelMain.prefab` 行模板两颗按钮下追加默认隐藏的额度美术字节点；`ClubManagementView.ts` 的 `fillUnionMemberRow` 按盟友行切换显示额度美术字、隐藏原拒绝/同意美术字，入盟申请行保持原样。
- 盟友列表原 `pitch=236`/首行 y=-100 使行顶压出列表 view 10px：改为 `pitch=232`、`topPad=12`、行 y=-(topPad+110)-index*pitch、`content.height=max(view.height, items*pitch+topPad)`，5 行完整落在列表背景框内。PIL 预览见 `design-previews/效果图V10-new/65-盟友管理修复/盟友管理-修复预览.png`；待 Creator 导入与真机确认，未提交。见[交接](handoffs/2026-12-21-escape-quota-union-v22.md)。

## 2026-12-21 逃跑惩罚统计 / 额度授权记录 / 联盟红利与输入弹窗 V22 1:1 落地
- 按 3 张整屏 + 2 张输入弹窗效果图新增 `assets/V10/64-逃跑惩罚与联盟红利V22/` 27 张切图（整屏拆条+擦净底图、弹窗透明框、行底/分隔线），重建 `panelEscapePenalty.prefab`、`panelQuotaGrantRecord.prefab`、`panelUnionHongli.prefab` 与 `逃跑惩罚记录对象.prefab`、`额度授权记录对象.prefab`，并修改 `panelMain.prefab` 的 `玩家设置输入弹窗`（通用框 + `面板_额度`/`面板_比例` 烘焙标题变体）。动态 Label 位置/字号、分页透明命中区已按切图像素对齐；`panelMyHongli.ts` 联盟空态改显示切图空态并清空提示；`ClubManagementView.ts` 新增 `applyInputFrame` 按标题切框。仅 PIL 预览对照与静态引用校验，待 Creator 导入与真机确认；未提交。预览 `design-previews/效果图V10-new/64-逃跑惩罚与联盟红利V22/`，见[交接](handoffs/2026-12-21-escape-quota-union-v22.md)。

## 2026-12-21 机器人调度支持多选批量指派/退出，目标房无位置回退原找房流程（已部署）
- 房间展开表每台可调度机器人前加复选框，表头可全选/取消，本房工具栏可按多选批量「指派到房间」「退出重找」「清空选择」，单行操作保留。后端新增 `POST /api/game/room-maintenance/robots/redirect-batch`（1～200台去重、同俱乐部目标房只查一次、逐台入队 `REDIRECT_TERMINAL`、返回 queued/failed 明细允许部分成功）；前端多台弹窗走批量接口并提示成功数/失败原因。客户端新增 `adminTargetRoomId`：目标房进入被拒或满座无位置时结束目标尝试，立即复用原 `requestRooms` 自动找房流程（含原有避让/预留/余额规则），普通进房不变。`go test ./...`、`node --check`、ESLint/tsc/build 全过。13:55 已部署正式（后台 sha256 `028b6bb6…`，JS `index-BeSY5yUy.js`/CSS `index-I8kj9lxF.css`，client.js `4f3e2db2…`），三 xuanagent 重启加载新客户端，34 客户端恢复；未对真实机器人发批量调度写请求、未做登录态实点，未提交。见[交接](handoffs/2026-12-21-room-maintenance-club-query.md)。

## 2026-12-21 房间展开明细只保留当前在桌玩家（已部署正式）
- 按用户要求，`mergeClubRoomParticipants` 合并来源后按游戏本次 `player_list` 过滤：实测正式服该字段为在座 guuid 列表，纯数字项按 playerId 精确匹配、非数字项按昵称兼容；离桌/历史玩家全部剔除，`robot_count` 改为过滤后在桌机器人数。`go test ./...` 通过；正式库只读探针 5 个活跃房间的明细全部与 `player_list` 一致，共 17 个在桌机器人，空 `player_list` 房间返回空列表/0 台。13:51 已重新部署后台（sha256 `f4c48ac2…`），health 200、rooms 未登录 401，三节点/34 客户端正常重连；前端与机器人改房节点代码保持 13:44 版本。未做登录态浏览器实点，未提交。见[交接](handoffs/2026-12-21-room-maintenance-club-query.md)。

## 2026-12-21 房间明细增加真人/机器人全部参与者，并支持机器人指派与退出重找（已部署）
- 展开房间明细改为全部参与者 `players[]`：在房机器人记录 + `usr_total_score`/`usr_round_score` 参与者按房间+guuid 去重，按全量机器人 guuid 标 `isRobot`，各玩家本房总输赢均用逐局 `SUM(score)`（机器人和真人同口径）；前端橙色「机器人」/绿色「真人」徽标、各自本房局数与输赢及合计，真人操作列为空。新增 `POST /api/game/room-maintenance/robots/{robotId}/redirect`（assign/rematch）只入队 `REDIRECT_TERMINAL`，不提前改房间；新版 xuanagent + agent-client 收到后在正在牌局中记录 `pendingRoomChange`，本局结算上报后再进目标房/退出避让重找（无进行中牌局立即执行）。`go test ./...`、node --check、ESLint/tsc/build 全过；线上只读探针当前活跃房全为机器人、无真人样本，真人判定由单测覆盖。13:44 已部署后台/前端并平滑重启三节点（34 客户端恢复），后台 sha `3fc8df2a…`、xuanagent `5cc9ed45…`、client.js `ada963a3…`、JS `index-QeHtMFHM.js`/CSS `index-DyyZ0H4-.css`；未登录改房路由 401、health 200；未对真实机器人执行改房写操作、未做登录态实点，未提交。见[交接](handoffs/2026-12-21-room-maintenance-club-query.md)。

## 2026-12-21 房间维护列表增加机器人数量/明细与本房总输赢，移除玩法规则列（已部署正式）
- 房间列表新增「机器人」列（0 台置灰，>0 可点击展开），明细展示每台机器人昵称/终端/账号、玩家ID、座位、状态、本房局数与本房总输赢及该房合计；「玩法 / 规则」列已按要求移除。后端 `club_rooms.go` 的 `attachClubRoomRobots` 按 `mgr_automation_robot.room_id` 取在房机器人，用 `usr_round_score` 按 `roomID+user_guuid` 的 `SUM(score)` 算本房总输赢（正赢负输；不用跨房今日净分，也不依赖可能滞后的 usr_total_score）。`go test ./...`、ESLint/tsc、`npm run build` 通过；正式数据只读探针 club 678565 返回 5 房共 14 台机器人，逐房明细和输赢正常。13:30:06 已部署正式 8891（二进制 sha256 `d5ea9013…`，JS `index-CW8KKkpn.js` / CSS `index-D0oliedy.css`），health 200、rooms 未登录 401，新前端命中机器人明细文案且既有下拉/上下分等代码保留；未做登录态浏览器实点，未提交。见[交接](handoffs/2026-12-21-room-maintenance-club-query.md)。

## 2026-12-21 房间维护改为直接下拉选择联盟 / 未入盟俱乐部（已部署正式）
- 在房间维护新查询基础上新增 `GET /api/game/room-maintenance/options`：只列已生效且 owner 启用的 V2 联盟（4 个）和未加入联盟的启用俱乐部（4 个）；前端移除 6 位编号输入，改为「联盟 / 未加入联盟的俱乐部」分组下拉框，选中即自动查询，切换「仅看有空位」自动重查，无需点击查询。`go test ./...`、改动文件 ESLint/tsc、`npm run build` 通过；正式库 options 探针返回 4/4 且字段正确。13:23:00 已部署正式 8891（二进制 sha256 `5154a4e3…`，JS `index-Cm8s1LbM.js` / CSS `index-Mt9pJW-k.css`），health 200、options/rooms 未登录 401，公网新前端命中下拉文案；保留并发任务的保留座/让座与玩家上下分功能，未做登录态浏览器实点，未提交。见[交接](handoffs/2026-12-21-room-maintenance-club-query.md)。

## 2026-12-21 玩家管理列表新增俱乐部上下分（客服同款流程，已部署正式）
- 玩家管理列表每行按 `game.player.balance_adjust` 新增「上下分」；弹窗读取 `GET /api/game/players/{id}/clubs` 的实时俱乐部积分，选择目标俱乐部/上分或下分/整数积分，默认勾选按 1:100 同步盟主额度。后端新增 `POST /api/game/players/{playerId}/club-gold-adjustments`（`club_gold_adjustments.go`），与客服上下分共用 `runClubMemberGoldChange`，走 `添加_俱乐部_成员_积分`（512/1280 后短轮询回读 `sm_club_gold`/二套模式 `sm_club_gold2`），可选 `后台_授信_盟主_额度`；额度同步失败仅 warning 不回滚，审计 `game.club.member_gold_adjust`。`go test ./...`、改动文件 lint、`npm run build` 通过；正式库只读探测两名玩家积分与独立查询一致。13:14:09 已部署正式 8891（二进制 sha256 `097d8091…`，JS `index-XJdp9rXB.js` / CSS `index-DmFcm2tF.css`），health 200、新路由未登录 401，并核对保留并发 13:08 的保留座/让座功能；未执行真实玩家写操作、未做登录态浏览器实点，未提交。见[交接](handoffs/2026-12-21-player-list-club-gold.md)。

## 2026-12-21 房间维护改用俱乐部 / V2 联盟实时房间新查询（已部署正式）
- 后端新增 `GET /api/game/room-maintenance/rooms`（`server/internal/api/club_rooms.go`），调用游戏服 `查询_俱乐部_房间_信息`、固定 `is_zip_result='0'`，直接解析 `ret_result` 房间字典数组；`scope=union` 先按 `club_union_info.club_guuid`（`status='used'`）解析 owner 俱乐部，保留游戏服排序、不分页；旧 `/clubs` 聚合路由/页面已移除。前端 `RoomMaintenancePage.tsx` 改为输入 6 位俱乐部/联盟 ID 查询，支持仅看有空位，展示新字段；失败清空列表。`go test ./...`、改动文件 eslint、`npm run build` 通过；正式服集成探针 club 565107 / union 500215 均返回 2 房。13:03:40 已部署正式 8891（二进制 sha256 `48f3416d…`，JS `index-D1zlmCh8.js` / CSS `index-xgroWCG-.css`），health 200、新路由未登录 401；未做管理员登录态浏览器实点，未提交。见[交接](handoffs/2026-12-21-room-maintenance-club-query.md)。

## 2026-12-21 结算页牌局回顾 / 文字牌谱 V19 1:1 落地
- 按两张参考图切出 25 张 3x 贴图（`assets/V10/59-牌局结算回顾-V19/`）及 4 张决策徽章（`resources/other/牌谱V19/`）；重建 `panelRecordInfo.prefab` 的 `牌局回顾`（背景/标题/徽标/信息条/回顾列表/文字牌谱/分页，Widget 兼容 1334/1624），重做 `回顾对象2.prefab` 与 `文字牌谱对象2.prefab`。
- `panelRecordInfo.ts` 增加 V19 双态视觉切换、牌谱手风琴、信息条刷新与徽章路径；`panelGameView.ts` 增加结算行状态文字/手牌布局/`LayoutSettlePaipu`。轮次盒 `settle_paipu_round_bg_v19.png` 改为 1x 704×160 九宫格（meta border 40/40/36/36，保留原图左右红边/圆角/底部红光，擦净“▶ 第二轮”）；Cocos 2.4 SLICED 按逻辑像素用 border，3x/2x 贴图配同倍率 border 会放大圆角，故改 1x。文字牌谱三轮固定全展开。游戏内（`panelGameView`）文字牌谱轮次框 `assets/V10/20-牌局回顾与文字牌谱/review_round_bg_v10.png` 同样由 2x 1198×240 改 1x 599×120（border 26/27），修复运行时圆角放大。赢家正分颜色改为红色 `(255,74,84)`。待 Creator 导入与实机确认；未提交。见[交接](handoffs/2026-12-21-settle-review-v19.md)。

## 2026-12-21 游戏内回座按钮
- `assets/ImagesLuck/游戏内/回座.png` 换新素材 3x 582×192。未提交。

## 2026-12-21 延时按钮
- 新增 340×340 圆钮金钟带指针切图 `hud_icon_delay.png`；Prefab/场景延时节点 85×85，x=324 对齐盾牌上方、间距 14（底锚定）。待 Creator/真机确认，未提交。见[交接](handoffs/2026-12-21-delay-btn.md)。

## 2026-12-21 切牌确认弹窗
- 隐藏 `RoomFrame/切牌/label` 价签；`panelGameView.prefab`/`drh8.fire` 新增 `切牌确认弹窗`（新切图 `assets/V10/62-切牌确认弹窗/cut_confirm_popup_bg_v21.png`，1020×720，擦除正文；PingFF 40# 粗体动态显示「是否消耗{N}钻石，开启本次切牌？」；透明按钮 `切牌取消`/`切牌确认`）；`panelGameView.ts` 点击切牌先弹窗、确认后才发 `玩家_切牌_命令`/`玩家_消费_命令`。预览 `62-切牌确认弹窗/`；16:13 修正弹窗组件 `_node`→`node`，Creator 已导入；待进房实测及真机确认，未提交。见[交接](handoffs/2026-12-21-cut-confirm-popup.md)。

## 2026-12-21 玩家信息查看胜率
- `panelUserInfo` 的 `查看` 换 `assets/V10/60-玩家信息-V20/user_winrate_btn_v20.png`；旧钻石/标题隐藏，`查看价格` 显示价格/已解锁。未提交。

## 2026-12-21 牌局回顾翻页组件 / 翻牌提示 V13
- 新增 `assets/V10/20-牌局回顾与文字牌谱/review_*_v13.png` 等 3x 切图；Prefab/场景/脚本同步分页 0.91 缩放、翻牌提示与已翻牌态、价格 x 12.7。待 Creator/真机确认，未提交。见[交接](handoffs/2026-12-21-review-v13.md)。

- 2026-12-20 更换头像 V12、牌局回顾 V11、实时战绩 V11、玩家信息/表情 V11、入会与钻石流向 V15、牌桌/桌面等条目已归档：[2026-12-21 归档](archive/2026-12-21/CURRENT-2026-12-21-ui.md)。

## 2026-12-19 及更早条目

- 2026-12-19 批量界面/大厅/弹窗等记录已归档：[2026-12-20 CURRENT-history](archive/2026-12-20/CURRENT-history.md)。

## 历史条目

- 2026-12-17 及之前的当前状态条目已归档至[归档](archive/2026-12-19/CURRENT-history.md)。

- 2026-12-20 我的战绩 V14、游戏设置 V13、排行榜 V13、玩家信息弹窗对齐、赠送金币 V17、玩家上下分 V16、大厅入口显隐、HUD 图标、牌局结算 V18 等条目已归档：[2026-12-21 CURRENT-history](archive/2026-12-21/CURRENT-2026-12-20-ui.md)。

## 更早批次

见 [`handoffs/`](handoffs/)：11-23~11-25 的自动化通道、客服站、自动输赢平衡等历史交接。
## 本轮实时核对：记忆整理

## 最近报告的 UI 状态

## 待核实项与工作边界

- 2026-09 原文见[归档](archive/2026-11-06/current-sep-consolidation.md)；待验证项不构成执行授权，动手前重新核实未提交差异。
