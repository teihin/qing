# 2026-12-07 机器人反招 / 跟注纪律（客服反馈）

## 目录 / 分支

- 仓库：`/Volumes/SSD/qing`
- 分支：`codex/club-ui`
- 状态：**2026-12-07 20:20 已部署正式服并重启；代码未提交**。

## 目标

客服实测反馈三条：

1. 发招金额总是 320/640/1280 固定档；
2. 拿大牌不反招，该主动反招时不反应；
3. 带主牌（2/8/Q）不管对方下多少都跟，跟注逻辑不对。

用户确认：主牌 = 2/8/Q；啵啵 = 自己当前剩余可下注的钱（`money`，不是已下注）；敲 = 全下；争输局也允许按真人打法反招。

## 改动

- `XuanManager/agent-client/policy.js`
  - 新增 `handClass`：`tier`（天杠以上默认 >=11）、`hasMain`（2/8/Q）、`strong`、`mainOnly`（只有主牌、没有对子/保护）。
  - 新增 `dynamicRaiseTargets`：按底皮取整，围绕底池/对手注生成动态“大”档位，不再只取 `betUnits` 三档；clamp 到 `beiShuMax`/余额。
  - 新增 `refineDecision`：
    - 天杠以上面对下注不弃；小注高概率反招，大注也保留反招；
    - 短码（余额 <= 1.5×底皮）+ 主牌 + 激进人设，才小概率“见主就敲”；
    - 深码只有主牌、没成牌：贵注不再无脑跟；便宜跟放行；
    - 弱牌贵注仍拦，便宜跟放行；
    - 不按 `intent` 关闭反招，争输局也按真人打法。
  - 新增 `config`：`counterRaise/counterSmallUnits/counterMinTier/mainShoveChance/callGate/callGateUnits/callGateStackRatio/aggression`。
  - 日志增加底皮、跟注、余额、短/深码、牌力、主牌、激进值、规则标签。
- `XuanManager/agent-client/client.js`
  - `state.potTotal`、`state.beiShuMax`；`all_bei_shu` 优先作为底池（原客户端同口径），`bei_shu_max` 入库。
  - `strategyContext` 传入 `potTotal/beiShuMax`。
  - 启动时按账号 hash 生成 `aggression`（0.35~0.89），避免 18 台同一激进档。
  - 换房/丢座/新局清理 `potTotal/beiShuMax/betUnits`。
- `XuanManager/agent-client/policy.env`
  - 新增 `XUAN_POLICY_COUNTER_*`、`XUAN_POLICY_CALL_GATE_*`、`XUAN_POLICY_MAIN_SHOVE_CHANCE`、`XUAN_POLICY_AGGRESSION=auto`。

## 本地验证（只读模拟，未连正式服）

`node --check policy.js/client.js` 通过；`git diff --check` 通过。

用 v6 模型构造局面（底皮 320、余额 1000/400、争输 intent）：

| 局面 | 结果 |
|---|---|
| 天杠 vs 320 | 约 62% 反招（大 960 等），38% 跟 |
| 天杠 vs 640 | 约 40% 反招，60% 跟；不弃 |
| Q+3 vs 320 | 85% 跟，15% 小反招 |
| Q+3 vs 1600 | 100% 休/弃，不再无脑跟 |
| 短码 Q+3 vs 320，qiao-only 角色 | 约 16% 敲，其余休/弃 |
| 无主弱牌 vs 320 | 便宜跟放行；贵注仍休/弃 |

3,000 次随机上下文 fuzz 无异常；`intent=lose` 时反招逻辑不关闭。

## 部署（2026-12-07 20:01–20:20）

- 正式服 `/www/.xuanmanager/agent-client` 已替换 `client.js`、`policy.js`、`policy.env`；本地/远端 sha256 一致：
  - `client.js` `23f3e731…`
  - `policy.js` `85eddcc0…`
  - `policy.env` `8555ced1…`
- 备份：`client.js.bak-counter-202612072005`、`policy.js.bak-counter-202612072005`、`policy.env.bak-counter-202612072005`；后续 `policy.js.bak-counter-202612072008/2012/2015`、`*.bak-gamble-202612072020`。
- srv-01/srv-02 已重启，当前各 8/10 台客户端，共 18 台；两节点 `agent 已就绪`、后台 health 200；20:20:09 两个节点均重新加载模型。
- 上线后现场发现 `bei_shu_max` 是“本次加注上限/增量”而不是全桌总额（桌 40、上限 20），旧解释会把动态候选清空；已改为 `tableBet + bei_shu_max` 并重新部署重启。
- 现场日志已出现 `天杠以上反招/跟`、`主牌贵注不跟`、`弱牌不下注`、动态 `大4/大24/大60` 等；20:12 又加了“深码 9/10 点只有敲时不要直接全下”，只有短码或天杠以上才允许强牌敲。
- 重启后动态候选为空已消失（仅日志第二行的旧 `candidates` 展示仍可能显示“候选 无”，不影响实际动作）。

## 2026-12-07 20:20 客服截图复盘：8/9 对强势对手

- 截图：`安稳日子` 8点/9点，`天哥来了` 地杠/天九王，`清欢` 弃；行动 120 → 240 → 960 → 1920，`安稳日子` 一路跟/加到 1920，输 1920。
- 客服口径：`天哥来了` 是强势对手，一直发招、买得大；8/9 这种牌 80% 要丢；只有激进性格可以小概率“扯/跟一手”，保守和老树子不得去；初始发招 45、9 点就不得去。
- 根因：`protect_big`（两门都 ≥8）把 8/9 误判成强牌，`strong` 分支一路 `跟`，导致 960/1920 继续跟。
- 修复：
  - `handClass` 拆出 `premium`（天杠以上）、`strong`（对子/天杠）、`medium`（8/9、9/10、protect_big）；`medium` 不再按强牌保护，贵注默认弃。
  - 只有 `aggression >= 0.7` 且 `call >= 3×底皮`、`call <= 35% 余额` 时，才 20% 概率“激进中牌跟一手”；不反招、不全下。
  - 初始 45（2.25×底皮）不满足 3×底皮门槛，9 点直接弃；960/1920 超过余额 35%，也直接弃。
- 本地回放：45 100% 弃；120 约 82% 弃/18% 激进跟；240 约 88% 弃；960/1920 100% 弃；保守人设 100% 弃。
- 已部署 20:20；18 台在线，等待客服复测。

## 未完成 / 待验证

- 已部署正式服；需要观察 1–2 天真实日志。
- “大”是否允许按底皮发任意金额（原客户端滑块支持，需抓一条 `金额模型…选择 大M` / `reqRaise N` 确认）。
- 小额房 0.1/0.3、0.2/0.5 的 `×10` 仍保留，需确认不会把动态金额放大 10 倍。
- `人设` 目前全员 `persona=1`；激进程度按账号 hash 散开，但还没有按机器人配置分人设。
- 后端策略中心尚未加这些字段；当前只能改 `policy.env`（按 Worker 全局）。
- 未做线上动作分布/反招率/跟注率对比；需要 replay 或日志聚合。

## 下一步

1. 部署前先抓一条真实 `当前_玩家_消息` 核对 `all_bei_shu/bei_shu_unit/bei_shu_max` 口径。
2. 灰度 1 张桌/2–3 台，观察 `天杠以上反招`、`主牌贵注不跟`、`短码主牌敲` 日志比例。
3. 若“大”自定义金额被服务端拒，回退到 `betUnits` 三档并保留 `beiShuMax` clamp。
4. 再考虑后端策略字段和按机器人 persona 分配。
