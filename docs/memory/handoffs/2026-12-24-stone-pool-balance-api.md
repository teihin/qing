# 2026-12-24 钻石池余额改走专用同步查询接口

- 目录/分支：`/Volumes/SSD/qing`，`codex/club-ui`；保留同工作区其它并发未提交改动（`drh8.fire`、manifest、文档）；本轮仅改 `assets/scripts/UI/panelMain.ts` 和记忆文档，未提交/未构建热更。
- 依据：`服务器文档整理/俱乐部积分与额度方案-客户端接口文档.md` v2.20（2026-12-24）§11.6 `查询_俱乐部_钻石池余额`。

## 文档口径

- 请求 `{"header":"查询_俱乐部_钻石池余额","club_id":"...","context":"..."}`，`reqHallCommand(...,"P@"+context)`。
- `onHallCommand(0x200)` 同步 `result={club_id,owner_stone}`，无新增推送；`owner_stone` 整数单位「个」，`0` 是真实余额，不要除100。
- 仅管理者可查；无权返回 GC_FAILED+无权访问，代理树未加载返回 GC_FAILED+「代理数据加载中，请稍后重试」，失败不能当余额0。

## 客户端修改

- `panelMain.RequestClubStonePool` 不再发 `查询_俱乐部_钻石流水`（原 count=100/page=0 探针），改发 `查询_俱乐部_钻石池余额`，只带 club_id/context，保持原有入口/15秒节流/My页30秒轮询调用方。
- 新增 `clubStonePoolBalanceContexts[clubId]` 记录每个俱乐部在途 context；成功回包校验 result.club_id 与 context 俱乐部一致、context 属于最新在途请求，才写 `clubStonePools[clubId]=Math.max(0,Math.trunc(Number(owner_stone)))` 并调用 `clubManagement.Refresh()` 更新我的资料卡/成员弹窗的钻石池数字。
- `HandleClubHallCommand` 的 `club:stone:pool:` 分支由旧 OnClubStoneWater 兼容改为调用 `OnClubStonePoolBalance(response.result, context)`；nCode非0x200时只清对应在途标记，保留旧缓存，不清零。
- 清理已废弃 `clubStonePoolRequestClubId` 字段。`OnClubStoneWater` 仍保留为独立「钻石池消耗」流水页推送的被动兼容（校验当前俱乐部/群主），不再承担余额请求配对。
- 「钻石池消耗」独立页的流水查询 `panelStonePoolCost.ts` 未改；流水接口仍用于真正的明细列表。

## 验证

- `panelMain.ts` TS `transpileModule` 0 诊断；`git diff --check` 通过。
- Node VM mock 通过：请求 header 为 `查询_俱乐部_钻石池余额`，只含 club_id/context、无 count/page，context 为 `club:stone:pool:<id>:<ts>`；同步回包 `owner_stone=0` 正确写0并刷新，`"90000"` 正确写90000；GC_FAILED加载中保留旧余额123；迟到context/错误club_id被忽略；4次请求全部是专用余额命令。
- 未真机/Creator 构建、未对线上游戏服发真实查询；需服务端已部署v2.20接口并热更客户端后验证。
