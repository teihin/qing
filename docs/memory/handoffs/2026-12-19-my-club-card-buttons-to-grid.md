# 2026-12-19 「我的」当前俱乐部按钮迁入常用功能网格

- 分支：`codex/club-ui`；仅未提交改动。
- 目标：按用户确认的 `design-previews/效果图V10-new/04-我的/07-我的-俱乐部按钮迁入常用功能-效果图.png`、`08-我的-常用功能全览.png` 实施 1:1。

## 改动文件

- `assets/resources/UI/panelMain.prefab`
  - 「当前俱乐部」卡片改为纯信息卡：高 215，底图换 `my_club_card_compact.png`（`57823b79-2ce7-4459-8e57-bf3ee3c43ad0`），文案/徽记/额度/钻石池/比例/联盟行按效果图坐标重排；保留原酒红身份牌与关闭的邀请码图标，不启用效果图旧稿的金底王冠和复制图标。
  - 8 个可见俱乐部功能按钮 + 恒隐藏的「管理退出」从卡片迁入常用功能 Grid（`Main/我的/滚动区/view/content/操作`）队首，保留原节点名、`cc.Button` 与点击分派；按钮根改为 160×205 透明点击区，保留隐藏的旧「图标」子节点，新增 124×124「圆形」子节点加载 `assets/V10/04-我的/club_fn_*.png`。
  - 原卡片内「操作」「联盟操作」容器清空并关闭；Grid 顺序：管理成员、管理收益、入盟申请、盟友管理、联盟红利、创建联盟、加入联盟、管理解散、管理退出（隐藏），后接原 12 项顺序不变。
  - 滚动区 Widget `_top=311`、`_bottom=205`；页脚改底部对齐 `_bottom=180`，保证 1334/1624 两档第 5 行可滚到底部导航上方。
- `assets/V10/04-我的/`：`club_fn_member/earnings/apply/allies/bonus/create/join/dissolve.png` 与 `my_club_card_compact.png` 及各自 `.meta`。
- `assets/scripts/UI/ClubManagementView.ts`
  - 显隐落点改到 Grid；保留原身份判定与红点逻辑；移除 `syncOperationLayout` 与联盟按钮重排；`syncProfileScroll` 卡片高度 326→215；`unionIconFrame()` 改读 `操作/入盟申请/图标`。
- 效果图与源脚本：`design-previews/效果图V10-new/04-我的/`、`_source/04-我的/`。

## 验证

- 已做静态校验：Prefab JSON 解析、父子节点引用、新 sprite uuid 与 `.meta` 对应关系。未在 Creator 中导入/运行验证，待用户实机核对 1334/1624 两档与各身份按钮显隐。