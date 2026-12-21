# 2026-12-21 玩家管理列表新增俱乐部上下分（客服同款流程）

## 目标与口径

- 根工作区 `/Volumes/SSD/qing`，分支 `codex/club-ui`；保留并发任务未提交修改，本次未提交。
- 用户要求在玩家管理列表为指定玩家新增上下分；补充明确：操作后的效果和流程与客服上下分相同。
- 采用客服同款流程：选择玩家当前所在俱乐部，调用游戏服 `添加_俱乐部_成员_积分` 改玩家在该俱乐部的积分（`sm_club_gold` / 二套模式 `sm_club_gold2`），默认按 1 积分 = 100 额度分同步“后台_授信_盟主_额度”（上分增加、下分扣减）。不使用旧 `balance-adjustments` 的平台金币签名 `/newmeng793afw/exchange`。

## 后端改动

- `XuanManager/server/internal/api/club_gold_adjustments.go`（新增）
  - `POST /api/game/players/{playerId}/club-gold-adjustments`，权限沿用 `game.player.balance_adjust`（迁移 010 已有）。
  - 请求 `{clubId, action: up|down, amount, syncUnionQuota}`；amount 为 1～1,000,000,000 整数积分，syncUnionQuota 页面默认 true。
  - `readClubMemberGoldState` 校验俱乐部未停用、玩家仍在五个成员关系列之一；按 `club_mode=2/3` 优先读取 `sm_club_gold2`，否则优先 `sm_club_gold`，`-99` 视为暂无记录。
  - 下分前置校验当前积分（无记录或超额直接 400 `INSUFFICIENT_CLUB_GOLD`）；后台操作复用 `playerBalanceMutationMu` 串行化。
  - `runClubMemberGoldChange` 共用客服逻辑：主命令 `添加_俱乐部_成员_积分`，参数 `club_id`、`user_id`、`user_add_gold`（下分为负数）、`context=xuan-admin-club-gold-*`；512/1280 为受理，成功/超额等拒绝映射 400 `CLUB_GOLD_REJECTED`，传输未确认映射 502 `CLUB_GOLD_COMMAND_FAILED`。
  - `waitForClubMemberGold` 与客服相同短轮询回读（6 次×300ms）：观察到预期余额或余额发生变化置 `balanceVerified=true`；未确认时 HTTP 200 + `balanceVerified=false` + 警告文案，提示刷新核对且不要重复提交。
  - 勾选同步时调用 `后台_授信_盟主_额度`，`quota_fen=delta*100`；第二步失败只返回 `quotaSyncError`，玩家积分不回滚（与客服一致）。
  - 全流程写 `mgr_audit_log`：`action=game.club.member_gold_adjust`、`target_type=game_club_member`、`target_id=<clubId>:<playerId>`，主体为后台管理员，请求含 `source=admin_player_list`、delta/context/syncUnionQuota，前后值含俱乐部积分和额度同步结果。
- `XuanManager/server/internal/api/service_gold.go`：抽出 `clubMemberGoldOutcome` 与 `runClubMemberGoldChange`，客服 `/api/service/clubs/{clubId}/members/{userId}/gold` 与后台新接口共用主命令、512/1280 判定、额度同步逻辑，客服接口路径与响应不变；修正同步字段注释。
- `XuanManager/server/internal/api/server.go`：注册 `POST /api/game/players/{playerId}/club-gold-adjustments`。
- `XuanManager/server/internal/api/club_gold_adjustments_test.go`（新增）：覆盖上分 + 额度同步 + 审计、茶楼模式 `sm_club_gold2` 与 1280 异步回读、下分超额前置拒绝、游戏拒绝、额度同步失败只告警不回滚、非成员拒绝；使用 httptest 假游戏服与假 SQL 驱动，无真实资金写入。

## 前端改动

- `XuanManager/web/src/pages/PlayersPage.tsx`
  - 玩家列表每行操作在 `game.player.balance_adjust` 权限下新增「上下分」按钮；无启用俱乐部时禁用并提示。
  - 新弹窗 `PlayerClubGoldModal` 打开时调用 `GET /api/game/players/{playerId}/clubs` 取当前启用俱乐部及按模式口径的实时积分；只有一个俱乐部自动选中，多俱乐部可下拉选择（显示模式与当前积分）。
  - 弹窗支持上分/下分页签、整数积分输入（1～1,000,000,000）、下分超额即时错误、操作前后积分预览、默认勾选的「同步增加/扣除盟主额度（按 1:100）」；取消勾选只改玩家俱乐部积分。
  - 提交成功关闭弹窗并刷新玩家列表；额度同步失败或余额暂未回读用 warning 提示（非纯成功 Toast）。玩家在房间时提示只改俱乐部钱包积分、不自动变牌桌带入。
- `XuanManager/web/src/types.ts`：新增 `PlayerClubGoldAdjustmentResult`。
- `XuanManager/web/src/App.tsx`、`web/src/components/ui.tsx`、`web/src/styles.css`：全局通知扩展 `warning` 类型（琥珀色 Toast），并增加 `.club-gold-sync` 样式；既有 success/error 调用保持兼容。
- `XuanManager/README.md`、`XuanManager/新后台管理系统接口文档.md`：补充 §4.5.3.1 玩家列表俱乐部上下分新接口与流程说明。

## 验证

- 后端：`gofmt`、`go test ./...` 全部通过。`go vet ./...` 仍有既有无关 `automation_robots.go:391 unreachable code`，未改该文件。
- 前端：改动文件 eslint 通过、tsc 通过、`npm run build` 通过（仅既有大 chunk 警告）。全量 `npm run lint` 仍有既有 unrelated automation 页面错误，未改这些文件。
- 新前端产物：`index.html` sha256 `cb74c45b…`；`assets/index-XJdp9rXB.js` 1,195,712 B sha256 `0f7dea40…`；`assets/index-DmFcm2tF.css` 289,654 B sha256 `57dae7ea…`。旧 JS `index-D1zlmCh8.js` / CSS `index-xgroWCG-.css` 已被替换。
- 正式库只读探针（临时 Go 测试二进制，运行后已删除）：正式 `readClubMemberGoldState` 读 club 949439/player 536494 = 50000 积分，club 940912/player 249424 = 7 积分，与独立 Python 只读查询一致；未执行真实上下分写操作。

## 正式部署与验收（2026-12-21 13:14:09，服务器日志时间）

- 目标正式服 `8.153.70.197`，根 `/www/.xuanmanager`。
- 新二进制：Linux amd64 静态 ELF，12,718,264 B，sha256 `097d809166a302fdd6226e146011dcea2fcce3ca548b90c9d5973562c9f96fe4`；线上哈希一致。
- 前端：线上 `index.html`、JS、CSS 三个文件 sha256 与本地构建一致；Caddy `http://127.0.0.1:28800/xuanmanager/` 200，引用 `index-XJdp9rXB.js` / `index-DmFcm2tF.css`，JS 公网 200/1,195,712 B、CSS 200/289,654 B；bundle 命中「与客服上下分相同的效果和流程」和 `club-gold-adjustments`。
- 进程：单 supervisor（20024）+ 单 `bin/xuanmanager`（20031），启动于 13:14:09；日志显示 carousel worker started、XuanManager started，三个 agent ws 随即重连。
- 路由：`POST /api/game/players/565107/club-gold-adjustments` 未登录 401；旧 `/balance-adjustments` 仍 401；`/api/health` 200。
- 并发任务保留：部署前 13:08 另一任务已上线「每桌预留空位/让座」版本（旧二进制 sha256 `a83ef2f1…`，备份 `backups/xuanmanager.20261221-1315-clubgold-rollback`）；本次从共享工作区构建，已核对新二进制含 `yield-claim`、`humanSeatReserve` 和本次 `club-gold-adjustments`，新前端 bundle 含 `humanSeatReserve` 与 `club-gold-adjustments`，未丢失该任务改动。
- 回滚点：二进制 `/www/.xuanmanager/backups/xuanmanager.20261221-1315-clubgold-rollback`；前端 `/www/.xuanmanager/backups/web.previous-clubgold-20261221-1315`（并发任务 13:08 版本）。回滚：`bash /www/.xuanmanager/stop.sh` → 还原两者 → `bash /www/.xuanmanager/start.sh`。
- 已清理暂存目录 `/www/.xuanmanager/incoming-clubgold-20261221-1315` 与远程探针。

## 未验证 / 下一步

- 未做管理员登录态浏览器实点，按生产安全约束未对真实玩家执行上/下分写操作；请管理员刷新后台进入「玩家管理」，选测试玩家点击「上下分」，先用小额上分/下分核对：玩家俱乐部积分、可选盟主额度同步、Toast 告警、玩家管理列表积分刷新及审计记录。
- 旧 `/balance-adjustments` 仍保留后端兼容但列表不再使用；不恢复旧的平台金币上下分入口。
- 本次源码未提交、未推送；Git 提交和推送由用户明确触发。
