# 2026-12-20 玩家信息弹窗 / 表情弹窗 V11 1:1 落地

## 目标
按用户确认的两版效果图，把牌局内点击其他玩家头像弹出的玩家信息弹窗、以及其中「表情」Tab 打开的 6 个互动道具弹窗 1:1 实现进游戏；4 种性格当前随机显示一种，钻石统一使用游戏标准蓝色钻石。

## 改动文件
- 切图：`assets/V10/21-玩家信息弹窗/userinfo_v11_*.png` 16 张 + `.meta`（底板、表情底板、NG 标识、info 图标、4 性格图标、4 雷达图、4 底角高亮点）。
- Prefab：重建 `assets/resources/UI/panelUserInfo.prefab`（保留原 uuid/脚本压缩 UUID）；新增 `assets/resources/UI/panelEmote.prefab` + `.meta`（uuid `ad3e264e-c2b7-1377-e8aa-32a7317b3a65`）。
- 脚本：重写 `assets/scripts/UI/panelUserInfo.ts`；新增 `assets/scripts/UI/panelEmote.ts` + `.meta`（uuid `b1ffc6e1-3003-cf1b-bd9f-f875031ccd85`）。
- 归档：`design-previews/效果图V10-new/21-玩家信息弹窗/07~10-*`（两版效果图 + Prefab 静态合成预览）。

## 实现口径
- 参考图 1330×1773（3:4）按 S=0.6 适配 750 宽：主面板 732×792 居中 y=-30，表情面板 723×858 居中；根节点与全部新增/挪动节点加 `cc.Widget`（根/遮罩四边拉伸，面板居中），兼容 750×1334/1624。
- 主弹窗：背景保留静态标题/页签/统计标签/底板，动态节点覆盖昵称、ID、头像（`面板/头像/mask/img`）、钻石/金币、`总手数/总胜率/翻牌率` 与 `胜/平/负`、性格图标/名称/雷达图；4 性格随机选一，同步切换底部四项高亮。统计未解锁显示 `**`/`-`，确认扣钻后调用原 `玩家_消费_命令` 并保留本次面板解锁态。
- 按钮：全部挂 `cc.Button` + 透明 Sprite（`assets/V7/transparent.png`）保证 2.4 触控命中；根脚本沿用 `UIViewBase` 的子节点点击绑定。
- 点击「表情」关闭 `panelUserInfo` 后打开 `panelEmote` 并传入目标玩家；表情弹窗直接展示 6 张道具卡（大拇指/抓鸡/炸弹/Nice/钓鱼/屎），价格读 `CONSUME_PROP`，点击沿用原 `@@道具@@名称@目标ID` + `玩家_消费_命令` 并关闭弹窗；遮罩/关闭按钮关闭。
- 新 UI 按效果图去掉了旧版语音回放/屏蔽语音/充值/开通VIP节点；`panelGameView.ts` 中点击自己头像仍走 `panelTalk`，点其他人走 `panelUserInfo`（管理员走 `panelBossPlayerInfo`）。

## 验证
- 已做：Prefab JSON 结构/节点路径/脚本方法核对；TypeScript 语法转译通过；PIL 按 Prefab 渲染 750×1334 静态合成预览与效果图核对（见归档 09/10）。
- 未做：Cocos Creator 导入/编译、网页/真机构建与实机 1334/1624 点击回归；需验证新切图透明边/动态头像覆盖、按钮点击与扣钻流程。

## 未完成 / 下一步
- 在 Creator 中确认 `panelEmote.prefab` 与 16 张新图导入无报错；实机点其他玩家 → 资料卡 → 表情 → 各道具发送。
- 旧 V10 同目录 17 张 PNG 未删除（保留历史）；旧 `panelUserInfo` 的充值/VIP/语音回放入口本轮按效果图移除。
