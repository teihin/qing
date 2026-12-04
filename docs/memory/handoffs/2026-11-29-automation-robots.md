# 交接：自动化机器人（投放 / 坐站 / 打牌 / 策略）

更新：2026-12-04。范围：2026-11-25 ~ 2026-12-04 的自动化机器人线路。**每次改动机器人相关代码后，必须回来补这一份。**
已完成部分已提交（`72300b1a`，分支 `codex/club-ui`），**未推送**；后台与前端只部署到测试服，正式服未动。

## 1. 代码位置

| 模块 | 路径 | 说明 |
|---|---|---|
| 后台 API | `XuanManager/server/internal/api/` | Go 1.x，主入口 `automation_*.go` |
| 节点程序 | `XuanManager/server/cmd/xuanagent/` | Go，跑在本机，负责拉起/守护客户端 |
| 客户端 | `XuanManager/agent-client/` | Node（`client.js` 网络与状态机、`strategy.js` 策略） |
| 后台前端 | `XuanManager/web/` | React + Vite，构建产物 `dist/` |
| 文档 | `docs/memory/CURRENT.md`、`archive/2026-11-2x/` | 每步结论与归档 |

测试服：`154.37.155.17`，后台 `/www/html/.xuanmanager`（web 静态目录 `web/`）。
登录：`ssh -p 2233 -i ~/.ssh/id_ed25519_newserver client_update@154.37.155.17`。
游戏服：`154.37.155.17:20013`（KBEngine，ws 直连）。

## 2. 已完成

### 2.1 通道与指派
- 节点注册 / 心跳 / 命令全部走长连接（WS），后台另有 SSE 推前端（详见 `2026-11-25-automation-realtime-channel.md`）。
- `worker janitor`：节点离线满 1 分钟才释放机器人并重分配；`assign robots to worker` 有日志。
- 指派下发带 `roomId`，客户端重连后能回原房（`XUAN_RESUME_ROOM`）。

### 2.2 客户端坐站流程（对齐真实客户端）
时序（严格串行，`pendingReq` 闸门保证同一时刻只有一个请求在飞）：

```
进房 → 等 PlayerList（≤3 秒，主动 reqPlayerList 节流 2.5 秒）
      ├ 已在座 + 桌上有分 → 什么都不发，直接打
      ├ 已在座 + 桌面 0 分 → 坐下_事件 {money,ready:1,type:"直接",club_id}
      └ 无座 → 玩家_补芒_查询{context:"坐下N"}
                → 收到 PromptInfo2「不补芒」→ 预坐_事件{site:N}
                → 收到 onGameCommand 200/0x200/512 → 坐下_事件{...}
```

要点（每条都是踩过坑改出来的）：

- **座位号是 0 基**（`site:0` 是第一个座位，PlayerList 的 `num` 也从 0 起）。之前按 1 基发，整体错位一格，一路撞「当前座位已有玩家」。
- **预坐回包走 `onGameCommand`，不是 `onRoomCommand`**；成功码 `200 / 0x200 / 512`。
- 带入报文与真实客户端一致：`{"header":"坐下_事件","money":100,"ready":1,"type":"直接","club_id":"<当前房间所属俱乐部>"}`；`type` 只有局间补分才用 `申请`。
- `PlayerList` 要校验 `room_id`，迟到的旧房数据直接丢弃；`status` 区分 `init`(空位) / `leave`(留座未坐) / `ready`·`running`(已坐)。
- 属性归属：先按 PlayerList 定下的座位号判，座位号未知才回退 guuid 比对。

### 2.3 打牌
- 看牌：只在状态含「决策_看牌」时发 `玩家_搓牌_事件`；`搓牌_决策_/搓牌_等待_` 这类动画中间态不动作（否则会把窗口标识占掉，正式窗口被跳过）。
- 分牌：`is_chepai=True` 或状态含「扯牌/分牌」→ 手牌满 4 张才 `reqShow({"showlist":[[t,n]×4]})`，顺序是「目标组 2 张 + 手牌组 2 张」。
- 手牌里的 `[0,0]` 是**未翻开的暗牌占位**，不能过滤（真实客户端原样收进 `handCardEx`）。
- 兜底：`is_action` 与本人 `决策_倒计时_消息` 双触发；3 秒没出牌强制过牌；策略异常走 `safeDecide` 退化为过牌，**不再崩进程**。
- **三个常被问到的游戏命令**：`执行检查_命令` 我们只在**配牌开启**时用（结算后为下一局申请，带 `click_count`），
  默认不调；真实客户端的「修复」按钮也发这个 header 但**不带 click_count**，语义不同别混。
  `执行安全_命令`（真实客户端牌桌「策略N」按钮，`{"style":N}`）**我们没调用**。
  `查询_房间_游戏_信息` 每局调两次：发牌时（取全桌 `take_pai`）+ 结算后（留最终四张与得分），被拒一次就置 `roomInfoDenied` 不再调。
- **分牌（2026-12-02 修）**：`bestSplit` 原来「最大门」和「最小门」各自全局取最优，两者可能来自不同排列，
  拼 4 张会**同一张牌重复**（`[[1,4],[1,9],[0,2],[1,8]]` → 发出 `[[0,2],[1,8],[1,4],[0,2]]`）→ 服务端 769 拒、卡到超时。
  现改为同一排列内拆、四张唯一（500 手随机校验 0 错）；分牌阶段 3 秒没推进改为**重发 `reqShow`**（该阶段不接受 `reqPass`）。

### 2.4 策略
- 芒果规则：手牌含 2/8/9/Q 且（芒果金额 > 桌面剩余分 或 芒果倍数 ≥ 3）→ 大 芒果金额；钱不够则敲。字段：`mang_pi_current`(xN)、`mang_show_pool_amount`(金额)。
- 已知阈值的意义见 `strategy.js` 里 `thresholdsOf` / `planRound`，改参数不改结构。
- **休芒保护（2026-12-02）**：`xiu_mang_count >= xiuMangCountMin(默认5)` 且（手牌含 2/8/Q 或前两张牌型分 ≥ `xiuMangPairFenMin(默认9)`）
  → 不退让成休，改「最低注」或「跟」。开关 `xiuMangProtectEnabled`。
  注意：客户端从 `payload.xiu_mang_count` 读次数，**字段名尚未实测确认**，为 0 时保护不触发。
- 牌型分表在前 60 行（`NAME_FEN` / `NAME_CONFIG` / `SINGLE_FEN`），后台只能调阈值不能改表。

### 2.4.1 每局「争赢 / 争输」怎么定
- 时机：新一局拿到前两张手牌后 `planCurrentRound()`（打「第 N 局开局」日志）；之后**每次决策** `strategyContext()` 都按最新净分重算 intent。
- `profitIntent()`：`gap = 目标 - 今日净分`，死区 `max(|目标|×deadbandRatio, 最低带入)`；
  `gap > 死区` → win；`gap < -死区` → lose；否则 neutral。周期模式不在周期内直接 neutral；没设目标也是 neutral。
- `planRound()` 给 win 加两道降级：前两张牌不够大（`handIsBig`）→ neutral；连赢 ≥ `winStreakPause` 局 → neutral。
- **配牌名次要按「前两张」挑（2026-12-04 用户指出）**：只按整手排名取第 2 好会翻车——第 1 好的人前两张烂会直接丢，
  第 2 好反而白赢。现改为 `predictAllHands()` 用 `next_order` 推全桌 4 张，算每人 `openFen`（前两张）与 `fullFen`（整手最强一门）：
  争输用 `pickLoseClick()` 找「我前两张够强（敢跟）+ 整手存在更强且前两张也强的人」的名次；争赢用 `pickWinClick()` 找「整手最强且前两张强」。
  找不到合适名次就不配牌（自然弃牌本身也是一种自然的输法）。
- **输也要像在打牌（2026-12-04）**：争输不再「逢输必丢/休」——`bigHand` 且前两张阶段时**跟注或最小加注**，
  牌到最后一圈才按原逻辑弃/跟；配牌也改成争输要**严格第 2 好（click=12）**：牌看着不错会下注，但打不过第 1 好，输得自然。
  满员判断用 `roomMeta.maxSeats`（取不到按 ≥4 近似），非满员退软模式 2。
- **配牌（2026-12-04 修，按预测牌决策）**：`pairDecisionForNextRound()` 先 `predictNextHand()`（文档 §2.4.3 映射）
  预测下一局原始手牌，再决定：争赢+牌已够大 → **不配**；争赢+牌不够 → 配 `1`；争输+牌已够差 → **不配**；
  争输+牌偏强 → 配 `99`；预测失败按保守值配。发牌后用 `now_pai` 比对验证是否生效（`checkPairApplied`）。
- **配牌（2026-12-04 修，全自动）**：原先 `applyPairing` 与意图无关、后端也没透传 → 从没配过牌。
  现在 `pairClickForNextRound()` 在**结算后**按结算后净分预判下一局意图，自动登记：
  **争赢 → `1`**（最好的一手，软模式被占可往差退）、**争输 → `99`**（小牌最多，不抢唯一的"最差"）、常规 → 不登记。
  开关 `autoPair`（默认开，`false` 才完全不配）；`pairClickWin/pairClickLose` 只做可选覆盖（0=用上面的自动值）。
  click 语义见 `topics/automation-real-client.md`（98 大牌最多 / 99 小牌最多，别记反）。
- 看意图的地方：客户端日志「第 N 局开局…→ 争取赢/争取输/常规打」，或后台机器人详情「当前牌局」头部
  「本局 争赢（距目标 +103）」——`TableState` payload 已带 `intent/intentReason/gap`。
- 落地：win 就「能大就大最低档、否则跟/敲」；lose 就「丢/敲（余额低于安全线敲掉）、加注赶人、最后一圈休」；
  neutral 按牌力+底池常规打。lose 有保护：最后一圈手里有大牌不硬丢。

### 2.5 额度不足（769/301）
- `坐下_事件` 回 **769 / 301** 且客户端提示「带入失败，请检查俱乐部额度或积分」= 额度/积分不足（该文案来自 `panelGameView.onRoomCommand` 对「预坐_事件」非 0x200 的固定提示，不等于真的预坐失败）。
- 现在：直接 `markFundShortage()` → 报 `FundShortage` 事件 → 后台机器人状态置 **`shortage`（额度不足）**，停止一切坐下动作，60s→300s 退避重探，补分后自动恢复。
- 客户端该事件上报节流 10 秒（原来 60 秒，重启后可能一次都不报）。

### 2.7 动作节奏（2026-12-02）
- 本局**第一个动作**额外 +1.5 秒（`roundFirstActionDone`：每局重置，别人先押牌则置位，只给真正第一个补）。
- **分牌**延迟 2.0~3.5 秒随机再发 `reqShow`，日志打 `Nms 后分牌`；延迟期间窗口变了就放弃。

### 2.8 赢家留房（2026-12-02）
- 本局赢（`lastRoundDelta > 0`）且房里只剩自己（`onlyMeInRoom()`，PlayerList 有效玩家仅本人）
  → `afterSettle` 直接 return：不续入、不换桌、不发请求，留座等房间超时解散。开关 `stayWhenLastWinner`。

### 2.10 昵称池（2026-12-04）
- 名单：`server/internal/api/data/robot_names.txt`（运营给的 791 行），`go:embed` 进二进制，
  过滤 1 字/超 8 字符后池 **762 个**；`randomRobotNickname()` 从池里随机，旧的拼接写法只做兜底。
- 创建机器人时仍会查游戏库重名，最多换 40 次。

### 2.9 本机节点管理（后台服务器直接跑 worker，2026-12-04）
- 后端 `automation_local_worker.go`：`GET /api/automation/local-workers`、`POST .../start`（count 1~10）、
  `POST .../{code}/stop`；节点编号自动取 `srv-01..srv-99`，日志 `logs/local-worker-<code>.log`。
- 前端 Worker 页顶部「本机节点（后台服务器）」卡片：填数量一键启动、每行单独停止。
- 服务器环境（两台都备好）：`runtime/node`（**Node 16**，系统 glibc 2.17 装不了 18/20）、
  `bin/xuanagent`、`agent-client/`。启动参数：`-server http://127.0.0.1:8891 -client-dir <deploy>/agent-client -node <deploy>/runtime/node/bin/node`。
- **关闭远端节点（2026-12-04）**：agent 新增 `SHUTDOWN_AGENT` 命令（`a.shutdown()` 停所有终端 → `os.Exit(0)`），
  后台 `case "shutdown"` 先试本机 kill，失败则下发该命令并把节点置 `draining`；远端旧版 agent 不认这条命令，需要换新二进制重启。
- **主列表也能关**：Worker 列表每行新增「关闭」→ `POST /api/automation/workers/{id}/action {action:"shutdown"}`，
  查 `node_code` 若在本机进程表里就结束进程并置 `offline`；远端节点返回 `NOT_LOCAL` 提示去那台机器停。
- 已知限制：进程表在后端内存里，**后台重启后列表会清空**（进程可能仍在跑），需要重新启动或手工 `pkill`。

### 2.6 后台投放
- 「选择俱乐部」改为懒加载树：联盟 → 盟主 → 代理 → …（接口 `GET /api/automation/deploy/club-tree?level=unions|leaders|agents|clubs`）。
- 默认展开到盟主；展开只列**下级代理**（俱乐部不再占节点，`club_id` 为空的成员不返回）；盟主/代理有邀请码即可点选。
- 邀请码取值：`user_guuid=agent_id AND club_guuid=club_id AND status='used'` 最新一条 → 退 `user_guuid=agent_id` → 再退 `club_guuid=club_id`。**只按俱乐部取会导致同一俱乐部下盟主/代理显示同一个码。**
- 已取消「每俱乐部可投放 N 台」限制（前端去「还可投 N 台」与超配额拦截，后端 `ensureAutomationRobotQuota` 直接放行）。
- 联盟名优先取 `kbedm.club_union_info.union_name`（`union_guuid_info.union_name` 里存的是 id 本身）。

## 3. 已知问题（按优先级）

1. **769 的根因未完全确认。** 实测：0 号位用 `{money:100,type:"直接"}` 能坐（512），1/2/3 号位同一报文回 769；账号俱乐部积分 441~10031 都够。目前靠「额度不足就停手」避免刷屏，但**非 0 号位能否稳定坐进去没验证**。下一步要么抓一次真人客户端在非 0 号位坐下的完整报文对比，要么找游戏服确认带入的服务端前置条件。
2. **代理层级数据很空。** `mgr_agent_reward_member` 只有 56 条；`club_guuid_info` 88.9 万条里仅 14 个挂了 `union_id`。树能显示但层级稀疏，属于数据缺失，不是前端逻辑。
3. **同一俱乐部多代理共码**：邀请码是俱乐部级资源，若某代理名下没有自己发的码，会回退到俱乐部级，仍可能出现与盟主相同的码。
4. **服务器稳定性**：测试服同机跑游戏服 + 后台，21:42 曾整机不可达（ping 丢包、ssh 拒连），节点心跳 20 秒超时。建议后台与游戏服分机。
5. **额度不足状态的前端显示**：`shortage` 文案已加，但状态徽章颜色仍是默认色，未单独配色。
6. **`xiu_mang_count` 字段名未实测**：休芒保护依赖这个字段，取不到就永远是 0（保护不生效）。需要一条含休芒的
   `当前_玩家_消息` 原文确认，或看日志有没有出现 `休芒已 N 次但手上有强牌`。

## 4. 部署与验证状态

| 项目 | 状态 |
|---|---|
| 代码提交 | `72300b1a`（96 文件），**未推送** |
| 测试服后端 | 已部署（含投放树、额度状态、取消配额） |
| 测试服前端 | 已部署 `web/dist`（需强刷 `Cmd+Shift+R`） |
| 正式服 | 未动 |
| 座位/带入实机 | 部分验证（0 号位通过，其余 769） |
| 看牌/分牌/芒果规则 | 未做实战验收 |
| 额度不足状态显示 | 数据已确认写入，页面未回看 |
| 分牌/休芒保护/赢家留房（12-02） | 代码已改，**未实战验收**；策略字段已部署测试服 |

## 5. 排查入口

- 客户端日志：`/tmp/xuanagent-<节点>.log`（简版格式 `账号 时:分:秒: 内容`，含 `C->S:` / `S->C:` 线路日志）。
- 原始报文：`/tmp/xuanagent-game/<账号>-<日期>.log`（逐条 JSON，排查报文级问题用这个）。
- 后台日志：`/www/html/.xuanmanager/logs/xuanmanager.log`（关键：`agent heartbeat assignments`、`deploy club tree`、`assign robots to worker`）。
- 常用 SQL（`P=$(grep '^XUAN_DB_PASSWORD=' runtime.env | cut -d= -f2-)`）：
  - 机器人绑定：`select id,account,worker_id,status,last_error from mgr_automation_robot;`
  - 俱乐部邀请码：`select invite_code,club_guuid,user_guuid,status from kbedm.club_invite_code_info where user_guuid=<agent_id>;`
  - 代理成员：`select agent_id,name,role,upper_id,club_id,union_id from mgr_agent_reward_member;`

## 6. 下一步建议

1. 先用真人客户端在**非 0 号位**坐一次，抓完整收发包，确认 769 到底是「额度」还是「座位状态」。
2. 若确认是额度：把带入金额改成服务端 `buy_in_default`，并把缺额判断交给服务端提示，前端不再猜。
3. 补数据（代理成员 / 俱乐部 union_id），否则投放树意义有限。
4. 给 `shortage` 加独立徽章配色；机器人列表加「额度不足」筛选已在状态枚举里，可直接用。
5. 后台与游戏服分机，避免心跳超时把整批节点带离线。
