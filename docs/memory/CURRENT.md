# qing 当前状态
- 12-24 优化界面进入密码后台已部署正式服；客户端未热更，见[交接](handoffs/2026-12-24-optimize-entry-password.md)。
- 12-23 补芒V11、俱乐部屏蔽房间开关（大盟主/盟主/独立群主含下钻）、数据统计封号弹窗，见[交接1](handoffs/2026-12-23-club-room-shield.md)、[交接2](handoffs/2026-12-23-boss-ban-popup.md)，待 Creator 验证。

## 2026-12-23 数据统计封号弹窗黑红金换肤（待 Creator 验证）
- 数据统计行内「封号」改为与补芒同风格 `封号弹窗`（`ban_popup_v1`/`ban_input_bg_v1` + 复用补芒取消/确定按钮）；输入非空=封号（`client_status` 为输入文本），留空=解封（`client_status:""`）；成功/失败按操作提示「封号/解封」。列表按返回 `client_status` 显示红「封号」/绿「解封」双态按钮（`row_btn_ban_v1`/`row_btn_unban_v1`），成功后即时同步行状态并静默重查当前列表（回包 context 按 `数据统计_封号` 匹配）；兼容旧分组 ban 兜底文案；未改分组弹窗其他模式。见[交接](handoffs/2026-12-23-boss-ban-popup.md)。

## 2026-12-24 客户端请求去抖/成员头像/1006重连修复（待热更）
- `panelMain.ts` 关系属性0.25秒静默去抖，列表缺信息统一RequestClubInfo节流；直属成员/下级成员/入会申请头像改BindBatchListAvatar；单人头像保持单查。见[交接1](handoffs/2026-12-24-startup-club-request-burst.md)、[交接2](handoffs/2026-12-24-club-member-avatar-batch.md)。
- 13:29:38 KBE重启致baseapp1006；`GameDataManager.ts` 断线停心跳/校验，loginDelay单一3秒重连任务，登录/踢线/封号/退出/销毁清理；TS转译0、VM去重过；未Creator/真机/提交。见[交接3](handoffs/2026-12-24-kbe-socket-1006-reconnect.md)。

## 2026-12-23 修改交易密码错误提示透传（后台已部署）
- 去自造限制与提示，服务器拒绝原文透传；18:33仅部署后端255f0816…（客户端热更另待）。详见[交接](handoffs/2026-12-23-pay-password-length-fix.md)。

## 2026-12-23 玩家性格接口接入（查询_玩家_性格，待 Creator/联调验证）
- `panelUserInfo` 打开时调用 `reqHallCommand`，`header=查询_玩家_性格`、`context=player-style:<user_id>`；`0x200` 直接展示服务端 `style/style_name` 与返回比率，`0x301` 弹错误；`雷达图动态` 用 `cc.Graphics` 绘制五维（大/敲/跟/丢/休）正五边形雷达图，按 `action_stats` 五类动作占比并以 0.5 为视觉满格基准，`unknown` 显示未评估灰图；不再本地计算性格。底图默认雷达线字已清理，旧静态图禁用；未提交。见[交接](handoffs/2026-12-23-player-style-v1.md)。

## 2026-12-23 奖池面板 V42 黑金三页（待 Creator/真机验证）
- 切图重建 `panelGameView.prefab`、`drh8.fire` 奖池面板与 `奖池记录对象.prefab`，`panelGameView.ts` 适配空态/赢家/单行时间；页签切图改不透明本体修复选中文字，条件层置顶+恢复 ToggleContainer；根因修复 3 个 Toggle 的 `checkMark` 指向 `cc.Sprite` 组件（原误指向节点导致 Toggle.onEnable 抛错中断后续 onEnable，渲染报 `_assembler` 为空且页签不能切换）；遗留 `OnJCTabSelected`/`BindJackpotTabClicks` 兜底。未编译上传、未提交。见[交接](handoffs/2026-12-23-jackpot-panel-v42.md)。

## 2026-12-23 成员角色牌 V41（待 Creator/真机验证）
- 按 V40 效果图新增 6 张彩色角色胶囊底图 `assets/V10/80-成员角色牌V41/`；`panelMain.prefab` 成员行模板追加 6 个隐藏 `身份底_*` 引用、`身份` 默认隐藏、角色牌移头像正下（-295,-24）、状态牌移 ID 下（左对齐 -240、y=-4）；`ClubManagementView.ts` 新增 `roleBadgeInfo`，V10 行统一行高 168 与纵向布局，按角色切换切图/文字色。TS 转译 0 诊断、Prefab 静检通过；未编译上传/未提交。见[交接](handoffs/2026-12-23-club-role-badge-v41.md)。

## 2026-12-22 俱乐部成员清理
- 俱乐部/联盟管理新增「成员清理」：默认超 3 天未登录；第一类（无游戏记录+积分为0）可勾选或一键踢出，第二类（有游戏记录或有积分）单列排查；可搜索任意成员踢出；踢出先清积分与钻石并回读，失败回滚。读沿用原权限，踢出需 `game.club.member_kick`（迁移 087）。已部署 12-22 19:02（二进制 b59519c0…，迁移 087），未提交。见[交接](handoffs/2026-12-22-club-member-cleanup.md)。

## 2026-12-22 封号/启动动画
- 数据统计封号弹窗；启动先播Spine再热更，预览已通；待真机，未提交。[动画交接](handoffs/2026-12-22-launch-spine-animation.md)

## 2026-12-22 牌局回顾房间号
- 右上角新增房间号 Label，`UpdateReviewChrome` 刷新账号/牌桌/界面房间号；改 prefab/场景，见[交接](handoffs/2026-12-22-review-room-number.md)。

## 2026-12-22 游戏推广母版删两行说明（已改图，待 Creator/真机验证）
- 按用户截图要求删除游戏推广弹窗中两行说明文字：`assets/V10/42-新一批/pm_plate.png` 中用 OpenCV inpainting 擦除「长按识别二维码 · 自动绑定邀请关系」「保存图片后，可直接发送好友，扫码自动绑定」，其余区域未动；`panelMain.prefab` 的 `推广二维码/V7游戏推广母版` 自动生效，无需改 Prefab/脚本。已做局部裁剪确认无残留；待 Creator 导入与真机确认。见[交接](handoffs/2026-12-22-promo-plate-v35b.md)。

## 2026-12-22 成员列表四态状态 V34（已落地；位置已由 V41 调整）
- `assets/V10/77-成员状态V34/` 12 张四态切图与行模板隐藏引用、`statusSkin`/`statusRefFrame` 逻辑；待 Creator/真机验证，未提交。见[交接](handoffs/2026-12-22-member-status-colors-v33.md)。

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
- 基于最老版含手图集恢复手部并套用当前牌背 0/1/2（保留白边），生成 `hand_tex.png` 与 `切牌动画牌背1/2.png`；`panelGameView.ts` 按当前牌背动态切换 `dragonAtlasAsset`，不改骨架/Prefab/场景。预览 `design-previews/效果图V10-new/80-切牌动画牌背V36/03-恢复手部白边三套牌背预览.png`，待 Creator 导入与实测。见[交接](handoffs/2026-12-22-cut-animation-cardback.md)。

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
- 按 3 张整屏 + 2 张输入弹窗效果图新增 `assets/V10/64-逃跑惩罚与联盟红利V22/` 切图并重建相关 Prefab 与 `panelMain.prefab` 输入弹窗；动态 Label 与分页命中区按切图对齐，仅静态校验待真机确认。预览 `design-previews/效果图V10-new/64-逃跑惩罚与联盟红利V22/`，见[交接](handoffs/2026-12-21-escape-quota-union-v22.md)。

## 2026-12-21 结算页牌局回顾 / 文字牌谱 V19 1:1 落地
- 按两张参考图切出 25 张 3x 贴图（`assets/V10/59-牌局结算回顾-V19/`）及 4 张决策徽章（`resources/other/牌谱V19/`）；重建 `panelRecordInfo.prefab` 的 `牌局回顾`（背景/标题/徽标/信息条/回顾列表/文字牌谱/分页，Widget 兼容 1334/1624），重做 `回顾对象2.prefab` 与 `文字牌谱对象2.prefab`。
- `panelRecordInfo.ts` 增加 V19 双态视觉切换、牌谱手风琴、信息条刷新与徽章路径；`panelGameView.ts` 增加结算行状态文字/手牌布局/`LayoutSettlePaipu`。轮次盒 `settle_paipu_round_bg_v19.png` 改为 1x 704×160 九宫格（meta border 40/40/36/36，保留原图左右红边/圆角/底部红光，擦净“▶ 第二轮”）；Cocos 2.4 SLICED 按逻辑像素用 border，3x/2x 贴图配同倍率 border 会放大圆角，故改 1x。文字牌谱三轮固定全展开。游戏内（`panelGameView`）文字牌谱轮次框 `assets/V10/20-牌局回顾与文字牌谱/review_round_bg_v10.png` 同样由 2x 1198×240 改 1x 599×120（border 26/27），修复运行时圆角放大。赢家正分颜色改为红色 `(255,74,84)`。待 Creator 导入与实机确认；未提交。见[交接](handoffs/2026-12-21-settle-review-v19.md)。

## 2026-12-21 游戏内回座按钮
- `assets/ImagesLuck/游戏内/回座.png` 换新素材 3x 582×192。未提交。

## 2026-12-21 切牌确认弹窗
- 隐藏 `RoomFrame/切牌/label` 价签；`panelGameView.prefab`/`drh8.fire` 新增 `切牌确认弹窗`（新切图 `assets/V10/62-切牌确认弹窗/cut_confirm_popup_bg_v21.png`，1020×720，擦除正文；PingFF 40# 粗体动态显示「是否消耗{N}钻石，开启本次切牌？」；透明按钮 `切牌取消`/`切牌确认`）；`panelGameView.ts` 点击切牌先弹窗、确认后才发 `玩家_切牌_命令`/`玩家_消费_命令`。预览 `62-切牌确认弹窗/`；16:13 修正弹窗组件 `_node`→`node`，Creator 已导入；待进房实测及真机确认，未提交。见[交接](handoffs/2026-12-21-cut-confirm-popup.md)。

## 2026-12-21 牌局回顾翻页组件 / 翻牌提示 V13
- 新增 `assets/V10/20-牌局回顾与文字牌谱/review_*_v13.png` 等 3x 切图；Prefab/场景/脚本同步分页 0.91 缩放、翻牌提示与已翻牌态、价格 x 12.7。待 Creator/真机确认，未提交。见[交接](handoffs/2026-12-21-review-v13.md)。

- 2026-12-20 更换头像 V12、牌局回顾 V11、实时战绩 V11、玩家信息/表情 V11、入会与钻石流向 V15、牌桌/桌面等条目已归档：[2026-12-21 归档](archive/2026-12-21/CURRENT-2026-12-21-ui.md)。

## 2026-12-19 及更早条目

- 2026-12-19 批量界面/大厅/弹窗等记录已归档：[2026-12-20 CURRENT-history](archive/2026-12-20/CURRENT-history.md)。

## 历史条目

- 2026-12-17 及之前的当前状态条目已归档至[归档](archive/2026-12-19/CURRENT-history.md)。


## 更早批次

见 [`handoffs/`](handoffs/)：11-23~11-25 的自动化通道、客服站、自动输赢平衡等历史交接。
## 本轮实时核对：记忆整理

## 最近报告的 UI 状态

## 待核实项与工作边界

- 2026-09 原文见[归档](archive/2026-11-06/current-sep-consolidation.md)；待验证项不构成执行授权，动手前重新核实未提交差异。
