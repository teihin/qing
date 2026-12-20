# 远程决策回退纪律修复（CASE-062：409/超时区分 + 本地保命兜底 + 审计四元组）

日期：2026-12-20。依据：`服务器文档整理/传销扯旋客户端出牌决策器-客户端接口文档.md` 12-20 最新版 §5.5、§4.2、§5.2。

## 改动（`XuanManager/agent-client/`）

### `client.js`

1. **409 `not_your_turn` 单独处理**：只表示尚未到行动时点（如 `搓牌_决策_旁家_决策_看牌_状态`，role=等待）。
   - 不发游戏命令、不启动本地兜底计时、不调用本地策略；
   - 记 `state.remoteNoActionKey = turnKey` 等下一真实可行动状态（如 `旁家_决策_看牌_状态`）后再发一次请求；
   - `snapshot_stale`/`context_mismatch` 同样丢弃结果等待新状态，不补发。
2. **同一状态最多一个在途请求**：`remotePending.turnKey === turnKey` 时不再发；同一 turn 已有 `actedTurnKey` 也不重复提交。
3. **成功响应校验**：
   - `status=200`、`schema_version=decision.v1`、`request_id` 回显、`policy_version`（配置了 expected 时必须一致）、`room_id/round_id/player_id/state`、`turn_id/snapshot_version` 非空（沿用 `remote_decision.js` 校验）；
   - **Show 态**（扯牌/分牌/`看牌` 4 张分支）额外要求 `action === 'show'` 且 `showlist` 是 4 张合法牌；否则按非法响应走保命兜底；
   - Show 正常路径 `submitAction(..., skipAdjust=true)` **原样提交响应的 showlist**，不本地重排/重算/换 `model_top_candidate`。
4. **超时预算按时钟裁剪**：`timeout_ms = max(50, min(cfg.decisionTimeoutMs, windowMs - (startedMono-receivedMono) - reserveStart))`，默认上限 500ms；`windowMs = tuning.decideTimeoutMs`（默认 6000），`reserve=max(800, 2*p99_rtt)+100`。若请求前/发送前已无剩余时间 → `countdown_low` 本地保命兜底。`p99_rtt` 只采真正拿到 HTTP 响应的样本，不让超时污染。
5. **不再走本地模型 raw**：远程失败/超时/非法响应/倒计时不足时改为 `emergencyFallbackDecision`：
   - **非 Show**：严格按 `丢 → 休 → 跟 → 敲 → 最小合法大`（按本地已确认的 role 字符；无合法 role/金额候选 → 不猜动作，只请求状态同步）；
   - **Show**：只从自己 4 张牌的 3 种合法分组里选「保命优先」——两门较小值最大、再比大门（`strategy.pairFen`），不调用本地模型/不按高牌面 raw 排序；
   - 每次保命兜底都写审计：`submitted_matches_service_final=false`、`fallback_used=true`、`fallback_reason=<原因>`。
6. **9.5 秒 watchdog 兜底也统一到保命兜底**（远程模式），不再直接 `safeDecide` raw；会取消在途请求、写审计 `fallback_reason:"watchdog_9_5s"`。本地模式（`decisionMode=local`）的 watchdog/旧流程保持原样。
7. **locator 缺字段**（room/player/round/state 不全）：不猜动作、不发命令，记审计 `fallback_reason:"locator_missing"` 并请求状态同步，等下一次状态。
8. **审计日志**：每次远程决策输出一行 `远程决策审计 {json}`（`log('info', ...)`，不经 3 秒去重）。字段包含：
   `request_id / state_hash / policy_version / turn_id / snapshot_version / state_started_monotonic / service_request_started / response_received / service_latency_ms / final_candidate / action_source / submitted_at / submitted_showlist / submitted_matches_service_final / fallback_used / fallback_reason`
   以及 `state / timeout_ms / service_action / service_amount / service_showlist / submitted_action / submitted_amount`。
   - 正常服务 final 成功提交：`submitted_at` 为提交时单调时钟，`submitted_showlist` 为实际提交的 4 张牌（Show），`submitted_matches_service_final=true`（Show 时逐项比较提交 showlist 与服务 showlist；其余动作只要来自服务 final 即 true）。
   - `not_your_turn`/stale 丢弃：`fallback_used=false`、`submitted_*=null`、`submitted_matches_service_final=false`。
   - 本地保命兜底：`fallback_used=true`、`fallback_reason` 有值、`final_candidate` 保留服务值（若有）或 null、`submitted_matches_service_final=false`。
9. **迟到服务响应（CASE-062）**：`remote_decision.js` 在 HTTP 超时后不再立刻断开底层连接，而是给一小段迟到窗口（`max(1000, min(4000, timeoutMs*3))`）；若 200 响应在超时后才到，仅回调 `onLateResponse` 记录 `late_service_response:true` 的审计（含服务 `final_candidate/service_showlist`），**绝不再提交游戏命令**；已有兜底提交的审计保持 `fallback_used=true`、`submitted_matches_service_final=false`，不会被改成服务 final。正常超时直接先走保命兜底，不等待迟到窗口。

### `remote_decision.js`

- `decideRemote` 增加 `onLateResponse(result, meta)` 可选回调；超时后保留短迟到窗口用于审计。校验/请求契约不变（无令牌、只发 locator、默认 timeout 参数由调用方传）。
- `remote_decision.test.js` 增加迟到响应测试（timeout 200ms，450ms 后到 200 show 响应：主结果为 timeout，onLateResponse 收到 ok 的 show，不产生第二次动作）。

## 本地验证

```
node --check XuanManager/agent-client/client.js / remote_decision.js   通过
node XuanManager/agent-client/remote_decision.test.js                  通过（含 late response）
```

## 已部署（2026-12-20 16:11~16:12）

- `/www/.xuanmanager/agent-client/client.js`（md5 `f7396c5195e5316a952ebe9b1609068e`），旧版备份 `client.js.bak-fallback-20261220`；
- `/www/.xuanmanager/agent-client/remote_decision.js`（md5 `b673006b723a09a0a53399761496dfe7`），旧版备份 `remote_decision.js.bak-fallback-20261220`；
- srv-02/srv-01/srv-04 三个 xuanagent 重启，**34 个 client** 在线。
- 重启后 35 秒实测：出牌 128（srv-01 40 / srv-02 40 / srv-04 48），远程成功 128，审计行 134（多出 8 条 `not_your_turn` 丢弃审计），本地保命兜底 0，远程失败 0，迟到 0。日志样例：
  - `远程决策审计 {..., "final_candidate":"raise:160","action_source":"raw_top","submitted_at":...,"submitted_showlist":null,"submitted_matches_service_final":true,"fallback_used":false,"fallback_reason":null,...}`
  - Show 审计：`final_candidate":"show:1-9,3-7|0-12,2-12"`，`submitted_showlist:[[1,9],[3,7],[0,12],[2,12]]`，`submitted_matches_service_final:true`
  - `not_your_turn` 审计：`fallback_used:false, fallback_reason:"not_your_turn", submitted_*:null, submitted_matches_service_final:false`，日志 `远程决策 not_your_turn（尚未到行动点），不发命令，等待下一真实可行动状态`。

## 待观察

- 长时间运行后的 `timeout`/`本地保命兜底`/`迟到` 计数与告警；若 timeout 频繁按文档应告警而非提高阈值掩盖。
- Show 紧急本地分组实际牌局效果（保命优先 = max min(pairFen), tie max(pairFen)）。
