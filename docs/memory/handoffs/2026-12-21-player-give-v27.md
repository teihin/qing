# 2026-12-21 玩家信息赠送金币 V27

## 目标与范围
- 把「游戏内玩家信息弹窗 → 赠送」打开的 `panelGivePad` 按最新效果图（851×1849）1:1 换皮。
- 本轮参考图与 V17「赠送金币」参考图 MD5 相同（`3e0a5973debeead82275255984f7b541`），复用既有 V17 赠送切图与布局；不改 `panelUserInfo.ts`、`panelMain.ts` 路由和赠送协议。

## 基线
- 分支 `codex/club-ui`，基线提交 `42f0f50f`（工作区开始前干净）。
- `panelGivePad.prefab` 原为 V10 700×805 弹窗（旧标题/头像框/输入框/按钮/饰线），`panelGivePad.ts` 依赖 `bk/输入金额`、`bk/金额`、`bk/密码`、`bk/name`、`bk/id`、`bk/头像/mask/img`、`bk/确定赠送`、`bk/关闭`。

## 改动与来源
- `assets/resources/UI/panelGivePad.prefab`：由 `_source/70-玩家赠送V27/patch_givepad_v27.py` 从 `panelGivePad.v10base.prefab` 重建（可重跑）：底板 750×866、遮罩 150、V17 底板/标题/关闭/按钮/九宫格输入框/饰线；新增标题烘字子节点 `标题图`、`ID标题`、两行金色竖条、密码 `眼睛`；昵称/ID/金额标签/密码标签/确定按钮文字按 V17 字号、颜色、描边和位置排布；旧 `txt`、「V8顶部饰线」、「V8交易密码锁」、「V8头像框」隐藏，旧 `img`/`img copy` 背景停用并复用为金额/密码标题行。
- 头像：`bk/头像` 180×180 使用 V17 剪影光环底图；`bk/头像/mask/img` 保留动态头像加载路径，默认换新增 `assets/V10/70-玩家赠送V27/ud_avatar_inner_v27.png`（144×144 圆形内层剪影，由 V17 头像中心裁切并圆形抗锯齿遮罩），玩家真实头像回包后仍正常替换。
- 新增目录：`assets/V10/70-玩家赠送V27/ud_avatar_inner_v27.png(.meta)`；预览 `design-previews/效果图V10-new/70-玩家赠送V27/{preview_givepad_1624.png,01-对比-玩家赠送-左参考右预览.png,02-预览放大-2x.png}`；脚本 `_source/70-玩家赠送V27/{patch_givepad_v27.py,preview_givepad_v27.py,panelGivePad.v10base.prefab,ref_give_player.jpg}`。
- 文档：`docs/memory/CURRENT.md` 新增 V27 条目，并把 7 条已部署后台房间维护/玩家上下分条目归档至 `docs/memory/archive/2026-12-21/CURRENT-2026-12-21-backend.md` 以满足 CURRENT 字节上限；`design-previews/效果图V10-new/README.md` 追加 70 条目。

## 验证
- 静态校验：Prefab JSON 可解析、138 对象、`__id__` 引用全部有效、节点父子与组件归属一致、无节点同时启用多渲染组件、8 条脚本依赖路径存在、有效 Label 均使用 PingFF 自定义字体。
- PIL 预览与参考图并排对照完成；运行时依赖 Cocos 遮罩与描边，PIL 仅近似。
- 未做：Cocos Creator 导入/TS 编译、真机打开弹窗、真实赠送协议回包与交易密码流程验证。

## 下一步
- 在 Creator 2.4.13 导入 `assets/V10/70-玩家赠送V27/` 与 `panelGivePad.prefab`，实机从玩家信息弹窗点击「赠送」检查 1334/1624 两档显示、真实玩家头像/昵称/ID 加载及赠送成功/失败提示。
