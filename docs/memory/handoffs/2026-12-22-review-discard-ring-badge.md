# 2026-12-22 牌局回顾非庄家头像显示“庄”修复

- 目录/分支：`/Volumes/SSD/qing`，`codex/club-ui`；未提交。
- 根因：`assets/V10/20-牌局回顾与文字牌谱/review_avatar_ring_discard_v10.png` 由 `gen_review_v12.py` 从参考图庄家弃牌行 `cy=530` 裁切，左上角把金色“庄”角标一起裁入；非庄家弃牌/休牌行启用 `环_弃牌` 后均显示庄印。脚本庄家判断和 DB `remark` 均正确。
- 处理：弃牌头像环改用干净弃牌行切图（与 `review_avatar_ring_open_v10.png` 一致，无庄印，保留 `.meta`/UUID `aa1245fa-cbe2-4d56-b148-dbe31f3e3b10`）；`design-previews/效果图V10-new/_source/34-牌局回顾V10/gen_review_v12.py` 的 `review_avatar_ring_discard_v10` 裁切坐标由 `(195,530)` 改为 `(195,332)`。
- 构建发布：Creator 2.4.13 重新构建 `build/jsb-link` 成功，8.0.90 热更包已生成并上传校验通过（`.hot-update-config.json` next_version 已自动变为 8.0.91）。
- 待验证：真机更新 8.0.90 后进入牌局回顾，仅真正庄家行显示“庄”，其余角色只显示头像环。
