# 客户端回复：网关登录无响应排查

回复对象：《正式服安全网关登录后无响应排查清单（客户端）》
日期：2026-12-15
结论：**客户端尚未实现安全网关协议（Noise NK + 6 字节记录头），当前发往 30013 的仍是旧版 KBE 明文 WS 数据。**

---

## 一、直接回答你方第 6 节要求的信息

### 1. 连接 30013 的首条 WS Binary 前 16 字节

```
04 00 11 00 31 2e 33 2e 31 32 00 30 2e 31 2e 30
```

这是 KBE 的 `Loginapp_hello` 明文包（21 字节），**不是安全握手记录**。

按你方记录头规范解析：

| 偏移 | 客户端实际值 | 网关要求 | 结果 |
|---|---|---|---|
| 0（version） | **0x04** | 0x01 | ❌ **unsupported record version** |
| 1（type） | **0x00** | 0x01 | ❌ |
| 2（flags） | 0x11 | 0x00 | — |
| 3（reserved） | 0x00 | 0x00 | — |
| 4-5（length） | 0x312e | — | — |
| 6 起 | `1.3.12\0...` | Noise 握手消息 | ❌ |

**这与你方日志 `unsupported record version 99` 完全吻合**——每次连 30013 的首字节都是 0x04。

完整三个包（客户端连 30013 后实际发出）：

```
pkt0 (21 字节)  04 00 11 00 31 2e 33 2e 31 32 00 30 2e 31 2e 30    ← Loginapp_hello
pkt1 ( 2 字节)  08 00                                              ← importServerErrorsDescr
pkt2 (19 字节)  03 00 0f 00 05 00 00 00 00 75 30 30 31 00 70 30    ← Loginapp_login
```

### 2. 首帧是否为 type=1 握手记录

**不是。**

### 3. 登录成功后 Client_onLoginSuccessfully 返回的 Baseapp 端口

**未到达该阶段**：握手在网关侧就被拒绝，从未进入 KBE，因此没有登录回包。

### 4. 进入 Baseapp 实际连接的目标端口

当前客户端实现为：

```js
// kbengine.js
KBEngine.app.baseappPort = args.readUint16();      // 直接使用服务端返回值
var serverAddr = this.getServerAddr(KBEngine.app.defBaseAppIP, KBEngine.app.baseappPort);
```

**没有任何 +10000 映射逻辑。** 若服务端返回 20016，客户端会尝试连 20016（绕过网关）。

### 5. 进入 Baseapp 是否重新执行独立 NK 握手

**否**。客户端当前没有 Noise 实现，Loginapp 与 Baseapp 都走旧版明文 KBE WS。

### 6. WebSocket 层错误信息

客户端侧只看到：

```
Connect(...:30013) 成功！          ← WS 建连成功
（发送 3 个明文包）
connect close:loginapp             ← 网关主动关闭
```

没有出现 `unsupported record version` 之类的文本——因为你方设计为「失败时关闭连接，不发送明文错误细节」，
客户端侧只能看到连接被关闭。

---

## 二、根因说明（重要）

**客户端侧的 Noise NK 实现尚未开始。**

当前状态：

| 项 | 状态 |
|---|---|
| 静态协议表（L1） | ✅ 已完成并在本地验证通过 |
| Noise NK 握手 | ❌ **未实现** |
| 6 字节记录头 | ❌ 未实现 |
| type=2 分片重组 | ❌ 未实现 |
| Baseapp 端口 +10000 映射 | ❌ 未实现 |

**因此这次「登录后无响应」不是配置问题，而是客户端缺少整个网关协议层。**

我们的客户端把端口从 20013 改到了 30013（依据上一轮沟通「游戏端口改为 30013」），
但只改了端口，没有实现对应的协议。

---

## 三、我方已完成的相关工作

### 3.1 noise-c 三平台编译验证（已通过）

| 平台 | 工具链 | 静态库 | 导出符号 |
|---|---|---|---|
| macOS arm64 | Apple clang 21 | 148 KB | 140 |
| Android arm64-v8a | NDK 25.1.8937393 | 174 KB | 145 |
| iOS arm64（iOS 12.0 目标） | Xcode 26.5 | 243 KB | 145 |

### 3.2 NK 握手实测（已通过）

```
Noise_NK_25519_AESGCM_SHA256
  msg1 len = 48（32 字节 ephemeral + 16 字节 tag）
  msg2 len = 48
  双向传输加解密 OK
  handshake hash 双方一致 OK
```

### 3.3 AESGCM nonce 字节序（已实测确认）

用独立实现（Python cryptography）交叉验证：

```
key        = 000102...1f
plaintext  = 000102030405060708090a

nonce=BE  idx0 MATCH  idx1 MATCH     ← 正确
nonce=LE  idx0 MATCH  idx1 differ    ← 错误
```

**确认你方结论正确：AESGCM 使用 16 字节大端 nonce。**

### 3.4 noise-c 的一个限制（需你方知悉）

noise-c 使用 `/dev/urandom`，**不支持注入确定性随机源**（flynn/noise 支持 `Config.Random`）。

因此客户端**无法复现固定的完整握手转录**。KAT 对拍建议分两层：

| 层 | 做法 | 客户端可否复现 |
|---|---|---|
| 层 1 传输层 | 用固定 key 初始化 CipherState，比对加解密字节 | ✅ 可以（已验证） |
| 层 2 握手层 | 客户端作 responder 消费你方固定 msg1，双方比对 `handshake_hash` | ✅ 可以 |

**若你方要求客户端也能复现固定 msg2，需要给 noise-c 打补丁，我方不推荐。**

---

## 四、需要你方提供

| # | 项 | 说明 |
|---|---|---|
| 1 | **KAT 文件** | `security_gateway/tests/vectors/nk_prod_loginapp.json`、`nk_prod_baseapp.json`（以及 test 环境两份） |
| 2 | 网关公钥确认 | 你方给出的 `1e3d01387613e41e8a990d3e946c817617e8fe1a1116ac7ac29528fdb18bb73f` 是 X25519 原始 32 字节（hex），我方按此内置到 so，请确认该值是**正式服**且**长期有效** |
| 3 | 测试服公钥 | 需要一份独立的测试服公钥，用于灰度验证 |
| 4 | 空闲超时与速率上限数值 | `idle_timeout_ms` 默认 120 秒已给；单连接速率上限、并发上限的具体数值未给 |
| 5 | `max_message_bytes` | 默认 1 MiB 已给，确认是否可调 |

---

## 五、我方下一步计划

| 步骤 | 内容 | 工时 |
|---|---|---|
| 1 | 集成 noise-c 到 `native/regcore`（Android/iOS） | 1–2 天 |
| 2 | 实现 6 字节记录头 + type=1/2/3 状态机 | 1 天 |
| 3 | 实现 `more` 分片与重组（≤65518 字节/片，上限 1 MiB） | 1 天 |
| 4 | 实现 Baseapp 端口 +10000 映射 | 0.2 天 |
| 5 | 实现 Ping/Pong 与 idle 超时处理 | 0.5 天 |
| 6 | 与 KAT 对拍 | 1 天 |
| 7 | 真机联调（Loginapp + Baseapp 独立握手） | 1 天 |
| **合计** | | **约 6 天** |

---

## 六、临时建议

在你方 KAT 与公钥确认到位、我方完成上述实现之前：

**客户端继续使用 20013（KBE 原始端口）验证静态协议表。**

原因：

1. 静态协议表是独立于网关的改造，可单独验证；
2. 20013 仍在你方监听（我方实测确认 `20013 LISTEN`）；
3. 若继续指向 30013，只会持续产生 `unsupported record version` 日志，无法推进。

我方已将端口临时回退为 20013，先完成静态表的真机验收，
待网关协议实现完成后再切到 30013–30019。

**请确认我方可以这样并行推进。**

---

## 七、需要澄清的一处规范差异

你方文档第 3.3 节记录头为 **6 字节**，第 5.3 节提到「特殊握手记录特殊处理」但未说明
type=1 记录是否也遵循同一 6 字节头。

我方理解：**type=1/2/3 全部使用同一 6 字节头**，仅 body 内容不同。
请确认。

另外第 5.3 节「分片标记 `more`」属于 Noise 明文的第一个字节，
而文档 5.2 又说「明文 chunk 格式：`more(1 字节) | payload`」——
两者一致，但请确认 `more` **在 Noise 加密之前**拼接（即加密输入含 more），
而非在记录头里。我方按「加密前拼接」实现。
