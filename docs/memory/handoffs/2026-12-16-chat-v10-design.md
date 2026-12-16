# 2026-12-16 对话聊天设计（素版）

- 目标：按 `panelMessageChat` 现有内容（返回/标题「森浓有荒 · 玩家」/删除圆钮/「没有更多消息」/语音+输入框「输入消息...」+发送/拍照上传、发送图片、赠送积分、上下分、清除聊天）出 750×1624 效果图，尚未实施到 prefab。
- 版本：初版黑红金 Art Deco 徽章背景被用户否掉（「太花哨，参考登录素风格」），已改为登录素版同款：深灰蓝底 #0B0F18→#080A11→#05060A + 极淡巨字 NG/POKER 水印 + 暗角噪点 + 扁平深灰控件（#1E232C→#101319、边框 #2A2E36）+ 金色主按钮（#F7D486→#ECB857→#D79A33，深棕字）+ 白字标题 #F2F3F5。
- 产出：`design-previews/效果图V10-new/06-消息/02-对话聊天.png`；源脚本 `_source/06-消息/build_chat.py`（纯 PIL 矢量绘制，无外部背景图）。
- 版式：顶栏圆钮 r42 中心 (62,88)/(688,88)；提示 y180；底部面板 y1372：第一行 语音 84×84 @28 / 输入框 448×80 @124 / 金色「发送」138×84 @584；第二行 5 个 90×90 圆角 18 按钮中心 x=83+146*i，y1482，标签 y1598。
## 实施（用户确认「按这个效果 1:1 实现到游戏中」后）

- 切图：`assets/V10/06-消息/chat/` 共 14 张（`chat_bg` 750×1624、`chat_panel` 750×252、`chat_card` 120×120 九宫格 border 26、`chat_bubble_right` 192×128 九宫格 border 28、`chat_btn_send` 138×84、`chat_nav_back/delete` 84×84、`chat_btn_voice` 84×84、`chat_btn_photo/image/gift/updown/clear` 90×90、`chat_line` 90×4 渐变线）+ `.meta` 和 `chat.meta`；生成脚本 `_source/06-消息/gen_chat_assets.py`（注意 `chat_line` 是后补单独生成的，未写入该脚本；uuid 映射见 `_source/06-消息/chat_ids.json`）。
- Prefab：`assets/resources/UI/panelMessageChat.prefab`（225 对象）按素版布局改写，节点名/原有交互节点保持不变；新增根节点「底部面板」（插在根 children 索引 2，sprite chat_panel，Widget flags44 bottom0，750×252）、提示文字子节点「线-左/线-右」（x=±130，默认 inactive）、发送文字 LabelOutline 伪加粗（深棕 width1）、标题 LabelOutline 改白 width1。9-slice：输入框/新消息按钮/左右气泡/系统消息/录音浮层/预览关闭均为 `chat_card` 或 `chat_bubble_right` type1；圆形头像/图片/大图预览未动。
- 脚本 `assets/scripts/UI/panelMessageChat.ts`：`LinkColor()` 改金色 (235,197,127)；`SetupOfficialMode` 输入框 left 16→28；`LayoutBottomEntries` 尺寸 90、间距 56（x=-292+146*i）；`SetTopTip` 仅在「没有更多消息」时显示/隐藏「线-左/线-右」。其余逻辑只依赖原节点名，未改名。
- 验证：静态渲染 `/tmp/chat/render.png` 与效果图 mean abs ≈1.70，顶栏/提示线/底栏/5 按钮逐块比对一致；750×1334 短屏底栏无压叠；prefab 引用校验通过（唯「游戏内遮罩」旧 sprite `a23235d1…` 为既有缺失资产，非本次改动）。
- 气泡：用户未单独确认，按素版统一为左/系统 `chat_card` 扁平深灰，右气泡红色渐变 `chat_bubble_right`，文字白 #F2F3F5。
- 未验证/未做：未进 Creator 引擎导入查看、未构建、未真机/线上验证；未提交（用户未要求）。
