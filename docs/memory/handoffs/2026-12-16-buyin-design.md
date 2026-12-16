# 带入积分弹窗 V10 设计 + 实施（2026-12-16）

## 目标
用户提供旧蓝版「带入积分」弹窗截图，要求继续设计 V10 美术效果（黑红玻璃 + 香槟金霓虹）；先出效果图，待确认后再 1:1 实施到 `panelGameView.prefab` 的 `带入窗口`。

## 现有实现参考
- 节点：`panelGameView/带入窗口`（2972，Widget 全屏拉伸），子节点 `bk/V8底板/V8标题/关闭上上层`、`msg`（金额 Label fs108）、`Slider`（560×45，Background/Fill/Handle，ProgressBar）、`已带入`（Label 0）、`gold`（背包积分 Label，右侧值）、`确认带入`（Button）、`关闭上层`（取消，Button）、`V8_already/V8_balance_label/V8_minimum/V8_maximum`（Sprite 文字）、`V8最低值/V8最高值`（Label）、`钻石余额/实时扣钻石`（默认隐藏，入座扣钻房显示）、`余额不足提示`（隐藏）。
- 脚本：`assets/scripts/common/BuyinDisplay.ts` 绑定 slider/fill/amount/minimum/maximum/already/balance/stoneRow/stone/stoneCostRow/stoneCost/confirm，负责档位、显示格式与「本次带入/带入积分/背包积分」数值刷新；`panelGameView.ts` 控制带入窗口开关、按钮和充值提示。旧 prefab 的 `V8_already` 文字资源需要实施时确认显示的是「已带入」还是「带入积分」（效果图按旧截图显示「带入积分」）。
- 旧 prefab 还有 `V8_selection/V8_amount/V8_balance` 旧蓝版合成底图，当前 `active=false`，效果图未采用，实施时可复用或替换。

## 产物
- `design-previews/效果图V10-new/22-带入积分/01-带入积分-实机效果.png`（750×1624）
- 脚本：`design-previews/效果图V10-new/_source/22-带入积分/build_buyin.py`（复用 21 弹窗工具函数与 `settle_bg.png`，可重跑）

## 设计要点（逻辑坐标，750×1624）
- 面板 678×756：x 36..714，y 396..1152；顶部中央六边形标题牌中心 (375,396)、半宽 178/半高 42、斜边 24；关闭钮中心 (656,468) 视觉 r31。
- 「本次带入」中心 (375,496)；金额凹槽 (94,524)-(656,660) r22；数字「50」中心 (375,596) fs106 金渐变。
- 滑杆轨道 (118,701)-(632,719)，手柄中心 (118,710) r20；最低/最高行 y754，左 x94，右 x656。
- 积分内卡 (92,786)-(658,946) r20；两行中心 y825 / y907，行首小钻 x111，标签 x128，值右对齐 x636；分隔线 y866。
- 提示 y988；按钮 y1028..1092：取消 (72..364)、确认带入 (386..678)，均 292×64。

## 未完成 / 下一步
- 未切图、未改 `panelGameView.prefab`/场景/脚本、未运行态验证、未提交。
- 用户确认后：生成 V10 切图到 `assets/V10/22-带入积分/`，patch `panelGameView.prefab` 的 `带入窗口` 子树，保留所有节点名、Button/Slider/ProgressBar/BuyinDisplay 引用与 Widget；切图时注意 `Slider/Background` 为 Sliced 轨道、`Fill` 为进度填充、`Handle` 为圆形手柄；登录/入座扣钻房隐藏行保持原逻辑。


## 实施记录（2026-12-16）
- 目标：按用户确认的 `22-带入积分/01-带入积分-实机效果.png` 1:1 实施到 `panelGameView.prefab/带入窗口`，保留节点名、事件、`Slider/ProgressBar/Button/BuyinDisplay` 引用和 Widget，兼容 750×1624 / 750×1334；未提交。
- 新增切图：`assets/V10/22-带入积分/` 15 张（`buyin_panel_v10` 726×804、`buyin_title_v10` 420×160、`buyin_close_v10` 120×120、`buyin_caption_v10` 360×48、`buyin_amount_bg_v10` 590×164、`buyin_slider_track_v10` 514×18、`buyin_slider_fill_v10` 514×18（九宫格左右 9）、`buyin_handle_v10` 76×76、`buyin_balance_card_v10` 594×188、`buyin_label_bringin_v10`/`buyin_label_balance_v10` 120×40、`buyin_label_min_v10`/`buyin_label_max_v10` 60×36、`buyin_btn_cancel_v10`/`buyin_btn_confirm_v10` 324×96；`_source/22-带入积分/gen_buyin_assets.py` + `buyin_ids.json`。
- Prefab patch：`_source/22-带入积分/patch_buyin_prefab.py` 写入 `assets/resources/UI/panelGameView.prefab`（4754 对象）；`带入窗口` 根仍 750×1334 Widget 全屏，子节点按 1624 画布中心偏移定位：`V8底板` [0,38] 726×804、`V8标题` [0,416] 420×160、`关闭上上层`（bk 下）[281,344] 120×120、`V8_caption` [0,316] 360×48 active、`V10金额底框` [0,220] 590×164、`V10积分底框` [0,-54] 594×188、`msg` [0,216] 480×130 PingFF 106、`Slider` [0,102] 514×45（Background/Fill 514×18、Handle 76×76、ProgressBar totalLength 514、progress 0）、`V8_minimum` 左锚 [-289,58]、`V8_maximum` 右锚 [193,58]、`V8最低值` 左锚 [-229,58] fs24、`V8最高值` 右锚 [281,58] fs25、`V8_already` 左锚 [-255,-13]、`已带入` 右锚 [261,-13] fs33、`V8_balance_label` 左锚 [-255,-95]、`gold` 右锚 [261,-95] fs33、`V10提示` [0,-176]、`确认带入` [157,-248] 324×96、`关闭上层` [-157,-248] 324×96；`V8_selection/V8_amount/V8_balance/V8_hint` 保持隐藏；`余额不足提示` 未改；`mask` opacity 255→150。
- 接线：`BuyinDisplay` 原有 slider/fill/amount/minimum/maximum/already/balance/stoneRow/stone/stoneCostRow/stoneCost/confirm 引用全部保留；动态数值 Label 改 PingFF（uuid fd7307b2-...）；静态标签 `V8_already/V8_balance_label/V8_minimum/V8_maximum` 换切图；`关闭上上层` 仍在 `bk` 下、parent.parent 为 `带入窗口`，`关闭上层/确认带入` parent 为 `带入窗口`，事件链不变。
- 场景同步：`_source/22-带入积分/sync_scene_buyin_subtree.py` 将 `带入窗口` 子树同步进 `assets/Scenes/drh8.fire`（4953→4765 对象），同步清理旧孤儿对象。
- 运行态验证（网页预览 1624/1334，`/tmp/buyin_test.js`、`/tmp/buyin_test2.js`）：面板 body 1624=36..714/396..1152、1334=36..714/251..1007；节点 rect 与设计坐标一致；`configure(50,10,49324,50,0,49324,1,0)` 显示 50 / 0 / 49,324；`slider.progress=1` 时 Handle 中心 x=632、Fill 118..632；emit slide 半程 amount=530、cur=530、fillW=259.7、handleX=2.7；未见本次 UI 报错（页面启动仍有旧场景 roomID/guuid 空值报错，与换皮无关）。
- 实机截图：`22-带入积分/02-实机落地-1624.png`、`03-实机落地-1334.png`、`04-实机落地-1624-最大档.png`。
- 待验证：Cocos Creator 重启/导入确认、编辑器可见、原生构建、真机与服务端真实房间数据；未提交/未推送。
