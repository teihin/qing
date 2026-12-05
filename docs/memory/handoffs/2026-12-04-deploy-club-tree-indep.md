# 投放弹窗「独立俱乐部（无联盟）」展开为空

日期：2026-12-04 · 状态：**已改、已构建、已部署正式服（8.153.70.197）**；浏览器需强刷

## 现象

投放机器人弹窗里在「选择俱乐部」输入邀请码 `115967`，树里只剩「独立俱乐部（无联盟）」一个节点；
点三角展开什么都没有。`logs/xuanmanager.log` 抓到原报文：

```
deploy club tree level=unions keyword=115967 count=1        ← 只剩虚拟根，没命中真俱乐部
deploy club tree level=leaders unionId=__indep__ count=0    ← 展开查盟主，永远 0
```

## 根因（两层）

1. 根节点带关键词时只按联盟名匹配，俱乐部名/编号/邀请码都没参与，搜邀请码必然 0 条；
   虚拟根 `__indep__` 还是无条件拼上去的，于是只剩它。
2. 展开 `__indep__` 走的是 `mgr_agent_reward_member` 的 `role='leader'`，
   线上一条无联盟的盟主记录都没有 —— 这个查询恒为空。

数据佐证（正式服）：`115967` 是**邀请码**，俱乐部是 `487987（A1test）`，`union_id` 为空、
`club_status='used'`；全服「有 used 邀请码 + 已启用 + 无联盟」的俱乐部只有 **3 个**
（`400845 测试砖石扣费`、`573183 淮口璇`、`487987 A1test`）。所以不是没数据，是查错了表/层级。

## 二次故障：搜到了但整棵树卡在「正在读取联盟…」

新加的「按关键词查盟主」用了相关 `EXISTS (… club_invite_code_info … invite_code LIKE '%kw%')`。
线上该表 90 万行（`used` 只有 153 条），MySQL 对 OR + 相关子查询退化成逐行全表扫描，
实测 **13.7 秒**，超过数据库读超时（日志 `packets.go read i/o timeout`），根节点请求 500，
前端就一直停在「正在读取联盟…」；同时把连接占满，连累其它联盟的展开也超时。

改成不带相关条件的 `IN (SELECT … WHERE status='used' AND invite_code LIKE ?)`，只扫 153 行，
实测 10ms。代价：盟主节点不再按「名下俱乐部名称」命中，但俱乐部节点本身会按名称命中、同样可点选。
第二次部署 23:33，health 200。

## 改法

后端 `internal/api/automation_deploy.go`（`handleDeployClubTree`）：

- 抽出 `queryDeployUnionNodes` / `queryDeployLeaderNodes` / `queryDeployClubNodes`；
  俱乐部节点统一从 `club_invite_code_info`（`status='used'`）倒查，一个俱乐部只出一条最新的码，
  要求 `club_guuid_info.club_status='used'`，按 scope 过滤 `union_id` 空/非空。
- 根节点带关键词：联盟 + 盟主 + 俱乐部三种平铺命中（邀请码/编号/名称），
  命中盟主的俱乐部不再重复出俱乐部节点；不带关键词才追加 `__indep__` 虚拟根。
- `level=leaders&unionId=__indep__` 改为直接列「无联盟的俱乐部」，不再查盟主表。
- `clubs` 分支补 `ClubID`（以前只有 `ID`，前端选中后拿不到 clubId）。

前端 `web/src/pages/automation/AutomationDeployPage.tsx`：

- 展开为空时按节点类型给文案（独立俱乐部 → 「没有可投放的独立俱乐部（要已启用且有可用邀请码）」），
  以前空数组被当成已加载，渲染成空白。
- 邀请码输入框改动时清掉已选俱乐部；从树上选的俱乐部不再被候选列表的同步 effect 清掉。

## 验证

- 正式库按新 SQL 实跑：`keyword=115967` 命中俱乐部 `487987（A1test）`；`__indep__` 返回 3 条。
- 正式服替换 `bin/xuanmanager` + `web/`（23:28，23:33 再替换一次修慢查询），health 200、index 200，
  二进制含 `deploy tree indep clubs`，`index.html` 指向新包 `index-I_CGVK9W.js`。
- 回滚点：`bin/xuanmanager.bak-tree-12042328`、`bin/xuanmanager.bak-treespeed-12042333`、`web-backup-tree-12042328.tgz`、`web.prev-tree-12042328/`。
- 未做：浏览器实际点选（需强刷后再点一次）、投放一次真实机器人。

## 遗留

- `club-tree` 不按 `automationScope` 过滤（改前就这样），受限账号能看到全量俱乐部名；
  投放时后端会拦（`FORBIDDEN`）。要收口需给树接口加 scope。
- 测试服 154.37.155.17 未同步这次改动。
