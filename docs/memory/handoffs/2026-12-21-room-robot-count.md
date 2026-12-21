# 同桌机器人上限只计机器人账号、不计真人

日期：2026-12-21。触发：用户反馈「现在一个房间最多 4 个机器人」，确认配置默认是 5，但 `seatedRobotsInRoom()` 原实现统计所有占座者（含真人），有真人时机器人只能进 4 个，且函数名叫 seatedRobotsInRoom 实际不识别机器人。

## 改动

### 服务端下发机器人 guuid 清单

| 文件 | 内容 |
|---|---|
| `XuanManager/server/internal/api/automation_agent.go` | 新增 `robotGuuidsForRoomCap(ctx) []string`：`SELECT DISTINCT CAST(t.player_guuid AS CHAR) FROM kbedm.third_marketing_info t JOIN mgr_automation_robot r ON r.account = t.player_wxid`（webcm 下 join kbedm 表，38 个账号 → 38 个 guuid，无缺失）；`agentAssignment` 新增 `RobotGuuids []string json:"robotGuuids,omitempty"`，在 `queryAgentAssignments` 中填充；查询失败只 WARN，返回空切片。 |
| `XuanManager/server/cmd/xuanagent/client.go` | `assignment` 增加 `RobotGuuids []string json:"robotGuuids"`。 |
| `XuanManager/server/cmd/xuanagent/terminal.go` | `terminal` 增加 `robotGuuids string`（逗号分隔）；`ensureTerminal` 收到指派时更新，变化则通过 stdin `config` 热推送 `robotGuuids`；`runRealTerminal` 启动时注入环境变量 `XUAN_ROBOT_GUUIDS=<comma list>`。 |

### Worker 计数

`XuanManager/agent-client/client.js`：
- `cfg.robotGuuids`（env `XUAN_ROBOT_GUUIDS` 默认空；`applyStrategyOverrides` 也接受 `robotGuuids` 字符串数组/逗号串，供 `config` 热更新）。
- `robotGuuidSet()`：解析逗号清单为 Set（按原始串缓存，清单变了才重建）。
- `seatedRobotsInRoom()`：只统计 `state.players` 里 **占座状态（ready/running/sit/sited/play/playing/leave）且 guuid 在机器人清单内** 的其他玩家；真人 guuid 不在清单 → 不计入。`players` 为空时退回 `tableSeats`，同样按 guuid 过滤。**清单为空时退回旧口径（统计全部占座者）并在首次使用时 WARN 一次**（`未收到机器人账号清单（XUAN_ROBOT_GUUIDS）…`），保证老节点/查询失败时不至于停机，但会提示可能把真人算进去。
- 启动日志：`同桌机器人上限 5（只计机器人账号、不计真人；策略中心可改，超出即换房），机器人账号清单 38 个`。
- 满房换房日志：`同桌机器人 5/5 已满（仅计机器人账号），换房（房间 …）`。
- 逻辑验证：自写断言用样例 players（2 个机器人在座 + 2 个真人 + 1 空位）→ 计数 2；tableSeats 兜底同样只数清单内；清单为空 → 旧口径 4。`node --check client.js` 通过；`go test ./...` 通过。

## 已部署（2026-12-21 11:06~11:08）

- `/www/.xuanmanager/bin/xuanmanager`（md5 `efb829e8239645565f46b9555d0672ea`），旧版备份 `xuanmanager.bak-robotcount-20261221`；11:06 xuanmanager 重启，health 200。
- `/www/.xuanmanager/bin/xuanagent`（md5 `d05ce3a8f37629b91c793a20d32078e0`），旧版备份 `xuanagent.bak-robotcount-20261221`。
- `/www/.xuanmanager/agent-client/client.js`（md5 `85893508946230ab384218ca340795c0`），旧版备份 `client.js.bak-robotcount-20261221`。
- srv-02/srv-01/srv-04 三个 xuanagent 重启，34 个 client 在线。
- 实测启动日志：三个节点所有 worker 均打印 `同桌机器人上限 5（只计机器人账号、不计真人…），机器人账号清单 38 个`，无 `未收到机器人账号清单` 警告。
- 线上 DB 核对：`mgr_automation_robot` 38 行；对应 `kbedm.third_marketing_info.player_wxid` 全部匹配到 `player_guuid`，38 个 distinct guuid，缺失 0。
- 重启后约 2 分钟：srv-04 出现 `同桌机器人 6/5 已满（仅计机器人账号），换房（房间 647728）`（多个客户端几乎同时入座时的瞬时竞争，随后按上限换房）。

## 说明

- `maxRobotsPerRoom` 语义现在是「同桌机器人账号上限」，不再被真人占座影响；后台策略中心仍可改 1~20。
- 想彻底避免瞬时超过 5（如看到 6/5），需要服务端原子占位/房间级锁，本轮未做。

## 实时性说明与热更新修复（2026-12-21 11:11）

- 清单不是一次性静态文件：XuanManager 每个 worker 心跳（`agentHeartbeatSeconds = 5`，生产 `xuanagent.json` `heartbeatSeconds=5`）都会重新执行 `robotGuuidsForRoomCap()` 查库，并把最新 `robotGuuids` 随 `assignments` 下发；节点 `ensureTerminal` 发现清单变化即通过 stdin `config` 推给运行中的客户端，客户端更新 `cfg.robotGuuids` 并打日志「策略参数更新：机器人账号清单 N 个」。因此**新增已注册的机器人约 5 秒内所有 worker 都会知道**，不需要重启客户端。
- 修复：`client.js` 的 `applyConfig` 原先在 `input.strategy` 存在时只调 `applyStrategyOverrides(input.strategy)`，而 `xuanagent` 下发的 `robotGuuids` 在 config **顶层**，导致运行中的客户端热更新会被忽略（只有重启才生效）。新增 `applyRobotGuuidsOverride(input)`，在 `input.strategy` 分支之后对顶层 `input.robotGuuids` 单独应用；`applyStrategyOverrides` 内仍调用同一 helper（兼容策略内嵌场景）。`node --check client.js` 通过。
- 已部署新 `client.js`（md5 `5015a68f8225e19cc1e22ab2581307c6`，备份 `client.js.bak-robotcount-hotfix-20261221`），重启 3 个 xuanagent，34 个 client 在线，启动日志显示「机器人账号清单 38 个」。
- 注意：清单来自 `mgr_automation_robot.account = kbedm.third_marketing_info.player_wxid → player_guuid`；新增机器人若账号尚未有 `third_marketing_info` 行（未注册/未激活），在出现 guuid 前不会进入清单；数据库查询失败时该次返回空清单，客户端会退回旧口径并告警（只影响当次心跳，恢复后自动回正）。

## 为什么把策略改成 7 后仍分散（2026-12-21 11:42）

- 线上策略已生效：`mgr_automation_strategy` id=1 v3，`updated_at=2026-12-21 11:12:27`，`maxRobotsPerRoom=7`；11:39 重启后 client 启动日志全部为「同桌机器人上限 7（只计机器人账号、不计真人…）」。
- A1TEST（club 487987）14 台机器人 DB 分布：240298=4、337493=4、519093=2、788355=4、210116=1，确实仍分散。
- 原因：
  1. `maxRobotsPerRoom` 只是**入座前的上限**，不会把已坐在桌上的机器人迁走；只有机器人离房后重新找座时才按新上限判断。
  2. `pickRoom` 原来只按房间状态排序取第一个可用房，**不看房间里已有多少机器人**，所以不会主动往同一桌集中。
  3. 机器人会轮转：`afterSettle` 在原房续入 `stayBuyinTimes`（当时策略值 5）次后 `leaveAfterSettle`，并把该房加入避让 `roomAvoidMs=600000`（10 分钟）；期间它去别的房，房间自然分散。
- 代码改进（已部署 client.js md5 `d072bb27a1c4ce6674a18637b3e04df6`，旧版备份 `client.js.bak-pack-20261221`，3 个 xuanagent 重启 34 台在线）：
  - `parseRoom` 增加 `robotCount`：从 `room.player_list` 的玩家 id 与 `robotGuuidSet()` 比对得出（数组格式无 player_list 时为 -1 未知）。
  - `pickRoom`：过滤掉 `robotCount >= maxRobotsPerRoom` 的房；可用房按 **robotCount 降序** 排序（已有机器人的房优先，同数量再按原状态排序），实现“先把一桌填到上限再开下一桌”的装箱效果。
  - `applyConfig` 热更新日志增加 `同桌机器人上限 N` 变化提示（之前改 maxRobots 不打印）。
  - 选定房间日志：`选定房间 <room>（底皮…，状态…，在座 x/y，机器人 n/7）`。
- 要快速看到 7 个/房：把策略的「原房连续带入次数」从 5 调高（UI 上限 20）、「换房避让（分钟）」从 10 调到 1，可减少轮转；仅改 maxRobots 时，已分散的机器人要等各自续入用完/离房后才会逐步按装箱规则集中。重启客户端不会重新分配（会按 `XUAN_RESUME_ROOM` 回原房）。
