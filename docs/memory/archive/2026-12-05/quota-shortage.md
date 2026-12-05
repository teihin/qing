# 2026-11-26 额度不足：直接报警停手（已归档自 CURRENT）

## 2026-11-26 额度不足：直接报警停手（用户确认）

- 用户确认「就是额度不够才坐不下」。改：`坐下_事件` 回 **769 / 301** → 直接 `markFundShortage()`
  （后台 FundShortage 告警 + 停止一切坐下动作 + 60s~300s 退避重探），**不再换座/加码重试**；
  `sendSit` 增加 `fundShortage` 守卫（缺额期间不发任何坐下）；告警文案改为「俱乐部额度/积分不足」。
- 另：预坐回包走 `onGameCommand`，已按 200/0x200/512 判成功并设 `presitOk`。
- 状态展示：机器人状态新增 **`shortage`（额度不足）**。后端 `FundShortage` 事件 → 不在座时 `status='shortage'`，
  `FundRestored` → 回 `idle` 并清 last_error；前端 `shared.tsx` 加 `shortage: "额度不足"`、机器人筛选也加该项；
  客户端事件的 60 秒节流改为 10 秒（否则重启后可能一次都不上报）。后端与 `web/` 已部署到测试服。
  **补丁**：`RoomLeft/RoomClosed` 会把 status 刷回 `idle`，导致列表看不出额度不足 → 改为 `IF(status='shortage','shortage','idle')`；
  已把现存的 3 台回填成 `shortage`。前端需强刷（Ctrl+Shift+R）才能看到新的状态标签。
