# 2026-12-26 敲牌后骨骼动画替换

- 目录/分支：`/Volumes/SSD/qing`，`codex/club-ui`；基于 `e87a37d2` 未提交。
- 目标：用 `/Users/yy/Downloads/Avatar_FX/knock_red`（24 帧红色圆环）替换玩家头像「敲」DragonBones 动画，围绕头像外侧居中。
- 改动：
  - `assets/ImagesXYPK/动画/敲2/txk_ske.json`：armature `knock_red`、动画 `play`（24fps，24 帧，`playTimes:1`），补 `aabb`（-103,-101,206×202）与 `defaultActions.gotoAndPlay=play`；保留原 UUID。
  - `txk_tex.json`：图集 1536×1024、`imagePath=txk_tex.png`，SubTexture `f00~f23`；`txk_tex.png` 换新图；`txk_tex.png.meta` 保留 UUID，尺寸/裁剪更新为 1492×977（trimX22、trimY24）。
  - `assets/resources/UI/panelGameView.prefab`、`assets/Scenes/drh8.fire`：各 8 个 `PlayerInfo/Head/敲` 的 DragonBones 组件改 `_armatureName=knock_red`、`_animationName=play`；节点 pos(0,0) 不变，scale 由 0.8 调为 0.5，主环直径约 95px，紧贴 90×90 圆形头像外沿。
- 验证：JSON 与 16 个组件引用核对通过；合成预览 `design-previews/敲牌动画/新敲牌动画-对齐预览.jpg`（光环围绕头像居中）。
- 未完成：未在 Cocos Creator 导入/编译，未真机验证重启与循环播放；组件 `playTimes=0` 沿用旧循环设置，若只需单次需再调。未提交推送。
