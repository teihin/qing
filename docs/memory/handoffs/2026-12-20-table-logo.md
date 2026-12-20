# 2026-12-20 桌面 LOGO 独立透明贴图层

- 目录/分支：`/Volumes/SSD/qing`，`codex/club-ui`（未提交）。
- 目标：桌面 LOGO 不烘焙进桌面背景，改为独立透明贴图层叠加在桌面图上，位置/缩放/透明度可在编辑器中直接调整；按用户图 2 位置（750×1624 标准坐标中心 `375,1000`）放在桌面中部偏下。
- 新增资源：`assets/resources/zuotype/logo/table_logo_1.png`~`table_logo_5.png`（500×162 RGBA 透明底，分别对应 黑皮金边/沙滩/冰雪/绿绒/深蓝（原红绒已按用户新蓝色桌面图替换） 的压印色，带 `.meta`）。
- 改动文件：
  - `assets/resources/UI/panelGameView.prefab` 与 `assets/Scenes/drh8.fire`：复用 `BK/img` 节点（原旧 LOGO 节点），激活显示、250×81、Sprite 默认引用 `table_logo_1`、新增 `cc.Widget`（alignFlags 17 顶锚+水平居中，`_top=959.5`、hc=0，预制体 pos y=-333）；渲染层级在桌面图之上、其他游戏 UI 之下。
  - `assets/scripts/UI/panelGameView.ts` `UpdateTableImg()`：切换桌面时按 `strName`（1~5，异常回退 1）加载 `zuotype/logo/table_logo_N` 到 `BK/img`。
- 预览与生成脚本：`design-previews/效果图V10-new/53-桌面LOGO/`（`00-五桌面LOGO效果总览.png`、`0N-*-棋盘LOGO预览-1624.png`、`NGPOKER-独立透明贴图-五套.png`、`NGPOKER-桌面LOGO-透明底.png`）；`design-previews/效果图V10-new/_source/53-桌面LOGO/gen_table_logo_preview.py`、`apply_table_logo_layer.py`。
- 验证：静态检查（PNG 尺寸/RGBA alpha、meta UUID 与 Prefab/Scene 引用一致、Widget 参数）；开发环境无 Creator 运行态，**待 Creator 导入/编译及实机 1334/1624 验收**。重跑 gen 脚本会刷新 meta UUID，须同步重跑 apply 脚本。
- 未提交/未推送（含此前头像与更换头像界面未提交改动）。
