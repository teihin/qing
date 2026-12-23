# 2026-12-23 游戏端 BOSS 数据统计·代理整线输赢设置弹窗

- 目录/分支：`/Volumes/SSD/qing`，`codex/club-ui`；依据 `服务器文档整理/俱乐部代理整线输赢控制-客户端接口文档.md`（2026-12-23，文档标注方案评审稿/未实施）。本轮只改客户端并自测，未提交/未推送、未构建热更。

## UI（`assets/resources/UI/panelBossPlayerInfo.prefab`）

- 行模板新增 `整线设置` 按钮（active=false，Sprite `dc06eaa9` + `文字`「整线设置」，x=-119、y=-74、112×36）；原 `分组名` 收窄并移到与「添加到分组」同一左槽（x=-259、150×36，SHRINK 字体），两者运行期互斥。行底槽位：分组 [-334,-184] / 整线设置 [-175,-63] / 查看 [-54,42]，各留约 9px 间距；其它按钮保持原坐标。
- 根节点末尾新增 `整线设置弹窗`（active=false，750×1334，Widget 全屏拉伸），含克隆的黑遮罩（opacity190、BlockInputEvents、Widget）与蓝色 `面板`（660×900，Widget flags=18 居中；复用 `assets/V7/club_settings_panel_v8.png` 的 spriteFrame `dcf0aa39…`）。
- 面板内容：金色标题「整线输赢设置」、右上 `整线关闭` ×、代理名/ID、`概况`（整线累计/本级控制块/整线人数）、`额度`（上级可设上限或本级分配/可用）、`开关标签`+`整线开关`（复用 `settings_v8_toggle_on/off` 的 `27793c0e…`/`3a3c4100…` 两张 108×66 图切换）+`开关状态`、`赢金额标签/输入`、`输金额标签/输入`、`控制概率标签/输入`（输入框克隆现有 EditBox，底图换 `input_slice` `fe432b44…`，360×66）、`整线提示`、`整线确定`（复用 `panel_selected_slice` `61a86a1b…`）。
- 生成脚本：`tools/add_boss_agent_line_control_ui.py`（只追加新对象/仅修改行模板 children、分组名节点及其 Label 宽高；不改旧对象其它字段；已有弹窗则跳过）。

## 脚本（`assets/scripts/UI/panelBossPlayerInfo.ts`）

- 新增 `AgentLineControlInfo` 与独立状态/上下文/超时（查询 `bosslcq:` 10s、设置 `bosslcs:` 12s）；onLoad 注册推送 `ClubAgentLineControlInfo`→`OnAgentLineControlInfo`，新路由 `onHallCommand` 最前 `HandleLineControlReply` 独立认领，不影响分组/列表/代理链车道；遮罩点击关闭；onDestroy 清理定时器。
- 代理列表每行 `BindListRowButtons(..., true)`：仅 `代理列表` 且 id/clubId 有效显示 `整线设置`，点击 `OpenLineControlDialog(item)`；同时隐藏该行底部冗余的 `统计口径/团队` 徽标让出槽位。玩家列表仍传 false，`整线设置` 保持隐藏；原「个人」徽标不变。
- 查询：`reqHallCommand` 发送 `{header:"查询_俱乐部_代理线_输赢控制",club_id,user_id,context}`；`OnAgentLineControlInfo` 解包 `ClubAgentLineControlInfo` 包装并按 context/club/user 校验后回填开关、赢金额、输金额、控制概率、累计/额度/人数；支持推送先到（0x200 收尾）或回执先到（等推送）。
- 设置：`SubmitLineControl` 发 `{header:"设置_俱乐部_代理线_输赢控制",club_id,user_id,enabled,context}`；开启时附 `win_limit` 正整数、`loss_limit` 负整数、`chance` 1~100 整数。关闭时只发 `enabled=0`（保留服务端已存金额/概率）；未配置过关闭同样只发 enabled=0。成功取 `onHallCommand(0x200).result` 同结构回填并提示「设置成功」。
- 交互/校验：查询中显示「读取中…」且禁编辑；读失败 confirm 变「重新查询」；关闭态输入框禁用/变淡，点击开关切换并在关闭时回显已保存值；开启态编辑框可用，客户端先校验：赢正整数、输负整数、概率1~100整数、金额绝对值≤1亿、`parent_has_limit=1 && parent_remaining_win/loss>=0` 时不得超过上级剩余额度，错误显示在弹窗提示行；服务端 0x301 文案原样展示。
- 概况显示真实 `total_score`/`control_score`/`line_member_count`；有上级限额显示 `上级可设上限：赢 +x / 输 -y`，否则已配置显示已分配/可用额度，未配置显示尚未保存过配置。

## 验证（静态/离线）

- TypeScript `transpileModule` 0 诊断；带 `creator.d.ts` 的语义检查（stub require）修改文件 0 错误。
- Node VM mock 状态机测试全部通过：打开发查询→推送解包回填（win/loss/chance 字符串正确、开关关、概况/额度正确）→0x200 清 context→开开关后输入可编辑→六类非法输入本地拦截→合法设置 payload 数字/字段正确→0x200.result 回填并提示成功→关闭只发 enabled=0→parent 限额预检查拦截/边界通过→0x301 服务端错误展示并变「重新查询」。
- Prefab 静态校验：旧对象仅 root/行模板 children、分组名坐标尺寸及 Label contentSize 变更，新增 101 对象（191 节点）全部引用在范围内、组件 node 回指一致、fileId 唯一、EditBox text/placeholder label 指向正确、所有 SpriteFrame UUID 在工程/既有内建白图中存在、Widget flags 有效、弹窗所有子节点在面板边界内、行按钮区间不重叠。
- 用真实 V7 素材 PIL 合成静态预览检查：蓝色圆角弹窗/关闭×/标题/目标/累计/开关/三行输入/底部提示/确定位置清晰无重叠（预览为近似合成，实际以 Creator 渲染为准）。

## 未验证 / 下一步

- 未在 Cocos Creator 重新导入/编译该脚本和 Prefab、未做运行时点击/EditBox 键盘输入/真机验证、未出热更包。文档标注服务端方案仍为评审稿未实施；需服务端落地 `查询_俱乐部_代理线_输赢控制`、`设置_俱乐部_代理线_输赢控制` 与 `ClubAgentLineControlInfo` 推送后再端到端联调。
- 本地未提交/未推送；`服务器文档整理/俱乐部代理整线输赢控制-客户端接口文档.md` 为并发新增的未跟踪文档，未改动。
