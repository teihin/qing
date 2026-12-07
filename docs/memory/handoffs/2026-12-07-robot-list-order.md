# 2026-12-07 机器人管理默认排序

## 目标

机器人管理列表默认按创建顺序倒序：后创建的在前，不再按运行状态分组。

## 改动

- `XuanManager/server/internal/api/automation_robots.go` 的 `handleListAutomationRobots`：
  - 原：`ORDER BY FIELD(r.status, 'faulted', 'playing', 'seated', 'paused', 'idle', 'created', 'offline', 'stopped'), r.id`
  - 新：`ORDER BY r.id DESC`
- 只改列表 SQL；详情、筛选、分页、其他排序和前端展示未动。

## 部署与验证

- 交叉编译 Linux amd64 后台二进制，替换正式服 `/www/.xuanmanager/bin/xuanmanager`，旧二进制备份到 `backups/xuanmanager.<ts>-robot-order`。
- 后台服务已由 supervisor 拉起，`/api/health` 正常；新进程加载新二进制。
- 数据库按 `id DESC` 查询前 8 条为 `worker024 … worker017`，符合“后建在前”。
- `go test ./...` 有既有的 `TestGameRegistrationHoneypotRejectsAndBansIP` 失败（注册接口返回 `REGISTRATION_MOVED`），与本次排序改动无关；构建通过。
