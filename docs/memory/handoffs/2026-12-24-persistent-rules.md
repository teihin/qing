# 2026-12-24 持续规则 / 我的界面秩序规则

## 目标
- 「我的」常用功能列表新增「秩序规则」入口，点击后以 Cocos RichText 展示持续规则。
- 文本由 XuanManager 后台「持续规则」模块配置；后台按客户端实际宽度/字体/字号/行高做 1:1 预览。
- 文本可能很长且含特殊字符：后台保存前清洗标签、限制长度并 gzip 压缩入库，客户端分段渲染。

## 改动文件
### 后台（XuanManager）
- `server/migrations/091_persistent_rules.sql`：新增 `mgr_persistent_rules`（`content_gzip LONGBLOB`、`content_sha256`、`version`、字符/字节/压缩字节统计）；新菜单 `configuration.persistent_rules`（父模块 30）及 view/update 权限并授权角色 1。
- `server/internal/api/persistent_rules.go`：`GET /api/game/persistent-rules` 公开只读；`GET/PUT /api/configuration/persistent-rules` 后台读写；保存前 `sanitizePersistentRulesContent` 清洗标签（仅允许 b/i/u/color/size/outline/br，其他标签与尖括号转义，移除控制字符/方向控制字符，自动补闭合，100000 字符 / 512KB 上限），gzip BestCompression 入库，记录 SHA-256、版本号与审计（审计不记正文）。
- `server/internal/api/persistent_rules_test.go`：清洗、转义、标签配平、gzip 往返测试。
- `server/internal/api/server.go`：注册上述路由。
- `web/src/pages/PersistentRulesPage.tsx`：后台编辑页（标题、富文本工具栏、标签编辑区、1:1 等比预览、字符/压缩统计）。
- `web/src/persistentRules.ts`：后台预览用 Cocos RichText → 安全 HTML 转换、可见字符统计。
- `web/src/types.ts`、`web/src/App.tsx`、`web/src/components/Layout.tsx`、`web/src/styles.css`：类型、路由 `/configuration/persistent-rules`、菜单图标「规」、页面样式。
- `web/public/fonts/PingFF.ttf`：复制客户端字体，后台预览 1:1 折行；`dist/fonts/PingFF.ttf` 已随本地构建生成（dist 不提交）。

### 客户端（qing）
- `assets/V10/84-持续规则/rules_popup_bg.png(.meta)`：复用公告弹窗底板，擦除「公告」标题（保留分隔线/角标），标题改动态 Label。
- `assets/V10/04-我的/my_fn_13.png(.meta)`：新增秩序规则圆形图标 248×248。
- `assets/resources/UI/panelMain.prefab`：`Main/我的/滚动区/view/content/操作` 末尾新增「秩序规则」按钮（复刻逃跑惩罚统计结构，4 列 Grid 自动排版；Widget 无需另加，沿用操作网格）。
- `assets/scripts/UI/panelMain.ts`：`onButtonClick` 新增「秩序规则」→ `showPanel("panelPersistentRules", ShowPanelMode.Top)`。
- `assets/resources/UI/panelPersistentRules.prefab(.meta)`：632×860 弹窗（复用公告底板、592×606 ScrollView、右上关闭、动态标题、加载/空态 Label、根节点 Widget 全屏 + BlockInputEvents）。
- `assets/scripts/UI/panelPersistentRules.ts(.meta)`：拉取公开接口，按 `<br/>`/超长边界分段（1200 软断行、4000 硬上限，分段自动闭合/重开标签），每段一个 RichText（PingFF、字号 24、行高 38、宽 568），背景 592 宽文字区滚动；加载失败回退内存缓存。
- `design-previews/持续规则/持续规则弹窗-落地预览.png`：PIL 预览（客户 Popup 底板 + 示例文本）。

## 校验结果
- Go：`go test ./internal/api -run 'TestSanitizePersistentRules|TestPersistentRulesGzip'` 通过；`go build ./...` 通过。
- 后台前端：`tsc -b` 通过；`vite build` 通过；`dist/fonts/PingFF.ttf` 存在。
- Prefab JSON 引用静态校验：新弹窗 0 错误；`panelMain.prefab` 新增节点引用待统一校验。
- 后台已部署正式服（2026-12-24 17:39）；未执行 Creator 导入/编译、真机/网页实际交互，待验证。

## 注意 / 下一步
- 部署后台时 `091_persistent_rules.sql` 会由服务启动自动应用（按现有 migrations.Apply）。
- 客户端脚本未通过 Creator 编译验证；需 Creator 导入新 Prefab/图标/底板与脚本后检查 `panelPersistentRules` 的 `rulesFont` 是否正确绑定（meta uuid `a397e93f-1dae-4f19-b836-59b0b843ee82`）。
- 后台预览按 75% 等比展示 632×860，实际折行宽度为 592（文字 568 + 左右 12）。后台编辑区是标签文本 + 实时预览，不是所见即所得 contenteditable；工具栏可包裹选区。
- 本次未要求提交推送，保持未提交。
## 后台正式部署（2026-12-24 17:39 服务器本地时间）
- 正式服 `8.153.70.197`，部署根 `/www/.xuanmanager`；新建 Linux 二进制 `2a3ae80b3835f92f1cd0c415e0cb5b2254875ccd97b49356e1edbba5d761979c`（12,054,136 B），前端构建包内含 `fonts/PingFF.ttf`、新入口 `assets/index-wF0fRWwb.js` / `assets/index-N_kT-CNS.css`。
- 执行 `stop.sh` → 替换 `bin/xuanmanager` 与 `web` → `start.sh`；新进程 pid `5969`，启动 `2026-12-24 17:39:13`，日志无启动/迁移错误。
- 回滚备份：`/www/.xuanmanager/backups/xuanmanager.20261224-173840-rules-rollback`（旧二进制 sha256 `c1ca29ed...`）、`/www/.xuanmanager/backups/web.previous-rules-20261224-173840`（旧 web）。
- 迁移与库：`mgr_schema_migration` 已记录 `091_persistent_rules.sql`（17:39:13）；`mgr_persistent_rules` 表存在且当前 0 行；模块 `configuration.persistent_rules` id 69，权限 view id 5851 / update id 5852。
- 验证：`/api/health` 200；经 `:28800` `/xuanmanager/api/game/persistent-rules` 200 返回空态 `version:0, empty:true`；后台 `GET /api/configuration/persistent-rules` 未登录 401；`/xuanmanager/` 及新 JS 200，bundle 命中「持续规则」25 处与 `/configuration/persistent-rules`。
- 未验证：登录后后台页面实际保存/预览交互与客户端运行时弹窗；需在后台先录入规则并保存，再用客户端验证。

## 后台文案修正：持续规则 → 秩序规则（2026-12-24 18:18 服务器时间）
- 后台展示文案统一改为「秩序规则」：`server/internal/api/persistent_rules.go` 默认标题/错误提示、`web/src/pages/PersistentRulesPage.tsx` 页面标题与提示、`web/src/styles.css` 注释。
- 新增迁移 `092_persistent_rules_name.sql`：`mgr_module.name` 改「秩序规则」、权限改「查看秩序规则」「修改秩序规则」、`mgr_persistent_rules.title` 默认值改「秩序规则」；已随新二进制启动自动执行（18:18:21）。
- 已保存的 `mgr_persistent_rules` 单行（version 1，用户已录入正文）原 title 仍为「持续规则」，已直接更新为「秩序规则」；公开接口 `GET /api/game/persistent-rules` 现返回 title「秩序规则」。
- 部署：二进制 sha256 `4ed3fe6c0f7ca2017761aa8bd23a520f733fed2aad2933c2c05149e0fff3f376`，pid `27254` 启动于 `2026-12-24 18:18:20`；新前端入口 `assets/index-mZkBEk20.js`（bundle「秩序规则」17 处、「持续规则」0 处）。备份 `/www/.xuanmanager/backups/xuanmanager.20261224-181805-rules-name-rollback` 与 `/www/.xuanmanager/backups/web.previous-rules-name-20261224-181805`。

## 所见即所得后台编辑器 + 客户端全屏页（2026-12-24 18:32）
- 后台 `web/src/pages/PersistentRulesPage.tsx` 重写为 contenteditable 可视化富文本编辑：直接输入/回车换行/粘贴纯文本，工具栏支持加粗、斜体、下划线、字号 18-72、预设与自定义文字颜色、描边 1-4、清除格式；实时将 DOM 样式扁平序列化为 Cocos RichText 标记，右侧全屏 1:1 等比预览（750×1624 缩放 .46，文字区 622，字号 24，行高 38）。`persistentRules.ts` 新增 `serializePersistentRulesDom` 与实体还原；`styles.css` 替换编辑器与预览样式。
- 后台前端构建通过（`tsc -b`、eslint、`vite build`），已仅切换正式服 `web`：新入口 `assets/index-C3D7mgAA.js`（1,274,788 B），经 `:28800` `/xuanmanager/` 与 JS 均 200，bundle 命中「所见即所得」「请先选中要设置」「保存秩序规则」等；公开接口 200、未登录后台接口 401。备份 `/www/.xuanmanager/backups/web.previous-rules-wysiwyg-20261224-183142`。后端二进制未变（沿用 18:18 版）。
- 客户端：
  - 新增 `assets/V10/85-秩序规则/rules_page_titlebar.png`（850×200，基于 ep_titlebar 去掉旧标题字，保留返回圆钮与红光；动态 Label 显示后台标题）、`rules_page_panel.png`（1404×1404 九宫格，border 164 px，深色玻璃金边红底光）。
  - `panelPersistentRules.prefab` 重建为 750×1624 全屏页：背景复用 `ep_bg` uuid `7d51ad4d-3d9f-49fc-894d-09516f82f02e`；标题栏高 176.47 带「关闭」透明按钮（pos -310.59,1.76,96×96）与动态「标题」Label（52/72，PingFF，#F1D7A0）；「面板」Widget left/right 24 top 200 bottom 36 九宫格底；「msg」ScrollView Widget 边距 28/28/32/28，view+Mask，content 646 宽 anchor(0.5,1)，「状态」Label 居中。Prefab meta UUID 保留 `42fdd1c5-1922-46ff-b6f8-c9e7746c838a`；静态引用检查 0 错误。
  - `panelPersistentRules.ts`：`RULES_TEXT_WIDTH=622`，读取路径改为 `标题栏/标题`、`面板/msg`、`面板/状态`，默认标题/状态/缓存文案统一「秩序规则」，标题色 `#F1D7A0`；`panelMain.ts` 打开模式改 `ShowPanelMode.Cover`。TS 转译 0 语法错误。
  - `assets/V10/04-我的/my_fn_13.png` 重绘为与 my_fn_01-12 同款黑红金光泽球体+金色勾选文档图标（248×248 RGBA），复用原 meta UUID 不变；`panelMain.prefab` 按钮结构/尺寸与相邻「逃跑惩罚统计」一致，无需改 Prefab。
  - 落地预览：`design-previews/持续规则/秩序规则全屏页面-落地预览.jpg`、`秩序规则按钮图标对比.jpg`。
- 未验证：正式服后台登录后实际点击编辑/保存交互、Creator 导入/编译、真机全屏页面与滚动交互均待用户验证；本次未提交/推送。

## 秩序规则按钮按俱乐部显隐（2026-12-24 后续）
- `panelMain.ts`：`RefreshClubFinanceMenuVisibility` 的受俱乐部控制路径新增 `Main/我的/滚动区/view/content/操作/秩序规则`，复用 `hasClub = this.ResolveRoomClub() !== ""`；未加入俱乐部（`club_make/club_join/club_join2/club_manage` 均无有效 ID）时隐藏并随 Grid 重排，俱乐部关系变化 `ApplyClubMembershipChanged`、`onEnable`、切「我的」页等已有刷新入口会重算。
- 点击兜底：`ResolveRoomClub() === ""` 时刷新菜单并 return，避免热更/残留状态下无俱乐部仍打开全屏页。
- TS 转译 0 语法错误；未 Creator 编译/真机验证；未提交推送。

## 构建报错修复（2026-12-24 后续）
- Creator 2.4.13 构建报 `TypeError: Cannot read property 'sync' of null`（`canDiscardByPrefabRoot`）：重建的 `panelPersistentRules.prefab` 根节点 `_prefab` 为 `null`，而子节点均已带 `cc.PrefabInfo`。已追加根节点对应 `cc.PrefabInfo`（root=1/asset=0/sync=false/fileId 唯一）并回填根节点 `_prefab`，Prefab 共 38 条对象；脚本扫描全仓所有 `.prefab` 根节点均不再出现 `_prefab: null`，该资源所有节点均绑定有效 PrefabInfo。未运行 Creator 构建（用户自行重试）。

## 巡查密码弹窗层级修复（2026-12-24 后续）
- 现象：管理员点玩家头像→查看→巡查，密码弹窗出现但确定/取消/输入点不了，像界面卡死。
- 原因：`panelOptimizeEntry` / `panelGameOptimize` 根节点未设 `zIndex`（默认 0），而 `panelClubPlayerInfo` 为 `Tool.PanelBaseZ + 1` 且带全屏 `BlockInputEvents`，密码框被压在下面/触摸被上层拦截；打开优化页同样层级不足。
- 修复：`panelOptimizeEntry.onLoad` 设 `this.node.zIndex = Tool.PanelBaseZ(this.node) + 3`（高于玩家资料卡 +1，也高于重锁时的优化页）；`panelGameOptimize.onLoad` 设 `Tool.PanelBaseZ(this.node) + 2`（高于玩家资料卡 +1 与牌桌基准）。两文件 TS 转译 0 语法错误；未 Creator 编译/真机验证，未提交推送。

## 巡查返回后资料卡按钮失效修复（2026-12-24 后续）
- 现象：数据统计→查看→弹窗内巡查→优化界面→返回，资料卡消失且底层数据统计/所有按钮无法点击。
- 原因：`ClubManagementView.openPatrol` 打开巡查前执行 `this.active("俱乐部玩家设置弹窗", false)`，只隐藏了 `panelClubPlayerInfo` 内部面板，外层 `panelClubPlayerInfo` 仍激活且带全屏 `BlockInputEvents`，变成透明触摸拦截层。
- 修复：去掉 `openPatrol` 里的隐藏调用（保留外层资料卡原位）。巡查密码框 z=基准+3、优化页 z=基准+2 均压在资料卡（基准+1）之上；从优化页返回后资料卡及其按钮正常可点。TS 转译 0 语法错误；未 Creator 编译/真机验证，未提交推送。

## 牌桌「跟」按钮新美术 + 金色美术字数字（2026-12-24 后续）
- 新参考图为绿色玻璃球 + 金色「跟」+ 上方金色「675」；已用图像编辑移除圆球上半部数字 675 和投影，保留圆球/高光/跟字，裁成透明圆图 256×256 RGBA 覆盖 `assets/ImagesLuck/游戏内/btn_gen.png`（原 `.meta` UUID `0ee7139a-89e2-4123-a4ee-6f1acfe8915c` / spriteFrame `b7df9066-4b4e-41a6-80ca-a2364dc7018b` 不变，避免改场景/Prefab 引用）。
- 新增专用金色美术字数字：`assets/ImagesLuck/游戏内/gen_btn_digits.png`（1213×160，0-9 + . + -，Times New Roman Bold 轮廓 + 金渐变/倒角/深色投影）与 `gen_btn_digits.fnt`，meta：texture uuid `3ade15a8-ce4e-4097-90d1-b200dcd16358`、fnt uuid `53dc2ccd-d847-4c0f-a2fe-58f8f6e98a5b`；`info size=128 lineHeight=160 base=145` 与旧 pool_btn_digits 同度量，Label fontSize 30 自动等比显示。
- `panelGameView.prefab`（node 跟 id 2461，num Label 2465）与 `assets/Scenes/drh8.fire`（跟 id 2466，num 2467）中仅「跟」按钮的 num Label `_N$file` 改为新 fnt uuid；其余 3 处 num（大/敲等）仍用旧 `pool_btn_digits.fnt`。跟节点尺寸保持 103×103 不变，num 子节点 77.1×43.6 不变，新按钮上方数字区与下方「跟」不重叠。
- 预览：`design-previews/牌桌按钮跟/跟按钮-底图新旧对比.jpg`、`跟按钮-数字美术字预览.jpg`。校验：fnt 12 字符均在 1213×160 图集内，meta 尺寸/UUID/纹理相互一致；未 Creator 导入/编译/真机验证，未提交推送。

## 伙牌举报按钮新美术（2026-12-24 后续）
- 参考图为白/透明底黑红金边胶囊按钮（盾牌 ! + 金色「伙牌举报」），已保留主体连通域 alpha、清理透明区噪点，按 364×136 比例裁切并以预乘 alpha 缩放，透明边缘无白边/杂点，覆盖 `assets/V10/82-伙牌举报V43/report_tab_report.png`（尺寸不变、meta UUID `0782abf0-4579-5177-b9f1-61e9ca25a53c` 不变）；`panelGameView.prefab` 与 `drh8.fire` 引用无需改。预览 `design-previews/伙牌举报/伙牌举报按钮-新美术预览.jpg`。未 Creator 导入/编译/真机验证，未提交推送。
