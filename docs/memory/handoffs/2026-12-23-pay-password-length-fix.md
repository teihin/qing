# 2026-12-23 修改交易密码错误提示：去掉自定义校验，原样透传游戏服文案

- 目录/分支：`/Volumes/SSD/qing`，`codex/club-ui`；未提交。
- 用户要求：不要用我方自定义长度/格式提示，直接弹服务器返回的错误；我方只负责自己的系统，不操作/不驱动 KBE。

## 责任边界与根因

- 18:18–18:19 失败日志来自 KBE：后台调用 `异步_设置_玩家_属性(userPWD2)`，KBE 返回 `ret_code=769` + `ret_result.error="密码长度需为 8 到 64 位"`。当时正式 XuanManager 17:54 版没有最少8位校验，却把 KBE 具体错误丢掉，固定返回我方文案「修改失败，请稍后再试」。
- 我方源码中新增的「8~64」「至少6位」「不含空白」等交易密码提示均已全部移除；产品规则由服务器决定（用户口径 ≥6 位、中英文可用），我方不抢先在客户端/后台自造拒绝提示。

## 最终源码改动

- `XuanManager/server/internal/api/change_pay_password.go`：
  - `validatePayPasswordChange` 只保留接口入参检查：playerID/loginPwd 格式、新密码非空；非空的新密码长度/中文/英文/空白全部交给游戏服判断。
  - KBE 拒绝（ret_code 非512/1280）时 `message := gameCommandErrorMessage(result, "修改失败，请稍后再试")`，返回 KBE 原始 `ret_result.error` 给加密 WS 客户端；只有 KBE 没给任何 error 时才用兜底。审计记录 KBE ret_code 与原文。
- `XuanManager/server/internal/api/change_pay_password_test.go`：验证校验层对5位/含空格/中文英文/长密码均放行给服务器；新增 `TestChangePayPasswordForwardsGameRejectMessage` 确认游戏服 `密码长度需为 8 到 64 位` 原样返回。
- `assets/scripts/UI/panelMain.ts`：删除上一轮新增的所有新交易密码长度/空白前置提示，输入非空且两次一致后直接提交；WS 失败分支原本显示 `result.error.message`（来自后台回帧，即 KBE 原文），无需另造文案。
- `assets/resources/UI/panelMain.prefab`：修改交易密码弹窗两个新密码 EditBox（节点3065/3096，组件3080/3111）`maxLength=255`、`_N$inputMode=0`（ANY，支持中文+英文输入）、保留 `_N$inputFlag=0` 密码掩码；原登录密码框与初始化交易密码面板未改。

## 验证

- `gofmt`；`go test ./internal/api -run 'TestValidatePayPasswordChange|TestChangePayPasswordForwardsGameRejectMessage' -count=1 -v` 通过；`go test ./...` 全绿。
- `panelMain.ts` TS 转译 0 错误；Prefab JSON 可解析且三组 EditBox 属性确认。
- 未触发 KBE、未修改 KBE、未做真实6位/中文密码写入测试。

## 部署状态

- 2026-12-23 18:33:27 已仅部署 XuanManager 新后端到正式服：sha256 `255f081627a5a5aa4c56480c608cd5340239d2018f5be81863e7a54259db6a4a`，12,947,640 B；新进程 supervisor pid `4771`、xuanmanager pid `4778`，18:33:27.995 启动日志正常，`/api/health` 200。仅替换二进制并重启，前端资源与上一轮 `index-ytTVPfM4.js` 未变，无迁移。
- 回滚点：`/www/.xuanmanager/backups/xuanmanager.20261223-1833-pwdmsg-rollback`（sha256 `10658648…`）；上传暂存已清理。
- 现在旧客户端再触发 KBE 拒绝时会直接收到 KBE 原文（WS 失败分支原已显示 `result.error.message`），不再显示我方通用的「修改失败，请稍后再试」。客户端消除旧输入限制/支持中英文完整输入的 hot update 另行需要，本轮未构建；真实6位密码能否成功仍取决于 KBE 自身规则，我方不操作 KBE。
