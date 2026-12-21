# 2026-12-21 房间维护改用俱乐部 / V2 联盟实时房间新查询

## 后续优化：机器人调度支持多选批量指派/退出，目标房无位置恢复原自动找房流程（2026-12-21 13:55，已部署）

- 需求：机器人调度可多选，选多个机器人统一换房间或退出；机器人到目标房后若没有位置，继续自己的原自动找房流程，按之前的规则找房。
- 后端（`room_robot_actions.go`/`server.go`）：
  - 抽出 `queueRoomRobotRedirect`（读取机器人/Worker 在线状态与状态校验、目标房校验缓存、入队、审计）与 `normalizeRoomRobotRedirectInput`；单台 `POST /api/game/room-maintenance/robots/{robotId}/redirect` 保持兼容。
  - 新增 `POST /api/game/room-maintenance/robots/redirect-batch`，请求 `{robotIds, action, targetRoomId}`；1～200 台、正 ID、去重；同一俱乐部目标房列表在一次批量内只查一次；逐台入队并返回 `{requested,queued,failed,results:[{robotId,ok,commandNo?,currentRoomId?,code?,message}]}`，允许部分成功（HTTP 200）；全部合法但单台校验失败记入该项，不阻塞其他机器人。
  - `room_robot_actions_test.go` 增补批量测试：`[1,2,2]` 去重为2、同俱乐部游戏查询仅1次、2条 `REDIRECT_TERMINAL` 分别对应 robot 1/2；暂停状态两台均失败且零入队。
- 前端（`RoomMaintenancePage.tsx`/`types.ts`/`styles.css`）：
  - 展开表每台可调度机器人（isRobot && robotId>0）前加复选框；表头复选框支持本房全选/取消全选；展开区工具栏显示「已选 X / Y 台可调度机器人」，可批量「指派到房间」「退出重找」「清空选择」；原单行指派/退出重找保留。选择按房间隔离，切换范围/刷新/关闭后清空。
  - 调度弹窗支持单台与多台：多台走批量接口，返回 queued/failed 逐台结果。全部成功提示「N 台已下发，完成各自当前一局后执行」；部分失败用 warning 提示成功数及第一台失败原因，全部失败留在弹窗显示原因；清空/刷新房间列表。机器人数量、真人/机器人过滤口径不变。
- 客户端目标房回退（`agent-client/client.js`）：
  - 新增 `state.adminTargetRoomId`，只在后台指派进入目标房前设置；进入其他普通房屋会清除，`leaveRoom` 清除，不改变普通进房/找房参数或策略。
  - 目标房进入被拒（`onEnterRoom` 非成功）：清除指派标记，沿用原有「3秒后 requestRooms」自动找房流程。
  - 进入目标房但无空位（`tryTakeSeat` 的 `candidates.length===0` 且房内有人）：若 `adminTargetRoomId === roomId`，跳过原普通房的「观战等位最多180秒」分支，立即走原 `no-free-seat` 离房逻辑：30秒避让该房 → `requestRooms`，完全复用原有按真人预留/余额/策略选房流程。若目标房有座但机器人上限已满，仍走原 `leaveBecauseRoomFull` 立即回找房；若有空位则按原等座/预坐/带入流程正常坐下。
- 验证：`go test ./...` 全过；`node --check agent-client/client.js` 通过；前端 ESLint/tsc/`npm run build` 通过。产物关键字符串核对通过。未对线上真实机器人发送批量调度写请求，避免干扰当前牌局，也未做登录态浏览器实点。
- 正式部署（服务器时间 2026-12-21 13:55）：
  - XuanManager 新二进制 12,783,800 B sha256 `028b6bb6114ae83d821e5d1196ab326db6b00d9033ce620bf15c35f58dc38afc`，13:55:03 重启，PID 10850；health 200，`POST .../robots/redirect-batch` 未登录 401。
  - 前端 index.html sha256 `d0830c42…`，JS `assets/index-BeSY5yUy.js` 1,208,600 B sha256 `c4c8c4ba…`，CSS `assets/index-I8kj9lxF.css` 293,792 B sha256 `02f986a5…`；公网 JS/CSS 200 且大小一致，bundle 命中「指派到房间」「清空选择」「可调度机器人」「原自动找房流程」「redirect-batch」。
  - `agent-client/client.js` 255,717 B sha256 `4f3e2db215efdd4801565e72512294ca6eed003ebfa6d792362bb993371e9f75`，线上哈希一致；xuanagent 二进制保持 13:44 的 `5cc9ed45…`（批量调度复用多条 `REDIRECT_TERMINAL`，无需再改节点）。
  - 三节点已优雅重启加载新 client.js：srv-02 PID 11083（13:55:20）、srv-01 PID 11416（13:55:50）、srv-04 PID 11567（13:55:54），均父进程1；共 34 个机器人客户端恢复，管理端日志三次 `agent ws connected`。
  - 回滚备份：XuanManager `/www/.xuanmanager/backups/xuanmanager.20261221-1405-batchdispatch-rollback`（13:51版 `f4c48ac2…`）、前端 `/www/.xuanmanager/backups/web.previous-batchdispatch-20261221-1405`、客户端 `/www/.xuanmanager/agent-client/client.js.bak-batchdispatch-20261221-1405`（13:44版 `ada963a3…`）。已清理 `/www/.xuanmanager/incoming-batchdispatch-20261221-1405` 与临时脚本。
- 下一步：刷新房间维护，展开任一房间勾选多台机器人，测试批量指派到另一间房/批量退出重找；核对完成当前局后生效、目标房满座时按原流程自动找其他房。源码仍未提交、未推送。

## 后续修正：展开明细只显示当前在桌上的玩家（2026-12-21 13:51，已部署）

- 用户要求：点开房间只显示在桌子上的人，其他人不显示。
- 正式游戏服实测 `查询_俱乐部_房间_信息.ret_result[].player_list` 返回的是**在座玩家 guuid 列表**（如 `["624298","713434","556184","805931"]`），不是文档注明的昵称；以实时行为为准。
- `club_rooms.go::mergeClubRoomParticipants` 合并完所有来源与机器人标识后，按当前房间 `PlayerList` 过滤：纯数字项按 `playerId` 精确匹配；非数字项按 `playerName` 兼容匹配（兼容文档昵称口径）。不在 `player_list` 的已离桌/历史参与者不放入 `players[]`；`robot_count` 改为过滤后在桌机器人人数（与展开中的橙色机器人条数一致），折叠行与展开明细一致。房间列表主行 `在座玩家` 仍沿用游戏原 `player_list` 展示。
- 单测 `TestMergeClubRoomParticipants...` 新增在座清单并断言离桌真人（805931、777777）被过滤、在桌零局真人在列、无终端但在桌机器人仍按 guuid 标机器人；`club_rooms_test.go`/全部后端测试通过。
- 正式库只读探针（临时 Go 测试，已删）：club678565 返回 5 个活跃房间全部参与者与各自 `player_list` 一致，共 17 个在桌机器人，房间 168164 的 `player_list=[]` 时返回 `players=[]`、`robot_count=0`；无不在此清单中的人。
- 仅重新编译部署 `xuanmanager`：二进制 12,767,416 B sha256 `f4c48ac2810ad24a3817bf073879b27fc723ab1823fc88609bee81ee5e41861d`，XuanManager 13:51:00 启动，health 200、`/rooms` 未登录 401；三 xuanagent 仍为 13:44 版本、34 个客户端恢复并重连。前端与节点改房代码无需变更。
- 新回滚点实际路径 `/www/.xuanmanager/backups/xuanmanager.20261221-1355-onseat-onseat-rollback`（13:44 版 sha256 `3fc8df2a…`）；暂存 `/www/.xuanmanager/incoming-onseat-20261221-1355-onseat` 已清理。
- 未做管理员登录态浏览器实点；请刷新房间维护后展开验证。此次未提交、未推送。

## 后续优化：展开明细显示机器人 + 真人全部参与者、总输赢与类型标识；机器人可指派/退出重找（完成本局后执行）（2026-12-21 13:44，已部署）

- 需求：展开房间后除机器人外也显示真人及各自总输赢，明确标出机器人；每条机器人记录增加「指派」（到指定房间）和「退出房间重新找房」，两者都需完成当前这一局；RoomMaintenance 不再是纯只读，机器人调度是新增写能力。
- 全部参与者口径（`club_rooms.go`）：
  - `clubRoomItem`：`robots[]` 替换为 `players[]`（`clubRoomParticipant`：playerId/playerName/isRobot/robotId/terminalNo/account/seatNo 可空/status/rounds/netWin），`robot_count` 仍表示当前 `mgr_automation_robot.room_id IN (本页房间)` 的机器人台数。
  - `attachClubRoomParticipants`：①查当前在房机器人（`mgr_automation_robot` + `third_marketing_info` account→guuid）；②查全量机器人 guuid 清单用于识别已离房/历史机器人；③查 `kbedm.usr_round_score` 该房全部玩家 `user_name/COUNT(*)/SUM(score)`；④查 `kbedm.usr_total_score` 该房全部参与者用于补 0 局真人并与 round 数据按 `roomID+guuid` 去重。总输赢对本房所有玩家（机器人和真人同口径）按 `usr_round_score` 逐局实分合计，正赢负输；排序净赢降序、同分机器人优先。
  - 无在房 `robot_id` 的历史/已离房机器人仍凭 guuid 标 `isRobot=true`，但不显示可操作按钮。若一个真人只存在游戏内存 `player_list`、`usr_total_score`/`usr_round_score` 均无记录，当前库表无法拿到 guuid/输赢，因此不会出现在明细中（需游戏服提供房间玩家 guuid 接口才能覆盖）。
- 机器人调度后端（新增 `room_robot_actions.go`，`server.go` 注册 `POST /api/game/room-maintenance/robots/{robotId}/redirect`，`superAuthorized(..., true)` + CSRF）：
  - 请求 `{action:'assign'|'rematch', targetRoomId}`；校验机器人存在/启用/已入会/所属 Worker 在线（租约有效）/状态允许（idle、entering、seated、playing、shortage；paused/stopped/draining 等拒绝）。
  - assign：目标必须在该机器人 `club_id` 当前 `查询_俱乐部_房间_信息` 返回的房间列表中，且不是当前房间；rematch：要求当前在房。
  - 仅把 `REDIRECT_TERMINAL` 入队机器人所在 Worker（params `{mode:'room'|'find',roomId}`，10分钟 TTL），不提前清 `room_id`/不改机器人状态；审计 `game.room_maintenance.robot_redirect` target automation_robot。返回 commandNo/currentRoomId/targetRoomId/message。
  - `automation_agent.go` 的 `agentCommandTypes` 新增 `REDIRECT_TERMINAL: 指派/换房`。`room_robot_actions_test.go` 覆盖 assign 入队、rematch 入队且不查游戏、暂停/Worker离线/同房/目标不可见/不在房等拒绝；`club_rooms_test.go` 改为覆盖机器人+真人+0局真人+离房机器人+房间输赢隔离。
- 节点与真实客户端（完成本局语义）：
  - `server/cmd/xuanagent/main.go` 处理 `REDIRECT_TERMINAL`（校验 mode/roomId、终端必须 running），`terminal.go` 新增 `redirectTerminal`，通过 stdin 向真实客户端写 `{cmd:'redirect',mode,roomId}`，不改变终端 running/desired 状态。
  - `agent-client/client.js` 新增 `state.pendingRoomChange`、`queueRoomRedirect`、`applyPendingRoomChange`。收到 redirect：若 `state.seated && state.roomRound>0 && state.settledRound!==state.roomRound`（进行中的牌局），只记录待执行并写日志「需要先完成当前第 N 局」，等 `settleRound` / `afterSettle` 本局结算上报后执行；无进行中牌局则立即执行；暂停时保留到恢复登录后执行。
  - `mode='room'`：结算后 `leaveRoom('admin-assign')` 发 RoomLeft，1.5 秒后 `enterRoom` 直接进目标房；`mode='find'`：在房时调用 `leaveAfterSettle('admin-rematch')`（避让当前房后 requestRooms 找其他房）；不在房直接重新找房。节点重启/已登录恢复路径也会处理未执行的 pending 指令。
- 前端（`RoomMaintenancePage.tsx`/`types.ts`/`styles.css`）：
  - 主表仍显示机器人台数；玩家数或机器人>0 均可展开明细。展开表列：玩家、类型、玩家ID、座位、状态、本房局数、本房总输赢、操作；类型徽标机器人橙色/真人绿色，顶部显示机器人数、真人数与全部玩家合计输赢。
  - 机器人行（当前 robotId>0）操作列有「指派」「退出重找」；指弹窗从当前查询范围其他房间中选择目标（显示状态/局数/人数/机器人数），退出重找为确认弹窗。提示「需要先完成当前这一局：有进行中牌局等本局结算上报后离房，当前无进行中牌局则立即执行」。成功后刷新房间列表。
- 验证：`go test ./...` 全过；`go build ./cmd/xuanagent`/`cmd/xuanmanager` 交叉编译通过；`node --check agent-client/client.js` 通过；ESLint/tsc/`npm run build` 通过。正式数据只读探针（临时 Go 测试，已删）验证 club678565 5 个活跃房间返回 43 条历史/当前参与者（全为机器人账号，当前线上活跃房无真人样本；真人判 false 与混合排序由单元测试覆盖）。
- 正式部署（服务器时间 2026-12-21 13:44:14 XuanManager 启动；三 xuanagent 重启于 13:44:29/32/36，PID 4338/4516/4677，均父进程1）：
  - 后台二进制 12,767,416 B sha256 `3fc8df2a0fb463137a79bffc8e91ee90592cd294165b50860a2cfa568c04dbba`；xuanagent 二进制 6,365,368 B sha256 `5cc9ed45081a4e7d0923f0158a8320d4a5f4baa7bf5969eb4f86337e0e1cdb76`；`agent-client/client.js` 254,805 B sha256 `ada963a355451854dd710f6d4c43be5b00b3da85d2082c5381d804c054e18b5d`（线上哈希一致）。
  - 前端 index.html sha256 `e1442e82…`，JS `assets/index-QeHtMFHM.js` 1,205,445 B sha256 `d4174a3c…`，CSS `assets/index-DyyZ0H4-.css` 292,619 B sha256 `f350cf84…`；公网 JS/CSS 200 且大小一致，bundle 命中「真人玩家」「指派机器人」「退出房间重新找房」「需要先完成当前这一局」，保留 options/上下分/humanSeatReserve。
  - `/api/health` 200；`POST /api/game/room-maintenance/robots/1/redirect`、`/rooms` 未登录均 401；XuanManager 单实例 PID 4117/supervisor 4110（13:44:14 启动）。3 个 xuanagent 各 10/10/14 共 34 个真实 node 客户端（与重启前一致，无孤儿旧客户端），管理端日志显示 srv-02/srv-01/srv-04 全部 `agent ws connected`。
  - 回滚备份：XuanManager `/www/.xuanmanager/backups/xuanmanager.20261221-1350-roomplayers-rollback`（13:30 版 `d5ea9013…`）、前端 `/www/.xuanmanager/backups/web.previous-roomplayers-20261221-1350`；xuanagent `/www/.xuanmanager/bin/xuanagent.bak-roomredirect-20261221-1350`、客户端 `/www/.xuanmanager/agent-client/client.js.bak-roomredirect-20261221-1350`。已清理 `/www/.xuanmanager/incoming-roomplayers-20261221-1350` 与本地临时部署脚本。
- 未验证：未用管理员登录态浏览器实点；未对线上真实机器人发送指派/退出重找指令（避免干扰正在对局的机器人），指令入队/校验由单测验证，节点/客户端新版启动和语法已验证。请刷新房间维护，选择未入盟俱乐部（678565 测试 / 487987 A1test）展开查看全部玩家徽标，并用非关键机器人点一次「指派」或「退出重找」核对当前局结束后生效；如需回滚节点，还原备份并平滑重启三个 xuanagent。本次未提交、未推送。

## 后续优化：房间列表显示机器人数量、展开明细与本房总输赢，移除玩法规则列（2026-12-21 13:30，已部署）

- 需求：房间列表增加显示机器人数量；点击可看具体哪些机器人及各自在房间内的总输赢；同时「玩法 / 规则」列无用，移除。
- 数据口径：
  - 在房机器人：`webcm.mgr_automation_robot.room_id IN (当前返回房间ID)`，account 通过 `kbedm.third_marketing_info.player_wxid` 取最新 `player_guuid`；离房事件会清空 `room_id`。
  - 机器人在本房总输赢：`kbedm.usr_round_score` 按 `roomID + user_guuid` 聚合 `SUM(score)` 与 `COUNT(*)`；正数赢、负数输，0 局为 0。
  - 口径依据（正式库只读实测）：活跃房间 `usr_total_score` 可能滞后/重复/缺失（room 264989 同 guuid 三条 0 行、有的在房机器人无行），`today_net` 是跨房今日累计；`usr_round_score` 逐局实分完整（如 room 200945 两机器人逐局合计 +3000/-240，而 today_net +13518/-4795、usr_total_score +2040/-1000）。因此使用逐局合计。
- 后端 `club_rooms.go`：`clubRoomItem` 新增 `robot_count`、`robots[]`（robotId/terminalNo/nickname/account/playerId/seatNo/status/rounds/netWin）；`handleListClubRooms` 在游戏房列表成功后调用 `attachClubRoomRobots`，两条批量查询（机器人 + 按房/玩家聚合逐局分）后 `mergeClubRoomRobots` 挂到各房，按 seat_no、id 排列；机器人查询失败返回 500 `ROOM_ROBOT_QUERY_FAILED`，不伪装成 0 台。`club_rooms_test.go` 新增合并/隔离测试并让旧假驱动兼容空机器人结果。
- 前端 `RoomMaintenancePage.tsx` / `types.ts` / `styles.css`：
  - 表格移除「玩法 / 规则」表头与单元格；新增「机器人」列，0 台灰色显示，>0 为可点击胶囊按钮（N 台 + 展开箭头）。
  - 点击展开内嵌明细表：机器人昵称/终端/账号、玩家ID、座位、状态、本房局数、本房总输赢，头部显示该房机器人合计输赢；输赢用红绿/灰色 `room-score` 样式，正数带 +。座位对 seated/playing/paused 显示原始 0 基座位，避免把 0 号座误标未入座。
  - 下拉选联盟/未入盟俱乐部、选中自动查询、仅看有空位自动重查等既有交互保持不变。
- 验证：`go test ./...` 全过；`RoomMaintenancePage.tsx`/`types.ts` ESLint、tsc、`npm run build` 通过。正式数据只读探针（临时 Go 测试已删除）调用新 handler 查未入盟俱乐部 678565：返回 5 个房间共 14 台机器人，逐房数量 3/2/5/2/2，`robotCount==len(robots)`；样例行 room 686201 三台（归鹤鸣 +16160/72局、暮烟疏雨之际 -1040/16局等），room 576883 五台。
- 正式部署（服务器日志 2026-12-21 13:30:06）：二进制 12,742,840 B sha256 `d5ea901395094a1a55e15c48cb22282d356a3eb74d768d4329c408a733166fdc`；前端 index.html sha256 `65370580…`、JS `assets/index-CW8KKkpn.js` 1,201,066 B sha256 `0df79079…`、CSS `assets/index-D0oliedy.css` 292,033 B sha256 `1879587d…`，线上与本地一致。
- 线上验收：单 supervisor（28713）+ 单 `bin/xuanmanager`（28720）启动于 13:30:06；health 200，`/rooms` 未登录 401；Caddy 页面 200 引用新 JS/CSS，两者公网 200 且大小一致；bundle 命中「机器人合计」「本房总输赢」「点击查看机器人和本房总输赢」，且不再含「玩法 / 规则」；保留下拉 options、玩家上下分、humanSeatReserve 等既有代码。
- 回滚点：二进制 `/www/.xuanmanager/backups/xuanmanager.20261221-1335-roomrobots-rollback`（13:23 下拉版 sha256 `5154a4e3…`）；前端 `/www/.xuanmanager/backups/web.previous-roomrobots-20261221-1335`。已清理暂存目录 `/www/.xuanmanager/incoming-roomrobots-20261221-1335`。
- 未做管理员登录态浏览器实点；请刷新房间维护，选未入盟俱乐部「测试(678565)」或「A1test(487987)」查看机器人台数并点开明细。本次未提交、未推送。

## 后续优化：直接下拉选择联盟 / 未入盟俱乐部（2026-12-21 13:23，已部署，替代初版输入编号交互）

- 需求：用户要求房间维护不再输入俱乐部/联盟号，直接选「联盟」或「没有加入联盟的俱乐部」，更快。
- 后端 `club_rooms.go`：新增 `GET /api/game/room-maintenance/options`（仍 `super_admin` + `game.room_maintenance.view`）。
  - 联盟：`club_union_info.status='used'`、owner `club_guuid` 非空且 `club_guuid_info` 存在未停用 owner；返回 unionId/unionName/ownerClubId/ownerClubName，按 id 去重。
  - 独立俱乐部：`club_guuid_info.club_status NOT IN ('init','del')` 且 `TRIM(COALESCE(union_id,''))=''`；返回 clubId/clubName，按 id 去重。
  - `club_rooms_test.go` 增补 options handler 测试（重复行/空 ID/空白名称归一）。
- 前端 `RoomMaintenancePage.tsx`：移除俱乐部/联盟 ID 输入框、类型切换和提交查询；页面加载 options 后渲染 `<select>` 两个 optgroup「联盟」「未加入联盟的俱乐部」，选项显示名称、ID（联盟还显示总群主俱乐部）；选中所选 scope 对应 `union:<id>` / `club:<id>` 后立即查询，切换「仅看有空位」自动重查当前选择；保留清空、刷新、失败清空列表、请求序号防旧响应。`types.ts` 新增 options 类型；`styles.css` 改为选择器布局。
- 正式库只读查询确认当前可选 4 个联盟 + 4 个未入盟俱乐部（联盟 500215 别人→owner 565107 测奖池；独立俱乐部 678565 测试、573183、487987 A1test、400845 等）。临时 Go 探针事后删除，对正式库执行 options handler 返回 4/4 且字段正确。
- 验证：`go test ./...` 全过；`RoomMaintenancePage.tsx`/`types.ts` ESLint、tsc、`npm run build` 通过。新产物：index.html 580 B sha256 `621b52c6…`，JS `assets/index-Cm8s1LbM.js` 1,197,516 B sha256 `6d1ef79a…`；CSS `assets/index-Mt9pJW-k.css` 289,498 B sha256 `41b060e8…`。
- 正式部署（服务器日志 2026-12-21 13:23:00）：新 Linux amd64 静态二进制 12,726,456 B，sha256 `5154a4e37ea2ab8508fbd05bd033bdd3d74d3f04dd85380b92a4819a796d0ff0`，线上哈希一致；前端三文件哈希与本地一致。进程单 supervisor（24688）+ 单 `bin/xuanmanager`（24695）。`/api/health` 200；`/api/game/room-maintenance/options`、`/rooms` 未登录均 401；Caddy 页面 200 引用新 JS/CSS，JS/CSS 200、公网 JS 命中「未加入联盟的俱乐部」与 `room-maintenance/options`。日志显示 XuanManager started，三个 agent ws 重连。
- 新回滚点：二进制 `/www/.xuanmanager/backups/xuanmanager.20261221-1324-roompicker-rollback`（13:14 版 sha256 `097d8091…`，已含保留座/让座 + 玩家上下分）；前端 `/www/.xuanmanager/backups/web.previous-roompicker-20261221-1324`。已清理暂存目录 `/www/.xuanmanager/incoming-roompicker-20261221-1324` 与临时探针。
- 未做管理员登录态浏览器实点；请刷新页面后确认下拉分组、选中即查询、仅看有空位重查。本次未提交、未推送。

## 目标与依据

- 工作区：`/Volumes/SSD/qing/XuanManager`，根仓库分支 `codex/club-ui`；保留其他任务未提交修改，未提交本次改动。
- 依据最新文档 `服务器文档整理/俱乐部联盟所有房间后台查询-后台接口文档.md`（2026-12-21）：`/hall/command` 的 `查询_俱乐部_房间_信息` 在 `Hall.boss` 下同步返回 `ret_result` 房间字典数组。
- 房间维护页原先通过 `查询_大厅_所有房间` 聚合俱乐部房间，俱乐部房不出现在该大厅列表时页面为空；现改为直接按俱乐部查询俱乐部房间。

## 后端改动

- `server/internal/api/club_rooms.go`（新增）：`GET /api/game/room-maintenance/rooms`，仍走 `superAuthorized(game.room_maintenance.view)`。
  - 参数 `scope=club|union`（默认 club）、`id`（6 位数字；兼容 `clubId` / `unionId`）、`isHaveSite=0|1`、`fillter01`（转发给游戏服拼写 `fillter_01`）。
  - `scope=club` 直接把输入作为 `club_id`；`scope=union` 先按新文档 `SELECT club_guuid, union_name FROM kbedm.club_union_info WHERE union_id=? AND status='used'` 解析 V2 owner 俱乐部，再传该 `club_id`。
  - 调游戏服固定传 `header=查询_俱乐部_房间_信息`，`club_id`、`page=0`、`count=50`、`is_have_site`、`fillter_01`、`is_zip_result='0'`、`context=xuan-admin-club-room-list-*`；不发送 `union_id`。
  - 只接受 `ret_code=512` 且 `ret_result` 为房间字典数组；`[]` 是成功空列表；`769` 映射 HTTP 404 `ROOM_CLUB_NOT_FOUND`；错误响应/负人数/`room_count < len(rooms)` 等映射 502 `ROOM_LIST_BAD_RESPONSE`；不泄露内部错误。
  - 保留游戏服排序，不按 room_id 重排；不分页，`total=len(rooms)`；规范化 `special_rule/player_list` 为数组；汇总 `player_and_watcher_count`、`游戏中/准备` 数量。
  - 俱乐部名称、创建者、邀请码由 `lookupClubInfo` 增强，失败只记日志，不影响房间返回。
- `server/internal/api/room_maintenance.go`：移除旧的按大厅房间俱乐部聚合 handler/helper 及旧响应结构；保留旧 `/api/game/room-maintenance`、`/api/admin/hall/rooms` 历史只读 handler 与未注册的解散代码。
- `server/internal/api/server.go`：房间维护页路由由 `GET /api/game/room-maintenance/clubs` 替换为 `GET /api/game/room-maintenance/rooms`。
- `server/internal/api/club_lookup_test.go`：移除随旧聚合代码废弃的测试。
- `server/internal/api/club_rooms_test.go`（新增）：覆盖命令/参数/上下文、游戏排序保留、筛选透传、空数组成功、非法入参、769/网络/坏结构/坏计数映射、V2 联盟 owner 解析及联盟查询端到端映射。

## 前端改动

- `web/src/pages/RoomMaintenancePage.tsx`：重写房间维护页。
  - 初始不自动请求，输入 6 位 ID 后查询；可选「俱乐部 ID / 联盟 ID」及「仅看有空位」，重置清空结果，刷新重查当前条件。
  - 展示查询对象（联盟/俱乐部、解析后的 club_id、创建者）、可见房间数、游戏中/准备数、玩家+观战合计、来源/刷新时间。
  - 房间表按新接口字段展示：房号、俱乐部/联盟、状态、玩法/规则、局数、玩家+观战/上限、在座玩家昵称、剩余时间、创建时间、创建者；不展示旧接口才有的观战/等待带入独立列或房间名。
  - 新查询前/失败时清空旧列表；已有查询的刷新期间保留当前表并淡化；请求序号防旧响应回写。
- `web/src/types.ts`：用 `ClubRoomItem / ClubRoomQueryTarget / ClubRoomsResponse` 替换旧的 `CurrentRoomItem / ClubRoomGroup` 类型。
- `web/src/styles.css`：更新查询表单（类型选择、6 位 ID、仅看有空位、错误提示）、空结果/表格布局、状态与在座玩家展示样式。
- `XuanManager/README.md`、`XuanManager/新后台管理系统接口文档.md`：更新房间维护模块与接口说明。

## 验证

- 后端：`gofmt`、`go test ./...` 全部通过。`go vet ./...` 仍卡在既有无关代码 `internal/api/automation_robots.go:391 unreachable code`，未改该文件。
- 前端：改动文件 `eslint src/pages/RoomMaintenancePage.tsx src/types.ts` 通过；`npm run build` 通过（Vite 仅提示既有大 chunk）。全量 `npm run lint` 仍报既有 unrelated automation 页面错误（AutomationDeployPage/AutomationStrategiesPage/handRank/useAutomationStream），未修改这些文件。
- 前端产物：`dist/index.html`（580 B，sha256 `ea8c17cf…`）、`assets/index-D1zlmCh8.js`（1,188,405 B，sha256 `56d309e8…`）、`assets/index-xgroWCG-.css`（289,263 B，sha256 `be9a3972…`）。
- 正式游戏服只读探测（`127.0.0.1:8890`）：`查询_俱乐部_房间_信息` 对 owner 俱乐部 565107 返回 `ret_code=512`、真实 JSON 数组 2 条，`room_count=2`、首房 280384，字段与文档一致。
- 正式数据集成探针（临时 `internal/api` 测试二进制，运行后已删除，不入库）：使用生产 runtime 配置连接正式库并直接调用新 handler；`scope=club&id=565107` 与 `scope=union&id=500215` 均返回 200，`target.clubId=565107`、`clubName=测奖池`、`unionName=别人`、`total=2`、`ready=2`、首房 280384。

## 正式部署与验收（2026-12-21 13:03:40，服务器日志时间）

- 目标：正式服 `8.153.70.197`，部署根 `/www/.xuanmanager`。
- 新二进制：Linux amd64 静态 ELF，12,685,496 B，sha256 `48f3416d557bef8ef6e445ff2f13aa609c1c286ac1fca031febf4e6638fef991`；线上二进制哈希与本地一致。
- 前端：以暂存 tar 解包后与旧 web 原子换目录，线上三个文件 sha256 与本地一致；Caddy `http://127.0.0.1:28800/xuanmanager/` 返回 200，引用新 JS/CSS，公网路径 JS 200/1,188,405 B、CSS 200/289,263 B，bundle 命中「按俱乐部或联盟查询」和 `/api/game/room-maintenance/rooms`。
- 进程：单 supervisor（12931）+ 单 `bin/xuanmanager`（12938），启动于 2026-12-21 13:03:40；日志显示 carousel worker started、XuanManager started，agent ws 随后重连。
- 路由：`GET /api/game/room-maintenance/rooms?...` 未登录 401（路由存在且鉴权生效）；旧 `/api/game/room-maintenance/clubs` 404；`/api/health` 200。
- 回滚点：二进制 `/www/.xuanmanager/backups/xuanmanager.20261221-1309-roomquery-rollback`（旧 sha256 `186c74ac…`）；前端 `/www/.xuanmanager/backups/web.previous-roomquery-20261221-1309`。回滚：`bash /www/.xuanmanager/stop.sh` → 还原两处 → `bash /www/.xuanmanager/start.sh`。
- 已核对回滚备份存在，并清理暂存目录 `/www/.xuanmanager/incoming-roomquery-20261221-1309` 与远程临时探针输出。

## 未验证 / 下一步

- 未使用管理员登录态在浏览器实点页面（部署后页面资源、路由鉴权与处理器对正式库/游戏服的集成查询均已核验）；请管理员刷新 `/xuanmanager/` 后进入房间维护，用真实俱乐部 ID 或联盟 ID（例如联盟 500215 / 俱乐部 565107）确认页面交互和展示。
- 页面只读，不恢复解散、全部解散或全局创建开关；旧 `/api/admin/hall/rooms` 仍为历史大厅列表接口。
- 本次源码未提交、未推送；Git 提交和推送由用户明确触发。
