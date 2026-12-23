# 2026-12-23 俱乐部全量玩家/代理列表头像改走批量查询

- 现象：`查询_俱乐部_所有_玩家` / `查询_俱乐部_所有_代理` 结果渲染后，每一行都触发一次 `查询_用户_头像`（`panelBossPlayerInfo.QueueRowAvatar` → `BindRowAvatar` → `ImageManager.BindPlayerListAvatar` → `AddWaitFreshImage2Catch` 单查），列表大或翻页频繁时瞬间大量单查导致断网。
- 修改 `assets/scripts/UI/panelBossPlayerInfo.ts`：
  - `FillPlayerListRow` / `FillAgentListRow` 不再进本地 60ms 节流队列 `QueueRowAvatar`，改为直接 `BindRowAvatar(row, id)`；
  - `BindRowAvatar` 改用 `ImageManager.getInstance().BindBatchListAvatar(id, sprite)`（内部 `查询_用户_头像_批量`：50ms 去抖合并同一帧渲染的整页 ID → 每片最多 100 个 → 串行发送，失败两次后才退回单查）；
  - 删除已无用的 `avatarQueue` / `avatarTimer` / `QueueRowAvatar` / `DrainRowAvatar` / `ClearRowAvatarQueue` 及两处调用；
  - 保留其余单头像一个/少量入口不变：玩家信息单人（~667）、代理链列表（~1473）、分组内成员（~3156）仍是 `BindPlayerListAvatar`。
- 验证：TS 语法解析 0 诊断；`build/jsb-link` 编译产物仍含 `QueueRowAvatar`（旧逻辑），需 Creator 重新构建 JS 并生成/上传新热更版本后生效。
- 未改服务端；未提交、未推送。
