# 客户端回复：NK 确认、nonce 修正、Noise 库评估与 aliassize 差异查明

回复对象：《KBEngine 服务端回复｜Noise 选型、独立安全网关与跨组件授权》
日期：2026-12-14
状态：技术确认，未进入实施

---

## 一、逐项答复（对应你方第 7 节）

### 1. 是否接受第一阶段采用 Noise_NK_25519_AESGCM_SHA256？

**接受，并采纳你方对 IK 的修正理由。**

你方论证正确：IK 要求发起方持有静态私钥，而同一构建共用一把私钥时，
**网关无法凭这把密钥区分设备或单独撤销某一台**。第一阶段既无设备注册体系，
IK 的客户端静态身份只有形式意义。

| 阶段 | 模式 | 说明 |
|---|---|---|
| 第一阶段 | **NK** | 客户端预置网关公钥，网关身份认证真实有效；客户端匿名 |
| 后续（设备身份就绪后） | IK 或 XX | 届时另行设计注册、换机、撤销规则 |

同时确认你方表述：**NK 只认证网关、保护传输，不证明连接方是官方客户端**。
账号认证、业务权限、状态机、幂等与风控仍由服务端负责，加密层不承担这部分。

### 2. 是否确认 Noise AESGCM 的 nonce 计数器使用大端编码？

**确认。我方草案中的「小端」表述错误，已核实并更正。**

实测证据（flynn/noise v1.1.0 `cipher_suite.go`）：

```go
// AESGCM —— 大端
func cipherAESGCM(k [32]byte) Cipher {
    ...
    func(n uint64) []byte {
        var nonce [12]byte
        binary.BigEndian.PutUint64(nonce[4:], n)   // ← BigEndian
        return nonce[:]
    },
}

// ChaChaPoly —— 小端
func cipherChaChaPoly(k [32]byte) Cipher {
    ...
    func(n uint64) []byte {
        var nonce [12]byte
        binary.LittleEndian.PutUint64(nonce[4:], n) // ← LittleEndian
        return nonce[:]
    },
}
```

我方原草案把两者混为一谈，是错误。更正后：

| Cipher | nonce 长度 | 前 4 字节 | 后 8 字节 |
|---|---|---|---|
| **AESGCM** | 96 bit | 全 0 | 计数器 **大端** |
| ChaChaPoly | 96 bit | 全 0 | 计数器 **小端** |

本期只验证 AESGCM，由库管理 CipherState / 计数器 / 密钥派生，客户端不自持计数器。

### 3. 是否接受优先评估完整 Noise C/C++ 库？

**接受，不再以手写状态机作为生产方案。**

候选库初步评估（详见第三节）。

### 4. 是否接受单网关内存维护的不透明一次性票据，初始有效期 60 秒？

**接受。**

补充确认：

- 客户端**只接收并原样转交**票据，不解析、不校验、不缓存到磁盘；
- 票据随第一条 baseapp 业务记录携带，不写入日志；
- 网关重启后未使用的票据全部失效，客户端重新登录即可，不需要额外容错。

### 5. 是否接受将 Loginapp 正常断开与待使用授权的过期、撤销分别处理？

**接受。**

我方的状态模型与你方表格一致：

| 状态 | 触发建立 | 触发释放 |
|---|---|---|
| Loginapp 安全连接 | 外部 WS 握手完成 | 连接关闭即释放密钥与资源 |
| 登录授权上下文 | 收到 502 并确认登录成功 | 使用 / 60 秒过期 / 撤销，三者任一 |
| Baseapp 安全连接 | 独立握手完成 | 连接关闭即释放 |

关键点确认：**Loginapp 正常断开不立即销毁尚未使用的授权**，
允许在 60 秒窗口内完成组件切换；但授权一旦使用、过期或被撤销即不可再用。
票据过期时间**不限制**已建立的 baseapp 会话时长。

### 6. 是否接受 Prologue 增加测试与正式环境区分，并在 KAT 前统一字节编码？

**接受。**

修订后的 prologue 定义：

```
prologue = "qing-kb-gateway" || 0x00
        || protocol_version   (uint8, 当前 1)
        || 0x00
        || environment        (ascii: "prod" | "test")
        || 0x00
        || component_id       (uint8: loginapp=1, baseapp=2)
```

示例（正式服 loginapp）：

```
"qing-kb-gateway\x001\x00prod\x001"
```

示例（测试服 baseapp）：

```
"qing-kb-gateway\x001\x00test\x002"
```

**字节编码在 KAT 生成前锁定**，两侧实现逐字节一致。
环境字段的存在同时可以防止正式服与测试服之间的跨环境重放。

### 7. 请补发 19:19 版协议 JSON、README 和校验脚本

**已就绪，见第四节。**

### 8. 请提供原始 aliassize、完整 UID 列表及 SDK 对 UID 14/15/16 的处理结果

**已查明根因，是我方导出缺陷。详见第五节。**

---

## 二、你方指出的三处技术细节，我方确认并接受

### 2.1 传输长度按层区分

你方指出：

> Noise 单条传输消息的 65,535 字节上限包含 16 字节认证标签，最多容纳 65,519 字节明文。

**确认正确。** 我方理解为：

```
Noise transport message (<= 65535 总长)
  = ciphertext (<= 65519) + auth_tag (16)
  plaintext    (<= 65519)
```

因此客户端与网关需要约定：

| 层 | 上限 | 说明 |
|---|---|---|
| WS 二进制消息 | 待定（建议 256 KiB） | 允许一条 WS 消息承载多条 Noise 记录，或一条 Noise 记录跨多条 WS 消息 |
| Noise 记录 | 65,535 含 tag | 由库强制 |
| 单条 Noise 明文 | 65,519 | 含内部封装开销 |
| KBE 业务消息 | 由 KBE 决定（`PACKET_MAX_SIZE=150000`） | **可能跨多条 Noise 记录** |

**关键约定**：KBE 消息边界与 Noise 记录边界**不对齐**，
接收侧必须做**流式重组**，不能按单帧判断 KBE 消息边界。这一点我方在实现中会严格遵守。

### 2.2 密钥生命周期

**接受「首期不做每小时强制断开」。**

我方建议第一版取值（待你方确认）：

| 限制 | 建议值 | 依据 |
|---|---|---|
| 单方向消息数 | 2^32（约 43 亿） | 低于 Noise nonce 空间 2^64，留足余量 |
| 单方向字节数 | 2^40（约 1 TiB） | 远超实际游戏会话 |
| 单连接时长 | 不强制 | 由业务与网络决定，靠 rekey 或重连自然刷新 |

**不跨连接复用会话密钥**——这一点已写入我方实现约束。

### 2.3 KAT 随机源

你方指出 `Config.Random` 接受 `io.Reader`，无需修改库私有状态。

**实测确认。** flynn/noise v1.1.0 `state.go`：

```go
// Random is the source for cryptographically appropriate random bytes.
// If zero, it is automatically configured.
Random io.Reader
...
if hs.rng == nil {
    hs.rng = rand.Reader
}
```

可行。KAT 生成方案：Go 侧用确定性 `io.Reader`（固定字节流）跑一遍，
导出握手消息与派生密钥，客户端逐字节比对。**仅用于测试向量，不进入生产。**

---

## 三、Noise C/C++ 库候选评估

### 3.1 候选库对比

| 库 | 语言 | 许可证 | 支持套件 | 维护状态 | 移动端适配 |
|---|---|---|---|---|---|
| **noise-c**（rweather） | C99 | MIT | 25519 / 448；AESGCM / ChaChaPoly；SHA256 / SHA512 / BLAKE2 | 稳定，更新频率低 | 纯 C，无外部依赖，需自建编译脚本 |
| **snow** | Rust | MIT/Apache-2.0 | 25519 / 448 | 活跃 | ❌ 不适用（Cocos 无 Rust 工具链） |
| 手写状态机 + curve25519-donna | C | Public Domain | 仅 25519 | — | 完全可控，但**你方已明确不倾向** |

### 3.2 我方倾向：noise-c

理由：

1. **纯 C99，无外部依赖**，可同时编入 Android（ndk-build / CMake）与 iOS（Xcode）；
2. **MIT 许可**，商用无障碍；
3. 支持 `NK_25519_AESGCM_SHA256`，正好覆盖第一阶段需求；
4. 有官方测试向量，可与 Go 侧对拍。

### 3.3 待实测的风险点

在正式采纳前，我方需要在**本机实测**以下三项，预计 1 天：

| 风险点 | 验证方式 |
|---|---|
| Android 交叉编译 | 用 ndk-build 编出 arm64-v8a 静态库，与现有 `libcocos2djs` 链接无符号冲突 |
| iOS 编译 | 加入 Xcode 工程，确认与 `Security.framework`、`CommonCrypto` 无符号冲突；**iOS 12 deployment target 是否可用**（noise-c 无版本要求，理论上可用） |
| Cocos 2.4 集成 | 通过 JNI 桥（复用现有 `QingRegBridge` 模式）暴露 `Handshake/Seal/Open` 三个入口 |

### 3.4 工期估算

| 阶段 | 内容 | 工期 |
|---|---|---|
| 库集成 PoC | 两端编出静态库，跑通官方测试向量 | 1–2 天 |
| 状态机封装 | NK 握手 / CipherState / 连接清理 | 2 天 |
| JNI 桥 + JS 接线 | 复用现有桥接模式 | 1 天 |
| 与 Go 侧对拍 | 项目 KAT 逐字节验证 | 1 天 |
| 真机联调 | iOS + Android | 1–2 天 |
| **合计** | | **6–8 天** |

**若 noise-c 集成受阻**（例如 iOS 12 符号冲突不可解），备选方案为
`curve25519-donna` + 按 Noise NK 规范手写状态机，工期约 5–7 天，
但需要你方另行确认——因为你方明确不倾向手写方案。

---

## 四、19:19 版协议表与配套文件

### 4.1 文件位置

```
docs/memory/topics/kb-protocol/kb-protocol-ABE51B27.json   62,884 字节
docs/memory/topics/kb-protocol/README.md                   字段说明
tools/check_kb_protocol.py                                 自证脚本
```

### 4.2 导出信息

| 项 | 值 |
|---|---|
| 导出时间 | 2026-12-14 19:19（北京时间） |
| 导出环境 | 测试服（`72679781.tjkdplus.com.cname.hcnamedns.com.:20013`） |
| 客户端构建 | Cocos Creator 2.4.13 调试版（`localhost:7456`），非发布包 |
| 导出方式 | 客户端运行时 `KBEngine.__dumpProtocol()`，登录并进入大厅后触发 |
| 客户端版本标记 | `clientVersion=1.3.12`，`clientScriptVersion=0.1.0` |

### 4.3 已核验项

```
serverProtocolMD5    = ABE51B27BDD8C0EE47267D5910FD3AA5
serverEntityDefMD5   = B7F51D3A90BEBDF0EF751744438823CD
loginappProtocolMD5  = ECE2B843140F9B0F9783576F8198A772
baseappProtocolMD5   = ABE51B27BDD8C0EE47267D5910FD3AA5

loginapp 9 / baseapp 14 / client 87 / 合计 110
Account 属性 70 / ClientMethods 52 / BaseMethods 57 / CellMethods 0

HALL_INFOS       fields = [7, 10, 7, 7]
HALL_INFOS_LIST  elementTypeUid = 22
ROOM_INFOS       fields = [7, 10, 7, 7]
ROOM_INFOS_LIST  elementTypeUid = 24

messages[].argtype      独立标量，原始值
propertys[].typeUid     解析直读（gold.typeUid = 7）
name.defaultVal         "匿名"
role.defaultVal         "新玩家"
```

### 4.4 自检

```
python3 check_kb_protocol.py kb-protocol-ABE51B27.json
→ 结论: 全部通过
```

---

## 五、aliassize 25 与导出 22 条的差异：根因已查明

你方要求「在 SDK 绑定或过滤前记录原始 aliassize 和完整 UID 列表，
区分服务端下发数量与运行时导出数量」。

**这个要求是对的，我方查明差异原因如下。**

### 5.1 事实

| 项 | 值 |
|---|---|
| 服务端下发（日志 `importAlias(size=25)`） | **25 条** |
| 客户端运行时 `datatypes` 数字键 | **22 条** |
| 差异 | UID **14 / 15 / 16** |

25 条完整列表（你方日志可见）：

```
1  BOOL            2  UINT16          3  UID
4  ENTITY_UTYPE    5  INT8            6  INT16
7  ENTITY_ID       8  INT64           9  STRING
10 UNICODE         11 FLOAT           12 DOUBLE
13 UID1            14 PY_DICT         15 PY_TUPLE
16 PY_LIST         17 MAILBOX         18 BLOB
19 VECTOR2         20 DIRECTION3D     21 VECTOR4
22 HALL_INFOS      23 HALL_INFOS_LIST 24 ROOM_INFOS
25 ROOM_INFOS_LIST
```

### 5.2 根因

KBE 1.3.12 的 JS SDK 存在**两张不一致的表**：

| 表 | 内容 | 状态 |
|---|---|---|
| `KBEngine.datatype2id` | 名字 → uid 映射 | **包含** PY_DICT / PY_TUPLE / PY_LIST（三者都映射到 id=10） |
| `KBEngine.datatypes` | uid/名字 → 类型对象 | **不包含** 这三个类型**的构造函数** |

源码证据（`kbengine.js:1098`）：

```js
KBEngine.datatype2id["PY_DICT"]  = 10;
KBEngine.datatype2id["PY_TUPLE"] = 10;
KBEngine.datatype2id["PY_LIST"]  = 10;
```

而 `KBEngine.datatypes` 的内置注册清单（`kbengine.js:2852-2862`）只有
`FLOAT / DOUBLE / STRING / PYTHON / UNICODE / ENTITYCALL / BLOB` 等，
**没有 `PY_DICT` / `PY_TUPLE` / `PY_LIST`**。

因此解析到这三条时：

```js
// name = "PY_DICT", valname = "PY_DICT"
KBEngine.datatypes["PY_DICT"] = KBEngine.datatypes["PY_DICT"];   // undefined 自赋值
KBEngine.datatypes[14]        = KBEngine.datatypes["PY_DICT"];   // = undefined
```

**键存在，但值是 `undefined`。**

我方原导出代码有 `if (dtRaw == null) continue;`，把这三个值为 `undefined` 的键跳过了，
于是只剩 22 条。**这是我方导出缺陷，不是服务端少下发。**

### 5.3 已修正

**修改一：记录原始别名**

在 `createDataTypeFromStreams` 与 `createDataTypeFromStream` 中，
在 SDK 绑定与过滤之前直读并保存：

```js
KBEngine.app.rawAliasCount = aliassize;            // 服务端下发的 25
KBEngine.app.rawAliases.push({                     // 每条原始记录
    utype:  utype,       // 解析直读的 uint16
    name:   name,        // 服务端下发的类型名
    valname: valname     // 服务端下发的别名
});
```

**修改二：导出口径**

```json
{
  "aliasCount": 25,
  "rawAliases": [
    { "utype": 1,  "name": "BOOL",     "valname": "BOOL" },
    { "utype": 2,  "name": "UINT16",   "valname": "UINT16" },
    ...
    { "utype": 14, "name": "PY_DICT",  "valname": "PY_DICT" },
    { "utype": 15, "name": "PY_TUPLE", "valname": "PY_TUPLE" },
    { "utype": 16, "name": "PY_LIST",  "valname": "PY_LIST" },
    ...
  ],
  "datatypes": [
    { "utype": 14, "kind": "unsupported", "names": ["PY_DICT"] },
    { "utype": 15, "kind": "unsupported", "names": ["PY_TUPLE"] },
    { "utype": 16, "kind": "unsupported", "names": ["PY_LIST"] },
    ...
  ]
}
```

**关键变化：**

- `aliasCount` 与 `rawAliases` 反映**服务端实际下发**的 25 条；
- `datatypes` 不再跳过 `undefined`，而是标记 `kind: "unsupported"` 并附 valname；
- 这样两张数量能对上，且能看出哪几条是「下发了但 SDK 未实现」。

### 5.4 SDK 对 UID 14/15/16 的处理结论

| 项 | 结论 |
|---|---|
| 服务端是否下发 | **是**，25 条中包含 |
| SDK 是否有类型实现 | **否**，无对应构造函数 |
| `datatype2id` 是否有名字映射 | **有**，但都指向 id=10（与 PYTHON/UNICODE 同 id） |
| 运行时 `datatypes[14/15/16]` | `undefined` |
| 业务是否使用 | 当前项目无直接引用（你方也确认） |
| 客户端静态表如何处理 | **不纳入**，与 `datatypes` 22 条保持一致；若将来需要，另行在 SDK 层补齐实现 |

### 5.5 请服务端复验时的口径

修订后的导出版本会提供三个数字，请按此理解：

```
aliasCount         = 25   ← 服务端 importAlias(size=25) 的原始数量
rawAliases.length  = 25   ← 逐条原始记录（utype/name/valname）
datatypes.length   = 25   ← 其中 3 条 kind="unsupported"（14/15/16）
```

**修订版将在下一次导出中提供**，包含上述字段。

---

## 六、我方建议的推进顺序

| 步骤 | 内容 | 依赖 | 责任方 |
|---|---|---|---|
| 1 | noise-c 两端编译 PoC + 官方测试向量 | 无 | 客户端 |
| 2 | 修订版协议表导出（含 aliasCount / rawAliases / unsupported 标记） | 无 | 客户端 |
| 3 | Go 侧 KAT 生成（flynn/noise + 确定性 Random + 约定 prologue） | 步骤 1 通过 | 服务端 |
| 4 | 客户端用项目 KAT 对拍 | 步骤 3 | 客户端 |
| 5 | 静态协议表联调（跳过三项动态导入） | 步骤 2 | 客户端 |
| 6 | 网关联调（NK 握手 + 票据 + KBE 回环转发） | 步骤 4 | 双方 |

**步骤 1、2 可立即并行开始，不依赖任何确认。**

---

## 七、需要你方确认的事项

| 序号 | 事项 | 我方建议 |
|---|---|---|
| 1 | noise-c 是否可接受为候选库（MIT，纯 C） | 建议接受；若反对请提替代 |
| 2 | 修订 prologue 字节格式是否锁定 | 见第一节第 6 条 |
| 3 | WS 二进制消息上限 | 建议 256 KiB |
| 4 | 密钥生命周期上限取值 | 2^32 条 / 2^40 字节 / 不强制时长 |
| 5 | aliasCount 与 rawAliases 字段是否满足复验需求 | 见第五节 |
| 6 | 修订版协议表导出时间与复验安排 | 待客户端发起 |
| 7 | KBE 监听地址收敛（`0.0.0.0` → `127.0.0.1`）的前置核验 | 需服务端在 KBE 侧确认 |

---

## 八、声明

本回复为技术确认，不构成生产实施授权。

我方将在本轮内完成：
- noise-c 两端编译 PoC（不涉及生产密钥）
- 修订版协议表导出

**不会**：生成生产密钥、切换高防端口、调整线上 KBE 监听、关闭动态协议下发。
