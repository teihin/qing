# 2026-12-23 归档：CURRENT 精简条目

## 2026-12-22 大厅房间列表头像与名字放大（已改 Prefab/脚本，待 Creator/真机验证）
- 按用户反馈两次放大 `panelMain.prefab` 房间对象模板（节点 156）8 个玩家槽位，最终为：头像 mask/img 64×64、头像环 80×80、空位图标 68×68、名字 Label 16 号（行高20、节点 80×20、y -43）；两侧列 x=±134，四行槽位重心均分 y=134/42/-50/-142，确保放大后相邻槽位与名字不重叠、名字不贴卡片边；`ScrollItem.ts` 的 `FormatPlayerName` maxWidth 11→9。TS 转译 0 诊断、8 槽位尺寸与间距静检通过并合成预览确认；未做 Creator 导入与真机验证，未提交。见[交接](handoffs/2026-12-22-lobby-room-avatar-v35c.md)。

## 2026-12-22 表情弹窗六道具 V35（已落地，待 Creator/真机验证）
- 按确认效果图把表情弹窗 6 个道具改为 亲嘴、机枪、炸弹、Nice、抓鸡、鲨鱼：新增 `assets/V10/78-表情道具V35/` 六枚切图及 `.meta`（kiss/gun/bomb/nice/chicken/shark）；更新 `assets/V10/21-玩家信息弹窗/userinfo_v11_emote_panel.png` 去除旧烘焙名并烘焙新名称；`panelEmote.prefab` 重命名六个卡片节点（脚本按节点名派发点击）、替换图标 SpriteFrame 并调整尺寸位置；`panelEmote.ts` 的 `EMOTE_PROP_NAMES` 改为新六项，点击后动画直接指向 `DaojuManager` 已有 `亲嘴1/2、机枪1/2/3、炸弹1/2、Nice1/2/3、抓鸡1/2、鲨鱼1/2`。TS 转译 0 诊断、Prefab JSON/引用校验通过，按 Prefab 参数静态合成图与预览一致；待 Creator 导入、真机点击与实际动画播放验证；未提交。见[交接](handoffs/2026-12-22-emote-props-v35.md)。


## 2026-12-21 玩家信息查看胜率
- `panelUserInfo` 的 `查看` 换 `assets/V10/60-玩家信息-V20/user_winrate_btn_v20.png`；旧钻石/标题隐藏，`查看价格` 显示价格/已解锁。未提交。

## 2026-12-21 延时按钮
- 新增 340×340 圆钮金钟带指针切图 `hud_icon_delay.png`；Prefab/场景延时节点 85×85，x=324 对齐盾牌上方、间距 14（底锚定）。待 Creator/真机确认，未提交。见[交接](handoffs/2026-12-21-delay-btn.md)。

