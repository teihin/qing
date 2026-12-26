# 2026-12-26 实时战绩底部对齐与“搓牌”文字修正

- 目录/分支：`/Volumes/SSD/qing`，`codex/club-ui`；未提交。
- 切图：`design-previews/效果图V10-new/_source/40-实时战绩V10/gen_record_v11.py` 的 `build_cuo_title` 文字由「接牌」改为「搓牌」，仅重生成 `assets/V10/19-实时战绩/record_cuo_title_v10.png`（176×96，UUID `de6cc1e0-d6b9-52ab-92a9-a8da2b9d634d` 未变）。
- 布局调整（`panelGameView.prefab` 与 `assets/Scenes/drh8.fire` 内嵌副本同步；Widget 仍贴底适配 1624/1334）：
  - `战绩列表`：top265、bottom 519→348，高度拉伸至 1011（1624 基准），列表区域上下拉满；`V8列表状态` 改为 TOP+BOTTOM 拉伸（top265/bottom348、verticalAlign 居中），「暂无战绩」在列表区垂直居中。
  - `围观底板` bottom 363→190，`围观列表` bottom 380→207（保持卡片内偏移 17）；`搓牌字/搓牌线/搓牌开关` bottom 283/296/281→127/140/125，整行底部距面板底边约 27px，围观卡片与搓牌行间距约 17px。
  - `title2` 同步 bottom 290→117（节点默认 inactive）。
- 预览：`design-previews/效果图V10-new/40-实时战绩V10/07-实机落地V12-1624.png`、`08-实机落地V12-1334.png`、`09-空列表状态V12-1624.png`。
- 已验证：Prefab/场景 JSON 合法性、Widget 拉伸后尺寸与坐标、两档静态预览无压叠；未执行 Cocos Creator 编译/真机验证，未提交推送。
