# 游戏内玩家信息弹窗 V10 设计（2026-12-16）

## 目标
用户要求按当前黑红玻璃 + 香槟金 V10 语言设计「玩家信息弹窗」（`panelUserInfo.prefab`）美术效果图；先出效果图等确认，本轮不改 Prefab/脚本。

## 产物
- `design-previews/效果图V10-new/21-玩家信息弹窗/01-玩家信息-实机效果.png`（750×1624，默认锁定态）
- `design-previews/效果图V10-new/21-玩家信息弹窗/02-玩家信息-解锁状态.png`（750×1624，扣钻解锁态）
- 脚本：`design-previews/效果图V10-new/_source/21-玩家信息弹窗/build_player_info.py`（复用 `10-牌局结算/build_settlement.py` 与 `build_review.py` 工具函数及 `settle_bg.png`，可重跑）

## 设计要点
- 弹窗 678×1140（left 36/top 214），深酒红近黑玻璃 + 金→红渐变描边 + 红色外发光 + 四角金线；顶部红晕、底部微红。
- 标题「玩家信息」55px 香槟金渐变居中（加粗垫底）+ 菱形分隔；右上 64px 红玻璃圆形关闭钮。
- 资料区：140px 头像 + 香槟金渐变环/红色环境晕光/星芒；`ID: 981050` + 金色叠卡复制图标；昵称 38px；「语音聊天」金色 ON 开关。
- 「语音回放」暗玻璃按钮（线性麦克风）、「赠送」香槟金主按钮，均 292×64。
- 统计 609×326：6 格 186×102 玻璃数据卡（总手数/总胜率/摊牌率；胜利/平局/失败）；锁定态 ** 改为更清晰的两枚香槟金四角星；「查看（扣除 10 钻石）」360×52 胶囊；解锁态显示 128/62%/18%/79/12/37 并改「已解锁」。
- 道具 3×2：抓鸡/钓鱼/Nice/大拇指/炸弹/屎 6 张 186×164 玻璃卡（沿用 V7 彩色图标），底部冰金钻 + 价格；1 钻 Nice 卡金边/金晕/星芒高亮。
- 沿用 V7 图标：`assets/V7/player_info_v8_icon_{chicken,fishing,nice,like,bomb,poop}.png`；头像 `assets/resources/avatars/头像01.png`。

## 落地（2026-12-16，用户确认后同日实施）

### 改动文件
- 新增切图 17 张：`assets/V10/21-玩家信息弹窗/userinfo_*_v10.png` + `.meta`；生成脚本 `_source/21-玩家信息弹窗/gen_player_info_assets.py`，固定 UUID 表 `_source/21-玩家信息弹窗/player_info_ids.json`。
- `assets/resources/UI/panelUserInfo.prefab`：由 `_source/21-玩家信息弹窗/patch_player_info_prefab.py` 1:1 patch（可重跑）。
  - 主面板 `bk copy` 726×1188（体 678×1140+pad24），居中 Widget hc0/vc+28；1624 body=36..714 / 214..1354，1334 body top69/bottom1209。
  - 标题（560×110，含分隔菱形）挂在 `bk copy/玩家信息`；关闭钮 120×120 居中 (281,530 root)；头像环 216 挂在 `数据/头像`，`mask/img` 同步 140×140；`分隔线` 隐藏。
  - 资料行：txt/id/name/copy 按设计坐标；`屏蔽语音` Toggle 96×64 底/勾（OFF 左象牙旋钮，ON 金轨右白钮）；按钮 324×96 / 340×96（含 pad16）；统计面板 650×354、6 卡 202×118；新增 `统计/锁_总手数..失败` 6 个四角星节点；`查看` 392×84 + 子节点 `V10已解锁` 380×72（烘焙勾+「已解锁」）；道具 6 项 206×184（Nice 214×192 热门金边），节点名/图标子节点/价签沿用；`鲨鱼` 置 inactive（原与钓鱼重叠）。
  - 保留全部原节点名、事件、Button/Toggle 引用；所有挪动面板节点带居中 `cc.Widget`。
- `assets/scripts/UI/panelUserInfo.ts`：
  - 新增 `SetStatsLockState(locked)`，锁定/解锁切换 6 个数值节点与 `锁_*` 四角星；`UpdateInfo` 调用。
  - `RefreshViewButton` 改为按钮常显：解锁后禁用 Button、隐藏父 Sprite/锁定文字、显示 `V10已解锁`；锁定文案改「查看（扣除 N 钻石）」带空格。
  - 新增 `RefreshCopyIdPosition()` 按 ID 文本宽度动态摆复制图标（start 及 scheduleOnce0 各调一次）。
  - 道具价签逻辑未改（Nice 节点名 `label` 保持静态 1，其余 `label copy` 后台价）。
- `design-previews/效果图V10-new/21-玩家信息弹窗/` 增加 03~06 实机截图；README 已补落地记录。

### 验证
- `node --experimental-strip-types --check assets/scripts/UI/panelUserInfo.ts` 通过。
- Prefab JSON 371 objects，引用无越界；新增 SpriteFrame UUID 均在 `assets/V10/21-玩家信息弹窗/*.meta`；`/update-db` 导入成功。
- Playwright 网页预览（drh8 + 直接实例化 prefab，模拟账号 club_make=123456、stone=9999、GetConsumeStone=10、CheckNoAudio=true）在 750×1624、750×1334 两档验证：body 矩形精确；锁定 `锁_*`=true/数值=false、查看进入价文案正确；解锁后数值显示 128/62%/18%/79/12/37、四角星隐藏、`V10已解锁` 显示、父 Sprite 关闭、Button interactable=false；6 个道具价签 10/10/1/10/10/10；复制图标 x=330..366（ID 文本后 17px）。截图 `/tmp/playerinfo_{locked,unlocked}_{1624,1334}.png` 已拷到 03~06。控制台仅场景自身 roomID/guuid 报错（测试替身 account 缺字段，非本面板逻辑错误）。

### 未验证 / 注意
- 未重启 Cocos Creator 安装包/构建、未真机、未接服务端真实账号与真实扣钻流程（确认弹窗→扣钻→解锁仅走代码路径，解锁态用脚本字段模拟）。
- `msk` 压暗从 104 调到 150，属本次视觉调整；如觉得底层牌桌偏暗可回调。
- 工作区前序未提交修改保留；本轮未提交、未推送。
