# 2026-12-22 切牌动画三套牌背

- 目录/分支：`/Volumes/SSD/qing`，`codex/club-ui`；未提交。
- 目标：切牌动画基于最老版本含 3 手（顶部手/底部手/放牌手）的合图恢复手部，再用当前牌背 0/1/2 替换 9 个牌面，保留最老版白色卡牌边框，不改骨架/JSON/Prefab/场景。
- 图集：
  - `assets/ImagesLuck/动画/切/hand_tex.png` = 最老版本 `29d6125d` 原图（含手）＋9 个牌面替换为 `牌背0`。
  - `assets/resources/zuotype/切牌动画牌背1.png`、`切牌动画牌背2.png` = 同一最老版底图＋9 个牌面替换为 `牌背1/2`。
  - 替换方式：对每个牌面旧彩色区域做内轮廓 mask，保留最老版白边与叠牌厚度；将当前牌背按透视四点 warp 进内面并裁剪，白底兜透明圆角；手部像素与最老版逐像素一致。
- 脚本：`panelGameView.ts` 的 `InitCutCardBack/RefreshCutCardBack` 已按 `Tool.GetCardBackIndex()` 在 `displayQP1/2/3` 上切换 `dragonAtlasAsset`（base=牌背0，资源 1/2 为新变体图集）。
- 预览：`design-previews/效果图V10-new/80-切牌动画牌背V36/03-恢复手部白边三套牌背预览.png`；待 Creator 导入与进房实测。
