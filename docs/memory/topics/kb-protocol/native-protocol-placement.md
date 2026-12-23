# 原生构建：静态协议表与网关公钥的落位

> **现行状态（2026-12-23 后续决定）**：静态协议表已停用，`__USE_STATIC_PROTOCOL=false`，协议由服务器动态下发；下文 JS 内嵌表/原生 C 表方案仅保留为历史参考与备用，不再参与运行，也不需要随协议更新重编客户端。网关 Noise、公钥仍在原生层。

更新：2026-12-15
目标：原生包（APK/IPA）里不再出现明文协议表与网关公钥，改由原生层提供。

---

## 一、结论：放哪里

| 资源 | 位置 | 形态 |
|---|---|---|
| 静态协议表 | `native/gateway/qing_gateway_table.c` | `const unsigned char[]`，编进 libcocos2djs / framework |
| 网关静态公钥 | 同上 | `const unsigned char[32]` |
| Noise NK 握手 / 加解密 | `native/gateway/qing_gateway_noise.cpp` | 原生代码 |
| X25519 | `native/gateway/qing_gateway_curve25519.c` | 原生代码 |
| JS 桥 | `native/gateway/qing_gateway_jni.cpp`、`native/ios/gateway/QingGatewayBridge.mm` | JNI / ObjC++ |

**不放**：`assets/` 下的任何 .ts/.js、jsc、加密 JSON 资源文件。

---

## 二、为什么不是 jsc / 加密资源

| 方案 | 防 grep | 防逆向 | 结论 |
|---|---:|---:|---|
| JS 字符串（网页版现状） | ❌ | ❌ | 仅调试 |
| jsc / 加密 JSON | 略好 | ❌ | 仍是资源层，路径可被找到并 dump |
| **编进 so / framework** | ✅ | ⚠️ 需逆向 so | **采用** |

诚实边界：**只要 JS 还要解析协议，运行时内存里必然存在明文，Frida 可 dump。**
编进 so 的效果是「发布包里没有明文、不能改一个 JS 文件就替换」，不是「不可提取」。
静态表本身只是 L1 门槛，不是安全边界；业务授权、幂等、结算权威仍在服务端。

---

## 三、数据生成

```bash
python3 tools/gen_protocol_native.py --write
```

输入：`docs/memory/topics/kb-protocol/kb-protocol-ABE51B27.json`（服务端已复验的 21:14 版）
输出：

```
native/gateway/qing_gateway_table.h   — 声明
native/gateway/qing_gateway_table.c   — 协议表 11,655 字节 + 公钥 32 字节
```

公钥写死在生成脚本里，与服务端文档第 5 节一致：

```
1e3d01387613e41e8a990d3e946c817617e8fe1a1116ac7ac29528fdb18bb73f
```

**换环境（测试服）必须改脚本并重新生成**，不要手改 C 文件。

---

## 四、JS 如何取协议表

网页版：`kbengine.js` 内嵌明文（`gen_protocol_static.py` 生成）。
原生版：`kbengine.js` 的静态表块被替换为 `null`，改走原生 provider：

```ts
// assets/scripts/logic/GatewayNative.ts
kb.__nativeTableProvider = function () {
    return nativeProtocolTable();   // JNI/ObjC → qing_gw_get_table()
};
```

`kbengine.js` 的 `__getStaticTable()` 已支持该路径：

```js
var raw = KBEngine.__STATIC_PROTOCOL_RAW;
if ((raw == null || raw === "") && typeof KBEngine.__nativeTableProvider === "function") {
    raw = KBEngine.__nativeTableProvider();
}
```

---

## 五、构建流程

```bash
# 1) 生成原生协议表（协议变了才需要重跑）
python3 tools/gen_protocol_native.py --write

# 2) 同步到各工程副本
python3 tools/sync_native_gateway.py --write

# 3) 清理 JS 侧明文（关键）
python3 tools/strip_web_gateway.py --write

# 4) 构建
#    Creator 构建 APK / Xcode 构建 IPA

# 5) 恢复开发态
python3 tools/strip_web_gateway.py --restore
```

第 3 步会做三件事并自检：

1. 移除 `GameDef.ts` 的 `GATEWAY_*` 常量
2. 移除 `GatewayBootstrap.ts` 的 JS Noise 实现
3. `kbengine.js` 静态表块替换为 `null` + 注释
4. 删除 `GatewaySocket/NoiseNK/X25519.ts`
5. **扫描 `assets/scripts` 确认无公钥与明文表残留**，有残留直接返回非 0

已验证：strip 后 `node --check kbengine.js` 通过，`tsc` 无新增错误；
`--restore` 能逐字节还原（与备份 diff 一致）。

---

## 六、原生构建接入

### Android

`jni/CocosAndroid.mk`（已同时写入 build/ 与 build-templates/，防 Creator 重建丢失）：

```make
LOCAL_SRC_FILES := ... \
                   gateway/qing_gateway_curve25519.c \
                   gateway/qing_gateway_table.c \
                   gateway/qing_gateway_noise.cpp \
                   gateway/qing_gateway_bridge.cpp \
                   gateway/qing_gateway_jni.cpp \

LOCAL_C_INCLUDES := ... $(LOCAL_PATH)/gateway
```

Java 桥：`app/src/org/cocos2dx/javascript/QingGatewayBridge.java`

### iOS

```bash
python3 tools/patch_ios_gateway_project.py --write
```

向两个 `8L.xcodeproj/project.pbxproj` 插入 10 个 fileRef（5 个源文件进 Sources，5 个头文件仅引用）。
已用 `plutil -lint` 验证工程文件合法，`xcodebuild -list` 能正常列出 target。

---

## 七、验证记录

| 项 | 依据 | 结果 |
|---|---|---|
| C X25519 | RFC 7748 §6.1 + §5.2 向量 | ✅ 5/5 |
| C Noise NK ↔ JS | 握手摘要逐字节 | ✅ 一致 |
| C Noise NK ↔ noise-c | 握手摘要逐字节 | ✅ 一致 |
| JS Noise ↔ noise-c | 握手摘要逐字节 | ✅ 一致 |
| C 桥接 | 表/公钥/记录头/双向加解密/篡改拒绝 | ✅ ALL PASS |
| 记录头与分片 | 20 万字节 + 65518/65519 边界 | ✅ ALL PASS |
| NDK 编译 | arm64-v8a（clang++） | ✅ 5 个文件全部通过 |
| iOS 工程 | `plutil -lint` + `xcodebuild -list` | ✅ |

**未验证**（需要真机环境）：

- Android 完整 APK 构建与安装
- iOS 完整 IPA 构建与安装
- 真机连 30013 走原生网关登录

---

## 八、文件清单

| 文件 | 作用 |
|---|---|
| `tools/gen_protocol_native.py` | JSON → C 数组 |
| `tools/sync_native_gateway.py` | 同步到 build/ 与 build-templates/ |
| `tools/patch_ios_gateway_project.py` | 改 Xcode 工程 |
| `tools/strip_web_gateway.py` | 清理 JS 明文 + 自检 |
| `native/gateway/qing_gateway_table.{c,h}` | 协议表 + 公钥（生成） |
| `native/gateway/qing_gateway_curve25519.{c,h}` | X25519 |
| `native/gateway/qing_gateway_noise.{cpp,h}` | Noise NK |
| `native/gateway/qing_gateway_bridge.{cpp,h}` | 会话与分片 |
| `native/gateway/qing_gateway_jni.cpp` | Android JNI |
| `native/android/gateway/QingGatewayBridge.java` | Android Java 桥 |
| `native/ios/gateway/QingGatewayBridge.{h,mm}` | iOS 桥 |
| `assets/scripts/logic/GatewayNative.ts` | 原生路径的 JS 接入（不进 strip） |

---

## 九、已知限制

1. **运行时内存仍有明文**：JS 解析时必然持有协议 JSON，Frida 可 dump。
2. **公钥可被替换的前提消失**：公钥在 so 内，改 JS 无效；但改 so 仍可行（需逆向量级）。
3. **原生网关未真机验证**：C 层与工程接入已验证，端到端还需真机。
4. **一阶段仍是 NK**：只认证网关，不认证客户端；设备身份是后续阶段。
5. **iOS 头文件搜索路径**：Xcode 需要能找到 `gateway/*.h`，工程用 group 相对路径引用，
   若编译报 not found，需在 Header Search Paths 增加 `$(SRCROOT)/gateway`。

---

## 十、真机崩溃与修正（2026-12-15）

### 现象

装到 MI 9 SE（Android 11 / arm64）后，**登录成功后崩溃**。

```
Fatal signal 11 (SIGSEGV), code 1 (SEGV_MAPERR)
fault addr 0xffffffffb524ea00
#09 org.cocos2dx.javascript.QingGatewayBridge.SessionClose+22
#18 JavaScriptJavaBridge::CallInfo::executeWithArgs
#19 JavaScriptJavaBridge_callStaticMethodRegistry
```

### 根因：Cocos 桥不支持 64 位句柄

寄存器显示传入的 session 指针是 `0xffffffffb524ea00`，
而真实堆地址范围是 `0x00000077xxxxxxxx`（同帧 x3/x4/x21）。

**高 32 位被符号扩展成 `0xffffffff`** → Cocos 2.4 的
`jsb.reflection.callStaticMethod` 把 `long` 参数按 int32 处理：

1. 开 session 时返回 jlong 句柄 `0x00000077b524ea00`
2. JS 拿到后传回，C++ 侧收到 `0xffffffffb524ea00`
3. `delete session` 访问野指针 → SIGSEGV

### 修正：改用 int 槽位

| 项 | 原来 | 现在 |
|---|---|---|
| 会话标识 | `void*` 句柄（jlong） | **int 槽位**（0=loginapp，1=baseapp） |
| 二进制数据 | `byte[]` 参数/返回 | **hex 字符串** |
| 会话存储 | `new/delete` | 静态数组 `g_sessions[2]` |

理由：

1. int 在 JS/Java/C++ 间传递无精度损失
2. hex 字符串与现有 `QingRegBridge` 一致（已被证明可靠）
3. 槽位数组天然规避 double-free（关两次安全）

### 验证

```
OK   open loginapp -> slot 0
OK   open baseapp  -> slot 1
OK   reopen loginapp -> slot 0（先关旧）
OK   记录头 01 01 00 00
OK   长度 = 54 字节 hex（48 + 6）
OK   完整记录 type=1 / body_len=48
OK   body 不足被拒 / 非法版本被拒 / 奇数 hex 被拒
OK   未握手 seal 被拒
OK   重复关闭安全
OK   非法槽位 -1 / 99 安全
```

### 教训

**Cocos 2.4 的 `callStaticMethod` 只可靠支持**：
`int / float / boolean / String` 及其组合。

不要用：

- `long`（截断成 int32）
- `byte[]` / `int[]` 作参数或返回值（桥接层处理不完整）

现有 `QingRegBridge` 全用 String 正是这个原因。

### 第二个坑：随机数依赖 JVM 初始化（2026-12-15 二次修复）

槽位模式上线后不再崩溃，但登录时握手失败：

```
[网关] 建立安全连接 addr=ws://...:30013 component=1
[ERROR]: [网关] 握手记录为空
connect close:loginapp
```

#### 根因

`qing_random_bytes`（Android 版）通过 JNI 调 `QingDeviceBridge.RandomHex`：

```cpp
int qing_random_bytes(uint8_t *out, size_t len) {
    JNIEnv *e = env();          // 依赖 g_qing_reg_jvm
    if (!e) return -1;
    ...
}
```

`g_qing_reg_jvm` 只由 `regcore/qing_reg_jni.cpp` 的 `ensure_jvm()` 设置，
而那个函数是 `namespace {}` 内的静态函数，**只有注册通道的 `n_hello` 等会调用它**。

于是：

| 场景 | g_qing_reg_jvm | 随机数 | 握手 |
|---|---|---|---|
| 先注册再登录 | 已设置 | 正常 | 成功 |
| **直接登录（本次）** | **nullptr** | **失败** | **握手记录为空** |

`qing_gw_hs_write_message` 里 `qing_random_bytes(hs->e_priv, 32) != 0` → 返回 -5，
所以 `HandshakeRecord` 拿到空串。

#### 修复（双保险）

1. **gateway JNI 里初始化 JVM**

```cpp
extern JavaVM *g_qing_reg_jvm;

namespace {
void ensure_jvm(JNIEnv *env) {
    if (!g_qing_reg_jvm && env) {
        env->GetJavaVM(&g_qing_reg_jvm);
    }
}
}
```

在 `nativeRegister` 与 `n_session_open` 里调用。

2. **`qing_random_bytes` 优先读 `/dev/urandom`**

```cpp
int qing_random_bytes(uint8_t *out, size_t len) {
    // 优先 /dev/urandom：不依赖 JavaVM 初始化顺序
    FILE *fp = fopen("/dev/urandom", "rb");
    if (fp) { ... return 0; }
    // 失败再回退 JNI
    JNIEnv *e = env();
}
```

这样无论 gateway、regcore 谁先调用，都能拿到随机数。

#### 验证

```
OK   handshake_record
OK   记录头 01 01 00 00
OK   长度 = 54 字节 hex（48 + 6）
随机数可读: YES / 两次不同: YES / 非全零: YES
```

#### 教训

**跨模块共享的全局状态（JavaVM）必须在每个入口都兜住**，
不能假设"另一个模块已经初始化过"。
尤其注册通道和游戏通道是两条独立链路。

### 第三个坑：数组参数导致 CallInfo 析构崩溃（2026-12-15 三次修复）

槽位 + 随机数修好后，登录仍然崩溃，但崩溃点变了：

```
#00 JavaScriptJavaBridge::CallInfo::~CallInfo()+20
#01 JavaScriptJavaBridge_callStaticMethodRegistry+2116
```

崩溃在 **CallInfo 的析构函数**，说明调用本身"通过"了，清理阶段越界。

#### 根因

`ParseHeader` 用了 `[I`（int 数组）做输出参数：

```ts
const lenOut: number[] = [0];
callNative("ParseHeader", "parseHeader:outBodyLen:", "(Ljava/lang/String;[I)I", hex, lenOut);
```

Cocos 2.4 的 `CallInfo` 按 signature 解析出的 `_argSize` 与 `_jargs` 实际长度
对不上（数组类型未正确计入），析构时 `DeleteLocalRef(_jargs[i].l)` 越界，
访问到野引用 → SIGSEGV。

而且这个调用在 `handleRaw` 里——**每次收到服务器数据都触发**，
所以表现为"登录后立刻崩溃"。

#### 修复

`ParseHeader` 改为返回 `"type,bodyLen"` 字符串：

```java
public static String ParseHeader(String hex) {
    String value = nativeParseHeader(hex);   // 内部仍是 int*
    return value == null ? "" : value;
}
```

```ts
const parsed = String(callNative(
    "ParseHeader", "parseHeader:", "(Ljava/lang/String;)Ljava/lang/String;", hex) || "");
const comma = parsed.indexOf(",");
const type = Number(parsed.substring(0, comma));
const bodyLen = Number(parsed.substring(comma + 1));
```

#### 安全签名清单

改造后所有跨桥调用只剩这些类型（**没有任何 `[` 开头的数组**）：

| 签名 | 方法 |
|---|---|
| `()Ljava/lang/String;` | ProtocolTable / ServerPubkey |
| `()Z` | Ready |
| `(I)Ljava/lang/String;` | HandshakeRecord |
| `(I)V` | SessionClose |
| `(I)Z` | SessionReady |
| `(ILjava/lang/String;)I` | SessionOpen / ReadHandshake |
| `(ILjava/lang/String;)Ljava/lang/String;` | Seal / Unseal |
| `(Ljava/lang/String;)Ljava/lang/String;` | ParseHeader |

#### 教训（合并前两条）

Cocos 2.4 `jsb.reflection.callStaticMethod` 的可靠边界：

| 类型 | 可用 | 说明 |
|---|---|---|
| `I` int | ✅ | 参数与返回都行 |
| `Z` boolean | ✅ | 返回可用（现有 Ready 已验证） |
| `F` float | ✅ | — |
| `Ljava/lang/String;` | ✅ | 参数与返回都行 |
| `V` void | ✅ | 返回值位置 |
| `J` long | ❌ | 截断成 int32 并符号扩展 |
| `[I` / `[B` 等数组 | ❌ | **析构越界崩溃** |

**结论：跨桥只传 `int / boolean / String`，二进制一律转 hex。**
