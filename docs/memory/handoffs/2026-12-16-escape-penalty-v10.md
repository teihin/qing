# 2026-12-16 逃跑惩罚统计 V10 效果图（已实施，静态核对通过）

- 交付：`design-previews/效果图V10-new/04-我的/06-逃跑惩罚统计.png`（750×1624，PIL 合成，红黑金 V10 风格）。
- 生成脚本：`design-previews/效果图V10-new/_source/04-我的/build_ep.py`（应用户要求去掉顶部横幅图，仅保留下方内容）。
- 保留原显示内容：标题「逃跑惩罚统计」；汇总「联盟名 + 今日应扣 / 到账 / 笔数 / 人数」；表头 时间 / 玩家 / 扣款 / 分盟 / 牌桌；行内 时间 HH:MM、玩家名、扣款负数（绿 (167,231,29)）、分盟（无 settle_batch 时第二行「待结转」）、牌桌；分页 首页/上一页/页码/下一页/尾页。
- 复用切图：`assets/V10/04-我的/quotagrant/qg_head.png`（表头底）、`qg_row.png`（行底九宫）、`qg_btn.png`、`qg_pill.png`、`qg_first/prev/next/last.png`；顶栏色带与返回圆钮取样自 `05-额度授权记录.png`。
- 布局（750×1624）：顶栏 120 + 标题 46 号金字；无横幅；汇总卡 698×96 @ (26,142) 左联盟名 + 右四项；表头 698×64 @y256（列界 x +110/262/404/552）；列表行 698×100 间距 10 起 y334，共 10 行（=页容量）；分页 @y1504（钮 76×76，页码底 170×64）。
- 状态：仅设计稿，`assets/resources/UI/panelEscapePenalty.prefab`、`assets/resources/Prefabs/逃跑惩罚记录对象.prefab` 未改动；待用户确认后再实施。

## 2026-12-16 实施落地（静态核对通过，未进引擎）

- 改动文件：
  - `assets/V10/04-我的/escapestat/`：新增 `t_ep_title.png`(295×52 金字标题)、`t_ep_head.png`(698×64 五列表头+竖线)、`ep_sep.png`(1×112 行内竖线 alpha150)、`ep_cardsep.png`(1×112 汇总卡竖线 alpha105) 及 meta；复用 `qg_head`(汇总卡/表头底九宫)、`qg_row`(行底九宫)、`qg_btn`/`qg_pill`/`qg_first/prev/next/last`、`sp_bg`/`sp_topbar`/`hl_back`。
  - `assets/resources/UI/panelEscapePenalty.prefab`：根 750×1624；背景→sp_bg；标题栏 sp_topbar+标题字 t_ep_title；`汇总卡`(698×96 qg_head, T=142) 子节点 联盟名/联盟分隔/应扣_标题/应扣值/到账_标题/到账值/笔数_标题/笔数值/人数_标题/人数值；表头底(qg_head)+表头(t_ep_head) T=256；列表 T=334 B=120 L/R=26、Layout spacingY=10；分页 B=44 固定坐标（旧 Layout 关闭）、四钮 qg_btn+箭头、页码底 qg_pill、页码色 (58,22,10)。
  - `assets/resources/Prefabs/逃跑惩罚记录对象.prefab`：根 698×100→qg_row 九宫；time(-294, fs24)、name(-163, fs25, w150)、money(锚点1,右缘43, fs30 右对齐, 绿)、club(129, fs22, w142)、room(276, fs22, w124)；新增子节点 `待结转`(129,-16, fs15, 琥珀色, 默认隐藏)；4 条分隔 ep_sep x=-239/-87/55/203。
  - `assets/scripts/UI/panelEscapePenalty.ts`：SetSummary 改为分别写 联盟名/应扣值/到账值/笔数值/人数值（路径 `汇总卡/xxx`，联盟名空时连同 联盟分隔 隐藏）；SetRowInfo 中「待结转」改独立副行（无 settle_batch 时显示并上移 club.y=11，否则 0）。
- 校验：`/tmp/ep/r_ep.py`（同目录 `_source/04-我的/r_ep.py`）按 prefab JSON 静态渲染 `/tmp/ep/render.png` 与效果图 mean abs 2.68（差异主要来自标签实色/描边渲染方式差异，布局与文字位置一致）；两 prefab sprite uuid 全部可解析、`__id__` 无越界、激活节点父子引用一致。备份在 `/tmp/ep/bak/`。
- 未验证：Creator 刷新导入 `escapestat` 新切图、引擎实际运行、构建、真机；未提交（等用户确认）。
