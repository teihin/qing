# 牌局回顾翻牌确认弹窗 V24（2026-12-21）

- 需求：游戏内牌局回顾点「翻牌」时的扣费确认弹窗按效果图 1:1 换新美术（原共用旧 `扣费提示` 弹窗）。
- 资源：新增 `assets/V10/66-翻牌确认弹窗V24/flip_confirm_popup_bg_v24.png`（664×452 RGBA，sprite uuid `125d6457-b5b3-476c-8621-ca59646d00bb`）。从效果图裁出弹窗主体：保留圆角框、红色外发光、四角括号、「温馨提示」标题与装饰线、取消/确定按钮；擦除正文并清理面板内透过来的背景残影；外圈背景以红色辉光抠成透明 alpha。
- Prefab/场景：`panelGameView.prefab` 与 `drh8.fire` 的 `panelGameView` 下新增隐藏根 `翻牌确认弹窗`（全屏 Widget、V8遮罩色 0,10,22 透明度 190）；`面板` 585.19×398.35 居中；`面板底图` 用 V24 切图；`msg` Label 450×104、PingFF 32#、行高 41、居中换行、颜色 245,245,245、位置 (0,34.59)；透明命中按钮 `翻牌取消`（-119.42,-106.2，207.99×66.98）与 `翻牌确认`（117.66,-106.2，215.04×66.98），节点 opacity 0、Button zoomScale 0.94。
- 脚本：`assets/scripts/UI/panelGameView.ts` 的 `ShowFlipReviewConfirm` 改开 `翻牌确认弹窗`（`ShowFlipReviewConfirmPopup` 动态写 msg，文案保持「确认消耗{N}钻石翻开本局所有牌吗？」/ 免费「确认翻开本局所有牌吗？」）；点击 `翻牌取消` 关闭，`翻牌确认` 关闭后走 `ConsumeAndFlipReviewCards`。旧共用 `扣费提示` 及 `确认翻牌` 分支保留给历史逻辑，延时仍用旧弹窗。
- 预览：`design-previews/效果图V10-new/67-翻牌确认弹窗V24/`（左右对比、1624/1334、免费态）。
- 验证：prefab/场景 JSON、`__id__`、父子/组件 node 引用静态检查 0 异常；仅 PIL 预览对照，待 Creator 2.4.13 导入、TS 编译、真机点击与翻牌扣费实测。未提交。
