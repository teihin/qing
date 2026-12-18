# 2026-12-18 NG 标识样式统一为应用图标风格

- 目录/分支：`/Volumes/SSD/qing`，`codex/club-ui`（未提交）。
- 需求：登录界面、更新界面、大厅顶部/底部 BAR 等所有 NG Logo 位置统一为 Android/iOS 应用图标样式：黑色圆角底 + 红色 NG 徽标 + 白色 POKER 字体（母版 `build-templates/.../AppIcon.appiconset/Icon-1024.png`）。
- 替换切图（尺寸/`.meta`/UUID 均保持不变，直接覆盖，未新增或改名资源）：
  - `assets/V10/01-登录界面/login_logo.png`（400×560）：400×400 应用图标居中，上下各 80px 透明；登录与更新界面共用。
  - `assets/V10/01-登录界面/register_brand.png`（600×96）：黑圆角图标 + 母版 POKER + PRIVATE CLUB，注册/重置弹窗共用。
  - `assets/V10/02-大厅/lobby_brand.png`（184×184，
    `.meta` 的 width/height/subMeta 尺寸由 600×128 同步更新为 184×184，UUID 不变）：完整应用图标；大厅 `大厅品牌` 节点由 300×64 放大为 92×92（左 30 / 上 30；pos [-299,591]，Widget hc=-299、top=30、original 92×92），不再使用「小 NG 图标 + 大 POKER 字」分离组合。
  - `assets/V10/02-大厅/lobby_nav_center.png`（216×216）：完整应用图标，用于大厅底部 BAR 居中图标。
  - `assets/V10/07-弹窗/settings/st_logo.png`（226×238）：226×226 应用图标垂直居中，用于系统设置与密码弹窗。
- Prefab：
  - `assets/resources/UI/panelLogin.prefab`：`登录LOGO/label`（旧白色 POKER 字）`_active=false`；登录/更新主标识节点位置与尺寸不变，新图标已含 POKER，避免重复。
  - `assets/resources/UI/panelUpdate.prefab`：`V10品牌/POKER字` `_active=false`。
  - `panelMain.prefab`：`大厅品牌` 节点尺寸/Widget/Transform 已如上调整（原文件为单行压缩 JSON，必须文本定点替换，不能整体格式化）；底部 `发现`（lobby_nav_center）、设置 `st_logo` 节点无需改动，仅资源替换生效。
- Web 加载层：`assets/scripts/common/WebLoadingManager.ts` 内联 `ICON` 替换为 208×208 新应用图标 WebP，移除图标下方重复的 `NG POKER` 品牌字；`.qing-mark` 圆角/边框/阴影改为与黑红图标一致。
- 生成脚本：`design-previews/效果图V10-new/_source/25-NG品牌统一/gen_ng_brand_assets.py`（默认覆盖正式资源）；预览脚本 `build_ng_brand_preview.py`。
- 效果图：`design-previews/效果图V10-new/25-NG品牌统一/01-NG品牌-应用图标风格统一.png`、`02-登录界面-新标识效果.png`、`03-大厅顶部-新标识效果.png`。
- 验证：PNG 尺寸与 meta 一致、透明圆角/bbox 检查；Prefab JSON 仅 `_active` 改动 1 行/文件，引用有效；未做 Creator 导入/构建、网页运行态截图与真机。
- 未包含：`assets/ImagesLuck/游戏内/LOGO.png`（旧 BF，隐藏节点）、`dijiuhwang_logo.png`（地九王）等非 NG 标识；`assets/ImagesLuck/大厅LOGO动画` 未被任何 Prefab 引用，未处理。

## 追加（2026-12-19 横版牌匾全量复用）
- 其余界面统一改用 `assets/V10/01-登录界面/login_logo_plaque.png`（sprite uuid `c8ce0878-962d-42a5-91bf-45997daabf38`），不新增切图：
  - `panelLogin.prefab`：`注册弹窗/注册资料框/8L徽标`、`重置密码弹窗/重置资料框/重置徽标` 190×38 → 230×81。
  - `panelUpdate.prefab`：`V10品牌`/`NG方块` 200×280 → 480×169；`V10品牌` Widget `_top` 280 → 336（保持中心 y=420），`_originalWidth/Height` 480/169；`POKER字` 保持隐藏。
  - `panelMain.prefab`：`设置/V8盾牌`、`修改登陆密码/V8盾牌`、`修改交易密码/V8盾牌` 226×238 → 380×134，位置不变。
  - `排行榜.prefab`：`广告/V8盾牌` 138×193 → 168×59，位置不变。
- 旧 `login_logo.png`/`st_logo.png`/`register_brand.png` 文件暂保留不删，已无 Prefab 引用；仅静态校验，待 Creator 导入/构建/真机确认。

- 修复启动报错 `TypeError: target.on is not a function`：`panelMain.prefab` 中 8 个 `cc.Toggle`（过滤 `全/小/中/大/有空位` 与底部 `俱乐部/推广/我的`）的 `_N$target` 误指向 `cc.Sprite` 组件（391/410/429/448/468/1558/1567/1576），导致 `Button._applyTarget/_registerTargetEvent` 在 `__preload` 时对非 Node 调 `.on`。已全部改为对应 `Background` 节点（387/406/425/444/464/1557/1566/1575），仍为单行压缩 JSON。

- 修复点击房间列表报错 `Cannot read properties of null (reading 'active')`：`panelMain.onButtonClick` 私密房判断原本只找旧模板子节点 `私密房`/`状态`；V10 卡片改为 `私密` 且无 `状态`。已兼容两者：`私密房 || 私密` 均判空，旧 `状态` 存在时才判断 `状态_参与过`，否则弹房号输入。
