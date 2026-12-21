# 2026-12-21 逃跑惩罚统计 / 额度授权记录 / 联盟红利与输入弹窗 V22 1:1 换皮

## 目标
- 按用户 3 张 850 宽整屏 + 2 张 1199×1312 弹窗效果图，1:1 实现「逃跑惩罚统计」「额度授权记录」「联盟红利」三个界面和「增加联盟额度」「调整盟主比例」两个输入弹窗；不拿整张效果图当底图，动态区域擦净后由 Label 叠加，保持美术字与边缘干净。

## 改动文件
- 新增 `assets/V10/64-逃跑惩罚与联盟红利V22/` 共 27 张 PNG + 同名 `.meta` 与目录 `.meta`：三屏拆条 `ep_*`（titlebar/summary/header/pager/bg）、`qg_*`（titlebar/banner/section/header/pager/bg）、`hl_*`（header/card_today/card_yesterday/card_total/strip/panel/empty/pager/bg）；弹窗透明框 `dlg_panel_base/quota/percent`（烘焙牌匾美术字，仅擦输入示例）；行底 `ep_row/qg_row_new/hl_row` 与 `row_sep`。源图/切图脚本/UUID 表归档在 `design-previews/效果图V10-new/_source/64-逃跑惩罚与联盟红利V22/`。
- 重建 `assets/resources/UI/panelEscapePenalty.prefab`：整屏背景/标题栏/汇总卡/表头/列表/分页（Widget 适配 1334/1624），保留根脚本组件；动态 Label `联盟名/应扣值/到账值/笔数值/人数值/页码`；分页透明命中区已按切图坐标与美术按钮/金色页码框对齐（x -286.76/-166.32/165.44/285.88，y 27.8；页码 fs44 y22）；汇总卡 `联盟分隔` Sprite 禁用（分隔线已烘焙在汇总卡切图）。
- 重建 `assets/resources/Prefabs/逃跑惩罚记录对象.prefab`：行底 `ep_row`，字段 `time/name/money/club/room/待结转` 与 `V8列分隔`。
- 重建 `assets/resources/UI/panelQuotaGrantRecord.prefab`：背景/标题栏/天平横幅/分节标题/表头/列表/分页，分页命中区同逃跑页坐标；重建 `assets/resources/Prefabs/额度授权记录对象.prefab`（`time/type/typelabel/count/now`、3 列分隔与 4 个空图标节点）。
- 重建 `assets/resources/UI/panelUnionHongli.prefab`：`统计` 三张卡（数字 fs46 左对齐 x -5.59/-4.71/-3.86, y -24.8）、`未领取底`/`未领取红利`（数字容器 x -159.7,y346.6,宽180,fs46 左对齐）、`列表面板`/`列表/视口/内容/记录行` 模板（`玩家/类型/金额/时间`）、`提示` + `空态图`；分页命中区对齐切图（x ±200.74/±120.88，y47.2；页码 fs34 y43）；原 `提取红利面板` 子树导入保留。
- 修改 `assets/resources/UI/panelMain.prefab` 的 `玩家设置输入弹窗`（根 4775）：面板尺寸 700.584×562.969，底图 `dlg_panel_base`，新增变体 `面板_额度`/`面板_比例`；标题 Label fs36 金色（通用框用），输入框标签/占位 x -205.8 fs38/34，关闭/取消/确认透明命中区对齐（关闭 (239.2,137.6)，取消 (-134.8,-138.5)，确认 (132.9,-138.5)）。
- 修改 `assets/scripts/UI/panelMyHongli.ts`：`setHint` 联盟空态显示 `空态图` 并清空提示 Label（直接写 Label 避免 `setLabel` 把空串变成 `—`），其余提示走文本。
- 修改 `assets/scripts/UI/ClubManagementView.ts`：新增 `applyInputFrame(panel,title)`，「增加联盟额度」「调整盟主比例」切对应烘焙标题整框并隐藏标题 Label，其他标题恢复通用框与标题。

## 验证
- 静态：6 个 Prefab JSON 解析通过，`__id__`/父子关系/资源 UUID 引用均有效（仅默认材质内置 UUID 不在 assets）；无 Creator 不认的 `_node` 字段；`panelMain.prefab` 保持 2 空格缩进。
- 预览：`design-previews/效果图V10-new/64-逃跑惩罚与联盟红利V22/` 含 3 张左参考右预览对比、2 个弹窗变体 + 通用框、空态/加载态预览（PIL 渲染器按 Prefab 坐标还原，分页命中区/页码/联盟名/卡片与未领取数字位置均已按效果图像素核对）。
- 待验证：Cocos Creator 2.4.13 导入刷新（首次会为新切图生成/读取 `.meta`）、运行时 EditBox 显示/隐藏占位与输入值、列表行实际数据填充、`提取红利面板` 旧弹窗新风格未换（效果图未提供）、真机 750×1624/1334 实点。

## 未完成 / 说明
- 列表行底图因效果图列表为空，为按同风格新绘黑玻璃金边样式，待用户验收。
- 未提交（用户本轮未要求提交/推送）。

## 2026-12-21 盟友管理修复（同轮追加）
- 问题：盟友行按钮显示入盟申请模板的烘焙美术字「拒绝 / 同意」，且原 `pitch=236`、首行 `y=-100`、行高 220 使首行顶部高出 `列表/view` 顶边 10px，压住列表背景框上沿。
- 改动：
  - 新增 `assets/V10/03-俱乐部/hongli/art/a_减少额度_25.png`、`a_增加额度_25.png`（354×124，3x 透明字，PingFF 72 加粗描边金色渐变，与 `a_调整比例_25.png` 同尺寸）及 `.meta`。
  - `assets/resources/UI/panelMain.prefab` 的 `行模板/管理拒绝`(4109)、`管理同意`(4119) 下各追加默认 inactive 的 `美术字_减少额度`(4889)、`美术字_增加额度`(4892) 118×41 Sprite（对象总数 4895）。
  - `ClubManagementView.ts`：`renderUnionMembers` 改 `pitch=232`、`topPad=12`，`content.height=max(view.height, items*pitch+topPad)`，行 `y=-(topPad+110)-index*pitch`；`fillUnionMemberRow` 对两颗按钮隐藏原「美术字」、显示对应额度美术字并写 Label；入盟申请行仍用模板默认「拒绝/同意」不受影响。
- 验证：Prefab JSON/`__id__`/父子/新美术字 UUID 引用检查通过（仅历史内置/旧引用缺失项，不在本次改动）；PIL 预览 `design-previews/效果图V10-new/65-盟友管理修复/盟友管理-修复预览.png` 可见 5 行完整落在 `club_list_bg_v15` 列表框内、行间无重叠、按钮显示「减少额度 / 增加额度 / 调整比例」。待 Creator 导入刷新与真机确认；未提交。
