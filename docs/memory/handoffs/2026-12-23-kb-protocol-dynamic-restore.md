# 静态协议表停用，恢复服务器动态下发（2026-12-23）

- 目录/分支：`/Volumes/SSD/qing`，`codex/club-ui`。用户最终决定：不再为静态协议表维护两套表、避免协议变动重编客户端，恢复 KBEngine 原生动态导入（登录/进房时由服务器下发协议与实体定义）。
- 本轮未生成/上传热更包、未重新运行 Creator、未真机登录、未提交/推送。工作区中并发生成的 `assets/resources/{project,version}.manifest` 与 `hot-update-output/8.0.95|96` 未改动、未归属本轮。

## 当前生效方案

- `assets/scripts/kbe_scripts/kbengine.js`：`KBEngine.__USE_STATIC_PROTOCOL = false`。
  - `__getStaticTable()` 首行判断 `!__USE_STATIC_PROTOCOL` 返回 `null`，不读取内嵌 raw，也不调用 `__nativeTableProvider`；`__staticReady` 保持 false。
  - `__initStaticProtocol()` 返回 false 后，既有的动态路径生效：登录/注册/改密 `Loginapp_importClientMessages`、Baseapp `importClientMessages`、`importClientEntityDef` 由服务器按当前协议下发（原 KBEngine 行为）。
  - `__verifyStaticMD5()` 在 `!__staticReady` 直接 true，不再比较本地静态摘要；服务端新增/调整 Account 属性（如 `action_stats`）无需先改客户端，也不会再报本地/服务端 entityDefMD5 不一致。
  - 内嵌 `__STATIC_PROTOCOL_RAW`（current E388…）仅保留在源码作备用，不参与运行；发布脱敏会清空它。
- `assets/scripts/GameDataManager.ts`：仅更新注释（原生层保留网关公钥/Noise；协议由服务器动态下发）。运行时逻辑未改。

## 工作区回滚/保留说明（注意 HEAD）

- 并发提交 `8bddb6e5`（V42）已把第一轮 `action_stats` 协议表更新及部分 JS 主路径改动带入当前 HEAD；保持已提交历史不动，本轮在新基线上做可运行的回退，不重写提交。
- `tools/strip_build_output.py`：HEAD `8bddb6e5` 里误含半成品（文档说不清表但代码/常量缺失不一致），本轮恢复为 `8bddb6e5^` 的原始版本：再次将编译产物/备份里的 `__STATIC_PROTOCOL_RAW` 和内联协议表清为 `null`，并复检“无协议表明文”。因此在 `git diff HEAD` 中该文件显示为恢复性改动，属预期。
- 其余上一轮 JS 主路径工具/文档改动已恢复到 HEAD（HEAD 本身为未改的原版本）：`tools/strip_web_gateway.py`、`tools/sanitize_build_output.py`、`tools/generate_hot_update.py`、`tools/gen_protocol_static.py`、`tools/gen_protocol_native.py`、`8构建产物脱敏.command`、`native/gateway/qing_gateway_table.h` 与两份 build-templates 头文件、`docs/memory/topics/{hot-update,kb-protocol/build-output-sanitize,kb-protocol/release-build-flow}.md`。热更生成器不再要求主包内嵌静态表；发布清理重新可以剥离协议表。
- 保留（已提交进 HEAD，作为协议参考/离线备用，不参与运行）：`docs/memory/topics/kb-protocol/{kb-protocol-ABE51B27.json,manifest.json,README.md}`、`tools/check_{kb,static}_protocol.py`、`native/gateway/qing_gateway_table.{c,h}` 及 build-templates C 副本。`README`、`native-protocol-placement.md` 顶部已注明静态表停用。
- 已删除上一轮未提交的虚假后续交接 `docs/memory/handoffs/2026-12-23-kb-protocol-js-primary.md`；在本目录 `2026-12-23-kb-protocol-action-stats.md` 末尾补记最终状态。

## 验证（离线/合成）

- `node --check assets/scripts/kbe_scripts/kbengine.js` → 通过。
- Node VM 抽取实际 `__getStaticTable`：`__USE_STATIC_PROTOCOL=false` 且 raw 非空、native provider 存在时 → 返回 `null`，native provider 调用次数 0，内嵌 raw 被忽略。
- Node VM 抽取 `__verifyStaticMD5`：`__staticReady=false` 且 `serverName=baseapp` → 返回 true（摘要不匹配逻辑不会触发）。
- 恢复后的 `strip_build_output.sanitize()` 对当前源 `kbengine.js` 验证：`table` 命中并清成 `__STATIC_PROTOCOL_RAW = null`，说明发布降级/脱敏会移除备用表；`py_compile` 全部相关工具通过。
- `python3 tools/check_kb_protocol.py docs/memory/topics/kb-protocol/kb-protocol-ABE51B27.json`、`python3 tools/check_static_protocol.py` 仍通过（仅核对 JSON 与源码备用表，不代表运行时启用静态表）。

## 未验证 / 下一步

- **现有 `build/jsb-link` 及 `hot-update-output/8.0.95`、`8.0.96` 里的编译主包仍是旧代码（已验证：raw=null、`__USE_STATIC_PROTOCOL` 仍为真、`USE=!0`），不包含本次动态回滚。** 需要重新用 Creator 构建 JS（产物应体现 `__USE_STATIC_PROTOCOL = false`），再按热更流程生成/签名/上传下一版；不是重新打包安装 APK/IPA。
- 已安装旧原生客户端：此前依赖静态表、本地表为旧摘要时登录会失败；它们收到含本次开关的新版热更 JS 后即回退动态下发，之后服务器协议再变也不再需要客户端重编/重装或更新静态表。
- 真机/网页登录是否成功、动态 `importClientMessages`/`importClientEntityDef` 经网关的完整链路仍需实际联调确认。
- 服务端、协议 JSON、原生代码本轮未改。

## 附：为什么动态模式下日志仍打印「使用静态协议表，跳过 importClientMessages」

- 现象：`__USE_STATIC_PROTOCOL=false`（源码与 8.0.97/98/99 热更包均已确认），但登录日志仍出现 `KBEngineApp::onOpenLoginapp_login: 使用静态协议表，跳过 importClientMessages`。
- 根因：`onOpenLoginapp_login` / `createAccount` / `resetpassword` / `onOpenBaseapp` / `onImportClientMessagesCompleted` 的 `else` 分支条件是 `loginappMessageImported || __staticReady`（或 baseapp/entitydef 对应标记）。`loginappMessageImported` 在首次动态导入完成后置 true，且 `reset()` 不清零 → 同一次 App 进程内的二次登录、断线重连都会进 `else`，但日志文案写死为「使用静态协议表」。实际协议仍是首次连接时由服务器动态下发。
- 修复（源码 `assets/scripts/kbe_scripts/kbengine.js`）：五处 `else` 改为按 `KBEngine.__staticReady` 区分文案——true 才打印「使用静态协议表」；false 打印「协议消息已由服务器动态下发并导入过，跳过重复 import…（静态协议表未启用）」。
- 说明：只改日志文案，不改行为（不重新 import，沿用本次会话已导入的协议定义）。该改动需重新 Creator 构建 JS 并出新热更版本才生效；8.0.99 及更早热更包内仍是旧文案。
- 区分方法：若设备 `Remote/version.manifest` ≤ 8.0.96，则该包确实是静态表启用（`USE=!0`）；若已是 8.0.97+（8.0.99 线上），则首次连接会打印 `start importClientMessages ...`，后续重复登录/重连打印的是上述误导文案。
