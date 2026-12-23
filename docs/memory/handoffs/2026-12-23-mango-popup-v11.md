# 补芒提示弹窗 V11 新设计 1:1 落地

- 范围：`panelGameView.prefab`、`assets/Scenes/drh8.fire` 的 `芒果提示` 节点组；未改脚本/接口。
- 新增切图（`assets/V10/07-弹窗/`）：
  - `mango_popup_v11.png`（1040×720 RGBA）：面板+六边形「温馨提示」标题牌合并底图，擦净动态文案与按钮区域，外轮廓/原图暖光晕保留透明通道。
  - `mango_btn_cancel_v11.png`（450×180 RGBA）：深红黑「取消」按钮，胶囊外透明光晕。
  - `mango_btn_ok_v11.png`（457×180 RGBA）：亮金「确定」按钮，胶囊外透明光晕。
  - 新 `.png.meta` 已生成；原 `_v10` 资源留存未删。
- Prefab/场景改动：`bk` 650×450 换 popup SpriteFrame；`msg` y=48.1、字号 46/行高 56、金色 (250,218,163)；`确认芒果` (139.7,-88.1) 285.625×112.5 换金按钮；`关闭上层` (-137.5,-88.1) 281.25×112.5 换取消按钮；两按钮 Sprite `_type` 改 SIMPLE；旧 `V8标题` 设 `_active=false`（标题已烘焙进新底图）。
- 独立静态核对：Prefab/fire JSON 解析、节点尺寸/坐标/精灵 UUID/新 meta 维度校验通过；模拟预览 `/tmp/mango_new/mock_final.png`。未在 Creator 中导入/编译/真机验证；未提交推送。
- 注意：工作区中 `XuanManager/agent-client/client.js`、`docs/memory/handoffs/2026-12-21-human-reserve-yield.md` 为其他任务改动，勿混入本次提交。
