# qing 记忆索引

更新：2026-10-28。

从 [项目入口](../../AGENTS.md) 和 [当前状态](CURRENT.md) 开始。以下是按任务读取的专题；只读相关小节，缺少证据时再查归档。当前状态描述已观察的状态，不赋予新任务目标或外部操作权限。

| 任务范围 | 读取文档 | 检索关键词 |
|---|---|---|
| 方案、用户纠正、版本冲突 | [决策记录](DECISIONS.md) | 有效、被替代、已否决、待核实 |
| 当前美术定稿、唯一视觉依据 | [定稿入口](../../design-previews/README.md)、[定稿清理交接](handoffs/2026-09-10-art-final-and-push.md) | 效果图V8-new、56 张、历史设计删除、设计与实施分开 |
| 登录控件重叠、长屏背景接缝 | [登录修复交接](handoffs/2026-09-10-login-overlap-fix.md) | V8、完整背景、轮廓切图、输入、未提交 |
| V8 全套按序实施、当前任务进度 | [全套进度](handoffs/2026-09-11-v8-all-pages.md)、[注册实施](handoffs/2026-09-11-register-v8-exact.md) | 56 张、长短屏、静态原图、动态控件 |
| 俱乐部快速注册无邀请码 | [注册交接](handoffs/2026-10-24-club-registration.md) | `XUAN_GAME_MODE`、四行注册、空上级链、动态头像 |
| 已有 V7 实现、资源、长屏、钱包、公告、后续模块 | [V7 实施记录](topics/v7-ui.md) | Prefab、UUID、四档高度、历史实现；旧图不再作为设计依据 |
| BY→BF 游戏美术批量替换 | [替换交接](handoffs/2026-11-03-by-bf-art-replacement.md) | 原图合成、BF、透明边界、索引色 PNG、`.meta` |
| 客户端房间、网络、排队、状态恢复、动态资源 | [客户端与协议](topics/client-game-network.md) | QueueMatchManager、onKicked、roomTransition |
| 客户端排行榜 V9 三榜视觉、编辑器示例行、头像绑定 | [排行榜 V9 交接](handoffs/2026-11-17-leaderboard-v9.md) | 三榜、10皮、奖牌、头像、无限滚动、Prefab |
| 游戏内牌型展示 Q 牌花色 | [Q 牌修复交接](handoffs/2026-11-17-poker-type-q-card-color.md) | `imagesKK/公用/2.png`、Q♥、Q♦、静态牌型图 |
| 运营后台、权限、接口、数据及部署 | [XuanManager](topics/xuanmanager.md) | RBAC、分页、北京时区、旧二进制 |
| 后台俱乐部管理（俱乐部列表、成员代理树、群主额度） | [俱乐部管理交接](handoffs/2026-11-01-admin-club-management.md)、[V2 联盟改造交接](handoffs/2026-11-03-admin-union-management.md) | game.clubs、club_agent_info、quota_fen、增加_俱乐部_额度、-99、orphan、union_id、union_quota |
| 后台联盟管理（联盟列表/详情、联盟池加/减额度、俱乐部按联盟筛选） | [联盟管理交接](handoffs/2026-11-03-admin-union-management.md) | game.unions、club_union_info、增加_联盟_额度、负数扣减、game.union.quota_adjust、V2 |
| 我的页创建/加入联盟入口、10000 钻创建费、联盟号输入 | [联盟入口交接](handoffs/2026-11-03-club-union-create-join-ui.md) | 创建_联盟、申请_加入_联盟、ClubUnionCreate、ClubUnionQuota、unionKnown、创建联盟消费 |
| 我的页入盟申请审批（总群主、复用俱乐部申请弹窗、同意/拒绝） | [入盟申请交接](handoffs/2026-11-03-club-union-apply-review.md) | 查询_联盟_加入申请、ClubUnionApply、is_owner、同意_加入_联盟、拒绝_加入_联盟、icon_apply |
| 我的页当前俱乐部与俱乐部列表显示联盟名称/联盟号/徽记 | [联盟归属展示交接](handoffs/2026-11-03-club-union-display.md) | union_name、ClubMyUnion、查询_我的_联盟、联盟徽记、俱乐部名(联盟名) |
| 后台房间战绩俱乐部信息与房间维护按俱乐部只读展示 | [房间与俱乐部交接](handoffs/2026-11-03-admin-room-records-club-maintenance.md) | room-records、club_guuid、club_invite_code_info、room-maintenance/clubs、只读 |
| 后台房间维护下拉选择联盟/未入盟俱乐部并查询实时房间（已部署） | [房间维护新查询交接](handoffs/2026-12-21-room-maintenance-club-query.md) | room-maintenance/options、room-maintenance/rooms、查询_俱乐部_房间_信息、club_union_info、owner 俱乐部、is_zip_result=0 |
| 玩家管理列表俱乐部上下分（客服同款流程，已部署） | [玩家列表上下分交接](handoffs/2026-12-21-player-list-club-gold.md) | game.player.balance_adjust、club-gold-adjustments、添加_俱乐部_成员_积分、后台_授信_盟主_额度、club_gold、quotaSyncError |
| 牌桌内俱乐部金币、带入、邀请和兑换 | [牌桌内俱乐部金币交接](handoffs/2026-11-01-ingame-club-gold.md) | `Account.club_gold`、`club_id`、带入窗口、牌桌邀请、`gold,<club_id>` |
| 私聊上下分入口与弹窗（权限、二次确认、美术与美术字、EditBox 排版陷阱） | [私聊上下分交接](handoffs/2026-11-01-chat-gold-pad.md) | `panelMessageChat`、`panelClubGoldPad`、`GetClubQuota`、交易密码、panelMsgView 确认、InputFlag、`gd_txt_*` |
| 消息/直聊按联盟层级（固定老板+大群主、不可删、大群主跨俱乐部门聊、老板上下分+赠送、代理仅赠送、BF关闭时隐藏历史大盟主会话） | [联盟直聊交接](handoffs/2026-11-03-direct-chat-union-permissions.md)、[俱乐部 1 对 1 私聊](handoffs/2026-10-31-direct-chat.md)、[盟主/群主显示](handoffs/2026-11-14-chat-role-name-union-owner.md)、[未读可见性](handoffs/2026-11-14-unread-visible-clubs.md)、[历史大盟主会话过滤](handoffs/2026-11-17-direct-chat-union-owner-history-filter.md) | union_owner、club_union_info、固定联系人、跨俱乐部会话、AllConversations、panelMessageMembers、roleName |
| 消息页 BF 聊天显示开关（2026-11-13 起改为后台俱乐部管理、游戏内开关隐藏） | [BF 后台开关交接](handoffs/2026-11-13-club-bf-chat-admin.md)、[旧开关交接](handoffs/2026-11-11-message-bf-entry-switch.md)、[普通成员隐藏大盟主入口](handoffs/2026-11-14-bf-chat-hide-union-owner.md) | bf-entry、chat_direct_bf_club、chat_direct_bf_entry、game.club.bf_chat、置顶官方客服 |
| 服务器笔记（部署、账号、常用命令、踩坑） | [服务器笔记](topics/server-notes.md) | 测试服/正式服、ssh、目录、构建 |
| 美术/资源笔记（改图、Prefab 贴图、音效） | [美术笔记](topics/art-notes.md) | 改图验收、九宫格、音效来源限制 |
| **机器人出牌规则优先级（有下注/无人下注/拆牌/可见性/排查步骤）** | [出牌规则优先级](topics/robot-decision-order.md)、[总交接](handoffs/2026-11-29-automation-robots.md) | 规则顺序、改写链、日志关键词、可见第3第4张、打鸡、芒果、认亏 |
| **自动化机器人总交接（坐站/打牌/策略/投放/已知问题）** | [总交接](handoffs/2026-11-29-automation-robots.md) | **机器人相关改动完成后必须更新这一份**；0 基座位、补芒→预坐→带入、769/额度不足、投放树、休芒保护、赢家留房 |
| 自动化后台（机器人=账号、投放、分组、Worker 路线、老客户端参考） | [自动化后台](topics/automation-console.md)、[落地交接](handoffs/2026-10-27-automation-console.md)、[限底皮+日志](handoffs/2026-10-28-automation-room-pi.md) | 机器人即账号、投放管理、邀请码、默认带入倍数、只进底皮、robot.room_pi |
| Worker 节点通道（注册/租约、命令、事件、在线状态、参考 agent） | [Worker 通道](topics/automation-worker-channel.md)、[在线状态交接](handoffs/2026-10-28-worker-realtime-online.md) | `/agent/v1`、X-Agent-Token、租约 20 秒、offline 上报、命令状态机、xuanagent、janitor |
| 真实游戏客户端（KBEngine 无头登录、俱乐部/进房协议、密码落库、agent-client 落地、xuanagent 启动与重编） | [真实客户端探查](topics/automation-real-client.md)、[落地交接](handoffs/2026-10-28-automation-real-client.md) | nip.io、kbengine.js、预坐/坐下、login_password、0x306、xuanagent.json、交叉编译 |
| 自动化策略（净分区间控制、出牌移植、GPS/IP、终端日志、当前牌局与观战） | [策略与身份](topics/automation-strategy.md)、[策略交接](handoffs/2026-10-28-automation-strategy-gps.md)、[牌桌交接](handoffs/2026-10-28-automation-table-snapshot.md) | 净分死区、netPending、today_net_date、争赢/争输、TerminalLog、gps、TableState、take_pai、全桌手牌、观战名单 |
| 客服、分配、在线状态、语音链路 | [客服与语音](topics/chattool-voice.md) | agent、ChatTool、AudioServer、WebRTC |
| 剩余问题汇总（未提交/未发布/未执行迁移/待真机验证、发布顺序） | [剩余问题清单](handoffs/2026-10-28-open-issues-backlog.md) | 035 036 037、bin/xuanagent 重编、heartbeatSeconds、真机未验、边界未做 |
| 原生构建、热更新、资源审计、包体体积、磁盘和开发环境 | [构建与环境](topics/build-release-environment.md)、[资源打包交接](handoffs/2026-09-15-asset-bundle-audit.md) | runtime-src、build、Manifest、动态资源、resources 全量打包、SSD |
| 本次整理交接 | [记忆迁移记录](handoffs/2026-09-05-memory-migration.md) | 保存范围、检查、待验证 |
| 旧文全文和原章节 | [完整历史索引](archive/2026-09-05/README.md) | 原行号、历史日期、原记录命令 |
| 2026-09-10 定稿前的完整当前状态 | [快照说明](archive/2026-09-10/README.md) | V8 重绘经过、既有实现、原样保存 |

## 更新约定

- 稳定约束写项目入口/决策；模块细节写专题；当前阶段与未验证项写当前状态；过程与旧版本写归档。同一事实保持一个主要维护位置，其他位置链接引用。
- 专题中“原记录报告通过”是历史证据，不能升级为当前版本已重新测试。任务要求与实现状态分别处理。
- 新专题同时登记本索引和 [检查策略](memory-policy.json) 的 `active_docs`；新增任务交接可按需要登记检查，不能让所有旧交接永久进入启动读取列表。
- 全文归档与章节快照保持不变；后续历史按新日期保存。禁止重新执行原文中的命令来“补全记忆”。
- 收尾运行 `python3 docs/memory/check_memory.py check --root "/实际项目根目录"`。工具由全局通用版本复制到项目，随仓库可移植。它只验证基本结构，不写文件，不读取业务数据库，也不运行任何美术生成器。
