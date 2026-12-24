# 2026-12-24 启动客户端俱乐部信息/联盟额度/排行榜哈希重复请求排查

- 目录/分支：`/Volumes/SSD/qing`，`codex/club-ui`；本轮只改 `assets/scripts/UI/panelMain.ts`，未提交/未部署/未热更。
- 用户日志是 `kbengine.js` 的 C->S 调试输出，不是网络错误；反复出现的请求为 `查询_俱乐部_信息`、`排行榜_联盟_774134` 哈希、`查询_联盟_额度`，首轮还有一次 `是否启用俱乐部额度` 哈希和 `查询_俱乐部_代理_申请`。

## 原因（代码链路）

- KBE 登录/重连下发账号关系属性时，`set_club_join`、`set_club_make`、`set_club_manage`、`set_union_manage` 分别触发 `panelMain.OnClubMembershipChanged()`（`kbengine.js` 1926-1952）。
- 旧实现每收到一条属性都同步清空 `clubAgentInfo / clubInfoAsked / clubUnionStatus / clubUnionAsked / ...`，并强制执行：`RequestClubInfo`（俱乐部信息）、`RefreshLeaderboardEntry(true)`（排行榜哈希，force绕过10秒节流）、`RefreshClubFinanceMenuVisibility`（额度总开关哈希，3秒节流故只出现一次）、`RefreshDiscoveryClubFunds(true)` + `RequestClubUnionStatus`（联盟额度）、`RefreshBadges`（首查在途去重故只出现一次）。因此同一登录突发内重复发多轮相同请求，日志看起来“一堆”。
- 另 `RefreshClubList(requestDetails=true)` 对无缓存俱乐部直接 `reqHallCommand(查询_俱乐部_信息)`，绕过5秒节流；连续推送/多入口会叠加重复。
- 结论：不是协议错误或永无限循环证据；是启动关系属性多回调导致的多余重复刷新放大。偶发的30秒周期请求来自原有红点/钻石池定时器，属正常维护。

## 修复（`assets/scripts/UI/panelMain.ts`）

- `OnClubMembershipChanged()` 改为 0.25 秒静默窗口去抖：字段 `clubMembershipRefreshPending` + 稳定箭头 `clubMembershipRefreshHandler`；每个属性到达时重排 `scheduleOnce(...,0.25)`，窗口结束只调一次 `ApplyClubMembershipChanged()`。
- 原完整刷新体改名为 `private ApplyClubMembershipChanged()`，清缓存、`ResolveLobbyEntryTab`、`ApplyPendingDefaultClub`、信息/状态/排行榜/红点/列表等逻辑全部保留且仅执行一次。
- `onDestroy()` 增加 `unschedule(clubMembershipRefreshHandler)`，避免销毁后回调。
- `RefreshClubList` 行内数据缺失时改用 `this.RequestClubInfo(id)`，统一纳入 `clubInfoAsked` 5秒节流。

## 验证与遗留

- `panelMain.ts` TypeScript `transpileModule` 0 诊断；`git diff --check` 通过。
- 源码核对：关系属性四路由仍注册同一防抖入口；旧直接请求俱乐部的行内 raw 调用已移除，仅保留手动进「我的」强制重取与统一节流补拉。
- 未在 Cocos Creator/真机复现日志次数、未构建热更；需要重新构建客户端后观察启动只刷一轮。若上线后仍持续重复，应结合带时间戳的完整日志（含 onEnable/断线重连记录）再判是否外部属性推送/重连循环。
