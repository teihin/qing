# 2026-12-16 额度授权记录 V10 效果图（已实施，静态核对通过）

- 交付：`design-previews/效果图V10-new/04-我的/05-额度授权记录.png`（750×1624，PIL 合成）。
- 生成脚本：`/tmp/hl4/qg/build_qg.py`（`python3 /tmp/hl4/qg/build_qg.py` 重跑）；横幅原图 `/tmp/hl4/qg/hero.png`（image_gen：深红桌+金币金条+金色天平）。
- 设计：沿用金币流向模板——顶栏 120（圆形返回 64 + 46 号金字标题「额度授权记录」）；横幅 750×330 @y120 底部渐隐；分节标题「额度授权明细」；表头 698×64 四列 时间/盟主/授权额度/余额（分隔线 x=205/442/594）；行高 100 间距 10，共 8 行（y 608 起至 1478）；分页 @y1504。
- 行内：时间 24 号居中 x=115；金色徽标 40×40 @x=207；盟主 25 号 @x=254；副行「类型 · 俱乐部 · 触发人」17 号起，宽超 182px 自动缩字（约 15px）；额度 30 号右对齐 578，正红 (255,90,72) / 负绿 (167,231,29)；余额 27 号右对齐 712。
- 状态：用户只要求效果图，`assets/resources/UI/panelQuotaGrantRecord.prefab` 与行模板 `额度授权记录对象.prefab` 未改动；`CURRENT.md` 已近字节上限，未追加条目。
## 2026-12-16 实施落地（静态核对通过，未进引擎）

- 改动文件：
  - `assets/V10/04-我的/quotagrant/`：14 张 1x 切图 + meta（`qg_banner` 750×330、`t_qg_title` 286×51、`t_qg_section` 750×60、`t_qg_head` 698×64、`qg_head` 698×64 九宫、`qg_row` 698×100 九宫、`qg_hair` 1×112、`qg_btn` 76×76、`qg_pill` 170×64、`qg_first/prev/next/last` 30×30、`ic_qg` 48×48）；复用 `sp_bg`、`sp_topbar`、`hl_back`。
  - `assets/resources/UI/panelQuotaGrantRecord.prefab`：背景→`sp_bg`；新增`横幅`(T=120)、`分节标题`(T=457)；`标题栏`→`sp_topbar`+`t_qg_title`，`关闭`→`hl_back`；`表头底`/`表头` 698×64(T=528)；`列表`(T=608,B=120) + Layout 间距 10；`分页`(B=44) 四钮→`qg_btn`+箭头子节点；`V8页码底框`→`qg_pill`。
  - `assets/resources/Prefabs/额度授权记录对象.prefab`：根→`qg_row` 九宫；`type`/`typelabel` 左对齐 x=-121；`time` 居中 x=-260；`count` 右对齐 x=203；`now` 右对齐 x=337；`V8类型图标_quota`→`ic_qg`(40×40)；三条分隔线→`qg_hair`，x=-170/67/219。
  - `assets/scripts/UI/panelQuotaGrantRecord.ts`：仅 2 行色值（count 正红→(255,90,72)，now 余额→(238,226,204)）。
- 脚本位于 `/tmp/hl4/qg/`：`gen_assets.py`（重跑会换 uuid，需重拷 `bak/` 原件后重跑 `patch_prefab.py`、`patch_row.py`）、`preview.py`（静态渲染 8 行样例 `/tmp/hl4/qg/render.png`）。
- 9 宫切图按效果图 1x 出图（引擎 9 宫圆角按原图像素绘制，2x 会放大圆角）。
- 校验：`render.png` vs 效果图 mean abs 0.48；残留差异仅在副行 SHRINK 缩字 1px 与圆角抗锯齿；两 prefab sprite uuid 全部可解析、`__id__` 无越界。
- 未验证：Creator 刷新导入新切图/文件夹 meta、引擎实机运行、构建、真机；`CURRENT.md` 未追加（近字节上限）。
