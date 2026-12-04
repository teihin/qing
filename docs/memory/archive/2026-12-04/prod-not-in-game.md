# CURRENT 归档

> 按预算归档，原文保留。

## 2026-12-04 正式服机器人不进游戏服（根因）

- agent `gameHost` 为空 → 客户端默认连 **测试服 154.37.155.17**（已改 `127.0.0.1:20013`）。
- 正式服 `kbedm.tbl_Account`（867 条）**没有 worker002~005** → 激活永远失败。
- 远程库慢 + agent 心跳超时 20s 硬编码 → 心跳 `context deadline exceeded`，机器人分不下去。
