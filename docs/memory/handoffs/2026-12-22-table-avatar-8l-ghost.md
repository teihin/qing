# 2026-12-22 桌面玩家头像 8L 虚影

- 目录/分支：`/Volumes/SSD/qing`，`codex/club-ui`；未提交。
- 现象：玩家弃牌后头像上出现 8L 虚影。定位为 `assets/ImagesLuck/公用/头像2.png`（153×153 8L 菱形徽标），被桌面 8 个玩家 `PlayerInfo/Head` 的 `cc.Sprite` 作为底图引用；弃牌后玩家节点降到半透明，8L 底图透出。
- 处理：`assets/Scenes/drh8.fire` 与 `assets/resources/UI/panelGameView.prefab` 中各 8 个 `PlayerInfo/Head` 的旧 `头像2.png` Sprite 设为 `_enabled: false`；保留头像圆窗、遮罩、默认头像、布局与其他节点不动。
- 未改：`panelMain.prefab` 内个人信息头像的同一底图、图片资源及 UUID。
- 待验证：Creator 刷新场景后进房弃牌确认 8L 虚影消失。
