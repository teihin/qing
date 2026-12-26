# 2026-12-26 牌局阶段音效替换

- 目录/分支：`/Volumes/SSD/qing`，`codex/club-ui`；来源 `/Users/yy/Downloads/牌局内音效/` 的 8 个 wav（大/丢/发牌/跟/结算/敲/切牌/休），属于四川扯旋音效交付包。
- 资源：`assets/resources/Audio/eff/` 下替换为 `大.wav`、`丢.wav`、`发牌.wav`、`跟.wav`、`结算.wav`、`敲.wav`、`切牌.wav`、`休.wav`，均为 44.1kHz/16bit/单声道 wav。
  - 原 `发牌/敲/丢牌/休牌.mp3` 及 meta 已移除，新 wav 沿用原 meta 的 UUID（发牌 `4c8d2293-…`、敲 `df10afb9-…`、丢 `fccc7494-…`、休 `9235aa66-…`）；`切牌.wav` 原位移除原文件并保留 UUID `13071848-…`；`大/跟/结算` 使用新 UUID（`592edb1e-…`/`4688bfd7-…`/`e3817237-…`）。
  - 未处理 `01_deal_8_players.wav` 等交付包其它文件；`发牌.wav` 是 0.135s 单张发牌声，对应现有逐张 `AnimateMoveOneCard` 调用，不另播八人整段发牌。
- 脚本：
  - `DrhPlayerLogic.ShowCurState` 动作音效：`-7` 丢牌改播 `丢`；`-5` 休牌改播 `休`；新增 `0` 大播 `大`、`-1` 跟播 `跟`；`-3` 敲仍播 `敲`。
  - `DrhPlayerLogic.ThrowCoinAnimate`：`bei_shu_type` 为 `-3`/`0`/`-1` 时不再叠播通用 `下注`，避免与敲/大/跟阶段音效重叠。
  - `DrhLogicMgr.StartGameCompare` 结算开始由 `下注` 改为 `结算`；`发牌`、`切牌` 名称不变沿用原调用。
- 验证：Creator 预览 `cc.loader.loadRes("Audio/eff/<名>")` 8 个均加载成功，时长分别为 大 0.675 / 丢 0.5 / 发牌 0.135 / 跟 0.54 / 结算 0.8 / 敲 0.66 / 切牌 0.85 / 休 0.48 秒；旧 `丢牌`、`休牌` 路径已不可加载。未编译/真机试听。
