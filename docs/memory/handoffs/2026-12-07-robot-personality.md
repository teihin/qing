# 2026-12-07 机器人性格配置（后台可配 + 默认随机）

## 目录 / 分支

- 仓库：`/Volumes/SSD/qing`
- 分支：`codex/club-ui`
- 状态：**已实现、已部署正式服（2026-12-07 20:38–20:40），代码未提交**。

## 目标

后台机器人支持配置性格；未设置时在分配/创建时随机分配。三档：

| 值 | 后台显示 | 行为倾向 |
|---|---|---|
| `aggressive` | 激进 | 激进值 0.9；大牌更愿意反招，短码主牌可小概率敲 |
| `conservative` | 保守 | 激进值 0.5；中牌贵注不跟，反招更克制 |
| `veteran` | 老树子 | 激进值 0.3；紧、少冒险，只有天杠以上才反招 |

## 改动

### 数据库

- `migrations/079_robot_personality.sql`：`mgr_automation_robot` 增 `personality VARCHAR(16) NOT NULL DEFAULT ''`；旧数据按 `MOD(id,3)` 回填三档。

### 后端

- `internal/api/automation_robots.go`
  - 列表/详情返回 `personality`；创建/更新支持该字段。
  - 创建未填时随机；批量创建每台随机。
  - 校验只允许三档或空。
- `internal/api/automation_assign.go`
  - 分配机器到节点时，空性格随机并写回。
- `internal/api/automation_agent.go`
  - 指派清单带 `personality`；空值在心跳时随机并回填。
- `cmd/xuanagent/terminal.go`
  - 终端保存性格；启动注入 `XUAN_POLICY_PERSONALITY`；变化走 config 热更新。
- `cmd/xuanagent/client.go`
  - 指派结构增加 `personality`。

### 前端

- `web/src/pages/automation/shared.tsx`
  - `AutomationRobotItem.personality`、三档文案/标签。
- `AutomationRobotModals.tsx`
  - 编辑机器人新增「性格」下拉；保存回传。
  - 批量创建说明改为昵称、头像、性格随机。
- `AutomationRobotsPage.tsx`
  - 列表新增「性格」列，详情显示性格。

### 客户端 / 策略

- `agent-client/client.js`
  - 启动读取 `XUAN_POLICY_PERSONALITY`；config 热更新调用 `policy.setPersonality`。
- `agent-client/policy.js`
  - 性格映射激进值：aggressive 0.9 / conservative 0.5 / veteran 0.3；未设置仍按账号 hash。
  - `setPersonality` 可热更新。

## 部署与验证

- 后端二进制、`xuanagent` 二进制、`web/dist` 已替换并重启：
  - `bin/xuanmanager` `4cd95d5f…`
  - `bin/xuanagent` `49b9e9ae…`
  - `web/` 已替换；备份 `backups/web-bak-personality-202612072038.tgz`
  - 旧二进制备份 `bin/*.bak-personality-202612072038`
- 迁移已执行：`mgr_schema_migration` 有 `079_robot_personality.sql`；18 台旧机器人回填为 aggressive 5 / conservative 7 / veteran 6。
- 20:39:33 起 18 台客户端加载性格：
  - 日志 `真人决策模型：… 激进 0.9/0.5/0.3`，不再是原来的 hash 0.51–0.85。
  - 当前 srv-01 8 台、srv-02 10 台；health 200。
- 编辑性格后由心跳 config 热更新，**不需要重拉终端**；热更新见 `terminal.go` 的 config map 与 `client.js` 的 `policy.setPersonality`。

## 待验证 / 注意

- 后台页面需要强刷（新 JS `index-R55uV0fm.js`）。
- 未在浏览器实测编辑保存；接口字段已按列表/表单对齐，建议打开机器人管理确认「性格」列与编辑下拉。
- 现有 18 台的随机分布已回填；新建/批量创建/分配时空值会随机。
- 代码未提交。

## 回滚

- 后端：`cp bin/xuanmanager.bak-personality-202612072038 bin/xuanmanager` 后重启后端。
- Agent：`cp bin/xuanagent.bak-personality-202612072038 bin/xuanagent` 后重启 srv-01/02。
- 前端：`mv web web.personality && tar -xzf backups/web-bak-personality-202612072038.tgz`（按原备份结构恢复）。
- 数据库列可保留，旧代码不读它，不影响运行。
