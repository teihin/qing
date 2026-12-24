# 2026-12-24 牌局回顾「伙牌举报」与后台举报申请（待 Creator/联调验证）

- 目录/分支：`/Volumes/SSD/qing`，`codex/club-ui`；未提交/推送；后台已部署正式服。保留原有未提交改动（`assets/resources/project.manifest`、`version.manifest`、`服务器文档整理/俱乐部积分与额度方案-客户端接口文档.md` 等）。
- 依据：用户确认效果图 `design-previews/伙牌举报/伙牌举报弹窗-效果图.png`、`牌局回顾-伙牌举报入口.png`。

## 客户端（源码/切图/Prefab，未 Creator 导入与真机验证）

- 切图：`assets/V10/82-伙牌举报V43/` 18 张 PNG + `.meta`（面板/标题/关闭/输入框/行底图普通与选中/勾选框未选与选中/头像环/钻石/分段条/牌局回顾与文字牌谱页签 on/off/伙牌举报入口/取消/提交）；与设计稿 `design-previews/伙牌举报/` 均为未跟踪目录。
- 行模板：`assets/resources/Prefabs/举报玩家对象.prefab`（复制改造自 `回顾对象.prefab`，保留 `head/img` 头像遮罩、`庄`、`state_*` 状态标签、`手牌/牌组1/2` 的 `PKCardInfoScript` 与 `line` 横线；新增 `底`/`选中底`/`头像环`/`勾选框`/`meta*` 与根 `cc.Button`，604×84）。
- 主弹窗：`assets/resources/UI/panelReportPlayers.prefab`（750×1334，面板 650×1026，含 `cc.Widget`/遮罩 `ex_mask.png`/`BlockInputEvents`；`列表` `cc.ScrollView`+`view` `cc.Mask`；`输入框` `cc.EditBox` maxLength 200；`关闭`/`取消`/`提交举报` 为标准 `cc.Button`，由 `UIViewBase` 常规 click 绑定）。
- 脚本 `assets/scripts/UI/panelReportPlayers.ts`（`@ccclass` 紧邻类；UUID `a7b6c5d4-3e2f-4a1b-9c8d-7e6f5a4b3c2d`，Prefab 组件压缩类名 `a7b6cXUPi9KG5yNfm9aSzwt` 已核对一致）：复用本局玩家数据渲染行，手牌与黄/红横线、弃牌牌背/秀牌规则对齐 `panelGameView.setItemInfo`；支持多选、200 字计数、费用与余额展示。
- **2026-12-24 16:06 修正提交链路**：用户日志确认游戏服不存在 `举报_玩家_信息`，改为客户端直接 `XMLHttpRequest POST http://HHHH/xuanmanager/api/game/report-requests`（JSON：`reporterId/roomId/round/reportedPlayerIds/description`），移除 `KBEngine onHallCommand` 等待与客户端 `玩家_消费_命令`；后台校验后扣钻并落库，成功更新本地 `account.stone` 并关闭弹窗。
- `assets/scripts/UI/panelGameView.ts`：入口 `伙牌举报` 调用 `OpenReportWindow()`；缓存 `latestReviewPlayers`/`reviewPlayersRound`，若当前为文字牌谱翻页则用 `查询_房间_玩家_战绩_信息` 拉取当局玩家后再弹窗；旧 `举报_玩家_信息` 提示分支增加 `举报窗口.active` 守卫避免重复提示。`UpdateReviewChrome` 中 `伙牌举报` 与 `翻牌`/`翻牌提示` 同样仅在 `total>0 && !showText` 时显示。
- `panelGameView.prefab` 与 `assets/Scenes/drh8.fire`：底部 `操作` 已还原成原来的两枚 Toggle（274×74，位置 ±145，原 V10 切图），不再被三按钮挤压；`伙牌举报` 改为 `cc.Button`（176×66，`report_tab_report` 切图，带左/下 `cc.Widget`）移到 `牌局回顾` 下的翻牌行，位置 `53,-363`，夹在左移缩小后的 `翻牌提示`（320×72，左 12/下 271）与 `翻牌`（右 15）之间，不重叠。
- 2026-12-24 二次修正（用户反馈后）：`panelReportPlayers.ts` 在 `onLoad` 抬高 `zIndex = Tool.PanelBaseZ(node) + 2`；`关闭`/`取消` 不再被 `submitting` 拦截；`OnHallCommand` 改为兼容 `param` 为对象/JSON/纯文本及无 header 回包，并识别 `0x200/0x500` 与 `error/msg/message`；提交加 10s 超时兜底，发送异常会恢复按钮；此前 `submitting` 置真后回包未被识别会把三个按钮全部锁死且提交按钮变暗。弹窗文字整体放大：标题图 390×72、分区标题 26、已选 20、字数 19、输入 25/占位 23、费用 21/26/21、余额 19、行内昵称 25、元信息 15，并重排费用行与行内文字位置。尚未 Creator 导入/真机复测。
- 静态校验：两个新 Prefab JSON 无越界引用、资源 UUID/脚本压缩类名可解析、弹窗布局与按钮目标节点正确；**未做 Cocos Creator 导入、运行态点击、EditBox 输入与真机验证**。

## 后台（Go + React，已构建并部署正式服）

- `XuanManager/server/internal/api/report_requests.go`：`GET /api/game/report-requests`（page/pageSize/keyword/dateFrom/dateTo，权限 `game.report_request.view`；关键词匹配房间号、局数、举报人 ID/昵称、被举报玩家列表/描述，支持昵称解析后反查玩家 ID）、`GET /api/game/report-requests/{id}`（举报信息 + 本局所有玩家手牌 + `usr_paipu_log` 操作 + 文字牌谱 + 房间概览）。
- `XuanManager/server/internal/api/server.go`：注册上述两条路由（`authorized(..., "game.report_request.view")`，handler 签名含 `principal`）。
- `XuanManager/server/internal/api/report_requests_test.go`：覆盖客户端 `btoa(encodeURIComponent())` 解码、`player_list` 拆分、牌谱轮次分组文本。
- `XuanManager/server/migrations/089_report_requests.sql`：模块 `game.report_requests`（parent 20、`/game/report-requests`、icon `report-requests`、sort 42）、权限 `game.report_request.view`，授予 role_id 1；2026-12-24 启动时已执行并写入 `mgr_schema_migration`。
- 后台前端 `XuanManager/web/src/pages/ReportRequestsPage.tsx`、`types.ts`、`App.tsx`、`components/Layout.tsx`、`styles.css`：举报申请列表（关键词/日期筛选/分页/点击行进入详情），详情展示房间号（可跳房间战绩）、举报人与被举报玩家、本局所有玩家手牌（黄/红下划线口径与客户端一致、被举报玩家描边与标识）、文字牌谱与复制按钮；导航图标「举」。
- 验证：Go `gofmt` + `go test ./internal/api ./internal/...` 全绿、`go vet` 仅有非本次文件的历史告警；`XuanManager/web` `npm run build` 成功；只读查询生产库确认 `usr_report_info` 字段与列表 SQL 兼容（当前 0 条记录）。
- 提交接口（2026-12-24 16:06 新增，16:21 修正落库表）：`XuanManager/server/internal/api/report_requests_submit.go` 提供公开 `OPTIONS/POST /api/game/report-requests`（CORS `*`，不登录）；校验 6 位玩家 ID、房间号、局数、1..10 名被举报玩家、1..200 字描述；读取 `消费钻石价格` 中「举报」项（生产当前 50），查 `kbedm.tbl_Account` 举报人钻石后调用游戏服 `异步_增加_玩家_钻石` 传负数扣钻，成功后写入管理库 `mgr_report_request`（迁移 `090_mgr_report_request.sql`；`reporter_name` 取数据库昵称，`player_list` 逗号尾随，`description` 明文，日期时间按 Asia/Shanghai）；写库失败会尝试退回钻石。单测 `report_requests_submit_test.go` 覆盖参数归一化与 CORS/400。
- 500 根因与修复（2026-12-24 16:21）：首次真实提交报 500，日志 `INSERT command denied ... on usr_report_info`——后台账号 `webcm_user` 对 `kbedm` 仅 SELECT，只有 `usr_hash_info/usr_hash2_info/third_marketing_info` 写权限。该次先扣 50 钻、写库失败后已自动退回 50 钻（日志 refund 512 确认余额恢复）。改为在管理库建 `mgr_report_request`（后台账号有 ALL 权限），列表/详情查询切到该表，管理页面接口字段不变。
- 未验证：未用真实登录态在浏览器查看举报申请页面；未用真实账号完成一次扣钻举报成功落库联调（已验证 OPTIONS 204、无效参数 400、不存在举报人 404、未登录后台接口 401，以及 `mgr_report_request` 事务回滚写入成功）。

- 流水文案（2026-12-24 16:25）：举报扣钻传给游戏服 `异步_增加_玩家_钻石` 的 `context` 由随机 `xuan-report-submit-xxx` 改为 `举报`（退款用 `举报退回`），使客户端钻石流水（展示 `remark4`）直接显示「举报」。已部署，sha256 `73bd566d9a3d42e56bd29fc775832f2ea67f0b1fb05089ea4224639164f9be33`，回滚备份 `/www/.xuanmanager/backups/xuanmanager.20261224-162516-report-label-rollback`；此前测试产生的旧流水 `usr_cash_water.remark4` 仍为长文案，后台账号无游戏库写权限未修历史数据。16:23 真实举报已成功落 `mgr_report_request`（id=2，房间 593037，局 337），全链路验证通过。

- 举报价格配置（2026-12-24 16:29）：后台扣钻本就每次请求读取 `消费钻石价格` 的「举报」项，无硬编码；为消除误解并让改价即时生效，后台配置项文案改为「举报玩家（牌桌 / 伙牌举报）」（code 仍 `举报`，兼容客户端）并已部署（sha256 `c1ca29ed...`，回滚备份 `/www/.xuanmanager/backups/xuanmanager.20261224-162905-report-config-rollback`）；客户端 `ConfigManager.RefreshConsumePrice(force)` 支持强制补拉，`panelReportPlayers` 打开时强制刷新价目并监听 `ConsumeStonePriceUpdated` 更新费用，移除客户端用旧缓存拦截余额不足（以后台返回为准）。客户端改动未编译/热更。

## 后台正式部署（2026-12-24 16:21 服务器本地时间，举报落库表修正）
- 二进制 13,009,080 B，sha256 `209e03faaee90a47c84f93ea9cc0410c71790f545bfbdde4387dc606524d3093`；重启后迁移 `090_mgr_report_request.sql` 已落库，`mgr_report_request` 表结构核对通过（10 列，0 行）；回滚备份 `/www/.xuanmanager/backups/xuanmanager.20261224-162140-report-table-rollback`。

## 后台正式部署（2026-12-24 16:06 服务器本地时间，提交接口增量）
- 重新构建并切换 `bin/xuanmanager`（13,004,984 B，sha256 `c7e4d9c5da5c264de5faef55d709ffb665a22dfff14a0c55776b5e706e66e77f`），`stop.sh`/`start.sh` 重启；回滚备份 `/www/.xuanmanager/backups/xuanmanager.20261224-160650-report-submit-rollback`。
- 验证：`OPTIONS /xuanmanager/api/game/report-requests` 204 带 CORS；无效 POST 400；不存在举报人 404（`REPORTER_NOT_FOUND`）；未登录后台列表仍 401；启动日志无错误。

## 后台正式部署（2026-12-24 15:46 服务器本地时间）

- 正式服 `8.153.70.197`，部署根 `/www/.xuanmanager`；后端与后台前端一并切换并通过 `stop.sh` → `start.sh` 重启。
- 二进制：`bin/xuanmanager`，12,988,600 B，sha256 `ad01d8945b781208e227788d7fad21d789a2bc3236be52c3ac1201fab5a81d0e`；进程 pid `7543`，启动时间 `2026-12-24 15:46:16`。
- 前端：`web/index.html` 引用 `assets/index-D82I3ryy.js`（sha256 `89c5362c0b49b48ef93237b6b2ccb3d34ccea85f6554ddc81d1b570da3f24e9e`）与 `assets/index-aehzGExa.css`（sha256 `153bf949efc5e47fc9a17b0471c5f72c5dd7fd2074da2014d81d13bce6e83b44`）；线上 bundle 命中「举报申请」与 `/game/report-requests`。
- 迁移：`089_report_requests.sql` 已应用（2026-12-24 15:46:16）；模块 id `68`（`game.report_requests`）、权限 id `5850`（`game.report_request.view`），已授予 role_id 1。
- 验证：`/api/health` 200；未登录 `GET /api/game/report-requests` 与 `/api/game/report-requests/1` 均 401；经 `:28800` 的 `/xuanmanager/` 与新 JS/CSS 均 200；启动日志无迁移/启动错误，agent ws 已重连。
- 回滚点：`/www/.xuanmanager/backups/xuanmanager.20261224-154549-report-rollback`（旧二进制 sha256 `69e6bba9...`）、`/www/.xuanmanager/backups/web.previous-report-20261224-154549`；回滚流程 `stop.sh` → 还原两处备份 → `start.sh`。

## 相关文件与待办

- 效果图：`design-previews/伙牌举报/伙牌举报弹窗-效果图.png`、`design-previews/伙牌举报/牌局回顾-伙牌举报入口.png`。
- 下一步：Creator 刷新导入两个新 Prefab 并检查按钮/输入框/滚动列表/手牌与横线；真实举报联调扣钻与后台列表展示。