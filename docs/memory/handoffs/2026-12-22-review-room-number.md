# 2026-12-22 牌局回顾弹窗右上角房间号

- 目录/分支：`/Volumes/SSD/qing`，`codex/club-ui`；未提交。
- UI：`assets/resources/UI/panelGameView.prefab` 与 `assets/Scenes/drh8.fire` 的 `牌局回顾` 下各新增 `房间号` Label（复制 `奖池` Label 样式：PingFF 24、行高 30、暖白 `#F4ECE0`、1px `#22080C` 描边、右对齐、`cc.Widget` 贴右上 `right=26, top=64`，宽 240×32），位于右上角地九王徽标上方，避免与标题/徽标重叠。
- 脚本：`assets/scripts/UI/panelGameView.ts` 新增 `UpdateReviewRoomNum(root)`，在 `UpdateReviewChrome()` 中刷新；房间号优先 `Account.roomID`，其次 `gameLogic.strMsgRoomID`，再回退 `RoomFrame/roomnum`，显示格式 `房间号：xxxx`；无效或 `"0"` 时隐藏。
- 预览：design-previews/效果图V10-new/81-牌局回顾房间号V37/01-牌局回顾-房间号预览.png（静态渲染，显示占位 000000）。
- 待验证：Creator 导入刷新、进房打开牌局回顾确认账号/消息房间号显示正确。
