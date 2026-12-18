# qing 当前状态

## 2026-12-18 分工约定

- 助手只改代码/配置/脚本/文档并做只读检查与单测；Creator 构建、xcodebuild、热更、服务端部署由用户执行。

## 2026-12-18 大厅重设计 V10 落地

- 发现页、房间卡片、底部导航已按确认效果图重写进 `panelMain.prefab` 并覆盖/新增 `assets/V10/02-大厅/` 切图（脚本未改），见[交接](handoffs/2026-12-18-lobby-redesign-v10.md)。仅静态校验，待 Creator 导入与真机验证。

## 2026-12-18 安全卫士 V10

- 安全卫士已入 Prefab/Scene/脚本并部署后端与公开接口，见[交接](handoffs/2026-12-18-security-guard-v10.md)。

## 2026-12-18 NG 标识统一
- 界面 NG 标识统一为应用图标风格，见[交接](handoffs/2026-12-18-ng-brand-unified.md)。
- 12-19 牌匾复用更新/设置/密码/排行榜/注册重置；修 panelMain Toggle target 与房间点击空引用报错，待 Creator 验证，见[NG标识](handoffs/2026-12-18-ng-brand-unified.md)。

更新时间：2026-12-18

规则见 `AGENTS.md`；版本/UI 见[决策](DECISIONS.md)、[专题](topics/v7-ui.md)。未验证汇总见[剩余问题清单](handoffs/2026-10-28-open-issues-backlog.md)。

## 2026-12-17 热更新签名

- 签名+MD5校验，失败回退内置。见[交接](handoffs/2026-12-17-hot-update-signing.md)。

- 12-16 V10：[聊天](handoffs/2026-12-16-chat-v10-design.md)、[牌局菜单](handoffs/2026-12-16-menu-v10.md)、[牌型提示](handoffs/2026-12-16-handrank-v10.md)、[牌局设置](handoffs/2026-12-16-game-table-settings-v10.md)、[桌面元素](handoffs/2026-12-16-table-elements-v10.md)、[实时战绩](handoffs/2026-12-16-realtime-record-v10.md)已实施。

## 2026-12-15 俱乐部「我的」V10 换皮

- 弹窗/红利/上下分/钻石池/记录/兑换/战绩/设置已 V10 落地，仅静态校验。见[我的](handoffs/2026-12-15-club-myhongli-v10.md)、[设置](handoffs/2026-12-16-settings-v10.md)、[密码](handoffs/2026-12-16-pwd-v10.md)、[排行](handoffs/2026-12-16-rank-v10.md)。

## 2026-12-15 安装图标换 NGPoker 品牌图标
- 已铺进 `build-templates`/`build/jsb-link`，见[交接](handoffs/2026-12-15-club-myhongli-v10.md)。

## 2026-12-15 大厅房间列表人员显示

- 服务端 13 位数组 `[12]` 占座玩家落入卡片 8 槽，显示真实头像+昵称，删除假头像；仅脚本改动，未联调。见[交接](handoffs/2026-12-15-hall-room-players.md)。

## 2026-12-13 注册安全通道（正式服已部署）

- 注册走 WS 安全通道，正式服 HTTP 已 410；邀请码可选、设备 2/小时；安卓 L2 已落；原生注册与 v2 证明起步，待桥接/真机。
- 见[交接](handoffs/2026-12-13-registration-secure-channel.md)。

## 12-08 节点撞号 / 改承载无效

- 编号只查内存/agent 不消费 WS/注册覆盖 max_robots；已修上正式服。见[交接](handoffs/2026-12-08-worker-code-duplicate.md)。

## 12-07 机器人 v6

- srv-01/02 已重启，18台加载 v6；详见[交接](handoffs/2026-12-06-robot-human-policy-review.md)。

## 2026-12-05 机器人拟人决策器 v1

- 393,680 条动作训练 LightGBM，冷启动 Top-1 87.51%；已上正式服 9 台，policy.env=off 回退。见[交接](handoffs/2026-12-05-robot-human-policy-training.md)。

## 2026-12-05 机器人详情日志

- 详情「运行日志」改为 Worker 同款控制台日志；见[`交接`](handoffs/2026-12-05-robot-detail-console-log.md)。

## 2026-12-05 投放弹窗联盟树提速

- 盟主查询逐行做邀请码子查询，实测 8.5 秒，前端超时把错误吞成「没有盟主」。
  改为一次性读 153 条 used 邀请码在内存匹配（2.9ms），联盟树逐个渐进加载，失败显示重试；树里只显示邀请码、不显示 ID；
  联盟没有盟主记录时回退列出其下俱乐部。已上正式服。见[`交接`](handoffs/2026-12-05-deploy-tree-speed.md)。

## 2026-12-05 投放管理批量测回

- 投放详情支持多台批量测回：打完退局、撤回、释放 Worker；后端 `release_pending`(078) 已上正式服。见[交接](handoffs/2026-12-05-deploy-batch-drain.md)。

## 2026-12-05 同桌机器人每局只允许一个人争赢

- 争赢 `click=1` 抢名额，`runtime/pair` 锁结算后删；争输 `click=8` 申请最差。已上正式服。见[交接](handoffs/2026-12-05-pair-win-slot.md)。
- 「全桌牌」加最近 10 局输赢 + 意图（`rounds`）；修后台净分翻倍并回填 4 台。见[交接](handoffs/2026-12-05-account-cards-panel.md)、[交接](handoffs/2026-12-05-net-doubling-fix.md)。

## 2026-11-27 投放树（懒加载 + 按成员取码）

逐级查、展开只列下级代理、按「成员自己+自己俱乐部」取码。见[`归档`](archive/2026-11-27/current-deploy-tree.md)。

## 2026-12-04 账号日志 / 投放树补漏

- 节点详情新增「账号日志」：按账号切控制台原文（`logs/local-worker-<节点>.log`），3 秒刷新、搜索高亮+跳转；
  接口 `workers/{id}/log-accounts|account-log`，只读本机文件。见[`交接`](handoffs/2026-12-04-worker-account-logs.md)。
- 投放树：搜邀请码/编号/名称平铺命中俱乐部；`__indep__` 改列无联盟俱乐部，不再查线上恒空的盟主表。
  已上正式服（23:28/23:46），需强刷。见[`交接`](handoffs/2026-12-04-deploy-club-tree-indep.md)。
- 搜索：搜索中冻结 3 秒轮询，刷新锚回命中原文，`↑/↓` 切换。
- 日志右侧「全桌牌」：当局手牌 + 下一局预测（`next_order` 按庄家起每人 4 张），牌面走 `/assets` 的 `pk2`，并标意图与名次；
  `client.js` 的 TableState 增报 `nextOrder`/`banker`，12-05 00:17 重启节点生效。见[`交接`](handoffs/2026-12-05-account-cards-panel.md)。
- 修「全桌牌」自己只显示 2 张：按真牌张数取更全的一份，已上正式服。

## 2026-12-04 节点承载数可设可改

- 启动弹窗「每节点承载」（默认 20）；「改承载」更新 `max_robots` 并下发 `SET_CAPACITY`。

## 2026-12-04 配牌：改为主动申请（click 语义修正）

- 11~18 是「按发牌顺序第 N 组」不是「第 N 好」，自动档改用软模式 `争赢 1 / 争输 2`（只有软模式生效才换牌）；
  日志 `click=1` / `配牌申请已受理`（512=0x200）/ `配牌校验≠原始发牌`。见[`交接`](handoffs/2026-12-04-pair-command-semantics.md)。


## 2026-12-04 机器人昵称改用真实名字池

- 名单 `server/internal/api/data/robot_names.txt`（791 行，`go:embed`），过滤后 **762 个**，创建时随机取；
  旧拼接写法只兜底。两台服务器已部署，只影响新建。

## 2026-12-04 正式服机器人不进游戏服（根因）

agent `gameHost` 空 → 连了测试服（已改 127.0.0.1:20013）；正式服 `kbedm.tbl_Account` 没有 worker002~005；远程库慢致心跳超时。见[`归档`](archive/2026-12-04/prod-not-in-game.md)。

## 2026-12-04 节点列表唯一化

上面只留「启动节点」，查看/关闭统一在下方列表。见[`归档`](archive/2026-12-04/local-worker-ui.md)。

## 2026-12-04 部署到正式服（8.153.70.197）

- `bin/xuanmanager` + `web/` 已替换（11:22，health 200）；备份 `bin/xuanmanager.bak-prod-*`、`web-backup-*.tgz`。

## 2026-12-02 新增两条策略（后台可配）

- **休芒保护**：`xiu_mang_count >= xiuMangCountMin(5)` 且（含 2/8/Q 或两牌牌型分 ≥ `xiuMangPairFenMin(9)`）→ 不休，改最低注/跟。
- **赢家留房**：本局赢且房里只剩自己 → 不续入不换桌，留座等解散（`stayWhenLastWinner`）。
- 字段已进后端 struct + 白名单、前端表单与类型。客户端读 `payload.xiu_mang_count`（待实测确认字段名）。

## 2026-12-02 动作节奏更像真人

见[`归档`](archive/2026-12-02/rhythm.md)。

## 2026-12-02 分牌卡死

见[`归档`](archive/2026-12-02/split-fix.md)。

## 2026-11-27 取消投放数量限制

前端去掉「还可投 N 台」与超配额拦截，后端放行。见 [`归档`](archive/2026-11-27/current-no-quota.md)。

## 2026-11-26 额度不足：直接报警停手（用户确认）

- 细节见[`归档`](archive/2026-12-05/quota-shortage.md)。

## 2026-11-26 只有 0 号位坐得上（769 对照）

0 号位 `{money:100,type:"直接"}` → 512；1/2/3 号位同一报文 → 769，状态一致 → 不是字段问题。已加自愈：769 用「最低带入 + 申请」回退一次；预坐回包走 `onGameCommand` 也已解闸。详见 [`归档`](archive/2026-11-26/current-769-compare.md)。

## 2026-11-26 严格按时序走：请求串行 + 补芒回包驱动预坐

`pendingReq` 闸门（tryTakeSeat/sendSit 有请求在飞就等，onRoomCommand 回包清闸）；补芒查询 → `不补芒（坐下N）` → 才发预坐；`不补芒` 不再并入「已结算」分支（曾导致进房即补带入）。详见 [`归档`](archive/2026-11-26/current-serial-flow.md)。

## 2026-11-26 本地日志加「C->S / S->C」线路日志

见 [`归档`](archive/2026-12-08/cs-log-line.md)。

## 2026-11-26 按真实报文对齐坐下链路（座位 0 基）

见 [`归档`](archive/2026-11-26/current-seat-0based.md)。

## 2026-11-26 对齐客户端坐站流程（含带入区间）

- 首次坐下=预坐→坐下_事件（带 money/club_id）；带入夹取到 `buy_in_min~buy_in_max`，超了回 769。见[`归档`](archive/2026-11-26/current-seat-0based.md)。

## 2026-11-26 看牌卡死：动画中间态占掉正式窗口

见 [`归档`](archive/2026-11-26/current-kanpai-midstate.md)。

## 2026-11-26 消息归属以 PlayerList 座位为准

见 [`归档`](archive/2026-11-26/current-seat-ownership.md)。

## 2026-11-26 日志记录实际发出的请求

见 [`归档`](archive/2026-11-26/current-sent-log.md)。

## 2026-11-26 看牌与扯牌（分牌）区分

见 [`归档`](archive/2026-11-26/current-split-phase.md)。

## 2026-11-26 策略「芒果下注」规则

见 [`归档`](archive/2026-11-26/current-mang.md)。

## 2026-11-26 轮到我 3 秒未出牌就兜底过牌

见 [`归档`](archive/2026-11-26/current-pending-timeout.md)。

## 2026-11-26 「轮到我但角色不可用（等待）」改为回退下单

见 [`归档`](archive/2026-11-26/current-role-wait-skip.md)。

## 2026-11-26 看牌阶段整桌卡住：确认看牌后直接下注

见 [`归档`](archive/2026-11-26/current-kanpai-stall2.md)。

## 2026-11-26 切换/重启节点后回原房继续打

见 [`归档`](archive/2026-11-26/current-resume-room.md)。要点：`roomId` 随指派下发 → `XUAN_RESUME_ROOM` → 登录后先进原房，留座在则直接补带入，不预坐。

## 2026-11-26 按真实客户端「每人一个对象」整理消息归属

见 [`归档`](archive/2026-11-26/current-seatviews.md)。

## 2026-11-26 「轮到我却不出牌」主因：别人的消息取消了我的出牌

见 [`归档`](archive/2026-11-26/current-action-canceled.md)。要点：`!isDecisionState` 时曾无条件 `cancelAction()`；别人的倒计时也取消；`!seated` 还丢消息。现在只处理 `mine`。

## 2026-11-26 预坐不带分死循环 + 空座推算

见 [`归档`](archive/2026-11-26/current-presit-no-buyin.md)。

## 2026-11-26 每个机器人保存原始游戏消息日志

原文见 [`archive/2026-11-26/current-game-raw-log.md`](archive/2026-11-26/current-game-raw-log.md)。要点：`/tmp/xuanagent-game/<账号>-<日期>.log`，JSON 行存每条 `onEvent` 原始报文。

## 2026-11-26 修「已入座仍挂金币不足」+ 后台重启误释放

原文见 [`archive/2026-11-26/current-stale-error-and-release.md`](archive/2026-11-26/current-stale-error-and-release.md)。要点：入座事件清 `last_error`；WS 断开不再判离线/释放，离线满 1 分钟才收回机器人。

## 2026-11-26 看牌窗口处理

见 [`归档`](archive/2026-11-26/current-kanpai-window.md)。

## 2026-11-26 按余额选房（钱不够去低底皮）

见 [`归档`](archive/2026-11-26/current-pickroom-by-funds.md)。

## 2026-11-26 第二圈（第三张牌）不出牌：去重改用决策窗口

原文见 [`archive/2026-11-26/current-second-round-noaction.md`](archive/2026-11-26/current-second-round-noaction.md)。要点：第二圈不发「决策_信息_消息」→ captureId 不变 → 按 capture 去重会静默跳过；改为 `状态名+count_times+座位` 判窗口。

## 2026-11-26 对照真实客户端复核打牌链路（修小额房加注 ×10）

原文见 [`archive/2026-11-26/current-playflow-audit.md`](archive/2026-11-26/current-playflow-audit.md)。

## 2026-11-26 「坐不上 / 不出牌」修复：座位表未到不判无座 + 带入时序

原文见 [`archive/2026-11-26/current-sit-buyin-fix.md`](archive/2026-11-26/current-sit-buyin-fix.md)。

## 2026-11-26 抢座改为「逐个试空座，没空座就换房」

见 [`归档`](archive/2026-11-26/current-seat-retry.md)。

## 2026-11-26 「有分却报故障」修复：770 不再一律当缺钱

原文见 [`archive/2026-11-26/current-770-misjudge.md`](archive/2026-11-26/current-770-misjudge.md)。要点：座位被占也回 770，改为看最近 3 秒 PromptInfo 文案判定缺钱；误标的 4 台已清回 idle。

## 2026-11-26 策略保存即生效（取消草稿门槛）

见 [`归档`](archive/2026-11-26/current-strategy-no-draft.md)。

## 2026-11-26 投放配置「改了不生效」修复

原文见 [`archive/2026-11-26/current-live-apply-fix.md`](archive/2026-11-26/current-live-apply-fix.md)。要点：策略参数默认展开、保存自动判差异写 override；`allowWaitingRoom` 变禁止且当前房未开局时立即离房重找。

## 2026-11-26 策略「是否进等待中的房间」默认不进

原文见 [`archive/2026-11-26/current-waiting-room-flag.md`](archive/2026-11-26/current-waiting-room-flag.md)。要点：`allowWaitingRoom` 默认 false，`pickRoom` 跳过等待/准备房；用户 2026-11-26 明确不要兜底，严格按策略执行。

## 2026-11-26 修节点「terminal stop requested reason=not-assigned」刷屏

见 [`归档`](archive/2026-11-26/current-not-assigned-noise.md)。

## 2026-11-26 机器人批量上分 / 下分（走俱乐部积分，测试服已部署）

原文见 [`archive/2026-11-26/current-robot-club-gold.md`](archive/2026-11-26/current-robot-club-gold.md)。

## 2026-11-26 自动输赢平衡：名单回包 + 候选状态列

两台已部署。见[`归档`](archive/2026-11-26/current-balance-list.md)。
## 2026-11-25 机器人设备绑定 + Worker 离线即时转移（测试服已部署）

原文见 [`archive/2026-11-25/current-device-and-offline.md`](archive/2026-11-25/current-device-and-offline.md)。

## 2026-11-25 自动化通道改实时（WS + SSE）

详见 [`handoffs/2026-11-25-automation-realtime-channel.md`](handoffs/2026-11-25-automation-realtime-channel.md) 与 [`归档`](archive/2026-11-25/current-realtime-channel.md)。
## 2026-11-25 牌桌「牌局优化」只看当前房间
见[归档](archive/2026-11-25/current-ingame-optimize.md)。

## 2026-11-25 客户端「额度授权记录」按身份区分 club_id

- 大盟主只看全联盟 → 只带 `union_id`；盟主两个都带；`panelQuotaGrantRecord` 按 `is_union_owner` 决定，仅语法自检 0 诊断。详见[交接](handoffs/2026-11-25-quota-grant-record-union-owner.md)。

## 2026-11-26 客服站 admin999「服务端调用日志」

测试服 + 正式服均已上线。见[`归档`](archive/2026-11-26/current-cs-serverlog.md)。
## 2026-11-25 自动输赢平衡：后台完整版（已上正式服；游戏服命令未部署，功能暂不可用，详见[交接](handoffs/2026-11-25-auto-balance-admin.md)）

- 模块、接口、部署与阻塞细节见[`归档`](archive/2026-12-05/auto-balance-admin.md)。

## 2026-11-19 实时战绩头像框：环不再缩在头像里（Prefab 就绪，未导入/构建/热更/真机）

原文见 [`archive/2026-11-26/current-2026-11-19-avatar-ring.md`](archive/2026-11-26/current-2026-11-19-avatar-ring.md)。

## 更早批次

见 [`handoffs/`](handoffs/)：11-23~11-25 的自动化通道、客服站、自动输赢平衡等历史交接。
## 本轮实时核对：记忆整理

## 最近报告的 UI 状态

## 待核实项与工作边界

- 2026-09 原文见[归档](archive/2026-11-06/current-sep-consolidation.md)；待验证项不构成执行授权，动手前重新核实未提交差异。
