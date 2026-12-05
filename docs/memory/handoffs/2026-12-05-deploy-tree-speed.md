# 2026-12-05 投放弹窗联盟树：加载慢 + 盟主被吞成空

## 目录 / 分支

- `/Volumes/SSD/qing/XuanManager`（`codex/club-ui`，未提交）。
- 正式服 `/www/.xuanmanager`。

## 现象

投放机器人弹窗里，联盟展开非常慢（一直「读取中…」），加载结束后有的联盟显示
「这个联盟下没有可投放的盟主」，但库里实际有盟主（观潮洺 15 个 leader，带邀请码）。

## 根因

`queryDeployLeaderNodes` 给每个盟主做 3 个邀请码相关子查询：

```sql
(SELECT invite_code FROM kbedm.club_invite_code_info
 WHERE user_guuid = m.agent_id AND status='used' ORDER BY id DESC LIMIT 1)
```

`club_invite_code_info` 线上约 90 万行，`user_guuid` 没有前导索引（只有 `club_guuid,user_guuid`），
15 个盟主实测 **8.5 秒**；前端请求超时后 `catch(() => [])` 把错误吞成空列表，
看起来就像「这个联盟下没有可投放的盟主」。

## 修复

- 后端 `automation_deploy.go` 新增 `deployInviteIndex`：
  - 一次查出所有 `status='used'` 的邀请码（实测 153 条，1.8ms），在内存里建 `按俱乐部 / 按成员 / 成员+俱乐部` 三个索引；
  - 盟主 / 代理 / 俱乐部节点不再逐行做相关子查询，改从内存索引取码。
  - 优化后盟主查询 15 条 **2.9ms**（原来 8.5s）。
- 前端 `AutomationDeployPage.tsx` 俱乐部树：
  - 不再 `Promise.all` 等所有联盟一起返回；根节点先显示，每个联盟单独拉盟主、谁先回来先显示；
  - 请求失败不再吞成空列表，显示「读取失败：…（点此重试）」，点一下重试；
  - 只有真正空结果才显示「这个联盟下没有可投放的盟主」。

## 部署

- 后端 `bin/xuanmanager` sha `fcc33249…`（备份 `bin/xuanmanager.bak-treespeed-1205-0155`），
  supervisor 已拉起，health 200。
- 前端 `web/assets/index-BiMgA5bP.js`（备份 `web-backup-treespeed-1205-0155.tgz`，
  旧目录 `web.prev-treespeed-1205-0155/`），已命中「读取失败」重试文案。
- 浏览器需强刷（Ctrl+Shift+R）。

## 验证

- SQL 实测：邀请码索引 153 行 1.8ms；观潮洺盟主 15 行 2.9ms（旧版 8.5s）。
- **待主人实测**：打开投放机器人，观潮洺应立即展开出 15 个盟主；扯旋联盟没有盟主数据，显示空提示是正常的。

## 2026-12-05 02:00 树里只显示邀请码

- 用户要求：树节点只显示邀请码，不再显示俱乐部 ID / 成员 ID。
- 后端 `deployTreeNode.Subtitle` 调整：
  - 盟主：`盟主`（去掉成员 ID）；
  - 代理/合伙人：只留角色名（去掉成员 ID）；
  - 成员名下俱乐部：不再拼 `邀请码 · 俱乐部ID`，只靠名称 + 邀请码；
  - 独立俱乐部/联盟俱乐部：`独立俱乐部` / `XX 联盟`（去掉俱乐部 ID）。
- 部署：`bin/xuanmanager` sha `112dfd25…`（备份 `bin/xuanmanager.bak-treeid-1205-0200`），health 200。
  前端无需重构建，刷新投放弹窗即可。

## 2026-12-05 02:05 联盟没有盟主记录时回退列俱乐部

- 「扯旋联盟」在 `mgr_agent_reward_member` 里没有 leader 行，但游戏库有俱乐部「扯旋俱乐部」
  （540879，used 邀请码 557864），所以树展开会误显示「没有可投放的盟主」。
- `level=leaders` 现在先查盟主，再按 `union_id` 查该联盟下「已启用 + 有 used 邀请码」的俱乐部，
  按 `club_id` 去重后补进树；有盟主的联盟不会重复，只有俱乐部的联盟也能直接选。
- 部署：`bin/xuanmanager` sha `c200c8bf…`（备份 `bin/xuanmanager.bak-unionfallback-1205-0205`），health 200。
