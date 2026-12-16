# 2026-12-16 空位图标 V10 重设计实施

- 目录/分支：`/Volumes/SSD/qing`，`codex/club-ui`；未提交（本轮无提交/推送授权）。
- 依据：`design-previews/效果图V10-new/17-空位图标/01-空位图标-实机效果.png`、`02-空位图标-细节展示.png` 获用户确认“可以 实现到游戏中”。
- 改动文件：
  - `design-previews/效果图V10-new/_source/17-空位图标/`：`seat_icon.html`（半透明暗红玻璃底托+香槟金细双环+金色扶手椅浮雕；顶部高光/底部红反光全部烘焙为 PNG alpha）、`render_seat.js`（2x 导出 384×384 RGBA `seat_icon.png`）、`detail.html`、`apply_seat_icon.py`、`seat_icon_ids.json`、`preview_runtime_check.png`。
  - `assets/V10/17-空位图标/`：新增 `empty_seat_light.png`（384×384 2x，384 纹理）+ `.meta`（uuid5 命名空间 `…20261216cc17`）与 `17-空位图标.meta`。
  - `assets/resources/UI/panelGameView.prefab`、`assets/Scenes/drh8.fire`：把旧 `assets/V7/ingame_empty_seat_clean_v8.png` spriteFrame uuid `70f23be3…` 全部替换为 `empty_seat_light`，各 8 处（`坐下0..7`）；节点名/位置/大小/组件/层级未改。
- 验证（Cocos 预览 7456 + headless Chromium）：
  - 运行态 `坐下0..7` 八个 Sprite 的 spriteFrame 均为 `empty_seat_light`，纹理 384×384；运行时新建 96×96 Sprite 用该 frame 渲染正常（半透明金环扶手椅，与效果图一致），截图见 `preview_runtime_check.png`。
  - 默认场景无空位时 `坐下控制` 默认隐藏逻辑不变；未改脚本。
- 未验证：真实对局空位显示（本地无完整对局服）、原生真机/打包未验证；未提交。改前备份 `/tmp/drh8.fire.pre_seat_icons.bak`、`/tmp/panelGameView.prefab.pre_seat_icons.bak`。
