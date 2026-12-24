# 安全卫士 V44 新视觉与入口 Spine 动画（未提交）

- 目录/分支：`/Volumes/SSD/qing`，`codex/club-ui`；只改代码与资源，未执行 Creator 编译、热更生成或上传。
- 目标：游戏内牌桌右下角盾牌入口改用用户提供的最新春联动画，并按两张新截图 1:1 重做「安全卫士 / 封禁名单」弹窗。
- 改动文件：
  - `assets/动画/安全卫士/{safe.skel,safe.atlas,safe.png}` 及 `.meta`；`safe.skel` 由原 `skeleton.bin` 改名以匹配 Creator 2.4.13 Spine 二进制导入器，skeleton UUID `4e83c100-6a1a-4590-86c1-e3c889a73edf`。
  - `assets/V10/83-安全卫士V44/`：`sg2_panel_bg`、`sg2_tabs_bg`、`sg2_tab0_on/off`、`sg2_tab1_on/off`、`sg2_main_static`、`sg2_list_static`、`sg2_row_bg`、`sg2_avatar`、`sg2_reason_pill` 与 `.meta`；生成脚本 `tools/build_security_guard_v44.py`，预览在 `design-previews/安全卫士动画/`。
  - `assets/resources/UI/panelGameView.prefab`、`assets/Scenes/drh8.fire`：入口 `安全卫士入口` 改为 96×96（Widget right=3 / bottom=150），子 `盾牌` 96×108、scale 0.71，`cc.Sprite` 替换为 `sp.Skeleton`（默认动画 `animation`，循环）；安全卫士面板 614×770，页签/底图/列表/行模板按新稿重排，主界面新增动态标题 `近30天标题` / `近3天标题` 与两个红色数字 Label；行模板字段改为 `头像 / 昵称 / 日期 / 状态 / 原因底 / 原因`（原 `ID`、`封禁天数` 已改名复用）；`安全卫士关闭` 设 opacity 0 保留隐藏热区。
  - `assets/scripts/UI/panelGameView.ts`：安全卫士列表读取 `日期 / 状态 / 原因`，兼容 `date/banDate/banTime/createTime/createdAt`，状态固定「冻结」，原因归一为「伙牌 / 作弊」；遮罩点击空白关闭，按钮关闭调用 `CloseSecurityGuard()`。
- 验证：静态 JSON 引用与 UUID 均可解析（仅原内置材质 UUID 不在 assets）；未在 Creator/真机实机验证。
- 未完成/风险：新设计稿无可见关闭按钮，当前为点击遮罩空白或原右上角透明热区关闭；后端无封禁日期字段，缺字段时日期留空；Spine 动画需 Creator 导入后确认播放效果。
