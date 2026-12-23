# 2026-12-23 系统配置新增「全局设置」列表 + 是否启用俱乐部额度（已部署）

- 目录/分支：`/Volumes/SSD/qing`，`codex/club-ui`；保留同工作区其它未提交任务修改；已部署正式后台（见文末），未提交/推送。
- 需求：后台系统设置新增全局设置页（统一列表，今后全局设置都放这里）；首项全局配置「是否启用俱乐部额度」，设置可直接放 HASH。

## 口径与存储

- 存储沿用游戏端哈希表 `kbedm.usr_hash_info`（不改表结构）：首项 `hash_key = 是否启用俱乐部额度`；`hash_content` 为 `"1"`（启用）/`"0"`（停用）。
- 缺行默认 **启用**（现有俱乐部额度业务保持）；页面显示「未写入 · 使用默认值」，设置一次后写入 HASH。HASH 中非法值保留默认并按 `parseError` 提示，保存可覆盖修正。
- 后端为登记表式设计：`globalSettingDefinitions` 每项含 ID / HashKey / 名称 / 说明 / 类型 / 默认值；今后新增全局配置追加定义即可自动出现在列表接口（当前实现 `bool`，值可识别 1/0、true/false、on/off、yes/no、开/关、开启/关闭，写入统一用 1/0）。

## 改动

- `XuanManager/server/internal/api/global_settings.go`（新增）：
  - `GET /api/configuration/global-settings`（权限 `configuration.global_settings.view`）返回 `{items:[{id,hashKey,name,description,type,value,defaultValue,rawValue,configured,rowCount,duplicateRows,parseError?}], storage:"kbedm.usr_hash_info"}`。
  - `PUT /api/configuration/global-settings/{settingId}`（权限 `configuration.global_settings.update`）请求 `{value,expectedValue,confirm}`；`club_quota_enabled` 对应中文 HASH 键。服务端校验必填/确认、`expectedValue` 乐观并发（409）、无变化拒绝；复用 `writeBoolHashSetting` 写全部同名行并回读校验，失败自动按写入前行快照恢复；写成功/失败均 `s.audit`（action `configuration.global_setting.update`，target `usr_hash_info` / 中文键），成功返回最新完整列表状态。
  - 复用 `loadHashSettingRows` / `writeBoolHashSetting` / `restoreHashSettingRows`，同 key 多行以最新 id 读取，写入时统一所有行；无删除行。
- `XuanManager/server/internal/api/server.go`：注册 GET/PUT 两条路由。
- `XuanManager/server/migrations/088_global_settings.sql`（新增）：`mgr_module` 新增父模块 30 下 `configuration.global_settings`「全局设置」route `/configuration/global-settings` icon `global-settings` sort 5；`mgr_permission` 自增 id 新增 view/update 权限（按稳定 code upsert），`mgr_role_permission` 默认授予 role_id=1；未用写死数字 id，避免并发迁移冲突。
- `XuanManager/server/internal/api/global_settings_test.go`（新增）：登记项/HASH 键/默认启用、bool 解析（含中英文）、请求校验；内存假 SQL 驱动验证 GET 缺省/最新行/重复行/非法值，PUT 插入 0→更新 1、响应状态、回读、审计、缺 confirm、expectedValue 冲突、无变化、写入失败保持原值+失败审计、未知 id。
- `XuanManager/web/src/pages/GlobalSettingsPage.tsx`（新增）：系统配置「全局设置」统一列表页；顶部统计全局设置项/开关启用数/待保存变更/存储方式 HASH；每项卡片展示名称、说明、启用状态、HASH 键、类型、默认值、当前 HASH 值与未写入/非法值/重复行警告；布尔项用开关按钮编辑，支持重新读取、放弃修改、勾选确认后保存；多项修改按顺序逐项 PUT，部分失败提示已保存数量并重读真实状态。
- `XuanManager/web/src/types.ts`：新增 `GlobalSettingItem` / `GlobalSettingsState`；`App.tsx` 增加 `/configuration/global-settings` 路由（按 view 权限）；`Layout.tsx` 增加 `global-settings` 图标；`styles.css` 新增 `.global-setting*` 列表/开关/状态/移动端样式。

## 验证

- 后端：`gofmt`；`go test ./internal/api -run 'TestGlobalSetting|TestParseGlobalBoolSetting|TestValidateUpdateGlobalSettingRequest' -count=1` 通过；`go test ./...` 全绿。
- 前端：改动文件 ESLint 通过；`npm run build` 通过（仅既有大 chunk 警告）。
- 正式库只读探查确认：当前 `usr_hash_info` 没有 `是否启用俱乐部额度` 行，也无匹配额度/全局/开关/启用的候选键，首次默认启用显示符合缺省设计；系统配置父模块 id=30，现有子模块无 `configuration.global-settings`，迁移用自增 id 避免冲突。

## 未验证 / 下一步

- 未用真实管理员登录态在浏览器实际点击开关/确认保存（避免在生产直接改全局额度开关）；后端状态机与回读审计由 Go 测试覆盖，线上仅核验资源、菜单/权限、鉴权、健康与初始 HASH 状态。管理员强制刷新 `/xuanmanager/` 后重新登录获取新权限/菜单即可看到「系统配置 → 全局设置」。
- 游戏端读取 `kbedm.usr_hash_info` 的 `是否启用俱乐部额度`（1/0）及缓存/生效时机由服务端实现核对；本轮改的是后台配置与写入 HASH，不包含游戏服逻辑。
- 工作区本轮改动未提交；其它任务未提交文件保留。

## 正式部署与验收（2026-12-23 17:35:47 — 17:35:49，服务器本地时间）

- 目标正式服 `8.153.70.197`，部署根 `/www/.xuanmanager`；Linux amd64 静态二进制 12,939,448 B，sha256 `5f9b3fe6560aff6503787cd48c8b50fd8c397bad5bceb81eabee40d2deb68461`，与线上一致。
- 前端线上 `web/index.html` sha256 `6f68375a…`、`assets/index-D9-h1m46.js` 1,241,612 B sha256 `9d1f8612…`、`assets/index-94Sd-tT_.css` 302,586 B sha256 `62acd362…`，均与本地构建一致；Caddy `http://127.0.0.1:28800/xuanmanager/` 200，引用新 JS/CSS，两资源 200；bundle 命中 `configuration/global-settings`（4 次）与 `global-setting-switch`。
- 进程：新 supervisor pid 6881 + 新 `/www/.xuanmanager/bin/xuanmanager` pid 6888，启动于 17:35:47；日志 17:35:47.892 `XuanManager started address=127.0.0.1:8891`，`/api/health` 200；`GET /api/configuration/global-settings` 与 `PUT .../club_quota_enabled` 未登录均 401。
- 迁移已自动应用（只读探针核对）：`mgr_schema_migration` 有 `088_global_settings.sql` applied_at `2026-12-23 17:35:48`；`mgr_module` id=67 parent=30 code=`configuration.global_settings` name=全局设置 route=`/configuration/global-settings` icon=`global-settings` sort=5 visible=1 enabled；`mgr_permission` 自增 id 5848/5849 为 view/update enabled，`mgr_role_permission` role1 已获两条。`kbedm.usr_hash_info` 中 `是否启用俱乐部额度` 当前 0 行（页面按默认启用显示，未改动业务值）。
- 回滚点：二进制 `/www/.xuanmanager/backups/xuanmanager.20261223-1736-globalsettings-rollback`（旧 sha256 `baf69e6a…`）；前端 `/www/.xuanmanager/backups/web.previous-globalsettings-20261223-1736`（旧 index 引用 `index-Dgw3Jn5y.js`）。回滚：`bash stop.sh` → 还原两者 → `bash start.sh`；迁移仅新增菜单/权限行，回滚旧二进制后可按需保留或清理该行。上传暂存 `incoming-20261223-1736-globalsettings` 已删除。
- 本轮部署源为当前工作区构建；未动游戏服、客户端和 `usr_hash_info` 业务值。
