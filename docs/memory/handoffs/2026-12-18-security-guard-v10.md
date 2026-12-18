# 2026-12-18 安全卫士 V10 实施

- 目录/分支：`/Volumes/SSD/qing`，`codex/club-ui`（未提交）。
- 需求：按 `design-previews/效果图V10-new/24-安全卫士/` v4 定稿 1:1 实现：牌桌右下角麦克风上方新增祖母绿盾牌入口，点击弹出「安全卫士 / 封禁名单」双 Tab 弹窗；展示近 30 天/近 3 天封禁人数与封禁名单；数据由后台「封号管理」独立配置，游戏端仅展示。
- 游戏端切图：`assets/V10/25-安全卫士/sg_*.png` 13 张，生成脚本 `design-previews/效果图V10-new/_source/24-安全卫士/gen_security_assets.py`，UUID 固定于 `security_ids.json`（含目录 `.meta`）。
- Prefab：`assets/resources/UI/panelGameView.prefab`
  - `RoomFrame/安全卫士入口`（104×104，Widget 贴右下：right=0 / bottom=146，盾牌子节点 `盾牌`，cc.Button）；
  - 根节点新增 `安全卫士` 全屏弹窗（默认隐藏，Widget 拉伸；`遮罩` 压暗 150 + BlockInputEvents；`面板` 672×786 中心 Widget vc=+59；`主Tab`/`名单Tab`、`Tab底`、`安全卫士Tab0/Tab1`、`安全卫士关闭`；名单用 `cc.ScrollView` + `view/Mask` + `content` 纵向 Layout，行模板 `行模板` 克隆）。
  - 写入脚本 `_source/24-安全卫士/patch_security_prefab.py`（可重复执行并 GC 孤立对象）。
- 场景：`assets/Scenes/drh8.fire` 内嵌副本同步 `安全卫士入口` 与 `安全卫士` 子树，脚本 `_source/24-安全卫士/sync_scene_security.py`。
- 客户端脚本：`assets/scripts/UI/panelGameView.ts` 新增 `InitSecurityGuard` / `OpenSecurityGuard` / `SelectSecurityGuardTab` / `RefreshSecurityGuardView` / `RebuildSecurityGuardList` / `RequestSecurityGuardData`；`onButtonClick` 处理入口、关闭、双 Tab；`CloseAllShow` 一并关闭。数据请求 `GET http://{HHHH}/xuanmanager/api/game/security-guard`（8 秒超时，静态展示，无登录）。
- 服务端：`XuanManager/server/internal/api/security_guard.go`
  - 公开只读：`GET /api/game/security-guard`（CORS `*`，no-store，返回 `{banCount30d, banCount3d, entries:[{name,playerId,reason,days}]}`）；
  - 后台读写：`GET /api/game/bans/public-config`（`game.ban.view`）、`PUT /api/game/bans/public-config`（`game.ban.create` + 审计），存储于 `mgr_platform_setting` 键 `security_guard.public_config`，保存后清 10 秒缓存；未配置时返回 0 / 0 / 空名单。
  - 新增单测 `security_guard_test.go`。
- 后台前端：`XuanManager/web/src/pages/SecurityGuardConfigPanel.tsx` 嵌入封号管理页，支持配置两个封禁人数与最多 100 条封禁名单（昵称/展示 ID/违规原因/3 或 30 天）；`styles.css` 增加 `.sg-config-*` 样式。
- 验证：
  - 服务端：`/opt/homebrew/bin/go test ./internal/api -run TestNormalizeSecurityGuardConfig`、`go build ./...`、`go test ./internal/api` 通过。
  - 后台前端：`npm run build` 通过；改动文件 eslint 0 报错（仓库既有 automation 页面 eslint 报错与本次无关）。
  - Prefab / fire：JSON 结构、`__id__` 边界、父子引用一致；布局按 750×1624 与 1334 两档换算（面板居中上移 59，入口悬挂底部 146+52）。
- 未验证：Cocos Creator 导入/构建、网页运行态截图、真机；本轮未提交。

## 正式服部署（2026-12-18 22:07）

- 目标：正式服 `client_update@8.153.70.197:2233`，部署目录 `/www/.xuanmanager`（`154.37.155.17` 为测试服，未部署）。
- 产物：Linux amd64 静态二进制 `bin/xuanmanager` sha256 `bd3d1cd590a26f60e1630625931827f86f55d36b62971a741df72b7b2a70b4c4`；前端 `index-COTk2YD6.js`（sha256 `f3df00fc51e3389994fd04973812be4d576d0eadc3c2277bfbf3c8cee4c516a7`）/ `index-kIdfLJaH.css`。
- 备份：`bin/xuanmanager.bak-security-guard-20261218-220710`、`web.bak-security-guard-20261218-220710`（旧前端资源保留，旧首页引用的 `index-ClhsIaCd.js` 仍可访问）。
- 切换：`stop.sh` → `start.sh`，22:07:21 启动 `supervise.sh` 16448 / `bin/xuanmanager` 16455，`127.0.0.1:8891` 仅本机监听。
- 验证：
  - 本机与公网（`http://72679781.tjkdplus.com.cname.hcnamedns.com.:28800/xuanmanager/api/game/security-guard`）均返回 200：`{"data":{"banCount30d":0,"banCount3d":0,"entries":[]},"ok":true}`，带 `Access-Control-Allow-Origin: *` 与 `no-store`。
  - `GET /api/game/bans/public-config` 未登录 401（路由存在）；后台页面引用新包，JS 实测 hash 与本地 dist 一致，含封禁名单配置文案。
  - 日志显示轮播工作器启动、8891 启动、三个 agent WS 重连，无 error。