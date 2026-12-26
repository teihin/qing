# 2026-12-26 游戏内按钮点击音效替换

- 目录/分支：`/Volumes/SSD/qing`，`codex/club-ui`。
- 来源：`/Users/yy/Downloads/按钮.wav`（44.1kHz / 16bit / 单声道，0.1 秒）。
- 改动：`assets/resources/Audio/按键.wav` 原位置替换为新音频，保留原 meta UUID `4d653bb6-5734-4d56-847f-dcc62bab944e`，duration 更新为 0.1。点击音效统一由 `UIViewBase.PlayAudio("按键")` / `panelGameView.PlayAudio("按键")` 等原有路径加载，无需改脚本。
- 验证：Creator 已导入，预览 `cc.loader.loadRes("Audio/按键", cc.AudioClip)` 成功且 `duration=0.1`；未编译、未真机试听。预览时 Creator 自动改写的 `assets/resources/project.manifest`、`version.manifest` 已回退，不纳入本次改动。
