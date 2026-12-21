# 2026-12-21 游戏内回座按钮替换

- 目标：`panelGameView.prefab`（及 `drh8.fire` 引用）节点 `回座`（索引 338，194×64，子 Label 原本隐藏）使用 `assets/ImagesLuck/游戏内/回座.png`。
- 素材：用户提供 RGBA 透明底 2025×776；按 alpha>10 裁切 1592×516 加 8px 透明边，预乘 alpha 缩放为 3x 582×192，保留原金属边框/红黑玻璃/「回座」烘焙字与透明阴影，无抠图残边。
- 覆盖 `assets/ImagesLuck/游戏内/回座.png` 并更新 `.meta`（UUID `7ea381ba-b4e1-4cfe-bdc8-8a70e77c26dd` 不变，width/height 582×192，trimType none，packable false），Prefab/Scene 无需改动。
- 预览 `design-previews/效果图V10-new/61-游戏内回座按钮/preview_huizuo_btn.png`；未验证 Creator 导入/实机，未提交。
