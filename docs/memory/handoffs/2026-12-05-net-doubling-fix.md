# 2026-12-05 后台净分翻倍：0 分结算误用累计 net 当 delta

## 目录 / 分支

- `/Volumes/SSD/qing/XuanManager`（`codex/club-ui`，未提交）。
- 正式服 `/www/.xuanmanager`。

## 现象

机器人运行日志里的「净分」出现天文数字，例如 worker005 `-792068931733592`、worker003 `+129410607118146`，
并且每局结算后约翻一倍；机器人因此长期误判「已超目标/远低目标」。

## 根因

`server/internal/api/automation_agent.go` 的 `applyAgentEventToRobot`：

```go
delta := data.Delta
if delta == 0 {
    delta = data.Net   // ← 错
}
```

客户端每局都上报 `delta`（含真实的 0），后台却把 **0 分结算** 当成「旧客户端没带 delta」，
回退用事件里的 **累计净分 `net`** 当增量累加。于是每个 0 分结算都执行一次
`today_net = today_net + net`，净值指数翻倍。事件表里能看到 `-1599 → -3198 → -6334 …` 的现场。

## 修复

- `GameSettled` 的 `Delta` / `Net` 改为 `*int64`：
  只有**字段不存在**时才退回 `net`；`delta` 存在时按原值累计，0 就是 0。
- 重新构建并部署 `bin/xuanmanager`，sha `606e4893…`，备份 `bin/xuanmanager.bak-netfix-1205-0116`；
  supervisor 已拉起，health 200，两个 agent 已重连。

## 数据回填

- 按事件表里的 `GameSettled.payload.delta` 重新求和各机器人的真实净分：
  - `today_net` / `window_net`：`today_net_date` 之后的 delta 之和（当前 4 台都是 12-05 当天）；
  - `period_net` / `balance`：全部 delta 之和（`period_start` 为空、`balance` 初始 0，
    且只有结算会累加它，所以等于累计净分）。
- 回填结果：worker002 `-264/-330`、worker003 `-119/-287`、worker004 `-81/-152`、worker005 `+464/+769`
  （today/period），`today_rounds` 与实际当天结算条数一致，未改。
- 原值备份：`/www/.xuanmanager/backups/robot-net-fix-1205-0116.json`。

## 验证

- 回填后客户端日志：`净分 -239 / -144 / -79 / 462`（含少量新结算），不再出现天文数字。
- 修复后再发生 0 分结算，`today_net` 只按 0 变化；数据库净值与客户端日志一致。
- 注意：`balance` 字段一直只是「累计结算增量」，不是游戏内真实余额；现与累计净分一致。

## 回滚

- 二进制：`bin/xuanmanager.bak-netfix-1205-0116`。
- 数据：`backups/robot-net-fix-1205-0116.json` 里是回填前的 4 行原值。
