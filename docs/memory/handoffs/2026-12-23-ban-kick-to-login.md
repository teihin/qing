# 2026-12-23 封号后断线踢回登录界面（带封号文本）

## 现象
- 后台封号后，在线玩家收到 `client_status` 变更（`set_client_status` 事件），只在游戏内显示全屏 `panelLoginErrorEx`，人还在游戏场景里，可以继续操作。
- 需求：封号后直接断开并踢回登录界面，同时在登录页提示封号文本。

## 改动
- `assets/scripts/GameDataManager.ts`：
  - `set_client_status()` 改为读取账号 `client_status`：空串 → 关闭 `panelLoginErrorEx` 并清 `_banKickInProgress`；非空 → 调 `kickToLoginForBan(client_status)`。
  - 新增 `_banKickInProgress` 标记（防 `set_client_status` 被多个面板重复处理）与 `kickToLoginForBan(clientStatus)`：仿 `onKicked` 停心跳/连接检查、置 `_antiTheftLoginStopped`/`_automaticReconnectStoppedByKick`、`_loginAttempt++`、`bLoginSuccess=false`；调 `KBEngine.app.disconnect()` 主动断开；清 `RoomInviteManager` 会话；把封号文本写入 `_pendingForcedLogoutMessage`（或推给 `_forcedLogoutListeners`）；关闭 `panelLoading`/`panelLoginErrorEx`；`WebSceneLoader.loadScene("login")` 回登录界面。登录页 `panelLogin.onLoad` 会 consume 该消息并用 `panelMsgView` 弹出。
  - `loginGame()` 手动登录时重置 `_banKickInProgress`。
- `assets/scripts/UI/panelMain.ts`：`set_client_status()` 不再自己弹 `panelLoginErrorEx`，改为委托 `GameDataManager.getInstance().set_client_status()`，保证只走踢回登录流程。

## 备注
- 回到登录页后若再次点登录：走 `onLoginFailed` 的 0xA05 分支（已在上一次修复），服务端拒绝并显示封号文本。
- 需要 Creator 重新构建 JS 并出新热更版本后生效；未提交、未部署、未实机验证。
