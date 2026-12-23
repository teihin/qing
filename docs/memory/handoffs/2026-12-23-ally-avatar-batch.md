# 2026-12-23 盟友管理头像改走批量接口

- 目录/分支：`/Volumes/SSD/qing`，`codex/club-ui`；保留同工作区另一任务的 `panelBossPlayerInfo` 等未提交改动，未提交/未推送。
- 问题：盟友管理大联盟会一次渲染很多俱乐部行，`ClubManagementView.fillUnionMemberRow` 逐行调用 `ImageManager.BindPlayerListAvatar` → `AddWaitFreshImage2Catch`，每个未缓存 ownerId 都发一条遗留单查 `查询_用户_头像`，列表人多时瞬间打满连接导致断网。
- 改动：
  - `assets/scripts/UI/ClubManagementView.ts`：`fillUnionMemberRow` 的 `item.ownerId` 头像绑定由 `BindPlayerListAvatar` 改为已有的批量入口 `BindBatchListAvatar`；盟友列表初次加载及 `ClubMyUnion`/`ClubUnionQuota` 推送重绘均走同一处。
  - `assets/scripts/logic/ImageManager.ts`：仅同步注释（批量入口由排行榜扩为排行榜/盟友管理等大列表共用）；批量实现沿用现有队列。
- 批量机制（核对现有代码）：`BindBatchListAvatar` 先把复用 Sprite 从旧等待列表摘除，已缓存直接本地设置；未缓存入 `mapID2ImageSave` 并 `QueueAvatarQuery`，`setWaitAvatarIDs`/`setSendingAvatarIDs` 去重，`setTimeout` 50ms 合并，`FlushAvatarQueries` 每片最多100个，回包 `OnHallCommand` 才发下一片（串行），`查询_用户_头像_批量` 回包按逐字回显 id 写缓存并回填；重复渲染同一ID不重复请求，全部命中缓存后不再发网络请求。
  - 请求形态：`reqHallCommand({"header":"查询_用户_头像_批量","user_ids":[...]}, "P@查询_用户_头像_批量")`，回包 `onHallCommand(0x200)` 的 `result.list[{id,photo}]`。仅改盟友管理的头像查询入口，俱乐部资料卡/成员列表等其它入口本轮不动；服务端接口无改动。
- 验证：
  - `ClubManagementView.ts`、`ImageManager.ts` 的 TS `transpileModule` 均 0 诊断。
  - Node VM mock `ImageManager` 压测：绑定250个不同 ownerId → 仅3次批量调用，长度 `[100,100,50]`，`singleCalls=0`，`maxInFlight=1`（串行）；请求在途时再次绑定同250个ID未新增调用；回包后缓存全部命中，重新绑定新 Sprite 只本地套头像、网络调用0，队列/在途集合清空。
- 未验证/下一步：未进 Cocos Creator 编译或真机实测、未出热更/部署；待真机打开大联盟盟友管理确认仅出现批量命令且不再断开。交接与接口依据：[用户头像查询-客户端接口文档](</Volumes/SSD/qing/服务器文档整理/用户头像查询-客户端接口文档.md>)。
