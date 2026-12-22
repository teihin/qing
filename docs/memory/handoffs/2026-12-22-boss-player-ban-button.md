# 2026-12-22 数据统计玩家卡片封号入口

## 目标
- 数据统计面板（`panelBossPlayerInfo`）玩家信息卡片底部「查看 / 代理链 / 战绩」整体左移，右侧新增「封号」按钮。
- 点击「封号」弹出输入弹窗，输入封号文本并确认后，对该玩家发起与后台管理一致的封号操作。

## 改动
- `assets/resources/UI/panelBossPlayerInfo.prefab`（父节点 `列表/view/content/行模板`，节点 49）：
  - 调整 `查看`（节点 89）：x 19→-6、宽 110→96、文字宽 102→88。
  - 调整 `代理链`（节点 261）：x 162→104、宽 124→104、文字宽 116→96。
  - 调整 `战绩`（节点 372）：x 292→206、宽 84→80、文字宽 76→72。
  - 复制 `战绩` 新增 `封号`（节点 498）：x=298、宽 84、高 36、文字「封号」（字号 20 居中）；四个按钮横向间隔均为 10，右边界 340（行宽 690）；左侧「统计口径/个人」右边界 -62，查看左边界 -54，不重叠。
- `assets/scripts/UI/panelBossPlayerInfo.ts`：
  - `onLoad` 注册 `onAccountCommand`。
  - 新增 `OpenBanDialog` / `BindBanButton`，在 `FillInfoRow`、`AddChainRow`、`BindListRowButtons`、`FillMemberRow` 四条行填充路径绑定 `封号` 按钮。
  - `OpenDialog` 增加 `ban` 模式：复用「分组弹窗」输入框，提示「请输入封号文本（留空使用默认提示）」，`EditBox.maxLength=120`。
  - `SubmitDialog` 的 `ban` 分支：校验玩家 ID 为 6 位数字；空文本默认「你的账号已被暂停使用！」；发送 `{"header":"设置_玩家_属性","target_guuid":"<playerId>","client_status":"<reason>"}`，context 为 `P@数据统计_封号`（避免与旧 `panelManager` 的 `P@设置_玩家_封号` 回调互相提示）。
  - `onAccountCommand`：只匹配 `P@数据统计_封号`；`nCode===0x200` 提示「封号操作成功」，否则解析 `result.error` 提示失败。

## 验证与未完成
- 已做：Prefab JSON 可解析、全部 `__id__` 引用在界内、全部 `fileId` 唯一；静态核对四按钮边界与间距；确认工作树原有 `assets/resources/project.manifest`、`assets/resources/version.manifest` 未改动。
- 未做：Cocos Creator 导入/编译、实机打开数据统计面板点击封号、服务端封号回包与提示确认；未提交/推送。