# 2026-12-26 左侧牌局菜单换新美术

## 目标与改动
- 按用户新参考图替换牌局菜单整套视觉：外框改为细金边圆角框 + 顶部黑底金红标题「牌局菜单」，8 个圆形黑玻璃金边按钮（金色图标与文字、底部红色高光）。
- 贴图：`assets/V10/13-牌局菜单/menu/` 下 `btn_stand/buyin/seat/handrank/settings/contact/exchange/exit.png` 均按 290×290 重新裁切；`menu_panel_4.png`（960×1318）与 `menu_panel_5.png`（960×1573）由参考图去除按钮后重建，五行版为同风格中段直边延长。
- 资源 UUID 不变，仅更新面板 `.meta` 尺寸；`panelGameView.prefab` 与 `assets/Scenes/drh8.fire` 内嵌副本同步改：ConfigMain 尺寸 497.4219×683、Widget `_left=24`（原 -11.7109 导致贴边/裁切）、x=-102.2891；Layout cellSize 150.2629（与按钮等大，Cocos Grid 行距=childH+spacingY）、padding L/R/T/B 74.0/73.5/106.262/29.576、spacingX/Y 49.0/-17.9629；九个按钮尺寸 150.2629 并更新首帧坐标，联系上级红点改为 (52.3,49.2)。`panelGameView.ts` 无需改，`RefreshConfigMainSize()` 按新布局参数计算 4/5 行高度并切换 `menu_panel_4/5`。
- 未提供「解散房间」新图，保留原 `btn_dissolve.png` 及 5 行逻辑。

## 验证
- 已做静态 JSON 校验、贴图尺寸/透明边预览、4 行与 5 行合成预览：`design-previews/牌局菜单/牌局菜单-落地预览.jpg`。
- 未执行 Cocos Creator 导入/编译/真机验证，未提交推送。

## 下一步
- 用户确认后提交推送；编辑器刷新资源检查圆角、文字清晰度与 red dot。

## 2026-12-26 修正
- 实机截图发现 ConfigMain 左侧贴边裁切、Cocos Grid 以按钮实际宽+spacing 排列导致列距/行距偏小且面板高度变形成 665：已恢复按钮 150.2629 + spacingX=49.0 / spacingY=-17.9629（行距 132.3），padding 调整使两列左右对称、上下完整落在面板内；Widget `_left=24`，x=-102.2891。预览 `design-previews/牌局菜单/牌局菜单-750画布预览.jpg`。

## 2026-12-26 收窄面板 + 黑色半透明底
- 按实机反馈将外框横向收窄并增加黑色半透明内底：将源图外框与标题分层，外框横向缩至 849 宽、标题保持原尺寸居中；圆角内底填充 RGB(7,8,12) 约 80% 不透明。新 `menu_panel_4.png` 849×1318、`menu_panel_5.png` 849×1573（中段直边延长 255px），UUID 不变，仅更新 meta 尺寸。
- ConfigMain 宽改为 440.0（高 683.0 / 五行 815.3009 不变），Widget `_left=24`、x=-131.0；Layout `_layoutSize` 440×683、paddingLeft/Right=45.0、paddingTop=106.262、paddingBottom=29.576、spacingX=49.0、spacingY=-17.9629、cellSize=150.2629；两列按钮中心 x=-99.86855 / +99.39435，四行 y=160.10655/27.80655/-104.49345/-236.79345，关闭上层移至 (170.0,275.6042)，prefab 与 `drh8.fire` 同步。
- 预览：`design-previews/牌局菜单/牌局菜单-窄版黑底预览.jpg`、`牌局菜单-窄版黑底五行预览.jpg`；静态 JSON 校验通过，未 Creator 编译/真机验证，未提交推送。
