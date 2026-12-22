# qing 当前状态

## 2026-12-22 牌局回顾房间号
- 右上角新增房间号 Label，`UpdateReviewChrome` 刷新账号/牌桌/界面房间号；改 prefab/场景，见[交接](handoffs/2026-12-22-review-room-number.md)。

## 2026-12-22 牌局回顾/结算回顾与返回修正（待 Creator/真机验证）
- 牌桌内回顾：`drh8.fire` 内嵌列表 Layout `spacingY`=2（覆盖预制体，必须改场景）；`回顾对象.prefab` 行高160、牌80×106；`牌组1/2` Layout `spacingX`=6，组中心 -77/+95、卡 ±43（间距均6）。结算内回顾：`回顾对象2.prefab` 牌80×106、Layout `spacingX`=6、组中心 ±86、`line` y=-57；`panelGameView.ts` 宽行分支 ±86。
- `panelRecordInfo.prefab` 回顾返回热区校准到烘焙箭头中心 (-315,-54)、84×84；非牌桌场景 `关闭`/`关闭上上层` 统一 `closePanelByName`（不再只隐藏回顾子页把结算主页留在上面），并给战绩/回顾异步回调加面板销毁保护。TS 转译与 Prefab 数值检查通过，未提交。见[交接1](handoffs/2026-12-22-review-hand-card-v35d.md)、[交接2](handoffs/2026-12-22-review-settle-return-v36.md)。

## 2026-12-22 大厅房间列表头像与名字放大（已改 Prefab/脚本，待 Creator/真机验证）
- 按用户反馈两次放大 `panelMain.prefab` 房间对象模板（节点 156）8 个玩家槽位，最终为：头像 mask/img 64×64、头像环 80×80、空位图标 68×68、名字 Label 16 号（行高20、节点 80×20、y -43）；两侧列 x=±134，四行槽位重心均分 y=134/42/-50/-142，确保放大后相邻槽位与名字不重叠、名字不贴卡片边；`ScrollItem.ts` 的 `FormatPlayerName` maxWidth 11→9。TS 转译 0 诊断、8 槽位尺寸与间距静检通过并合成预览确认；未做 Creator 导入与真机验证，未提交。见[交接](handoffs/2026-12-22-lobby-room-avatar-v35c.md)。

## 2026-12-22 游戏推广母版删两行说明（已改图，待 Creator/真机验证）
- 按用户截图要求删除游戏推广弹窗中两行说明文字：`assets/V10/42-新一批/pm_plate.png` 中用 OpenCV inpainting 擦除「长按识别二维码 · 自动绑定邀请关系」「保存图片后，可直接发送好友，扫码自动绑定」，其余区域未动；`panelMain.prefab` 的 `推广二维码/V7游戏推广母版` 自动生效，无需改 Prefab/脚本。已做局部裁剪确认无残留；待 Creator 导入与真机确认。见[交接](handoffs/2026-12-22-promo-plate-v35b.md)。

## 2026-12-22 表情弹窗六道具 V35（已落地，待 Creator/真机验证）
- 按确认效果图把表情弹窗 6 个道具改为 亲嘴、机枪、炸弹、Nice、抓鸡、鲨鱼：新增 `assets/V10/78-表情道具V35/` 六枚切图及 `.meta`（kiss/gun/bomb/nice/chicken/shark）；更新 `assets/V10/21-玩家信息弹窗/userinfo_v11_emote_panel.png` 去除旧烘焙名并烘焙新名称；`panelEmote.prefab` 重命名六个卡片节点（脚本按节点名派发点击）、替换图标 SpriteFrame 并调整尺寸位置；`panelEmote.ts` 的 `EMOTE_PROP_NAMES` 改为新六项，点击后动画直接指向 `DaojuManager` 已有 `亲嘴1/2、机枪1/2/3、炸弹1/2、Nice1/2/3、抓鸡1/2、鲨鱼1/2`。TS 转译 0 诊断、Prefab JSON/引用校验通过，按 Prefab 参数静态合成图与预览一致；待 Creator 导入、真机点击与实际动画播放验证；未提交。见[交接](handoffs/2026-12-22-emote-props-v35.md)。

## 2026-12-22 成员列表四态状态 V34（已落地，待 Creator/真机验证）
- 按用户确认的 V33 短款徽章（两字 54×24、三字 66×24，文字居中，位于身份名下方不重叠）生成 `assets/V10/77-成员状态V34/` 12 张切图（4 态×2/3 字宽底 + 4 图标，均含 `.meta`）；在 `assets/resources/UI/panelMain.prefab` 成员行模板的 `状态底/状态` 后追加可见 `状态图标` 与 12 个隐藏切图引用节点；`ClubManagementView.ts` 新增 `statusSkin`/`statusRefFrame`，在 `fillMemberRow` 按在线绿/游戏中金/离线灰蓝/未知天蓝切换底色、文字颜色、图标与短款宽度，并修正 `status()` 对 online/offline 字符串的归一化。TS 转译 0 诊断、预制体 JSON/引用静态校验通过；未做 Creator 导入、实机与申请列表行复核；未提交。见[交接](handoffs/2026-12-22-member-status-colors-v33.md)。

## 2026-12-22 港片真实截图头像 V32（71-100，已替换到游戏）
- 沿用真实港片剧照与角色映射，放大裁切框保留完整脸部/发型/肩，30 个 256×256 RGBA 圆形透明 PNG 已原地替换 `assets/resources/avatars/头像71.png`～`头像100.png`，原 `.meta`/UUID 未改；预览与候选在 `design-previews/效果图V10-new/75-港片真实截图头像V32/`；待 Creator 导入与真机确认，未提交。见[交接](handoffs/2026-12-22-hk-film-avatar-v32.md)。

## 2026-12-22 港片真实截图头像 V31（71-100，初版构图偏近）
- 用户否决 V30 的 AI 港片风格头像；按真实香港电影剧照/截图裁出 30 个角色大头（256×256 RGBA 圆形透明 PNG），预览与候选在 `design-previews/效果图V10-new/74-港片真实截图头像V31/`；尚未替换 `assets/resources/avatars/头像71.png`～`头像100.png`，未提交。见[交接](handoffs/2026-12-22-hk-film-avatar-v31.md)。

## 2026-12-22 真人自拍头像 V29（41-70）
- `assets/resources/avatars/头像41.png`～`头像70.png` 替换为 30 个真人写实自拍风头像（男 15、女 15），均为 256×256 RGBA 圆形透明切图；原 `.meta`/UUID 未改，动态加载路径不变。候选与预览 `design-previews/效果图V10-new/72-真人自拍头像V29/`；待 Creator 导入与真机确认，未提交。见[交接](handoffs/2026-12-22-real-selfie-avatar-v29.md)。

## 2026-12-22 卡通大头头像 V28（21-40）
- `assets/resources/avatars/头像21.png`～`头像40.png` 由真人照片替换为 20 个 3D 潮玩 Q 版大头卡通头像，均为 256×256 RGBA 圆形透明切图；原 `.meta`/UUID 未改动，动态加载路径不变。候选与预览 `design-previews/效果图V10-new/71-卡通大头头像V28/`；待 Creator 导入与真机确认，未提交。见[交接](handoffs/2026-12-22-cartoon-avatar-v28.md)。

## 2026-12-21 玩家信息赠送金币 V27 1:1 落地
- 重做 `panelGivePad.prefab` 及新增头像内层/标题等切图，保留脚本依赖节点路径；预览、校验与待验证项见[交接](handoffs/2026-12-21-player-give-v27.md)。

## 2026-12-21 后台房间维护与玩家上下分（已部署）
- 房间维护/联盟俱乐部查询、机器人调度与房间明细、玩家列表上下分等已部署条目移入[归档](archive/2026-12-21/CURRENT-2026-12-21-backend.md)。

## 2026-12-22 桌面头像 8L 虚影
- 弃牌半透明后透出旧 8L 底图；已禁用 drh8.fire/panelGameView.prefab 8个玩家 PlayerInfo/Head 的 头像2.png Sprite。见[交接](handoffs/2026-12-22-table-avatar-8l-ghost.md)。

## 2026-12-22 切牌动画三套牌背
- `hand_tex.png` 9 张旧牌背换 `牌背0`（原图集=牌背0）；新增 `assets/resources/zuotype/切牌动画牌背1.png`、`切牌动画牌背2.png` 两套同尺寸同子图布局图集；`panelGameView.ts` 新增 `InitCutCardBack/RefreshCutCardBack`，按 `Tool.GetCardBackIndex()` 在 `切牌1/2/3` 三个 `ArmatureDisplay` 上动态替换 `dragonAtlasAsset`，不改骨架 JSON/Prefab/场景/动画播放；预览 `design-previews/效果图V10-new/80-切牌动画牌背V36/02-切牌动画三套牌背预览.png`，待 Creator 导入、TS 编译与进房实测。见[交接](handoffs/2026-12-22-cut-animation-cardback.md)。

## 2026-12-22 玩家信息个人备注
- `panelUserInfo` 加上移 `编辑备注`、`玩家备注弹窗`，名字左对齐不缩放；`panelUserInfo.ts` 用哈希读写 `自己ID_玩家备注_目标ID` 显示 `原名(备注)`；待验证未提交。见[交接](handoffs/2026-12-22-player-personal-remark.md)。

## 2026-12-21 默认头像 V26 替换
- `assets/resources/other/` 的 `默认头像.png`、`Default_Man_Head.png`、`head.png` 三份旧 BF 头像换成 NG 黑金红圆形头像（256×256 RGBA，原 `.meta`/UUID 不变）；预览 `design-previews/效果图V10-new/69-默认头像V26/`，待 Creator 导入实机确认，未提交。见[交接](handoffs/2026-12-21-default-avatar-v26.md)。

## 2026-12-21 牌桌按钮 V25：强制秀牌 / 看剩余牌 / 一键邀请
- 新增 `assets/V10/68-牌桌按钮V25/` 三张透明切图；`panelGameView.prefab`/`drh8.fire` 两消费按钮改 108×108 + 新 Sprite UUID，`一键邀请` 旧蓝光环 Sprite 换新图并禁用；`assets/动画/邀请/yaoqing.png` 仅换 `di` 区并清空 `font` 区，`q` 光环/`di2` 脉冲/`yaoqing.json` 动画未动；`panelGameView.ts` 缺 Spine 回退不叠旧文字光环。预览 `design-previews/效果图V10-new/68-牌桌按钮V25/`，待 Creator 导入与真机验证，未提交。见[交接](handoffs/2026-12-21-table-buttons-v25.md)。

## 2026-12-21 牌局回顾翻牌确认弹窗 V24 1:1 落地
- 新增 `assets/V10/66-翻牌确认弹窗V24/` 切图；`panelGameView.prefab`/`drh8.fire` 新增 `翻牌确认弹窗`（遮罩+585×398面板+两行动态文案+透明`翻牌取消`/`翻牌确认`命中）；`panelGameView.ts` 翻牌改开新弹窗，确定后 `ConsumeAndFlipReviewCards`，取消仅关闭。预览 `design-previews/效果图V10-new/67-翻牌确认弹窗V24/`，静态校验通过，待 Creator 导入与真机验证，未提交。见[交接](handoffs/2026-12-21-flip-confirm-v24.md)。

## 2026-12-21 带入积分弹窗 V23 1:1 落地
- 按 1111×1416 效果图新增 `assets/V10/65-带入积分V23/` 10 张切图（底图烘焙标题/关闭/固定美术字并擦动态区、金额框、落座胶囊、汇总卡、取消/确认、滑杆底/填充/旋钮、钻石前缀），同步改造 `panelGameView.prefab` 与 `drh8.fire` 的 `带入窗口`，重排动态 Label/滑块/按钮并加 LabelOutline；`BuyinDisplay.ts` 钻石余额/落座钻石 Label 改为仅输出数字（前缀烘焙进切图）。JSON/引用静态校验通过，PIL 预览见 `design-previews/效果图V10-new/66-带入积分V23/`；滑块 Fill 已改左端对齐滑轨并加深圆头切图（SLICED），待 Creator 导入、TS 编译与真机确认，未提交。见[交接](handoffs/2026-12-21-buyin-v23.md)。

## 2026-12-21 盟友管理按钮美术字与列表内边距修复
- 盟友行按钮原误显入盟申请模板的「拒绝 / 同意」美术字：新增 `a_减少额度_25.png`、`a_增加额度_25.png` 并在 `panelMain.prefab` 行模板两颗按钮下追加默认隐藏的额度美术字节点；`ClubManagementView.ts` 的 `fillUnionMemberRow` 按盟友行切换显示额度美术字、隐藏原拒绝/同意美术字，入盟申请行保持原样。
- 盟友列表原 `pitch=236`/首行 y=-100 使行顶压出列表 view 10px：改为 `pitch=232`、`topPad=12`、行 y=-(topPad+110)-index*pitch、`content.height=max(view.height, items*pitch+topPad)`，5 行完整落在列表背景框内。PIL 预览见 `design-previews/效果图V10-new/65-盟友管理修复/盟友管理-修复预览.png`；待 Creator 导入与真机确认，未提交。见[交接](handoffs/2026-12-21-escape-quota-union-v22.md)。

## 2026-12-21 逃跑惩罚统计 / 额度授权记录 / 联盟红利与输入弹窗 V22 1:1 落地
- 按 3 张整屏 + 2 张输入弹窗效果图新增 `assets/V10/64-逃跑惩罚与联盟红利V22/` 27 张切图（整屏拆条+擦净底图、弹窗透明框、行底/分隔线），重建 `panelEscapePenalty.prefab`、`panelQuotaGrantRecord.prefab`、`panelUnionHongli.prefab` 与 `逃跑惩罚记录对象.prefab`、`额度授权记录对象.prefab`，并修改 `panelMain.prefab` 的 `玩家设置输入弹窗`（通用框 + `面板_额度`/`面板_比例` 烘焙标题变体）。动态 Label 位置/字号、分页透明命中区已按切图像素对齐；`panelMyHongli.ts` 联盟空态改显示切图空态并清空提示；`ClubManagementView.ts` 新增 `applyInputFrame` 按标题切框。仅 PIL 预览对照与静态引用校验，待 Creator 导入与真机确认；未提交。预览 `design-previews/效果图V10-new/64-逃跑惩罚与联盟红利V22/`，见[交接](handoffs/2026-12-21-escape-quota-union-v22.md)。

## 2026-12-21 结算页牌局回顾 / 文字牌谱 V19 1:1 落地
- 按两张参考图切出 25 张 3x 贴图（`assets/V10/59-牌局结算回顾-V19/`）及 4 张决策徽章（`resources/other/牌谱V19/`）；重建 `panelRecordInfo.prefab` 的 `牌局回顾`（背景/标题/徽标/信息条/回顾列表/文字牌谱/分页，Widget 兼容 1334/1624），重做 `回顾对象2.prefab` 与 `文字牌谱对象2.prefab`。
- `panelRecordInfo.ts` 增加 V19 双态视觉切换、牌谱手风琴、信息条刷新与徽章路径；`panelGameView.ts` 增加结算行状态文字/手牌布局/`LayoutSettlePaipu`。轮次盒 `settle_paipu_round_bg_v19.png` 改为 1x 704×160 九宫格（meta border 40/40/36/36，保留原图左右红边/圆角/底部红光，擦净“▶ 第二轮”）；Cocos 2.4 SLICED 按逻辑像素用 border，3x/2x 贴图配同倍率 border 会放大圆角，故改 1x。文字牌谱三轮固定全展开。游戏内（`panelGameView`）文字牌谱轮次框 `assets/V10/20-牌局回顾与文字牌谱/review_round_bg_v10.png` 同样由 2x 1198×240 改 1x 599×120（border 26/27），修复运行时圆角放大。赢家正分颜色改为红色 `(255,74,84)`。待 Creator 导入与实机确认；未提交。见[交接](handoffs/2026-12-21-settle-review-v19.md)。

## 2026-12-21 游戏内回座按钮
- `assets/ImagesLuck/游戏内/回座.png` 换新素材 3x 582×192。未提交。

## 2026-12-21 延时按钮
- 新增 340×340 圆钮金钟带指针切图 `hud_icon_delay.png`；Prefab/场景延时节点 85×85，x=324 对齐盾牌上方、间距 14（底锚定）。待 Creator/真机确认，未提交。见[交接](handoffs/2026-12-21-delay-btn.md)。

## 2026-12-21 切牌确认弹窗
- 隐藏 `RoomFrame/切牌/label` 价签；`panelGameView.prefab`/`drh8.fire` 新增 `切牌确认弹窗`（新切图 `assets/V10/62-切牌确认弹窗/cut_confirm_popup_bg_v21.png`，1020×720，擦除正文；PingFF 40# 粗体动态显示「是否消耗{N}钻石，开启本次切牌？」；透明按钮 `切牌取消`/`切牌确认`）；`panelGameView.ts` 点击切牌先弹窗、确认后才发 `玩家_切牌_命令`/`玩家_消费_命令`。预览 `62-切牌确认弹窗/`；16:13 修正弹窗组件 `_node`→`node`，Creator 已导入；待进房实测及真机确认，未提交。见[交接](handoffs/2026-12-21-cut-confirm-popup.md)。

## 2026-12-21 玩家信息查看胜率
- `panelUserInfo` 的 `查看` 换 `assets/V10/60-玩家信息-V20/user_winrate_btn_v20.png`；旧钻石/标题隐藏，`查看价格` 显示价格/已解锁。未提交。

## 2026-12-21 牌局回顾翻页组件 / 翻牌提示 V13
- 新增 `assets/V10/20-牌局回顾与文字牌谱/review_*_v13.png` 等 3x 切图；Prefab/场景/脚本同步分页 0.91 缩放、翻牌提示与已翻牌态、价格 x 12.7。待 Creator/真机确认，未提交。见[交接](handoffs/2026-12-21-review-v13.md)。

- 2026-12-20 更换头像 V12、牌局回顾 V11、实时战绩 V11、玩家信息/表情 V11、入会与钻石流向 V15、牌桌/桌面等条目已归档：[2026-12-21 归档](archive/2026-12-21/CURRENT-2026-12-21-ui.md)。

## 2026-12-19 及更早条目

- 2026-12-19 批量界面/大厅/弹窗等记录已归档：[2026-12-20 CURRENT-history](archive/2026-12-20/CURRENT-history.md)。

## 历史条目

- 2026-12-17 及之前的当前状态条目已归档至[归档](archive/2026-12-19/CURRENT-history.md)。

- 2026-12-20 我的战绩 V14、游戏设置 V13、排行榜 V13、玩家信息弹窗对齐、赠送金币 V17、玩家上下分 V16、大厅入口显隐、HUD 图标、牌局结算 V18 等条目已归档：[2026-12-21 CURRENT-history](archive/2026-12-21/CURRENT-2026-12-20-ui.md)。

## 更早批次

见 [`handoffs/`](handoffs/)：11-23~11-25 的自动化通道、客服站、自动输赢平衡等历史交接。
## 本轮实时核对：记忆整理

## 最近报告的 UI 状态

## 待核实项与工作边界

- 2026-09 原文见[归档](archive/2026-11-06/current-sep-consolidation.md)；待验证项不构成执行授权，动手前重新核实未提交差异。
