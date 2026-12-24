# 2026-12-24 巡查/优化界面搜索与进入密码（后台已部署）

- 目录/分支：`/Volumes/SSD/qing`，`codex/club-ui`；工作区未提交，保留其它任务改动（`assets/resources/project.manifest`、`version.manifest` 不在本轮范围内）。
- 范围：玩家设置弹窗新增 BOSS/当前俱乐部管理员可见「巡查」入口；`panelGameOptimize` 用户 ID/昵称搜索过滤；`panelPlayerPicker` 搜索过滤；后台全局设置新增字符串项「进入优化界面密码」（HASH 键 `进入优化界面密码`，id `optimize_entry_password`）；客户端打开优化界面输入后台密码，切后台恢复超过 5 分钟重新锁定。

## 后端 / 后台改动

- `XuanManager/server/internal/api/global_settings.go`：登记项支持 `string`（长度 1~32、审计脱敏），新增 `optimize_entry_password`。
- `XuanManager/server/internal/api/global_settings_test.go`：字符串配置解析/校验/回读/脱敏测试。
- `XuanManager/web/src/pages/GlobalSettingsPage.tsx`、`styles.css`、`types.ts`：全局设置支持字符串/密码项输入、确认保存与显示状态。
- `XuanManager/server`：`gofmt`、`go test ./...` 全绿（Go 1.25.1，本机 `/opt/homebrew/Cellar/go/1.25.1/bin`）；Linux amd64 静态构建成功。

## 客户端改动（仅源码/Prefab，未构建热更）

- `assets/scripts/UI/ClubManagementView.ts`：巡查权限与入口。
- `assets/scripts/UI/panelGameOptimize.ts`：搜索过滤、密码锁、5 分钟重锁、入口参数；`panelGameView.ts` 牌桌入口改走 `panelGameOptimize.Open()`。
- `assets/scripts/UI/panelPlayerPicker.ts`、`assets/scripts/logic/ConfigManager.ts`。
- Prefab：`panelGameOptimize.prefab`、`panelPlayerPicker.prefab`、`panelMain.prefab`、`panelClubPlayerInfo.prefab`（静态 JSON/引用校验通过，未做 Creator 运行态验证）。

## 正式部署（2026-12-24 12:06，服务器本地时间）

- 正式服 `8.153.70.197`，部署根 `/www/.xuanmanager`；后端与后台前端一并切换。
- 二进制：`bin/xuanmanager`，12,951,736 B，sha256 `69e6bba9ead4b7332be3c287b7f17cd5ebe577a718b1a75a7c2e7a421fa06e40`。
- 前端：`web/index.html` sha256 `2d2df5b5f13acaf4ca9b999775737b01ed02a25f72675251cd5e97f5c0af3adc`，引用 `assets/index-B08HG_kx.js`（1,243,420 B）与 `assets/index-BLL5eEF9.css`（303,050 B）；本地 dist 与线上一致。
- 进程：supervisor pid `17167`、xuanmanager pid `17174`，启动日志 `2026-12-24T12:06:15+08:00 XuanManager started address=127.0.0.1:8891`，agent ws 已重连。
- 验证：`http://127.0.0.1:8891/api/health` 200；未登录 `GET /api/configuration/global-settings` 401、`PUT /api/configuration/global-settings/optimize_entry_password` 401；经 `:28800` 的 `/xuanmanager/`、新 JS/CSS 均 200；新 bundle 命中 `global-settings`。本轮无数据库迁移。
- 回滚点：`/www/.xuanmanager/backups/xuanmanager.20261224-1206-optimizepwd-rollback`、`/www/.xuanmanager/backups/web.previous-optimizepwd-20261224-1206`；回滚流程 `stop.sh` → 还原两者 → `start.sh`。

## 未验证

- 未使用真实管理员登录态在浏览器实际填写并保存优化密码；未验证客户端（Cocos Creator/真机）密码锁与搜索交互。
- 当前工作区改动未提交/推送；客户端需后续构建热更才会生效。
## 2026-12-24 视觉与交互修正（未构建上传）

- 成员设置「巡查」由整行底板+右侧控件改为单个可见按钮：`玩家设置巡查` 340×64、灰蓝按钮底图，文字居中；旧 `巡查底`/`巡查` 节点隐藏，`ClubManagementView.syncPatrolRow/layoutMemberSettingRows/settingsMemberNodes` 同步改为仅处理 `玩家设置巡查`（`panelClubPlayerInfo.prefab` 与 `panelMain.prefab` 均已同步）。
- 优化界面密码弹窗改为统一黑金风格：新增独立全屏遮罩 `密码遮罩`（`ex_mask.png`，黑色 alpha 190，遮罩与面板改为兄弟层级，结构与封号弹窗一致），面板换 `popup_msg_panel_v10.png`，输入框换 `ban_input_bg_v1.png`，按钮换 `mango_btn_ok_v11.png`/`mango_btn_cancel_v11.png`，标题/提示/错误/按钮文字改暖金色系。
- Prefab 引用静态校验通过，`ClubManagementView.ts`/`panelGameOptimize.ts` TS 转译 0 诊断；未做 Creator 运行态/真机点击验证，未构建热更、未部署。

### 2026-12-24 二次修正：确定/取消重叠与点击无响应

- 原因：`mango_btn_ok_v11.png` / `mango_btn_cancel_v11.png` 自带「确定」「取消」美术字，Prefab 里又保留动态 `文字` Label，双重文字叠加；按钮按 220×54 拉伸导致光晕/比例变形。已隐藏动态文字节点，按钮改回 228×90（原图 457×180 等比），坐标 ±140 / y=-118，Widget 偏移同步。
- 密码标题改为「巡查」，副标题 `密码提示` 节点隐藏且脚本不再激活。
- 点击无响应兜底：`panelGameOptimize.ts` 为密码确定/取消移除基类 click 监听，改由 `cc.eventManager` 全屏触摸监听 + 按钮矩形手动命中（`HitPasswordButton`），按下/抬起落在同一按钮才触发；打开密码锁时注册，隐藏/销毁时移除。Prefab 中 `密码锁` 默认 inactive，由脚本锁定态激活。
- 静态校验：Prefab 385 对象引用无越界；`panelGameOptimize.ts` TS 转译 0 诊断；未构建热更、未上传，待 Creator 刷新后实机验证点击与布局。

### 2026-12-24 三次修正：去掉全局触摸监听

- 现场问题：优化界面全部按钮失效、无列表内容、点巡查直接进入。根因是上轮 `cc.eventManager.addListener(..., 1)` 全局触摸监听在 BEGAN 认领触摸后会让同一帧节点按钮事件被跳过；同时静态 `unlocked` 跨次打开复用导致绕过密码。
- 修正：删除全局触摸监听；密码确定/取消禁用 `cc.Button` 并移除基类 click，由 `密码面板` 自身监听 `TOUCH_END`、按 `HitPasswordButton` 矩形命中触发，不再影响面板其它按钮/输入框。
- `panelGameOptimize.Open()` 每次入口打开重置 `unlocked=false`；Prefab `密码锁` 默认 active，由 `ShowPasswordLock/HidePasswordLock` 正常切换。
- 静态校验 TS 转译 0 诊断；未构建上传。

### 2026-12-24 四次修正：独立密码弹窗，认证后再打开优化界面

- 新增独立弹窗 `assets/resources/UI/panelOptimizeEntry.prefab` + `assets/scripts/UI/panelOptimizeEntry.ts`（含各自 `.meta`，脚本 UUID `28598b8d-f6d0-40f1-a4e6-205a29c33dd9`）。弹窗只用标准 `cc.Button`（确定/取消为自带文字的金/红按钮图，228×90）、EditBox、密码错误提示；通过 `UIViewBase` 常规 click 绑定 `onButtonClick` 处理「密码确定」/「密码取消」，不再使用任何全局/自定义触摸监听。
- `panelGameOptimize.Open()` 改为先打开 `panelOptimizeEntry`（Cover 层叠，原界面保留在遮罩后）；`panelOptimizeEntry` 校验通过后关闭自己并调用新增的 `panelGameOptimize.OpenAuthenticated(options)`，此时才真正创建并显示优化界面。取消直接关闭密码弹窗。
- `panelGameOptimize` 未认证分支不再显示自身；后台恢复超过 5 分钟的 `OnGateLocked` 改为关闭优化界面并重新打开密码弹窗，认证后按原 `openOptions` 重新进入。`panelGameOptimize.prefab` 内旧 `密码锁` 节点保持隐藏，旧逻辑仅作兼容保留。
- 校验：新/旧 Prefab JSON 引用无越界；两个 TS 转译 0 诊断；未构建上传，需 Creator 刷新后实测。
- 修正：新增 `OptimizeOpenOptions` 接口时误插在 `@ccclass` 与 `panelGameOptimize` 之间，导致类未注册、运行时提示「找不到挂载的UI组件！」且无数据/按钮全失效；已把 `@ccclass` 移到类正上方，转译已生成类装饰器。
