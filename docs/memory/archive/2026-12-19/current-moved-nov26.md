# 2026-11-26 条目移档

## 2026-11-26 第二圈（第三张牌）不出牌：去重改用决策窗口

原文见 [`archive/2026-11-26/current-second-round-noaction.md`](archive/2026-11-26/current-second-round-noaction.md)。要点：第二圈不发「决策_信息_消息」→ captureId 不变 → 按 capture 去重会静默跳过；改为 `状态名+count_times+座位` 判窗口。

## 2026-11-26 策略「是否进等待中的房间」默认不进

原文见 [`archive/2026-11-26/current-waiting-room-flag.md`](archive/2026-11-26/current-waiting-room-flag.md)。要点：`allowWaitingRoom` 默认 false，`pickRoom` 跳过等待/准备房；用户 2026-11-26 明确不要兜底，严格按策略执行。

