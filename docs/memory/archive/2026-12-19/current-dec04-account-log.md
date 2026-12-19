# 归档：2026-12-04 账号日志 / 投放树补漏

## 2026-12-04 账号日志 / 投放树补漏

- 节点详情新增「账号日志」：按账号切控制台原文（`logs/local-worker-<节点>.log`），3 秒刷新、搜索高亮+跳转；
  接口 `workers/{id}/log-accounts|account-log`，只读本机文件。见[`交接`](handoffs/2026-12-04-worker-account-logs.md)。
- 投放树：搜邀请码/编号/名称平铺命中俱乐部；`__indep__` 改列无联盟俱乐部，不再查线上恒空的盟主表。
  已上正式服（23:28/23:46），需强刷。见[`交接`](handoffs/2026-12-04-deploy-club-tree-indep.md)。
- 搜索：搜索中冻结 3 秒轮询，刷新锚回命中原文，`↑/↓` 切换。
- 日志右侧「全桌牌」：当局手牌 + 下一局预测（`next_order` 按庄家起每人 4 张），牌面走 `/assets` 的 `pk2`，并标意图与名次；
  `client.js` 的 TableState 增报 `nextOrder`/`banker`，12-05 00:17 重启节点生效。见[`交接`](handoffs/2026-12-05-account-cards-panel.md)。
- 修「全桌牌」自己只显示 2 张：按真牌张数取更全的一份，已上正式服。
