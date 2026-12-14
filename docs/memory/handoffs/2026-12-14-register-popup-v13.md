# 注册弹窗 V13 实装（2026-12-14）

## 目标与结论

把已确认的 V13 注册弹窗效果图（`design-previews/效果图V10-new/07-注册弹窗/05-注册弹窗-V13输入框对齐登录.png`）落到 `assets/resources/UI/panelLogin.prefab`：近黑金线面板、输入框复用登录页 `login_input_row.png`、字号与行距放大、金色渐变主按钮。当前改动已写入 prefab 与脚本，**编辑器可正常加载（无缺失资源报错），但未做真机/预览运行态验收**。

## 改了什么

- 面板：`注册资料框`(144) 改为 690×1306、贴画布中央（750×1624 上下各 159）。
- 版式按 V13 常量排：标题 128、副标题 170、装饰线 213、头像区 279、表单四行 464/616/768/920（行高 104、块距 152）、防盗号 1030、主按钮 1152、页脚 1237、返回登录 1274（坐标均为面板顶向下的 `from_top`）。
- 新增切图（2 倍图 + 手写 meta，编辑器随后自动导入）：`register_panel_dark`、`register_close_gold`、`register_arrow_gold`、`register_arrow_gold_r`、`register_avatar_ring_gold`、`register_btn_gold`（九宫格 border 40）、`register_icon_card`、`register_icon_shield`、`register_title_rule`，全部在 `assets/V10/01-登录界面/`。
- 四行表单统一 602×104，复用登录输入底；左侧灰色图标 32×32；右侧提示改淡灰（1–32 字符 / 6–16 位字母或数字 / 6–32 位 / 需与上方一致）。
- 新增「已有账号？返回登录」文字按钮（带 cc.Button，走 `onButtonClick` → `closeRegisterPanel`）。
- 旧红底状态块 `V7注册动态状态底`(318) 与 `V7注册状态图标`(325) 停用；状态文字(321) 默认隐藏，位置移到主按钮上方。

## 脚本改动（assets/scripts/UI/panelLogin.ts）

- `showRegisterStatus` 不再点亮状态底/图标，只显示淡金文字。
- 新增 `hideRegisterStatus()`；`openRegisterPanel` 改为打开时不预置「请完整填写注册资料」，交给真正校验失败时再显示。
- `onButtonClick` 增加 `返回登录` 分支（与「关闭注册」同效）。

## 坑与注意

- 用脚本改 prefab 时，新增节点的 `cc.PrefabInfo.asset` 必须是 `{"__id__": 0}`（指向 prefab 资源本身），不能写任意 uuid，否则编辑器报 `The Asset used by node ... is missing`。
- 编辑器会缓存 prefab 反序列化结果：外部改文件后必须“关闭预制体面板 → 右键资源『还原到上次保存』→ 重新打开”，或重启编辑器，否则看到的还是旧结构。注意「还原」会把内存里的旧状态写回磁盘，改动前务必备份。
- 验证渲染可用 `/tmp/render_reg.py <prefab> <out.png> 139`（按 750×1624 画布中心换算，并临时把 139 置为激活）。

## 未完成 / 待验收

- 未在 Cocos 预览或真机上点开注册弹窗做视觉与交互验收（用户当时正在操作 Safari，未继续）。
- `panelLogin.prefab`、`panelLogin.ts` 及 9 张新切图均未提交。
- 效果图里的「返回登录」现已实装，需确认点击后关闭弹窗的表现符合预期。