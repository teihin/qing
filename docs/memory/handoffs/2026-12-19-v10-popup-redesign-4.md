# 2026-12-19 四套 V10 弹窗重设计 1:1 落地（牌局设置 / 补芒提醒 / 带入积分 / 弹窗提醒）

## 目录与分支
- `/Volumes/SSD/qing`，分支 `codex/club-ui`，Cocos Creator 2.4.13。
- 本轮用户明确要求：按 4 张新效果图 1:1 落地，并把 4 张原图归档进 `design-previews/效果图V10-new/`；**用户未要求提交/推送，本轮未 commit/push**。

## 目标
- `IMG_5053` 牌局设置（`panelGameView/系统设置`）
- `IMG_5052` 补芒提醒（`panelGameView/芒果提示`）
- `IMG_5051` 带入积分（`panelGameView/带入窗口`）
- `IMG_5050` 弹窗提醒（`panelMsgView.prefab`）

## 产出与改动文件
- 归档：`design-previews/效果图V10-new/35-牌局设置V10/01-牌局设置-效果图.png`、`36-补芒提醒V10/01-补芒提醒-效果图.png`、`37-带入积分V10/01-带入积分-效果图.png`、`38-弹窗提醒V10/01-弹窗提醒-效果图.png`；落地预览 `02-实机落地-1624.png`（35/37 另有 `03-实机落地-1334.png`）。
- 切图：
  - 新增 `assets/V10/15-牌局设置/pset_*_v10.png(+.meta)` 18 张（新 UUID，不动旧资源）。
  - 新增 `assets/V10/07-弹窗/mango_{panel,title,btn_cancel,btn_ok}_v10.png(+.meta)` 4 张（新 UUID）。
  - 覆盖 `assets/V10/22-带入积分/buyin_*_v10.png(+.meta)` 15 张（保留原 UUID/sf）。
  - 新增 `assets/V10/07-弹窗/popup_msg_{panel,btn_ok,btn_cancel}_v10.png(+.meta)` 3 张（新 UUID；panel 1276×860→视觉 590×382）。
- Prefab/Scene/脚本：
  - `assets/resources/UI/panelGameView.prefab`：`系统设置`、`芒果提示`、`带入窗口` 三棵子树换皮/重排，保留节点名、Button/Toggle 引用与旧节点隐藏策略；`带入窗口` 关闭 5 个会拉成全屏的旧 Widget，`mask` 透明度 150→180；`V8_minimum/V8_maximum` 改锚点 0.5（位置 -243/158），`V8最低值/V8最高值` 改 -208/269，`Handle` 初始 x=-252（引擎 progress=0 位置=Slider 左端 124）。
  - `assets/resources/UI/panelMsgView.prefab`：bk 638×430，msg 510×150 at y=37 fs32 lh44 颜色(226,210,186)，确定 256×92 y=-109，取消 x=-138 y=-109。
  - `assets/scripts/UI/panelMsgView.ts`：按钮底边距常量 56→60（公式 `-bk.height/2+60+button.height/2`，bk=430 时正好 -109；其它共用该脚本的旧提示框按钮相应下移 4~6px）。
  - `assets/Scenes/drh8.fire`：`sync_panel_subtrees.py` 同步三棵子树；随后对 min/max/handle 微调同步写入 prefab 与 fire，canonical 对比三棵子树 MATCH。
- 生成/校验脚本：`design-previews/效果图V10-new/_source/v10_redraw_utils.py`、`35-牌局设置V10/{gen_pset_assets,patch_pset_prefab}.py`、`36-补芒提醒V10/{gen_mango_assets,patch_mango_prefab}.py`、`37-带入积分V10/{gen_buyin2_assets,patch_buyin2_prefab}.py`、`38-弹窗提醒V10/{gen_msg_assets,patch_msg_prefab}.py`、`sync_panel_subtrees.py`、`build_redesign_previews.py`。

## 视觉要点
- 牌局设置：面板 735×1077（视觉 691×1033），标题 fs42 + 下划线菱形，5 桌面胶囊（红/蓝/绿/青/紫，红选中带金环+勾）、3 牌背（红/蓝/绿，绿选中）、整图控制区 612×274（音效/语音/聚光灯三开关开启态）。
- 补芒提醒：面板视觉 560×356 + 六边标题牌 345×95（烘焙「温馨提示」fs43）、消息 fs40、「取消/确定」234×64 视觉（确定红色发光底）。
- 带入积分：面板视觉 657×748，六边标题「带入积分」，金额框 548×130 + fs90 数字，滑杆 504×16 + 金手柄，最低/最高说明与数值，积分卡两行，提示与取消/确认按钮（预览中 Fill 按 progress=0 隐藏、Handle 置 -252）。
- 弹窗提醒：面板视觉 590×382（金红斜角边 + 底部红橙外发光 + 四角括号 + 右下暗红飘带），消息 fs32 lh44 宽度 510 → 3 行（第 2 行 15 字「…开始留」、第 3 行「坐！」），单按钮「确定」236×72 视觉。

## 验证结果（仅静态 + PIL 合成预览）
- JSON：`panelGameView.prefab` 4843 objects、`panelMsgView.prefab` 28、`drh8.fire` 4867 均可解析；所有新/覆盖切图的 SpriteFrame UUID 均在 `.meta` 中存在；prefab/fire 仅剩 2 个内置默认 Sprite UUID（`a23235d1…`/`67e68bc9…`，既有）。
- 尺寸：`pset_*` 18、`mango_*` 4、`popup_msg_*` 3、`buyin_*_v10` 15 的 PNG 尺寸与 meta 的 width/height/rawWidth/rawHeight 全部一致（含 popup_msg_panel 更新为 1276×860）。
- 场景同步：`系统设置`/`芒果提示`/`带入窗口` 三棵子树 prefab 与 fire canonical 对比全部 MATCH。
- 预览目视：4 套 750×1624 落地预览已核对，位置/文案/换行/按钮/选中态符合预期。

## 未完成与未验证
- 未在 Cocos Creator 中重启导入/编译，未做网页运行态交互、Creator 构建、真机与线上验证。
- `panelMsgView.ts` 底边距 56→60 会影响共用 `panelMsgView.prefab` 的旧提示框（如登录异常框 V7双按钮底 366 高），按钮会下移 4~6px，需 Creator/真机核对。
- 旧 22-带入积分 效果图目录/旧 `_source/22-带入积分` 保留未删（历史素材）。

## 下一步
- 用户确认后在 Creator 重新导入资源并预览 4 个弹窗；真机核对 1624/1334 两档；确认无误后由用户触发提交推送。


## 修复记录（补芒弹窗按钮不可见）
- 现象：实机补芒弹窗只有面板/标题/消息，确定、取消不可见。
- 根因：`芒果提示/确认芒果`、`芒果提示/关闭上层` 两个旧节点的 `cc.Sprite._enabled=false`（历史隐藏状态），换新切图后未重新启用；PIL 预览未校验 `_enabled` 因而未暴露。
- 修复：在 `panelGameView.prefab` 与 `drh8.fire` 同步将两个节点 Sprite 置 `_enabled=true`（UUID 仍为 `0918bbd7…` / `33a57d67…`），并更新 `_source/36-补芒提醒V10/patch_mango_prefab.py` 的 `set_sf` 强制启用。已复查 `系统设置`/`芒果提示`/`带入窗口`/`panelMsgView` 无其它影响可见性的禁用 Sprite。
