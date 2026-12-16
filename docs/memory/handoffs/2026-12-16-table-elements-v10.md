# 2026-12-16 桌面元素（资源条 / BF 筹码 / 地九王）重设计预览

- 状态：**已实施进游戏**（2026-12-16，用户确认后落盘；详见文末实施记录）。分支 `codex/club-ui`，工作目录 `/Volumes/SSD/qing`。
- 用户目标：把实机截图里圈出的三处桌面元素全部重新设计——① 圈芒/皮池两行资源条背景、② BF 圆形筹码、③ 中部「地九王」标题 Logo，先给效果图。

## 交付

- `design-previews/效果图V10-new/18-桌面元素重设计/01-桌面元素-实机效果.png`（750×1624，用户截图裁切去绿圈/旧元素后合成新素材）。
- `design-previews/效果图V10-new/18-桌面元素重设计/02-元素细节展示.png`（1500×2620，三段细节 + 小尺寸检查）。
- 源文件 `design-previews/效果图V10-new/_source/18-桌面元素重设计/`：
  - `capsule.html` → `capsule_bg.png`（460×140 2x 资源条底托，230×70 显示）
  - `chip.html` → `bf_chip.png`（256×256 RGBA 筹码）
  - `logo.html` + `gen_logo_text.py`（行楷字层 `logo_title.png`）→ `dijiuhwang_logo.png`（600×200 2x，300×100 显示）
  - `label_circle.png` / `label_pi.png`（旧圈芒/皮池字标去青边暖金版）、`capsule_preview.png`、`detail.html`、`compose_mockup.py`、`render_assets.js`、`render_detail.js`

## 视觉

- 延续 V10 黑红玻璃 + 香槟金 + 红反光体系（同 16 游戏内图标 / 17 空位图标 / 15 牌局设置轻量版），去掉旧青蓝玻璃与蓝色盾底/蓝钻。
- 资源条：暗酒红玻璃胶囊、香槟金双层渐变外圈、斜向高光、底部红反光、微细菱形暗纹、带星芒的金色分隔线、右端小金菱形。
- 筹码：宝石红漆面 + 香槟金外圈 + 8 块暖象牙嵌块 + 象牙珐琅中心盘（金珠环）+ 深红 BF 浮雕字 + 底部厚边。
- 地九王：行楷金漆立体字（暗酒红挤出/描边）+ 暗酒红黑漆牌匾 + 双层金边 + 红宝石菱形顶/底/侧饰件。

## 定位到的旧资源（后续实施用）

- 资源条底托：`assets/V7/游戏内/芒果背景框_460x140.png`（prefab/drh8 引用 uuid `1846fe7f-2738-4b77-b8e0-e0f96eb9389a`）；节点 `ExShow/芒池`（230×70，子：名称/几芒/num）、`RoomFrame/底分`（230×70，子：皮池/num copy/num），两行间距 56.3。
- 圈芒/皮池字标：`assets/V7/游戏内/圈芒_100x60.png`、`皮池_100x60.png`（旧图带青色描边；新稿已生成去青边暖金版 `label_circle.png` / `label_pi.png`）。
- BF 筹码：`assets/ImagesLuck/游戏内/pai_1.png`（100×100，uuid `a0014597-2780-460f-b62a-f26c6665bc37`）；`panelGameView.prefab` 中 `goldshow/coin` Sprite 即引用它，实机截图共有 6 处（3 处下注位约 35px + 3 处名字条约 34–35px）。
- 地九王：`assets/V7/游戏内/地九王_300x100.png`（uuid `98b5e4bc-28c0-4d5e-b987-ab4ea1c3a53f`）；节点 `RoomFrame/info/类型/地九王`（300×100，scale (1,0.7)，实机截图中约 190×55 居中）。

## 待办（确认后）

- 按用户确认结果把 `capsule_bg.png`、`bf_chip.png`、`dijiuhwang_logo.png`（及可选新字标）落到 `assets/V10/18-桌面元素/` 并替换 `panelGameView.prefab` 与 `drh8.fire` 对应 SpriteFrame；做成 2x 切图并核对实机 750×1624 / 1334 布局、文字与筹码清晰度。
- 未验证：本稿只在静态效果图确认，未进游戏、未真机、未构建。
## 实施记录（2026-12-16）

- 用户确认“可以，实施到游戏中吧”；脚本 `_source/18-桌面元素重设计/apply_table_elements.py`。
- 新资源写入 `assets/V10/18-桌面元素/`（2x，meta 沿用 `menu_panel_4.png.meta`，`packable:false`）：
  - `mang_pool_bg.png` 460×140，sf uuid `85da3d14-3bb1-5c9d-96a7-5ebb6db4baff`（替旧 `1846fe7f-2738-4b77-b8e0-e0f96eb9389a`）
  - `bf_chip.png` 256×256，sf uuid `477a1a39-f94c-580d-92d2-698901e7ee0b`（替旧 `a0014597-2780-460f-b62a-f26c6665bc37`）
  - `dijiuhwang_logo.png` 600×200，sf uuid `dafd4f25-6863-5ac2-850d-5db50da5762a`（替旧 `98b5e4bc-28c0-4d5e-b987-ab4ea1c3a53f`）
- 引用替换（纯 uuid 文本替换，未重排 JSON；旧图与旧 meta 保留未删）：`panelGameView.prefab` 19 处、`drh8.fire` 19 处、`coin.prefab` 1 处、`panelTalk.prefab` 1 处；备份 `/tmp/table_elements_pre.bak/`。
- 五张字标 `assets/V7/游戏内/{圈芒,皮池,休芒,揍芒,芒果}_100x60.png` 原地去青边改暖金（保留 uuid，备份 `bak/labels/`），与效果图一致并保证状态切换后四条资源条风格统一。
- 验证：`/update-db` 后 Playwright 加载 `drh8` 运行态确认 3 个新 spriteFrame 已在对应节点生效（地九王 300×100×0.7、两处胶囊 230×70、16 个 `bf_chip` 节点 35×35）；强制显示 `ExShow/芒池`、`RoomFrame/底分`、`地九王` 在 750×1624 截图 `/tmp/table_el_game.png`，文字/分隔线与新底托对齐、筹码/标题清晰无错位。
- 未验证：真实对局/登录流程下状态切换与飞金币/聊天筹码实际显示、1334 画布、Creator 手动构建与真机。
