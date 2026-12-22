# 2026-12-22 表情弹窗六道具 V35

## 目标
- 把游戏内「表情 - EXPRESSION」弹窗的 6 个道具改为：亲嘴、机枪、炸弹、Nice、抓鸡、鲨鱼，按确认的 V35 改版效果图落地。
- 道具动画沿用现有资源，不改动画；点击后由 `DaojuManager.UserDaoju` 按道具名播放。

## 改动
- 新增 `assets/V10/78-表情道具V35/` 及 `.meta`：`emote_icon_kiss.png`（256×229，新生成 3D 红唇+爱心）、`emote_icon_gun.png`（256×153，复用 V7 机枪图标）、`emote_icon_bomb.png`（184×256，新 3D 炸弹）、`emote_icon_nice.png`（187×256，新 3D OK 手势）、`emote_icon_chicken.png`（256×228，新 3D 小黄鸡）、`emote_icon_shark.png`（256×148，复用 V7 鲨鱼图标），均为 RGBA 透明底并带独立 texture/SpriteFrame UUID。
- 更新 `assets/V10/21-玩家信息弹窗/userinfo_v11_emote_panel.png`（原尺寸 1205×1430，meta/UUID 不变）：用 OpenCV inpainting 去掉旧烘焙字「大拇指/抓鸡/炸弹/Nice/钓鱼/屎」，按新顺序烘焙「亲嘴/机枪/炸弹/Nice/抓鸡/鲨鱼」；背景不含图标，图标仍由 Prefab 节点叠加。
- 修改 `assets/resources/UI/panelEmote.prefab`：卡片节点改名为新六项（`面板/亲嘴`、`面板/机枪`、`面板/炸弹`、`面板/Nice`、`面板/抓鸡`、`面板/鲨鱼`），保留原 2×3 坐标与 Button；六个「图标」子节点替换 SpriteFrame 为 `assets/V10/78-表情道具V35/` 新 UUID，并按比例调整 contentSize/Widget 尺寸与垂直位置（上排 y=37.8、下排 y=39.0，x=0）。
- 修改 `assets/scripts/UI/panelEmote.ts`：`EMOTE_PROP_NAMES = ["亲嘴","机枪","炸弹","Nice","抓鸡","鲨鱼"]`，价格刷新与点击派发沿用节点名；`DaojuManager.ts` 已有 Nice、亲嘴/抓鸡/炸弹/鲨鱼、机枪分支，无需改动画代码。
- 预览与静态合成：`design-previews/效果图V10-new/78-表情弹窗新道具V35/02-表情弹窗-新道具预览-改版.png`、`03-游戏内预制体合成验证.png`；`icons/` 存图标源文件。

## 验证与未完成
- 已做：`panelEmote.ts` TS 转译 0 诊断；`panelEmote.prefab` JSON 可解析、六个卡片名称正确、六个图标 SpriteFrame UUID 均在对应 `.meta` 中；按 Prefab 坐标/尺寸与底板、切图静态合成 1205×1430 验证图，视觉与确认预览一致。
- 未做：Cocos Creator 导入新资源/刷新 Prefab、实机点击、服务端道具广播与 `DaojuManager` 动画实际播放确认。
- 备份：`/tmp/panelEmote.prefab.bak`、`/tmp/userinfo_v11_emote_panel.png.bak`；未提交/推送。
