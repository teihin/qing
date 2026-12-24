# 2026-12-24 进游戏 baseapp 异常断开 1006 / 重连排查

- 目录/分支：`/Volumes/SSD/qing`，`codex/club-ui`；保留并发任务未提交的 `panelGameOptimize.prefab` 和上两轮客户端修复，本轮仅改 `GameDataManager.ts` 并更新文档；未提交、未构建热更、未部署。
- 用户日志（web，正式服）：`connect close:baseapp code=1006 reason= wasClean=false` → `onDisconnected：` → 多个后续请求各打印一次 `KBEngine::socket error()`，然后重新进入大厅。`UserHashError(强制GPS)`只是未配置哈希的正常错误回包，不是断线原因。

## 根因证据

- 只读查看正式服进程：当前时间为 2026-12-24 13:39:17，全部 KBE 进程（machine/logger/interfaces/dbmgr/baseappmgr/cellappmgr/baseapp/loginapp）启动时间均为 **2026-12-24 13:29:38**，已运行约9分39秒；主机 uptime 35天12小时，说明不是整机重启，而是 KBE 服务约13:29:38重启过。
- 因此初始 `code=1006 / wasClean=false` 是连接被 KBE/网关异常关闭，对应服务端重启窗口；客户端日志中的多条 `KBEngine::socket error()` 是 socket 已关闭后旧 UI/异步回调仍调用 req 的发送失败日志，**不是每一次都断线**。
- 客户端也有放大重连的缺陷：`onDisconnected` 原先不把 `bLoginSuccess` 置false、不停2秒心跳和1秒在线校验；多个失败入口（onDisconnected/onConnectionState(false)/onLoginBaseappFailed/onReloginBaseappFailed）会各自 `scheduleOnce` 匿名重连回调，在线校验超时在6秒还会直接 loginGame，可与3秒延迟重连并发；旧延迟回调也可能在登录成功后再次触发。

## 客户端修复（`assets/scripts/GameDataManager.ts`）

- 新增 `_reconnectDelayPending` +稳定箭头 `reconnectDelayHandler` + `cancelReconnectDelay()`。`loginDelay()` 同一时刻只保留一个3秒重连调度，重复失败回调直接复用/跳过，不再叠加多次登录/取票。
- `onDisconnected()` 立即 `bLoginSuccess=false`，`unschedule(callbackSendHeart)`、`unschedule(callbackCheckConnectState)`，再走去重的 loginDelay；避免往旧连接发心跳和在线校验二次触发重连。
- `onLoginSuccessfully()`、`loginGame()`（取得重试资格后）、`onKicked()`、封号 `kickToLoginForBan()`、`logoutToLogin()`、`onDestroy()` 以及在线校验超时直接重连前，都取消待执行的延迟重连任务。保留原有踢线/封号/登录票据/自动重连停止条件。

## 验证与未验证

- `GameDataManager.ts` TS `transpileModule` 0 错误；`git diff --check` 通过。
- Node VM 模拟定向验证通过：连续调用 `loginDelay()` 3 次只排一个3秒任务；触发任务仅调用一次 `loginGame(...,"重连")`；两次 `onDisconnected` 后 bLoginSuccess=false、停心跳/校验且只留一个重连任务；`cancelReconnectDelay` 清空待执行任务；停止标志存在时不排任务。
- 未在 Creator/真机复现真实1006或热更；初始断开由服务端13:29:38重启触发，客户端修复只消除断线后的重复心跳/重复重连竞态与日志噪音，不能阻止服务端重启造成的首次断开。
- KBE 重启的具体触发（人工部署/脚本还是 KBE 进程异常退出）在客户端/可读后台日志中无法确认，需要看 KBE 自身启动/崩溃日志或部署记录。
