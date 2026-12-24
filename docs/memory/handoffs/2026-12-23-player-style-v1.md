# 玩家信息弹窗性格接口接入（查询_玩家_性格，2026-12-23）

## 目标
按最新《玩家性格评估-客户端接口文档》：客户端不再本地计算性格，玩家打开资料页时调用现有 `reqHallCommand`，`header=查询_玩家_性格`、`user_id` 为目标玩家 ID、`context=player-style:<user_id>`；按回包 `style/style_name` 展示，并按回包统计动态绘制五维雷达图。

## 改动文件
- `assets/scripts/UI/panelUserInfo.ts`
  - 移除上一版本地解析/判定与 Account 属性事件监听；新增 `RequestPlayerStyle()` 单次查询，打开弹窗先显示未评估占位。
  - `onHallCommand` 按 context 匹配 `查询_玩家_性格` 回包；`0x200` 校验 `guuid` 后直接使用服务端 `style`/`style_name`；解析 `action_stats` 六段「丢,休,敲,跟,大,滚」按总动作数计算丢/休/敲/大/跟五维占比（缺失时回退 `fold_rate/rest_rate/active_rate/call_rate/participation`）；`0x301` 弹错误并回落未评估。
  - 保留 `雷达图动态` 用 `cc.Graphics` 绘制五边形五维雷达图（顶部大，顺时针敲/跟/丢/休），五轴等半径 R=64 的正五边形，并以 0.5 为视觉满格基准放大偏小的动作占比；`unknown` 画灰色中性图并显示「未评估玩家」。
  - 不再读取或写回 `Account.action_stats` / `remark` 本地计算。
- `assets/V10/21-玩家信息弹窗/userinfo_v11_panel.png`
  - 清理面板底图烘焙的默认雷达图（白字 大/跟/敲/丢、紫色默认折线、外菱形与光点），用左右邻域渐变+细颗粒重建底卡背景，保留卡片边框与顶部/底部红光，避免动态图与底图文字/线条重叠。
- `assets/resources/UI/panelUserInfo.prefab`
  - `雷达图动态` 调整为 pos(-134,-228)、200×176，子 Label 为 `大/敲/跟/丢/休`（新增 `休`，fontSize 21，按正五边形顶点外置），仍用 cc.Widget 适配画布；4 张静态雷达图在 Prefab 默认 `_active=false`、Sprite `_enabled=false`，脚本运行时也保持隐藏。
- 旧版本给 `GameDef.ts`/`DrhLogicMgr.ts`/`kbengine.js` 补的 `action_stats` 字段与 setter 已撤回，保持原样。

## 验证
- 静态检查：无 `Math.random`/本地 `evaluateStyle`/`action_stats` 解析残留；`git status` 无旧字段文件改动。
- Prefab JSON 引用遍历无越界（上一轮）
- 未执行 Creator 导入、TS 编译、真机/接口联调（服务端文档状态仍标注查询接口待实施，联调前需确认服务端已上线 `查询_玩家_性格`）。

## 未决 / 注意
- 查询失败（服务端未注册命令、玩家不存在等）会弹错误并回退未评估；若服务端回包缺少 `style_name` 则用本地固定映射兜底。
