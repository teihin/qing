# 游戏登录与通讯加密改造方案

更新：2026-12-14。面向 KBEngine 服务端负责人的实施规格。

## 一、现状（实测）

| 项 | 现状 | 证据 |
|---|---|---|
| KBEngine 版本 | 1.3.12 | `kbengine.js:3152` `clientVersion = "1.3.12"` |
| 客户端传输 | **WebSocket 明文** | `kbengine.js:3081` `protocol = isWss ? "wss://" : "ws://"` |
| 密码 | **明文写入包体** | `:4183` `bundle.writeString(KBEngine.app.password)` |
| 消息体 | 明文二进制 Bundle | 无任何加解密调用 |
| `encryptedKey` 字段 | 存在但**始终为空串** | `:3054`、`:3218` |
| 客户端 RSA/Blowfish 实现 | **完全没有** | 全文件 grep 无命中 |
| 服务端源码位置 | `/home/release/kbe`，root 所有 | 当前账号不可读 |

**结论**：当前链路上，任何一个能抓包的人都能看到明文账号密码、全部游戏指令和服务器返回。
用 WPE 之类的工具可以直接改包，改动不会被发现。

## 二、攻击面（要防什么）

| 攻击 | 现在能否成功 | 说明 |
|---|---|---|
| 抓包读明文 | ✅ 完全可行 | ws 明文，密码直接可见 |
| WPE 改包 | ✅ 可行 | 无完整性校验 |
| 重放攻击 | ✅ 可行 | 无序列号/时间戳 |
| 中间人劫持 | ✅ 可行 | ws 无证书校验 |
| 伪造客户端刷协议 | ✅ 可行 | 协议完全明文可复刻 |
| 反向代理分析 | ✅ 可行 | 协议可读 |

## 三、总体设计：两层加密

关键原则：**传输层加密防「看」，应用层加密防「用」**。两者都要。

```
┌─────────────────────────────────────────────┐
│ 第 1 层：WSS 隧道（TLS + 证书 pin）           │  防抓包、防中间人、防 WPE
├─────────────────────────────────────────────┤
│ 第 2 层：KBEngine Blowfish 通道加密           │  防协议复刻、防自建代理读明文
├─────────────────────────────────────────────┤
│ 第 3 层：登录凭据二次保护（挑战-响应）          │  密码永不明文离开客户端
└─────────────────────────────────────────────┘
```

### 为什么不用"只做 TLS"

TLS 终止在代理上。代理到 KBEngine 之间是明文，抓代理本机就能看。
而且攻击者可以自己写客户端连你的 TLS 代理（跳过 pin），照样能发协议。
所以必须有第 2 层。

### 为什么不用"只做 Blowfish"

Blowfish 的密钥要通过 `encryptedKey` 下发，第一次是明文（用 RSA 加密，见下）。
如果链路本身是明文 ws，攻击者能看到 RSA 公钥和加密后的 key，虽然解不出密钥，
但能看到全部后续流量的密文——虽然安全，但缺少前向保密，且无法防中间人替换公钥。

**两层叠加才完整。**

---

## 四、第 1 层：WSS 隧道（我方实现）

### 4.1 不需要域名和证书

原生 App 用 libcurl，可以跳过系统 CA 验证，改用自己的 pin：

```
1. 自签 CA 生成一次，私钥离线保存
2. 签发 server.crt（CN 任意，如 qing-kb.local），有效期 10 年
3. 把 CA 证书 SHA256 指纹内置到 App（so 内，JS 拿不到）
4. 客户端 TLS 握手时：跳过系统校验，比对对端证书指纹
```

**浏览器（Web 版）**不走这条路——浏览器强制证书可信，Web 版只能维持 ws 或另想办法。

### 4.2 链路

```
App → wss://<高防>:28805 → Go TLS 代理 → ws://127.0.0.1:20013 → KBEngine loginapp
                                    → ws://127.0.0.1:20015 → KBEngine baseapp
```

代理按端口区分 LoginApp / BaseApp，与客户端现有 `WEB_KB_WSS_ALLOWED_PORTS` 逻辑对齐。

### 4.3 服务端负责人要做什么

**什么都不用做。** 第 1 层完全在我方代理层完成，KBEngine 继续监听本机 `ws://127.0.0.1:20013`。

---

## 五、第 2 层：KBEngine Blowfish 通道加密（需要 KB 侧改）

### 5.1 KBEngine 1.3.12 的原生机制

KBEngine 内置 Blowfish 通道加密，流程是：

```
1. 服务端 kbengine.xml 配置 <blowfishKey>32字节密钥</blowfishKey>
2. 客户端 hello 消息里带 encryptedKey 字段
3. 服务端用 RSA 私钥解密 encryptedKey，得到 blowfishKey
4. 之后双向所有包用 Blowfish-CBC 加解密
```

客户端的 `encryptedKey` 字段**已经存在于协议里**（`:3054`、`:3218`），
但当前填的是空串，客户端也**没有实现 RSA 加密和 Blowfish**。

### 5.2 需要 KBEngine 负责人做的事

#### 步骤 1：开启 Blowfish

编辑 `/home/release/kbe/bin/server/kbengine.xml`：

```xml
<!-- 32 字节（256 bit）Blowfish 密钥，自定义随机值，不要用示例值 -->
<blowfishKey>REPLACE_WITH_32_BYTE_RANDOM_KEY</blowfishKey>
```

**注意**：这个 key 是**服务端主密钥**，客户端不该直接知道。见 5.3。

#### 步骤 2：配置 RSA 密钥对

KBEngine 1.3.x 的 Blowfish 密钥交换使用的是**内置在 loginapp 的 RSA 私钥**，
客户端用对应公钥加密 blowfishKey 后放进 `encryptedKey`。

KBEngine 默认在 `server_assets` 或 `res/server/` 下有密钥文件。需要确认：

```bash
ls /home/release/kbe/bin/server/*.pem
ls /home/release/kbe/bin/server/res/server/
```

如果使用默认密钥对，**必须换成自己生成的**（默认 key 在 GitHub 公开，等于没有）：

```bash
openssl genrsa -out kb_private.pem 2048
openssl rsa -in kb_private.pem -pubout -out kb_public.pem
```

把 `kb_public.pem` 交给我方内置到客户端。

#### 步骤 3：确认协议版本兼容

KBEngine 1.3.12 的 Blowfish 是**可选**的，由 `kbengine.xml` 里是否有 `blowfishKey` 决定。
配置后老客户端（不加密）会被拒绝——所以需要**灰度**：

| 阶段 | 服务端 | 客户端 |
|---|---|---|
| 1 | 不开 blowfishKey | 老包照常 |
| 2 | 开 blowfishKey，但保留兼容 | 新包灰度 |
| 3 | 只允许加密 | 全量 |

**KBEngine 原生是否支持"同时接受加密和明文"需要负责人确认**。
如果不支持，必须一次性切换（所有客户端同时更新）。

#### 步骤 4：确认 Blowfish 具体参数

KBEngine 的实现细节需要负责人核对源码：

| 项 | 需要确认 |
|---|---|
| 算法模式 | Blowfish-CBC（KBEngine 默认）还是 ECB |
| IV 来源 | 固定零向量，还是随包携带 |
| Padding | PKCS5/PKCS7 |
| 密钥长度 | 32 字节（256 bit） |
| 加密范围 | 整个 packet，还是仅 payload |
| 是否影响分片（fragment） | KBEngine 消息分片机制在加密之前还是之后 |

**这几项必须从 KBEngine 源码 `src/lib/network/encryption.cpp` 和 `src/server/loginapp/` 确认**，
不能靠猜。请负责人把这几项的实现贴给我方。

### 5.3 更安全的替代：不改 KB，客户端自己做

如果 KBEngine 侧的 Blowfish 改造风险太大（需要重启、可能影响老客户端），
可以退一步：**在协议层之上加一层应用级加密**。

```
明文 Bundle → 我方加密（AES-256-GCM，密钥由登录时的 ECDH 派生）→ 送给 KB
```

但这需要 KB 侧能"透传"任意二进制——即 KB 只当管道，业务逻辑解析前先解密。

**这个方案改 KB 的 assets 脚本即可，不用改 C++**：

```python
# KB 服务端 assets/base/kbemain.py 或 loginapp 的 onLogin 之前
def onHello(self, ...):
    encrypted = ...
    payload = aes_gcm_decrypt(shared_key, encrypted)
    # 再走正常逻辑
```

**这是性价比最高的路径**：只改 Python 脚本，不动 C++，不用重启整个 KB 集群（只需 reload 脚本）。

---

## 六、第 3 层：登录凭据保护（建议同时做）

即使有 Blowfish，密码仍是明文写在包体里（只是被加密了）。
如果密钥泄漏，密码就暴露。

### 方案：挑战-响应

```
1. 客户端连 loginapp，发 hello（带用户名 + 随机 cnonce）
2. 服务端回 challenge（随机 32 字节）
3. 客户端计算：
   password_proof = HMAC-SHA256(password_hash, challenge || cnonce || username)
   password_hash = PBKDF2(password, salt, 100000 次)   ← 注册时算好存本地
4. 服务端：用数据库里的 password_hash 验算 proof
5. **password 本身永不上链路**
```

需要 KB 侧改：

| 位置 | 改动 |
|---|---|
| `loginapp` 的 `onLogin` | 改为接收 proof 而非明文密码 |
| 数据库 | 存 PBKDF2 hash 而非明文/弱 hash |
| 协议 | 增加 challenge 消息 |

工作量：**KB 侧约 2–3 天**（Python + 可能改 C++ 的 loginapp 消息定义）。

---

## 七、实施顺序与分工

| 阶段 | 内容 | 负责方 | 工作量 | 依赖 |
|---|---|---|---|---|
| **P0** | WSS 隧道（自签证书 + pin） | 我方 | 2–3 天 | 高防放通 28805 |
| **P1** | 客户端 Blowfish + RSA 实现 | 我方 | 2 天 | 需 KB 侧提供：RSA 公钥、Blowfish 参数 |
| **P2** | KBEngine 开 blowfishKey | **KB 负责人** | 半天 | 需确认灰度策略 |
| **P3** | 应用级加密（Python 脚本层） | **KB 负责人** + 我方 | 3 天 | 需 KB 脚本结构 |
| **P4** | 登录挑战-响应 | **KB 负责人** | 2–3 天 | 需改 loginapp |
| **P5** | 服务端逻辑加固 | **KB 负责人** | 持续 | 与加密无关但最重要 |

## 八、给 KBEngine 负责人的具体问题清单

请把这些问题和答案回给我方，我方能定客户端实现：

```
1. KBEngine 具体版本？（客户端标记 1.3.12，需确认服务端一致）
2. /home/release/kbe/bin/server/kbengine.xml 里当前有没有 blowfishKey？
3. server_assets 里是否有 RSA 密钥对？路径是什么？是否官方默认？
4. 是否允许换成自签 RSA 密钥对？生成后公钥怎么给我方？
5. Blowfish 实现参数：
   - 模式（CBC / ECB）
   - IV 如何产生
   - padding 方式
   - 加密的是整个 packet 还是 payload
   - 分片（fragment）在加密前还是后
5. 从哪个源文件确认？（src/lib/network/encryption.cpp / loginapp 相关）
6. 是否支持"同时接受加密和明文"的灰度？
7. 换成 blowfishKey 后需要重启哪些进程？预计停机多久？
8. 是否接受在 assets Python 脚本层加应用级加密（不改 C++）？
9. loginapp 的 onLogin 是否可改为挑战-响应？谁改？
10. 当前 20013（loginapp）/20099（baseapp）端口，公网是否可达？
    我方从公网测是 closed，需确认高防是否只转发了部分端口。
```

## 九、我方会交付的内容

| 交付物 | 说明 |
|---|---|
| WSS 代理（Go） | 自签证书 + 证书 pin + 端口映射 |
| 客户端 TLS pin 实现 | 在 so 内做，JS 改不了 pin |
| 客户端 Blowfish 实现 | 纯 JS 或调原生，取决于性能 |
| 客户端 RSA 加密 | 用 KB 给的公钥加密 blowfishKey |
| 协议兼容层 | 老包走明文的过渡逻辑（若 KB 支持灰度） |

## 十、必须强调的边界

**加密只解决"看不见"，不解决"绕过"。**

| 加密能防 | 加密不能防 |
|---|---|
| 抓包读明文 | ✅ 可以防 |
| WPE 改包 | ✅ 可以防 |
| 中间人 | ✅ 可以防 |
| 协议复刻 | ⚠️ 只能提高门槛 |
| **改客户端直接发合法请求** | ❌ **防不了** |
| **内存修改器改本地数值** | ❌ **防不了** |
| **多开/脚本自动化** | ❌ **防不了** |

**这三条必须靠服务端逻辑兜底**：

1. 金币、下注、结算、抽奖概率——**服务端算，客户端只显示**
2. 消息频率限制（单连接每分钟上限、关键操作冷却）
3. 状态机校验（不在正确阶段的操作一律拒绝）

加密是"门锁"，服务端逻辑才是"保险柜"。
