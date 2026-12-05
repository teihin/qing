# 2026-11-25 自动输赢平衡：后台完整版（已归档自 CURRENT）

## 2026-11-25 自动输赢平衡：后台完整版（已上正式服；游戏服命令未部署，功能暂不可用，详见[交接](../../handoffs/2026-11-25-auto-balance-admin.md)）

- 新增独立模块「自动输赢平衡」`/game/auto-balance`（`parent_id=20`、`sort_order=72`、icon `balance`），配置 / 候选 / 名单三个 Tab；迁移 `075_auto_balance.sql`（模块 id 66、权限 5841-5844 授权 role 1）。
- 后端 `auto_balance.go` 9 条路由，全走 8890 `/hall/command`；4 权限 `view/config/execute/team`；`mode=auto` 强制 `confirm:true`；写操作串行锁 + 审计；分组下拉只读 `club_player_group_info`。
- 两台已部署（15:36/15:43），二进制 `77f44df7…`、health 200、新路由 401；回滚点见交接。测试服仅 role 1 有玩家控制权限，故只授权 role 1。
- 16:46–17:01 前端调整：隐藏「生效玩法」；排除玩家标签输入 + 后台核对玩家存在（新接口 `GET /auto-balance/player`）；底皮只能下拉选 9 档；文案全中文化。二进制 `e0744d9b…`。
- **阻塞**：正式服游戏服没这套实现 —— 无 `auto_balance.py`、`Hall.py` 无 8 条命令、两张表都不存在，`查询_自动平衡_配置` 实测 769。页面打开显示「接口未注册」，需游戏服部署 + reload。代码已提交推送（`codex/club-ui`）。
