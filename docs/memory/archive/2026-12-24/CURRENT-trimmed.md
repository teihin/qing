# 2026-12-24 CURRENT 归档片段

## 2026-12-22 游戏推广母版删两行说明（已改图，待 Creator/真机验证）
- 按用户截图要求删除游戏推广弹窗中两行说明文字：`assets/V10/42-新一批/pm_plate.png` 中用 OpenCV inpainting 擦除「长按识别二维码 · 自动绑定邀请关系」「保存图片后，可直接发送好友，扫码自动绑定」，其余区域未动；`panelMain.prefab` 的 `推广二维码/V7游戏推广母版` 自动生效，无需改 Prefab/脚本。已做局部裁剪确认无残留；待 Creator 导入与真机确认。见[交接](handoffs/2026-12-22-promo-plate-v35b.md)。

## 2026-12-22 成员列表四态状态 V34（已落地；位置已由 V41 调整）
- `assets/V10/77-成员状态V34/` 12 张四态切图与行模板隐藏引用、`statusSkin`/`statusRefFrame` 逻辑；待 Creator/真机验证，未提交。见[交接](handoffs/2026-12-22-member-status-colors-v33.md)。

## 2026-12-22 牌局回顾房间号
- 右上角新增房间号 Label，`UpdateReviewChrome` 刷新账号/牌桌/界面房间号；改 prefab/场景，见[交接](handoffs/2026-12-22-review-room-number.md)。

