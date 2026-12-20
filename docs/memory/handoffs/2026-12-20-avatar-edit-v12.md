# 2026-12-20 更换头像界面 V12 1:1 + 王者荣耀头像替换

- 目录/分支：`/Volumes/SSD/qing`，`codex/club-ui`（未提交）。
- 目标：按 `design-previews/效果图V10-new/03-头像V12/更换头像界面效果图.png` 1:1 实现「更换头像」页（黑红霓虹 + 暗金风格），并将 `头像01~20` 换成王者荣耀英雄风格圆形头像。
- 改动文件：
  - 新增 `assets/resources/UI/avatar_edit/`：`ae_bg.png`（基于原酒吧背景压暗成黑红夜色，不使用效果图整图）、`ae_topbar.png`（750×102，按原图内容框 `(17,45,1017,2231)` 去灰框裁切）、`ae_avatar_ring.png`（200×200，中心透空 164）、`ae_name_box.png`（586×96）、`ae_batch_btn.png`（190×56）、`ae_panel.png`（647×758，内部动态槽位区已清空）、`ae_confirm_btn.png`（320×76，含烘焙锁+“确认修改”）、`ae_slot_ring.png`、`ae_slot_ring_sel.png`、`ae_clear_x.png` 及 `.meta`。
  - `assets/resources/UI/panelMain.prefab`（`修改个人信息2` 子树 2699）：背景换 `ae_bg`；顶部栏 2700 改 750×102 Widget top0，返回热区 2701 100×84@(-331,4)；当前头像 2719 200×200 top120（中心 375,220），mask/img 164；输入框 2752 586×96 top332/hc32.861，EditBox 2756 520×72 top344/hc32.861，清除 X 2771 60×60@x192.667、图标 2772 44×44；换一批 2739 190×56 top453；选择面板 2748 647×758 top528/hc-0.5；费用提示 2780 top1156 文本中心 y1176；确认按钮 2785 320×76 top1188/hc-3。旧蓝色描边改深红黑。
  - `assets/scripts/UI/panelMain.ts`：`EnsureLocalAvatarSelector` 槽位 5 列×4 行，列距 121.5、行距 112.7、首行 y=169（屏幕中心 y600/713/825/938），列中心 x132/253.5/375/496.5/618；`PositionLocalAvatarSelector` 列表中心距顶 769。
  - `assets/resources/avatars/头像01.png`~`头像20.png`：替换为 20 张王者荣耀英雄风格 256×256 RGBA 圆形透明底+金边头像（保留原 `.meta`/UUID）；映射 01 李白、02 貂蝉、03 铠、04 瑶、05 孙悟空、06 诸葛亮、07 韩信、08 赵云、09 吕布、10 澜、11 后羿、12 宫本武藏、13 王昭君、14 大乔、15 孙尚香、16 杨玉环、17 上官婉儿、18 西施、19 小乔、20 甄姬。
  - 生成/回写脚本：`design-previews/效果图V10-new/_source/03-头像V12/gen_avatar_edit_v12.py`、`patch_avatar_edit_v12.py`；实现预览 `design-previews/效果图V10-new/03-头像V12/更换头像界面实现预览-1624.png`。
- 验证：静态检查（prefab/资源 UUID 一致、尺寸/Widget 对齐、内容框坐标与去灰框标准坐标核对）、Pillow 1:1 合成预览对照通过；**待 Creator 导入/编译与真机 1334/1624 验收**。注意重跑 gen 脚本会刷新 `.meta` UUID，需同步重跑 patch 脚本；`ae_confirm_btn.png` 已烘焙文字，按钮节点无子 Label 属正常。
- 未提交项：上述全部改动（含此前未提交的 20 张头像替换），未提交/未推送。
