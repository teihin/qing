# 牌桌按钮 V25：强制秀牌 / 看剩余牌 / 一键邀请（2026-12-21）

- 需求：强制秀牌、看剩余牌按图1各自切出替换；一键邀请按图2换新，同时保留原有 Spine 旋转光环/呼吸缩放动画。
- 新增资源：`assets/V10/68-牌桌按钮V25/` → `btn_force_show_v25.png`（224×224，sprite `c95e455d-3d52-478e-b67b-194017ce1ac2`）、`btn_look_remaining_v25.png`（224×224，sprite `7c94c450-02e8-4543-a836-515a19adb3a0`）、`btn_invite_v25.png`（512×512，sprite `89bdf103-8ab2-43f3-afb9-b73b123ce43c`），均由 transparent 源图按圆裁切、等比缩放，无白边残底。
- Prefab/场景：`panelGameView.prefab` 与 `drh8.fire` 的 `cmd6/强制秀牌`、`cmd6/看剩余牌` 节点尺寸改为 108×108，Sprite 改为 CUSTOM + 新图 UUID，位置与价签 label 保留；`UserInfo/player0/一键邀请` 根 Sprite 换为 `btn_invite_v25.png` 并禁用（避免旧蓝色光环叠在新图上），保留 `邀请动画` Spine、节点尺寸 120×114、Button 与点击逻辑。
- Spine 贴图：原地更新 `assets/动画/邀请/yaoqing.png`（保持 450×265 与 meta UUID），`di` 分区替换为图2圆形按钮（167×167），`font` 分区清空（新图已含「一键邀请」与 NG POKER 字）；`q` 暖金旋转光环、`di2` additive 呼吸脉冲、`yaoqing.json/atlas` 动画关键帧全部原样。
- 脚本：`assets/scripts/UI/panelGameView.ts` 仅改 `BindRoomInviteUI` 缺 Spine 回退分支：不再启用旧 `文字/呼吸光/旋转光环`，避免新整图上重影。
- 预览与源：`design-previews/效果图V10-new/68-牌桌按钮V25/`、`_source/68-牌桌按钮V25/`（源图、切图脚本、预览脚本、manifest、原 atlas 备份）。
- 验证：atlas 差异仅限 di/font 两区、q 区像素完全一致；Prefab/场景 JSON 与引用检查 0 异常（仅历史内置 4 个 missing uuid）；PIL 合成预览核对；待 Creator 2.4.13 重新导入贴图、TS 编译与真机核验。未提交。
