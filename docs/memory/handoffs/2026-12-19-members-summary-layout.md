# 2026-12-19 V10 UI 换皮与布局修复合集

- 分支：`codex/club-ui`；仅静态校验，均待 Creator 重新导入 Prefab/脚本后实机确认。

## 「我的成员」汇总条与入会申请列表

- 新增 `assets/V10/03-俱乐部/hongli/dlg_summary_bg.png`（1372×240，圆角 18 逻辑），`panelMain.prefab` 的「成员概况底板」改用该图 SIMPLE 模式、尺寸 686×120。
- 概览四个 Label 统一水平居中；「成员列表底板」「列表」Widget：顶部 384→410、底部 144→108。
- `ClubManagementView.applySummaryLayout`：列表顶按汇总条实际 top+height+12 计算；空状态按面板高度与底边 108 动态计算。
- `ClubManagementView.applyDialogLayout` 非盟友分支：入会申请列表 y -26、高 544，上沿距返回/统计行 12px、下沿距翻页按钮 12px；Prefab 按节点路径同步。
- 红点：`assets/V10/04-我的/red_dot_badge.png` 仍在 Prefab 两处引用（入盟申请/管理申请）；用户表示自行处理红点并已调整可见节点，后续勿覆盖用户红点。

## 加入房间弹窗 V10

- 新增 `assets/V10/27-加入房间/` 切图（底板、输入框、12 键、关闭按钮），2x 导出。
- `panelMain.prefab`「加入房间/bk」替换新美术；输入框 480×84、房号 Label 居中、3×4 按键 172×76、关闭按钮 54 热区/48 图形；保留节点名与点击逻辑。
- 效果图：`design-previews/效果图V10-new/27-加入房间/01-加入房间-渲染效果图.png`。

## 创建俱乐部 / 加入俱乐部弹窗 V10

- 新增 `assets/V10/28-俱乐部弹窗/` 切图：创建/加入面板底板、输入框、金色主按钮、按键、关闭按钮。
- `panelMain.prefab` 两个弹窗换为新美术；关闭旧标题底 Sprite 仅保留动态标题 Label；同步位置/字号/颜色及 3×4 键盘（164×76）；保留节点名、按钮事件、EditBox 及联盟复用逻辑。
- `panelMain.ts`：费用提示不足/正常配色改新主题；邀请码显示空状态弱化色、输入后象牙白。
- 效果图：`design-previews/效果图V10-new/28-俱乐部弹窗/01-创建俱乐部-渲染效果图.png`、`02-加入俱乐部-渲染效果图.png`。

## 房间卡片文字改版

- `ScrollItem.ts`：时长/人数分两行；隐藏「剩余 XXX分钟」；玩法放大到 23px 并按两行/三行调整行高与位置。
- `panelMain.prefab` 房间对象：房间号 y 138→126、底皮/底皮底 y 94→82、时长人数两行、玩法文字放大、剩余节点隐藏。

## 游戏内旧蓝色弹窗美术 V10 换皮

- 原位覆盖 `assets/V7/` 23 张旧蓝色弹窗相关 PNG（不改 `.meta`/UUID/九宫格 border），统一为 V10 深酒红玻璃+香槟金边风格：`popup_message_dual_exact/single_exact`（及 `*_v8_exact` 副本，532×366 整图含「温馨提示」与双/单按钮）、`original_dialog_panel/title/button_blue/button_gold`、`ingame_dialog_v8_header/gold_button`、`agent_v8_popup/ratio_popup`、`agent_v8_button_*`、`popup_close_exact`、`player_info_v8_close`、`popup_switch_account_button_exact`。
- 覆盖范围：`drh8.fire` 及其 `panelGameView` 的扣费提示/芒果提示/解散房间/GPS警告/举报扣费提示/举报窗口/排队弹窗/余额不足提示，以及 `panelMain`、`panelVipInfo`、`panelQueueMatch`、`panelTalk`、`panelRoomInvite`、`panelClubPlayerInfo`、`panelLoginErrorEx`、`panelBossPlayerInfo`、`panelPlayerPicker`、`panelHongli`、`panelUnionHongli`、`钱包` 等共享旧弹窗引用。
- 生成脚本：`design-previews/效果图V10-new/_source/29-游戏内弹窗换皮/replace_v7_popup_assets.py`（4x 超采样导出，保持原尺寸/透明区域/九宫格边界）。
- 未改 Prefab 布局与脚本；报告位置为静态切图合成检查，仍需 Creator 重新导入贴图后在 1334/1624 画布实机核对文字对比度与九宫格显示。

## 游戏内「回座」按钮 V10 换皮

- 已按确认效果图替换 `assets/ImagesLuck/游戏内/回座.png`（296×114 RGBA，沿用 `.meta`/UUID/SpriteFrame 裁剪框 (9,11)-(287,95) 与 dx128 节点 194×64，不改 Prefab/脚本）。
- 设计：深酒红玻璃胶囊 + 香槟金双包边 + 渐变金字「回座」+ 菱形装饰；逻辑尺寸 194×64，导出铺入原 278×84 裁剪框，实机显示与效果图 1:1。
- 效果图与导出脚本：`design-previews/效果图V10-new/30-回座按钮/`、`_source/30-回座按钮/build_btn_render.py`、`export_btn_asset.py`。
- 仅静态合成校验，待 Creator 重新导入贴图后实机确认。

## 牌桌「一键邀请」Spine 按钮 V10 换皮

- 仅替换 `assets/动画/邀请/yaoqing.png`（450×265 atlas 贴图）：`q` 旋转光环保留原 alpha/形状并改为香槟暖金；`di` 改为酒红玻璃圆形按钮（同 HUD 圆形按钮的双层香槟金包边/左上玻璃反光/底部暗红弧）；`font` 改为金色渐变两行「一键 / 邀请」（保持原旋转存储与 91×96 区域）。
- 未改 `yaoqing.json`、`yaoqing.atlas`、`.meta`、Prefab/Scene/脚本；Spine 骨骼、缩放、additive 发光与 `di2` 呼吸脉冲动画全部保持原样。改动像素严格限制在原 3 个 atlas 分区内。
- 生成脚本与预览：`design-previews/效果图V10-new/_source/31-一键邀请/build_invite_skin.py`、`design-previews/效果图V10-new/31-一键邀请/`。
- 仅静态合成校验，待 Creator 重新导入贴图后实机确认。
