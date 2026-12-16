# 2026-12-16 游戏设置三界面 V10 换皮落地

- 仓库 `/Volumes/SSD/qing`，分支 `codex/club-ui`，Cocos Creator 2.4.13。
- 效果图：`design-previews/效果图V10-new/11-游戏设置/01-游戏规则.png`、`02-创建游戏规则.png`、`03-奖池设置.png`（750×1624，用户已确认）。
- 目标：`assets/resources/UI/panelGameSettings.prefab` 与 `assets/scripts/UI/panelGameSettings.ts`，覆盖规则列表、创建规则弹窗、奖池设置、删除规则/奖池比例数量输入同族弹窗。

## 改动文件（均未提交）

- `assets/resources/UI/panelGameSettings.prefab`：全量换 V10 黑红玻璃金切图并调整布局。顶栏 750×92；页签 top 102；卡片/规则卡片 top 180 bottom 40；规则滚动 top 171 bottom 117；创建按钮 bottom 20 h 92；奖池开关行左右缩进 24；创建弹窗 702×1080，底组 baseline 上移 40（紧凑态按钮约 y=-520，脚本仍按 `CREATE_TOP/BOTTOM_NAMES` 动态收紧）；规则行 `类型` 改 Sprite `tag_nine` 居中文字；全局 `LabelOutline` 酒红化。
- `assets/V10/11-游戏设置/settings/`：18 张切图 + meta（含目录 `11-游戏设置.meta`、`settings.meta`）。
- `assets/scripts/UI/panelGameSettings.ts`：仅改配色与 `类型` Sprite 开关（未开启页签灰金、选中态深棕、房费提示暗红、`nine=false` 关闭徽章 Sprite 仅显示「常规」）。
- 生成/改写脚本：`design-previews/效果图V10-new/_source/11-游戏设置/`（`gen_settings_assets.py` / `patch_settings_prefab.py` / `preview_settings_prefab.py` / `settings_ids.json`）。注意 `gen_settings_assets.py` 重跑会更换 UUID，必须同步重跑 `patch_settings_prefab.py`。
- 原 prefab 备份：`/tmp/panelGameSettings.prefab.bak`（旧蓝色版，仅回退参考）。

## 关键契约

- 节点名/路径全部保留；`initRuleUi` 从 `页签_0` 取 `tabOnFrame`、`页签_1` 取 `tabOffFrame`、`创建规则弹窗/面板/底皮_1` 取 `chipFrame`，当前依次为 `tab_on` / `tab_off` / `chip_off`。
- 运行时 `fillRuleRow` 假设 `规则行/类型` 有 `cc.Sprite`，按 `nine` 切换 `tag_nine` 或纯文字；`tag_normal` 资产未引用。

## 验证（静态）

- `preview_settings_prefab.py` 自绘 750×1624 与 750×1334 六张预览（`/tmp/settings_v10/prefab_*_{1624,1334}.png`），三界面与定稿效果图布局、配色、控件位置基本一致；1624 规则行标签、创建弹窗紧凑布局与奖池页底部固定提示均无压叠；1334 无出屏压叠。
- prefab JSON 可解析；prefab 内引用 17 张游戏设置切图 UUID 与 meta 全部匹配（`tag_normal` 预留未引用）。
- 已核对 `panelGameSettings.ts` diff 仅颜色/两行 Sprite 开关；未做 Creator 完整编译。

## 未验证 / 下一步

- 未在 Cocos Creator 2.4.13 打开或导入验证（本机仅 CocosDashboard 在运行，Creator 实例未启动），未做运行态点击、滚动、暗抽开关、奖池比例输入弹窗实测，未构建/真机验证。
- 需 Creator 导入新切图与新 prefab，确认九宫格与运行时 `applyTabVisual` / 暗抽开关布局一致。
- 尚未提交（用户未明确要求提交）。
