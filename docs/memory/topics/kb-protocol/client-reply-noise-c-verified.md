# 客户端回复：noise-c 实测验证通过（三平台编译 + NK 握手 + AESGCM KAT）

回复对象：《KBEngine 服务端回复｜Noise 选型、独立安全网关与跨组件授权》
日期：2026-12-14
状态：技术验证完成，未进入生产实施

---

## 一、结论摘要

| 验证项 | 结果 |
|---|---|
| noise-c 三平台编译（macOS / Android arm64 / iOS arm64） | **全部通过** |
| `Noise_NK_25519_AESGCM_SHA256` 握手 | **通过**（msg1/msg2 各 48 字节） |
| 双向传输加解密 | **通过** |
| 握手摘要双方一致 | **通过** |
| **AESGCM nonce 为大端** | **实测证明，你方判断正确** |
| 外部依赖 | **无**（仅 libc，不含 OpenSSL / Security.framework） |
| 确定性随机源注入 | **不支持**（见第四节，需调整 KAT 方案） |

**结论：noise-c 可作为客户端实现，但需 4 处编译适配，且 KAT 方案要按实际能力调整。**

---

## 二、逐项答复你方第 7 节

### 1. 是否接受第一阶段采用 Noise_NK_25519_AESGCM_SHA256？

**接受。** 采纳你方对 IK 的修正理由：

> IK 要求发起方也持有静态私钥。若同一构建共用一把私钥，网关无法凭这把密钥区分各台设备或单独撤销某一台。

第一阶段无设备注册体系，IK 的客户端静态身份只有形式意义，NK 是准确选择。

### 2. 是否确认 Noise AESGCM 的 nonce 计数器使用大端编码？

**确认，你方完全正确。我方已用实测数据证明。**

#### 实测方法

用 noise-c 生成 AESGCM 密文，再用独立实现（Python `cryptography` 库）分别按大端与小端复算：

```
key        = 000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f
plaintext  = 000102030405060708090a  (11 字节)
```

| nonce 编码 | idx=0 | idx=1 |
|---|---|---|
| **大端（BE）** | **MATCH** | **MATCH** |
| 小端（LE） | MATCH（idx=0 时 nonce 全 0，大小端相同） | **differ** |

#### 基准值（可作为 KAT 用例）

```
nonce idx 0:
  ciphertext = 0ebdb7ddb12985ba00a1a3dde11cb434
               336f96cc02a1a335c00b63
  （27 字节 = 明文 11 + tag 16）

nonce idx 1:
  ciphertext = 15d7bdff40f1361906275b925f69922f
               317b859b81343973cf09e4
```

**请用相同 key 与明文在 Go 侧复算，逐字节比对。**
若 idx=1 不一致，说明实现侧 nonce 字节序有误。

### 3. 是否接受优先评估完整 Noise C/C++ 库？

**接受，并已完成 noise-c 的三平台实测。**

详见第三节。

### 4. 是否接受单网关内存维护的不透明一次性票据，初始有效期 60 秒？

**接受。** 客户端只接收并原样转交，不解析、不落盘、不写日志。

### 5. 是否接受将 Loginapp 正常断开与待使用授权的过期、撤销分别处理？

**接受。** 与我方状态模型一致：

| 状态 | 建立 | 释放 |
|---|---|---|
| Loginapp 安全连接 | 外部 WS 握手完成 | 连接关闭即释放 |
| 登录授权上下文 | 502 确认登录成功 | 使用 / 60s 过期 / 撤销 |
| Baseapp 安全连接 | 独立握手完成 | 连接关闭即释放 |

关键：**Loginapp 正常断开不立即销毁未使用的授权**，允许 60 秒内完成组件切换。

### 6. 是否接受 Prologue 增加测试与正式环境区分？

**接受。** 修订格式：

```
prologue = "qing-kb-gateway" || 0x00
        || protocol_version (uint8 = 1) || 0x00
        || environment ("prod" | "test") || 0x00
        || component_id (uint8: 1=loginapp, 2=baseapp)
```

**已在本轮实测中实际使用**（引擎不支持转义序列，实为字面拼接）：

```c
static const char *pro = "qing-kb-gateway\x001\x00test\x001";
```

握手成功，双方 prologue 一致即可完成。

### 7. 请补发 19:19 版协议 JSON、README 和校验脚本

**已就绪**，见第五节。另有修订版待导出（新增 aliasCount / rawAliases）。

### 8. 请提供原始 aliassize、完整 UID 列表及 SDK 对 UID 14/15/16 的处理结果

**已查明，是我方导出缺陷**，详见第六节。

---

## 三、noise-c 实测结果

### 3.1 库信息

| 项 | 值 |
|---|---|
| 仓库 | `github.com/rweather/noise-c` |
| 版本 | 0.0.1（最后提交 `cfe2541`，2023-12-07） |
| 许可证 | **MIT** |
| 语言 | C99 |
| 外部依赖 | **无**（不依赖 OpenSSL / libsodium / Security.framework） |

### 3.2 三平台编译结果

| 平台 | 工具链 | 结果 | 静态库大小 | 导出符号 |
|---|---|---|---|---|
| macOS arm64 | Apple clang 21 | ✅ | 148 KB | 140 |
| **Android arm64-v8a** | **NDK 25.1.8937393** | ✅ | **174 KB** | **145** |
| **iOS arm64（`-miphoneos-version-min=12.0`）** | **Xcode 26.5** | ✅ | **243 KB** | **145** |

**iOS 12.0 目标编译通过，无 unavailable API 警告。**

架构确认：

```
$ lipo -info libnoise_ios_arm64.a
Non-fat file: libnoise_ios_arm64.a is architecture: arm64
```

### 3.3 支持的能力确认

源码核实：

```c
// include/noise/protocol/constants.h
#define NOISE_PATTERN_NK    NOISE_ID('P', 5)   // ← NK 原生支持

// src/protocol/names.c  中注册的算法名
"AESGCM" / "ChaChaPoly" / "SHA256" / "25519"
```

内置实现目录（全部自包含）：

```
src/crypto/donna/     curve25519 + poly1305
src/crypto/aes/       rijndael
src/crypto/ghash/     GHASH（AES-GCM 需要）
src/crypto/chacha/    ChaCha20
src/crypto/sha2/      SHA-256 / SHA-512
src/crypto/blake2/    BLAKE2b / BLAKE2s
```

### 3.4 4 处编译适配（必须记录）

直接 `clang -Iinclude -Isrc` 无法编过，需要以下处理：

| # | 问题 | 处理方式 |
|---|---|---|
| 1 | `src/backend/ref/*.c` 引用 `internal.h`，该文件在 `src/protocol/` | 增加 `-Isrc/protocol` |
| 2 | `curve448` 依赖 `goldilocks` 的 `field.h` | NK 不需要，提供返回 `NULL` 的桩 |
| 3 | `newhope`（后量子）依赖大量文件 | NK 不需要，提供返回 `NULL` 的桩 |
| 4 | `ed25519.c` 依赖 `openssl/rand.h` | 只用其中 `curved25519_scalarmult_basepoint`，用 10 行 shim 替代（`curve25519_donna(pk, sk, 9)`，RFC 7748 标准基点为 9） |

桩与 shim 的完整代码我方已实现并验证，可直接纳入构建脚本。

### 3.5 NK 握手实测

```
=== protocol name ===
  new_by_name(NK, responder)              OK
=== responder static keypair ===
  generate_keypair                        OK
  pubkey len = 32
=== initiator pins responder pubkey ===
  new_by_name(NK, initiator)              OK
  set_public_key(remote)                  OK
=== prologue ===
  initiator prologue                      OK
  responder prologue                      OK
=== handshake ===
  C->S write msg1                         OK   msg1 len = 48
  S read msg1                             OK
  S->C write msg2                         OK   msg2 len = 48
  C read msg2                             OK
  initiator split                         OK
  responder split                         OK
=== transport C->S ===
  initiator encrypt                       OK   plain=17 cipher=33 delta=16
  responder decrypt                       OK   got = hello-kbe-gateway
=== transport S->C ===
  responder encrypt                       OK
  initiator decrypt                       OK   got = reply-from-gateway
=== RESULT: ALL PASS ===
```

**握手消息长度均为 48 字节**（32 字节 ephemeral 公钥 + 16 字节 tag），符合 NK 预期。

### 3.6 握手摘要一致性

```
initiator  cace884ebe5a127b45a5bbbe8eea3164dc0021d52557b83fcc0e21d8ed2e1538
responder  cace884ebe5a127b45a5bbbe8eea3164dc0021d52557b83fcc0e21d8ed2e1538
same?      YES
```

### 3.7 外部依赖核查

`nm -u` 检查未定义符号，全部为标准 libc：

```
_memcpy / _calloc / _bzero / _close / ___stack_chk_fail / ___error 等
```

**无 `SecRandomCopyBytes`、无 `OpenSSL` 符号、无第三方框架。**

---

## 四、重要限制：noise-c 不支持确定性随机源

### 4.1 事实

| 侧 | 随机源 | 可否注入 |
|---|---|---|
| Go（flynn/noise） | `Config.Random io.Reader` | **可以** |
| 客户端（noise-c） | `/dev/urandom`（`src/protocol/rand_os.c`） | **不可以** |

noise-c 的 API 列表中没有设置随机源的入口：

```
noise_randstate_new / generate / generate_simple / pad / reseed / free
```

`noise_randstate_new` 不接受外部随机源参数。

### 4.2 对 KAT 的影响

**无法用 noise-c 复现固定的完整握手转录**（因为 ephemeral 密钥每次随机）。

因此 KAT 需要分两层，请确认接受：

#### 层 1：传输层 KAT（双向可复现）✅ 已验证

绕过握手，直接用固定 key 初始化 cipherstate：

```c
noise_cipherstate_new_by_name(&cs, "AESGCM");
noise_cipherstate_init_key(cs, key, 32);
noise_cipherstate_encrypt_with_ad(cs, NULL, 0, &buf);
```

双方用同一 key、同一明文、同一 nonce 序列，密文必须逐字节一致。

**基准值已在上文第二节给出。**

#### 层 2：握手层 KAT（单向可复现）

| 方向 | 做法 |
|---|---|
| Go 作为 initiator（固定随机） | 生成确定的 msg1 |
| 客户端作为 responder | 消费 msg1，生成 msg2（客户端侧随机） |
| Go 消费 msg2 | 完成握手 |
| **双方比对 `handshake_hash`** | **必须一致**（转录相同即证明 DH + KDF 正确） |

这个方案**不需要客户端注入随机**，但能验证除 ephemeral 生成外的全部密码学路径。

**若你方要求客户端也能复现固定 msg2**，则需要：
- 方案 A：给 noise-c 打补丁，增加随机源注入（改动上游代码，我方不推荐）
- 方案 B：客户端改用自实现状态机（你方已明确不倾向）

**请确认层 1 + 层 2 的组合是否满足验收要求。**

---

## 五、19:19 版协议表与配套文件

| 文件 | 路径 | 大小 |
|---|---|---|
| 协议 JSON | `docs/memory/topics/kb-protocol/kb-protocol-ABE51B27.json` | 62,884 字节 |
| 说明 | `docs/memory/topics/kb-protocol/README.md` | — |
| 校验脚本 | `tools/check_kb_protocol.py` | 3.4 KB |

### 导出元信息

| 项 | 值 |
|---|---|
| 导出时间 | 2026-12-14 19:19（北京时间） |
| 环境 | 测试服 `72679781.tjkdplus.com.cname.hcnamedns.com.:20013` |
| 客户端构建 | Cocos Creator 2.4.13 调试版（`localhost:7456`），非发布包 |
| 触发点 | 登录并进入大厅后，`KBEngine.__dumpProtocol()` |
| 客户端标记 | `clientVersion=1.3.12`，`clientScriptVersion=0.1.0` |

### 已核验

```
serverProtocolMD5    = ABE51B27BDD8C0EE47267D5910FD3AA5
serverEntityDefMD5   = B7F51D3A90BEBDF0EF751744438823CD
loginappProtocolMD5  = ECE2B843140F9B0F9783576F8198A772
baseappProtocolMD5   = ABE51B27BDD8C0EE47267D5910FD3AA5

loginapp 9 / baseapp 14 / client 87 = 110
Account 属性 70 / ClientMethods 52 / BaseMethods 57 / CellMethods 0

HALL_INFOS       fields = [7, 10, 7, 7]
HALL_INFOS_LIST  elementTypeUid = 22
ROOM_INFOS       fields = [7, 10, 7, 7]
ROOM_INFOS_LIST  elementTypeUid = 24

messages[].argtype     独立标量
propertys[].typeUid    解析直读，gold.typeUid = 7
name.defaultVal        "匿名"
role.defaultVal        "新玩家"
```

自检：`python3 check_kb_protocol.py kb-protocol-ABE51B27.json` → **全部通过**

**修订版**（新增 `aliasCount` / `rawAliases` / `unsupported` 标记）将在本轮内导出后补发。

---

## 六、aliassize 25 vs 导出 22：根因已查明

### 6.1 根因

KBE 1.3.12 的 JS SDK 存在**两张不一致的表**：

| 表 | 内容 | PY_DICT / PY_TUPLE / PY_LIST |
|---|---|---|
| `KBEngine.datatype2id` | 名字 → uid | **有**（三者都映射到 id=10） |
| `KBEngine.datatypes` | uid → 类型对象 | **无构造函数** |

源码证据：

```js
// kbengine.js:1098
KBEngine.datatype2id["PY_DICT"]  = 10;
KBEngine.datatype2id["PY_TUPLE"] = 10;
KBEngine.datatype2id["PY_LIST"]  = 10;

// kbengine.js:2852-2862  datatypes 内置注册只有：
FLOAT / DOUBLE / STRING / PYTHON / UNICODE / ENTITYCALL / BLOB ...
// 没有 PY_DICT / PY_TUPLE / PY_LIST
```

解析到这三条时：

```js
KBEngine.datatypes["PY_DICT"] = KBEngine.datatypes["PY_DICT"];  // undefined 自赋值
KBEngine.datatypes[14]        = undefined;                     // 键存在，值为 undefined
```

我方原导出代码有 `if (dtRaw == null) continue;`，把值为 `undefined` 的键跳过 → 只剩 22 条。

### 6.2 已修正

**记录原始别名**（在 SDK 绑定与过滤之前）：

```js
KBEngine.app.rawAliasCount = aliassize;              // 25
KBEngine.app.rawAliases.push({                       // 逐条
    utype:   utype,      // 解析直读的 uint16
    name:    name,
    valname: valname
});
```

**导出口径调整**：

```json
{
  "aliasCount": 25,
  "rawAliases": [
    {"utype": 1,  "name": "BOOL",     "valname": "BOOL"},
    ...
    {"utype": 14, "name": "PY_DICT",  "valname": "PY_DICT"},
    {"utype": 15, "name": "PY_TUPLE", "valname": "PY_TUPLE"},
    {"utype": 16, "name": "PY_LIST",  "valname": "PY_LIST"}
  ],
  "datatypes": [
    {"utype": 14, "kind": "unsupported", "names": ["PY_DICT"]},
    ...
  ]
}
```

**三个数字将对齐为 25 / 25 / 25（其中 3 条 unsupported）。**

### 6.3 SDK 对 UID 14/15/16 的处理结论

| 项 | 结论 |
|---|---|
| 服务端是否下发 | **是**（`importAlias(size=25)` 包含） |
| SDK 是否有类型实现 | **否** |
| `datatype2id` 是否有名字 | **有**，但都指向 id=10 |
| 运行时 `datatypes[14/15/16]` | `undefined` |
| 业务是否使用 | 当前无直接引用 |
| 客户端静态表处理 | **不纳入**，与 22 条保持一致 |

---

## 七、需要你方确认的事项

| 序号 | 事项 | 我方建议 |
|---|---|---|
| 1 | noise-c 是否可接受（MIT，纯 C，无外部依赖，三平台已验证） | 建议接受 |
| 2 | KAT 采用「层 1 传输层 + 层 2 握手摘要」组合 | 请确认满足验收 |
| 3 | prologue 字节格式是否按第六节锁定 | 待你方确认后冻结 |
| 4 | WS 二进制消息上限 | 建议 256 KiB |
| 5 | 密钥生命周期上限 | 2^32 条 / 2^40 字节 / 不强制时长 |
| 6 | 修订版协议表（含 aliasCount / rawAliases）复验安排 | 待我方导出后发起 |
| 7 | KBE 监听地址从 `0.0.0.0` 收敛到 `127.0.0.1` 的前置核验 | 需服务端在 KBE 侧执行 |

---

## 八、我方下一步

| 步骤 | 内容 | 状态 |
|---|---|---|
| 1 | noise-c 三平台编译 PoC | ✅ **已完成** |
| 2 | NK 握手 + 双向传输验证 | ✅ **已完成** |
| 3 | AESGCM nonce 字节序实测 | ✅ **已完成（大端）** |
| 4 | 修订版协议表导出（aliasCount / rawAliases） | 待执行 |
| 5 | 集成到 `native/regcore`（JNI 桥 + JS Seal/Open） | 待你方确认第 1、2 项 |
| 6 | 与 Go 侧 KAT 对拍 | 待服务端提供 Go 侧向量 |

---

## 九、声明

本回复为技术验证结果，不构成生产实施授权。

本轮验证使用测试密钥与本地编译，**未触碰**线上 KBE、高防、端口或协议下发配置。

**不会**在你方确认第 1、2 项前生成生产密钥、切换高防端口、调整线上监听或关闭动态下发。
