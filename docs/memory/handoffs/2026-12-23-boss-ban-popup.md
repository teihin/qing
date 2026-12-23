# 数据统计封号弹窗黑红金换肤交接（2026-12-23）

## 目标
把数据统计玩家列表行内「封号」弹窗从旧版红色分组弹窗改为和补芒提示弹窗一致的黑红金美术；输入框有内容=封号（内容写入 `client_status`），留空=解封（`client_status:""`）。

## 改动文件
- 新增切图：`assets/V10/07-弹窗/ban_popup_v1.png`（1040×720 RGBA，基于 `mango_popup_v11.png` 清理烘焙「温馨提示」并重绘金色「封号」，透明边保留）、`assets/V10/07-弹窗/ban_input_bg_v1.png`（800×128 RGBA，黑底金红描边输入框）；对应 `.meta` 为新增。
- 行内双态按钮（同日追加）：新增 151×67 RGBA 九宫格切图 `assets/V10/07-弹窗/row_btn_ban_v1.png`（红/暗红「封号」）与 `row_btn_unban_v1.png`（绿/暗绿「解封」）及 `.meta`（border 23）；`panelBossPlayerInfo.prefab` 的 `行模板/封号` 节点原 Sprite 关闭，下挂 `封禁底`（默认显示）/`解封底`（默认隐藏）两个 84×36 Sprite 子节点，`文字` 默认红色。
- `assets/resources/UI/panelBossPlayerInfo.ts`：`BossListRow` 增加 `clientStatus` 并从 `查询_俱乐部_所有_玩家` 的 `client_status` 解析（非空=已封号，空串=正常）；`BindBanButton` 按状态切红「封号」/绿「解封」底图与文字，点击传状态给 `OpenBanDialog`（已封号占位提示「当前已封号，留空点击确定解封」）；封号/解封 `0x200` 成功后 `ApplyBanState` 本地更新 `playerRows`/`agentRows` 并原地重绑可见行按钮，同时 `RefreshListAfterBan` 调用 `QueryAll(..., silent=true)` 静默重查当前列表（不切加载态，以服务端 `client_status` 为准）；`banPendingUserId/banPendingReason` 记录回包对应目标。回包匹配修正：服务端 `onAccountCommand` 返回的 context 为 `数据统计_封号`（会去掉请求的 `P@` 前缀），改为按包含 `数据统计_封号` 匹配，否则成功提示与列表刷新都不会触发（2026-12-23 日志确认）。
- `assets/resources/UI/panelBossPlayerInfo.prefab`：根节点末尾新增独立全屏子树 `封号弹窗`（`Widget` 拉伸 + `遮罩` Widget/BlockInputEvents + `面板` 650×450 Widget 居中，`ban_popup_v1`）；面板内 `玩家` Label（y=102）、`输入框`（500×80，EditBox，占位「请输入封号内容（留空表示解封）」，maxLength 120）、`封号取消`/`封号确定`（复用 `mango_btn_cancel_v11` / `mango_btn_ok_v11`，位置 x=∓140、y=-116）。子节点 `文字`/`提示` 锚点 (0,1)、位置 (-228,18) 保留输入内边距。文本单行 JSON 格式保持，未改原有 `分组弹窗` 节点。
- `assets/scripts/UI/panelBossPlayerInfo.ts`：新增 `OpenBanDialog` 使用独立 `封号弹窗`（旧 `分组弹窗` ban 分支保留作兜底并同步文案/语义），`CloseBanDialog`、`SubmitBanDialog`；`onLoad` 绑定遮罩/取消/确定触摸；`SubmitBanDialog` 去空白后非空发送封号文本、空串发送 `client_status:""` 解封；`banPendingUnban` 记录操作类型，`onAccountCommand` 成功/失败按类型提示「封号成功/解封成功」「封号失败/解封失败」。
- `docs/memory/CURRENT.md`：顶部补一条该任务入口。

## 接口约定
`设置_玩家_属性`：`{ header:"设置_玩家_属性", target_guuid:userId, client_status:reason }`；封号 `reason` 非空，解封传 `""`，回调 context 维持 `P@数据统计_封号`。

## 验证
- Prefab JSON 可解析；新节点路径与脚本 `At()` 一致；素材尺寸/透明度检查通过，模拟预览 `/tmp/ban_art/mock_ban.png` 排版无重叠。
- 未运行 Cocos Creator 导入/编译/构建、热更或上传；旧版 `分组弹窗` 其他模式未改视觉；实机输入法/键盘收起与接口联调待 Creator/真机验证。

## 未提交
与工作区既有「补芒 V11（已提交 9861c51d）」「俱乐部屏蔽房间开关 + TOGGLE 切图（未提交）」保持独立；本任务改动（含行内双态按钮）尚未提交。
