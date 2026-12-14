# 注册安全通道改造（2026-12-13）

## 目标

把注册从「HTTP JSON 直接 POST」改成「WebSocket 安全通道 + 设备公钥 + PoW + 配额」，
并取消邀请码强制（任意注册）。不动高防、不动 KB、不需要 root。

## 已完成

### 服务端（XuanManager/server）

- 新增 `internal/regsecure/`：
  - `protocol.go`：hello / hello_ack / auth / ready、canonical 签名串、PoW 校验；
  - `crypto.go`：P-256 ECDH、HKDF-SHA256、AES-256-GCM 帧、ECDSA raw 签名；
  - `session.go`：hello→auth→ready 状态机、seq/ts 防重放、失败静默；
  - `client.go`：协议参考客户端（测试/联调工具）；
  - `session_test.go`：握手、双向帧、重放、篡改、时间窗、状态顺序、PoW。
- 新增 `internal/api/registration_ws.go`：
  - `GET /api/game/reg-ws`（仅注册独立端口 28802）；
  - `GET /api/game/reg-server-key` 返回长期公钥（客户端 pin / 开发 TOFU）；
  - 认证后校验设备配额、PoW、蜜罐、验证码、全服上限，再走注册核心。
- 新增 `registration_core.go`：HTTP 与 WS 共用注册落库逻辑；邀请码改为可选。
- 新增 `registration_device.go` + `migrations/080_registration_device.sql`：
  - 按设备公钥哈希记录 first_seen/last_seen/reg_count/status；
  - 日配额/历史总量检查与计数。
- 新增 `registration_signer.go`：优先 `XUAN_REG_SERVER_KEY`，否则读/生成 `reg_server_key`（0600）。
- `registrations.go`：HTTP 入口默认关闭（`RegWSEnabled && !RegHTTPEnabled` 时 410）；
  邀请码必填改为 `XUAN_REG_INVITATION_REQUIRED`（默认 false）。
- `realtime/ws.go`：新增 `WriteBinary`。
- 注册监听超时放宽到 Read 30s / Write 60s，避免 PoW + 落库被误杀。

### 客户端

- 新增 `assets/scripts/logic/RegSecure.ts`：
  - WebSocket 握手、服务端签名校验、ECDH/HKDF/AES-GCM、设备签名、PoW、时间校正；
  - 浏览器/Node 走 WebCrypto；Cocos 原生走打包的 noble 纯 JS 后端；
  - 服务端公钥优先 `GameDef.REG_SERVER_PUBKEY`，为空时开发期 TOFU。
- 新增 `assets/scripts/thirdparty/QingRegCryptoLib.js`（noble 打包，42KB）。
- `panelLogin.ts`：注册提交从 XHR 改为 `RegSecureClient.register`，保留验证码重试。
- `GameDef.ts`：新增 `REG_WS_URL`、`REG_SERVER_PUBKEY`。
- 原生安全随机数：
  - Android `QingDeviceBridge.RandomHex(int)`（SecureRandom）；
  - iOS `QingDeviceBridge RandomHex:`（SecRandomCopyBytes）；
  - `build-templates` 与 `build/jsb-link` 已同步。

## 协议

```
hello(明文 JSON) -> hello_ack(服务端签名) -> auth(HMAC + 设备签名) -> ready
  之后 data 帧：magic(0x51) | ver | epoch(4) | seq(8) | ts(8) | AES-GCM(明文)
  AAD = 头部 22 字节；nonce = epoch || seq（12 字节）
```

- 服务端长期密钥：P-256，客户端内置公钥；hello_ack 用长期私钥签 canonical 串。
- 设备密钥：P-256，注册请求带 `device_pub`；auth 用设备私钥签 `qing-reg-dev|...`。
- PoW：`sha256(pow_seed + nonce)` 前 N 位为 0，默认难度 16。
- 失败：协议/证明错误直接关连接；业务错误用加密帧返回。

## 配置

| 环境变量 | 默认 | 说明 |
|---|---|---|
| `XUAN_REG_WS_ENABLED` | true | 开启 WS 注册 |
| `XUAN_REG_HTTP_ENABLED` | false | 旧 HTTP 注册；过渡期可临时开 |
| `XUAN_REG_INVITATION_REQUIRED` | false | 邀请码是否必填 |
| `XUAN_REG_SERVER_KEY` | 空 | base64(PKCS8) 长期私钥 |
| `XUAN_REG_SERVER_KEY_FILE` | `/www/.xuanmanager/reg_server_key` | 私钥文件，缺失时生成 |
| `XUAN_REG_ATTEST_MODE` | optional | off/optional/required（校验器待接） |
| `XUAN_REG_DEVICE_PUB_LIMIT` | 2 | 单设备窗口内成功注册上限 |
| `XUAN_REG_DEVICE_PUB_WINDOW_HOURS` | 1 | 单设备统计窗口（小时） |
| `XUAN_REG_POW_DIFFICULTY` | 16 | PoW 难度 |

## 部署顺序

1. 构建 Linux 二进制：`GOOS=linux GOARCH=amd64 go build -o xuanmanager ./cmd/xuanmanager`。
2. 启动后自动执行 `080_registration_device.sql`。
3. 首次启动会生成 `/www/.xuanmanager/reg_server_key`，日志打印 `pubkey`；
   把它填到 `GameDef.REG_SERVER_PUBKEY` 并重新构建客户端（不要依赖正式包的 TOFU）。
4. 旧 HTTP 注册已关闭（410）；如需临时回退，把 `XUAN_REG_HTTP_ENABLED` 设 true 后重启。
5. Creator 打开项目，导入新增 `.ts`/`.js` 生成 meta，再构建/热更。

## 正式服部署记录（2026-12-13 17:36）

- 二进制：`/www/.xuanmanager/bin/xuanmanager`，md5 `9e65ee72f44f9e0834d8694673366e0b`。
- 备份：`backups/xuanmanager.bak-regsecure-20261213-173633`、`runtime.env.bak-regsecure-20261213-173633`、`backups/reg_server_key.bak-regsecure-20261213-173633`。
- 迁移：`080_registration_device.sql` 已应用，`mgr_registration_device` 已建。
- 公钥：`BN4P2jKiX5sbwh4eUMUI4wbxqVoc+NxzBlBsy22C3VKuCJNTvwnif0X8JQm41uqBfJTETZ/hNMfiH0FUq2Wy36w=`，已写入 `GameDef.REG_SERVER_PUBKEY`。
- 环境：`XUAN_REG_WS_ENABLED=true`、`XUAN_REG_HTTP_ENABLED=false`（单轨，旧 HTTP 已关闭）、`XUAN_REG_ATTEST_MODE=optional`、`XUAN_REG_DEVICE_PUB_LIMIT=2`、`XUAN_REG_DEVICE_PUB_WINDOW_HOURS=1`、`XUAN_REG_POW_DIFFICULTY=16`。
- 验证：经高防 `GET /api/game/reg-server-key` 200；WS hello→auth→ready 成功（trust=0，pow_diff=16）；HTTP POST 返回 410 CLIENT_UPGRADE_REQUIRED；8891 健康 200；28800 manifest 200。
- 回滚：`stop.sh` → 恢复 `backups/...` 二进制与 `runtime.env` → `start.sh`。

## 验证

- `cd XuanManager/server && go test ./...` 全绿。
- `npx -p typescript tsc --noEmit ... assets/scripts/logic/RegSecure.ts` 无错误。
- Node 冒烟：noble ECDH 共享密钥一致、AES-GCM 往返、ECDSA compact 签名可验。
- WS 全链路 Go 测试：hello/auth/ready + 加密注册帧 + 结果解密。

## 未完成

- **attestation 校验器**：Android Key Attestation 证书链/字段、iOS App Attest 回执尚未实现；
  `XUAN_REG_ATTEST_MODE=required` 目前会拒绝所有注册，正式上线前保持 `optional`。
- Cocos Creator 实际导入/构建/真机联调（本次未启动编辑器）。
- 生产部署与灰度（未动正式服）。
- 热更新改造（下一阶段）。

## 2026-12-13 17:45 第二次注册报 exportKey

- 现象：首次注册成功（x000001，registrationId 5816）；第二次 `Failed to execute exportKey ... key is not extractable`。
- 原因：从 localStorage 载入 JWK 后，公钥以 extractable=false 导入，随后又 `exportKey("raw")`。
- 修复：公钥 import 改为 extractable=true（公钥非秘密），私钥仍不可导出；错误提示改为中文。
- 临时：设备配额已改为后台可配，默认 2 个 / 1 小时。

## 2026-12-13 17:52 单设备注册频率后台可配

- 默认 2 个 / 1 小时；后台「注册防护」页新增「单设备注册频率」。
- 存储键：`registration.device_limit`、`registration.device_window_hours`；API 字段 `registrationDeviceLimit`、`registrationDeviceWindowHours`。
- 范围：数量 1..1000、窗口 1..168 小时；按 `mgr_registration_event` 的 `device_key` 统计窗口内 `ok` 数。
- 已部署后端与后台前端；HTTP 注册仍 410。

## 2026-12-13 18:08 L1 稳定设备 + L2 后台配置

- L1：`mgr_registration_event` 新增 `stable_key`（迁移 081），按 iOS Keychain UUID / Android SSAID 统计；默认 2 个 / 1 小时，后台可配。只保留这一个设备配额设置；拿不到稳定号时才退回设备公钥。
- 客户端注册前始终调用 `DeviceIdentityManager.prepare()`，无论是否开防盗号都上报 `deviceId/devicePlatform/deviceVersion`。
- L2 配置键：`registration.attest_mode`（off/observe/enforce/high_risk）、`registration.attest_platforms`、`registration.attest_fallback`、`registration.attest_rollout`。
- 后台「注册防护」只保留一个「单设备注册频率」（按稳定设备号统计）和「设备证明（硬件级）」，全中文；校验器未就绪时强制/高风险不可选，后端也拒绝保存。
- 观察模式：客户端没有 attestation 时静默放行，不刷日志；有证明才校验。
- fallback=受限账号时 `mgr_registration_device.restricted=1`，供后续提现/大额接口限制。
- 已部署二进制 md5 `9a26264e6427e8cac61f8c5ab07e5fe9` 与后台前端；迁移 081 已应用。

## 2026-12-13 18:45 安卓 L2 代码落地（观察模式）

- 新增 `internal/regattest`：内置 Google 根证书，校验 Android Key Attestation 的证书链、challenge、安全级别、启动状态、包名/签名摘要；合成证书链单测通过。
- 协议：`Hello` 增加 `device_id`，challenge = SHA256(sid|snonce|device_id|device_pub|platform|build)；`Auth` 增加 `attest`；hello 与注册帧的 device_id/platform 必须一致。
- 安卓原生：`QingDeviceBridge.GenerateAttestation(challengeHex)` 生成 Keystore 证明并返回证书链 JSON。
- 客户端：`RegSecure.ts` 只在 Android 调用原生证明；iOS/Web 不参与 L2；后台生效端默认只勾安卓。
- 服务端配置：后台「设备证明」里的安卓包名/签名证书；环境变量仅兜底。
- 当前模式 observe；后台白名单有效后可直接切强制，无需改环境变量。
- 第三方签名必须把实际 APK 签名证书 SHA-256 填入 `XUAN_REG_ANDROID_SIGNATURE_SHA256`；包名按实际 `applicationId`。
- 已部署二进制 md5 `e154f697ab8657275a7b9db3ce5335f2` 与后台前端。

## 2026-12-13 18:52 安卓白名单后台可配

- 后台「设备证明（硬件级）」新增：安卓包名、安卓签名证书 SHA-256，逗号分隔，保存立即生效，无需重启。
- 存储键：`registration.android_package_names`、`registration.android_signature_sha256`。
- 服务端改为动态校验器：按当前配置缓存，后台保存后下一次请求自动重建；同时保留环境变量兜底。
- 当前值：`com.fireball.qing`、`3362fb284319a3d59681d9c54a230498baf899b3d3236ad3e597b02aa046bcbe`（与 release APK 一致，debug 包证书不同）。
- 模式仍为 `observe`；白名单有效后后台可切“强制”，但建议先用新 release 包验证日志。
- 已部署二进制 md5 `1abc27002378b9f777b3a96b8a15b972` 与后台前端。

## 2026-12-13 19:10 原生注册核心（进行中）

- 新增 `native/regcore/`：协议会话、SHA-256/HMAC/HKDF/base64、可移植 AES-256-GCM、iOS Security ECDH、安卓 Conscrypt ECDH。
- AES-GCM 已与 Go `cipher.NewGCM` 对拍一致；iOS/安卓平台原语编译通过；可移植部分语法检查通过。
- 服务端协议升级 v2：Hello 增加 `proof = HMAC(client_secret, build|platform|device_id|device_pub|cnonce|cpub)`；v1 仍兼容。
- 新增配置 `registration.client_secrets` / `XUAN_REG_CLIENT_SECRETS`；仅 `enforce`/`high_risk` 模式强制。
- 新增 `tools/generate_reg_secret.py`：生成 32 字节构建密钥并输出注入参数。
- 已部署服务端 md5 `3407fd1f995a8087bc2c5c510fb552ed`；v1 客户端握手仍正常。
- 未完成：JNI/ObjC 桥、Cocos 原生编译接入、JS 切换到原生核心、后台密钥输入框、真机联调。

## 2026-12-13 19:17 桥接层与 JS 切换（代码完成，未接入构建）

- 新增 `native/regcore/qing_reg_bridge.{h,cpp}`：只暴露 hello/ack/seal/open/reset/ready 六个字符串接口。
- 新增安卓 `QingRegBridge.java`（Keystore 设备密钥 + 签名回调 + Attestation 回调）与 `jni/qing_reg_jni.cpp`（JNI 包装）。
- `RegSecure.ts` 新增 `runNative`：原生可用时走原生；原生返回空时自动回退 JS 路径，保证旧包/网页能注册。
- 原生路径已验证 proof 时服务端跳过 PoW（避免低端机重复计算）。
- 已部署服务端 md5 `4dc4fc3280351cd743d44eb3e0ac70b9`；已生成并写入 `registration.client_secrets`（前 12 位 `98d1722acb27`），模式 observe。
- **未完成**：CMakeLists/Xcode 未把 regcore 编进 APK/IPA；Java 未在 AppActivity 初始化；iOS 桥未写。因此当前真机仍走 JS 回退路径。
- 构建注入：密钥由 `tools/generate_reg_secret.py` 生成，写入 `native/regcore/qing_reg_secret.h`（混淆存储）并同步后台；**明文不入库、不入文档**。

## 2026-12-13 19:25 原生接入构建（Android.mk / Xcode）

- 安卓：`app/jni/Android.mk` 增加 `qingregcore` 独立模块（regcore/*.cpp + jni），`AppActivity` 调用 `QingRegBridge.initialize(this)`。
- iOS：新增 `QingRegBridge.h/.mm`（Keychain 设备密钥 + ECDSA 签名 + 调 C++ 核心），pbxproj 已加 7 个源文件与 3 个头文件，`plutil -lint` 通过。
- 密钥注入：`regcore/qing_reg_secret.h` 写死本次构建密钥；`qing_reg_core.cpp` 未定义 `QING_CLIENT_SECRET` 时包含该头。
- 已自测：`qing_reg_has_secret()` 返回 1（密钥注入生效）；AES-GCM 与 Go 对拍一致。
- 同步位置：`build/` 与 `build-templates/` 两份工程都已改，Creator 重新构建后仍保留。
- **仍需**：用 Android Studio / Xcode 各编译一次，确认 `libqingregcore.so` 与 iOS 源文件参与编译；首次真机注册看服务端 observe 日志。

## 2026-12-14 00:15 真机注册打通（安卓 release 包）

整条链路已在真机 `daf6fdbf`（arm64-v8a）跑通，服务端记录
`registration completed loginName=X0000033 registrationId=5819`。

### 阻塞过的问题与修法（按发现顺序）

1. **帧版本字节不一致**：服务端 `crypto.go` 的 `OpenFrame` 要求 `frame[1] == Version`（=2），
   而客户端 `RegSecure.ts` 写死 `PROTOCOL_VERSION = 1`，导致 `frame rejected: bad frame`。
   已改为 2，握手、auth、帧头三处共用同一常量。
2. **回帧解密失败（掩盖最久的一个）**：`parseFrame` 返回 `body: frame.subarray(22)`，
   byteOffset 非 4 字节对齐，noble 的 GCM 实现解密抛错；`iv = header.subarray(2,14)` 同样不对齐。
   已改为 `slice` 复制，并在 `sealWithKey`/`openWithKey` 里统一 `Uint8Array.from` 复制。
3. **错误文案覆盖真实原因**：`panelLogin` 只要 `networkError === true` 就显示
   「无法连接注册服务器」，把 BAD_FRAME/REPLAY 全盖掉，导致多轮误判成网络问题。
   现已只在 `NETWORK/TIMEOUT/DISCONNECTED` 时用网络文案，其余保留服务端 message；
   回帧解析失败会打 `[注册] 服务端回帧解析失败: <原因>`。
4. **注册锁可能卡死**：滑块取消/加载失败/网络返回时 `_registerSubmitting` 曾未复位。
   已引入提交编号 `_registerAttempt` + `resetRegistration()`/`registrationActive()`，
   取消、超时、失败、关闭面板都会复位并作废过期回调。
5. **滑块按偏就「拖完没反应」**：拖动监听只绑在 50px 宽的滑块本体上，
   按在轨道空白处时 `dragging` 一直为 false，松手由遮罩兜底 `close(null)` 直接关闭，
   表现为拖完无反应、重点一次又正常。已把 START/MOVE/END/CANCEL 移到整条 `track`，
   并支持「按哪儿滑块跳到哪儿」；重复弹码前销毁旧遮罩。

### 诊断手段（已上线，定位结束后应收敛）

1. 服务端 `auth` 失败细分错误码：version / account / time / hmac / device sig。
2. 服务端 `registration ws payload invalid` 打印 JSON 字段类型错误。
3. 服务端 `auth rejected` 附 `debug=shared_sha=… key_sha=…`（仅指纹前 4 字节）。
4. 客户端 logcat `QingRegShared`/`QingRegKey` 密钥指纹与 `[注册]` 分支日志。

### 仍未完成

1. `registration attestation observe failed: attestation: bad format`：
   安卓 L2 证明格式与服务端解析不一致，当前 observe 模式只记录不拦截；修好前后台无法切「强制」。
2. 服务端为定位保留的「双 salt 兼容」分支与调试日志需要收敛。
3. 原生 `libqingregcore`（已并入 `libcocos2djs.so`）本次未启用，
   客户端 `NATIVE_REG_DISABLED = true` 走 JS 路径；原生成熟后再开。
4. `EditBox2.ts` 已移除会打印明文输入内容的 `编辑中` 日志。

## 风险

- 设备公钥目前是软件密钥（localStorage/JS），清数据/换设备可重置配额；
  真正防批量仍需 attestation。
- HTTP 默认关闭会让旧客户端注册失败；部署时必须先确认新客户端已发布。
- 客户端 `REG_SERVER_PUBKEY` 为空时走 TOFU，首连可被中间人；正式包必须内置。
- `QingRegCryptoLib.js` 依赖 Creator 导入生成 meta；未导入时原生会提示缺少密码学后端。
## 2026-12-14 00:40 加固四项（proof / 签名 / 反调试 / 指纹）

针对「能照协议复刻客户端」的缺口，补齐四项。传输加密本身未改动。

### 1. 构建密钥证明（proof）真正可用

- 新增 `qing_reg_proof_hmac(transcript, out32)`（core）与 `qing_bridge_proof(...)`（bridge），
  构建密钥只在原生还原，JS 拿不到 secret。
- 新增 JNI `nativeProof` / Java `QingRegBridge.Proof(...)` / iOS
  `+proof:platform:deviceId:devicePub:cnonce:cpub:` / JS `computeClientProof()`，
  hello 里带 `proof`。
- 原文与服务端 `CanonicalClientProof` 一致：`build|platform|device_id|device_pub|cnonce|cpub`，输出 base64。
- `libraryLoaded` 改为用 `nativeReady()` 真实探测，避免符号被裁剪后仍报「已加载」。

### 2. 签名完整性校验（唯一的硬约束）

- `QingGuard.signatureSha256()` 读 APK 签名证书 SHA-256，hello 上报 `sig`。
- 服务端 `clientSignatureAllowed()` 与 `registration.android_signature_sha256` 白名单比对；
  未配置白名单不拦，配置后按 `attest_mode`：observe 只记录，enforce 直接拒绝。
- 改包必然重签 → 摘要必然变化，这是客户端无法伪造的证据。

### 3. 反调试 / 注入检测

- `QingGuard.runtimeCheck()`：`Debug.isDebuggerConnected` + `/proc/self/status` 的 TracerPid +
  `/proc/self/maps` 里的 frida / gum-js-loop / gadget / xposed / lsposed。
- 注册前调用，命中则 `ENV_RISK` 中止，不进入协议。

### 4. 多因子设备指纹（风控信号，不作主键）

- `QingGuard.hardwareFingerprint()`：Build 字段 + 屏幕 + CPU 核数 + ABI + 传感器数量 + SSAID，
  组合后 SHA-256，hello 上报 `fp`。
- 服务端只记前 12 位（`registration ws fingerprint`），用于聚合「同一台机器换密钥反复注册」。
- 不并入设备配额主键：系统升级会改变部分字段，拿来当主键会让配额被意外重置。

### 验证状态

- TS / iOS 四个原生文件 / Java / Go 编译与单元测试均通过。
- **未做真机验证**：需要重新构建 APK/IPA 后看服务端日志出现
  `proof=true` 与匹配的 `sig`，再考虑把 `attest_mode` 切 `enforce`。
- 顺序要求：先确认 proof 与签名都能通过，再切强制，否则注册会全部失败。
## 2026-12-14 00:45 指纹聚合风控 + L2 证明诊断

### 指纹聚合（封死「换密钥对 = 换设备」）

- 迁移 `082_registration_fingerprint.sql`：`mgr_registration_device` 新增 `fp_key` + `idx_fp_time`。
- `ensureRegistrationDeviceWithFingerprint` 写入指纹（空值不覆盖已有值）。
- `registrationFingerprintAllowed` 统计窗口内同指纹的设备行数，达上限返回 `FINGERPRINT_RATE_LIMIT`。
- 配置：后台 `registration.fingerprint_limit` / `registration.fingerprint_window_hours`，
  env 兜底 `XUAN_REG_FINGERPRINT_LIMIT` / `XUAN_REG_FINGERPRINT_HOURS`；
  **默认 0 = 不限制**，需要显式开启（建议 24 小时内 3 台）。
- 空指纹（旧包 / iOS）直接放行，避免挡住未升级客户端。

### L2 证明诊断

- 证书链解析失败细分为 `chain base64` / `chain x509`，日志直接指出步骤。
- observe 失败时记录 `attest_len` 与 `attest_head`（前 64 字符），可判断是空、被截断还是格式错。
- 原生 attest 缓冲由 8KB 提到 64KB（证书链常见 5–8KB，旧值可能截断）。
- 仍未定位根因：需要真机注册一次，看 `attest_len` 与 `attest_head` 才能确定。

### 部署

- 正式服二进制 md5 `114c82b9fe624e3b63b3dfc70761c1a8`，健康检查通过，
  启动时自动执行 082 迁移。
- 全服日注册上限 `XUAN_REG_GLOBAL_DAILY` 仍为 0（不限），未擅自改动。
## 2026-12-14 01:12 注册链路全通（含密钥混淆 bug 修正）

### 决定性 bug：构建密钥还原方向写反

`qing_reg_secret.h` 按 `obf[i] = raw[(i + R) % N] ^ MASK` 生成，但 `qing_build_secret()`
用 `(i + R) % N` 还原，实际应为 `(i - R + N) % N`。正向还原导致密钥整体错位 2R = 14 字节：

| 对象 | sha256 指纹 |
|---|---|
| 原始明文密钥 `98d1722a…` | `a1c9c8ded956…`（服务端配置的就是这把） |
| 修复前还原结果 | `0cb638d2cccc…` |
| 修复后还原结果 | `a1c9c8ded956…` ✅ |

因为 `qing_reg_has_secret()` 只检查长度，这个 bug 一直表现为「密钥已注入但 proof 永远 false」，
即使启用原生路径也无法通过。已修正 `native/regcore/qing_reg_core.cpp` 并同步 4 份工程副本。

### 顺带修正

1. `hmacEqual` 自研比较替换为标准库 `crypto/hmac.Equal`（常量时间，消除隐患）。
2. `QingRegBridge` 的 `libraryLoaded` 改为 `nativeReady()` 真实探测，并新增按名字导出的
   `Java_..._nativeProof` 备用入口，避免 `RegisterNatives` 失败时静默。
3. `qing_reg_portable.cpp` 中 `const char *q = """` 曾被整体重写时吞掉反斜杠，导致编译失败；已修复。
4. iOS 侧 `qing_reg_crypto.h` / `qing_reg_secret.h` 未同步，补齐（否则 iOS 编译报未声明标识符）。

### 真机验证结果（安卓 release，01:09）

```
registration ws hello ok   proof=true   sig=3362FB284319   secrets=1
registration ws fingerprint fp=6CAB2D7AC5A8  proof=true  sig=3362FB284319
registration ws auth ok    device=560f09b4163a
registration attestation observe failed  attest_len=4812
registration ws stable limited  code=STABLE_DEVICE_RATE_LIMIT  limit=2  window=1h
```

- proof / sig / fp 三项加固全部生效。
- 提示「注册过于频繁」是 `STABLE_DEVICE_RATE_LIMIT`（同设备 1 小时 2 次），防护正常；
  该检查在 proof/attestation 之后，不影响它们出日志。

### L2 attestation 结论：设备不支持，非代码问题

`attest_len=4812`，头部与尾部均完整（`…NVTzk"]}`），证书链能验签，
但叶子证书里没有 Key Attestation 扩展（OID `1.3.6.1.4.1.11129.2.1.17`）。
这台小米 ROM 不提供证明扩展。已新增 `ErrAttestationUnsupported` 与「格式错误」区分，
enforce 时按 `attest_fallback` 走 `restricted`（标记受限但放行）或 `reject`。

### 已清理的临时诊断

为定位问题临时加过 `secret_fp` / `proof_debug`（密钥指纹）、`attest_head` / `attest_tail`
（证书链片段）、`proof_in_len`、`helloProofLen`、`secretFingerprint`、`ProofDebug`、
`cmd/proofcheck`。验证通过后全部移除，只保留无敏感信息的 `proof` 布尔值、
`sig`/`fp` 前 12 位短哈希与 `attest_len`。

清理后服务端 md5 `f1707a78261835c28c0db1abd1bf1f0b`，健康检查通过。

### 仍待处理

1. 设备配额（同设备 1 小时 2 次）需要等窗口过期或后台调大，才能完整回归注册落库。
2. `attest_mode` 仍是 observe；切 enforce 需先确认线上包 `proof=true` 覆盖率。
3. 全服日注册上限 `XUAN_REG_GLOBAL_DAILY` 仍为 0（不限），未擅自改动。
4. iOS 尚无签名白名单校验（需 App Attest 或自带证书校验）。
## 2026-12-14 10:40 密钥混淆加强（两端同时生效）

### 为什么一次改动就够

`qing_reg_secret.h` 与 `qing_reg_core.cpp` 在 native / build / build-templates 三处 md5 完全一致，
安卓和 iOS 编译的是同一批源文件（只有 `qing_reg_platform_*.mm` 不同），
所以加强算法层混淆两端自动生效，不需要分别维护。

### 旧实现的弱点

```c
#define QING_SECRET_MASK 0x5a
#define QING_SECRET_ROTATE 7
static const uint8_t QING_SECRET_OBF[32] = {...};   // 一个连续 32 字节数组
```

逆向者 `objdump -s -j .rodata` 看到一个数组 + 一行 `^ 0x5a` + 取模，几十分钟可还原。

### 新实现

| 手段 | 说明 |
|---|---|
| 4 段打包整数 | `QS_WORD[4]` 是 `uint64_t`，不是字节数组；按字节拆需要理解大小端 |
| 每字节独立掩码 | `QS_MASK[32]` 每个字节不同，且按 `^0x5A` 再存一层 |
| 位旋转 | 还原时 `rotl(v,3)`，与掩码共同构成两条变换 |
| 减基值 | 每字节再减 `(0x3c + i)`，与索引绑定 |
| 滚动校验 | `sum = sum*131 + v`，与 `QS_CHECK_SUM` 比对；任一字节错就返回空 |

`qing_reg_has_secret()` 改为**真实还原并校验**，不再只看长度——
混淆写错会直接返回 0，避免「编译成功但静默上线」再次发生。

### 调试中踩到的两个坑

1. 第一版还原多异或了一次 `0x5A`（`QS_MASK` 存的已是 `mask^0x5A`），导致 `has_secret=0`。
2. 生成脚本首版没有内联往返验证，写出过无法还原的头文件。

现在 `tools/generate_reg_secret.py` 内置两道验证（还原往返 + 打包解包），
任一失败直接退出，不写文件；默认只打印密钥不覆盖头文件，加 `--write` 才写 5 份副本。

### 验证结果

```
C++ 还原 → has_secret=1
proof HMAC("8.0.0|android|dev1|pub1|nonce1|cpub1")
  = sybgvpBKi0oWLXhG8x/jobmA+iyC/wFffFYPgXazxqU=
期望值（服务端算法）
  = sybgvpBKi0oWLXhG8x/jobmA+iyC/wFffFYPgXazxqU=    ✅ 完全一致
密钥指纹仍是 a1c9c8ded956（密钥值未变，后台无需重新配置）
```

两端编译验证：安卓 NDK 5 个源文件 + iOS 4 个源文件全部通过；
旧宏 `QING_SECRET_OBF/MASK/ROTATE/LEN` 残留为 0。

### 顺带清理的明文暴露面

| 位置 | 处理 |
|---|---|
| `app/jni/regcore/*`（废弃独立模块，含明文头） | 整目录删除 |
| 交接文档第 169 行的完整明文 | 改为流程说明 |
| `/tmp` 下 13 个含明文或还原逻辑的临时脚本 | 全部删除 |

复检：仓库内已无完整明文；文档仅保留前 8–12 位指纹用于追溯。

### 仍需你操作

重新构建客户端后，服务端应仍显示 `proof=true`。
若显示 `false`，说明构建没有用上新的 `qing_reg_secret.h`（检查是否被 Creator 覆盖）。
## 2026-12-14 10:45 真机验证：加强混淆后注册成功

安卓 release 包（md5 `85bacf7e1862ad846fa511724182ce68`）真机注册通过：

```
10:45:03  hello ok    proof=true  sig=3362FB284319  secrets=1  require=true
10:45:03  fingerprint fp=6CAB2D7AC5A8  proof=true
10:45:03  auth ok     device=560f09b4163a
10:45:04  frame received 543 bytes
10:45:04  registration completed  loginName=L000001  registrationId=5823
```

关键确认点：

1. `proof=true` 且 `require=true` —— 强制模式下新混淆能正确算出证明；
2. 客户端 logcat `native ready=true` —— 新混淆的还原与滚动校验在真机通过
   （若校验失败，`has_secret()` 会返回 0，`libraryLoaded` 变 false）；
3. 旧格式特征 `QING_SECRET_MASK` 在 APK 的 so 里已为 0，说明旧混淆彻底移除。

至此安卓侧四项加固全部在真机闭环：传输加密、构建密钥证明、签名完整性、多因子指纹，
外加设备配额（6/1h）、全服日上限（300）、滑动验证、反调试。

### 本次交付后仍开放的三项

1. iOS 尚未验证（本机 Xcode 缺 iOS 26.5 平台组件，无法完整编译）；
   iOS 与安卓共用同一份 regcore 源与混淆头，逻辑上等价，但需真机构建确认。
2. 密钥轮换：因早期明文曾出现在文档/磁盘/对话中，建议下次发版时轮换；
   后台「客户端构建密钥」已支持多把并存，可平滑过渡。
3. 编译层加固（`-Os -flto`、去调试段）尚未做，收益低于算法层。
## 2026-12-14 11:05 协议 v3：服务端下发一次性盐（根治静态密钥）

### 动机

v2 的 proof 用静态构建密钥：一旦从 so 提取，攻击者可离线批量算证明。

### 方案（A'：复用 hello_ack，不增加往返）

```
客户端 → hello(v3)            不带 proof
服务端 → hello_ack            下发 salt(64 hex) + salt_expire，且签名覆盖两者
客户端 → auth                 带 proof = HMAC(secret, qing-reg-proof-v3|salt|build|platform|device_id|device_pub|cnonce|cpub)
服务端   校验 salt 未过期 + 未使用 + proof 正确 → 一次性消费
```

### 服务端改动

| 文件 | 改动 |
|---|---|
| `regsecure/protocol.go` | `Version = 3` / `LegacyVersion = 2`；`HelloAck.Salt/SaltExpire`；`Auth.Proof`；`CanonicalClientProofV3`；`CanonicalServerSig` 在 v3 追加盐与过期时间；新增 `ErrAuthSalt/SaltExpire/Proof` |
| `regsecure/session.go` | 会话保存 `salt/saltExpire/saltUsed/cpubB64`；`HandleHello` 在 v3 生成盐（必须在签名前，否则客户端无法校验盐）；`HandleAuth` 先校验盐再校验 proof，成功后置 `saltUsed` |
| `api/registration_guard.go` | 新增 `saltGate`：按设备号限流盐发放（30 次/小时） |
| `api/registration_ws.go` | hello 后按 `v>=3` 与 `device_id` 限流，避免只建连接刷盐 |

### 客户端改动

| 层 | 改动 |
|---|---|
| C++ core | 会话保存 `build/platform/device_id/device_pub_b64/cpub_b64`；`handle_ack` 先取盐再算 proof；`process_ack` 新增 `client_proof_b64` 参数并输出到 auth |
| C++ portable | 新增 `qing_ack_salt`、`qing_build_client_proof`；hello 改为 `v:3` 且去掉静态 proof |
| bridge/JNI/Java/iOS | `proof` 系列方法统一加 `salt` 首参（7 个参数） |
| JS | `PROTOCOL_VERSION = 3`；hello 不带 proof；校验服务端签名时追加 salt/salt_expire；auth 带 proof，为空则中止 |

### 端到端验证（真服，md5 `029961e41d998bfd170337288476d48b`）

```
STEP ack v=3 salt=64
STEP sending auth with v3 proof
RESULT=ready trust=0
服务端：registration ws auth ok  device=2d6bec228154
```

错误证明（随机 32 字节）被拒：

```
服务端：registration ws auth rejected  error=regsecure: client proof invalid
```

原生 v3 证明与 Python（服务端算法）逐字节一致：
`hmv0fFsqAE4zZgMqXcHVrRFtKfiiNv+bKzAvLKCjuFs=`。

两种混淆头还原出的密钥指纹均为 `a1c9c8ded956`，说明加强混淆没有改变密钥值。

### 安全属性变化

| 攻击者 | v2 | v3 |
|---|---|---|
| 无 secret | 挡死 | 挡死 |
| 提取 secret，**离线**批量 | **能** | **不能**：每次必须在 120 秒内领盐 |
| 提取 secret + 在线脚本 | 能 | 能，但受「单设备 30 次/小时领盐 + 设备/指纹/IP/全服配额」 |
| 真机农场 + 官方包 | 能 | 能（固有限制） |

### 仍需你操作

1. **重新构建客户端**（原生 + JS 都改了），真机注册确认 `auth ok`；
2. 旧 v2 客户端仍可用（`LegacyVersion = 2`），但走静态 proof，建议下一个版本淘汰；
3. `salt_proof` 没做开关：v3 一律强制，因为服务端按 `hello.V` 分流，不需要灰度。
## 2026-12-14 11:23 v3 盐证明真机闭环

安卓 release（md5 `dd357538f93d61d20f3fed67b569d8bd`）真机注册成功：

```
11:23:00  hello ok     proof=false   ← v3 的 hello 不带 proof，正常
11:23:00  fingerprint  fp=6CAB2D7AC5A8
11:23:01  auth ok      device=560f09b4163a     ← 盐证明通过
11:23:01  frame received 541 bytes
11:23:01  registration completed  loginName=M000003  registrationId=5824
```

### 排查过程中真正卡住的点：JNI 源文件被旧版覆盖

现象：`No implementation found for nativeProof(String ×7)`，但 `native ready=true`。

根因链：

1. `native/regcore/` 里的 `qing_reg_jni.cpp` 仍是旧版（只有 6 个方法，无 `nativeProof`）；
2. 我先改了工程副本，随后执行「同步原生改动」时用旧的源头覆盖了工程；
3. so 里只剩 `nativeRegister`，没有 `nativeProof`，JVM 按名字也找不到；
4. Java 的 `Proof()` catch 住异常返回空串，JS 判定「无法生成注册证明」。

修复：在**源头** `native/regcore/qing_reg_jni.cpp` 重建三处（`n_proof` 函数、`kMethods` 注册表、`Java_..._nativeProof` 命名导出），
并逐文件核对 8 个原生文件在 native / build / build-templates 三处 md5 一致。

**流程约束**：以后原生改动一律先落 `native/regcore/`，再同步工程，不要反向覆盖。

### 期间还有两个小问题

1. Java 的 `nativeProof` 参数一度只有 6 个（漏了 salt），与 so 的 7 参数不匹配；已同步两份 Java。
2. TS 里新加的 proof 计算引用了 `start()` 的局部变量 `ecdh`，导致 `TS2304`；已改为外层 `cpubB64`。

### 仍未解决：滑块偶发「滑了没反应」

用户反馈连续几次拖动后没有反应，日志里只看到一次 hello（即只有一次真正发起注册）。
当前滑块已有「整条轨道可拖」「取消后复位」，但缺少内部日志，无法判断卡在哪一步。
计划加三条日志：拖动开始、松手（含 offset）、关闭原因（取消/超时/无位移）。
## 2026-12-14 11:52 iOS 编译验证通过

### 阻塞原因（两个，都不是代码逻辑）

1. **Xcode 26.5 缺 iOS 平台组件**：`ibtool` 报 `iOS 26.5 Platform Not Installed`。
   已由用户下载安装（模拟器 runtime 出现 iOS 26.5）。
2. **`qing_reg_platform_apple.mm` 工程副本是旧版**：缺 `qing_debug_log`，
   链接报 `Undefined symbols: qing_debug_log(char const*, char const*)`。
   源头 `native/regcore/qing_reg_platform_apple.mm` 有该实现，同步过去即可。

顺带发现：Xcode 增量编译会复用旧 `.o`，改了头文件后仍可能用错签名。
本次用 `-derivedDataPath /tmp/qing-ios-dd2` 干净目录全量编译才暴露真实状态。

### 编译结果

```
xcodebuild -project 8L.xcodeproj -scheme 8L-mobile -configuration Debug \
  -sdk iphoneos -derivedDataPath /tmp/qing-ios-dd2 \
  CODE_SIGNING_ALLOWED=NO CODE_SIGNING_REQUIRED=NO build
→ ** BUILD SUCCEEDED **
```

产物：`8L-mobile.app/8L-mobile`，34MB，arm64。

### 产物核验

| 检查 | 结果 |
|---|---|
| `qing_bridge_proof` / `qing_reg_proof_hmac` / `qing_reg_handle_ack` 符号 | ✅ 3 个都在 |
| `QingRegBridge` 符号 | ✅ 16 处 |
| v3 协议标识 `qing-reg-proof-v3` | ✅ |
| 明文密钥 `98d1722a` | ✅ 0（混淆生效） |

### 一致性约束（已记录）

九个原生文件（core/portable/aesgcm/bridge/jni/platform_apple/secret/两个头）
在 `native/regcore`、`build/.../proj.ios_mac/regcore`、`build-templates/.../proj.ios_mac/regcore`
三处 md5 必须一致；本次已全部核对通过。

**仍未做**：iOS 真机注册验证（需要用户的第三方签名流程 + 真机），
以及 `NATIVE_REG_DISABLED` 仍为 true（JS 路径），iOS 与安卓同样走 JS 路径。
