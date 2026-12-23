# 2026-12-23 后台玩家管理：俱乐部角色展示 + 代理整线积分（已部署）

## 目标与口径

- 根工作区 `/Volumes/SSD/qing`，`codex/club-ui`。需求按「列表展示该玩家在各俱乐部的角色；若其身份为代理，操作菜单新增『整线积分』按钮，弹窗查询本人 + 本人以下全部层级成员的积分总和（包含本人）」实现。
- 角色口径与玩家详情/俱乐部成员列表 `readClubMembers` 一致：`sm_club_make`/`sm_club_make2` 含该俱乐部 → 群主 `owner`；否则 `club_agent_info.status='used'` 且 `club_invite_code_info.status='used'` → 代理 `agent`；其余 → 成员 `member`。
- 整线积分 = 该玩家在该俱乐部当前角色为 `agent` 时，沿成员 `upperId`（`club_agent_info.upper_guuid`）向下递归汇总本人及所有层级下级的当前俱乐部积分（`readClubMembers` 的 `ClubGold`，按 `club_mode=2/3` 取二套 `sm_club_gold2`）；缺积分记录按 0，计数值可为负；用 visited 防止脏数据成环重复累加。返回 `selfPoints + downlinePoints = totalPoints`，`downlineCount` 仅下属人数。

## 代码改动（未提交）

- `XuanManager/server/internal/api/player_clubs.go`：`playerClubSummary` 增 `role`/`roleLabel`；`attachPlayerClubs` 批量加载 `clubAgentRelations`（每俱乐部一次），为列表每个俱乐部胶囊补角色，与详情口径一致。
- `XuanManager/server/internal/api/player_line_points.go`（新增）：`summarizeAgentLinePoints(members, agentID)` 纯函数（含本人、仅代理、全层级、nil 积分按0、负分、成环保护）；`handleGetPlayerLinePoints` / `loadPlayerLinePoints` 返回该玩家在所有启用且当前为代理的俱乐部的汇总：`{items:[{clubId,clubName,role,roleLabel,selfPoints,downlinePoints,totalPoints,downlineCount}]}`。非代理返回 `items: []`。
- `XuanManager/server/internal/api/server.go`：新增只读路由 `GET /api/game/players/{playerId}/line-points`，权限沿用 `game.player.view`。
- `XuanManager/server/internal/api/player_line_points_test.go`（新增）：覆盖本人+全部层级/缺记录/负数排除旁支、仅本人无下级、非代理/不存在/空ID拒绝、成环只计一次与自引用隔离。
- `XuanManager/web/src/types.ts`：`PlayerClubRef` 加 `role`/`roleLabel`；新增 `PlayerLinePointsSummary`。
- `XuanManager/web/src/pages/PlayersPage.tsx`：列表「所在俱乐部」每个胶囊显示角色标签（群主/代理/成员）+ 名称 + 金币；只有 `player.clubs.some(club => club.role === 'agent')` 的行在操作菜单显示「整线积分」；新增 `PlayerLinePointsModal`，打开调用新接口，显示每俱乐部「整线积分（含自己）」及 `自己 + 下级 N 人 = 整线合计` 拆解，支持重试/重新查询、加载/空态/错误态，并写明口径。
- `XuanManager/web/src/styles.css`：新增 `.club-chip__role` 角色色标与 `.line-points-*` 弹窗/公式/移动端样式。

## 验证

- 后端：`gofmt`；`go test ./...` 全绿（含新增单测）。
- 前端：改动文件 ESLint 通过；`npm run build` 通过（仅既有大 chunk 警告）。产物 `dist/index.html` 580 B sha256 `4ba7fa8f…`；`dist/assets/index-Dgw3Jn5y.js` 1,235,702 B sha256 `9ea27340…`；`dist/assets/index-CpLlhe0z.css` 300,332 B sha256 `1d60280f…`；bundle 命中 `line-points`、`整线积分（含自己）`、`重新查询`。
- Linux amd64 静态二进制（`GOOS=linux GOARCH=amd64 CGO_ENABLED=0 go build -trimpath -ldflags='-s -w' ./cmd/xuanmanager`）12,918,968 B sha256 `baf69e6a9e921e7fbc1adb80e3ef0eb10c9595fc915cc68cab717b1ff6a95aad`。
- 正式库只读探针（临时 `internal/api` 测试二进制，运行后已删除源码与远程二进制）：验证 3 个有下级的活跃代理；样例俱乐部 `678565`：`selfPoints=64325`、`downlinePoints=1205058`、`totalPoints=1269383`、`downlineCount=7`，等式及含本人正确。未写任何业务数据。

## 正式部署与验收（2026-12-23 15:17:29，服务器本地时间）

- 目标正式服 `8.153.70.197`，部署根 `/www/.xuanmanager`（SSH client_update）。
- 线上 `bin/xuanmanager` sha256 `baf69e6a…` 与本地一致；`web/index.html`、`web/assets/index-Dgw3Jn5y.js`、`web/assets/index-CpLlhe0z.css` 哈希/大小均与本地一致。
- 进程：单 supervisor pid 28880 + 单 `/www/.xuanmanager/bin/xuanmanager` pid 28887，启动于 15:17:29；`/api/health` 200；Caddy `http://127.0.0.1:28800/xuanmanager/` 200 且引用新 JS/CSS，两资源 200；新 JS 公网本地回环命中 `整线积分（含自己）` 1 次、`line-points` 5 次；二进制 `strings` 含新路由。
- 新路由未登录 401（路由已注册且鉴权生效）；日志 `XuanManager started address=127.0.0.1:8891`、carousel worker started。
- 回滚点：`/www/.xuanmanager/backups/xuanmanager.20261223-1518-aglinepoints-rollback`（旧 sha256 `3603475b…`，12,906,680 B）；`/www/.xuanmanager/backups/web.previous-aglinepoints-20261223-1518`。回滚：`bash stop.sh` → 还原二进制与 web → `bash start.sh`。`incoming-20261223-1518-aglinepoints` 与临时探针已清理。

## 说明 / 未验证

- 未做管理员登录态浏览器的视觉点击验收；线上实际数据已通过只读服务层探针验证，页面资源/Caddy/路由鉴权/进程健康均在线验证。请管理员刷新 `/xuanmanager/` 后进入玩家管理确认角色标签、代理行「整线积分」按钮与弹窗显示（这是只读查询，无写操作）。
- 本次只读查询沿用 `game.player.view`，未新增迁移或权限；未提交/未推送（工作区同时存在并发任务修改的 `assets/resources/*.manifest`，与本任务无关，未触碰）。
