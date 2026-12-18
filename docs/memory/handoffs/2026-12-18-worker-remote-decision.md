# Worker 外部决策服务接入（locator.v1，可一键切回本地）

日期：2026-12-18。依据：`服务器文档整理/传销扯旋客户端出牌决策器-客户端接口文档.md`（2026-12-18 11:43 最新版）。

## 最新版文档的关键变化

- **不再要求客户端令牌**：服务只监听 `127.0.0.1:18092`，请求头只需 `Content-Type: application/json`；去掉旧版的 `Authorization: Bearer` 与 401 行。
- `/v1/decide` 只接受 `locator.v1`；旧 `state.v1` 完整局面请求已删除（服务返回 400）。
- 其余 locator/response/映射/计时/兜底约定不变。

## 目标

- 默认调用外部出牌决策服务：`POST http://127.0.0.1:18092/v1/decide`（`locator.v1`），不再上传手牌/role/余额/芒果/候选。
- 保留原 `strategy.decide + policy.decide + safeDecide` 本地流程，可在策略中心一键切回。
- 策略配置新增 `decisionMode`: `remote`（默认）/ `local`。

## 改动文件

| 文件 | 内容 |
|---|---|
| `XuanManager/agent-client/remote_decision.js`（新增） | locator.v1 请求构造、无令牌 HTTP POST（500ms 超时）、decision.v1 响应 schema/回显/policy_version/room_id/round_id/player_id/state/action/amount/showlist 校验 |
| `XuanManager/agent-client/client.js` | `cfg.decisionMode`（env `XUAN_DECISION_MODE`，默认 remote）；`applyStrategyOverrides/applyConfig` 支持 `decisionMode` 热更新（切后取消旧远程等待，当前窗口按新模式重排）；`scheduleRemoteDecision/localFallbackDecision/remoteDecisionToLocal`；`submitAction(..., skipAdjust)` 远程动作直通；新增 `roll -> reqRaise -6`；保留全部原本地分支 |
| `XuanManager/server/internal/api/automation_ops.go` | `automationStrategyConfig.DecisionMode string json:"decisionMode"`；只允许 `""/local/remote`，保存时归一化 |
| `XuanManager/server/internal/api/automation_robot_club_gold.go` | 机器人级策略覆盖白名单支持 `decisionMode`（仅 local/remote） |
| `XuanManager/server/internal/api/automation_strategy_test.go` | 新增 decisionMode 校验与 override 测试 |
| `XuanManager/web/src/pages/automation/shared.tsx` | 策略类型 `decisionMode?: "local" \| "remote"` |
| `XuanManager/web/src/pages/automation/StrategyConfigForm.tsx` | 默认值 `decisionMode: "remote"`；新增「出牌决策方式」下拉（远程/本地） |
| `XuanManager/web/src/pages/automation/AutomationStrategiesPage.tsx` | 策略卡片摘要显示出牌决策 |
| `XuanManager/agent-client/remote_decision.test.js`（新增） | mock HTTP 自测：无 Authorization 头、只带 locator、校验失败码、409 stale、超时 |

## 远程流程

1. 收到自己的可决策状态（扯牌/看牌/常规下注）后，只发 locator：`{schema_version:"locator.v1", request_id, bot_id, room_id, player_id, expected_state, expected_round_id, 可选 policy_version_expected}`。不读/不发本地 role、金额候选、芒果等。
2. 响应校验：schema=decision.v1、request_id 回显、policy_version（配置了 expected 时必须相等）、room/round/player/state 与当前一致、turn_id/snapshot_version 非空、action∈fold/rest/call/knock/roll/raise/show、raise 有正数 amount、show 有 4 张合法 showlist。
3. 映射：`fold→reqPass`；`rest→reqRaise -5`；`call→reqRaise -1`；`knock→reqRaise -3`；`roll→reqRaise -6`；`raise→reqRaise amount`（远程金额来自服务端快照，不再做本地小额房×10）；`show→reqShow showlist`。
4. 计时：`elapsed=monotonic_ms-状态收到单调时钟`；`reserve=max(800,2*p99_rtt)+100`；`available=decideTimeoutMs-elapsed-reserve`；`wait=min(max(0,target_delay_ms-elapsed),max(0,available))`；等待中状态/回合/玩家变化即取消（`cancelAction()` 同时取消 `remotePending`）；发送前再校验上下文与剩余时间。
5. 失败：`snapshot_stale/not_your_turn/context_mismatch` → 丢弃结果、等待新状态、不补发；其它失败（超时/网络/非 200/非法响应/版本不符/倒计时不足）→ 立即走现有本地 `safeDecide` 兜底（文档要求兜底等待为 0）。
6. 去重：保留 `state.actedTurnKey`；额外记 `turn_id|snapshot_version`。同一窗口重复推送不重复请求。
7. 切回本地：`decisionMode=local` 时，下注/扯牌/看牌全部走原代码路径（原 `humanTurnDelay`、`safeDecide`、`adjustAction` 等）；`applyConfig` 热更新后立即生效并重排当前窗口。

## 配置

- 策略 JSON：`decisionMode`（`remote` 默认，`local` 切回本地）。
- 环境变量（可选）：`XUAN_DECISION_URL`（默认 `http://127.0.0.1:18092`）、`XUAN_DECISION_TIMEOUT_MS`（默认 500）、`XUAN_DECISION_POLICY_VERSION`（可选；设置后带 expected 并强校验）、`XUAN_BOT_ID`（默认 `bot-<robotId>`）、`XUAN_DECISION_MODE`（默认 remote；策略字段优先）。
- 旧策略配置没有 `decisionMode` 字段 → worker 用默认 `remote`；不想切换的可在策略中心改成 `local`。

## 已部署（2026-12-18 11:45~11:46）

- 生产 `/www/.xuanmanager/agent-client/`：已替换 `client.js`（md5 `92bc66d6…`）、新增 `remote_decision.js`（md5 `30c5bdcc…`），旧 client 备份 `client.js.bak-dec18-pre-remote`；旧 `policy.js/strategy.js` 未动。
- 生产 `/www/.xuanmanager/bin/xuanmanager`：已替换（md5 `1789048d…`），备份 `xuanmanager.bak-decisionmode-20261218`；11:45:09 重启，health=200。
- 生产 `/www/.xuanmanager/web`：已替换新前端 dist，备份 `web.bak-decisionmode-20261218`。
- srv-02/srv-01/srv-04 三个 xuanagent 已重启，30 个 client 在线。
- 已做只读探测：`/healthz` ok `candidate_linear_v3`；无 Authorization 的 `/v1/decide` 探测返回 404 `room_not_found`（服务已按新版不要求令牌）。

## 当前线上实际状态（重要）

- Worker 已按默认 remote 发起 locator.v1 请求，日志出现「远程决策请求 …」「远程决策失败(snapshot_unavailable/503)」。
- **决策服务返回 503 snapshot_unavailable**：日志显示 `game snapshot request failed: <urlopen error [Errno 111] Connection refused>` —— 游戏服 `127.0.0.1:8890` 没在监听（或只读快照 `异步_决策_玩家快照` 未就绪），所以当前**所有远程决策均落入本地兜底**（`远程决策兜底(snapshot_unavailable/503)，改用本地决策：…`）。
- 待游戏服只读快照/Hall 命令服务上线后，远程决策应自动恢复；上线前机器人行为由本地兜底维持（按文档兜底延迟为 0，节奏可能比原本地模式快）。

## 本地验证

```
node --check client.js / remote_decision.js     通过
node remote_decision.test.js                    OK
(cd XuanManager/server && go test ./...)        全部通过
(cd XuanManager/web && npm run build)           通过（lint 有既有错误，与本次无关）
```
