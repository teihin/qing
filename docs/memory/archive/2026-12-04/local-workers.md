# CURRENT 归档

> 按预算归档，原文保留。

## 2026-12-04 后台「本机节点」：一键启动/停止服务器上的 worker

- 接口 `/api/automation/local-workers`（list/start/stop），前端 Worker 页新增卡片，可一次起多个（srv-01..99）。
- 两台服务器已备好环境：`runtime/node`（Node 16，glibc 2.17 只能跑 16）、`bin/xuanagent`、`agent-client/`；正式服已部署并验证注册成功。
- 限制：进程表在内存，后台重启后列表清空（进程可能还在跑）。
- 节点主列表也有「关闭」：只对 `srv-xx`（本机）生效，会结束进程并置 offline；远端节点会返回提示让去本机停。
- 卡片列表合并 DB 里所有 `srv-*` 节点（手工启动的也列，pid 显示「外部启动」）；停止按 `-code` 反查 `/proc` 找 pid；
  后台重启自动扫 `/proc` 恢复托管。

