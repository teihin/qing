# 房间顶部奖池条 V38（2026-12-22）

## 目标

按用户最新奖池参考图 1:1 实现游戏内顶部奖池条，切图不花、不变形，数字沿用参考图金色美术字并保持金额动态更新。

## 改动位置

- 新素材：`assets/V10/79-房间奖池V38/`
  - `ingame_jackpot_bar_v38.png`（744×144 2x 干净底图，显示 372×72）
  - `ingame_jackpot_digits_v38.png`（840×88 位图数字/符号图集，字符 `0123456789.,-+`，每格 60×88）
  - `ingame_jackpot_digits_v38.fnt`（BMFont，size/lineHeight=88，xadvance=60）
- 预览与生成脚本：`design-previews/效果图V10-new/82-房间顶部奖池V38/`、`design-previews/效果图V10-new/_source/82-房间奖池V38/gen_jackpot_v38.py`
- `assets/resources/UI/panelGameView.prefab` 与 `assets/Scenes/drh8.fire`：`奖池条` 节点 372×72（top=18.786 保持），背景换新底图；子节点 `num` 改 207.3×43.93、Widget left=135.6/right=29.1/top=12.8/bottom=15.27，Label 字号 43.43，指向新 `.fnt`，水平左对齐、垂直居中、SHRINK。
- `assets/scripts/logic/DrhLogicMgr.ts`：`UpdateCurJiangChi` 字号缩放公式适配每格 60×88。

## 校验

- 静态检查：Prefab/场景 SpriteFrame UUID、字体 UUID、fnt→PNG textureUuid 一致；预览图 01/02/03 已核对无残影、风格一致。
- 尚未真机/预览运行态验证；本轮按用户要求**不再执行编译、热更生成或上传**，本地已撤销本次临时生成的热更包与清单变更，服务器仍为外部任务部署的 8.0.93。
- 未提交 Git（用户未要求提交）。

## 下一步

用户验证效果后再由用户自行编译、上传。