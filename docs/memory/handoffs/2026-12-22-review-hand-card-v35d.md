# 2026-12-22 牌局回顾手牌放大与行紧凑化

## 目标
- 用户反馈牌桌内「牌局回顾」手牌太小，要求全部放大且不重叠；同时降低每个玩家表项高度、缩小表项间距，让一屏显示更多内容。

## 改动
- `assets/resources/Prefabs/回顾对象.prefab`（牌桌内回顾行，594 宽）：
  - 根节点与 `底_庄/底_开牌/底_弃牌` 高度 180→**160**；
  - 4 张 `handbig` 卡片 63×84→**80×106**（pos ±39→±41），`BK0/BK1` 与 Widget 同步 80×106，`line` 38×6@y-58 → **48×6@y-69**；
  - `牌组1` 尺寸 135×100→162×106，位置动态为 **(-79,-3.5)**；`牌组2` 动态 **(93,-3.5)**；组间 8px、组内 2px 间隙；
  - `牌型1/2`、`三花` 节点 x 对齐 -79 / +93，y 69→**64.5**（不压卡片上沿）；
  - 头像 `head`/`V7头像框`/`环_开牌`/`环_弃牌` y 33→**31**，`庄` y 63→**60**，适配 160 行高。
- `assets/scripts/UI/panelGameView.ts`：`ApplyReviewHandLayout` 窄行分支（row.width<650）改为 `g1(-79,-3.5)` / `g2(93,-3.5)`，单组时 g1(-79,-3.5) 且 g2 关闭；宽行（>=650，玩家战绩/结算回顾共用）保持不变。
- `assets/resources/UI/panelGameView.prefab`：`牌局回顾/回顾列表/view/content` 的 Layout `_N$spacingY` 18→**8**。
- 三张行背景图 `assets/V10/20-牌局回顾与文字牌谱/review_row_{dealer,open,discard}_v10.png`：1188×360→**1188×320**，保留上下 40px 圆角/描边，仅压缩中段 280→240；对应 `.meta` 的 texture/subMeta width/height/rawWidth/rawHeight 同步 1188×320，UUID 不变。
- 备份：`/tmp/回顾对象.prefab.bak`、`/tmp/panelGameView.prefab.bak`、`/tmp/review_bg_bak/`。

## 验证与未完成
- 已做：`panelGameView.ts` TS 转译 0 诊断；Prefab JSON 解析与行内尺寸/间距统计（卡宽80/中心距82、行高160+间距8=168 pitch，列表可视 777 约可显示 4.6 行）；按新 Prefab 参数与实际头像/牌面/行背景合成 622×777 列表预览，确认卡片放大且组内、组间、右侧分数/下注文字均无重叠。
- 未做：Cocos Creator 导入（新背景 PNG/meta 刷新）、真机核查牌型标签与弃牌/庄家换肤；未提交/推送。


## 追加按截图修正
- 用户反馈表项间距仍偏大：`panelGameView.prefab` 回顾列表 content Layout `spacingY` 8→**2**。
- 用户反馈中间两张牌靠太近：改为四张牌等间距，卡宽 80、中心距 86、三处间隙均 **6px**；`回顾对象.prefab` 与 `ApplyReviewHandLayout` 同步为 `牌组1` 中心 **-77**、`牌组2` 中心 **+95**，组内 `handbig/handbig copy` 偏移 ±41→**±43**，组宽 166；`牌型1/2/三花` x 对齐 -77/+95。总占位 x=-160..178，左侧距头像环 26px、右侧距分数/下注文字留白仍充足。
- TS 转译 0 诊断；备份 `/tmp/回顾对象.prefab.bak2`、`/tmp/panelGameView.prefab.bak2`；未提交。


## 场景内嵌覆盖与牌组 Layout 根因修正
- 根因1：`assets/Scenes/drh8.fire` 内嵌了 `panelGameView.prefab`（asset uuid 1c485fb2-...）的完整节点副本，场景中的 `牌局回顾/回顾列表/view/content` 的 Layout `spacingY` 仍为 **18**，覆盖预制体值，导致行距毫无变化；已直接改场景该字段 18→**2**（备份 `/tmp/drh8.fire.bak`）。
- 根因2：`回顾对象.prefab` 的 `牌组1`(26)/`牌组2`(57) 挂着启用的 `cc.Layout`（horizontal，`spacingX=15`），运行时会按 80 宽 + 15 间距重排两张牌，覆盖我们写的 ±43：组内间隙 15px，而组间只有 6px 预算导致中间两张重叠 3px。已把两组 Layout `spacingX` 15→**6**、`layoutSize.width` 97→**166**；配 `ApplyReviewHandLayout` 组中心 -77/+95，四张牌等距 86、三处间隙均 6px。
- 备份 `/tmp/回顾对象.prefab.bak3`；TS 转译保持 0 诊断；需 Creator 重新加载场景后验证（若编辑器仍开着旧场景，先还原/重开避免内存旧数据覆盖）。
