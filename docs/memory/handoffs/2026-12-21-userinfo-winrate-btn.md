# 2026-12-21 玩家信息「查看胜率」按钮 V20

- 目标：`assets/resources/UI/panelUserInfo.prefab` 的 `面板/查看`（原为透明底+`查看钻石`图标+`查看标题`Label+`查看价格`Label）。
- 素材：用户提供 RGBA 透明底 2017×780，按 alpha>10 裁切为 1685×620，保留阴影；擦除烘焙的「/ 10钻石」（x850..1285,y340..460 逐列上下插值），保留下方金色装饰短线与钻石/「查看胜率」；重采样为 3x 666×246 → `assets/V10/60-玩家信息-V20/user_winrate_btn_v20.png` + `.meta`（新 UUID）。
- Prefab：`查看` Sprite 换新 frame UUID `5bc611bd-d83e-4c5a-a833-99755bb6e19d`；`查看钻石`、`查看标题` 初始 hidden；`查看价格` 初始 active、位置改为 (29.4,-11.9)、font 14、色 (232,232,236)。
- 脚本：`panelUserInfo.ts RefreshViewButton` 始终隐藏旧图标/标题；锁定态价格文字动态 `/ N钻石` 或 `/ 免费查看`（font14），解锁态同位置显示「已解锁」（font16 灰）。
- 未验证：Creator 导入与实机预览未跑；未提交。预览 `design-previews/效果图V10-new/60-玩家信息V20/preview_winrate_btn.png`。
