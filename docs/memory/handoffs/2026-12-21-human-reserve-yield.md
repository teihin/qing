# 每桌给真人留空位 + 输钱机器人协调让座 + 筹码不足离桌

日期：2026-12-21。需求：机器人主要凑桌，但不能占满，要留座给真人；真人在座变多时由输钱的机器人让座；各自调度不能让一桌机器人全部同时走；截图里机器人输完仍留座等倒计时不允许。

## 策略字段（后端 + Web）

| 字段 | 默认 | 说明 |
|---|---|---|
| `humanSeatReserve` | 2 | 每桌给真人预留的空位：目标机器人 = min(maxRobotsPerRoom, 总座位 - 真人数 - 预留空位) |
| `emptySeedMaxRobots` | 2 | 空桌(0 真人)最多先放几台机器人当种子；有真人后再按公式补 |
| `maxRobotsPerRoom` | 7（线上）| 机器人绝对上限，公式再取 min |

- `XuanManager/server/internal/api/automation_ops.go`：config 结构 + 校验（预留 0–8，空桌种子 0–20）。
- `automation_robot_club_gold.go`：单机策略覆盖白名单支持两个新字段。
- `XuanManager/web/src/pages/automation/{shared.tsx,StrategyConfigForm.tsx}`：策略表单新增「每桌预留空位」「空桌机器人种子数」，默认 2/2。

## Worker 逻辑（`XuanManager/agent-client/client.js`）

1. `parseRoom`：增加 `robotCount`（与后台下发的 robotGuuids 比对）和 `humanCount`（保守取 `max(player_list 非 init 数, player_and_watcher_count) - robotCount`）。
2. `targetRobotsForRoom()` / `pickRoom()`：
   - 目标 = `min(maxRobotsPerRoom, M - H - reserve)`；H=0 时再 `min(emptySeedMaxRobots)`。
   - 过滤 `need = target - R <= 0` 的房间；按 `need * (H>0 ? 3 : 1)` 加权随机选房 + 原 `roomAvoid` 过滤；日志「选定房间 … 真人 x、机器人 y、目标 T/上限」。
3. `tryTakeSeat()`：入座前用 `roomReserveOccupancy()` 的 `target/surplus` 判断（不再只看 maxRobots 上限）；达到目标直接换房，避免并发挤超。日志「同桌机器人 n/N 已满（按每桌预留空位/仅计机器人账号）」。
4. **让座**：
   - `roomReserveOccupancy()`：按当前房 `state.players` 统计真人数/机器人（robotGuuids 区分），`target = min(cap, M-H-reserve)`，空桌适用种子上限，`surplus = R - target`。
   - `afterSettle` 改为：先检查 `surplus > 0 && lastRoundDelta < 0`（本轮输钱）→ 申请让座令牌；批准则 `leaveAfterSettle('human-reserve-yield', yieldCooldownMs=180s)` 不续入离房；否则 `afterSettleContinue` 继续续入。
   - **协调避免全部走**：新增后端 `POST /agent/v1/room/yield-claim`（agent 令牌鉴权，Server 内存 map `roomId:roundId`，TTL 15 秒）同一房间同一轮只批准第一台；其余本轮继续留在原房。服务端不可用时本地兜底 `localYieldFallbackGrant()`：房内机器人按 `sha1(roomId|roundId|guuid)` 排序，只允许排第一的机器人让座，绝不会集体离桌。
5. **筹码不足不能留座倒计时**：`markFundShortage` 时若已在本房（seated/seatLeft/needBuyin）→ `leaveRoomForEmptyStack()` 立即离房（`leaveRoom('fund-empty')` + Waiting + 1.2s 后重新找房/等补分）；大厅缺钱才进入 `watchFunds` 等待，余额恢复后 `requestRooms` 重找房。另：仅剩自己且赢 + 余额不足最低带入也不再留座，直接离房。
6. 配置热更新日志增加 `每桌预留空位 N`、`空桌机器人种子 N`。

## 部署（2026-12-21 13:08~13:14）

- `bin/xuanmanager` md5 `fe80d378ec163772218aaa1e7bb48e36`（备份 `xuanmanager.bak-reserve-20261221`），health 200。
- `www/web` 新 dist（备份 `web.bak-reserve`）。
- `agent-client/client.js` md5 `599509f7d03c5d3a5c78e86df45bec50`（备份 `client.js.bak-reserve-20261221` / `...reserve2...`）。
- 3 个 xuanagent 重启，34 clients 在线。启动日志确认：「同桌机器人上限 7（…每桌预留空位 2，空桌种子 2…），机器人账号清单 38 个」。
- 线上日志样例：`选定房间 600864（…在座 2/8，真人 2，机器人 0，目标 4/7）`、`同桌机器人 2/2 已满（按每桌预留空位/仅计机器人账号），换房`。
- 只读探测：`POST /agent/v1/room/yield-claim` 未带令牌返回 401（路由已存在）；Web dist 包含 `humanSeatReserve`。

## 待观察

- 线上让座日志（`真人优先让座` / `让座令牌批准` / `筹码不足…离桌让位`）与实际离桌频率；旧有超员桌（如机器人占 7 的空桌）需等机器人输钱逐轮让座（每轮最多 1 台）才会降回目标。
- `stayBuyinTimes` 目前线上 20（已由策略配置），`roomAvoidMs=10 分钟` 仍偏长；建议视观察调为 1–3 分钟。

## 选房优先级修正：按创建时间最早的房间，空房最后（2026-12-21 14:02）

- 用户明确优先级：先按房间创建时间最早找位；房间满/达到机器人进入上限就跳过找下一间；所有有真人的房都满/不满足才去坐空房间。
- `client.js` `parseRoom`：
  - 修正真实 `查询_俱乐部_房间_信息` 的 `player_list` 格式为**在座玩家 guuid 字符串数组**（如 `["781786","628902"]`），同时兼容对象数组/init 占位；`robotCount` 按 `robotGuuids` 比对，`humanCount = 实际在座人数 - robotCount`（名单缺失才退回 `player_and_watcher_count`）。此前把字符串当对象导致 robotCount 恒为 0。
  - 记录 `createAt = create_datetime`（兼容 create_time/created_at）。
- `pickRoom`：不再加权随机；先过滤关闭/满座/底皮/余额/避让/不满足目标（`need <= 0`）的房；候选按 `hosted（有真人且还缺机器人）> unknown（旧格式）> 空房` 分层，同层按 `createAt` 升序（相同按房号）固定选最早；空房仅作为最后兜底。日志输出创建时间。
- 部署：`client.js` md5 `322f1c789746574ece77c3e9e5c49f73`（备份 `client.js.bak-earliest-20261221`）；3 个 xuanagent 重启，34 clients 在线。
- 线上实测（8890 原始房间列表）：`player_list: ["208227","175154","781786","628902","684828"]`（含机器人 guuid），`create_datetime: "2026-12-21 12:59:29"`；新客户端选定房间日志已带创建时间（如 `创建 2026-12-21 13:34:34，在座 0/8，真人 0，机器人 0，目标 2/7`）。已启动机器人的分布需后续重选/离房时才按新顺序重排。

## 修复：空桌种子上限默认 2 导致老房间不补、只去新房/失业（2026-12-21 14:07）

- 线上现象：测试俱乐部 678565 房间 293567(3机器)、625793(4)、483750(3)、482506(2) 分散；8 台 idle 一直「查询房间（没有可用房间）」。
- 根因：策略 `emptySeedMaxRobots=2`（表单默认）把 H=0 房间目标压成 2，已有 3/4 台的老房间 `need<=0` 被跳过，新进机器人只能落到新空房 482506（2/8）或找不到房；并非创建时间排序失效。
- 修复：`emptySeedMaxRobots=0` 语义改为「不单独限制」，只有显式 >0 才限制空桌；目标统一为 `min(maxRobotsPerRoom, maxSeats - 真人数 - humanSeatReserve)`（8座、预留2 → 6）。`client.js` 默认 0；前端表单默认 0/hint 说明；线上策略 id=1 config_json 已置 `emptySeedMaxRobots=0`（`humanSeatReserve` 保 2）。
- 部署：`client.js` md5 `e3f01b442daca9cd9c5bc59c100a7f33`（备份 `client.js.bak-seed0-20261221`），web 新 dist（备份 `web.bak-seed0`），3 个 xuanagent 重启，34 clients 在线。
- 实测：热更新日志 `策略参数更新：空桌机器人种子 0`；随后 `选定房间 293567（创建 2026-12-21 13:21:57，在座 2/8，真人 0，机器人 2，目标 6/7）` 多台补入；14:08 线上 678565：293567=6、625793=6、483750=4、482506=2、shortage=2（机器人补分等待）、idle=0。A1TEST 563443=6、333199=8（旧/并发存量，结算按让座令牌逐轮降到6）。
- 另：worker031~034 的 `desired_status=stopped`、`club_id` 为空，未纳管调度；worker029/030 为 shortage（俱乐部金币不够最低带入，等补分）。

## 修复：同批机器人原房续入次数用尽后同时离桌（2026-12-21 14:16）

- 现象：14:10:32 同一秒内 worker011/021/024/026 四台机器人同时离开房间 483750（日志「本轮结束，离开房间 483750（1 分钟内不再进）」），会把整桌打空。
- 根因：`afterSettleContinue` 中 `stayBuyinCount >= stayBuyinTimes` 时各自直接 `leaveAfterSettle`，自然轮换没有令牌协调（之前令牌只管“给真人让座”）。
- 修复：`client.js` 新增 `requestRotationLeave(reason)`；自然轮换离房也调用 `claimRoomYieldToken(roomId, roundId)`，与让座**共用后端同一 `room:round` 令牌**（15s TTL）——同一房间同一轮最多只允许 1 台机器人因让座/自然轮换离桌；没拿到令牌的机器人本轮照常续入再打一轮，下一轮重新申请。余额不足等被迫离桌、房间关闭/解散不受此限制。
- 部署：`client.js` md5 `1e6a9ed33621e3af46fbe9cb0cb47f46`（备份 `client.js.bak-rotation-20261221`），3 个 xuanagent 重启，34 clients 在线；14:16 分布恢复：678565 的 293567=6、625793=6、482506=6（5 playing+1 seated）、shortage=2。

## 修复：PlayerList 空位占位滞后导致 482506 有 5/8 却误判无空座去坐空房（2026-12-21 14:19）

- 现象：截图 482506 5 台机器人（目标 6，还能进 1 台），但 worker026 去了空房 558853（1 台）。
- 日志追踪（14:12:33~39 worker026）：选定 482506（在座 5/8，机器人 5，目标 6/7）→ 进入后 `预坐_事件 site=4` → 服务端回 770「当前座位已有玩家」（PlayerList 空位占位滞后/只有一个 init 座 4）→ `房间 482506 没有可用空座（本房试过 1 个座位），换房` → 离开，14:12:40 改选空房 558853。
- 修复 `freeSeats(players)`：不再只在没有 init 占位时才补齐座号；始终按 `state.roomMeta.maxSeats`（或 roomSetting 人数，兜底 8）补齐 `0..maxSeats-1` 中未被占用的全部候选号，与 init 占位合并去重。这样某座被拒（badSeats）后仍会继续试其他空座，不会因滞后的单一 init 占位误判整房无座去空房。
- 部署：`client.js` md5 `e0d36ce09463669810fde4cc6512fb74`（备份 `client.js.bak-freeseats-20261221`）；3 个 xuanagent 重启，34 clients 在线。

## 修复：重新占座只发 site 被回 770「请先选择带入分数」，导致试完座位失败转去新空房（2026-12-21 14:24）

- 现象：293567 显示 4~5/8（目标 6）可进，但机器人反复「进入房间超时/本房无空座」退出并去新空房 852590/797335。日志 worker028/020 等：预坐 site 成功 512 → `留座但不在座（桌面 4840），发回座` → 客户端只发 `{header:'坐下_事件', site:2}`（无 money）→ 服务端 770「请先选择带入分数」→ 后续预坐回 769 → badSeats 累计 → 「没有可用空座」离房。
- 修复：`tryBuyin` 的 `enoughForSeat` 分支改为 `sendApplyBuyin(acc,'resit-force',true)`；`sendApplyBuyin` 新增 force 参数跳过“桌面已有足够分”的跳过逻辑，发送带 `money/ready/type=申请/club_id` 的 `坐下_事件`。不再发无 money 的 site-only 回座。
- 部署：`client.js` md5 `173e16482499f9c6f216ad4f4409ff74`（备份 `client.js.bak-resit-20261221`）；3 个 xuanagent 重启，34 clients 在线。日志已出现新分支 `留座但不在座（桌面 …），按服务端要求带 money 重新申请坐下`。

## 修复：断线恢复后 maxSeats 回退成 occupied+2，7 台机器人目标被算成 7 不出让（2026-12-21 14:33）

- 用户反馈 625793 连续多局 7 台机器人、配置留 2 空位却没退出让位。
- 根因：`roomReserveOccupancy` 的 `maxSeats` 回退为 `Math.max(8, occupied + 2)`；重启/恢复房间时 `roomMeta.maxSeats=0`，7 台机器人时算成 9 座 → target=min(7,9-0-2=7)=7、surplus=0，`afterSettle` 永远不进入让座；选房列表阶段却按真实 8 座算 target6，形成“新人不进、里面 7 台不让”的卡死。
- 修复：`maxSeats` 回退顺序 roomMeta.maxSeats → roomSetting「N人」→ 默认 8，不再用 occupied+2。
- 部署：`client.js` md5 `4dfcb00819803198dcefc5f9e5ee2f2a`（同时包含前面的 local fallback 兜底修复；备份 `client.js.bak-maxseats-20261221`）；这次采用**逐节点滚动重启**（srv-02 14:31:25 → srv-01 14:31:49 → srv-04 14:32:13，各隔 24 秒），3 agents / 34 clients 恢复；14:33 DB 625793=6（5 playing+1 seated），558853=6、852590=6，shortage=2。

## 远程决策等待逻辑整改：有效 200 final 放不下 target_delay 时立即提交（2026-12-21 15:07）

- 服务器整改要求：收到正确的 200 service final 后，若 target_delay_ms 在安全窗口内放不下，应在状态仍一致时立即提交该 service final；不能先等待到窗口不足再因 countdown_low 丢弃改本地兜底；fallback 审计字段保持真实。
- `client.js` `scheduleRemoteDecision` 修改：
  - 收到响应计算 `remaining = windowMs - elapsed`、`maxSafeWait = max(0, remaining - reserveMs)`、`desiredWait = max(0, target - elapsed)`；
  - 若 `desiredWait > maxSafeWait` → `wait = 0`（记录 `target_delay_shortened=true`，info 日志「远程决策返回有效 final，target_delay=…ms 放不下…立即提交服务 final」），立即走 `doSend`；
  - 删除响应到达后 `available <= 0 → countdown_low 本地兜底` 的分支；
  - 删除 `doSend` 内提交前的 `windowMs - elapsedNow - reserveNow <= 0 → countdown_low` 分支；仍保留 `stillCurrent()` 状态一致性校验、去重、`invalid_show_final/invalid_action` 的本地保命兜底（这些 fallback 仍写 `fallback_used=true`、`fallback_reason`、`submitted_matches_service_final=false`）。
  - 审计新增 `target_delay_ms`、`schedule_wait_ms`、`target_delay_shortened`；正常提交服务 final 时 `fallback_used=false/fallback_reason=null`，Show 的 `submitted_matches_service_final` 仍严格比较提交 showlist 与 service_showlist。
- 部署：`client.js` md5 `8948675655ce641720d79bb765dfe6c3`（备份 `client.js.bak-waitlogics-20261221`），逐节点滚动重启 srv-02 15:05:31 → srv-01 15:05:55 → srv-04 15:06:19，3 agents / 34 clients 在线。

## 远程决策窗口改用游戏实际 remaining_ms + RPC 超时 1500ms（2026-12-21 15:33）

- 服务器新整改要求：用实际 remaining_ms 计算窗口，而不是固定 decideTimeoutMs；target_delay 放不下时立即提交有效 service final；可选把 RPC timeout 临时提到约 1500ms。
- `client.js`：
  - 新增 `extractDecisionRemainingMs(payload)`：优先 `remaining_ms/remainingMs/remain_ms`，其次 `countdown` 秒数×1000；`rememberDecisionRemaining` 在收到 `决策_倒计时_消息` 及所有决策状态起点时记录 `state.decisionRemainingMs/decisionRemainingAt`。
  - `scheduleRemoteDecision`：`windowMs = 实际 remaining_ms（2.5s 内新鲜）否则 configWindowMs`；若「轮到我」状态消息先于倒计时广播到达，最多等约 480ms（60ms×8）让真实窗口到达后再发远程请求，不再用固定 6000ms 直接算。
  - `cfg.decisionTimeoutMs` 默认 500→1500ms（`XUAN_DECISION_TIMEOUT_MS` 可覆盖；仍受 `availableStart` 裁剪）。
  - 审计新增 `window_ms`、`window_source`（`game_remaining_ms`/`config_fallback`）、`remaining_ms_actual`；保留 `timeout_ms` 以及前次新增 `target_delay_ms/schedule_wait_ms/target_delay_shortened`。
  - 继续保留前次修复：有效 200 service final 的 desiredWait > maxSafeWait → wait=0 立即提交；不再因提交前固定窗口余量不足触发 countdown_low。
- 部署：`client.js` md5 `75c77a2bf85620cedbac221e2764f583`（备份 `client.js.bak-remaining2-20261221`）；逐节点滚动重启 srv-02 15:31:38 → srv-01 15:32:02 → srv-04 15:32:26，3 agents / 34 clients。
- 实测线上审计已出现：`"timeout_ms":1500 "window_ms":15000 "window_source":"game_remaining_ms" "remaining_ms_actual":15000`；倒计时日志带 `实际剩余窗口 15000ms`。

## 修复：结算期间 PlayerList 的真人/机器人 status=init 被过滤，导致有人也不触发让座（2026-12-21 16:24）

- 现象：819231 有真人 856233（a1）和 6 台机器人，只剩 1 空位，用户和机器人打了好多轮没有机器人让座，之后 worker035 因丢座后重新占座检查 `5/5 已满` 才离开。
- 根因：`roomReserveOccupancy()` 里用 `holding=['leave','ready','running','sit','sited','play','playing']` 过滤 status，把 status='init' 的真实在座玩家（结算/重新带入过渡期间 PlayerList 对真实 id 也会发 status=init，如 981050 日志）全部忽略 → occ.humans=0, occ.robots=0, surplus=0，afterSettle 永不触发让座；直到 tryTakeSeat 重新检查时状态恢复 ready/running 才发现 5/5 已满。
- 修复：`state.players` 已过滤掉 id=init 的空位占位，`roomReserveOccupancy` 不再按 status 过滤，统计所有非空 id（机器人按 robotGuuids 区分）。
- 部署：`client.js` md5 `339cb8750e4b51e8144675a6d022eb40`（备份 `client.js.bak-occinit-20261221`）；逐节点滚动重启 srv-02 16:22:28 → srv-01 16:22:52 → srv-04 16:23:16，3 agents / 34 clients。

## 投放管理：已投放机器人列表增加俱乐部积分与上下分（2026-12-21 17:30）

- 需求：后台「投放管理」查看俱乐部的已投放机器人列表中，增加机器人在当前俱乐部的积分展示，并提供单台上分/下分和批量上分/下分。
- 后端：`deployRobotItem` 新增 `clubGold *int64`；`queryDeployRobots` 扫描完机器人后用 `loadRobotClubGoldTargets(ctx, ids, clubID)` 查 `kbedm.third_marketing_info → kbedm.tbl_Account.sm_club_gold/sm_club_gold2`，填当前俱乐部积分（无记录为 null）。上下分复用既有 `POST /api/automation/robots/club-gold`（权限 `automation.robot.operate`，1~100 台、需 reason/confirm，上分用 `异步_发放_玩家_奖励`，下分用 `添加_俱乐部_成员_积分` 负数并回读余额；只改俱乐部积分，不改牌桌筹码，需重新带入生效；下分不能超过当前积分）。
- 前端：`AutomationDeployPage.tsx` 的 `DeployRobotItem` 加 `clubGold: number|null`；明细表新增「俱乐部积分」列；行操作加「上分」「下分」；表头操作区加「批量上分」「批量下分」（用现有勾选）。`AutomationRobotsPage.tsx` 导出 `RobotClubGoldModal` 并支持 `fixedClubId/fixedClubName`（投放详情固定当前俱乐部，不再走俱乐部下拉）。
- 验证/部署：`go test ./internal/api` 通过；`npm run build` 通过。`xuanmanager` md5 `fc5d1026335fe7909562d51d52bed0cf`（备份 `xuanmanager.bak-deploygold-20261221`）重启 health 200；web 新 dist（备份 `web.bak-deploygold`），bundle 已含「俱乐部积分/批量上分/批量下分」。

## 修复：tryTakeSeat 把 PlayerList 里的自己算成已占机器人位，导致 187211 5/6 误判已满去空房（2026-12-21 17:32）

- 现象：截图 187211 显示 5 台机器人（目标6），worker022 17:28:35 在房内尝试入座却 17:28:41 打「同桌机器人 6/6 已满」离开；随后 17:28:42 房列表无可用房，17:28:42 选新空房 602751（1台机器人）。worker015 17:29:59 同样在 187211 打 6/6 已满离开。
- 根因：`roomReserveOccupancy()` 统计 `state.players` 时包含了自己（PlayerList 对尚未入座/留座中的机器人也会有自己的一行，id 为真实 guuid）；`tryTakeSeat` 用 `max(seatedRobotsInRoom(), occ.robots)` 判断，5 个其他机器人+自己=6≥目标6 → 误判已满，把自己赶走。
- 修复：`roomReserveOccupancy(includeSelf=true)` 支持排除自己；`tryTakeSeat` 入座前检查改用 `roomReserveOccupancy(false)`，`afterSettle` 让座检查仍用默认（含自己）统计机器人实际在座数。`seatedRobotsInRoom()` 本身已排除自己。
- 部署：`client.js` md5 `89080e57fbfbef08d9e3ec35d1780b42`（备份 `client.js.bak-selfcount-20261221`）；逐节点滚动重启 srv-02 17:31:04 → srv-01 17:31:28 → srv-04 17:31:52，3 agents / 34 clients。

## 房间维护在桌明细：补齐所有在座真人（2026-12-21 17:58）

- 需求：房间维护展开的「在桌玩家与输赢」列表原来只显示机器人，需要把所有在座位上的人都显示（真人+机器人）。
- 后端 `server/internal/api/club_rooms.go` `mergeClubRoomParticipants`：以游戏服实时 `player_list` 为权威，除了从 usr_total_score/usr_round_score 和自动化机器人档案构建参与者，还对 `player_list` 中每个 numeric guuid（或非数字昵称）检查是否已存在；不存在则补建 `clubRoomParticipant{PlayerID/PlayerName, IsRobot: robotGuuids[id]}`。这样没有 score 记录/不在机器人档案里的在座真人也会出现在 players[]；`robotCount` 仍只数机器人，`players` 总数含真人。
- 前端 `RoomMaintenancePage` 原本就遍历 room.players 渲染全部（机器人显示终端/账号与调度按钮，非机器人显示「真人玩家」、无勾选框），无需改前端。
- 验证：`go test ./internal/api` 通过；构建 `xuanmanager` md5 `b3c7237fc51d5d141d934e28c2bb62b8`（备份 `xuanmanager.bak-roomplayers-20261221`）；重启 health 200。

## 远程决策支持 persona_id 性格字段（2026-12-23 00:04）

- 按最新《传销扯旋客户端出牌决策器-客户端接口文档》§2.3（2026-12-22 23:58 更新）：`locator.v1` 新增可选 `persona_id` int 0..63；服务端透传到游戏服快照 `state.v1.persona_id` 并参与 fingerprint；缺省/非法范围由客户端避免。
- 客户端映射（`client.js` `PERSONA_ID_BY_PERSONALITY`，已回填到接口文档 §3.2 persona_id 取值说明）：
  - 0 = 未设置/默认
  - 1 = 冷静/保守型 `conservative`
  - 2 = 激进型 `aggressive`
  - 3 = 老练/老树子型 `veteran`
  - 4..63 保留，当前不使用
- 实现：
  - `client.js` 增加 `cfg.personality`（启动读 `XUAN_POLICY_PERSONALITY`/`XUAN_PERSONALITY`），`applyConfig` 收到 personality 热更新时同步 `cfg.personality` 并打印 `远程 persona_id=N`；
  - `personaIdFromPersonality` 映射后，`scheduleRemoteDecision` 将 `personaId` 传入 `remoteDecision.decideRemote`，并写审计 `persona_id`；
  - `remote_decision.js` 新增 `normalizePersonaId`（严格整数 0..63，否则 0）和 `buildLocator` 的 `persona_id` 字段并导出；不发送其他完整局面字段。
- 验证：`node --check client.js` / `remote_decision.js`、`node remote_decision.test.js` 通过（新增 persona_id 默认0/有效1/1.5与64回退0/63边界测试）；滚动重启三节点后线上审计已出现 `"persona_id":2`、`"persona_id":3`；当前库性格分布 aggressive=10/conservative=12/veteran=16；`/healthz` 当前 policy_version=`candidate_linear_v8_v20features_open1`（客户端未硬编码，兼容）。
- 部署：`client.js` md5 `67ab2f7c3823f06da68c00559bc8817f`（备份 `client.js.bak-personamap-20261223`），`remote_decision.js` md5 `e72caf5c73799b416412f799a045e58c`（备份 `remote_decision.js.bak-persona-20261222`）；00:02:41~00:03:53 滚动重启，3 agents / 34 clients。
- 说明：文档注明当前 active 模型的 state_persona_id 权重为0，目前传非0不改变动作，待重训/策略消费；游戏服 Hall.py/player.py 透传需按文档手动重启才能让快照看到新 persona_id。

## 投放管理：机器人性格展示/单台设置/批量设置 + 策略默认性格（2026-12-23 00:10）

- 需求：投放管理「已投放机器人」列表显示当前性格，支持单台和勾选多选批量设置性格；未单独设置时默认跟随策略里的性格。
- 后端：
  - `automationStrategyConfig` 新增 `personality`（可选 aggressive/conservative/veteran，空=未设置）；`validateAutomationStrategyConfig` 校验；`automation_robot_club_gold.go` 单机 override 白名单加 `personality`。策略编辑表单新增「策略默认性格」下拉。
  - 新增 `POST /api/automation/robots/personality`（权限 `automation.robot.update`）：请求 `{ids:[1..100], personality:"aggressive|conservative|veteran|"}`；空字符串表示清除单独设置、跟随策略；逐台校验 scope，写审计 `automation.robot.personality`；返回 results/succeeded/failed/message。实现文件 `server/internal/api/automation_robot_personality.go`。
  - `deployRobotItem` 新增 `personality`（机器人单独设置，空=跟随策略）、`strategyPersonality`（绑定策略默认）、`effectivePersonality`（robot 优先，否则策略）；`queryDeployRobots` 联表读取 `rs/gs.config_json` 解析 default。
  - `queryAgentAssignments`：robot.personality 为空时先解析绑定 StrategyConfig 的 `personality` 作为生效性格；策略也为空才沿用原随机兜底并回填。新创建机器人不再随机写死 personality，留空以继承策略默认；旧机器人已写入的单独性格保持不变（可在投放管理批量选「跟随策略默认性格」清除）。
- 前端：`AutomationDeployPage` 机器人表新增「性格」列（显示生效性格 + 单独设置/跟随策略/默认来源），行操作加「设置性格」，表头加「批量设置性格（N）」；`RobotPersonalityModal` 选择选项（跟随策略默认/激进/保守/老树子），调用新 API 后刷新。`StrategyConfigForm.tsx` 新增「策略默认性格」。
- 验证/部署：`go test ./internal/api` 通过、`npm run build` 通过；`xuanmanager` md5 `232af32d8dc0a33522f44704e01de8c8`（备份 `xuanmanager.bak-personality-20261223`）重启 health 200；web 新 dist（备份 `web.bak-personality`）bundle 已含「策略默认性格/批量设置性格/跟随策略默认性格/设置机器人性格」；新接口未登录返回 401（路由存在）。xuanagent 无需改（已支持 personality config 热推送）。

## 2026-12-23 19:26 机器人全部没进房：服务器根盘 /tmp 写满（ENOSPC）

- 现象：3 个 xuanagent 在跑但 client.js=0，worker stderr `Error: ENOSPC: no space left on device, write`；根因 `/dev/nvme0n1p1` 99G 用满（100%），`/tmp/xuanagent-game/worker*-YYYY-MM-DD.log` 累积 **85G**（每个 worker 每天约 200~330MB，按日分文件但从不清理）；`/tmp/s1.txt` 481M 等也占空间。`/www` 独立 nvme 仅 59%，XuanManager 本身正常。
- 处理：
  1. 删除 `/tmp/xuanagent-game` 中 2026-12-23 之前的旧 worker 日志及 `/tmp/s1.txt`，根盘立刻降为 14G/99G（空余 81G，15%）；
  2. 等待后 34 个 client 全部恢复，机器人从 0 在房逐步恢复（19:28 已有 26 台 playing/seated，另 10 idle 正在重连/入场、2 shortage 等补分）；
  3. `agent-client/client.js` 新增 `GAME_LOG_KEEP_DAYS`（默认 3，`XUAN_GAME_LOG_KEEP_DAYS` 可调 1~30）及 `pruneOldGameLogs(today)`：日轮转时删除 `*-YYYY-MM-DD.log` 中早于 cutoff 的旧日志；新 `client.js` md5 `8bdc2f6599b86e4898c93c3677207845`（备份 `client.js.bak-logret-20261223`）已上传生产，**未重启正在运行的 xuanagent**（旧进程仍跑上一版，下次滚动重启加载新清理逻辑）；
  4. 立即加用户 crontab：`17 * * * * find /tmp/xuanagent-game -maxdepth 1 -type f -name "worker*-*.log" -mtime +3 -delete # qing-agent-game-log-retention`，每小时清理超过 3 天的旧日志，避免复发。
