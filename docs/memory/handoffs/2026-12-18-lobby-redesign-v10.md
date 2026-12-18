# 2026-12-18 大厅重设计 V10 落地（发现页 + 底部导航 + 房间卡片）

## 目录 / 分支
- 仓库 `/Volumes/SSD/qing`，分支 `codex/club-ui`；未提交（按约定未执行 commit/push）。
- 效果图最终验收版：`design-previews/效果图V10-new/26-大厅重设计/01-大厅重设计-渲染效果图.png`（750×1624）。

## 目标
按用户确认的效果图 1:1 实现到游戏：黑红流线背景、3D 椭圆水晶房间舱、左右玩家槽、新筛选/资料卡/额度条/排行榜/设置/LOGO 牌匾、左下角 NG 写实筹码叠、底部水晶 dock + 中央 NG 徽章 + 四个水晶导航按钮。保留旧节点名、脚本绑定、`.meta` UUID、动态加载契约；保留 `panelMain.prefab` 单行压缩格式。

## 改动文件
### 美术切图（assets/V10/02-大厅/，均为 2x）
- 覆盖（保留原 `.meta` 与 sprite-frame uuid，仅更新 width/height）：
  - `lobby_bg.png` 1500×3248（纯背景，无筹码）；`lobby_brand.png` 792×280（NG POKER 牌匾）
  - `lobby_icon_settings_hd.png` 180×180；`lobby_rank.png` 352×180
  - `lobby_profile_bg.png` 1476×380（含两个货币胶囊/图标/金币·钻石静态标签）；`lobby_avatar_ring_profile.png` 224×224（透明中心金环）
  - `lobby_quota_bg.png` 1460×184（含硬币/标题/分隔菱形/三角徽标）；`lobby_tabs_bg.png` 804×176；`lobby_tab_on.png` 224×140；`lobby_check_off/on.png` 66×66
  - `lobby_join.png` 444×208；`lobby_copy_icon.png` 64×64；`lobby_card_bg.png` 710×908（卡片 + 椭圆舱空框）
  - `lobby_status_live/wait/full.png` 352×136（红/金/深色水晶胶囊含圆点）；`lobby_private.png` 128×52
  - `lobby_nav_bg.png` 1500×360；`lobby_nav_center.png` 380×380；`lobby_nav_{service,club,promo,mine}(_on).png` 260×252
- 新增（新 uuid）：`lobby_chips.png` 340×300；`lobby_avatar_ring_slot.png` 104×104（透明中心金属环）；`lobby_stake_capsule.png` 300×128；`lobby_tab_off.png` 176×92（透明）。
- 生成脚本：`design-previews/效果图V10-new/_source/26-大厅重设计/export_lobby_assets.py`（调用 `build_lobby_redesign.py` 绘制函数导出，`asset_uuids.json` 记录 32 个 sprite-frame uuid）。

### Prefab：`assets/resources/UI/panelMain.prefab`（单行压缩 JSON，5080→5146 对象）
重写脚本：`design-previews/效果图V10-new/_source/26-大厅重设计/modify_lobby_prefab.py`（脚本为一次性落地记录，二次运行前需先回退 prefab）。
- `Main/发现`（111）子节点：
  - 112 背景 → `lobby_bg.png`，750×1624，Widget 45 全拉伸。
  - 新增 `筹码装饰` → `lobby_chips.png` 170×150，Widget 12（贴左 0 / 贴底 144）。
  - 738 大厅品牌 → `lobby_brand.png` 396×140，Widget 9（left=-6, top=-1）。
  - 729 游戏设置入口 → 90×90，Widget 9（left=494, top=18）；709 排行榜 → 176×90，Widget 9（left=564, top=18）。
  - 753 资料卡 → `lobby_profile_bg.png` 738×190，Widget 17 top=104；子节点重排：头像 754（mask/img 88×88 椭圆，`V8头像前框` 改为 `lobby_avatar_ring_profile.png` 112×112 透明中心环，pos -279,0）、name（31 号左对齐）、id（20 号左对齐）、复制ID（32×32）、VIP文字（15 号，默认隐藏）、gold/stone（25 号左对齐，pos x=113, y=±33/-23）；旧 `金币框/钻石框/VIP/TXT/测试/管理/编辑资料` 保持 inactive。
  - 127 额度条 → `lobby_quota_bg.png` 730×92，Widget 17 top=266；保留动态 `俱乐部额度值`（左对齐 22 号金）与 `联盟池值`（左对齐 22 号白），析构旧标题/金币框。
  - 601 过滤 → `lobby_tabs_bg.png` 402×88，Widget 9（left=14, top=342），Layout 禁用；`全/小/中/大` Toggle 四个，中心 x=79/171/258/346、宽 88×46，Background=`lobby_tab_off.png`，checkmark=`lobby_tab_on.png` 112×70（Toggle target/checkMark 已指向新 Sprite 组件）；`有空位` Toggle 复选框 33×33 中心 (432.5,384.5)，文字 `空位文字` 左对齐 x=459；`加入房间` 按钮 222×104 中心 (631,386)。
  - 158 房间列表 → 750×738（编辑器 1334 参考），Widget 45（left/right 0, top=432, bottom=164）；view 159 Widget 45 全拉伸；content 160 anchor(0.5,1) pos(0,369) Layout 关闭；`55af2...` 虚拟列表：itemHeight=454、spaceX=12、spaceY=12、columns=2（item 355×454 → 两列左缘 14/381）。
- 房间模板 `房间对象`（167，内嵌在 `scrollview2.itemPrefab`）：355×454，`lobby_card_bg.png`；子节点：
  - `房间号`（33 号，y=+138）、`底皮底`（`lobby_stake_capsule.png` 150×64，y=+94）+ `底皮`（Label 25 号，y=+94）、`时长人数`（16.2 金，y=+20）、`玩法`（20 号/行高 35.5 多行居中，y=-38.75，高 112）、`剩余`（16.2 金，y=-91.5）。
  - `状态_进行中/等待中/已满`（176×68，中心 y=-173.5）+ `状态文字`（Label 20 号，x=+4）；默认 `状态_进行中` 显示，其余隐藏（由 `ScrollItem.Refresh` 切换）。
  - `私密`（`lobby_private.png` 64×26，右上，默认隐藏）。
  - `玩家1`~`玩家8` 复用旧子树：节点中心 x=∓139.5、y=161/55/-51/-157（slot0-3 左列，slot4-7 右列）；mask 48×48 椭圆 + img 48×48（去掉 Widget）、新增 `头像环`（`lobby_avatar_ring_slot.png` 52×52 透明中心环，位于头像之上、名字之下）、`名字` y=-33 11.2 号；旧头像按钮等子节点已移出。
- 底部导航 `Down`（1813）：750×180，Widget 20 bottom=0；Sprite=`lobby_nav_bg.png`；移除旧底图 1814。子节点：
  - `客服` Button：130×126，pos(-274,4)，Sprite=`lobby_nav_service.png`；保留 `红点`（inactive）。
  - `发现` Toggle：190×190，pos(0,54)，节点 Sprite=`lobby_nav_center.png`，旧 Background/checkmark/New Node 已移出，Toggle target/checkMark=null、isChecked=true。
  - `俱乐部` Toggle：pos(149,4)，Background=`lobby_nav_club.png` / checkmark=`lobby_nav_club_on.png`。
  - `推广` Toggle：pos(-150,4)，Background/checkmark=`lobby_nav_promo(_on).png`。
  - `我的` Toggle：pos(273,4)，Background/checkmark=`lobby_nav_mine(_on).png`；保留 `红点`（inactive，pos 38,40，22×22）。

### 脚本
- 未改 `panelMain.ts` / `ScrollItem.ts` / `scrollview2.ts`：节点名、组件名、`Main/发现/...` 路径、`toggle.node.parent.name === "过滤"` 契约全部保留。

## 静态校验
- prefab JSON 全部 `__id__` 在界内，引用 uuid 均可解析（剩余 4 个为引擎内置 material/资源）；文件保持 1 行。
- 用导出切图 + prefab 坐标写了临时 PIL 合成检查（`/tmp/preview_prefab.py` 仅本机临时）：布局与最终效果图一致，发现并修正：过滤条锚定（601 改左上锚定 left=14/top=342）、`空位文字` 重新激活（parent 为 685，pos 26.5,-1.5）、`玩法` 多行块中心 y=-38.75/高 112、头像环改为透明中心（不遮头像）。
- 新 png `.meta` 字段结构与旧 meta 一致（ver 2.3.7 / texture / sprite-frame）。

## 未验证 / 待办
- **未在 Cocos Creator 导入/预览，未构建、未热更、未真机验证**：需用户打开 Creator 确认图片导入、prefab 无缺失资源并实机核对 1334/1624 两档布局。
- 运行态需重点看：`ScrollViewNoEnd`/`scrollview2` 内容区顶部起点（top=432, bottom=164）、房间卡片头像 `ImageManager.SetLocalAvatar` 在 48×48 椭圆 mask 的裁切、`状态文字` 与三态胶囊对齐、底部导航 Toggle 选中态切换（Background 常显 + checkmark 叠在上层 on 图，必要时可改成切换节点 active）。
- `assets/resources/Prefabs/房间对象.prefab`（43 对象）未同步：其调用在 `panelMain.ts` 3470 附近已被块注释，当前为死代码；若后续复用需按内嵌 167 模板同步。
- 设计迭代源脚本 `build_lobby_redesign.py` 仍在 `design-previews/.../_source/26-大厅重设计/`。

## 追加（2026-12-18 运行截图反馈）
- 空位占位：新增 `assets/V10/02-大厅/lobby_seat_empty.png`（52×52@2x 透明底暗色玻璃圆 + 实线暗红金属环/顶部高光 + 人形轮廓；用户否掉虚线后改为实线），`export_lobby_assets.py` 导出；`add_lobby_empty_seats.py` 给 `房间对象` 模板 `玩家1~8` 每个槽位追加 `空位图标` 子节点（位于 `头像环` 之后、`名字` 之前，默认 active）。
- `assets/scripts/common/ScrollItem.ts`：玩家槽位始终 `active`；空位时隐藏 `mask`/`头像环`/`名字` 并显示 `空位图标`，有人时反过来显示头像环 + 头像 + 名字；另在 `Refresh` 中按是否地九王把 `玩法` 的 `lineHeight` 设为 27/35.5，避免三行“地九王”与“剩余 …”压叠。
- 未做 Creator 导入/构建/真机验证；Prefab 仍为单行压缩 JSON。

## 追加 2（2026-12-19）
- 房间卡片中间底皮胶囊只显示皮数：`ScrollItem.Refresh` 把 `game_pi` 去掉“底皮/局数”后取 `/` 前一段并补“皮”（如 `1/3` → `1皮`、`2/4` → `2皮`，空值 → `--`）。

## 追加 3（2026-12-19 登录主 LOGO 换横版牌匾）
- 新增 `assets/V10/01-登录界面/login_logo_plaque.png`（1080×380@2x，透明底，540×190 逻辑画布；NG 3D 徽标在左、银白 3D POKER 在右，黑玻璃牌匾+银粉/暗红金属边+克制红光晕）及新 `.meta`（独立 texture/sprite uuid，不复用旧竖版 `login_logo.png`，避免影响 `排行榜.prefab`/`panelUpdate.prefab` 引用）。生成脚本 `design-previews/效果图V10-new/_source/25-NG品牌统一/build_login_logo.py`（顺带把 `build_lobby_redesign.py` 中 `text_3d` 的 pad 由 10*S 调到 16*S，修复大字号 POKER 的 E 底横被裁成 F 的问题）。
- `assets/resources/UI/panelLogin.prefab` 节点 23 `登录LOGO`：size 200×280 → 540×190，pos y 140 → 127，Widget `_top` 387 → 445、`_originalWidth/Height` 540/190；`cc.Sprite._spriteFrame` 指向新 sprite uuid。其余节点未动，JSON 仍是原多行格式。
- 仅静态校验，未在 Creator 导入/预览/构建/真机验证。
