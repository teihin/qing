# 2026-12-22 俱乐部成员清理（长期不活跃账号）

## 目标

后台增加「俱乐部成员清理」：在联盟管理 / 俱乐部管理点击对应入口，按未登录天数（默认超过 3 天）筛选成员，第一类疑似无效账号可勾选或一键踢出，第二类有游戏记录或有积分的账号单独列出供客服排查，并可搜索任意账号踢出俱乐部；成员有积分、额度或钻石时确认框提示将被清空。

## 后端改动

- 新增 `XuanManager/server/internal/api/club_member_cleanup.go`，新增路由（`server.go`）：
  - `GET /api/game/clubs/{clubId}/member-cleanup?days=3`（`game.club.view`）
  - `GET /api/game/unions/{unionId}/member-cleanup?days=3`（`game.union.view`）
  - `GET /api/game/clubs/{clubId}/member-cleanup/search?keyword=`（`game.club.view`）
  - `POST /api/game/clubs/{clubId}/member-cleanup/kick`（`game.club.member_kick`，带 CSRF 校验）
- 口径：最后登录 `kbe_accountinfos.lasttime`（与玩家管理页同源）；游戏记录 `usr_paipu_log` 是否存在该玩家记录；俱乐部积分 `sm_club_gold / sm_club_gold2`（按 `club_mode` 取列，复用 `clubMemberGoldBalance`）；额度 `club_agent_info.quota`（分）；钻石 `tbl_Account.sm_stone`。
- 分类（默认 `days=3`，可调 1..3650）：第一类 = 超过 N 天未登录（从未登录也算）且无游戏记录且俱乐部积分为 0；第二类 = 超过 N 天未登录且（有游戏记录 或 积分非 0）。群主、仍有下级代理的成员标记 `kickable=false` 并给出原因。
- 踢出流程（逐个）：复核成员资格与可踢出 → `修改_俱乐部_成员_积分` 设为 0 并回读确认 → 有钻石则 `异步_增加_玩家_钻石` 负数扣为 0 并回读 → `删除_俱乐部_玩家` → 回读成员资格确认。任何一步失败会尝试把已清空的积分 / 钻石恢复原值，并在返回消息中告知。
- 单次请求最多处理 30 人（后台 HTTP 写超时 30s）；`mode=selected` 按 `userIds` 踢出，`mode=category1` 由服务端按 `days` 重算第一类可清理账号。
- 新增迁移 `XuanManager/server/migrations/087_club_member_cleanup.sql`：新增权限 `game.club.member_kick`（module 54 / id 5847），默认授予 `role_id=1`（超级管理员）；读权限沿用 `game.club.view` / `game.union.view`。
- 新增测试 `club_member_cleanup_test.go`：分类与统计、踢出前清积分+清钻石、踢出被拒时回滚、群主 / 有下级代理拦截、`confirm` 必填、分类边界（从未登录、积分非 0、恰好 3 天）。

## 前端改动

- 新增 `XuanManager/web/src/components/ClubMemberCleanupModal.tsx`：支持俱乐部 / 联盟两种 scope；顶部汇总（总成员 / 超期未登录 / 第一类 / 第二类）、未登录天数输入默认 3、第一类表格（勾选 / 全选 / 「踢出所选」/「一键踢出第一类」）、第二类表格（单列在后面供排查）、搜索任意账号（仅俱乐部维度，按玩家 ID / 昵称 / 登录账号，搜到非本俱乐部账号时列出其当前俱乐部）、确认框（逐人列出会清空的积分 / 额度 / 钻石）、踢出结果列表、批量进度；每批最多 30 人依次提交。
- `ClubsPage.tsx`：俱乐部行新增「成员清理」按钮；「成员详情」弹窗新增「成员清理」按钮；从联盟页带 `cleanup=1` 进入时显示提示条并高亮按钮。
- `UnionsPage.tsx`：联盟行新增「成员清理」按钮，打开联盟维度弹窗（可按俱乐部过滤，显示各俱乐部超期人数）。
- `types.ts` 新增 `ClubMemberCleanup*` 类型；`styles.css` 新增 `.club-cleanup*` 样式。

## 验证

- 后端：`go test ./... -count=1` 全绿（api / config / realtime / regattest / regsecure / security）。
- 前端：`npx tsc --noEmit`、`npm run build` 通过；改动文件 ESLint 无输出。
- 真实游戏库只读核对：club 444477 查询返回 145 个成员，字段类型与扫描一致；未做任何真实踢出 / 清分 / 清钻写操作。
- 游戏服命令通道只读探测：用不存在的 user_id 调 `删除_俱乐部_玩家` 返回 `ret_code 512`（未产生副作用）；`修改_俱乐部_成员_积分` 返回 1280 异步。
- 已部署到线上（2026-12-22 19:02:16）；未做浏览器实际点击；未在真实玩家上执行踢出；真实效果需用测试俱乐部验证。

## 部署（2026-12-22 19:02 已执行）

- 服务端二进制：Linux amd64 静态 ELF，17,692,487 B，sha256 `b59519c083ee1707e8b089ec7e5668eeabe89d86ef959b2c5ca133e1c29a3823`；线上 `bin/xuanmanager` 哈希一致。
- 前端：`web/index.html` 引用 `assets/index-CcZJiuiH.js`（1,229,404 B），bundle 含「成员清理」与 `member-cleanup`。
- 进程：supervisor 2199 / xuanmanager 2206，启动 2026-12-22 19:02:16；`8891/api/health` 200；Caddy `http://127.0.0.1:28800/xuanmanager/` 200，JS 200，清理接口未登录 401。
- 迁移：`087_club_member_cleanup.sql` 已应用（19:02:16）；`mgr_permission` 5847 `game.club.member_kick`（module 54，enabled）；`mgr_role_permission` 已授予 role 1。
- 回滚点：`backups/xuanmanager.20261222-190213-clubcleanup-rollback`、`backups/web.previous-clubcleanup-20261222-190213`；回滚：`bash stop.sh` → 还原两者 → `bash start.sh`。
- 已清理上传暂存目录 `incoming-clubcleanup-20261222` 与远程探针脚本。

## 注意 / 风险

- 真实踢出会清空成员在俱乐部的积分、额度（退回上级）与钻石，不可恢复；确认框里逐人提示。
- `修改_俱乐部_成员_积分` 在目标处于房间内会被游戏服拒绝（`玩家在房间内，不能修改俱乐部积分！`），此时后端中止且不清钻石、不踢出。
- `删除_俱乐部_玩家` 在目标还有下级代理或未清积分时会被游戏服拒绝，后端已做预检（下级代理 / 积分）并原样返回游戏服错误。
- 踢出成功后如果玩家端仍在俱乐部界面，需要重新登录 / 刷新才能看到变化（游戏服推送口径未改）。
- 本次改动未提交、未推送（部署的是工作区构建的二进制）。
- 2026-12-22 19:08 前端微调：俱乐部/联盟行内「成员清理」按钮文字改为红色（`.club-cleanup-entry`），详情弹窗按钮沿用 danger 红色；仅更新 web 静态资源（`index-Bz2pGfs8.js`/新 CSS），备份 `backups/web.previous-clubcleanup-red-20261222-190818`。
