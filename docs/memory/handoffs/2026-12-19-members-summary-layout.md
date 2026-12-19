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