# 2026-12-05 账号日志右侧「全桌牌」窗（当局 + 下一局预测）

## 目录 / 分支

- `/Volumes/SSD/qing/XuanManager`（agent-client / web），正式服 `/www/.xuanmanager`。

## 目标

账号日志界面右边加一栏，显示本局全桌每个人的牌，以及下一局每个人的牌，牌面用图，便于核对配牌换到了什么。

## 改动文件

- `web/src/pages/automation/AutomationAccountCards.tsx`（新）
  - `AccountCardsPanel({ robotId, account })`，4 秒拉 `GET /api/automation/robots/{id}/table`。
  - 上块「当局」：`table.seats` 按座位排序，`hand` 渲染牌面图；下块「下一局」：用 `table.nextOrder` + 庄家起座位升序还原每家 4 张（`deck[k*N + i]`，与 `predictNextHand` 同规则）。
  - `deckSpent`：若预测手牌与本局手牌完全一致，说明这副 next_order 已在本局用掉，显示「还没下发」而不是错的预测。
- `web/src/pages/automation/AutomationWorkerConsole.tsx`：三栏布局接入该面板，`robotId` 取自 `log-accounts` 返回的账号机器人。
- `web/src/styles.css`：`.automation-cards*` / `.automation-card-face`，三栏 `200px / 1fr / 300px`，1180px 以下自动换行。
- `web/src/assets/cards/*.png`（新，55 张）：从 `assets/resources/pk2/{type}_{num}a.png` 与 `zuotype/牌背0.png` 复制，
  用 `import.meta.glob(..., { query: "?url" })` 打进 Vite 资源管线，输出 `/assets/<牌>-<hash>.png`。
  **不要放 `public/cards` 用裸路径**：正式服入口只代理 `/assets`，`/cards/…` 会被 SPA 兜底成 `index.html`（200 + html），浏览器一律显示破图。
- `agent-client/client.js`：`emitTableState` 的 payload 增报 `nextOrder`（整副下一局顺序）与 `banker`，并计入去重签名。

## 验证

- `npm run build`（含 `tsc -b`）通过；`node --check client.js` 通过；正式服 `node --check` 通过。
- 正式服 `web/cards` 55 张、`/cards/2_11.png` 200、`/` 200。
- 数据库最新 TableState payload 已含 `nextOrder`（32 张）与 `banker`（4 个机器人都有）。
- 用真实 payload 跑映射：4 人 × 4 张各不重复（16 张取自 32 张牌堆），与 `predictNextHand` 一致。
- 12-05 00:17 重启 srv-01/srv-02 两个 `xuanagent`，4 个账号 50 秒内全部恢复输出。

## 备份

- 正式服：`web.prev-cards-12050016/`、`web.prev-cards2-*/`、`web-backup-cards-12050016.tgz`、`agent-client/client.js.bak-cards-12050016`。

## 名次与意图（12-05 追加）

- `web/src/pages/automation/handRank.ts`（新）：把 `agent-client/strategy.js` 的 `NAME_CONFIG/NAME_FEN/SINGLE_FEN/bestSplit` 原样移植，
  四种拆法取「大门最大的那门」定强度，`score = 大门分*100 + 小门分*10 + 单牌分`；并列取同名次。
- 面板：表头显示本局意图（争赢/争输/常规，来自 `TableState.intent`）；「当局」「下一局」两栏各自算全桌名次，
  标题写「本局手牌：天杠 · 全桌第 1/4 大」，每个人名后带「第 N 大」。
- 交叉验证：拿真实 payload 用 `node --experimental-strip-types` 跑本 TS 与 `strategy.js` 的 `bestSplit`，四人结果完全一致
  （天杠 11 / 9点 9·低6 / 9点 9·低3 / 7点 7）。

## 踩坑

- 重启节点时 stdout **必须**追加到 `logs/local-worker-<节点>.log`（`>> ... 2>&1`）。第一次重启误指到 `agent-srv-0X.out`，
  进程正常但后台「账号日志」读不到新行，重新按原方式重启才恢复。

## 未完成 / 注意

- 下一局预测依赖 `next_order` 的座位轮转假设；换人/换庄后要等下一次「查询_房间_游戏_信息」刷新。
- 牌面固定用 `a` 版本；`b`/`d` 是客户端另一套牌面皮肤，未接。
- 未做浏览器实际点选验收（后台需登录），仅接口与构建验证。

## 2026-12-05 01:12 新增：最近 10 局输赢 / 意图

- 后端 `GET /api/automation/robots/{id}/table` 响应新增 `rounds`：
  读 `mgr_automation_worker_event` 最近 10 条 `GameSettled`，返回
  `{round, delta, net, intent, reason, at}`；没有 TableState 时也返回。
  实现见 `server/internal/api/automation_workers.go` 的 `queryRobotRecentRounds`。
- 前端「全桌牌」在「下一局」下面新增「最近 10 局」：两列小表，显示局号、争赢/争输/常规、
  本局输赢（正数绿色、负数红色），随面板 4 秒刷新。
- 部署：`bin/xuanmanager` sha `e08720a7…`（备份 `bin/xuanmanager.bak-rounds-1205-0111`）、
  `web/` 新构建（备份 `web-backup-rounds-1205-0111.tgz`，旧目录 `web.prev-rounds-1205-0111/`）；
  supervisor 已拉起新二进制，health 200，两个 agent 已重连。
- 验证：DB 最近 10 条 `GameSettled` 的局号/输赢/意图完整；线上 `web/assets` 已含「最近 10 局」文案。
  浏览器需强刷（Ctrl+Shift+R）加载新前端。

## 2026-12-05 01:25 未参局时不展示全桌牌

- **问题**：机器人只是留座/观战、没进当前局时，面板仍显示上一局的座位和手牌，不是当前局的数据。
- **客户端判断口径**（按用户要求直接看状态，不绕参局名单）：
  1. 自己不在 PlayerList、或 `status` 是 `leave/init` → 未参局；
  2. 自己的留座倒计时 `site_countdown > 0` → 已结算等重新带入，未参局；
  3. 本局没有收到发牌/手牌消息（`plannedRound !== roomRound`）→ 留座/观众，未参局。
  参局的人一定有本局消息；拿到本局手牌时把 `site_countdown` 清零，避免旧倒计时误伤。
  `TableState` 新增 `inRound`。
- **前端**：`inRound === false` 时头部显示「未参局」，隐藏「当局 / 下一局」两块手牌，
  提示「本局未参局（留座/观战），全桌牌不是当前局的，已隐藏」；「最近 10 局」仍然显示。
- **部署**：`client.js` sha `a95ce957…`（备份 `client.js.bak-inround3-1205-0128`；
  中间版备份 `client.js.bak-inround-1205-0121`、`client.js.bak-inround2-1205-0124`），
  srv-01/srv-02 已重启；`web/` 新构建（备份 `web-backup-inround-1205-0119.tgz`，
  旧目录 `web.prev-inround-1205-0119/`）。
- **验证**：参局中的 4 台机器人最新快照均为 `inRound: true`、`status=running`；
  留座/不在本局时会因 `leave`、`site_countdown>0` 或没有本局消息而变成 `false`，面板隐藏手牌。
  浏览器需强刷。

## 2026-12-05 01:35 确认发牌顺序：庄家起、按座位升序（不换位）

- 用户反馈「下一局显示的牌不是下一局自己的牌」。
- 用连续对局反查实际「座位 → `next_order` 组号」：4 台机器人 × 6 次轮转，**庄家永远拿第 1 组**，
  其余按座位号升序绕圈（8 号下一位是 0 号）：
  - 庄 0：0→组0，1→组1，2→组2，3→组3
  - 庄 1：1→组0，2→组1，3→组2，0→组3
  - 庄 2：2→组0，3→组1，0→组2，1→组3
  - 庄 3：3→组0，0→组1，1→组2，2→组3
- 之前把某两局看成「庄家下家起」，是那两局同时有 `click=1`（争赢）和 `click=8`（争输）配牌，
  服务端把整桌手牌重排了；**发牌顺序本身没有错位**。已回滚错误的方向猜测。
- 结论：下一局面板是「没人配牌时的原始发牌」；**任何人配牌/换牌、换人或换庄，实际手牌都会不同**。
  面板文案已改为「原始发牌」，并在有下一局配牌申请时提示「实际手牌会按配牌变化」。
- 部署：`client.js` sha `ee97b758…`（备份 `client.js.bak-orderrevert-1205-0135`），
  srv-01/srv-02 已重启；`web/` 新构建（备份 `web-backup-orderfix-1205-0135.tgz`，
  旧目录 `web.prev-orderfix-1205-0135/`）。

## 2026-12-05 01:00 修复：自己只显示 2 张牌

- **现象**：当局里其他人都显示 4 张，自己只有 2 张，还提示「自己只有 2 张（还没搓牌）」。
- **根因**：`seatsCurrent()` 对自己固定用 `seat.hand`（本地 `state.hand`，看牌阶段只有 2 张真牌），
  把 `RoomGameInfo.take_pai` 里的完整 4 张覆盖掉了。`take_pai` 实测含自己 4 张。
- **改法**：新增 `realCardCount()`（`[0,0]` 暗牌占位不算）；
  `seatsCurrent()` 和 `seatsFromRoomInfo()` 改为「按真牌张数取更全的一份」，平手用本地（摸到活牌时本地更多）。
- **部署**：正式服 `client.js` 已替换（sha `808ddb1b…`），00:59 备份 `client.js.bak-cardmerge-1205-0059`，
  srv-01/srv-02 已重启，4 个客户端 01:00:19 加载新文件。
- **验证**：直查 `mgr_automation_worker_event` 最新 TableState，worker003/worker005 当局自己均为 4 张真牌。
