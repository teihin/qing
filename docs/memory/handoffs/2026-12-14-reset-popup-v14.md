# 重置密码弹窗换皮（V14，对齐注册弹窗风格）

日期：2026-12-14　分支：`codex/club-ui`　目录：`/Volumes/SSD/qing`

## 目标

把 `panelLogin.prefab` 里 `重置密码弹窗`(612) 从旧 V7 蓝卡改成与已认可注册弹窗 V13 一致的 V10 黑红金风格。**只换美术，字段与交互逻辑不变。**

## 改动

### 新切图（1 张）

- `assets/V10/01-登录界面/reset_panel_dark.png` + `.png.meta`：690×1060 @2x（1380×2120），近黑竖向渐变 + 金描边 + 顶部内金线 + 四角 22px 括号，圆角 26，与 `register_panel_dark.png` 同一绘制参数，仅高度不同。spriteFrame uuid `2d0eb008-9125-4be3-8994-510d6e67db4b`。
- 其余复用注册弹窗切图：`login_input_row`、`register_btn_gold`（九宫格 border 40）、`register_close_gold`、`register_title_rule`、`register_brand`、`login_icon_person`、`login_icon_lock`、`register_icon_shield`、`register_icon_card`。

### Prefab 结构（617 `重置资料框`，690×1060，画布 750×1624 居中）

y = 530 − from_top：

| 元素 | from_top | 位置/尺寸 |
| --- | --- | --- |
| 重置徽标（品牌标） | 65 | ( −206, 465 ) 190×38 |
| 重置标题「重置密码」 | 128 | ( 0, 402 ) fs46/lh60 |
| 重置副标题「验证交易密码 · 立即修改登录密码」 | 176 | ( 0, 354 ) fs22 灰 |
| 装饰线 | 213 | ( −301, 317 ) 110×10 |
| 账号 / 新密码 / 确认密码 / 交易密码 | 340 / 492 / 644 / 796 | 602×104 行 |
| 安全提示 | 882 | ( 0, −352 ) fs19 灰 |
| 确认修改按钮 | 950 | ( 0, −420 ) 602×88，文字 fs34 |
| 关闭 | 65 | ( 290, 465 ) 48×48 |

行内（相对行中心）：中文标签 anchor(0,0.5) 于 (−301, 76) fs21；英文副标 fs13 于 (−250/−230/−208/−208, 74)；输入节点 514×104 于 (24, 0)；左图标 32×32 于 (−261, 0)；右侧提示 anchor(1,0.5) 于 (277, 0) fs18 灰。

### 数据与脚本

- 节点名保持 `账号/输入`、`新密码/输入`、`确认密码/输入`、`交易密码/输入` 不变，`panelLogin.ts` 的 `initResetUI()` 依赖路径无需改动，**脚本零改动**。
- 四个 EditBox 的 `maxLength`：账号 16、新密码 32、确认密码 32、交易密码 16（原全部 16，与 6–32 位校验冲突，新密码/确认密码上调为 32）。
- 旧美术字节点（618 徽章 / 621 标题 / 624 副标题 / 630 安全提示底 / 718 关闭图标）保留但 Sprite 关掉或 inactive，不删节点。

### 重要修正：Widget 锚定值

旧弹窗子节点带 `cc.Widget`（`_alignFlags=18` = CENTER|MID），锚定值停留在旧 654×1008 版的 `_verticalCenter`，与 `_trs` 不一致，运行时会按 Widget 把节点拉回旧位置。本次把所有被重排节点的 `_horizontalCenter / _verticalCenter / _originalWidth / _originalHeight` 同步为新的 trs 与尺寸。

> 注册弹窗（694 面板内 4 行 / 按钮 / 状态）存在同样的 Widget 与 trs 不一致，尚未校正，下次改注册弹窗时一并处理。

## 验证

- `library/imports/2d/2d0eb008-…json` 已由编辑器生成（重启 Creator 后导入）。
- `library/imports/8b/8b8c1ea7-…json` 已重新导入，含新 spriteFrame 与「重置密码」文本。
- 编辑器重启后控制台仅有 `cloud-function unloaded`、`cc.RawAsset is deprecated` 等历史无关告警，无 missing 资源报错。
- `/tmp/render_reg.py` 静态渲染正常（脚本路径参数 rootId=612），已比对布局。
- **未做**：Cocos 预览 / 真机点开验证；未提交。

## 过程件

- `/tmp/make_reset_art.py`：生成 `reset_panel_dark.png` 与 meta。
- `/tmp/build_reset.py`：本次 prefab 改造脚本（克隆子树 + 重排；**非幂等**，重跑前先恢复备份）。
- `/tmp/panelLogin_before_reset.prefab`：改造前备份（780 条记录）。
- `/tmp/render_reg.py`：已修正读 `_N$string` / `_N$color`，渲染文字与颜色才与运行时一致（旧版读 `_string`/`_color` 会显示模板残留文案）。


## 补充：主按钮与登录按钮统一（同日追加）

用户指出「确认注册 / 确认修改」文字效果与登录不一致，且按钮上方有一条横线。

- **横线根因**：`register_btn_gold.png` 顶部 y=0..1 是我上一版画的暗金描边 (196,150,84)，拉伸后在按钮顶边形成一条暗线；登录按钮 `login_button.png` 顶部是高光 (252,236,194)。已按 `login_button.png` 逐行取色（在文字区外侧采样 x=80/200/340/960/1100/1240，保留原 alpha 通道）重绘 `register_btn_gold.png`，尺寸与 uuid 不变，圆角轮廓两图完全一致（y=0 行首个不透明像素均在 x=13）。
- **文字统一**：两个按钮 Label 由 fs34/lh44 改为 **fs48/lh60**、颜色 `(33,17,2)`（登录美术字主色 `(32,16,0)`）、水平垂直居中。
- **按钮高度**：602×88 → **602×104**（登录为 654×126，原 88 过扁）。注册按钮 y 保持 −499；重置按钮 −420 → −416。两处都同步了 Widget 的 `_originalHeight`。
- 登录按钮本身（节点 `登陆` 96）是 654×126 的整图 `login_button.png`，文字烘焙在图内、无 Label，所以只能对齐「字号/颜色/圆角/渐变」，无法共用同一个组件。

编辑器再次重启导入，`library/imports/86/86a548c7…json`、`1ac5af46…png` 与 `8b/8b8c1ea7…json` 均已更新到本次版本，控制台无 missing 报错。

## 下一步

1. 预览或真机点开「重置密码」，核对 4 行输入、占位、按钮、关闭是否与静态渲染一致。
2. 校正注册弹窗遗留的 Widget 锚定值。
3. 用户明确要求提交时再提交（当前全部改动未提交）。
## 追加二：按钮字重回调（用户反馈「字粗了」）

- 根因：上一版按钮文字用 `Hiragino Sans GB W6` **fs90 + 1px 暖色描边**，字高 85（登录按钮实测字高 **74**，笔画中位 11），字距仅 14，视觉上比登录明显更重更挤。
- 修正：字号 **90 → 82**（字高对齐登录 74）、**去掉描边**、字距 **14 → 34**、字色保持 `(32,16,0)`。
- 底图不再自绘：对 `login_button.png` 做「去字修补」（取文字 bbox 左右两侧列做线性插值填充，只改 bbox 内部，圆角/高光/投影全部保留），得到干净金底 `/tmp/login_btn_clean.png` 后重画文字 → 两个按钮与登录**共用同一张底图**，不再有顶部暗边或渐变差异。
- 两个 png 覆写，`sf uuid` 不变（注册 `567ad4da…`、重置 `e14b1ae3…`），prefab 无需改动。
