# 俱乐部玩家信息-成员设置「屏蔽房间」开关

- 依据：`服务器文档整理/俱乐部屏蔽房间-客户端接口文档.md`。
- 接口：`设置_俱乐部_成员_屏蔽房间`（`header`，`club_id`，`user_id`，字符串 `room_shield:"1"/"0"`，`context`）；成功回执 `result.room_shield` 直接更新本地行，不重查整页。
- 数据：`查询_俱乐部_成员` 的 `room_shield` 映射为 `ClubPlayer.roomShield:boolean`（缺省 false）；独立 `panelClubPlayerInfo` 单人详情同步解析 `room_shield`，club_id 缺失时用详情行补齐。
- 界面：`panelMain.prefab` 与 `panelClubPlayerInfo.prefab` 的 `俱乐部玩家设置弹窗/面板` 在「代理」行后新增 `屏蔽房间底`、`屏蔽房间`、`屏蔽房间状态`（默认「关」）、`玩家设置屏蔽房间开关` 按钮；`ClubManagementView` 增加权限判断、显示同步与直接切换请求。权限沿用管理入口（大盟主/盟主/未入盟独立俱乐部创建者、club_manage、union_manage、平台 boss），排除自己、创建者、盟主行；大盟主/盟主沿下级成员下钻也允许设置，不再按跨级只读收起。
- 校验：Prefab JSON 解析与新增节点/组件引用检查通过；未在 Creator 导入、编译或真机验证；未提交。

## 2026-12-23 补充：TOGGLE 开关切图替换

- 新增 `assets/V10/03-俱乐部/player/p_switch_off_v2.png`、`p_switch_on_v2.png`（232×112 RGBA，显示 116×56）：关态黑银旋钮左置+暗红边+「关」，开态亮金底+发光+右置金白旋钮+「开」。
- `panelMain.prefab`、`panelClubPlayerInfo.prefab`：将原 `代理开关文字`、`屏蔽房间状态` 的 Label 替换为关态 Sprite，并新增同位置、默认隐藏的 `代理开关开图`、`屏蔽房间开图` 开态 Sprite。
- `ClubManagementView.ts`：新增 `syncToggleSprite`/`syncAgentToggle`，按状态与行显隐互斥显示关/开两张图；`代理开关开图`/`屏蔽房间开图` 已纳入行布局、页签显隐与盟主行隐藏列表。

## 2026-12-23 补充：可见范围修正（大盟主/盟主跨级成员）
- `canShieldEntry` / `canManageRoomShield` 不再因 `settingsDepth > 0` 隐藏；大盟主在属下盟主俱乐部查看下级成员、盟主/群主继续下钻查看成员时均显示开关。
- `toggleRoomShield` 发送 `设置_俱乐部_成员_屏蔽房间` 时按目标成员行 `club_id` 传（`resolvePlayerClubId`），下钻态缺失则提示刷新，不再错误使用大盟主当前俱乐部 ID。
- 目标仍排除自己、俱乐部创建者、盟主/大盟主行；保留接口文档允许的管理员/union_manage/平台 boss 管理入口。
