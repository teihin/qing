# 2026-12-23 封号登录失败码 0xA05 的封号文本透传与弹出

## 现象
- 被封号账号登录：日志 `Client_onLoginFailed: failedcode(UNKNOWN_SERVER_ERROR_2565), datas(9)!`，界面只弹「登录失败，服务端拒绝了本次登录，请联系客服」，没有显示服务端下发的封号文本。
- `UNKNOWN_SERVER_ERROR_2565` = 十进制 2565 = `0xA05`：该自定义失败码不在 KBEngine 的 server_errors.xml，`serverErrs[2565]` 为 undefined，所以名字拼成 UNKNOWN_SERVER_ERROR_2565。

## 根因
1. `assets/scripts/kbe_scripts/kbengine.js` 的 `Client_onLoginFailed` 只 `KBEngine.Event.fire(KBEngine.EventTypes.onLoginFailed, failedcode)`，没有把 `KBEngine.app.serverdatas`（`readBlob()` 返回的 Uint8Array，封号文本 UTF-8 字节）一起派发，业务层拿不到文本。
2. `assets/scripts/GameDataManager.ts` 的 `onLoginFailed(failedcode)` 只接收失败码；2565 在 `hasServerErrorDefinition` 里没有定义，落入 `!hasServerErrorDefinition(failedcode)` 的通用未知错误分支，弹「登录失败，服务端拒绝了本次登录，请联系客服」。

## 修复
- `kbengine.js` `Client_onLoginFailed`：`KBEngine.Event.fire(KBEngine.EventTypes.onLoginFailed, failedcode, KBEngine.app.serverdatas);`（第二参数为 Uint8Array）。
- `GameDataManager.ts`：
  - 新增常量 `KbAccountBannedCode = 0xA05`；
  - `onLoginFailed(failedcode, datas?:any, ...rest:any[])` 最前面优先判断 `failedcode === 0xA05`：把 datas（兜底 `KBEngine.app.serverdatas`）按 UTF-8 解码（TextDecoder 优先，缺失时回退 `KBEngine.utf8ArrayToString`，并去掉尾部 NUL/首尾空白）；设置 `_antiTheftLoginStopped = true` 停止自动重试；关闭 `panelLoading`；用 `panelMsgView` 弹出解码后的封号文本（空文本时兜底「账号已被封禁，请联系客服」）；同时打印 `Login is failed(登陆失败), 封号原因: …` 日志。
  - 新增 `decodeKbLoginFailureText(datas)` 辅助函数。

## 验证与待办
- `node --check assets/scripts/kbe_scripts/kbengine.js` 通过；`GameDataManager.ts` TS 语法解析 0 诊断。
- 未用真实封号账号复测；改动未提交、未部署。需 Creator 重新构建 JS 并出新热更版本后生效。
- 服务端登录失败码 0xA05 + serverdatas=UTF-8 封号文本的约定沿用现有服务端实现，本次未改服务端。
