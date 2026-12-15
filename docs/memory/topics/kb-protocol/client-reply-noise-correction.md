# 客户端回复：Noise 选型修正、授权票据设计与三项待办

回复对象：《客户端确认回复》后的服务端反馈
日期：2026-12-14
状态：技术澄清，未进入实施

---

## 一、先纠正我方的错误：`Noise_XX_P256_AESGCM_SHA256` 不可行

你方指出「不能仅凭两端都实现过这两个原语就认为 Noise 协议已经兼容」。

**这个判断正确，我方原推荐有误。已实测核实：**

### 证据：flynn/noise v1.1.0（Go 主库）

```
$ go get github.com/flynn/noise@latest
go: added github.com/flynn/noise v1.1.0
```

源码核查结果：

| 项 | 实际内容 | 结论 |
|---|---|---|
| DH 实现 | 仅 `dh25519`，`DHLen() = 32` | **只有 25519** |
| P-256 / elliptic / ECDSA | `grep -i "p256\|elliptic\|ecdsa"` 无任何命中 | **完全不支持** |
| Cipher | `CipherAESGCM`、`CipherChaChaPoly` | AES-GCM 可用 |
| Hash | `HashSHA256` 等 | 可用 |

**结论：Go 侧无现成的 P-256 DH 实现。**

### 若要强行用 P-256 的代价

`flynn/noise` 暴露了 `NewCipherSuite(dh DHFunc, c CipherFunc, h HashFunc)`，
理论上可以自己实现一个 `DHFunc` 塞进去。但这意味着：

1. **DH 层变成自研**，不在 Noise 官方 KAT 覆盖范围内；
2. `DHLen` 与密钥编码格式由我方定义，客户端必须逐字节对齐；
3. 这已经违背「使用成熟实现、不自拼」的初衷——
   等于用一个经过验证的握手框架，套一个未经验证的 DH 层。

**因此撤回原推荐。**

### 客户端侧还有一个约束

我方现有 P-256 实现是**依赖平台 API** 的，不是纯 C：

| 平台 | 实现 | 位置 |
|---|---|---|
| iOS | `Security.framework` `SecKeyCreateRandomKey`（ECSECPrimeRandom 256） | `qing_reg_platform_apple.mm:22` |
| Android | Java 层 `QingRegCrypto.GenerateEphemeral` | `qing_reg_platform_android.cpp:89` |
| 纯 C portable | **不存在** | `qing_reg_portable.cpp` 无 ECDH |

同时 **iOS 的 Security.framework 不支持 X25519**（CryptoKit 才有，需 iOS 13+），
而工程当前 `IPHONEOS_DEPLOYMENT_TARGET = 12.0`。

**这一点必须写清楚，因为它决定了两种路线的成本。**

---

## 二、修正建议：改用标准 Noise 组合

### 推荐：`Noise_IK_25519_AESGCM_SHA256`

| 项 | 选择 | 理由 |
|---|---|---|
| 模式 | **IK** | 接受你方意见，第一阶段无设备静态身份时 XX 的客户端认证意义不足 |
| DH | **25519** | Go 侧零成本；Noise 官方 KAT 覆盖 |
| Cipher | **AESGCM** | 客户端已有 AES-256-GCM 实现与真机验证经验 |
| Hash | **SHA256** | 双方已有 |

### 为什么选 IK 而不是 XX（采纳你方意见）

你方指出：第一阶段不固定设备静态身份时，XX 的客户端静态密钥没有实际认证意义。

**同意。** 补充我方理解：

| 模式 | 客户端静态密钥 | 第一阶段实际效果 |
|---|---|---|
| XX | 需要，且服务端要能验证 | 无设备注册时无法验证，**形同虚设** |
| **IK** | 客户端预置服务端公钥，可带客户端静态密钥 | 服务端认证真实有效；客户端静态密钥仅作「官方构建」过滤层 |
| NK | 客户端完全匿名 | 服务端认证有效，但无任何客户端过滤 |

选 **IK** 的理由：

1. 服务端身份认证真实有效（客户端预置公钥并 pin）；
2. 客户端静态密钥先放**构建密钥**级别，将来可平滑替换为设备密钥，
   **协议层不用改**；
3. 比 NK 多一层「必须持有官方构建密钥」的过滤，虽然不能区分设备，
   但能挡掉没有 APK 的裸连接；
4. 服务端明确「第一阶段不以 build_secret 作唯一安全根」——
   IK 里构建密钥**不是**安全根，真正的安全根是 Noise 的 DH 交换，
   构建密钥泄漏只影响这层过滤，不影响机密性与完整性。

### 成本对比（关键取舍）

| 路线 | Go 侧 | 客户端侧 | 跨语言 KAT | 结论 |
|---|---|---|---|---|
| **A. Noise_IK_25519** | 零成本，flynn/noise 原生 | 需引入 X25519 纯 C 实现（约 +2 天） | 官方 KAT 可用 | ✅ **推荐** |
| B. Noise_*_P256 | 需自实现 DHFunc（+3 天，且无官方 KAT） | 复用现有 P-256（0 天） | 需双方自行生成 | ⚠️ 技术债 |
| C. 自定义记录层 | 需自实现 | 复用现有 | 需双方自行生成 | ❌ 你方已否决 |

**A 的客户端工作量说明：**

- 引入 `curve25519-donna` 或 `ref10`（公有领域，约 1000 行纯 C）
- 两端（iOS/Android）共用同一份源码，消除平台差异
- 同时提供 `ChaCha20-Poly1305` 可选（若最终选 ChaChaPoly 组合）
- 与 Go 侧用官方 KAT 对拍

**这比「自实现 P-256 DHFunc」更可取，因为有官方测试向量可验证。**

### 备选：`Noise_IK_25519_ChaChaPoly_SHA256`

若你方认为 ChaCha20-Poly1305 在移动端更优（软实现快于 AES-GCM），
我方也可支持。两者客户端成本相同（都是新增纯 C 实现）。

**请指定其一。**

---

## 三、你方要求补充的一次性授权票据设计

### 3.1 结构

```
ticket = {
  version      : uint8     // 票据格式版本，当前 1
  account_id   : string    // 账号 ID（KBE accountName，非客户端自报）
  session_id   : bytes16   // 网关侧会话随机 ID
  target       : uint8     // 目标组件：2 = baseapp
  issued_at    : uint64    // 签发时间（Unix 秒）
  expire_at    : uint64    // 过期时间（Unix 秒）
  nonce        : bytes16   // 一次性随机数
  issue_seq    : uint64    // 该账号本连接内单调序号
  device_hint  : string    // 可选，设备指纹摘要前 8 字节 hex（用于风控，不作身份）
  signature    : bytes64   // 网关 Ed25519/ECDSA 签名
}
```

### 3.2 签发时机与条件

| 条件 | 说明 |
|---|---|
| 触发点 | 网关解密后识别到 `Client_onLoginSuccessfully (502)` |
| 前置校验 | loginapp 侧 Noise 握手已完成、会话密钥有效 |
| 账号来源 | 从 KBE 的 **502 消息体**中提取 accountName，**不使用客户端自报值** |
| 目标组件 | 从 502 消息体中的 baseapp 地址解析出目标端口/组件 |
| 有效期 | **建议 60 秒**（仅覆盖 loginapp→baseapp 的切换窗口） |

### 3.3 校验时机

| 位置 | 动作 |
|---|---|
| baseapp 新连接建立时 | 网关要求客户端在 Noise 握手完成后的**第一条业务记录**中携带 ticket |
| 校验项 | 签名有效、未过期、nonce 未使用、account_id 与 session_id 匹配当前 baseapp 会话 |
| 失败处理 | 断开连接，返回专用错误码，**不回退明文、不放行** |

### 3.4 重放处理

| 层 | 机制 |
|---|---|
| 一次性 | nonce 全局登记，已用即拒（TTL = expire_at + 5 分钟） |
| 跨连接 | session_id 绑定具体 Noise 会话，换会话即失效 |
| 跨组件 | target 字段限定只对 baseapp 有效，loginapp 不接受 |
| 序号 | issue_seq 单调，同账号重放旧票据直接拒绝 |

### 3.5 撤销规则

| 触发事件 | 动作 |
|---|---|
| `Client_onLoginBaseappFailed (505)` | 立即撤销该 session 的 ticket |
| `Client_onReloginBaseappFailed (8)` | 立即撤销 |
| `Client_onKicked (517)` | 立即撤销并断开两条连接 |
| 外部连接关闭 | 清理 ticket、会话密钥、KBE 内部连接 |
| 账号在别处登录 | 由 KBE 侧判定；网关收到 517 或 baseapp 断开后同步撤销 |
| 票据过期 | 拒绝并在日志中记录（不记账号明文，只记 hash 前缀） |

### 3.6 存储

- ticket 只在**网关内存**中保存，不落盘、不入库；
- 重启后全部失效（客户端需重新登录，这是可接受的）；
- 若将来需要跨网关实例共享，再引入带 TTL 的共享存储，但需明确「共享存储失陷」的影响面。

---

## 四、三项待办

### 待办 1：19:19 版完整协议 JSON

**已就绪**，文件：

```
docs/memory/topics/kb-protocol/kb-protocol-ABE51B27.json   62,884 字节
docs/memory/topics/kb-protocol/README.md                   说明
tools/check_kb_protocol.py                                 自证脚本
```

已核验的关键项（与你方期望值逐项对照）：

```
serverProtocolMD5    = ABE51B27BDD8C0EE47267D5910FD3AA5
serverEntityDefMD5   = B7F51D3A90BEBDF0EF751744438823CD
loginappProtocolMD5  = ECE2B843140F9B0F9783576F8198A772
baseappProtocolMD5   = ABE51B27BDD8C0EE47267D5910FD3AA5

loginapp 9 / baseapp 14 / client 87 / 合计 110
Account 属性 70 / ClientMethods 52 / BaseMethods 57 / CellMethods 0
datatypes 22（服务端实际下发）

HALL_INFOS       fields = [7, 10, 7, 7]         (id, name, rooms_count, players_count)
HALL_INFOS_LIST  elementTypeUid = 22
ROOM_INFOS       fields = [7, 10, 7, 7]         (id, name, players_count, state)
ROOM_INFOS_LIST  elementTypeUid = 24

messages[].argtype       已为独立标量（原始值，如 0 / -1）
propertys[].typeUid      解析时直读（gold.typeUid = 7）
name.defaultVal          "匿名"
role.defaultVal          "新玩家"
```

自检命令：

```
python3 check_kb_protocol.py kb-protocol-ABE51B27.json
→ 结论: 全部通过
```

**datatypes 采纳你方建议**：保持服务端实际下发的 22 条，
客户端 SDK 自身保留 UID 14/15/16（`PY_DICT`/`PY_TUPLE`/`PY_LIST`）作为内置类型，
**不混入服务端下发记录**。

### 待办 2：网关与 KBE 的部署形态

**实测结论：同机部署，走 loopback。**

核查证据：

```
本机内网 IP          172.22.161.127   (公网 8.153.70.197)
KBE 进程路径         /home/release/kbe/bin/server/machine
KBE 与本服务同机     ✅（同一台机器，root 用户进程）

KBE 端口绑定：
  port=20013  bind=00000000   ← 0.0.0.0，监听所有网卡
  port=20016  bind=00000000
  port=20017  bind=00000000
  20014/20015/20018/20019 当前未监听（按需启用）

loopback 可达性：
  127.0.0.1:20013  OK
  127.0.0.1:20016  OK
  127.0.0.1:20017  OK
```

**因此建议：**

| 项 | 建议 |
|---|---|
| 部署形态 | 网关与 KBE **同机**，网关走 `127.0.0.1` 访问 KBE |
| KBE 端口绑定 | **需从 `0.0.0.0` 改为 `127.0.0.1`**（当前绑定所有网卡，内网可直连） |
| 防火墙 | 即使绑定不改，也必须禁止 20013–20019 从内网其他主机访问 |
| 内部认证 | 同机 loopback 场景下，依赖主机边界；若你方要求内部认证，我方配合 |
| 网关监听 | 网关监听 `0.0.0.0:<网关端口>`，由高防转发 |

**风险提示**：KBE 当前绑定 `0.0.0.0`，若内网存在其他主机或容器，
现在就可以直连 KBE 明文端口。这是**改造前就存在的暴露面**，建议一并收敛。

### 待办 3：候选 Noise 库、参数、版本与 KAT 草案

#### 3.1 候选库

| 侧 | 库 | 版本 | 支持 | 备注 |
|---|---|---|---|---|
| Go 网关 | `github.com/flynn/noise` | v1.1.0（实测） | 25519 / AESGCM / ChaChaPoly / SHA256 | 需确认是否有更新版本 |
| 客户端（纯 C） | `noise-c` | 待定，建议 0.2.x | 25519 / AESGCM / ChaChaPoly | 需评估交叉编译到 iOS/Android |
| 客户端（备选） | 自实现 Noise 状态机 + `curve25519-donna` | — | 仅 25519 | 工作量更大，但完全可控 |

**我方倾向**：客户端用 `curve25519-donna` + 按 Noise 规范实现 IK 状态机，
原因是 `noise-c` 引入需处理 CMake 交叉编译与 iOS 符号冲突，风险不一定更低。

**这一点需你方确认取舍。**

#### 3.2 完整协议名称

```
Noise_IK_25519_AESGCM_SHA256
```

或（备选，待你方选定）

```
Noise_IK_25519_ChaChaPoly_SHA256
```

#### 3.3 DH 公钥编码

- 曲线：Curve25519
- 公钥：32 字节，小端序，RFC 7748 定义
- 私钥：32 字节，clamping 按 RFC 7748 §5
- 无需压缩标志位（不同于 P-256 的 0x04 前缀）

#### 3.4 prologue

建议：

```
prologue = "qing-kb-gateway-v1" || 0x00 || server_component_id
```

其中 `server_component_id`：loginapp = 1，baseapp = 2。
**目的：把 Loginapp 与 Baseapp 的握手上下文分离，防止跨组件重放。**

（Noise 规范要求 prologue 参与 `InitializeSymmetric` 的哈希计算。）

#### 3.5 握手状态机（IK）

```
IK:
  <- s                      (客户端预置服务端静态公钥)
  ...
  -> e, es, s, ss           (1) 客户端发起
  <- e, ee, se              (2) 服务端回应
```

| 趟 | 方向 | token | 内容 |
|---|---|---|---|
| 1 | C→S | `e` | 客户端临时公钥 |
| 1 | C→S | `es` | DH(client_eph, server_static) |
| 1 | C→S | `s` | 客户端静态公钥（加密） |
| 1 | C→S | `ss` | DH(client_static, server_static) |
| 2 | S→C | `e` | 服务端临时公钥 |
| 2 | S→C | `ee` | DH(client_eph, server_eph) |
| 2 | S→C | `se` | DH(server_eph, client_static) |

**1.5 趟完成**，比 XX 少一次往返。

#### 3.6 KDF 与 Cipher 参数

| 项 | 值 |
|---|---|
| Hash | SHA-256（32 字节输出） |
| HKDF | Noise 内建（`HKDF(chaining_key, input_key_material, num_outputs)`） |
| Cipher | AES-256-GCM（`CipherAESGCM`）或 ChaCha20-Poly1305（`CipherChaChaPoly`） |
| Key 长度 | 32 字节 |
| Nonce | 8 字节计数器（Noise 规范：4 字节全 0 + 8 字节 little-endian 计数器） |
| Tag | 16 字节 |
| 最大消息 | 65535 字节（Noise 规范上限） |

#### 3.7 rekey 规则

Noise 规范定义 `Rekey()`：

```
cipher_key = ENCRYPT(k, 2^64-1 的 nonce, empty, 32 字节零)   // 对 k 做一次 AEAD 加密空明文
```

**建议第一阶段不启用自动 rekey**，理由：

- 游戏单连接时长通常较短（登录会话级别）；
- 自动 rekey 引入额外状态机复杂度，出错反而降低安全性；
- 需要时可通过「重新握手」替代（断开重连即新会话）。

**若你方要求启用，请指定触发条件**（时间 / 消息数 / 字节数），
我方建议：单连接传输超过 `2^32` 条消息或超过 1 小时后触发。

#### 3.8 跨语言 KAT 草案

**KAT 由官方 Noise 测试向量派生，双方共用同一份。**

建议格式（JSON，每条一个用例）：

```json
{
  "name": "IK_25519_AESGCM_SHA256_basic",
  "protocol_name": "Noise_IK_25519_AESGCM_SHA256",
  "prologue_hex": "71696e672d6b622d676174657761792d76310001",
  "initiator": {
    "static_priv_hex": "...", "static_pub_hex": "...",
    "ephemeral_priv_hex": "...", "ephemeral_pub_hex": "..."
  },
  "responder": {
    "static_priv_hex": "...", "static_pub_hex": "...",
    "ephemeral_priv_hex": "...", "ephemeral_pub_hex": "..."
  },
  "handshake_messages": [
    { "from": "initiator", "payload_hex": "..." },
    { "from": "responder", "payload_hex": "..." }
  ],
  "expected": {
    "handshake_hash_hex": "...",
    "split_c1_k1_hex": "...",
    "split_c2_k2_hex": "...",
    "transport_msg1_plain_hex": "0102030405",
    "transport_msg1_cipher_hex": "..."
  }
}
```

**生成方式建议**：

1. 用 `flynn/noise`（Go）跑一遍固定种子，导出上述结构；
2. 客户端用同一份输入跑，逐字节比对；
3. 双方对 diff 负责。

**注意**：Go 的 `crypto/rand` 无法注入固定随机数，需要：
- 用 `noise.NewCipherSuite` + 手动注入临时密钥（flynn/noise 支持
  `HandshakeState` 的部分内部状态？需确认），或
- 用官方 Noise 测试向量（`noiseprotocol.org` 的 `vectors/`）直接套用

**这一项需要实测确认可行性，我方会在下一步做 PoC。**

---

## 五、我方建议的推进顺序

| 步骤 | 内容 | 依赖 |
|---|---|---|
| 1 | 确认 Noise 组合（`IK_25519_AESGCM` 或 `IK_25519_ChaChaPoly`） | 你方第 1 项确认 |
| 2 | 确认客户端实现方式（`curve25519-donna` + 自实现状态机，或 `noise-c`） | 你方第 3 项确认 |
| 3 | Go 侧 PoC：用 flynn/noise 跑通 IK 握手 + 导出 KAT | 步骤 1 |
| 4 | 客户端 so 侧实现 IK 状态机，用 KAT 对拍 | 步骤 3 |
| 5 | 联调：真实连接、票据签发与校验 | 步骤 4 |
| 6 | 静态协议表集成 + 全链路验收 | 步骤 5 |

**在步骤 1、2 确认前，我方不开始生产密钥生成、网关开发、动态下发关闭。**

---

## 六、需要你方确认的事项

| 序号 | 待确认 | 我方建议 |
|---|---|---|
| 1 | Noise 模式与组合 | `Noise_IK_25519_AESGCM_SHA256` |
| 2 | 是否接受 25519（客户端需引入纯 C 实现，+2 天） | 接受 |
| 3 | 客户端实现方式 | `curve25519-donna` + 自实现 IK 状态机 |
| 4 | prologue 内容 | `"qing-kb-gateway-v1" \|\| 0x00 \|\| component_id` |
| 5 | 是否启用 rekey | 第一阶段不启用 |
| 6 | ticket 有效期 | 60 秒 |
| 7 | KBE 是否可从 `0.0.0.0` 改为 `127.0.0.1` | 建议改，需你方在 KBE 侧操作 |
| 8 | KAT 生成责任方 | 建议 Go 侧先出，客户端对拍 |

---

## 七、声明

本回复为技术澄清，不构成实施授权。

我方不会在你方确认第 1、2 项前生成生产密钥、开发网关或关闭动态下发。
