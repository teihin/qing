# KBE 登录票据改造方案（二选一：内部 HTTP 校验 / 直连 MySQL 校验）

版本：2026-12-17  
读者：KBE / 游戏服登录链路开发  
配套：NG Poker 客户端、XuanManager（源站 127.0.0.1:8891）、KBE loginapp/baseapp（/home/release/kbe，同一台源站）

---

## 0. 一句话结论

请在 **方案 A（KBE 调用 XuanManager 内部 HTTP 校验接口）** 和 **方案 B（KBE 直连 MySQL 查询并原子消费票据）** 中选一个接入；两者安全语义相同，不要同时各写一套。

KBE 必须做的核心改造只有四步：

1. 在 `Loginapp_login` 的 `clientdatas` JSON 中读取新增字段 `login_ticket`；
2. 在建立任何可用的登录会话之前，用方案 A 或方案 B 校验并消费这张票据；
3. 校验失败、超时、数据库异常一律拒绝登录；不得按客户端自报的 `platform`、`version`、`scene` 豁免；
4. 通过配置开关控制强制校验的上线时机。

本文中 `issueLoginTicket` 签发接口、票据表和内部校验接口由 **XuanManager 侧** 按本契约实现；KBE 侧先按本文完成第 4 节公共改造并选择方案。

---

## 1. 背景：为什么 KBE 登录入口必须改

客户端里的官方签名检查、JS 检查、DEX/so 检查都在攻击者控制范围内：

- 改 JS 可以跳过 JS 里的登录前检查；
- 改 DEX/so 可以绕过原生网关的签名检查；
- 自写客户端可以直接连登录入口。

因此登录的强制点必须在服务端。整体方案：

1. Android 客户端在安全通道 pwd-ws 里完成 **Android Key Attestation**（官方包名 + 官方签名证书摘要 + 本次 challenge + TEE/StrongBox + Verified Boot green）；
2. XuanManager 在校验证明通过且账号登录密码正确后，签发一张 **短时、一次性、绑定账号** 的 `login_ticket`；
3. 客户端把 `login_ticket` 放进 `Loginapp_login` 的 `clientdatas`；
4. KBE 登录入口按本文校验票据，校验不过就不给登录会话。

票据是登录的额外必要条件，不替代原有账号密码校验；密码错误仍然登录失败。

票据要解决的攻击：

- 重签名/改包 APK 拿不到有效票据；
- 改 JS/DEX 或自写客户端拿不到有效票据；
- 票据重放、跨账号使用、过期使用。

**票据不能解决**（另行处理）：游戏内业务作弊、运行时内存修改、热更新 JS 被替换等。

---

## 2. 客户端与协议变化

### 2.1 协议消息不变

仍然使用现有 `Loginapp_login`（loginapp 消息 ID 3），字段顺序和类型不变：

| 字段 | 类型 | 说明 |
|---|---|---|
| clientType | INT8 | 客户端类型 |
| clientdatas | BLOB / 字符串 | UTF-8 JSON，客户端附加数据 |
| username | STRING | 登录账号 |
| password | STRING | 登录密码 |

不需要修改 KBE 协议表、不改 Noise 网关（30013）格式。

### 2.2 clientdatas 增加 login_ticket

客户端原先生成的 `clientdatas` 示例：

```json
{"version":1,"platform":"android","device_id":"7b7e...","scene":"login"}
```

改造后：

```json
{"version":1,"platform":"android","device_id":"7b7e...","scene":"login","login_ticket":"lt1.3a9F..."}
```

- `login_ticket`：字符串；由 XuanManager 签发；每次登录前申请。
- 客户端会保留 `device_id`、`scene` 等原字段，KBE 现有解析逻辑保持兼容（忽略未知字段即可）。
- 如果 `clientdatas` 整体为空、非 JSON、不是对象、`login_ticket` 缺失或不是以 `lt1.` 开头的字符串，必须按「无票据」拒绝登录。

### 2.3 票据格式

```text
lt1.<base64url(32 字节随机数，无 padding)>
```

总长约 47 个字符。票据不是自包含令牌，不需要 KBE 验签；由 XuanManager 或数据库状态验证。请原样传到校验接口/数据库哈希，不要截断、不要转小写。

### 2.4 每次登录重新申请票据

- 客户端每次点击登录、以及断线后重新调用 `KBEngine.login` 之前，都会重新申请一张新票据。
- 每次 `Loginapp_login` 都需要一张未使用过的有效票据。
- 已有 baseapp 实体会话内的普通重连（reloginBaseapp）可沿用原会话机制；但如果该路径能恢复出一个新的登录身份，也必须接入同样的校验，不能成为绕过入口。
- `scene=reconnect` 不构成免票条件。

---

## 3. XuanManager 提供的票据服务（KBE 侧了解）

### 3.1 签发（客户端调用，不由 KBE 调用）

- 通道：现有 `/api/game/pwd-ws`（regsecure 加密安全通道）。
- 新增加密帧 action：`issueLoginTicket`。

请求（加密帧内明文 JSON）：

```json
{
  "action": "issueLoginTicket",
  "account": "k000001",
  "loginPwd": "<登录密码明文，只在加密帧内传>",
  "powNonce": ""
}
```

服务端签发条件：

1. pwd-ws 握手认证通过（设备签名 + 客户端 proof）；
2. Android Key Attestation 校验通过（官方包名 + 官方签名摘要 + challenge + 硬件 TEE/StrongBox + Verified Boot）；
3. 账号存在且 `kbedm.third_marketing_info.player_wxpwd = MD5(loginPwd)`；
4. 频控通过（账号/设备维度）。

响应（加密帧内）：

```json
{
  "ok": true,
  "code": 0,
  "message": "ok",
  "data": {
    "ticket": "lt1.3a9F...",
    "expiresAt": 1734400120,
    "expiresIn": 120
  }
}
```

失败返回错误帧，不签发票据。

当前线上用于证明校验的配置（供了解，不需要 KBE 重复实现）：

```text
registration.android_package_names = com.ngplay.game,com.fireball.qing
registration.android_signature_sha256 = 3362fb28...bcbe（仅正式证书）
registration.attest_mode = enforce
registration.attest_fallback = reject
registration.attest_platforms = android
registration.attest_rollout = 100
```

### 3.2 票据属性

- 默认 TTL 120 秒（可配置，建议 60~180 秒）；以 MySQL 主库 `UNIX_TIMESTAMP()` 为准；
- 绑定登录账号（服务端规范化为小写、去首尾空白）；
- 一次性：校验成功即消费，第二次使用被拒绝；
- 支持服务端主动吊销（`status=2`）；
- 表中只存 `SHA-256(ticket)`，不存明文票据；
- KBE 日志禁止打印完整票据/密码；只记录 `ticket_hash` 前 8 位或哈希前缀。

---

## 4. KBE 侧公共改造（方案 A/B 都必须做）

### 4.1 找到登录处理入口

请游戏服定位：

- `Loginapp_login` 的服务端处理代码；
- `clientdatas` 被解析/传递的位置（不同 KBE 版本可能在 loginapp 的登录处理函数，或 baseapp 的登录回调中）。

**优先在 loginapp 收到 `Loginapp_login` 后、向 baseapp 转发/创建会话前完成校验。**  
如果 loginapp 阶段拿不到 `clientdatas`，则在 baseapp 建立角色绑定/返回登录成功前校验，并确保验证失败时连接被关闭、不产生可用的登录会话。

请在对接记录里写明最终落点函数名/文件，便于双方核对。

### 4.2 解析规则

按 UTF-8 解码 `clientdatas`，解析为 JSON 对象：

- 解析异常 / 空 / 不是对象 → 无票据，拒绝；
- `login_ticket` 不存在、不是 string、不以 `lt1.` 开头 → 无票据，拒绝；
- 不要信任 `platform`、`version`、`scene` 等客户端自报字段做免校验判断；
- 账号传给校验端前按 KBE 与 XuanManager 约定的规范形式：`trim`、`lower`（或原样传给接口，由 XuanManager 归一化；直连数据库时必须自己 `LOWER(TRIM(username))`）；
- 密码仍使用 `Loginapp_login` 原 password，不放进 ticket。

### 4.3 时序

```text
KBE loginapp 收到 Loginapp_login
  → 解析 clientdatas
  → 无 login_ticket：进入失败分支
  → 调用方案 A 或方案 B 校验票据并消费
      ├─ 失败（不存在/过期/已用/账号不符/超时/异常）→ 拒绝登录
      └─ 成功 → 继续原有密码校验 / 账号状态检查 / 分配 baseapp
  → 成功后才返回登录成功
```

推荐在 loginapp 先校验票据，再做密码校验。若实际代码顺序相反，只要**建立登录会话之前**完成且失败不建会话即可。密码错误会消耗票据（客户端下次登录重新申请），这是预期行为。

### 4.4 失败处理

- 必须在登录成功响应、分配 baseapp、返回可用角色会话之前拒绝；
- 关闭连接或返回 KBE 标准 `onLoginFailed`，文案用通用提示：`登录校验失败，请使用官方客户端`；
- 不要把内部错误（内部令牌错、数据库错误、XuanManager 地址、SQL）返回给客户端；
- 不要用「校验异常就放行」的兜底，任何异常一律拒绝（fail-closed）。

### 4.5 日志与监控

建议记录（每条登录一条，不含明文敏感数据）：

```text
ts, usernameHash(或账号脱敏), result(valid/invalid), code, latency_ms, source
```

禁止记录：完整 ticket、登录密码、内部令牌。  
出现 `verify timeout`、`401`、`DB error` 突增时告警。

### 4.6 兼容性与开关

KBE 新增配置项（环境变量或配置文件，按你们方式）：

```text
XUAN_LOGIN_TICKET_REQUIRED=0|1   # 0=只记录/观察，1=强制拒绝
```

- 上线第一阶段设为 0：部署解析与校验逻辑，只记日志（「如果有票据则校验并记录 valid/code，不改变登录结果」；但仍不要在必填判断里放行给正式客户端）。
- 正式强制前必须确认官方 Android 客户端已发布带票据版本、测试账号全部通过。
- 强制后，不得有任何根据客户端字段豁免的代码路径。
- 不要设「没有票据就放过」「校验失败但 platform=ios 放过」「scene=reconnect 放过」这类兜底。

### 4.7 旧客户端与 iOS/Web

- 强制开启后，旧客户端（无票据）登录失败是预期行为；
- iOS/Web 在接入各自应用证明前同样不能豁免（不能用客户端自报 platform 做白名单）；
- 如需业务上暂时保留某些平台的登录，只能由服务端可信配置/账号白名单决定，并接受其不受此机制保护的风险；不能写进客户端可伪造字段判断。

---

## 5. 方案 A：KBE 调 XuanManager 内部 HTTP 校验接口

### 5.1 架构

```text
KBE loginapp ──(localhost HTTP + 内部令牌)──> XuanManager 127.0.0.1:8891
                                              └─ 查 webcm.mgr_login_ticket
                                              └─ 原子 UPDATE 标记已用
                                              └─ 返回 valid/code
```

KBE 不需要数据库权限；XuanManager 负责票据校验与消费。

### 5.2 接口

```http
POST http://127.0.0.1:8891/api/internal/login-ticket/verify
Content-Type: application/json
X-Xuan-Internal-Token: <内部令牌>
X-Request-Id: <可选，KBE 生成的追踪 id>
```

请求体：

```json
{
  "ticket": "lt1.3a9F...",
  "account": "k000001",
  "device_id": "7b7e...",
  "source": "kbe-loginapp"
}
```

| 字段 | 必填 | 说明 |
|---|---|---|
| ticket | 是 | clientdatas.login_ticket 原值 |
| account | 是 | Loginapp_login 的 username |
| device_id | 否 | clientdatas.device_id，仅审计/辅助核对 |
| source | 否 | `kbe-loginapp` 或 `kbe-baseapp`，仅日志 |

成功响应（HTTP 200）：

```json
{
  "valid": true,
  "code": "OK",
  "account": "k000001",
  "playerId": "123456",
  "issuedAt": 1734400000,
  "expiresAt": 1734400120
}
```

业务拒绝（HTTP 200）：

```json
{
  "valid": false,
  "code": "TICKET_USED",
  "message": "登录票据已使用"
}
```

错误码：

| code | 含义 |
|---|---|
| OK | 有效且已消费 |
| TICKET_INVALID | 不存在、格式不对、被篡改 |
| TICKET_EXPIRED | 超过 TTL |
| TICKET_USED | 已消费（重放） |
| ACCOUNT_MISMATCH | 票据账号与 username 不一致 |

HTTP 层：

- `401`：内部令牌错误；记录告警并拒绝；
- `400`：请求体格式错误（KBE bug）；记录告警并拒绝；
- 非 200、连接失败、超时：一律拒绝（fail-closed）。

### 5.3 KBE 侧配置

```text
XUAN_LOGIN_VERIFY_URL=http://127.0.0.1:8891/api/internal/login-ticket/verify
XUAN_LOGIN_VERIFY_TOKEN=<内部令牌；与 XuanManager 的 XUAN_INTERNAL_LOGIN_VERIFY_TOKEN 相同>
XUAN_LOGIN_TICKET_REQUIRED=0|1
XUAN_LOGIN_VERIFY_TIMEOUT_MS=1000
```

- 内部令牌只在服务端环境变量/密钥配置中，不写进客户端、不写进仓库、不打日志；
- KBE 与 XuanManager 当前都在同一台源站，127.0.0.1 可达；若 loginapp 跑在容器/其他主机，使用内网私有地址 + 防火墙仅放行 KBE，不能走公网域名；届时重新确认网络方案；
- HTTP 用短连接池/keep-alive；每次登录最多一次调用，不对同一张票据自动重试（避免已消费后重试导致误判；超时直接拒绝，由客户端重新申请票据）。

### 5.4 Python 接入示意

```python
import json, urllib.request

VERIFY_URL = KBE_ENV["XUAN_LOGIN_VERIFY_URL"]
VERIFY_TOKEN = KBE_ENV["XUAN_LOGIN_VERIFY_TOKEN"]

def verify_login_ticket(username, clientdatas):
    try:
        if isinstance(clientdatas, (bytes, bytearray)):
            clientdatas = clientdatas.decode("utf-8")
        info = json.loads(clientdatas) if clientdatas else {}
    except Exception:
        return False, "TICKET_REQUIRED"
    if not isinstance(info, dict):
        return False, "TICKET_REQUIRED"
    ticket = info.get("login_ticket")
    if not isinstance(ticket, str) or not ticket.startswith("lt1."):
        return False, "TICKET_REQUIRED"

    body = json.dumps({
        "ticket": ticket,
        "account": username,
        "device_id": info.get("device_id", ""),
        "source": "kbe-loginapp",
    }).encode("utf-8")
    req = urllib.request.Request(VERIFY_URL, data=body, method="POST", headers={
        "Content-Type": "application/json",
        "X-Xuan-Internal-Token": VERIFY_TOKEN,
    })
    try:
        with urllib.request.urlopen(req, timeout=1.0) as resp:
            if resp.status != 200:
                return False, "TICKET_INVALID"
            result = json.loads(resp.read().decode("utf-8"))
    except Exception:
        return False, "TICKET_INVALID"   # 超时/连接失败也按拒绝处理
    if result.get("valid") is not True:
        return False, result.get("code", "TICKET_INVALID")
    return True, "OK"

# 在 Loginapp_login 建立会话前调用：
# ok, code = verify_login_ticket(username, clientdatas)
# if not ok: reject_login(...)
```

### 5.5 适用条件与优缺点

适用：KBE loginapp 能发起本地 HTTP 请求。

优点：

- XuanManager 封装票据表结构、哈希、过期、清理、吊销、并发消费；
- KBE 无数据库凭据，不需要改数据库权限；
- 错误码、审计、限流可集中在 XuanManager。

缺点：

- 多一次本地 HTTP 调用（正常 < 数毫秒；需设置 1 秒超时）；
- 依赖 XuanManager 进程可用；它挂了则登录 fail-closed（这是设计目标）；
- 需要配置内部令牌。

---

## 6. 方案 B：KBE 直连 MySQL 校验（无内部 HTTP 调用）

### 6.1 架构

```text
KBE loginapp ──(MySQL 协议，主库)──> 172.22.161.126:3306 / webcm
                                     └─ 表 mgr_login_ticket
                                     └─ 条件 UPDATE 原子消费
                                     └─ 影响行数判断
```

KBE 不需要调用 XuanManager verify 接口；XuanManager 仍负责签发票据并写入同一张表。

### 6.2 数据库信息

- MySQL：当前线上 `172.22.161.126:3306`（与 XuanManager 使用同一个实例/主库）；
- 库：`webcm`；
- 表：`mgr_login_ticket`（由 XuanManager 的 migration 创建）；
- KBE 必须连 **主库**，不能连只读从库，也不能用缓存。

### 6.3 表结构

```sql
CREATE TABLE IF NOT EXISTS webcm.mgr_login_ticket (
  ticket_hash      CHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
  account          VARCHAR(64) CHARACTER SET ascii COLLATE ascii_general_ci NOT NULL,
  platform         VARCHAR(16) NOT NULL DEFAULT '',
  attest_trust     TINYINT NOT NULL DEFAULT 0,
  device_key_hash  VARCHAR(64) NOT NULL DEFAULT '',
  issued_at        BIGINT NOT NULL,
  expires_at       BIGINT NOT NULL,
  used_at          BIGINT NULL,
  used_by          VARCHAR(32) NULL,
  status           TINYINT NOT NULL DEFAULT 0,
  PRIMARY KEY (ticket_hash),
  KEY idx_account (account),
  KEY idx_expires (expires_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```

字段说明：

| 字段 | 说明 |
|---|---|
| ticket_hash | SHA-256(明文 ticket) 的小写十六进制，64 字符；主键 |
| account | XuanManager 写入时已 `LOWER(TRIM(account))` |
| platform / attest_trust / device_key_hash | 签发时服务端记录，供审计，KBE 校验不依赖 |
| issued_at / expires_at | Unix 秒；XuanManager 以主库时间写入，expires_at = issued_at + TTL (默认 120s) |
| used_at | 消费时间；NULL 表示未使用 |
| used_by | 消费方标识，例如 `kbe-loginapp` |
| status | 0=有效，1=已消费，2=吊销 |

### 6.4 原子校验 SQL

在建立登录会话前执行（同一个数据库连接）：

```sql
UPDATE webcm.mgr_login_ticket
   SET used_at = UNIX_TIMESTAMP(),
       used_by = 'kbe-loginapp',
       status = 1
 WHERE ticket_hash = SHA2(?, 256)
   AND account = ?
   AND status = 0
   AND used_at IS NULL
   AND expires_at > UNIX_TIMESTAMP();
```

- 参数 1：明文 ticket 原串（如 `lt1...`），先验格式 `^lt1\.[A-Za-z0-9_-]{43}$`（可选）；
- 参数 2：`LOWER(TRIM(username))`；
- **affectedRows == 1** 才有效并已消费；然后继续原登录流程；
- **affectedRows == 0** 拒绝；如要细分错误码，可再执行一次仅用于诊断的 SELECT：

```sql
SELECT account, expires_at, used_at, status, UNIX_TIMESTAMP() AS now_ts
  FROM webcm.mgr_login_ticket
 WHERE ticket_hash = SHA2(?, 256)
 LIMIT 1;
```

  - 无行 → `TICKET_INVALID`
  - account 不匹配 → `ACCOUNT_MISMATCH`
  - expires_at <= now_ts → `TICKET_EXPIRED`
  - used_at 非 NULL 或 status != 0 → `TICKET_USED`

- 不要用「先 SELECT 判断有效，再 UPDATE」作为放行逻辑；必须以上面带全部条件的 UPDATE 的影响行数为唯一判定。并发重放时只有一个请求能拿到 affectedRows=1。
- 必须确保 UPDATE 已提交（autocommit 或显式 COMMIT）后才返回登录成功；
- 数据库连接失败/超时/报错 → 拒绝登录（fail-closed）。

### 6.5 权限

给 KBE 的数据库账号最小权限（示例，账号/主机按实际）：

```sql
GRANT SELECT, UPDATE (used_at, used_by, status)
   ON webcm.mgr_login_ticket
   TO 'kbe_login'@'127.0.0.1';
FLUSH PRIVILEGES;
```

- KBE 不需要 INSERT/DELETE；票据只由 XuanManager 写入；
- 不要给 KBE 整库权限；
- XuanManager 负责定期清理过期票据（例如删除 `expires_at < UNIX_TIMESTAMP() - 3600` 的行）。

### 6.6 Python 接入示意（pymysql / 你们现有 MySQL 驱动均可）

```python
import hashlib, re, json

TICKET_RE = re.compile(r"^lt1\.[A-Za-z0-9_-]{43}$")

def verify_login_ticket_db(conn, username, clientdatas):
    try:
        if isinstance(clientdatas, (bytes, bytearray)):
            clientdatas = clientdatas.decode("utf-8")
        info = json.loads(clientdatas) if clientdatas else {}
    except Exception:
        return False, "TICKET_REQUIRED"
    if not isinstance(info, dict):
        return False, "TICKET_REQUIRED"
    ticket = info.get("login_ticket")
    if not isinstance(ticket, str) or not TICKET_RE.match(ticket):
        return False, "TICKET_REQUIRED"
    account = username.strip().lower()
    try:
        with conn.cursor() as cur:
            # 必须连主库；affectedRows == 1 是唯一放行条件
            affected = cur.execute("""
                UPDATE webcm.mgr_login_ticket
                   SET used_at = UNIX_TIMESTAMP(), used_by = 'kbe-loginapp', status = 1
                 WHERE ticket_hash = SHA2(%s, 256)
                   AND account = %s
                   AND status = 0
                   AND used_at IS NULL
                   AND expires_at > UNIX_TIMESTAMP()
            """, (ticket, account))
            # 若驱动/事务不自动提交，必须在这里 commit 后再放行
            conn.commit()
    except Exception:
        return False, "TICKET_INVALID"
    if affected != 1:
        return False, "TICKET_INVALID"
    return True, "OK"
```

> 注：不同驱动 `cursor.execute` 返回值语义不同（有的返回行数，有的返回 None），请以 `cursor.rowcount == 1` 为准；并确认使用的是同一主库连接、执行后已提交。

### 6.7 适用条件与优缺点

适用：KBE loginapp 能同步连接 MySQL 主库；或 KBE 已有同步数据库访问封装。

优点：

- 少一个 HTTP 依赖；无内部令牌；
- 本地主库索引查询，延迟低；
- 只靠 MySQL 权限和事务/原子 UPDATE。

缺点：

- KBE 需要数据库账号和 `webcm.mgr_login_ticket` 权限；
- 依赖 XuanManager 的表结构，后续改表需要双方同步；
- KBE 必须严格写对原子 UPDATE、主库和时区（本文已给出）。

### 6.8 不要做的事

- 不要使用只读从库/缓存/本地 Map 做票据判定；
- 不要先 SELECT 再无条件 UPDATE（并发可重放）；
- 不要把 `issued_at`、`expires_at` 与本地时区时间混算，统一用 `UNIX_TIMESTAMP()`；
- 不要用 KBE 本地时间判断过期（除非与主库时钟严格同步；直接用 SQL 更安全）。

---

## 7. 方案对比与选择建议

| 对比项 | 方案 A：内部 HTTP | 方案 B：直连 MySQL |
|---|---|---|
| KBE 需要改什么 | 调本地 HTTP 接口 | 直接执行 UPDATE/查询 |
| KBE 数据库权限 | 不需要 | 需要 `webcm.mgr_login_ticket` 的 SELECT/UPDATE |
| 内部令牌 | 需要 | 不需要 |
| XuanManager 需要实现 | 票据表 + 签发 + verify HTTP 接口 | 票据表 + 签发 |
| 依赖 | XuanManager 8891 服务 | MySQL 主库 |
| 性能 | 本地 HTTP，正常毫秒级；超时 1s | 本地 SQL，通常更快 |
| 安全边界 | XuanManager 集中校验/消费；KBE 无 DB 凭据 | 依 KBE 的 DB 权限/原子 SQL 正确性 |
| 部署顺序 | XuanManager 先上线接口；KBE 接调用 | XuanManager 先建表写票据；KBE 同时上线 SQL |
| 故障影响 | XuanManager 不可用 → 拒绝登录 | MySQL 不可用 → 拒绝登录 |

选择建议：

- KBE loginapp 能方便地发本地 HTTP、希望少动数据库权限 → **选 A**；
- KBE loginapp 已有同步主库访问能力、不想多一层链路、愿意按本文 SQL 原子消费 → **选 B**；
- **不要 A、B 同时做互相兜底**。如果为了灰度需要切换，用服务端配置明确选择其一，不能出现「A 失败后查 B 放行」或「B 失败后调 A 放行」。

---

## 8. 必须先解决的安全前提（XuanManager 侧）

以下问题 XuanManager 侧在票据上线前必须先修，KBE 侧不需要写相关逻辑，但需要知道：

1. **不得信任客户端自报 platform**：当前 XuanManager 的证明策略按握手包里的 `platform` 字段决定是否校验；改包客户端上报 `ios`/`web` 可能跳过证明。必须改为：所有签发登录票据的会话都验证 Android Key Attestation，或具备服务端可信的平台标识；iOS/Web 接入各自应用证明前不能签发登录票据。
2. **注册/改密通道同样要收紧**：上面第 1 点也影响 reg-ws/pwd-ws 的证明校验；不能按客户端自报 platform 豁免。
3. **老设备/解锁设备兼容**：不支持 Key Attestation 的设备（老 Android、Bootloader 解锁、Root、非 green Verified Boot）拿不到票据，强制后无法登录；这是产品策略决定。只能在 XuanManager 服务端配置/账号白名单做受控灰度，不能让 KBE 按客户端字段豁免。
4. **热更新完整性**：热更 manifest 签名/原生验签是独立待办；否则官方 APK 仍可能运行被替换的热更 JS。

---

## 9. 联调与验收用例

| 编号 | 场景 | 期望 |
|---|---|---|
| T1 | 官方签名 APK，XuanManager 签发有效票据，正确账号密码登录 | 登录成功；票据校验 valid；票据表 used_at 非空/status=1 |
| T2 | clientdatas 无 login_ticket / 空串 | 拒绝，不建会话 |
| T3 | login_ticket 为随机字符串/格式错误 | 拒绝（TICKET_INVALID） |
| T4 | 签发后等待超过 TTL 再登录 | 拒绝（TICKET_EXPIRED） |
| T5 | 同一票据连续登录两次 | 第一次成功，第二次拒绝（TICKET_USED；affectedRows=0） |
| T6 | 用账号 A 的票据登录账号 B | 拒绝（ACCOUNT_MISMATCH） |
| T7 | 重签名/改包 APK 调 `issueLoginTicket` | XuanManager 证明校验失败，不签发；KBE 无票拒绝 |
| T8 | 停掉 XuanManager 或阻塞 8891（A） / 停 DB 主库（B） | KBE 拒绝登录（fail-closed） |
| T9 | clientdatas.platform 改为 ios/web 且无票 | 仍拒绝（KBE 不按 platform 豁免） |
| T10 | 正常断线重连 | 客户端申请新票据，KBE 校验通过后登录成功 |
| T11 | 旧客户端（无票据） | 强制开启后被拒绝 |
| T12 | 用同一票据并发发起两次登录 | 至多一个成功；另一个 TICKET_USED/affectedRows=0 |

方案 A/B 都要跑 T1~T12；B 额外确认使用的是主库（可在主库查 used_at/status），A 额外确认 401 令牌错误/超时均拒绝。

---

## 10. 上线顺序与回滚

1. XuanManager 上线票据表/签发逻辑，KBE 按选定方案完成代码（开关 `XUAN_LOGIN_TICKET_REQUIRED=0` 先观察，不影响现网）。
2. 客户端发布新版本（登录前申请票据并写入 `clientdatas.login_ticket`）。
3. 用测试账号验收 T1~T12，确认官方 Android 全流程成功、重签名包登录失败。
4. 打开 `XUAN_LOGIN_TICKET_REQUIRED=1` 强制校验；观察日志/指标。
5. 紧急回滚只能关闭开关恢复旧流程（这会临时失去票据保护）；修复后重新开启并补测。

KBE 新增配置汇总：

```text
# 公共
XUAN_LOGIN_TICKET_REQUIRED=0|1

# 方案 A 使用
XUAN_LOGIN_VERIFY_URL=http://127.0.0.1:8891/api/internal/login-ticket/verify
XUAN_LOGIN_VERIFY_TOKEN=<与 XuanManager XUAN_INTERNAL_LOGIN_VERIFY_TOKEN 相同>
XUAN_LOGIN_VERIFY_TIMEOUT_MS=1000

# 方案 B 使用
# 使用 KBE 自己的 MySQL 主库连接配置（host 172.22.161.126:3306，db webcm）
# 确认数据库账号对 webcm.mgr_login_ticket 有 SELECT/UPDATE 权限
```

---

## 11. 给 KBE 的改造清单

- [ ] 选择方案 A 或方案 B（在对接记录中写明）。
- [ ] 定位 `Loginapp_login` / `clientdatas` 服务端处理函数与落点（优先 loginapp）。
- [ ] 按第 2、4 节解析 `clientdatas.login_ticket`；缺失/非法一律拒绝。
- [ ] 方案 A：实现 HTTP 调用、内部令牌、1 秒超时、非 200/valid!=true 拒绝、日志。
- [ ] 方案 B：确认连主库；实现条件原子 UPDATE + rowcount==1；提交后再成功；异常拒绝；申请最小权限账号。
- [ ] 确保失败发生在分配 baseapp/返回登录成功之前；不建可用会话。
- [ ] 不按 platform/version/scene 豁免；不保留「无票据放行」路径。
- [ ] 加 `XUAN_LOGIN_TICKET_REQUIRED` 开关与上线观察。
- [ ] 完成 T1~T12 联调用例并保留日志证据。
- [ ] 明确写回：实际落点函数名、选择的方案、数据库账号/权限（若 B）、接口地址/令牌配置来源（若 A）。

---

## 12. 附：客户端 clientdatas 示例与票据签发时机（参考）

官方 Android 客户端登录流程：

```text
用户点击登录
  → 客户端先经 pwd-ws 安全通道调用 issueLoginTicket
      （握手阶段携带 Android Key Attestation；XuanManager 验证通过 + 校验登录密码）
  → 收到 login_ticket
  → DeviceIdentityManager 生成 clientdatas：
      {"version":1,"platform":"android","device_id":"...","scene":"login","login_ticket":"lt1...."}
  → KBEngine.login(username, password, clientdatas)
  → KBE loginapp 验证票据后放行
```

KBE 侧不需要也不应该自己验证 Android Key Attestation 证书链或解析 APK 签名；它只验证 XuanManager 签发的票据（方案 A 调接口 / 方案 B 查表）。
