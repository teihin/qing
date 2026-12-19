# 2026-12-19 V10 安全卫士 / 实时战绩 / 游戏内消息 1:1 落地（39~41）

- 目录/分支：`/Volumes/SSD/qing`，`codex/club-ui`（未提交）。
- 目标：按用户 4 张新效果图（IMG_5056 安全卫士 Tab、IMG_5058 封禁名单 Tab、IMG_5055 实时战绩、IMG_5054 游戏内消息）1:1 实现到游戏并归档 `效果图V10-new`。
- 改动文件：
  - 切图：`assets/V10/25-安全卫士/sg_*.png`（12 张覆盖，含 `sg_entry_shield`）；`assets/V10/19-实时战绩/record_*_v10.png`（13 张覆盖）；`assets/V10/06-消息/msg_bg|title|row.png` 覆盖 + 新增 `msg_back_v10`、`msg_refresh_v10`、`msg_overlay_v10`（各带 `.meta`）。原 UUID/spriteFrame 保留。
  - Prefab/Scene：`assets/resources/UI/panelGameView.prefab`（安全卫士面板居中 y=0、名单滚动 top107 h432、实时战绩面板 714×1440 widget top64/bottom120/left18/right18、标题/关闭/表头新列位、列表 top297/bottom520、围观底板 bottom338、围观列表 bottom343、搓牌/状态/价签）、`assets/resources/Prefabs/带入记录.prefab`（name x=-232，行高 68）、`assets/resources/Prefabs/观战对象.prefab`（180×56）、`assets/resources/UI/panelMessage.prefab`（列表 top182、模板行头像 -280/昵称 -218/时间 318/红点 324、标题 top75、刷新右 142 顶 70、返回左 16 顶 67、游戏内遮罩新增）、`assets/Scenes/drh8.fire`（同步安全卫士 95 + 实时战绩 266 objects）。
  - 脚本：`assets/scripts/UI/panelGameView.ts`（实时战绩在座/已结算行红绿灰配色、分隔标题 18px、搓牌价签「轮/次」）、`assets/scripts/UI/panelMessage.ts`（LIST_TOP 182、ROW_GAP 20、预览/昵称配色、刷新按钮点击、游戏内隐藏聊天托管与 BF 开关）。
  - 生成/归档：`design-previews/效果图V10-new/_source/39-安全卫士V10/`、`40-实时战绩V10/`、`41-游戏内消息V10/` 与公共预览 `_source/render_previews_v10.py`；`效果图V10-new/39~41-*`（原图 + 1624/1334 预览）。
- 验证：切图生成脚本运行成功；PIL 合成预览 1624/1334 目视核对无压叠（1334 下实时战绩列表改 bottom520 与围观卡留 8px 间距）；Prefab JSON 可解析；未做 Creator 导入/构建/真机。
- 未完成/下一步：Creator 导入核验新图与 prefab 显示；真机核对 1624/1334、消息刷新/红点/时间布局、安全卫士入口盾牌、实时战绩滚动与搓牌状态；按用户指令再提交推送。

## 修正：安全卫士盾牌 / 标题还原（用户反馈后）
- 根因：`gen_security_v10.py` 里 `NG·卫士` 标题、大盾、副标题红盾、卡片绿盾、桌面入口 `sg_entry_shield` 均为程序手绘近似（尖角水晶盾+细字体），与原效果图 5056（青铜边祖母绿大盾 + 粗黑体金白标题）不一致。
- 修正：脚本新增 `_cut_bright`（亮色 alpha matte 取标题/副标题文字）、`_cut_sil`（亮像素围栏 + Pillow floodfill 外背景透明化 + 中心连通域清理，注意 `Image.fromarray(m,'L').copy()`）+ `_paste_orig`；`build_main_static` 直接贴原图真实像素（标题 ROI 160,468,540,556；红小盾 158,584,210,637；副标题 216,588,618,630；大盾 662,434,916,700；卡片绿盾 188,744,237,797），按原图→面板局部映射 `(ox-97)/1.448, (oy-227.3)/1.448`；`build_entry_shield` 用同一大盾抠图收紧 alpha 包围盒生成 208×208 透明底 `sg_entry_shield.png`（UUID 保留）。
- 重跑 `gen_security_v10.py` → `build_previews_v10.py`，回写 39 目录 03/04/05/06 与 40/41 预览；未改 Prefab/Scene/脚本；未提交未推送。

## 修正：实时战绩昵称遮挡 / 尺寸 / 透明度（用户反馈后）
- 昵称被头像遮挡：`带入记录.prefab` 头像 head/img 44→56、x=-291；ring 50→62、x=-291；name x=-232→-194、宽 130→118（左缘 -253，位于头像右缘 -263 外 10px）；6 字长昵称 SHRINK 后仍完整显示。
- 弹窗尺寸：`实时战绩` 根节点 scale 0.84（约 600×1210，占屏约 80% 宽×74% 高，居中大半屏）；底板 `bg` 节点 `_opacity` 150 让牌桌穿透可见；同步 `drh8.fire`（sync_security_record.py）。
- 已同步更新 `patch_record_v10.py`、`build_previews_v10.py`（root scale + 节点透明度模拟）、`render_previews_v10.py`（读取节点 `_opacity`）；预览 40/02、03 已重出并核对 1624/1334 及 6 字长昵称。未提交未推送。

## 修正：实时战绩底部对齐 / 分隔行文字压图标（用户反馈后）
- 围观 + 搓牌整组下移靠底：围观底板 bottom 298→238（pos y -427→-487）、围观列表 303→243（-466.5→-524）；搓牌字 218→158、搓牌线 223→163、搓牌开关 210→150；战绩列表 bottom 520→460（高度 807→867），列表在中间自适应拉伸；已同步 panelGameView.prefab / drh8.fire / patch_record_v10.py。
- 分隔/收尾提示行文字与图标重叠根因：原 `record_divide_line_v10.png` 在中心 ±36/±50 画了菱形且带红色中线，正压在居中文字上。重写 `gen_record_v10.py::build_divider()`：中心 ±92 内留空，菱形移到 ±104/±118，渐隐金线从 ±128 到 ±322，去掉中心红线；重出 `assets/V10/19-实时战绩/record_divide_line_v10.png`（1340×96，UUID 不变），预览改用真实切图合成；40/02、03 预览已重出。未提交未推送。
