# 俱乐部「我的成员」V10 换皮落地

日期：2026-12-14　分支：`codex/club-ui`

## 目标

把已确认的效果图 `design-previews/效果图V10-new/03-俱乐部/02-我的成员.png` 1:1 落到 `panelMain.prefab` 的「俱乐部成员弹窗」，内容字段与脚本契约不变，只换美术与布局。

## 目录与节点

- 项目根 `/Volumes/SSD/qing`，Cocos Creator **2.4.13**，实机画布 **750×1624**。
- 弹窗 = `assets/resources/UI/panelMain.prefab` 的 `俱乐部成员弹窗`（**#3896**）：`遮罩 3897` / `面板 3902` / `标题底 3903` / `管理关闭 3910` / `成员概况底板 3918` / `俱乐部信息 3946` / `管理申请 3950` / `列表 3969` / `行模板 3972` / `空状态 4101` / 分页 `4151 4104 4112 4116 4156` / `成员搜索输入 4124` / `管理查询成员 4135` / `管理重置成员搜索 4143` / `成员标题覆盖左 4161` / `成员标题字 4167`。
- 脚本：`assets/scripts/UI/ClubManagementView.ts`。

## 改动

1. 切图 19 张在 `assets/V10/03-俱乐部/member/`（`member_bg/topline/titleplate/back/apply/input/btn/btn2/sum/card/card_boss/avatar/state/talk/pager*/pager_ll/l/r/rr`），各带手写 `.png.meta`。
2. prefab：面板整屏 `member_bg`；`标题底` 换只含底部红金线的 `member_topline`；返回钮换 `member_back` 并**打开 Sprite**（原 `_enabled=false`，否则返回按钮不可见）；标题块 `member_titleplate` 300×54（该节点原本无 Widget，已追加一个）；`成员标题字` 33px；俱乐部行 29px；搜索行 398×62 + 查询/重置 124×62 @left416/558；汇总条 `member_sum` 686×94 top278（`积分标题/红利标题` 改写为 Label 20px，数值 36px 暖金）；`列表` Widget 45（left32/right32/**top392**/bottom114.5）；行模板 `member_card` 686×166、`盟主底色 member_card_boss`；卡内三列 grid 与效果图 CSS 完全对齐（列宽 174/198/186，行高 32 + gap6，头像 84 含金环）；分页四钮 68×68 `bottom28`、`页码` 26px。
3. 脚本 5 处：行 pitch `+16→+12`；`applySummaryLayout` 常量 `288/288.5→288/288` 并让汇总显示时整体 +104（显示态 = 392）；`空状态` y `-110/-58`；`盟主底色` 兼容「大盟主」；状态文字配色（在线 `#8FD8A8`、其他 `#E4AE9F`）。

## 验证

- 静态渲染（`/tmp/render_member.py` + `/tmp/render_card.py`，带 Widget 求解器）与效果图并排逐项核对：顶栏、返回钮、标题块、俱乐部行、入会申请、搜索行、汇总条、6 张卡、分页位置与尺寸一致；卡高 166、pitch 178、列表起点 392 与设计稿 CSS 相同。
- prefab 引用完整性：329 个 `cc.Sprite` 的 spriteFrame uuid 在 `library` 全部存在；463 个 `cc.Label` 结构完整。
- 编辑器导入：素材 19/19 已建 spriteFrame；`library/imports/d0/d0921080-*.json` 重建后含本轮改动（返回钮 `_enabled=true`、列表 top 392、头像 84、俱乐部行 29px）。

## 未完成 / 未验证

- 运行态未验证：头像圆环与真实头像叠加、长昵称 SHRINK、汇总条长数字（如 `12,409,558`）在 306 宽内是否溢出、`列表` 与分页是否压叠，均只看过静态渲染。
- 默认分页只支持 6 张卡可见，更多成员需滚动；滚动容器高度为 1624−392−114.5=1117.5。
- `管理申请` 红点 `3954` 关闭、`统计 3961` 隐藏未与需求确认。
- 编辑器资源热更新在 `/Volumes/SSD` 上不触发 watch，改完 prefab 需要重启编辑器（或删 `library/uuid-to-mtime.json` 对应 uuid + `library/imports/<前2位>/<uuid>.json` 后重启）。

## 复现

- 改 prefab：`/tmp/mock/member/build_member.py`（从 `/tmp/panelMain_before_member.prefab` 恢复后幂等重跑）。
- 改切图：`/tmp/mock/member/cut.py`（隐藏 CSS + Chrome 1x 截图，Lanczos 放大 2 倍）。
- 静态核对：`python3 /tmp/render_member.py assets/resources/UI/panelMain.prefab out.png 3896`、`python3 /tmp/render_card.py <prefab> card.png 3972`。