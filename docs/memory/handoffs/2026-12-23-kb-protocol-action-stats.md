# 登录实体定义摘要不匹配修复（action_stats，2026-12-23）

- 目录/分支：`/Volumes/SSD/qing`，`codex/club-ui`；工作区原有其他 UI 未提交修改均保留，本轮未提交/推送。
- 目标：修复登录报错 `[静态协议表] 实体定义摘要不匹配`；本地静态表 `6FC6E81EF10DA45E0FF4254209D90A5E`，服务端 `E38850871521C4A1100734885CFB6E32`。

## 根因与口径

- 输入：`/Users/yy/Downloads/Account.def`（26668 字节，`shasum -a 256` = `37112e0d650657243e3fa7e77109e082f367b8b288261d0395ea1041371db7b8`）。
- 与旧协议对照：旧 `serverEntityDefMD5=6FC6E81E…`；新 `Account.def` 只多出 1 个客户端可见属性 `action_stats`（`<Type>UNICODE</Type>`、`<Flags>BASE_AND_CLIENT</Flags>`、`<Persistent>true</Persistent>`、`<Default>0,0,0,0,0,0</Default>`，注释：丢/休/敲/跟/大/滚六类历史动作次数，客户端只读）。其余新增项均为 BASE 私有属性；客户端可见属性 67→68，静态表含运行时 3 项后 70→71。
- 旧协议与新 def 逐项核对：67 个旧客户端可见属性的类型/默认值/顺序全部吻合；旧 utype 与「新 def 去掉 action_stats 后的 1-based 属性序号」全部吻合。52 个 ClientMethods、55 个 Exposed BaseMethods 的名称/顺序/参数一致；新 def 的 106 个 BaseMethods 中 51 个非 Exposed 不下发客户端。协议消息表与 `loginappProtocolMD5`/`baseappProtocolMD5` 不变。
- 版本依据：服务端版本 1.3.12。KBEngine v1.3.12 `entitydef.cpp::loadDefPropertys` 对全部属性（含 BASE 私有）顺序分配 utype，所以 `action_stats` 占 48、其后原属性 utype +1（如 club_manage 48→49、use_choujiang 83→84；运行时注入 position/direction/spaceID 仍为 40000~40002）。`scriptdef_module.cpp::onLoaded` 对客户端可见属性按 `std::map` 名称字母序从 `ENTITY_BASE_PROPERTY_ALIASID_MAX=3` 开始赋 aliasID：`action_stats` 排第一得 3，原 67 个可见属性 aliasID 全部 +1（agentID 3→4 … wxID 69→70）；运行时三项 aliasID 0~2 不变。

## 改动文件

- `docs/memory/topics/kb-protocol/kb-protocol-ABE51B27.json`：更新 `serverEntityDefMD5`、`generatedAt`；`entities[0].propertys` 增加 `action_stats`（utype48/aliasID3/typeUid10/flags32/default `0,0,0,0,0,0`），原可见属性 utype/aliasID 顺延；`summary.totalPropertys` 70→71。
- `assets/scripts/kbe_scripts/kbengine.js`：`python3 tools/gen_protocol_static.py --write` 重生成 `__STATIC_PROTOCOL_RAW`（raw 11601 字节）。
- `native/gateway/qing_gateway_table.c`：`python3 tools/gen_protocol_native.py --write` 重生成 C 字节表（11611 字节 JSON 载荷）；`qing_gateway_table.h` 内容未变。
- 原生工程副本：`python3 tools/sync_native_gateway.py --write` 同步 `native/gateway` 到 `build-templates/jsb-link/...`（Android/iOS，tracked）及本机 `build/jsb-link/...`（本地构建副本）；`.c` 内容一致。
- `tools/check_kb_protocol.py`：期望摘要改 `E38850871521C4A1100734885CFB6E32`、`totalPropertys` 71，文档串同步。
- `tools/check_static_protocol.py`：属性数断言 71，新增 action_stats 的 utype/aliasID/default/typeUid/flags 抽查。
- `docs/memory/topics/kb-protocol/README.md`、`manifest.json`：摘要、属性数、数据来源/增量说明更新。

## 验证结果

- `python3 tools/check_kb_protocol.py docs/memory/topics/kb-protocol/kb-protocol-ABE51B27.json` → 全部通过（摘要、计数、argtype、结构）。
- `python3 tools/check_static_protocol.py` → 全部通过（71 属性、action_stats utype48/aliasID3/typeUid10/flags32/default 正确，52/55/0 方法）。
- `node --check assets/scripts/kbe_scripts/kbengine.js` → exit 0。
- 自检：JS 内嵌 RAW 与协议 JSON 一致；native C 数组解码出的 UTF-8 载荷（11611 字节）与 JS raw 字节完全相同；5 份 `qing_gateway_table.c`（native、build-templates 2、build 2）sha256 一致。

## 未验证 / 下一步

- 未重新在 Creator 中编译脚本、未重新构建/上传热更、未安装 APK/IPA，也**未实际重新登录**；需按现有发布流程重新构建客户端/热更后用同一账号复测。
- 网页/预发布若走缓存或热更包，要确认新 `kbengine.js` 已重新发布并刷新缓存；原生包必须重新编译，内置表来自 `native/gateway/qing_gateway_table.c`（若发布流程执行 `strip_web_gateway.py`，JS 明文会被清空，只走原生表）。
- 未修改服务端、未修改协议消息表、未执行 git commit/push。

## 最终状态（同日后续决定，覆盖以上方案）

- 用户决定不再维护静态协议表；已将 `KBEngine.__USE_STATIC_PROTOCOL=false`，恢复连接时由服务器动态下发 `importClientMessages` / `importClientEntityDef`。此前的 JS 主路径工具改造已撤销，协议变更不再需要更新本表或重编客户端。详见 [动态协议恢复交接](2026-12-23-kb-protocol-dynamic-restore.md)。
