# 2026-12-23 是否启用俱乐部额度：客户端界面与后台功能联动

- 目录/分支：`/Volumes/SSD/qing`，`codex/club-ui`；保留同工作区其它未提交任务修改；未提交/推送，未部署/未构建客户端热更。
- 依赖已部署全局设置：`kbedm.usr_hash_info` / `hash_key=是否启用俱乐部额度` / `hash_content=1` 启用、`0` 停用；缺行/非法值默认启用。

## 客户端改动（Cocos TS）

- `assets/scripts/logic/ConfigManager.ts`：
  - 新增 `CLUB_QUOTA_ENABLED_HASH_KEY="是否启用俱乐部额度"`、`clubQuotaEnabled`（默认 `true`）、`IsClubQuotaEnabled()`、`RefreshClubQuotaEnabled(force=false)`（3 秒节流）。
  - `UpdateDefConfig()` 登录后拉取；`OnUserHashInfo` 的 context 命中键名时解析 1/0、true/false、on/off、yes/no、开/关、开启/关闭；非法值保留旧值；值变化触发 `KBEngine.Event.fire("ClubQuotaEnabledUpdated")`。
- `assets/scripts/UI/ClubManagementView.ts`：
  - 引入 ConfigManager；`openAllies()` 前补拉开关；`fillUnionMemberRow` 按 `IsClubQuotaEnabled()` 渲染。
  - 关闭时：隐藏行内 `管理拒绝`（减少额度）与 `管理同意`（增加额度）按钮；`盟友比例调整`（界面文案「调整比例」）保持显示并从 x=166 移到 x=0（y=-72）居中；`盟友额度` 隐藏但保留文本以便开关恢复时回显。
  - `syncDialogText` 关闭时不显示顶部/抬头的 `联盟池：xxx元`（盟友管理与入盟申请共用抬头均按开关抑制）；`applyUnionQuotaVisibility` 供已打开盟友列表就地刷新；`RefreshClubQuotaVisibility` 被事件调用时不重发网络列表请求。
  - 未改 Prefab/节点；使用现有节点运行期显隐与已有按钮坐标移动。
- `assets/scripts/UI/panelMain.ts`：
  - 注册 `ClubQuotaEnabledUpdated` → `OnClubQuotaEnabledUpdated`：刷新常用功能入口及已打开盟友管理。
  - `RefreshClubFinanceMenuVisibility` 开始处节流补拉开关；`CanViewQuotaGrantRecord` 最前检查开关，关闭时常用功能 `额度授权记录` 不显示，点击入口同函数守卫也不放行。

## 后台改动（XuanManager，本次源码尚未重新部署）

- `internal/api/global_settings.go`：新增 `clubQuotaEnabled(ctx)` 读取开关（缺行默认 true，读库失败返回错误）。
- `internal/api/players.go`：玩家列表响应新增 `clubQuotaEnabled`；`web/src/pages/PlayersPage.tsx` 据其传 `quotaEnabled` 给 `PlayerClubGoldModal`：关闭时隐藏「同步增加/扣除盟主额度」勾选项和额度同步说明，提交始终 `syncUnionQuota:false`，仍可上下分调整俱乐部积分。
- `internal/api/unions.go`：联盟列表响应新增 `clubQuotaEnabled`；`handleAdjustUnionQuota` 在任何写入/游戏服调用前读取开关，关闭返回 403 `CLUB_QUOTA_DISABLED`（错误文案：俱乐部额度已在全局设置中停用）；读取失败返回 500。`web/src/pages/UnionsPage.tsx` 关闭时隐藏行内「加额度 / 减额度」按钮和 `UnionQuotaModal`，页头/工具栏显示全局停用只读文案。`types.ts` 的 `UnionListResponse` 增加字段。
- `internal/api/service_gold.go`：`runClubMemberGoldChange` 在 `syncUnionQuota && delta!=0` 时读取全局开关；关闭则 `QuotaSyncSkipped=true`、不调用 `后台_授信_盟主_额度`，积分上下分照常成功。玩家管理上下分结果 `syncUnionQuota=false`、审计 `quotaSyncSkipped=true`；客服托管服务响应也返回 `quotaSyncSkipped` 并跳过同步。ChatTool 独立前端未改，旧客户端发 `syncUnionQuota:true` 时后端同样跳过额度同步。
- 后台其余额度字段（列表中的额度数值、统计合计等）保留只读展示；加减操作入口均已被上述开关控制。

## 验证

- 客户端：`ConfigManager.ts` / `ClubManagementView.ts` / `panelMain.ts` TS `transpileModule` 0 错误；`creator.d.ts` 语义检查 ConfigManager 0 错误（ClubManagementView 仍有既有声明合并/旧元组推断告警，新代码未新增类型问题）。
- Node VM 模拟客户端：默认启用；HASH `0` → 停用并触发事件；非法值保留旧值；`true`/`1`/`关闭` 解析正确；刷新请求含 `header=查询_哈希_信息,key=是否启用俱乐部额度,context=是否启用俱乐部额度` 且 3 秒节流；行关闭态增减按钮 false、俱乐部额度 false、调整比例坐标 `[0,-72]`，开启态恢复 `[166,-72]`；盟友/入盟抬头开启显示联盟池、关闭时不显示。
- 后端：`gofmt`；`go test ./...` 全绿；新增/更新单测证明全局关闭时：①玩家上下分 `syncUnionQuota:true` 仍成功改积分 600、额度同步调用 0、结果 `SyncUnionQuota=false`；②联盟池加额度请求返回 403 `CLUB_QUOTA_DISABLED`，未调用游戏服。
- 后台前端：`UnionsPage.tsx` / `PlayersPage.tsx` / `types.ts` ESLint 通过；`npm run build` 通过（新构建 JS 为 `index-ytTVPfM4.js`，仅本地 dist，未上传）。

## 正式部署与验收（2026-12-23 17:54:06 — 17:54:08，服务器本地时间）

- 本次用户授权「部署服务端」：已部署 XuanManager 后端二进制与后台前端到正式服 `8.153.70.197` `/www/.xuanmanager`；未构建/上传 Cocos 客户端热更。
- 后端：Linux amd64 静态二进制 12,947,640 B，sha256 `10658648e7f1e67be97b638610740c2fb90f7ac9e0029b8a477221502bd32db4`，线上与本地一致；进程新 supervisor pid `16637`、xuanmanager pid `16644`，启动于 17:54:06；日志 17:54:06.945 `XuanManager started address=127.0.0.1:8891`；`/api/health` 200。无新迁移。
- 后台前端：`web/index.html` sha256 `bfbd3611…`；`assets/index-ytTVPfM4.js` 1,242,271 B sha256 `0691b859…`；CSS `index-94Sd-tT_.css` 302,586 B sha256 `62acd362…`；Caddy 本地 `/xuanmanager/` 200 引用新 JS/CSS，资源均 200；新 bundle 命中 `clubQuotaEnabled`（2 次）、`全局设置已停用俱乐部额度`（2 次）、`club-gold-sync`。未登录 GET `/api/configuration/global-settings`、`/api/game/unions`、`/api/game/players` 均 401。
- 回滚点：后端 `/www/.xuanmanager/backups/xuanmanager.20261223-1754-quotalink-rollback`（sha256 `5f9b3fe6…`，上一版全局设置已部署二进制）；前端 `/www/.xuanmanager/backups/web.previous-quotalink-20261223-1754`（旧 index 引用 `index-D9-h1m46.js`）。回滚：`bash stop.sh` → 还原旧二进制/旧 web → `bash start.sh`；上传暂存 `/www/.xuanmanager/incoming-20261223-1754-quotalink` 已清理。

## 未完成 / 下一步

- 未在真实管理员会话浏览器点验关闭开关后的联盟/玩家页面；线上只核验了构建哈希、资源、进程、健康与接口鉴权，后端状态由 Go 测试覆盖。
- 未进 Cocos Creator 构建、未上传客户端热更/真机验证；正式 HASH 当前仍无记录，因此现网默认启用。客户端界面联动需构建/热更客户端后，再由管理员在系统配置→全局设置关闭「是否启用俱乐部额度」验证：盟友管理隐藏加/减额度按钮、顶部联盟池、行内额度并将调整比例居中；常用功能隐藏额度授权记录。
- 上线步骤剩余：Cocos 构建/热更客户端 → 管理员关闭开关验证客户端与已部署后台联动。
