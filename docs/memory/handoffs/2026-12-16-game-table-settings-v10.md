# 2026-12-16 牌局设置 V10 实施（弹窗 + 三套牌背 + 绯红默认桌面）

- 目录/分支：`/Volumes/SSD/qing`，`codex/club-ui`；未提交（本轮无提交/推送授权）。
- 依据：`design-previews/效果图V10-new/15-牌局设置/01-牌局设置.png`、`02-牌背三套.png`、`03-红色桌面.png`（用户已确认 1:1 落地）。
- 改动文件：
  - `assets/V10/15-牌局设置/`：新增 16 张 2x 切图及 `.meta`（`gen_settings_assets.py`）：`settings_panel_bg.png` 1476×2166（690×1035 弹窗 + 24 投影留白，显示 738×1083）、`settings_title_plate.png` 840×154（烘焙「牌局设置」，显示 420×77）、`settings_close.png` 112×112、`settings_header_table/back.png` 1040×88（显示 520×44）、5 张桌面缩略图 188×312、`settings_table_selected.png` 208×332、`settings_card_selected.png` 288×388、`settings_back_blue/red/green.png` 600×828、`settings_control_box.png` 1028×600（底框+分隔线+图标+文字烘焙）；另建 `15-牌局设置.meta`。
  - `assets/Scenes/drh8.fire` 与 `assets/resources/UI/panelGameView.prefab`：用 `patch_settings.py` 同时 patch 两处 `系统设置` 子树（保留节点名、Toggle/Button/脚本组件与层级）。`系统设置` 居中改为 `bk` (738×1083, sprite 新底板)，标题牌、关闭钮(56)、两组标题条、5 桌面(94×156, 红/蓝/绿/青/紫)与 3 牌背(132×182, 蓝/红/绿)、选中金框/对勾、控制区底框重排为最先绘制，内部三开关换 V10 红金 toggle(70×35)并定位到右列；旧 V8 图标/分隔线/Label/顶牌饰隐藏。
  - `assets/scripts/UI/panelGameView.ts`：`BindPlainToggles()` 由仅「牌背」扩展到同时绑定「桌面」Toggle（场景里桌面 Toggle 同牌背一样只有 cc.Toggle 无 cc.Button，原先点击不落盘），保留 `SyncExclusiveToggle` 仅管牌背。
  - `assets/resources/zuotype/`：桌面重排为 `1.png`=绯红默认(750×1624，`make_red_table`)、`2.png`=旧蓝、`3.png`=旧绿、`4.jpg`=旧青、`5.jpg`=旧紫（旧金棕被移除）；`牌背0/1/2.png` 与 `搓背0/1/2.png` 换为 600×828 矢量皇家蓝/宝石红/祖母绿；对应 `.meta` 尺寸已同步，uuid 未变。
  - `design-previews/效果图V10-new/_source/15-牌局设置/`：新增 `gen_settings_assets.py`、`patch_settings.py`、`replace_zuotype.py`、`settings_ids.json`。
- 验证（Cocos Creator 预览 + headless Chromium）：
  - `curl http://localhost:7456/update-db` 导入后加载 `drh8` 场景，750×1624 与 750×1334 截图均与效果图结构一致（弹窗/标题/桌面/牌背/控制区/开关无压叠、不裁切）；默认桌面即绯红。
  - 运行态点击：`桌面2` → localStorage `桌面=2`、`BK` spriteFrame=`2` 且互斥勾选；`牌背1` → localStorage `牌背=1`、勾选互斥；`BK1` spriteFrame 加载为 `牌背1`；`关闭上层` 点击后 `系统设置.active=false`。
- 未验证/未做：未在原生真机/打包版本验证；未提交；`牌背3/搓背3` 保持原样（不在允许列表）。原 zuotype 旧文件备份在 `/tmp/zuotype.pre_settings/`，场景/prefab 改前备份 `/tmp/drh8.fire.pre_settings.bak`、`/tmp/panelGameView.prefab.pre_settings.bak`。
## 追加：轻量版弹窗（公告弹窗语言）已 1:1 落地（2026-12-16）

- 依据：`design-previews/效果图V10-new/15-牌局设置/04-牌局设置-轻量版.png` 获用户确认；用户特别指出原效果图图标错位/杂点与 toggle 出框，落地时已同步修正。
- 改动：
  - `_source/15-牌局设置/gen_settings_light.py` 重写为同源生成器：生成 6 张 2x 切图 `assets/V10/15-牌局设置/settings_{panel,header_table,header_back,table_selected,card_selected,control_box}_light.png`（+meta，uuid5 命名空间 `…20261216cc15` 前缀 `light:`，记录 `settings_ids_light.json`）并合成 04 效果图；`clean_icon()` 取最大连通块外接框(+4px) 去掉 V7 sound/voice/table 图标右侧碎屑；控制区图标中心统一 x=42、文字 x=76；toggle 左边缘 = 框右 -22 -70（节点 x=200），完全在框内。
  - `_source/15-牌局设置/patch_settings_light.py` patch `drh8.fire` 与 `panelGameView.prefab` 的 `系统设置` 子树：`bk` 换 `settings_panel_light`(738×1083)、隐藏旧标题节点 `牌局设置`/`V8顶牌饰`；关闭钮 `popup_close`(46×46, pos 288,460.5)；标题条 pos y=361.5/143.5；桌面/牌背 y=259.5/28.5 与选中框 `*_selected_light`(104×166 / 144×194)；`V8控制区底框` 换 `settings_control_box_light`(514×290, pos y=-233.5)，三开关 pos (200,-136.5/-202.5/-310.5)，旧 Label/图标隐藏；节点名/组件/路径未改。
- 验证（headless Chromium，Cocos 预览 7456）：
  - 750×1624 与 750×1334 截图：轻量面板、图标对齐无杂点、toggle 完全位于控制区卡片内；截图存 `_source/15-牌局设置/preview_runtime_1624_light.png`、`preview_runtime_1334_light.png`。
  - 点击：桌面2→localStorage 桌面=2、BK frame=2、互斥勾选；牌背1→localStorage 牌背=1、互斥勾选、BK1 frame=牌背1；关闭上层→系统设置.active=false。
- 未验证：原生真机/打包未验证；未提交。改前备份 `/tmp/drh8.fire.pre_light.bak`、`/tmp/panelGameView.prefab.pre_light.bak`。

## 追加：牌背顺序改为红色第一 / 默认红色（2026-12-16）

- 需求：牌局设置→选择牌背中，红色牌背从第 2 个调到第 1 个，默认牌背改为红色。
- 改动：
  - `assets/scripts/common/Tool.ts`（`GetCardBackIndex`）与 `assets/scripts/logic/PKCardInfoScript.ts`（`GetCardBackName`）：缺失/非法 `牌背` 时默认写入 `"1"`（红），合法值仍 `0蓝/1红/2绿`；已有 localStorage 的选择不强制迁移。
  - `_source/15-牌局设置/patch_back_order.py`（新增）：同步 patch `assets/resources/UI/panelGameView.prefab` 与 `assets/Scenes/drh8.fire` 的 `系统设置/设置/牌背`：位置改为 牌背1(红) -156 / 牌背0(蓝) 0 / 牌背2(绿) 156，层级红在蓝前，初始 Toggle/checkmark 改为红选中、蓝/绿未选中。
  - `_source/15-牌局设置/patch_settings.py`、`patch_settings_light.py`：`back_items` 改为红/蓝/绿顺序，避免重跑回退。
- 运行态验证（headless Chromium，Cocos 预览 7456，750×1624）：
  - 清空 `牌背` 重载：`GetCardBackIndex()` 返回 `"1"`、localStorage 写 `"1"`；设置面板顺序为 牌背1(红,-156,选中)、牌背0(蓝,0)、牌背2(绿,156)；牌桌 `BK1` 为 `牌背1`（红），搓牌遮罩为 `搓背1`。
  - 切换验证：选择牌背0 → localStorage `"0"`、勾选互斥、BK1/搓牌变 `牌背0/搓背0`；持久化 `"2"` 重载后 BK1 加载 `牌背2`。
  - 显示截图：`/tmp/cardback_settings.png`（红色第一已选）。
