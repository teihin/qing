# 2026-12-26 牌桌当局赢家头像火焰环

- 目录/分支：`/Volumes/SSD/qing`，`codex/club-ui`；基于 `c6cabb76` 未提交。
- 目标：在牌桌内（`panelGameView`/`drh8.fire`）每一手结算结束后，仅在当局赢家（`is_win == "True"` 且本局赢分 >0）头像上播放一遍 `/Users/yy/Downloads/Avatar_FX/winner_fire` 火焰环（约 1 秒）后自动隐藏，贴近头像圈。此前误加到结算详情页 `panelRecordInfo` 的节点和脚本已回退。
- 改动：
  - 新增 `assets/ImagesXYPK/动画/赢家火焰/`：`winner_fire_ske.json`（armature `winner_fire`、动画 `play`，24 帧 24fps，aabb -109,-107,218×216）、`winner_fire_tex.json`、`winner_fire_tex.png`（1536×1024 图集）及 meta。
  - `assets/resources/UI/panelGameView.prefab` 与 `assets/Scenes/drh8.fire`：8 个 `PlayerInfo/Head` 下各新增子节点 `赢家火焰`（`dragonBones.ArmatureDisplay`，armature `winner_fire`、animation `play`、playTimes 0；pos 0,0，scale 0.5 与同 Head 的 `敲` 一致，默认 active=false，挂在 Head 子节点末尾）。两文件新节点共用同一组 PrefabInfo fileId。
  - `assets/scripts/logic/DrhPlayerLogic.ts`：新增 `transWinnerFire` 缓存与 `SetWinnerFire(bShow)`：显示时激活、播放一遍（`playAnimation("play", 1)`）、同时收起同头像的 `敲` 环，1.05 秒后自动隐藏；隐藏时关闭节点；`winnerFireSerial` 防止旧定时器误收新一轮。`GetRoundWinScore()` 解析 `round_score` 第 4 段。`UpdateUserInfo` 留座/init/ready/leave/空位分支同步调用隐藏。
  - `assets/scripts/logic/DrhLogicMgr.ts`：`StartGameCompare` 收集 `is_win == "True"` 且 `GetRoundWinScore() > 0` 的赢家，先清掉所有火焰，再在 `UpdateRoundScore(true)` 同一时刻为这些赢家 `SetWinnerFire(true)`；`StartGame` 与 `HideRoundCardsOnTable` 中收起所有火焰。
- 对齐：`Head` 90×90、头像 `img` 86×86；火焰 aabb 218×216 与 `敲` 的 206×202 同量级，沿用 `敲` 的 scale 0.5，亮带半径约 45–46px，正好贴头像圈。
- 验证：Creator 已重新导入 prefab/scene（library 内各 8 个 `赢家火焰`）；headless 预览实例化 `UI/panelGameView` 确认 8 个节点位置/缩放正确，激活后火焰环贴合 90px 头像；`GetRoundWinScore` 对正/负/0 分别返回 100/-50/0，`SetWinnerFire(true)` 后 0.5 秒仍显示、1.3 秒自动隐藏，手动隐藏后不受旧定时器影响。预览图 `design-previews/赢家火焰/牌桌赢家头像火焰预览.jpg`。
- 未完成：未编译/热更/真机验证当局结算实际触发与多局切换；代码已提交推送 `b8651617`。
