# 2026-12-22 牌桌/结算牌局回顾与战绩返回修正

- 目录/分支：`/Volumes/SSD/qing`，`codex/club-ui`，Cocos Creator 2.4.13。
- 改动：
  - `assets/Scenes/drh8.fire`：`牌局回顾/回顾列表/view/content`（3288）Layout `spacingY` 18→**2**（场景内嵌副本覆盖预制体）。
  - `assets/resources/Prefabs/回顾对象.prefab`：`牌组1/2`（26/57）Layout `spacingX` 15→**6**、`layoutSize.width` 97→166；牌组中心 -77/+95，组内卡 ±43，四张 80×106 等距 6px。
  - `assets/resources/Prefabs/回顾对象2.prefab`：结算内回顾宽行 706，牌 75×101→**80×106**（BK0/BK1 同步），`牌组1/2` Layout `spacingX`→6、`layoutSize` 166×106、组中心 ±84→**±86**（卡中心 -129/-43/43/129，间距均 6）；`line` y -55→-57；`牌型1/牌型2/三花` x 对齐 ±86。
  - `assets/scripts/UI/panelGameView.ts`：`ApplyReviewHandLayout` 宽行分支牌组 ±84→**±86**（单组 -86）；窄行分支维持 -77/+95。
  - `assets/resources/UI/panelRecordInfo.prefab`：`牌局回顾/title/关闭上上层`（315）热区 (-315,-25) 72×72 → **(-315,-54) 84×84**，对齐 `settle_review_title_hg_v19.png` 内烘焙箭头中心（贴图内箭头中心比例 0.1387/0.5676，映射到标题图节点再叠加 -205,-47）。
  - `assets/scripts/UI/panelRecordInfo.ts`：非牌桌场景（我的战绩/大厅历史战绩等）的 `关闭上上层` 不再隐藏 `牌局回顾` 自身，和 `关闭` 一样 `closePanelByName(this.node.name)`，返回来源列表；`OnClubRoomPlayedScore`、`OnRoundScore` 及 `WebLoadingManager.loadBlockingRes` 回调增加 `cc.isValid(this.node/scroll)` 保护，避免关页后迟到回调访问销毁节点。
- 校验：两份脚本 TS 转译 0 诊断，Prefab JSON 可解析、尺寸/间距数值核对通过。备份 `/tmp/回顾对象2.prefab.bak`、`/tmp/panelRecordInfo.prefab.bak`、`/tmp/panelRecordInfo.ts.bak`。
- 未验证：Creator 重新导入/场景刷新、牌桌与结算回顾实际显示、返回热区点击、我的战绩→结算→返回真实运行；未提交推送。
