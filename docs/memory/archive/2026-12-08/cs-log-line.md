# 2026-11-26 本地日志加「C->S / S->C」线路日志（归档）

- 用户要求日志要像真实客户端那样能看到收发报文。做法：
  - `wrapAccountWire(account)`：登录成功后给实体的所有 `req*` 方法套一层，打印 `C->S:reqXxx <参数>`；
  - `onEvent` 入口对关键下行（`onMessage/PlayerList/onRoomCommand/onGameCommand/onHallCommand/onEnterRoom/PromptInfo*`）
    打印 `S->C:名字 <原文前 400 字>`；
  - 只写本地 `log()`（`/tmp/xuanagent-<节点>.log`），不推后台事件，避免刷爆后台；
  - 完整原始报文仍逐条落 `/tmp/xuanagent-game/<账号>-<日期>.log`。
- 需重启 worker 生效。
