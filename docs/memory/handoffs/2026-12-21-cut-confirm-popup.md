# 2026-12-21 切牌确认弹窗与价签隐藏

## 目标
- 去掉游戏内 `RoomFrame/切牌/label` 上方价格数字，不再在按钮上显示 `100`。
- 点击「切牌」后先弹出「温馨提示」确认弹窗，动态文案“是否消耗{N}钻石，开启本次切牌？”，点「切牌」才发送切牌/扣费协议，点「取消」不执行。

## 改动文件
- 新增 `assets/V10/62-切牌确认弹窗/cut_confirm_popup_bg_v21.png` + `.meta`：1020×720 RGBA。按效果图轮廓（圆角主体 + 顶部菱形牌匾）抠图，保留金边/红弧/牌匾「温馨提示」和烘焙的「取消 / 切牌」按钮；正文区域擦除，用于运行时 Label 叠加。sprite frame uuid `714bb042-a8ea-433f-b72c-813f55079258`。
- `assets/resources/UI/panelGameView.prefab` 与 `assets/Scenes/drh8.fire` 同步：
  - 节点 189 `RoomFrame/切牌/label` `_active=false`。
  - 根节点追加全屏 `切牌确认弹窗`（`active=false`，挂 `cc.Widget` 45 全拉伸；`V8遮罩` + `面板` 600×423.53，面板挂居中 Widget 位于中心上方 24）。
  - `面板/面板底图` 使用新切图；`面板/文案第1行` 拆 `文案左`、`文案数量`（金色 248,203,120）、`文案右` 三个 Label；`面板/文案第2行` Label；四个 Label 均为 PingFF 40#、`_styleFlags=1`、白色 (245,245,245)。
  - 两个透明命中按钮 `切牌取消`（241.2×74.1，中心 -132.4,-118.2）与 `切牌确认`（247.1×74.1，中心 130.6,-118.2），带 `cc.Button`，由 `UIViewBase.onLoad` 统一绑定。
- `assets/scripts/UI/panelGameView.ts`：
  - `RefreshConsumePriceLabels()` 不再设置切牌价签，强制隐藏 `RoomFrame/切牌/label`；强秀/看剩余牌价签保留。
  - 新增 `ShowCutConfirmPopup(nCost)` / `CloseCutConfirmPopup()` / `ConfirmCutCard()`；第一行按字体 40# 计算三段宽度水平居中，动态显示后台 `CONSUME_CUT_CARD` 价格。
  - 原 `button.node.name == "切牌"` 校验（本人在局、钻石余额）后仅打开弹窗；新增 `切牌取消` 关闭、`切牌确认` 重新校验后再发送 `玩家_切牌_命令` + `玩家_消费_命令` 并提示「已发起切牌！」。

## 验证
- 静态检查：prefab / scene JSON 引用全部有效，节点 fileId 唯一；scene 内嵌 panelGameView 子树与 prefab 同步。
- 预览：`design-previews/效果图V10-new/62-切牌确认弹窗/preview_cut_confirm_closeup.png`、`preview_cut_confirm_1334.png`、`preview_cut_confirm_1624.png`（PIL + PingFF 模拟粗体，对照效果图文字位置/字号/颜色）。
- 待验证：Cocos Creator 2.4.13 导入刷新 Prefab/场景、实际点击按钮命中区与运行时 Label 粗体渲染、真机确认弹窗尺寸位置、确认后协议与扣费。

## 2026-12-21 16:13 进房报错修复
- 现象：进入房间时控制台报 `UIViewBase.onLoad` 的 forEach 回调内 `Cannot read properties of null (reading 'getComponent')`。
- 根因：新增「切牌确认弹窗」的 13 个组件把序列化关联字段写成了 `_node`；Creator 2.4.13 反序列化组件只识别 `node`，导致这些组件（含 `切牌取消`、`切牌确认` 的 `cc.Button`）加载后 `node` 为 null，`UIViewBase.onLoad` 遍历按钮时崩溃。
- 修复：`assets/Scenes/drh8.fire` 与 `assets/resources/UI/panelGameView.prefab` 中该弹窗的 13 处 `"_node"` 改为 `"node"`，其余字段未动。
- 验证：两文件 JSON 及节点/组件双向引用全量校验 0 异常；Creator 已于 16:13:03 自动重新导入，`library/imports/` 对应产物不再含 `_node`，112 个 `cc.Button` 的 `node` 引用全部有效，新增 `切牌取消`/`切牌确认` 分别指向对应节点。运行中的预览需重新加载后进房确认，真机与确认后的切牌/扣费流程仍待实测。

## 未完成
- 未提交；等待重新加载预览进房实测及真机确认。
