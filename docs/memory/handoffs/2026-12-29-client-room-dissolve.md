# 客户端房间卡片管理员解散入口（2026-12-29）

## 目录与分支
- 仓库：`/Volumes/SSD/qing`，分支 `codex/club-ui`。
- 目标：大厅房间列表卡片顶部「!」区域，当前俱乐部管理员点击后弹「强制解散 / 友好解散」，二次确认后调用 `管理员_解散_房间`。

## 改动文件
- `assets/scripts/common/ScrollItem.ts`
  - 每次 `Refresh` 根据 `main.CanDissolveCurrentClubRoom(room_id)` 控制子节点 `解散房间入口` 显示；active 时绑定 click 调 `main.OnRoomDissolveEntryClick(room_id)`，`targetOff(this)` 防重复绑定。
- `assets/scripts/UI/panelMain.ts`
  - 新增 `CanDissolveCurrentClubRoom` / `IsCurrentClubRoomAdmin`：入口可见性严格只认当前俱乐部的 `club_manage` / `club_make` 包含当前俱乐部 ID（平台 boss、联盟总群主、`union_manage` 不算入口管理身份，避免非管理员看到入口；服务端仍按其权限复验）；同时校验 `roomListAppliedFilterKey` 与当前 `ResolveRoomClub()` 一致。
  - 新增 `OnRoomDissolveEntryClick`、`ShowRoomDissolveDialog`、`OnRoomDissolveModeSelected`、`SendAdminDissolveRoom`、`HandleRoomDissolveHallCommand` 及 8 秒超时处理。
  - `onButtonClick` 增加 `roomDissolveEntryGuardRoomId` 短时拦截（300ms），防根卡片进房点击同帧穿透。
  - `onHallCommand` 入口优先分发带 `room:dissolve:` 上下文的回包：`0x200` 按 `closed_now` / `closing_after_round` / `already_closing` 提示并刷新列表；`0x301` 显示服务端错误，命中「请改用强制解散」给出引导。
  - 请求参数：`{"header":"管理员_解散_房间","room_id":"619245","mode":"force|friendly","context":"room:dissolve:<roomId>:<mode>"}`，`context` 发送时带前缀 `P@`，回包匹配时按 `room:dissolve:` 子串解析。
- `assets/resources/UI/panelMain.prefab`
  - 房间卡片 `房间对象` 下新增子节点 `解散房间入口`（96×64，pos 0,160，opacity 0，Sprite + Button，默认 active=false），覆盖卡片顶部「!」图标。
- 新增 `assets/scripts/UI/panelRoomDissolve.ts` + `.meta`
  - 独立选择弹窗脚本：设置房间号文本；`强制解散`/`友好解散` 按钮通过 `arrayEx[0](mode)` 回调；`关闭`/`遮罩` 点击关闭。
- 新增 `assets/resources/UI/panelRoomDissolve.prefab` + `.meta`
  - 根节点 `panelRoomDissolve`（Widget 全屏 + BlockInputEvents + 遮罩 + 638×430 面板）。复用 `popup_msg_panel_v10`、`popup_close` 底图，新按钮切图 `room_dismiss_btn_force.png` / `room_dismiss_btn_friendly.png`。
- 新增 `assets/V10/86-管理员解散房间/room_dismiss_btn_force.png(.meta)`、`room_dismiss_btn_friendly.png(.meta)`（440×176 按钮切图）。
- 新增 `design-previews/管理员解散房间/01-解散房间弹窗-预览.jpg`。
- `docs/memory/CURRENT.md` 追加简述。

## 交互流程
1. 房间列表加载后，`ScrollItem.Refresh` 调 `CanDissolveCurrentClubRoom(roomId)`；非管理员/非当前俱乐部/关闭房间不显示热区，卡片原有进房点击不受影响。
2. 管理员点卡片顶部「!」→ `OnRoomDissolveEntryClick` 打开 `panelRoomDissolve`（Cover，zIndex 880）。
3. 选「强制解散」或「友好解散」→ 先关闭 `panelRoomDissolve`，再打开 `panelMsgView` 二次确认。
4. 二次确认点「确定」→ `SendAdminDissolveRoom` 发 `管理员_解散_房间`；点「取消」→ 回调重新打开 `panelRoomDissolve`。
5. 回包处理：成功提示并立即 + 0.8 秒后各刷新一次房间列表；错误按文案提示；超时 8 秒提示并刷新列表。
6. `roomDissolveBusy` 期间再次点击图标提示“解散房间请求处理中，请稍候…”。

## 验证结果（Creator 预览 `http://localhost:7456/`，CDP 750 宽）
- `cc.resources.load("UI/panelRoomDissolve")` 加载成功；750×1247 当前预览及长屏 Widget 检查：根/遮罩铺满，面板居中。
- 对话框按钮回调：`强制解散` → `force`，`友好解散` → `friendly`（模拟 `arrayEx` 回调）。
- 真实鼠标点击房间卡片：点卡片主体只触发根 `onButtonClick` 1 次（进房），点顶部「!」热区只触发 `OnRoomDissolveEntryClick("619245")`、根卡片 0 次。
- 二次确认流程：选强制/友好 → `panelRoomDissolve` 关闭 → `panelMsgView` 显示单层确认弹窗，文案不异常折行；取消 → 回到 `panelRoomDissolve`；确定 → `SendAdminDissolveRoom` 收到 `("619245","force")`；关闭按钮可关闭选择弹窗。
- 请求参数：临时 stub `reqHallCommand` 验证 JSON 含 `header/room_id/mode/context`，context `P@room:dissolve:619245:friendly`，8 秒超时已排程。
- 成功回包模拟：`0x200 closing_after_round` → `panelMsgView` 文案「已提交友好解散申请，房间「619245」将在本局结束后关闭。」，busy 清零，列表刷新调用 1 次。
- 权限分支模拟：仅当前俱乐部 `club_manage` / `club_make` 放行；普通成员、其他俱乐部管理员、`union_manage`、平台 boss（未同时管理/创建当前俱乐部）均返回 false，不显示入口。
- **未验证**：没有真实登录账号/服务端，尚未在线上大厅真机走真实 `管理员_解散_房间` 回包；真实热点需结合所有 1334/1624 机型再核对图标覆盖范围（当前热区 96×64 设计像素，中心 y=160，对应卡片底图「!」圆心约 y=162）。

## 未完成 / 下一步
- 真机：管理员与普通成员各点一次卡片顶部区域，确认：管理员弹窗、普通成员直接进房；真机截图核对热区对齐；实际发一次 `强制解散` 和一次 `友好解散`（或测试服）验证回包提示与列表刷新。
- 若真机遇到子/根按钮同帧点击或弹窗层级问题，优先调 `panelRoomDissolve` zIndex 880 与 `roomDissolveEntryGuardUntil` 300ms。
- 本任务未执行 Cocos 编译/热更/上传；用户未要求提交推送，未提交。
