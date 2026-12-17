# KBE 登录票据改造方案（方案 B：异步主库校验）

> 版本 v2.4 · 2026-12-17 · 评审意见已全部并入，待实施。
> 涉及 NG Poker 客户端、XuanManager、KBE Loginapp、interfaces 和 dbmgr。

## 1. 方案结论

**XuanManager 签发，KBE interfaces 使用现有异步数据库接口校验并消费。** 强制模式下，密码、防盗号和票据均通过后，才向引擎返回登录成功。票据消费使用一次主库条件 `UPDATE`。

客户端沿用 `Loginapp_login`，在 UTF-8 JSON `clientdatas` 增加 `login_ticket`。原有消息 ID、字段顺序和 Noise 封装保持兼容。账号校验在现有 `onRequestAccountLogin` 回调链完成。引擎侧适配限于登录附加数据的回包和自动建号传递。

票据绑定账号，持票者仍须通过现有账号密码和防盗号校验。消费时没有设备或连接绑定，所以有效票据的持有者可能使用它；本期不将客户端自报的 `device_id` 作为票据绑定依据。后续如需增强，应绑定服务端验证的设备公钥或登录连接。官方 APK 保持签名不变、运行时 Hook 或篡改热更 JS 仍可能取得票据，热更新完整性和运行时完整性属于独立工作。

## 2. 客户端与签发方契约

- 客户端在 `pwd-ws` 加密帧内调用 `issueLoginTicket`，请求携带 `account`、`loginPwd`，`powNonce` 沿用签发接口约定。成功后将 `data.ticket` 作为 `clientdatas.login_ticket` 提交，`expiresAt`、`expiresIn` 仅供客户端提示。每次新发起 `Loginapp_login` 申请新票，包含完整重新登录。`reloginBaseapp` 仅恢复已有存活实体，沿用引擎的会话凭据。
- 票据由 32 字节安全随机数编码为无 padding 的 base64url，前缀 `lt1.`，总长 47 字符。服务端按 `re.fullmatch(r"lt1\.[A-Za-z0-9_-]{43}", value)` 验格式，随后以票据原文计算 SHA-256 小写 hex。
- `clientdatas` 沿用引擎 1024 字节上限。按严格 UTF-8 解码，JSON 根必须为对象，拒绝重复键。复用 `interfaces` 现有的登录数据解码和重复键检查。一次解析供票据和防盗号取值，原有防盗号字段校验规则继续生效。
- 签发绑定 KBE 接受的登录账号，双方对已校验的 ASCII 登录名统一 `strip().lower()`。KBE 原有密码查询仍使用原登录名。
- XuanManager 先校验 `pwd-ws` 会话、Android Key Attestation 和登录密码，再签发。证明校验须核对可信证书链、一次性服务端 challenge、包名和发布签名、硬件安全级别及 Verified Boot。签发策略以服务端核验结果为准。客户端自报的 `platform`、`version`、`scene` 仅供业务处理或客户端提示使用。
- 签发入口沿用账号及设备频控，密码失败使用通用响应。正式发票前按第 2.2 节确认同一签发入口覆盖的账号范围与 KBE 要求一致，包括仍需运营的特殊账号。
- 签发和消费均以 MySQL 主库时间为准，默认 TTL 120 秒。票据表保存摘要，XuanManager 负责建表、签发、吊销和清理。

### 2.1 票据表

~~~sql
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
~~~

`status` 为 0 时允许消费，1 表示已消费，2 表示已吊销。`used_at` 为 `NULL` 表示尚未消费。

### 2.2 特殊登录账号与入口清单

强制开启前必须按目标环境实际配置盘点所有可登录账号和入口，不能只检查普通账号路径：

| 类别 | 识别或配置位置 | 强制开启前处理 |
| --- | --- | --- |
| 普通玩家账号 | `scripts/interface/kbemain.py::onRequestAccountLogin` 的 `third_marketing_info` 路径 | 使用可证明的官方客户端取票后登录 |
| `legacy_boss` 特殊账号 | `scripts/data/d_users.py` 的 `config["account"]["boss_loginname"]` | 可迁移到取票渠道，或明确列入服务端受控白名单 |
| 防盗号白名单账号 | `scripts/data/d_halls.py` 的 `anti_theft_bypass_accounts` | 白名单只解决防盗号校验，不自动免除票据校验；需单独确认取票方式 |
| 运营机器人、worker 等自动化账号 | 运营配置及实际启动参数；仓库中的 `scripts/bots` 不能直接证明其走 `Loginapp_login` | 盘点实际登录入口；走 `Loginapp_login` 的必须能取票或纳入服务端受控白名单/受控入口 |

- 强制模式下所有新 `Loginapp_login` 统一要求票据，非 Android 来源没有有效证明时无法取票，必须先迁移或确定停用安排。
- 例外只能由服务端可信配置明确账号范围和启停状态，不能根据客户端上报的 `platform`、`version`、`scene` 豁免。
- 账号盘点结果作为上线前确认项，不在票据校验代码中另建账号身份系统。

## 3. KBE 登录调用顺序

校验落点为 [scripts/interface/kbemain.py](<../scripts/interface/kbemain.py#L325>) 的 `onRequestAccountLogin`，在 `_closeRequestAccountLogin` 中汇合普通账号和 `legacy_boss` 两条路径。`scripts/login/kbemain.py::onRequestLogin` 继续承担轻量入口检查。

1. 登录入口读取本次请求的 `login_ticket_required`。强制模式先检查账号和票据的基本格式。缺票或格式不符立即返回通用票据失败，既不占用密码守卫，也不发密码查询或票据 SQL。
2. 进入原密码守卫，执行现有异步密码查询与防盗号校验。密码错误及防盗号拒绝沿用各自的原有结果和计数语义，两者都不消费票据。
3. 密码和防盗号均通过后，强制模式执行一次票据 `UPDATE`。普通账号、`legacy_boss` 及防盗号白名单在此汇合。仅成功消费才从 `accountLoginResponse` 返回 `SERVER_SUCCESS`。
4. 票据失败、DB 异常或等待超时返回通用失败。明确的票据拒绝可使用 `SERVER_ERR_OP_FAILED`，数据库或超时可使用 `SERVER_ERR_BUSY`，联调确认客户端文案。票据拒绝释放守卫占位并保留已有失败次数。
5. 格式合法但内容无效的票据仍会先进入原密码查询，密码通过后执行 `UPDATE`，影响行数为 0 时拒绝。这是保证密码错误不消耗票据的已知成本；**不要把票据消费提前到密码校验之前**。本期不新增专用限流，若实际压力需要再单独评估轻量的无效票据限流，且不改变上述顺序。

### 3.1 异步回调和密码守卫

- 用 `guard_ticket` 表示 `guard.begin_attempt` 的占位，用 `login_ticket` 表示客户端凭证，两者独立。强制登录在票据结果出来前保留占位。密码错误结算 `failure`，票据拒绝、数据库失败或超时结算 `abort`，全部校验通过结算 `success`。
- 每次强制登录使用一个回调闭包，保存请求是否已结束的状态。在 `interfaces` 事件循环上统一完成回复和守卫结算，各执行一次。原守卫自己的故障处理策略与票据强制策略独立。
- 为整段异步校验设总截止时间，从 `interfaces` 受理本次请求起算。首轮测试取 3 秒，联调核对正常耗时并确保明显短于运行环境的守卫在途窗口和 Loginapp 请求有效期。使用现有 `KBEngine.addTimer` 单次定时器和单调时钟。到期先标记请求结束，再回复失败并结算 `abort`。正常结束时取消定时器。密码查询和票据回调先检查请求是否已结束，已结束直接丢弃。若定时器尚未执行但截止时间已到，由该回调走同一超时失败出口。`accountLoginResponse` 按登录名匹配在途请求，因此旧回调即使返回成功也不得再调用它。
- 若 DB 已提交消费但回调超时，票据仍视为已用。客户端下次申请新票，服务端不自动重试或补偿恢复票据。

## 4. 主库原子消费

通过 `KBEngine.executeRawDatabaseCommand(sql, callback)` 复用现有 dbmgr 异步连接。归档 `server/tools/interfaces/interfaces.cpp` 中 `onExecuteRawDatabaseCommandCB` 的回调顺序为 `(resultSet, affectedRows, lastInsertID, errorMsg)`。仅无错误、`affectedRows == 1` 且原登录请求仍有效时允许登录继续。

~~~sql
UPDATE webcm.mgr_login_ticket
   SET used_at = UNIX_TIMESTAMP(), used_by = 'kbe-interfaces', status = 1
 WHERE ticket_hash = '<Python 计算的 64 位小写十六进制摘要>'
   AND account = '<已校验并归一化的 ASCII 账号>'
   AND status = 0 AND used_at IS NULL
   AND expires_at > UNIX_TIMESTAMP();
~~~

- `ticket_hash` 在 Python 中用 `hashlib.sha256(ticket.encode("ascii")).hexdigest()` 计算，并断言恰为 64 位小写 `[0-9a-f]`；摘要格式异常不得拼接 SQL。
- 账号先经过 KBE 现有账号格式校验；普通账号使用 `tools.is_valid_player_wxid`（`^[A-Za-z0-9]{6,16}$`），`legacy_boss` 等特殊账号必须由明确的受控账号清单或同样严格的格式规则覆盖。任何账号都不得包含引号、反斜杠、空白或控制字符；校验通过后复用现有 `_sql_escape()` 再拼接。
- 现有 `executeRawDatabaseCommand` 只接受 SQL 字符串，未暴露绑定参数，不为本功能引入新的数据库驱动或改动 dbmgr 通用接口；SQL 只拼接固定表名、列名、常量和上述已校验的摘要、账号。明文票据仅在解析、验格式及计算摘要阶段使用。失败直接以影响行数判定，不额外查询失败原因。
- 在目标环境验证 `databaseInterfaces/default` 实际连接到 `webcm` 和 `kbedm` 所在的主库，单条 `UPDATE` 自动提交，并从独立连接确认回调成功后可见已消费状态。验证 DB 停机和没有回调的情况下，登录按第 3.1 节结束。
- XuanManager 建表后，按实际 dbmgr 数据库账号和游戏机私网来源授权。仅授予 `webcm.mgr_login_ticket` 的 `SELECT` 和 `used_at`、`used_by`、`status` 三列的 `UPDATE` 权限。该阶段继续使用原有异步接口及连接配置。

## 5. 票据数据的处理边界

**开始使用带票客户端前，就要验证回包和首次建号两条链路。** 这项要求同时适用于开关开启和关闭状态。Python 返回清理后的 `extraDatas` 只覆盖其中一条路径。

| 数据出口 | 归档依据 | 实施约定 |
| --- | --- | --- |
| KBE 登录失败回包 | `loginapp.cpp:1139` 回传 `datas`。引擎早期拒绝时尚未到达 `interfaces` | 对仍携带客户端原始 `datas` 的早期错误，回包附加数据使用空 BLOB。保留明确由服务端生成的状态信息。客户端继续按错误码处理失败 |
| Python 登录回复 | `interfaces.cpp:693–694` 分别传递 `postDatas` 与 `extraDatas` | 成功和失败均用清理后的字节串作为 `extraDatas`。有效 JSON 仅移除顶层 `login_ticket`，保留已有业务字段。无法解析的数据使用空 BLOB，已确认的历史兼容值继续沿用 |
| 首次自动建号 | `dbtasks.cpp:1631、767` 将原始 `postDatas` 交给建号，MySQL `kbe_table_mysql.cpp:770–791` 写入账号表 `bindata` | 清理后的数据也须替换登录请求的 `postDatas`，再交给 dbmgr。用新账号验收实际写入结果 |

**必做的最小引擎适配。** 引擎侧回包和首次自动建号数据清理是必做项，不是可选项。在 `interfaces` 的内部 Python API `accountLoginResponse` 增加一个可选的清理后 `postDatas` 参数，保留现有四参数调用行为。本项目登录回复统一显式传入同一份清理后的数据，分别用于 `extraDatas` 和 `postDatas`。传入空 BLOB 时按空数据发送。现有 C++ 组件间报文布局继续沿用。该适配和 Loginapp 早期回包处理必须实际修改到目标版本并重新编译相关引擎组件，不能只改 Python；目标二进制若与归档不同，先核对再适配。

解析后尽早计算票据摘要。后续回调使用摘要、原有校验所需字段及清理后的回包数据。联调同时检查 interfaces、dbmgr、自动建号 `bindata` 及客户端回包。

## 6. 开关和上线顺序

在现有 `d_halls` 热加载配置中增加布尔值 `login_ticket_required`。首次部署默认 `False`。

| 生效值 | 登录行为 |
| --- | --- |
| `False` | 沿用原登录校验，零次票据查库或消费。继续处理敏感附加数据 |
| `True` | 按第 3 节强制校验，缺票、无效票及校验异常均拒绝 |

开关只接受明确的布尔值。配置读取或热加载异常时沿用最后一次已确认的有效值。首次上线通过启动配置确认实际生效值，后续通过测试登录确认变更生效。`auto_reload` 可能吞掉加载异常，运维改值前做 Python 3.7.3 兼容性检查，并用测试登录验证。一次登录使用入口读到的开关值，切换只影响后续新登录。

本期不新增 Redis、独立票据服务、同步数据库驱动、JWT/自包含令牌、分布式锁或后台线程；不修改 Noise 网关协议。

1. 测试服先准备签发、建表、授权和敏感数据适配。验证 Loginapp、interfaces 均已加载预期构建，登录链路实际经过票据回调。首次部署所需的组件切换单独排期。
2. 在测试服开启强制校验执行第 7 节。正式服保留关闭状态，先完成兼容客户端发布。
3. 按第 2.2 节完成正式服账号和入口盘点，确认所有需要保留登录的客户端、设备、运营特殊账号和自动化账号均可取票或已有服务端受控安排，再开启正式服强制开关。开启后统一要求票据；旧版客户端和当前无法取票的 iOS、Web 或 Android 设备须提前完成迁移或确定停用安排。
4. 回滚时显式改为 `False`，确认新登录恢复原流程、票据表零访问且敏感数据处理仍生效。已消费票据状态保留。

## 7. 联调验收

| 场景 | 验收条件 |
| --- | --- |
| 可信客户端取票、正确密码登录 | 主库消费影响一行，独立连接可见已提交，然后才能收到登录成功 |
| 缺票、非法格式、超长或重复键 | 强制模式拒绝，票据格式检查失败时无密码查询、无票据 SQL，密码失败次数不变 |
| 密码错误或防盗号拒绝 | 原错误及密码守卫计数规则保持，票据未消费 |
| 格式合法但内容无效的票据 | 进入原密码查询，密码通过后 `UPDATE` 影响零行并拒绝；不提前消费票据 |
| SQL 输入校验 | 摘要断言为 64 位小写 hex；普通账号通过既有格式校验，特殊账号有明确受控清单；含引号、反斜杠、空白或控制字符的账号被拒绝；数据库授权仅覆盖票据表所需列 |
| 特殊账号与自动化入口 | 按第 2.2 节清单完成盘点；强制模式下可正常取票，或由服务端受控白名单/受控入口处理，不能用客户端自报字段豁免 |
| 跨账号、过期、吊销、重新使用及并发使用 | 不满足条件的更新影响零行。同一票据最多消费一次。并发测试须覆盖 DB 原子更新本身，避免请求只在密码守卫处被串行化 |
| SQL 错误、无回调、回调晚到或重复到达 | 强制登录失败，回复及守卫结算各一次。迟到成功无法放行原请求或同账号的新请求 |
| 失败回包和首次建号 | 用测试票据检查登录早期失败、正常拒绝和成功，包括首次自动建号。回包和账号 `bindata` 均无完整票据，已有设备字段行为正常 |
| 开关热切换及异常配置 | 确认 `False → True → False` 的实际登录结果。关闭后票据表无访问，错误配置沿用最后一次有效值 |
| 签发方验证与登录入口 | 改签名包、无有效证明和客户端自报平台均无法获得可用票据。普通与特殊账号遵循同一强制入口。无 pending login 的 Baseapp 新登录失败，已有实体的合法重连正常 |
| 主库与提交语义 | `databaseInterfaces/default` 连接 `webcm`/`kbedm` 所在主库；单条 UPDATE 自动提交；独立连接可见消费结果；DB 停机或无回调按第 3.1 节失败 |

本次仅更新方案。目标环境的数据库提交语义、引擎适配及客户端覆盖均待实际联调验收。
