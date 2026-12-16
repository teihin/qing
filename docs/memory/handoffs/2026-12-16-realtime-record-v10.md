# 2026-12-16 实时战绩弹窗 V10 效果图

- 状态：**仅效果图，待用户确认；未改任何 Prefab / 场景 / 游戏资源**。分支 `codex/club-ui`，工作目录 `/Volumes/SSD/qing`。
- 用户需求：重新设计游戏内「实时战绩」弹窗美术，要求搭配现有黑红桌面、高级专业，先出效果图。

## 交付

- `design-previews/效果图V10-new/19-实时战绩/01-实时战绩-实机效果.png`（750×1624 实机效果，底图复用已批准的 `18-桌面元素重设计/01-桌面元素-实机效果.png` + 暗色遮罩 + 新面板）。
- `design-previews/效果图V10-new/19-实时战绩/02-战绩细节展示.png`（1500×2500 细节规范：配色、标题、进行中/已结算行、围观、搓牌开关）。
- 设计源 `design-previews/效果图V10-new/_source/19-实时战绩/`：`record.html`（面板 582×1500，`?only=1` 输出透明面板 `panel.png` 1164×3000）、`gen_record_title.py`（行楷金漆标题 `title_record.png`，沿用 18 地九王做法）、`render.js`、`render_detail.js`、`avatars/`（从用户截图裁的头像，仅预览用）、`c_*.png`（细节裁切）。

## 视觉

- 体系：黑红玻璃 + 香槟金 + 红反光（延续 15 轻量版 / 16 图标 / 17 空位 / 18 桌面元素），彻底去除旧青蓝玻璃/蓝描边/蓝表头。
- 面板：582×1500 圆角 30，暗酒红渐变玻璃（#4E171D→#1B070A）+ 顶部暖光/底部红反光 + 斜向高光 + 45° 细菱纹 + 香槟金渐变描边（外 1.7px）+ 内侧 1px 金细线 + 四角金色 L 角标。
- 标题：行楷金漆立体字「实时战绩」+ 左右金黑桃 + 翼线与金菱形 + 红晕，右上圆形金边关闭钮。
- 表头：酒红玻璃胶囊 538×50，四列昵称/带入/积分/倒计时，金细竖分隔。
- 列表：行高 62/60，宽 538；进行中行酒红高亮 + 左侧金红竖条 + 右侧红点；已结算行暗玻璃 + 铜金头像环 + 弱化字色；分隔行「以下为已结算记录」金线菱形；「没有更多记录」弱化收尾；空区淡金黑桃水印。
- 围观：538×192 酒红玻璃卡，金渐变「围观」+ 金线 + 右侧「2 人观战中」+ 淡黑桃水印 + 金环头像。
- 搓牌：金渐变「搓牌」+ 金线菱形；关闭态暗酒红槽 + 香槟金圆形旋钮；右侧「已关闭 / 20 钻/次」。
- 配色：主底 #4E171D→#1B070A；金描边 #F8DDA8→#B4803F；文字 #F3D9A6；积分正 #FF6A57 / 负 #F2C977。

## 旧结构与后续实施定位（若确认）

- 旧面板在 `panelGameView.prefab` 内节点 `实时战绩`：根 750×1334；`bg` 594×1262 pos(-73.588,0)；`战绩标题` 466×124 pos(-83.588,537)；`表头` 570×64 pos(-73.588,423)；`战绩列表` 552×690 pos(-73.588,30)；`title2`(围观) pos(-73.588,-359.5)；`围观底板` 546×190 pos(-73.588,-422)；`围观列表` 500×122 pos(-73.588,-442)；`搓牌字/搓牌线/搓牌开关` 位于底部；`关闭上层` 58×58 pos(178.412,558)。
- 旧资源与逻辑：`panelGameView.ts` 维护战绩列表（活跃在前、已结算分页在后）、围观列表、搓牌开关（`V8价格`、`V8状态`、`滑块`、`Background`）。新稿按同结构同位置出图，实施时替换底板/标题/表头/行皮肤与开关皮肤并保持节点名与逻辑不变。
- 本稿尺寸按 750×1624 长屏视觉做 582×1500，实施时需按旧 594×1262（1334 设计尺寸）对齐并由 Widget 拉伸，先与用户确认是否按现有节点尺寸 1:1 落图。

## 未验证

- 仅静态效果图；未进游戏、未真机、未构建。


## 实施记录（2026-12-16，已落地，未提交）

- 资源：`assets/V10/19-实时战绩/` 新增 14 张 2x 切图与 meta（`record_bg_v10` 1164×3000 透明圆角底、`record_title_v10` 1164×344、`record_thead_v10` 1076×100、`record_row_live_v10` 1076×124、`record_row_sold_v10` 1076×120、`record_watch_v10` 1076×384、`record_divide_line_v10` 1076×80、`record_toggle_track_v10` 192×96、`record_toggle_knob_v10` 80×80、`record_close_v10` 92×92、`record_cuo_title_v10` 160×108、`record_cuo_line_v10` 360×32、`record_avatar_ring_v10` 100×100、`record_scroll_thumb_v10` 8×60）。生成源：`_source/19-实时战绩/parts.html` + `render_v10_assets.js`（独立部件导出，修复了重叠/嵌套 `.cuo` 样式问题）。
- 换皮脚本：`_source/19-实时战绩/apply_record_v10.py`（幂等）；改 `assets/resources/UI/panelGameView.prefab` 与 `assets/Scenes/drh8.fire` 的 `实时战绩` 子树、`assets/resources/Prefabs/带入记录.prefab`、`assets/resources/Prefabs/观战对象.prefab`；原文件备份 `/tmp/record_v10_pre.bak/`（临时，不入库）。
- 面板：`bg` 换新底并把旧 `_opacity=170` 改为 255（否则游戏内容透出）；`战绩标题` 594×176 top=36；`表头` 550×50 top=218（旧 4 Label+3 分隔隐藏，文字烘焙进图）；`战绩列表` top=282 bottom=555（1624 高 787 / 1334 高 498），`cc.Layout` spacingY=6；`围观底板` 552×198 bottom=324；`围观列表` 500×122 bottom=330；`title2` 隐藏；`搓牌字` 80×54 bottom=189、`搓牌线` 180×16 bottom=210、`搓牌开关` x=16 bottom=187、状态/价格 Label x=118、滑块 40×40、`Background` scaleX 还原为 1；`关闭上层` 50×50 top=70 x=173.4；`V8列表状态` 20px 暖金 top=640；`围观底板` 下新增 `V8观战人数` Label（右对齐 14px 香槟金，不写死人数）。
- 围观：移除 `围观列表/view/content` 内嵌旧 `观战对象` 模板（清空 `_children`），统一加载 `Prefabs/观战对象`；`观战对象.prefab` 头像 56 + 60 金环，名字 19px 暖金。
- 行预制体：`底`/`V8本人底` 用 `record_row_live_v10`，`V8结算底` 用 `record_row_sold_v10`；`head/img` 46 居中于 x=-241、`ring` 50×50 同 x；`name` x=-130 160×34 21px、`in` x=2 21px、`score` x=102 22px、`countdown` x=208 21px；`V8离桌` x=-130 y=-21 12px；`V8分隔` 原先无组件且 `_opacity=60`，已补 `cc.Sprite`（`node` 指向自身、唯一 `_id`）并置 opacity=255、538×40、隐藏，作为分隔/尾部提示的金色渐隐线+菱形。
- 脚本 `assets/scripts/UI/panelGameView.ts`：`UpdateRealtimeSqueezeState` 轨道固定白色；分隔提示改「以下为已结算记录」16px (210,172,114)，尾部提示 15px (196,166,122)；`MakeRealtimeHintRow` 隐藏 `ring`、保留并激活 `V8分隔`；`FillRealtimeSeatedRow` 恢复 `底` 显示、积分色正 (255,106,87)/负 (242,201,119)/零 (240,218,180)、离桌文字暖灰金 (190,164,130)；`FillRealtimeSettledRow` 隐藏 `底`（避免进行中底的金条/红点透出）、文字 (211,190,159)、积分正 (233,96,79)/负 (221,183,115)/零 (240,218,180)；`onGameWatcherListInfo` 写入 `V8观战人数`（`scrollGuanZhan.nCount`）。
- 验证：Cocos 预览 `localhost:7456` headless Chromium，750×1624 与 750×1334 双档；在场景内用真实 `Prefabs/带入记录` 实例经 `FillRealtimeSeatedRow/FillRealtimeSettledRow/MakeRealtimeHintRow` 注入 2 进行中 + 4 已结算，`onGameWatcherListInfo` 注入 2 围观；坐标全部无压叠、Widget 拉伸正确，搓牌开关 on 态 `滑块.x=24`、文案「已开启」；截图 `design-previews/效果图V10-new/19-实时战绩/03-实机落地-1624.png`、`04-实机落地-1334.png`。控制台仅测试环境缺登录账号导致的 `roomID/guuid` 报错（非本次改动引入；测试里绕过 `CheckSmallPlay`/头像拉取），无本次资源/prefab 错误。
- 未验证：仍未做 Creator 构建、真机/线上服务联调、真实服务端下发数据与头像加载、`drh8.fire` 内该子树之外的其它旧实时战绩引用（已同步 patch，未单独跑 fire 编辑）；未提交/推送。


## 追加调整（2026-12-16，未提交）

- 去掉进行中行倒计时右侧红点：`_source/19-实时战绩/parts.html` 给 `#s_rowlive .row.live::after` 加 `display:none`，重出 `assets/V10/19-实时战绩/record_row_live_v10.png`（图片尺寸不变、meta/uuid 不变），预览 1624/1334/1900 三档截图红点像素为 0。
- 底部贴底、列表上下拉伸、节省纵向空间：`战绩列表` Widget 改 top=282 bottom=439（1624 高 903 / 1334 高 613）；`围观底板` bottom=208；`围观列表` bottom=214；`搓牌字` bottom=132；`搓牌线` bottom=153；`搓牌开关` bottom=130（都比原先下移约 57–116px，贴近面板底部但保留底部装饰线 40px 左右间距）。`围观底板/围观列表/搓牌字/搓牌线/搓牌开关` 均为单底对齐 Widget（alignFlags=4），`战绩列表` 为上下拉伸（alignFlags=5）。
- 子树全部 `cc.Widget` 补 `_alignMode=2`（ALWAYS），适配手机不同屏幕高度与窗口变化；`apply_record_v10.py` 已同步，重跑同步到 `panelGameView.prefab` 与 `drh8.fire`。
- 验证：预览 750×1624 / 750×1334 / 750×1900 三档，列表随高度伸缩、围观/搓牌始终贴底无压叠；03/04 实机落地截图已更新。
