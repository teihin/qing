# 2026-12-22 切牌动画三套牌背

- 目录/分支：`/Volumes/SSD/qing`，`codex/club-ui`；未提交。
- 目标：切牌动画跟随玩家当前牌背 `牌背0/1/2` 动态显示对应牌面，不改 DragonBones 骨架、图集坐标、动画时长与播放逻辑。
- 图集资源：
  - `assets/ImagesLuck/动画/切/hand_tex.png` 作为牌背0（9 个牌背子图区域已替换，手部区域逐像素保持）。
  - 新增 `assets/resources/zuotype/切牌动画牌背1.png`、`切牌动画牌背2.png`（均 1376×892，与 `hand_tex` 同 9 个牌背矩形和透视四角，手部复用原图像素）。
- 脚本：`assets/scripts/UI/panelGameView.ts` 新增 `cutBackAtlasBase/cutBackAtlasMap/cutBackFrames/cutBackCurrentKey`，`InitCutCardBack` 预加载 1/2 图集，`RefreshCutCardBack` 按 `Tool.GetCardBackIndex()`（`0/1/2`）在 `displayQP1/2/3` 上切换 `dragonAtlasAsset`；1/2 通过新建唯一 `_uuid` 的 `DragonBonesAtlasAsset` 变体避免 `CC_JSB` 下替纹理不生效；`UpdateBackImg()` 和 `onLoad` 赋值 `displayQP1/2/3` 后均触发刷新。
- 未改：`hand_ske.json`、`hand_tex.json`、`panelGameView.prefab`、`drh8.fire` 及切牌播放代码。
- 预览：`design-previews/效果图V10-new/80-切牌动画牌背V36/02-切牌动画三套牌背预览.png`；待 Creator 导入、TS 编译与进房实测切换 1/2 牌背。
