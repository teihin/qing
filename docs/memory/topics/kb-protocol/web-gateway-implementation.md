# 网页版安全网关接入（Noise NK）实施记录

更新：2026-12-15
目标：让 `localhost` 网页调试版也能连 30013 网关，跑与原生一致的加密流程；原生构建时删除。

---

## 一、实现内容

| 文件 | 作用 | 原生构建 |
|---|---|---|
| `assets/scripts/logic/GatewayX25519.ts` | X25519（RFC 7748），ES5 兼容无 BigInt | 删除 |
| `assets/scripts/logic/GatewayNoiseNK.ts` | Noise NK 状态机 + CipherState | 删除 |
| `assets/scripts/logic/GatewaySocket.ts` | WebSocket 封装：记录头 / 分片 / 重组 | 删除 |
| `assets/scripts/logic/GatewayBootstrap.ts` | 注入 kbengine.js，含 WEB_ONLY 标记 | 移除标记段 |
| `assets/scripts/common/GameDef.ts` | 网关开关、公钥、环境 | 保留（原生读配置） |
| `assets/scripts/kbe_scripts/kbengine.js` | Socket 工厂钩子 + Baseapp 端口映射 | 保留（工厂为空则走原生） |
| `tools/strip_web_gateway.py` | 原生构建前删除网页版实现 | — |

---

## 二、三个必须记住的坑

### 坑 1：noble 的 AES-GCM 把 AAD 绑在构造时

```js
// 错：AAD 被忽略，对端 MAC 校验失败
QingRegCryptoLib.gcm(key, nonce).encrypt(plaintext, ad);

// 对：AAD 是 gcm() 的第三个参数
QingRegCryptoLib.gcm(key, nonce, ad).encrypt(plaintext);
```

实测对比（key=00..1f, nonce 全 0）：

```
AAD@构造  : 0ebdb7dd...6b5fa   ← 正确（含 AAD）
AAD@encrypt: 0ebdb7dd...00b63   ← 与不带 AAD 完全相同，证明被忽略
```

**症状**：握手第一条消息成功，第二条开始 MAC 失败。

### 坑 2：Noise NK 的 pre-message 必须混入 h

NK 的 `<- s` 表示 responder 静态公钥是 pre-message。按规范，
`InitializeSymmetric` → `MixHash(prologue)` → **`MixHash(pre-message 公钥)`**。

漏掉第三步，双方 h 不同 → 首次 MAC 校验即失败。

noise-c 源码印证（`handshakestate.c`）：

```c
/* Mix the pre-supplied public keys into the handshake hash */
if (state->role == NOISE_ROLE_INITIATOR) {
    if (state->requirements & NOISE_REQ_REMOTE_PREMSG)
        noise_handshakestate_mix_public_key(state, state->dh_remote_static);
} else {
    if (state->requirements & NOISE_REQ_LOCAL_PREMSG)
        noise_handshakestate_mix_public_key(state, state->dh_local_static);
}
```

### 坑 3：subarray 的 byteOffset 必须 4 字节对齐

noble 内部用 `Uint32Array` 视图访问输入：

```js
// 报错：start offset of Uint32Array should be a multiple of 4
cipher.decrypt(record.subarray(6, 6 + len));
```

解决：加 `alignCopy()`，不对齐时复制一份。

```ts
function alignCopy(src: Uint8Array): Uint8Array {
    if (src.byteOffset % 4 === 0 && src.byteLength === src.buffer.byteLength) return src;
    const out = new Uint8Array(src.length);
    out.set(src, 0);
    return out;
}
```

---

## 三、ES5 兼容性

项目 `tsconfig.json`：`target: es5`，**不支持 BigInt**。

| 原实现 | 改法 |
|---|---|
| X25519 用 `BigInt` | 改 TweetNaCl 风格 `Float64Array(16)` 16 分肢表示 |
| nonce 计数器 `bigint` | 改 `number`，上限 2^53-1（远超实际会话） |

---

## 四、验证结果

### 4.1 X25519 —— RFC 7748 官方向量

```
$ node /tmp/test_x25519.js
  OK   alice public      8520f009...4e6a
  OK   bob public        de9edb7d...2b4f
  OK   shared (a)        4a5d9d5b...1742
  OK   shared (b)        4a5d9d5b...1742
  OK   §5.2 向量         c3da5537...8552
结果: ALL PASS
```

### 4.2 HKDF-SHA256 —— RFC 5869 Test Case 1

```
OKM = 3cb25f25faacd57a90434f64d0362f2a2d2d0a90cf1a5a4c5db02d56ecc4c5bf
      34007208d5b887185865
匹配: true
```

### 4.3 AES-256-GCM —— 与 noise-c 输出逐字节一致

```
key        = 000102...1f
plaintext  = 000102030405060708090a
idx0       = 0ebdb7ddb12985ba00a1a3dde11cb434336f96cc02a1a335c00b63
idx1       = 15d7bdff40f1361906275b925f69922f317b859b81343973cf09e4
```

同时确认 **AESGCM nonce 为大端**（与服务端结论一致）。

### 4.4 Noise NK —— 与 noise-c 跨语言互通（关键）

```
msg1 = 48 字节（32 e + 16 tag）
msg2 = 48 字节
JS       hash = 6b7e770a89bddef5f5df91e48f94f4d93c38f3cdbd84313951791b7072c4fa2e
noise-c  hash = 6b7e770a89bddef5f5df91e48f94f4d93c38f3cdbd84313951791b7072c4fa2e
结果: ALL PASS（完全互通）
```

**这证明 JS 实现符合 Noise 规范，不是自说自话。**

### 4.5 记录头 / 分片 / 重组

```
OK   握手完成后才触发 onopen
OK   小载荷往返（hello-gateway）
OK   空载荷
OK   200000 字节分片并完整重组
OK   65518 字节（单片上界）
OK   65519 字节（跨 2 片）
结果: ALL PASS
```

### 4.6 kbengine.js 集成

```
OK   默认 __USE_GATEWAY = false
OK   关闭时走原生 WebSocket
OK   开启后走工厂
OK   loginapp component = 1
OK   baseapp  component = 2
OK   Baseapp 端口映射 20016 -> 30016 / 20017 -> 30017
OK   30016 不再叠加 / 1 和 0 不动
OK   关闭网关后映射失效
结果: ALL PASS
```

---

## 五、当前配置

```ts
// GameDef.ts
GATEWAY_ENABLED       = true
GATEWAY_SERVER_PUBKEY = "1e3d01387613e41e8a990d3e946c817617e8fe1a1116ac7ac29528fdb18bb73f"
GATEWAY_ENVIRONMENT   = "prod"
```

服务端公钥来自《客户端接口文档》第 5 节「正式服网关公钥」。
**测试服公钥尚未提供**，切换测试环境前需替换。

```ts
// kbengine.js
KBEngine.__USE_GATEWAY          // 由 __setGatewayConfig 控制
KBEngine.__DIAG_NET = true      // 收发诊断日志，排查完可置 false
```

---

## 六、Ping/Pong 与超时

浏览器 WebSocket 在协议层自动回 Pong，**JS 无需实现**。

网关每 30 秒 Ping，浏览器自动 Pong → 存在活动 → 不会触发 120 秒 idle 超时。
因此一期不需要额外心跳代码。

---

## 七、原生构建流程

```bash
# 1. 删除网页版实现
python3 tools/strip_web_gateway.py --write

# 2. 构建 APK / IPA
#    （此时 GatewayBootstrap 的 WEB_ONLY 块已移除，
#      setupGatewaySocket 变为空实现，
#      kbengine.js 回落原生 WebSocket）

# 3. 构建完成后恢复（继续开发用）
python3 tools/strip_web_gateway.py --restore
```

备份目录：`.web-gateway-backup/`（已被 strip 脚本自动创建，勿删除）

**原生端接入 so 后**，改写 `GatewayBootstrap.setupGatewaySocket` 调用原生实现即可，
kbengine.js 与 GameDef 无需再改。

---

## 八、待服务端提供

| # | 项 | 用途 |
|---|---|---|
| 1 | **测试服网关公钥** | 灰度验证，当前只有正式服 |
| 2 | **KAT 文件**（`security_gateway/tests/vectors/*.json`） | 与服务端实现逐字节对拍 |
| 3 | 速率上限 / 并发上限具体数值 | 客户端节流 |
| 4 | 确认 `more` 标记在加密前拼接 | 已按此实现，需书面确认 |
| 5 | 确认 type=1 握手也用 6 字节头 | 已按此实现，需书面确认 |

---

## 九、验证清单（真机/网页通用）

| # | 项 | 预期 |
|---|---|---|
| 1 | 连 30013 握手完成 | 日志出现「建立安全连接」，无 1006 |
| 2 | 登录成功 | 收到 `Client_onLoginSuccessfully` |
| 3 | Baseapp 端口映射 | 日志「20016 -> 30016」 |
| 4 | Baseapp 独立握手 | 出现第二条「建立安全连接 component=2」 |
| 5 | 静态协议表仍生效 | 「跳过 importClientMessages」三条 |
| 6 | 进房 / 出牌 / 结算 | 业务正常 |
| 7 | 断线重连 | 重新握手，无残留会话 |
| 8 | 篡改或错误公钥 | 连接被拒，日志有 `decrypt_failed` 或 `handshake_failed` |

---

## 十、回滚

| 场景 | 操作 |
|---|---|
| 网关有问题，先测静态表 | `GATEWAY_ENABLED = false` |
| 端口回退 | `SERVER_PORT = "20013"` |
| 全部回退 | `git checkout assets/scripts/logic assets/scripts/common/GameDef.ts assets/scripts/GameDataManager.ts assets/scripts/kbe_scripts/kbengine.js` |
