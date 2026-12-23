# 2026-12-23 成员角色牌 V41

- 目录/分支：`/Volumes/SSD/qing`（当前工作区，未提交）
- 目标：按已确认的 V40 效果图，把「我的成员」列表改为：彩色角色胶囊牌放在头像正下方、去掉头像下方旧的纯文字角色；在线/游戏中状态牌移到玩家 ID 下方原角色牌位置；所有成员行统一行高，避免角色/状态重叠。
- 用户约束：本轮只更新代码和资源，不执行 Creator 编译、热更生成或上传；未要求提交 Git。

## 改动文件

- 新增 `assets/V10/80-成员角色牌V41/` 及目录 `.meta`：6 张 2x 角色胶囊底图（220/152/188×84，含外发光留边）及各自 `.meta`：
  - `role_pill_bigboss.png`（大盟主，node_w=110，label_w=68，文字 RGB 255,230,160）
  - `role_pill_leader.png`（盟主，76，34，255,168,200）
  - `role_pill_owner.png`（群主，76，34，255,190,136）
  - `role_pill_admin.png`（管理员，94，52，222,198,255）
  - `role_pill_partner.png`（合伙人，94，52，158,243,250）
  - `role_pill_player.png`（玩家/成员，76，34，230,235,242）
- `assets/resources/UI/panelMain.prefab`：
  - 成员行模板（节点 3813 `行模板`）追加 6 个隐藏引用节点 `身份底_大盟主/盟主/群主/管理员/合伙人/玩家`（active=false，SpriteFrame 指向新切图）。
  - `身份`（3827）默认 active=false；`身份牌底`（3944，76×42 @ -295,-24）与 `身份牌`（3947，34×24 @ -291,-24）移到头像正下方。
  - `状态底`（3872，54×24 @ -213,-4）、`状态`（3875，30×20 @ -205,-4）、`状态图标`（4895，14×14 @ -229,-4）移到 ID 下方，胶囊左边缘与 ID 左对齐（-240）。
- `assets/scripts/UI/ClubManagementView.ts`：
  - 新增 `roleBadgeInfo(role)` 映射 6 种角色尺寸与文字色。
  - `fillMemberRow` V10 行统一使用固定纵向布局（姓名 46 / ID 20 / 团队 -34 / 积分 -58 / 右侧列 44,12,-20）；隐藏旧 `身份` 文字。
  - 所有 V10 行都显示彩色角色牌并复用 `statusRefFrame` 取 `身份底_<角色>` 切图；标签居中、字号 17、SHRINK、粗体，颜色按角色。
  - 状态牌在 V10 行改为 `sx=-240+statusW/2, sy=-4`，保持原宽度 54/66 与图标偏移公式。
  - `render(items)` 成员行高统一 168（原特殊行 168 / 普通行 156）；下级成员行（无 `身份牌底`）保持旧逻辑。
- 预览与生成脚本（未跟踪，不属游戏运行时）：
  - `design-previews/效果图V10-new/83-成员角色配色V39/`、`84-成员角色配色V40/` 及 `_source/83`、`_source/84`；
  - `design-previews/效果图V10-new/_source/85-成员角色配色V41/gen_role_badges_v41.py`；
  - 资源映射 `/tmp/roles/role_badge_assets.json`（临时）。

## 验证结果

- `ClubManagementView.ts` 使用 TypeScript 5.4.5 `transpileModule` 检查：0 diagnostics。
- `panelMain.prefab` JSON 可解析；对象 4952；所有 `__id__` 引用在范围内；行模板 55 个直接子节点无重名；6 个 `身份底_*` 节点 active=false 且 SpriteFrame UUID 均能在 `assets/V10/80-成员角色牌V41/*.meta` 的 subMetas 中解析。
- 已核对行模板关键节点坐标/尺寸（见上）；未做运行时渲染验证。

## 未完成 / 待验证

- 待用户用 Creator 导入 Prefab 与 6 张新切图后，在实机/真机「我的成员」确认：
  - 6 种角色胶囊切图无切花、字号与文字颜色正确，头像下旧身份文字已消失；
  - 在线/游戏中状态胶囊与 ID 左对齐且不压住团队人数/积分；
  - 普通成员与特殊角色行高一致，列表滚动/末行不裁切。
- 未执行 Creator 编译、热更生成、上传；未提交 Git。
- `docs/memory/CURRENT.md` 已超体积预算，本轮仅加简短条目并保留详细交接在本文件。