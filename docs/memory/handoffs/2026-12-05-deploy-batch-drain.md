# 2026-12-05 投放管理：批量测回（打完当前局退出 → 撤回机器人池）

## 目录 / 分支

- `/Volumes/SSD/qing/XuanManager`（`codex/club-ui`，未提交）。
- 正式服 `/www/.xuanmanager`。

## 目标（用户确认的语义）

- 投放管理 → 俱乐部详情 → 已投放机器人，支持勾选多台「批量测回」。
- 点击后：在房间里的机器人**打完当前局再退出**，随后**从俱乐部撤回、释放 Worker、回到机器人池**，等待下次投放。
- **游戏内俱乐部和积分不动**（后台只清自己的投放关系，不调用游戏服离会）。

## 实现

- 迁移 `078_robot_release_pending.sql`：`mgr_automation_robot` 新增 `release_pending`。
- 后端（`automation_robots.go` / `automation_agent.go`）：
  - `release` 动作：不在房间 → 立即清 `club_id/join_status/worker_id`；在房间 → 置 `release_pending=1`、
    `desired_status='draining'`，并给节点下发 `DRAIN_TERMINAL`（客户端打完本局再退出）。
  - 节点/客户端退出或离房（`TerminalStopped` / `LogoutSucceeded` / `RoomLeft` / `RoomClosed`）时，
    `completePendingRobotRelease` 清掉投放关系与 Worker 占用，写一条节点事件「测回：… 撤回机器人池」。
  - 巡检 `sweepPendingRobotReleases` 兜底：已不在房且已停止但 `release_pending` 未清时补一次撤回。
  - 批量仍走 `POST /api/automation/robots/batch`，`action=release`。
- 前端 `AutomationDeployPage.tsx`：
  - 「已投放机器人」表加勾选列 + 表头全选 + 「批量测回（N）」按钮；
  - 确认弹窗说明「打完当前局退出、从俱乐部撤回机器人池、游戏内俱乐部和积分不变」；
  - 单台「撤回」弹窗同步改为该口径（不再要求先召回）；结果弹窗显示成功/失败。

## 部署

- 后端 `bin/xuanmanager` sha `b69c1bec…`（备份 `bin/xuanmanager.bak-recall-1205-0145`），
  supervisor 已拉起，health 200，迁移已执行（`release_pending tinyint NOT NULL DEFAULT 0`）。
- 前端 `web/assets/index-B40y55Wv.js`（备份 `web-backup-recall-1205-0145.tgz`，
  旧目录 `web.prev-recall-1205-0145/`），已命中「撤回并回到机器人池」文案。
- 浏览器需强刷（Ctrl+Shift+R）。

## 验证

- `go build` 与 `npm run build`（含 tsc）通过；线上 health 200；新列已存在。
- **待主人实测**：投放管理 → 俱乐部详情勾选几台 → 批量测回：
  - 在房机器人先打完当前局再退出；
  - 之后 `join_status=unassigned`、`worker_id=NULL`、`club_id=''`，出现在机器人池等待下次投放；
  - 游戏内俱乐部与积分不变。
