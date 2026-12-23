# KBEngine 协议表导出说明（交付服务端比对）

更新：2026-12-23。配套文件 `kb-protocol-ABE51B27.json`（约 63 KB）。

> **现行状态（2026-12-23 后续决定）**：静态协议表已停用。`kbengine.js` 置 `KBEngine.__USE_STATIC_PROTOCOL=false`，连接/进房恢复由服务器动态下发 `importClientMessages` / `importClientEntityDef`。本 JSON、生成/校验脚本及原生表仅作离线参考与备用，不参与登录；后续协议变更不再维护静态表、无需因此重编/重装客户端。

## 一、数据来源

2026-12-16 及以前的版本从运行中的客户端内存导出，**不是从源码推断**。
2026-12-23 版本按服务端提供的 `Account.def`（带 `action_stats` 属性）在旧 JSON 上增量更新：
新增 1 个客户端可见属性，同步 `utype` / `aliasID` 与服务端实体摘要；未重新连接客户端导出。

导出路径：`assets/scripts/kbe_scripts/kbengine.js` 中的 `KBEngine.__dumpProtocol()`
触发时机：`onImportEntityDefCompleted`（loginapp + baseapp 消息表 + 实体定义全部解析完毕）

## 二、版本摘要

```
serverProtocolMD5   (baseapp)  = ABE51B27BDD8C0EE47267D5910FD3AA5
serverProtocolMD5   (loginapp) = ECE2B843140F9B0F9783576F8198A772
serverEntityDefMD5             = E38850871521C4A1100734885CFB6E32
serverVersion                  = 1.3.12
serverScriptVersion            = 0.1.0
clientVersion                  = 1.3.12
clientScriptVersion            = 0.1.0
```

## 三、数量统计

| 项 | 数量 | 与服务器日志核对 |
|---|---|---|
| loginapp 消息 | 9 | — |
| baseapp 消息 | 14 | — |
| client 消息（服务端→客户端） | 87 | — |
| 实体 | 1（Account） | `import(Account)` |
| 属性 | **71** | `propertys(71)`（新增 `action_stats`，服务端确认新实体摘要 `E3885087…`） |
| 客户端方法 | **52** | `clientMethods(52)` ✅ |
| 服务端方法 | **55** | 2026-12-16 服务端移除两个 Exposed 方法后的值 |
| cell 方法 | 0 | `cellMethods(0)` ✅ |
| 方法合计 | 107 | 52+55+0 ✅ |
| 类型别名 | 59（含别名） | `importAlias(size=25)` 为新增别名数 |

### 2026-12-23 增量（`action_stats`）

服务端 `Account.def` 在 `remark` 之后新增客户端可见属性 `action_stats`（UNICODE / BASE_AND_CLIENT / Persistent / 默认值 `0,0,0,0,0,0`）：

- `action_stats`：`utype=48`、`aliasID=3`、`typeUid=10`、`flags=32`；注释说明为玩家性格评估六类历史累计动作次数（丢/休/敲/跟/大/滚，逗号分隔，客户端只读）。
- 原 `Remark` 之后（含）的属性 `utype` 各顺延 1 位（例如 `club_manage` 48→49、`use_choujiang` 83→84）；运行时注入的 `position`/`direction`/`spaceID`（utype 40000~40002、aliasID 0~2）不变。
- KBEngine v1.3.12 的 `ScriptDefModule::onLoaded` 对客户端可见属性按名称排序后从 `ENTITY_BASE_PROPERTY_ALIASID_MAX(3)` 起分配一字节 `aliasID`；加入 `action_stats`（字母序第一）后，原 67 个可见属性 `aliasID` 全部 +1（`agentID` 3→4 … `wxID` 69→70）。
- 客户端可见方法（52 个 clientMethods、55 个 Exposed baseMethods）及其参数、消息表均未变；`loginappProtocolMD5` / `baseappProtocolMD5` 不变。
- 源：服务端发来的 `Account.def`（26668 字节，`shasum -a 256` 见当日交接）；生成：`python3 tools/gen_protocol_static.py --write`、`python3 tools/gen_protocol_native.py --write`、`python3 tools/sync_native_gateway.py --write`。
## 四、JSON 结构说明

```
{
  "serverProtocolMD5": "ABE51B27...",
  "serverEntityDefMD5": "6FC6E81E...",
  "datatypes": [ { "name": "UINT8", "id": 2 }, ... ],
  "messages": {
    "loginapp": [ { id, name, length, argTypeIds[], argsType[] } ],
    "baseapp":  [ ... ]
  },
  "clientMessages": [ { id, name, length, argTypeIds[], argsType[] } ],
  "entities": [
    {
      "name": "Account",
      "usePropertyDescrAlias": true,
      "propertys":     [ { utype, aliasID, name, defaultVal, type, typeId, flags } ],
      "clientMethods": [ { utype, aliasID, name, argTypeIds[], argTypes[] } ],
      "baseMethods":   [ ... ],
      "cellMethods":   [ ... ]
    }
  ],
  "summary": { ... }
}
```

### 字段含义

| 字段 | 含义 | 权威性 |
|---|---|---|
| `argTypeIds` | **服务器下发的原始参数类型 utype 数组** | ⭐ **权威** |
| `typeId` | 属性的原始类型 utype | ⭐ **权威** |
| `argsType` / `argTypes` / `type` | 由 SDK 反查出的名称 | 仅参考 |
| `length` | -1=变长（由包头 msglen 决定）；0=无参数；>0=定长字节数 | — |
| `utype` | 属性/方法在实体内的 ID | 权威 |
| `aliasID` | 别名 ID；-1 表示未使用别名 | 权威 |
| `flags` | 属性标志位（4=cell, 2=其他，见 KBEngine 定义） | 权威 |

**比对时请以 `argTypeIds` / `typeId` / `utype` / `aliasID` 为准，忽略名称字段。**

## 五、必须告知：datatype2id 存在别名覆盖

导出的类型表显示，**同一个 id 对应多个名字**（服务器多次 importAlias，后写覆盖先写）：

```
id=1  : STD::STRING, BOOL
id=2  : UINT8, DATATYPE, CHAR, DETAIL_TYPE,
        ENTITYCALL_CALL_TYPE, UINT16
id=3  : UNSIGNED SHORT, SERVER_ERROR_CODE, ENTITY_TYPE,
        ENTITY_PROPERTY_UID, ENTITY_METHOD_UID,
        ENTITY_SCRIPT_UID, DATATYPE_UID, UID
id=4  : UINT32, UINT, UNSIGNED INT, ARRAYSIZE,
        SPACE_ID, GAME_TIME, TIMER_ID, ENTITY_UTYPE
id=5  : UINT64, DBID, COMPONENT_ID, INT8
id=6  : COMPONENT_ORDER, INT16
id=7  : SHORT, ENTITY_ID
id=8  : INT32, INT, CALLBACK_ID, COMPONENT_TYPE, INT64
id=10 : PYTHON, UNICODE
id=16 : PY_LIST, VECTOR3
id=18 : BLOB, FIXED_DICT
id=19 : VECTOR2, ARRAY
id=20 : ENTITYCALL, DIRECTION3D
```

### 由此产生的两个矛盾点

**1. 属性类型显示矛盾**

```
guuid  type=UNICODE  typeId=10     → 10 同时是 PYTHON 和 UNICODE
gold   type=INT32    typeId=8      → 8 同时是 INT32/INT/CALLBACK_ID/COMPONENT_TYPE/INT64
```

**2. 消息参数矛盾**

```
Client_onUpdateBasePos
  argTypeIds: [13, 13, 13]
  argsType:   ["FLOAT", "FLOAT", "FLOAT"]
```

`FLOAT` 在类型表里是 id=11，但服务器对这条消息下发的是 **13**（原 UID1）。
说明服务器用 importAlias 把 utype 13 重新定义成了 FLOAT。

**我方结论**：名称映射不可靠，**只能依赖数字 id**。
静态协议表内置时，客户端也只使用 `argTypeIds` / `typeId`。

## 六、7 条参数名显示为 COMPLEX 的消息

```
id=8    Client_onReloginBaseappFailed        length=2  argTypeIds=[3]
id=68   Client_onReqAccountResetPasswordCB   length=2  argTypeIds=[3]
id=69   Client_onReqAccountBindEmailCB       length=2  argTypeIds=[3]
id=70   Client_onReqAccountNewPasswordCB     length=2  argTypeIds=[3]
id=505  Client_onLoginBaseappFailed          length=2  argTypeIds=[3]
id=517  Client_onKicked                      length=2  argTypeIds=[3]
id=524  Client_onControlEntity               length=5  argTypeIds=[8, 6]
```

原因：SDK 的 `bindReader` 对 utype=3 生成匿名闭包，函数名查不回来。
**数字 id 是准确的（3 = SERVER_ERROR_CODE / UID）**，请按源码比对确认类型名。

## 七、请服务端比对的重点

| 序号 | 比对项 | 我方期待的结果 |
|---|---|---|
| 1 | 消息 ID 集合是否与源码一致 | 9 + 14 + 87 条 |
| 2 | 每条消息的 `argTypeIds` 是否正确 | 逐条核对 |
| 3 | 实体属性 `utype` / `aliasID` / `typeId` | 70 条 |
| 4 | 客户端方法 `utype` / `aliasID` / 参数 | 52 条 |
| 5 | 服务端方法 `utype` / 参数 | 57 条 |
| 6 | 别名表是否有我方缺失的类型 | 重点看 FIXED_DICT / ARRAY 系列 |
| 7 | 静态内置可行性结论 | 是否可直接落成静态表 |

## 八、我方下一步

1. 等你比对结果
2. 按差异项修正导出或补齐
3. 客户端实现静态协议表（依赖 L1 关闭下发）
4. 客户端改造初始化时序（hello → 等 helloAck → 再发后续）

## 九、关于初始化时序（回应你的第 9 条）

你指出的两点我方已确认：

| 现状 | 问题 |
|---|---|
| 协议请求在 hello 之前 | 加密握手尚未完成就发明文协议请求 |
| 发 hello 后不等 helloAck 就继续发 | 密钥未派生就开始后续通信 |

**改造方案**：

```
现状：
  connect → importClientMessages → importServerErrorsDescr → ... → hello
改造后：
  connect → hello(带 client_pub + proof)
          → 等待 helloAck(含 server_pub)
          → ECDH + HKDF 派生会话密钥
          → 放行队列：importClientMessages 等全部后续请求
          → 之后所有包 AES-GCM 加密
```

Loginapp 与 Baseapp 各自独立走一次。
此改动在客户端 SDK 层实现，会改变 `KBEngineApp` 的初始化状态机。
