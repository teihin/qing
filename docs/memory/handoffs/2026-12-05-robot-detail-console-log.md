# 2026-12-05 机器人管理详情：运行日志改为 Worker 同款控制台日志

## 目录 / 分支

- `/Volumes/SSD/qing/XuanManager`（`codex/club-ui`，未提交）。
- 正式服 `/www/.xuanmanager`。

## 目标

机器人管理 → 机器人详情 → 「运行日志」原来显示节点上报的结构化事件；用户要求改为和
「Worker 节点 → 选中某个机器人」完全一样的控制台日志（按账号切、3 秒刷新、搜索、复制等）。

## 实现

- 复用 `WorkerAccountConsole`（`AutomationWorkerConsole.tsx`）：
  - 新增 `defaultAccount` / `onlyAccounts` 两个可选参数；
  - 默认选中指定机器人账号，账号列表只保留这一台，不把同节点其它账号列出来。
- `AutomationRobotsPage.tsx` 的机器人详情 `runtime` 页签：
  - 有 `workerId` 时渲染 `WorkerAccountConsole`，传该机器人的 `account/terminalNo/nickname/status`；
  - 没有分配 Worker 时显示「这台机器人还没分配 Worker」。
- 控制台数据仍走现有接口 `GET /api/automation/workers/{workerId}/account-log`，和 Worker 页完全同一份文件/切片。
- Worker 节点页、其它地方的 `RobotLogList`（事件流）保持不变。

## 部署

- 前端 `web/assets/index-DMe2nQBP.js`（备份 `web-backup-robotconsole-1205-0220.tgz`，
  旧目录 `web.prev-robotconsole-1205-0220/`）。
- 浏览器需强刷（Ctrl+Shift+R）。

## 验证

- `npm run build`（含 tsc）通过。
- **待主人实测**：机器人管理打开一台在跑机器人的详情 → 运行日志，应看到与 Worker 节点里选中该账号一致的控制台日志。
