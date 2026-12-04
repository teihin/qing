# CURRENT 归档

> 按预算归档，原文保留。

## 2026-11-26 自动输赢平衡：名单回包多一层数组 + 候选状态列（两台已部署）

- 根因：游戏服 4 条异步名单命令回包被包成数组（实测 `异步_查询_伙牌名单` →
  `{"ret_code":512,"ret_result":[{"teams":[],"members":[]}]}`），后台 `decodeGameObject` 只认对象 → 空 map → 伙牌名单永远空白、导入回来全 0。
- 后端 `auto_balance.go` 新增 `decodeAutoBalancePayload`（字符串外壳 → 数组取首元素 → `result` 包装，最多 6 层），
  4 条异步命令共用；候选结构补 `existingTargetValue/Man/Time`。
- 前端状态列按文档 §4.3 显示 `已有目标（补偿 +800 · 手工）`/`（压制 -1,200 · 自动）`，值 0 或来源空 → `方向未知`；
  动作下拉按 §4.4 加「未命中」。
- 测试服二进制 `8877b0fa…`；正式服 `5ceb18b1…`（干净 HEAD + 上次 6 个文件 + 本次改动；先验证基线构建 sha 与线上 `b5cc11ee…` 逐字节一致）。
  前端两台 `index-DmOggmZr.js` / `index-D0Wf5v9H.css`，health 200、单实例。**正式服游戏服侧已可用**（名单有 8 个团队真实数据）。
  回滚点 `bin/xuanmanager.20261126-1643-rollback`、`web.previous-ab-balance-20261126/`，详见[交接](handoffs/2026-11-25-auto-balance-admin.md)。
