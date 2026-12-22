# 2026-12-22 启动 Spine 动画（前移到启动场景）

## 目标
- 冷启动时先播完 NG POKER 启动 Spine 动画，动画结束后才调用 `showPanel("panelUpdate")`，避免先出现「正在加载资源」/网页加载遮罩。

## 资源
- 来源：`/Users/yy/Documents/workEx/NGPokerSrc/NGPoker_Resources/animations/spine/loading/skeleton`（Spine 3.8.99，动画 `animation`，1.9s，58 帧逐帧）。
- 落地：`assets/动画/启动/`（主包，随启动场景加载，不走 resources 热更包）：
  - `skeleton.skel`（源 `skeleton.bin`，Cocos Spine 二进制导入要求 `.skel`）
  - `skeleton.atlas`、`skeleton.png`、`skeleton2.png` 及全部 `.meta`（UUID：`skeleton.skel`=`ef01356c-02ff-4c20-918f-fa3037f44d0c`；已由 Creator 导入至 `library/imports/ef/`）。
- 之前尝试放在 `panelUpdate.prefab` 内已回退：`panelUpdate.prefab` / `panelUpdate.ts` 与 HEAD 一致，启动动画不再依赖更新面板加载。

## 改动
- `assets/Scenes/login.fire`（启动场景 `settings/builder.json.startScene=5f94096e…`）：
  - 在 `Canvas` 下追加最上层节点 `启动动画`（节点 27，750×1334，Widget 四边拉伸，纯深色 `cc.Sprite`（内置白图 `a23235d1…` 染色 11,11,18）+ `cc.BlockInputEvents`）。
  - 子节点 `Spine`（节点 31，750×450 居中），挂 `sp.Skeleton`（组件 32），`skeletonData` 指向 `ef01356c-02ff-4c20-918f-fa3037f44d0c`，`defaultAnimation=animation`、`loop=false`、`premultipliedAlpha=false`。
  - Canvas 上 `StartGameManager` 组件新增序列化属性 `launchAnimNode` 指向节点 27。
- `assets/scripts/StartGameManager.ts`：
  - `onLoad` 只铺常驻底图 + 关闭调试统计，不再立刻 `showPanel`。
  - `start` 调用 `PlayLaunchAnimation()`：设置完成回调并 `setAnimation(0,"animation",false)`；完成后 `FinishLaunchAnimation()` 隐藏遮罩，`EnterGame()` 才执行原 `showPanel("panelUpdate")` / `panelMain`。
  - 4 秒兜底；骨架缺失或 `setAnimation` 返回空直接跳过动画进入热更，不阻塞。
  - 静态 `_launchAnimPlayed` 保证冷启动只播一次，热更新后的 `cc.game.restart()` 不重播；`bLoginSuccess` 分支保持直接进大厅。

## 验证与未完成
- 黑屏定位与修复（2026-12-22 晚）：
  - `StartGameManager.ts` 末尾残留原空 `start(){}`，覆盖了前面新增的 `start(){ this.PlayLaunchAnimation(); }`，导致场景加载后既不播动画也不 `showPanel`；已删除末尾空 `start`。
  - `login.fire` 的 `sp.Skeleton._N$skeletonData` 原写成 `"__uuid"`（少下划线），Creator 预览序列化成 `{}`，运行时报 `this.skeletonData.getRuntimeData is not a function`；已改为 `"__uuid__": "ef01356c-02ff-4c20-918f-fa3037f44d0c"`。
  - 外部改场景后 Creator 内存场景仍是旧版（无 `启动动画`），在 Creator 中重新打开 `login.fire` 后 `preview-scene.json` 已为 33 个对象并含启动动画节点。
- 已做：Spine 运行库解析确认动画名/时长；`StartGameManager.ts` TS 转译 0 诊断；`login.fire` 全部 `__id__` 引用/父子/组件回指校验通过、`launchAnimNode` 指向正确、骨架 UUID 与 meta 一致；Creator 已导入 skeleton library；浏览器预览（`127.0.0.1:7456`）实测依次出现：红色 3D NG POKER 出场动画 → 完整 NG POKER Logo → `panelUpdate`“正在加载资源 10%” → 登录页，控制台无骨架报错，动画结束约 1.9s 后才出现更新面板。
- 热更 8.0.88 真机崩溃定位（2026-12-22 晚）：旧 release 原生库 `libcocos2djs.so`（BuildID 2a4f…）的 Spine 二进制解析在 `spine::SkeletonBinary::readSkin` 崩溃；预览引擎 JS 可读 3.8.99 二进制但旧原生库不稳。已把启动骨架转换为等价 Spine 3.8 JSON（`assets/动画/启动/skeleton.json`，58 个 region 附件 + `animation` 附件切换时间轴 0~1.9s），删除 `skeleton.skel`，`login.fire` 引用改为新 JSON UUID `5a64ad8f-3ec8-42ae-affa-3248428a89dc`（meta textures 沿用两张 PNG）。Creator 重建并生成上传热更 8.0.89；手机（旧 release APK 2a4f 原生库）实测重启后：下载 8.0.89 → 启动背景黑底约 1.88s 播放完启动动画 → 加载资源面板 → 登录页显示 `8.0.89`，无崩溃。
- 未做：未重新打完整 APK/真机安装包验证（当前手机仍为旧原生壳 + 热更 8.0.89 验证通过）；未提交/推送（热更产物与 manifests 已更新但未 git commit）。