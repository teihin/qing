# 节点「账号日志」：按账号看控制台原文

日期：2026-12-04 · 状态：**已改、已构建、已部署正式服（23:46）**

## 需求

后台要能看「每个 worker 上每个账号」的日志，内容与 ssh 上去 tail 控制台一致，
但不要整节点的混流，要按账号切开。

## 数据在哪

- xuanagent 把每个真实客户端的 stdout 按 `账号 HH:MM:SS: 内容` 打到自己的控制台：
  - 本机一键启动的节点：`<部署根>/logs/local-worker-<node>.log`（后台 spawnLocalWorker 重定向）
  - 手工启动的节点：`/tmp/xuanagent-<node>.log`
- 另有 `/tmp/xuanagent-game/<account>-<日期>.log` 是客户端原始 JSON 协议流（未接，噪音大）。
- 正式服实测：srv-01 = worker003/worker005，srv-02 = worker002/worker004，每账号千余行，格式稳定。

## 实现

后端 `internal/api/automation_worker_logs.go`：

- `GET /api/automation/workers/{id}/log-accounts`：定位日志文件，读末尾 4MB，按正则切行，
  返回该节点机器人 + 日志里出现过的账号，各自行数、最后时间、最后一行（120 字预览）。
- `GET /api/automation/workers/{id}/account-log?account=&lines=&grep=`：返回该账号最近 N 行原文（默认 300，上限 3000），
  `grep` 大小写不敏感包含过滤；带 `truncated/total/path/updatedAt`。
- 账号归属两种行都认：客户端行 `账号 时:分:秒: 内容`，以及 agent 自己的 slog（`terminal="Tworker003(robot=2)"` / `account=worker003`）——
  进房、掉线、登录失败这些恰恰不在客户端行里，漏了就没法排查。
- 路径由 node_code 拼，`workerCodePattern` 限定 `[A-Za-z0-9_.-]` 防穿越；只读、不改文件。
- 权限沿用 `automation.worker.view`。

前端 `AutomationWorkerConsole.tsx` + 节点详情新增「账号日志」标签：

- 左列账号（按终端号排，历史账号标注「仅历史日志」），右侧深色终端面板；
- 日志 3 秒自动刷新（可暂停，账号列表 10 秒一轮）、行数 200/500/1000/2000、关键字过滤（400ms 防抖）、复制全文；
- 贴底时自动跟随最新，往上翻不打断。

## 验证

- `go test ./internal/api -run TestWorkerLog` 通过（客户端行、slog 两种归属、截断半行丢弃、路径字符白名单）。
- 线上数据核对：正则对 srv-01/srv-02 两个文件的账号前缀全部命中（1347+1201 / 1116+1207 行）。
- 部署后 health 200；新路由未登录 401（存在）；bundle 含「账号日志」与新 CSS，二进制含 `log-accounts`。
- 未做：登录态浏览器实际点开（需运营自己看一眼首屏）。

## 限制 / 后续

- 只读本机文件：节点不在后台服务器上运行时读不到（远端 Windows worker 要走 agent 命令通道）。
- 暂只给节点维度；如果要从机器人行直接跳该账号的控制台，可在「机器人日志」头加一个入口。
- 每次请求重读 4MB 窗口，2 个节点 3 秒一轮没问题；节点日志上百 MB 后可按 offset 增量。
