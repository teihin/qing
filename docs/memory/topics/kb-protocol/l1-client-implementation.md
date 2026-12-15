# L1 静态协议表 + 端口迁移：客户端实施记录

更新：2026-12-15
对应服务端结论：《KBEngine L1 静态协议表复验结论｜2026-12-14 21:14 版》

---

## 一、本次改动

### 1. 端口迁移（服务端要求）

```
GameDef.ts
  SERVER_PORT             : "20013" → "30013"
  WEB_KB_WSS_ALLOWED_PORTS: [20013...20019] → [30013...30019]
```

已确认全仓无其他 `2001x` 残留（Java 侧、脚本侧均为空）。
热更 `28800` / 注册 `28802` / 热更独立口 `28804` **未变动**。

### 2. 静态协议表（L1）

用内嵌数据替代三个动态导入：

| 替代项 | 位置 |
|---|---|
| `Loginapp::importClientMessages` | `onOpenLoginapp_login` / `onOpenLoginapp_createAccount` / `onOpenLoginapp_resetpassword` |
| `Baseapp::importClientMessages` | `onOpenBaseapp` |
| `Baseapp::importClientEntityDef` | `onImportClientMessagesCompleted` |

**保留的动态导入**：`Loginapp::importServerErrorsDescr`（错误码表仍由服务端下发）。
服务端的 L1 三点未包含它，因此不纳入静态化范围。

---

## 二、实现要点（三个必须记住的坑）

### 坑 1：装载顺序必须与动态流程一致

动态流程的真实顺序是：

```
1. Client_onImportClientMessages   → 处理消息表（bindReader 用 SDK 原始 datatype2id）
2. Client_onImportClientEntityDef  → importAlias（覆盖 datatype2id 与 datatypes）
3. 实体属性/方法                     → 依赖步骤 2 的结果
```

**如果先处理别名再注册消息，`datatype2id` 已被覆盖**，`bindReader` 会走错分支，
表现为字符串字段被解成单字节或对象。

因此 `__initStaticProtocol` 的顺序固定为：

```
步骤 1  消息表（此时 datatype2id 还是 SDK 初始值）
步骤 2  基础类型与别名（复现 importAlias，会覆盖 datatype2id）
步骤 3  字典与数组（依赖步骤 2 的类型对象）
步骤 4  实体定义
```

### 坑 2：`datatype2id` 的两套编号不能混用

| 表 | 编号体系 | 示例 |
|---|---|---|
| `KBEngine.datatype2id` | **消息参数类型 ID**（SDK 硬编码） | `STRING=1`, `UINT8=2`, `UINT16=3`, `INT32=8`, `FIXED_DICT=18`, `ARRAY=19` |
| `KBEngine.datatypes[utype]` | **实体类型 UID**（服务端下发） | `1=UINT8`, `7=INT32`, `9=STRING`, `22=HALL_INFOS` |

服务端复验结论第 1 条明确警告过这一点。

**实现约束**：写 `datatype2id` 时只能用 `valname`（别名），不能用 `name`（原始类型名）。
若用 `name` 写，会把 `datatype2id["STRING"]` 从 1 覆盖成 9，导致所有字符串字段解析失败。

### 坑 3：`PY_DICT/PY_TUPLE/PY_LIST` 要保留编号但不能注册

```js
// 正确：rawAliases 里 utype=14/15/16 的 kind 是 "unsupported"
// 处理：记录到 __staticUnsupported，只写 datatype2id[valname]=utype，不注册类型对象
```

`datatypes[14/15/16]` 保持 `undefined`，`datatypes[17..25]` 编号不变。

---

## 三、核心实现

### 3.1 开关

```js
// kbengine.js
KBEngine.__USE_STATIC_PROTOCOL = true;   // 置 false 即回落到动态下发
```

### 3.2 数据段（自动生成）

```js
// ==== STATIC_PROTOCOL_BEGIN (自动生成，勿手改) ====
KBEngine.__STATIC_PROTOCOL_RAW = "{...}";
// ==== STATIC_PROTOCOL_END ====
```

字段：`types` / `aliases` / `loginapp` / `baseapp` / `client` / `entities` / 三个 MD5。

生成命令：

```bash
python3 tools/gen_protocol_static.py --write
```

### 3.3 装载与校验

| 函数 | 作用 |
|---|---|
| `KBEngine.__initStaticProtocol()` | 幂等装载，成功置 `__staticReady = true` |
| `KBEngine.__verifyStaticMD5(server)` | 比对 helloCB 下发摘要，不匹配置 `__staticMD5Mismatch` |
| `KBEngine.__staticUnsupported` | 记录 14/15/16 未实现类型 |

### 3.4 摘要不匹配的处理（防止无限重连）

`Client_onHelloCB` 校验失败时：

```js
KBEngine.app.disconnect();
// 刻意不 fire onConnectionState(false) —— 该事件会触发自动重连
return;
```

`GameDataManager.loginDelay()` 增加：

```ts
if (KBEngine.__staticMD5Mismatch) return;   // 协议已变，重连无意义
```

---

## 四、验证记录

### 4.1 静态表与源 JSON 一致性

```
$ python3 tools/check_static_protocol.py

=== 摘要 ===
  OK   baseappProtocolMD5    ABE51B27BDD8C0EE47267D5910FD3AA5
  OK   loginappProtocolMD5   ECE2B843140F9B0F9783576F8198A772
  OK   entityDefMD5          B7F51D3A90BEBDF0EF751744438823CD
=== 数量 ===
  OK   types 25 / aliases 25 / loginapp 9 / baseapp 14 / client 87 / entities 1
=== 别名 name/valname 未混淆 ===
  OK   25 条全部一致
=== 关键抽查 ===
  OK   Account utype=1  属性 70  客户端方法 52  服务端方法 57  cell 0
  OK   gold typeUid = 7

结论: 全部通过
```

### 4.2 装载与编解码（Node 环境）

```
[静态协议表] 装载完成 消息=110 类型=25 未实现=3 实体=1

A. 编解码（Baseapp_loginBaseapp: STRING,STRING）
  OK  id=202  argtype=0  参数 2 个  args 可调用
  OK  解出 user001 / pass123          ← 字符串解析正确（坑 1、2 已修）

B. FIXED_DICT HALL_INFOS
  OK  4 字段，bind 为类型对象

C. ARRAY HALL_INFOS_LIST
  OK  type 已 bind 为对象

D. 无参数消息 Client_onAppActiveTickCB (len=0)   OK
E. 变长消息 Client_onUpdatePropertys (len=-1)    OK
F. datatypes[14/15/16] undefined；datatypes[17] 保留  OK
G. 摘要匹配通过；篡改后正确拒绝并置 mismatch 标记     OK

结果: ALL PASS
```

### 4.3 语法

```
node --check assets/scripts/kbe_scripts/kbengine.js   OK
```

---

## 五、需要真机验收的项（服务端要求）

| # | 验收项 | 预期 |
|---|---|---|
| 1 | 冷启动三项导入请求次数 | **0**（importClientMessages ×2、importClientEntityDef ×1） |
| 2 | 重连后三项导入请求次数 | **0** |
| 3 | 登录 + 切换 Baseapp | 成功 |
| 4 | STREAM 回调 | 正常触发 |
| 5 | 普通无参回调 `Client_onAppActiveTickCB` | 正常触发 |
| 6 | 中文默认值 / gold 初值 | 与动态版一致 |
| 7 | `onEnumHalls` / `onEnumRooms` 非空数据 | 每个字段可读 |
| 8 | 进房 / 出牌 / 结算 / 离房 | 全链路通 |
| 9 | 断线重连 | 成功，且导入次数为 0 |
| 10 | 摘要不匹配时 | 提示升级，不进入游戏，不反复重连 |

验证方法：

```bash
# 冷启动后看日志，应只出现：
#   [静态协议表] 装载完成 ...
#   KBEngineApp::onOpenLoginapp_login: 使用静态协议表，跳过 importClientMessages
#   KBEngineApp::onOpenBaseapp: 使用静态协议表，跳过 importClientMessages
#   KBEngineApp::onImportClientMessagesCompleted: 使用静态协议表，跳过 importClientEntityDef

# 不应出现：
#   KBEngineApp::onOpenLoginapp_login: start importClientMessages ...
#   KBEngineApp::onOpenBaseapp: start importClientMessages ...
#   KBEngineApp::onImportClientMessagesCompleted: start importEntityDef ...
```

---

## 六、回滚方式

| 场景 | 操作 |
|---|---|
| 静态表出问题，临时回落动态下发 | `KBEngine.__USE_STATIC_PROTOCOL = false` |
| 端口回退 | `SERVER_PORT` 改回 `"20013"`，`WEB_KB_WSS_ALLOWED_PORTS` 同步 |
| 完整回退 | `git checkout assets/scripts/kbe_scripts/kbengine.js assets/scripts/common/GameDef.ts assets/scripts/GameDataManager.ts` |

> 服务端保留动态下发兼容，因此 `__USE_STATIC_PROTOCOL = false` 可立即回退到旧行为，
> 不需要服务端配合。

---

## 七、文件清单

| 文件 | 改动 |
|---|---|
| `assets/scripts/common/GameDef.ts` | 端口 30013–30019 |
| `assets/scripts/kbe_scripts/kbengine.js` | 静态表数据段 + 装载 + 4 处跳过 + 摘要校验 |
| `assets/scripts/GameDataManager.ts` | 摘要不匹配时停止自动重连 |
| `tools/gen_protocol_static.py` | 生成脚本（含 aliases） |
| `tools/check_static_protocol.py` | 静态表与源 JSON 一致性校验 |
