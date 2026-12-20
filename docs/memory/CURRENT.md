# qing 当前状态


## 2026-12-20 牌局回顾 / 文字牌谱 V11 1:1 落地
- 按 IMG_5162/5163 参考图重做切图（半透红霓虹面板/暖灰细边/粗体标题/56×44 徽章/64 头像环）与 Prefab/脚本/`drh8.fire`；文字牌谱顶268宽599、行高60；回顾分数下注居中 670.5、翻牌 122×60。预览 `design-previews/效果图V10-new/34-牌局回顾V10/`。待 Creator/真机确认，未提交。见[交接](handoffs/2026-12-20-review-v11.md)。

## 2026-12-20 实时战绩 V11 1:1 落地
- 按参考图 849×1851 逐像素量测重做 `assets/V10/19-实时战绩/record_*_v10.png` 13 张切图（半透黑玻璃 580×1492、标题+黑桃+红线、表头 544×58、行 544×66/距 9、分隔 544×54、围观卡 544×144、接牌+102×40 开关），改 `panelGameView.prefab`/`带入记录.prefab`/`观战对象.prefab`/`drh8.fire` 与 `panelGameView.ts`（分隔行/分数色/滑块/已结算行）。已出 1624/1334 预览，待 Creator/真机确认；未提交。见[交接](handoffs/2026-12-20-realtime-record-v11.md)。

## 2026-12-20 玩家信息 / 表情弹窗 V11 1:1 落地
- 按两版效果图重建 `panelUserInfo.prefab`、新增 `panelEmote.prefab` 及对应脚本（`userinfo_v11_*` 16 张切图；Widget 兼容 1334/1624；4 性格随机、表情 Tab 开道具弹窗并接扣钻流程），待 Creator/真机验证。见[交接](handoffs/2026-12-20-playerinfo-emote-v11.md)。

## 2026-12-20 牌局回顾背景半透明
- 游戏内右上角「牌局回顾」全屏底板 `牌局回顾/BG2` 的 `_opacity` 255→120，`drh8.fire` 与 `panelGameView.prefab` 同步；底图 `review_bg_ingame_v10.png` 不改，回顾列表/文字牌谱共用该半透明底板，可透出后方牌桌，行卡与文字保持原样。待 Creator 确认；未提交。

## 2026-12-20 牌局菜单紧凑版 1:1 落地
- 按用户确认的紧凑版效果图重做 `assets/V10/13-牌局菜单/menu/`：`menu_panel_4/5.png` 改为黑玻璃+红色霓虹描边、居中标题，右上角不设关闭按钮（1087×1548 / 1087×1842）；9 个 `btn_*.png` 改为 290×290 圆形玻璃按钮（含三角色 `解散房间`）；同名覆盖并更新 `.meta` 宽高，UUID 不变。
- `drh8.fire` 与 `panelGameView.prefab` 的 `ConfigMain` 同步：按确认效果图整体放大 1.4 倍，可见面板 448×658（节点 497.42×708.38，含外发光透明边，Widget left -11.71 / top 74.83 保持面板可见左缘 13、顶缘 100）；Layout GRID cell 132.71、左 padding 101.16 / 右 98.16（右侧留 3px 余量，防浮点边界把 2 列折成 1 列）、上 119.44、下 52.63、列距 162.4、行距 134.54；按钮节点 132.71×132.71，`红点` 移到 [46.2,43.4]、28×28/fs26；保留全部节点名、隐藏 `解散房间`、按钮事件与 8/9 按钮动态 4/5 行底板切换逻辑。另修 `RefreshConfigMainSize()`：每次先 `widget.updateAlignment()` 再取 `topY`，删除 `configMainTopY` 旧缓存，避免 750×1624 实机首次缓存设计态旧 y、第二次点左上角按钮时菜单下移一截。仅静态/PIL 合成校验，待 Creator 导入与真机确认；未提交。

## 2026-12-20 牌背替换为 H1~H3
- 按 H1→牌背0、H2→牌背1、H3→牌背2 顺序，将 `assets/resources/zuotype/牌背0~2.png` 与 `搓背0~2.png` 替换为 600×828 RGBA（沿用原 alpha 圆角蒙版；H1 裁掉底部黑边后缩放，H3 清理角部白底）；同步更新 `assets/V10/15-牌局设置/pset_card_blue/red/green_v10.png` 缩略图；保留原 `.meta`/UUID；待 Creator 导入与真机确认。

## 2026-12-20 牌桌 HUD 调整
- `drh8.fire`/`panelGameView.prefab`：隐藏 `RoomFrame/表情`；`切牌` 移到左侧（-324,-469，Widget bottom 155.5/left 8.5，与右侧盾牌同 y）并默认隐藏，`label` 移到图标上方（0,56）不再重叠；`安全卫士入口` 与 `盾牌` 104→85 并右/底对齐（right 8.5、bottom 155.5、y -469）。`DrhLogicMgr.ts` 玩家列表刷新时仅在 running 且自己已入座才保留切牌入口，旁观/等待/结算收起；`panelGameView.ts` 自己头像弹 `panelTalk`，其他人保持原逻辑。待 Creator/真机确认。

## 2026-12-20 游戏内桌面背景替换
- 按 b1~b5 顺序替换 `assets/resources/zuotype/1~5`：1 黑皮金边、2 沙滩、3 冰雪、4 绿绒、5 红绒；1~3 由 png 转 jpg（保留并改名 `.meta`/UUID，更新宽高），全部 JPEG q95 4:4:4，总体积约 3.1MB→2.0MB；同步重做 `assets/V10/15-牌局设置/pset_table_*_v10.png` 与 `settings_table_*.png` 五个入口缩略图；待 Creator 导入与真机确认。

## 2026-12-20 我的页背景框/资料卡修复
- `my_panel_clean.png` 重建为完整圆角上下边框的 9-slice 底板（原图底边被截断），meta 尺寸改为 1380×600、borderTop/Bottom/Left/Right=240/96/80/80，Prefab `功能面板底` Sprite 改 SLICED；`syncProfileScroll` bottomPad 19→33，按入口行数动态伸缩且完整显示。
- `V10底部装饰` Widget bottom 127.86→314（y=-263），与效果图底部对齐；`滚动区` Widget top 434→489（y=-172.5, height701）。
- `my_profile_card.png` 清除烘焙残留的 49561/3090 数字残影；`gold`/`stone` 文案改白色，垂直居中到胶囊内（y=98/40）。
- 背景板/资料卡左右补齐设计稿外发光边（裁剪从 x30..720 扩到 x20..730，宽 690→710）；`my_panel_clean.png` 重新按完整外框生成 710 宽 9-slice 模板（meta 1420×600，borderTop/Bottom/Left/Right=200/96/80/80），Prefab `信息`/`功能面板底` 宽 710，`syncProfileScroll` 同步设宽 710。
- 资料卡与 NG POKER 标题间距过近：Prefab `信息` y 378.845→360.845、`数据` y 375.812→357.812，且两节点的 `cc.Widget._top` 常驻生效必须同步 +18（150.155→168.155、153.188→171.188），整体下移 18，高度/锚点/子节点不变；待 Creator 验证。
- 资料卡底角两次局部贴图仍与旧边错位且角落为不透明黑块：改为从设计稿完整重建 `my_profile_card.png`（logical x20..730, y181..443 → 1420×552 RGBA），清除名字/ID/群主/金币钻石数字/五项统计数值等烘焙动态字，卡体外部做透明圆角+外发光 alpha；尺寸 1420×552、Prefab `信息` 710×276 不变，待 Creator 导入后实机确认。

## 2026-12-20 大厅筛选条修复
- 大厅筛选条「全/小/中/大」：重做 `lobby_tabs_bg.png`（去除烘焙文字/选中胶囊）与 `lobby_tab_on.png`（纯红胶囊无文字），Prefab 四个 `*文字` Label 恢复显示，避免选中态双层文字与花边。未提交，待 Creator 验证。

## 2026-12-20 大厅房间卡文案调整
- 去掉房间卡「剩余 X 分钟」显示（`剩余` 节点隐藏）；`30分钟 · 3/8人` 拆为两行 `30分钟` / `3/8人`，`ScrollItem.ts` 与 `panelMain.prefab` 的 `时长人数` 同步（高44、行高22）。房间信息整体下移：`时长人数` y=10，`玩法` 三行 y=-54.7 / 两行 y=-40。未提交，待 Creator 验证。

## 2026-12-19 「我的」整页新版 V10（确认效果图 1:1 落地）
- 按确认效果图重做 `assets/V10/04-我的/`（新背景、新黑玻璃资料卡底板、新增 `my_panel.png`/`my_bottom_deco.png`、标题条与 11 个圆形图标）并重排 `panelMain.prefab`「我的」页与 `ClubManagementView.syncProfileScroll()`；保留 `钻石池` 在 ID 下一行（仅群主可见）、隐藏 `当前俱乐部` 卡片。PIL 合成预览对照通过，待 Creator 导入/编译/真机验证；未提交未推送。见[交接](handoffs/2026-12-19-v10-batch52-three-pages.md)。

## 2026-12-19 「我的」资料卡整合钻石池（确认效果图落地）

- 效果图归档 `design-previews/效果图V10-new/33-我的V10/02-我的V10-钻石池整合效果图.png`；按图 1:1 落地：`panelMain.prefab` 的 `Main/我的/信息` 新增 `钻石池` 标签（ID 下一行、浅金 fs20），原 `当前俱乐部` 卡片整卡隐藏；`ClubManagementView.ts` 的钻石池改为只落在资料卡标签上（仅群主显示、`钻石池：`+有效数值或`--`，原数据/刷新链路不变），`syncProfileScroll()` 取消俱乐部卡占位并从滚动区顶部排列常用功能。静态校验通过，待 Creator 导入与真机验证；未提交未推送。见[交接](handoffs/2026-12-19-v10-batch52-three-pages.md)。

## 2026-12-19 三界面 V10（52）我的成员 / 玩家信息 / 我的红利

- 按 IMG_5114/5112/5111 新增 `assets/V10/52-三界面V10/` 17 个资源，改 `panelMain.prefab`（成员弹窗+内嵌玩家信息）、`panelClubPlayerInfo.prefab`、`panelMyHongli.prefab` 与 `ClubManagementView.ts`/`panelClubPlayerInfo.ts`/`panelMyHongli.ts`；列表拉满、分页底对齐，成员行 168/156 自适应且姓名/ID/团队人数/积分统一左对齐、右侧两列/对话按钮防压叠，玩家信息增返回热区并铺 `pi_plate`，V10 弹窗按画布等比缩放居中（不整屏铺满）且恢复深色遮罩，红利行距 82；已清净底板/行底板残字；玩家信息三枚金色页签改为独立激活/未激活切图切换，下级成员列表改为可滚动 ScrollView（每页10条），积分记录区上移紧凑排布。PIL/静态校验通过，待 Creator 导入与真机；未提交未推送。见[交接](handoffs/2026-12-19-v10-batch52-three-pages.md)。

## 2026-12-19 牌桌筹码 V10 落地

- 按用户确认将 NG POKER 筹码替换进游戏：`assets/V10/18-桌面元素/bf_chip.png` 覆盖为 256×256 RGBA NG 筹码（主体 244px + 轻微红色外发光，保留 `.meta`/UUID），`panelGameView.prefab`/`drh8.fire`/`coin.prefab`/`panelTalk.prefab` 引用自动生效；脚本 `_source/51-筹码V10/make_game_chip_asset.py`。仅静态/PIL 模拟校验，待 Creator 导入构建与真机；未提交。见[交接](handoffs/2026-12-19-chip-v10.md)。

## 2026-12-19 大厅新 V10（50）1:1 落地（发现页）

- 按用户最新大厅效果图 IMG_5086 重做发现页：覆盖 `assets/V10/02-大厅/` 全部 PNG（保留 `.meta`/UUID，更新宽高），`panelMain.prefab` 改背景/NG POKER 牌匾/资料卡 710×154/额度条 710×68/筛选条/2×2 房间卡片 355×401（两列左缘 15/380，行顶 477/890）/底部 750×280 导航；`ScrollItem.ts` 改单行“30分钟 · 2/8人”、玩法 22/24 三行、恢复“剩余 …分钟”；状态文字居中校准 fs20，名字色 (205,205,205)，状态胶囊重清无残影。背景 `lobby_bg` 重制为 1500×3248 干净底板（原切图脚本在 1/4 缩放图上仍按 `//4` 映射，只擦掉左上半屏，右/下房间卡片烘焙进背景；已改为逻辑坐标全量擦除并填近黑）。归档 `效果图V10-new/50-大厅新V10/`，脚本 `_source/50-大厅新V10/`。`lobby_nav_bg` 重制成 RGBA（dock 玻璃条以上仅筹码软 alpha+NG 徽章，其余透明），`房间列表(147)` Widget top468.5/bottom139，列表拉满到底部 BAR（卡片穿过筹码/徽章下方、被 dock 玻璃条上沿裁齐）；归档新增 `05-列表拉满到底部BAR-1624.png`。仅静态校验与 PIL 合成 1624 预览对照，待 Creator 导入/构建与真机 1334/1624 验证；未提交未推送。见[交接](handoffs/2026-12-19-lobby-v10-new.md)。

## 2026-12-19 新一批 8 套 V10 界面/弹窗 1:1 落地（42~49）

- 我的战绩、兑换钻石、金币流向、赠送记录、加入房间、加入俱乐部、创建俱乐部、游戏推广已按 8 张效果图改切图/Prefab/脚本并归档 `效果图V10-new/42~49-*`；新增 `assets/V10/42-新一批/` 9 张 plate/按钮（保留 UUID，共享 `gift/sp_bg.png` 未覆盖）。后续修正返回/X 点击区、兑换钻石擦字与档位卡框、我的战绩重影与分页金底、赠送/金币流向/战绩分页底残影。仅 PIL 合成预览，待 Creator 与真机；未提交未推送。见[交接](handoffs/2026-12-19-v10-batch42-49.md)。

## 2026-12-19 安全卫士 / 实时战绩 / 游戏内消息三套 V10 1:1 落地（39~41）

- 安全卫士（主Tab/封禁名单）、实时战绩、游戏内点消息三套按 4 张新效果图重做切图与 Prefab/Scene：覆盖 `assets/V10/25-安全卫士/`、`19-实时战绩/`、`06-消息/` 旧图并新增 `msg_back/refresh/overlay_v10`；`panelGameView.prefab/安全卫士·实时战绩`（含 `drh8.fire` 同步）、`带入记录.prefab`、`观战对象.prefab`、`panelMessage.prefab` 及 `panelGameView.ts`、`panelMessage.ts` 已改。归档 `效果图V10-new/39~41-*` 含 1624/1334 预览；仅 PIL 合成预览核对，待 Creator 导入/构建与真机；未提交。见[交接](handoffs/2026-12-19-v10-security-record-message.md)。 随后修正：安全卫士大盾/红小盾/卡片绿盾/`sg_entry_shield` 与 `NG·卫士` 标题改为从原图 5056 直接抠像素回贴并重出 03~06 预览。再修正：实时战绩整体 scale 0.84（约 80% 宽×74% 高居中大半屏）、底板 opacity 150 透出牌桌；`带入记录.prefab` 头像 56/环 62、昵称左缘 -253 不再被头像遮挡。 底部围观/搓牌整组下移靠底（bottom 298/210→238/150）、列表 bottom 520→460 拉伸居中；分隔行切图中心留空（菱形移至 ±104/±118），文字不再压图标。

## 2026-12-19 四套 V10 弹窗重设计 1:1 落地（35~38）

- 牌局设置（`系统设置`）、补芒提醒（`芒果提示`）、带入积分（`带入窗口`）、弹窗提醒（`panelMsgView`）已按 4 张新效果图改 Prefab/Scene/切图并归档 `效果图V10-new/35~38-*`；仅静态校验与 PIL 合成预览，待 Creator 导入/构建与真机；未提交。见[交接](handoffs/2026-12-19-v10-popup-redesign-4.md)。

## 2026-12-19 牌局回顾 V10（34）换皮

- 新图入 `效果图V10-new/34-牌局回顾V10/`；29 张 2x 切图、panelGameView/回顾对象 Prefab、drh8.fire、`ApplyReviewHandLayout` 已改；仅静态校验，待 Creator/真机。见[交接](handoffs/2026-12-19-review-v10-redesign.md)。

## 2026-12-19 「我的」俱乐部卡片按钮迁入常用功能网格

- 已按确认效果图 1:1 改入 `panelMain.prefab` 与 `ClubManagementView.ts`：俱乐部卡改纯信息卡（高 215），8 个可见功能按钮按香槟金圆形图标迁到常用功能 Grid 队首，节点名/点击与显隐逻辑不变；新切图在 `assets/V10/04-我的/`。仅静态校验，待 Creator 导入与实机验证，见[交接](handoffs/2026-12-19-my-club-card-buttons-to-grid.md)。
- 12-19 同时完成：成员概况底板/入会申请列表重叠修复、加入房间与创建/加入俱乐部弹窗 V10、房间卡片文字、旧蓝弹窗/回座/一键邀请贴图、系统设置整页 V10 换皮（新切图+奶油金图标+Prefab+金色状态），均待 Creator 导入核验，见[交接](handoffs/2026-12-19-members-summary-layout.md)。

## 2026-12-18 分工约定

- 助手只改代码/配置/脚本/文档并做只读检查与单测；Creator 构建、xcodebuild、热更、服务端部署由用户执行。

## 2026-12-18 大厅重设计 V10 落地

- 发现页、房间卡片、底部导航已按确认效果图重写进 `panelMain.prefab` 并覆盖/新增 `assets/V10/02-大厅/` 切图（脚本未改），见[交接](handoffs/2026-12-18-lobby-redesign-v10.md)。仅静态校验，待 Creator 导入与真机验证。

## 2026-12-18 安全卫士 V10

- 安全卫士已入 Prefab/Scene/脚本并部署后端与公开接口，见[交接](handoffs/2026-12-18-security-guard-v10.md)。

## 2026-12-18 NG 标识统一
- 界面 NG 标识统一为应用图标风格，见[交接](handoffs/2026-12-18-ng-brand-unified.md)。
- 12-19 牌匾复用更新/设置/密码/排行榜/注册重置；修 panelMain Toggle target 与房间点击空引用报错，待 Creator 验证，见[NG标识](handoffs/2026-12-18-ng-brand-unified.md)。

## 历史条目

- 2026-12-17 及之前的当前状态条目已归档至[归档](archive/2026-12-19/CURRENT-history.md)。

更新时间：2026-12-19

## 更早批次

见 [`handoffs/`](handoffs/)：11-23~11-25 的自动化通道、客服站、自动输赢平衡等历史交接。
## 本轮实时核对：记忆整理

## 最近报告的 UI 状态

## 待核实项与工作边界

- 2026-09 原文见[归档](archive/2026-11-06/current-sep-consolidation.md)；待验证项不构成执行授权，动手前重新核实未提交差异。
