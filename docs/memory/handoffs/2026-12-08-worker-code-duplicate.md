# 后台「启动节点」撞号：列表没有新节点、承载数 20/10 来回跳

日期：2026-12-08 · 状态：**已定位、已修、已部署正式服（8.153.70.197）**；前端按钮实测待登录验证

## 现象（用户 20:25 报）

- 在「Worker 节点」页点「启动节点」后，列表没有多出新节点。
- 列表里现有的 srv-01/srv-02，「承载终端」一会儿 20、一会儿 10。
- 节点日志大量 `SERVER_ERR_ACCOUNT_LOGIN_ANOTHER`（账号在别处登录被踢）。

## 证据

- 正式服同时有三个 `xuanagent`：
  - `./xuanagent -code srv-01 ... -capacity 10`（pid 29066，20:15:12，ppid=1，手工起）
  - `./xuanagent -code srv-02 ... -capacity 10`（pid 28937，20:15:06，ppid=1，手工起）
  - `/www/.xuanmanager/bin/xuanagent -code srv-01 ... -capacity 20`（pid 30086，20:23:31，后台「启动节点」起）
- `xuanmanager.log`：20:23:32 `local worker started code=srv-01 pid=30086`；之后 `agent registered srv-01 capacity=20 / 10 / 20` 交替，`agent ws replaced stale connection` 反复出现。
- 两个 srv-01 共用 `mgr_automation_worker` 同一行（`node_code` 唯一）：注册和心跳都会写 `max_robots`，所以列表容量在 20/10 之间跳；WS 互相顶掉导致终端反复重启、账号互踢。

## 根因

`automation_local_worker.go` 的编号分配只看内存 `localWorkers` map：

- 后台进程重启后 map 为空；
- 前端「启动节点」卡片已不再调用 `GET /api/automation/local-workers`，所以 `recoverLocalWorkers()`（读 /proc）在启动路径上从来没执行；
- 也不查数据库里在线的 `srv-*`。

结果 `nextLocalWorkerCode()` 永远从 srv-01 开始，和手工起的 srv-01 撞号，新节点顶掉旧节点的行，列表自然看不到「新节点」。

## 改动（未提交）

- `XuanManager/server/internal/api/automation_local_worker.go`
  - `handleStartLocalWorkers`：先 `recoverLocalWorkers()`，再算保留编号；
  - 新增 `reservedLocalWorkerCodes(ctx)`：内存活进程 + DB 里 `status IN ('online','draining')` 且租约未过期的 `srv-%`；
  - `nextLocalWorkerCode(reserved)` 跳过保留编号。
- `XuanManager/server/internal/api/automation_agent.go`：注册时若同编号已有实时连接，打 WARN `worker code registered again while another agent connected`（只诊断，不拦截）。
- 新增 `automation_local_worker_test.go`：跳过占用编号、编号用满报错。`go test ./internal/api/ -run TestNextLocalWorkerCode` 通过；`go build ./...` 通过（`go vet` 的 `automation_robots.go:391 unreachable code` 是既有问题，未动）。

## 正式服处置

- 20:27 先 `kill -9` 手工起的 srv-01（pid 29066，无子终端）。用 SIGKILL 而不是 SIGTERM，避免它上报 offline 触发 `releaseRobotsOfWorker` 把 18 台机器人全部释放重排。
- 保留后台起的 srv-01（pid 30086，capacity 20）与手工 srv-02（pid 28937，capacity 10），两节点各跑 10 个终端。
- 20:30 备份 `bin/xuanmanager.bak-20261208-2030`，替换新二进制（12,071,096 B，md5 `31090d65f6439f638ff0fcf1981294a2`），20:31:12 由 supervise.sh 拉起，`/api/health` 200；20:31:15 srv-01/srv-02 WS 重连，容量稳定为 20 / 10。

## 未验证 / 待办

- 浏览器里再点一次「启动节点」应得到 **srv-03**（需登录后台实测）；前端未改。
- srv-01 现在挂 18 台机器人（原 10 台 + 撞号时被分配的 worker027~034 8 台），要回到 10 台需单独释放/重排。
- 前端「每节点承载」允许 1~200，后端 `handleStartLocalWorkers` 仍 clamp 到 100（不一致，本次未改）。
- 手工起节点仍然绕过后台管理（列表只显示、停止走 /proc 反查）；已由启动侧保留编号兜住，但没做「禁止手工起 srv-*」的约束。

## 追加：改承载 20 没反应（srv-02，20:33）

### 现象

后台对 srv-02「改承载」填 20，提示已改，但列表很快又回到 10；再点一次仍然如此。DB `mgr_automation_worker.max_robots` 一直是 10。

### 证据

- `mgr_automation_worker_command` 里两条 `SET_CAPACITY {"capacity":20}`（id 13/14）状态停在 **DELIVERED**，`delivered_at` 有值、`finished_at` 为空，之后过期。
- agent 源码里 `a.commands` 通道只有投递（`realtime.go` 收到 WS `command` → `enqueueCommand`）没有消费：`main.go` 主循环 select 里没有 `<-a.commands` 分支。
- 于是 WS 推送的命令被服务端标记 DELIVERED 后一直不执行、不回执；轮询只领 PENDING，领不到它；janitor 120 秒后重排队时 TTL（承载命令 2 分钟）已到，直接 EXPIRED。
- 心跳每 5 秒用 agent 内存里的 capacity（还是 10）回写 `max_robots`，所以后台改的值看起来「没生效」。

### 修复

- `cmd/xuanagent/main.go` 主循环补 `case item := <-a.commands: a.executeCommand(item)`，推送与轮询统一在主循环串行执行、走同一套回执。
- 已构建并部署 `bin/xuanagent`（备份 `bin/xuanagent.bak-20261208-2038`，md5 `b75b4204be63f6aaac4ab5deb3d9f391`）。
- srv-02 已用新二进制重启（`-capacity 20`，保留 `XUAN_POLICY_MODEL_PATH=.../human_policy_v7.json`），注册回 workerId 55，容量 20。
- 端到端验证：手工插入一条 `SET_CAPACITY 20` 命令，1 秒内被领走并 **COMPLETED**，`bin/xuanagent.json` 的 capacity 写成 20。

### 收尾（用户确认：迁回 10 台 + srv-01 一起重启）

- 重启节点会把它的机器人释放、被空闲节点接走。处理顺序：先把 srv-02 置 `draining`（心跳不会把 draining 改回 online），再把 10 台从 56 迁到 55（走分配同款 SQL：`worker_id/status='idle'/desired_status='running'/schedule_state=''/last_error=''`），然后重启 srv-01，它退出后释放的 10 台因为 srv-02 在排空而留在等待池，重新注册时又被它拿回。
- 结果：srv-01（workerId 56）10 台、srv-02（55）10 台，两台容量都 20，10+10 个 node 进程在跑；worker027~034 8 台仍是 `idle/stopped` 未分配池。
- srv-01 已用新二进制重启（`-capacity 20`，沿用原来「无 policy 模型」的环境）；两台日志都写回 `logs/local-worker-<节点>.log`（srv-02 之前写的是 `agent-srv-02.out`，账号日志页读不到新内容，顺手改回来了）。
- 之后用户再点「改承载」应秒生效且不再回弹；可在 `mgr_automation_worker_command` 看该命令是否 COMPLETED。
- srv-03 被「关闭」后留了一个 defunct 僵尸进程（父进程是 xuanmanager，没有 Wait），无害但会一直挂着。

## 追加 2：节点重启后承载又回 10（20:45）

### 现象

用户在 20:45 左右重启了 srv-01/srv-02，注册回来后两台容量又变成 10。

### 证据

- 20:45:13/14 两台 agent 正常退出，20:45:19/26 重新注册为 `capacity=10`；新进程命令行为 `./xuanagent ... -capacity 10`、ppid=1，输出重定向回 `logs/agent-srv-0X.out`（和 20:15 同一套手工启动命令）。
- 20:42:06 点过一次「改承载」，`bin/xuanagent.json` 的 capacity 被写成 21 —— 说明命令消费的修复已生效；但启动参数 `-capacity 10` 优先级高于配置文件。
- 注册的 `ON DUPLICATE KEY UPDATE` 和心跳都会用 agent 上报的 capacity 覆盖 `max_robots`，所以重启后 20 被写回 10。

### 修复

- 承载数改为后台权威：注册的 ON DUPLICATE 不再更新 `max_robots`（首次注册仍按上报值写入），心跳不再写 `max_robots`；只有「改承载」和新节点首次注册能改。
- 已部署 `bin/xuanmanager`（备份 `bin/xuanmanager.bak-20261208-2049`），20:49:45 由守护拉起，health 200；两台 agent 20:49:49 重连。
- 验证：把 55/56 的 `max_robots` 置 20，观察 25 秒心跳（agent 仍上报 10）保持 20；用 srv-03 模拟注册 `capacity=10`，库里仍是 20（测完置回 offline）。
- `bin/xuanagent.json` 的 capacity 从 21 对齐成 20。

### 备注

- 以后用 `-capacity 10` 重启节点不会再把后台的 20 改小；要改承载请在后台点「改承载」。
- 这次手工重启把输出又写回了 `agent-srv-0X.out`，账号日志页读的是 `local-worker-<节点>.log`，两台账号日志会停在旧文件；用后台「启动节点」起，或把重定向改回后者。
- manager 20:49 重启，后台登录会话需要重新登录。
