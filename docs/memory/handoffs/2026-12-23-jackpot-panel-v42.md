# 奖池面板 V42（黑金三页 1:1）改造交接

## 范围与产物
- 新增切图资源 `assets/V10/81-奖池面板V42/`：统一面板底/标题/关闭、三页签 on/off、总览主卡/6档位/规则、当前页主卡/表格/5行牌型字、记录页主卡/记录表/空态/暂无赢家、行底图 `jp_row_bg`、金色数字 BMFont `jp_digits.fnt/.png`（UUID `248b22da-8f94-5dbb-b911-556f26c71ea3`）。
- 重写 `assets/resources/UI/panelGameView.prefab` 与 `assets/Scenes/drh8.fire` 内 `奖池面板` 子树（1088×1445 设计坐标，整体 scale 750/1088 居中），保留脚本契约路径及 `条件` 三个 Toggle。根 `奖池面板` 与 `bk` 保留/补回 `BKMask` 防穿透；`bk`、`条件`、`容器` 及三页补 `cc.Widget` 居中适配。
- 改造 `assets/resources/Prefabs/奖池记录对象.prefab`：958×60 黑金行，name/type/time 用 PingFF，gold 用 BMFont 34，关闭 LabelShadow。
- 适配 `assets/scripts/UI/panelGameView.ts`：`RewardPoolRec` 无赢家切 `V8暂无赢家` 并隐藏 `name`、gold 空串；空列表切 `V8空状态`、错误兜底 `V8记录状态`；记录时间单行；`V8滚动提示` 不再显示。

## 预览与校验
- 预览：`design-previews/效果图V10-new/86-奖池面板V42/预览-0/1/2.png`；生成/预览/构建脚本在同目录 `_source/86-奖池面板V42/`。
- TS `transpileModule` 0 诊断；prefab/scene JSON 引用、脚本路径已检；`check_memory.py` 已运行（见最终回复）。
- 未执行 Creator 导入/编译/热更/上传，未提交 Git；待用户在 Creator 导入资源后验证三页布局、Tab 切换、记录空态/数据行及点按关闭。

## 已知细节
- 总览参考图外框底边比当前/记录页短约 30px；当前统一使用当前页外框高度，底部留黑略多，可按需单独调总览背景。
- 当前页金额参考字形略宽，现 fs92 可读，可按实机观感微调。
- 备份：`/tmp/panelGameView.prefab.bak_v41`、`/tmp/drh8.fire.bak_v41`、`/tmp/jp_record_row.bak_v41`、`/tmp/panelGameView.ts.bak_v41`。

## 2026-12-23 页签修复
- 选中态文字花：`jp_tab_{0..2}_{on,off}.png` 原用 `lum_rgba` 全图按亮度转 alpha，导致本体半透明、下层未选中态文字透出且黑字被拉白；改用 `tab_rgba`（圆角本体 alpha=255 保留原 RGB，外侧仅保留柔光）重切 6 张，UUID/meta 未变。
- Tab 不能切换：`条件` 在 prefab/scene 同级顺序移到 `容器` 之后置顶，补回 `cc.ToggleContainer`（allowSwitchOff=false）；`panelGameView.ts` 新增 `OnJCTabSelected`（300ms 同名防重）+ 打开面板后下一帧 `BindJackpotTabClicks` 给三页签补 TOUCH_END 兜底。TS 0 诊断，未编译未提交。

## 2026-12-23 `_assembler` 报错根因与修复
- 现象：运行后重复 `render-flow.js:54 Cannot read properties of null (reading '_assembler')`；栈为 `_updateRenderData ← _children ← _color ← _opacity`。
- 根因：V42 构建脚本 `B.toggle(tg, bg, cm, checked)` 把 `checkmark` 的**节点 id**写进了 `cc.Toggle.checkMark`（引擎要求 `cc.Sprite` 组件）。激活奖池面板时 `Toggle.onEnable → _updateCheckMark → this.checkMark.node.active` 抛异常，运行时 `invokeOnEnable` 的循环中断，后续 Sprite/Label 的 `onEnable` 未执行（`node._renderComponent` 仍为 null，但预加载已置渲染标记），每帧渲染即报 `_assembler` 错误；同时 Toggle 事件注册被中断，页签也点不动/切不了。
- 修复：`panelGameView.prefab`、`drh8.fire` 的 3 个页签 Toggle 将 `checkMark` 改为各自 `checkmark` 节点上的 `cc.Sprite` 组件 id；`build_jackpot_panel_v42.py` 改为 `cm_sprite = B.sprite(cm, ...)` 并传给 `B.toggle`。`panelGameView.ts` 的 `OnJCTabSelected`/`BindJackpotTabClicks` 兜底保留。未编译未提交。
