# KBE 登录票据（lt1.*）：XuanManager 签发 + 客户端带票（热更新 8.0.35）

日期：2026-12-17。依据：`服务器文档整理/KBE登录票据改造方案-方案B异步主库校验.md`（v2.4，评审后最终版）。

## 分工与状态

- KBE 侧（Loginapp / interfaces / dbmgr，直连主库 `UPDATE` 原子消费）由对方完成，据用户反馈**已上线**。
- 本次完成 XuanManager 侧（建表、签发、清理）与 NG Poker 客户端（取票、写入 `clientdatas.login_ticket`）。
- XuanManager 新二进制已部署重启（13:59:07），迁移 083 已执行，`mgr_login_ticket` 表已确认存在。
- 客户端已重建 `build/jsb-link` 并生成、上传正式服热更新 **8.0.35**（远端 `version.manifest` 已核对）。
- **未验证**：真机/实际 KBE 强制开关下的端到端取票 + 登录消费（需官方包更新到 8.0.35 后实测）。

## 服务端（XuanManager）改动

| 文件 | 内容 |
|---|---|
| `XuanManager/server/migrations/083_login_ticket.sql` | 新建 `mgr_login_ticket`（字段/索引照文档：ticket_hash PK、account、platform、attest_trust、device_key_hash、issued_at、expires_at、used_at、used_by、status；idx_account、idx_expires） |
| `XuanManager/server/internal/api/login_ticket.go` | 新增：`generateLoginTicket`（32 字节安全随机 → `lt1.` + base64url 无 padding，47 字符）、`hashLoginTicket`（SHA-256 小写 hex + 格式断言）、`normalizeLoginTicketAccount`（trim + lower，`^[A-Za-z0-9_.-]{1,64}$`）、`issueLoginTicketCore`、`RunLoginTicketJanitor` |
| `XuanManager/server/internal/api/password_ws.go` | pwd-ws 加密帧新增 action `issueLoginTicket`；入参 `account`、`loginPwd`；成功回 `data: {ticket, expiresAt, expiresIn}` |
| `XuanManager/server/internal/config/config.go` | 新增 `LoginTicketTTLSeconds`，env `XUAN_LOGIN_TICKET_TTL_SECONDS`，默认 120，范围 30–600 |
| `XuanManager/server/cmd/xuanmanager/main.go` | 启动 `go api.RunLoginTicketJanitor(...)`（启动先跑一次，之后每 10 分钟 `DELETE ... WHERE expires_at < UNIX_TIMESTAMP()-3600`） |
| `XuanManager/server/internal/api/login_ticket_test.go` | 票据格式/唯一性/摘要/账号规范化/未通过证明与坏参数在触库前拒绝 的单测 |

### 签发条件与实现要点

1. **会话**：沿用 `handlePasswordWS` 现有握手（设备签名 + client proof）与账号绑定一致性校验。
2. **应用完整性**：`issueLoginTicketCore` 要求 `session.Trust() >= 2`（TEE=2 / StrongBox=3，`applySessionAttestation` 在 Ready 前已验并 SetTrust）。未过证明（含 iOS/Web、改包、客户端自报平台）返回 `codeAppIntegrityRequired`，不触库。
3. **密码**：与客服票据一致 —— `SELECT player_guuid, player_wxpwd FROM kbedm.third_marketing_info WHERE player_wxid = ?`（用去首尾空白后的原登录名），`md5(loginPwd)` 不区分大小写比对；错误统一「账号或登录密码错误」，不消耗/不泄露。
4. **频控**：沿用 `passwordAccountLimiter` / `passwordIPLimiter`（本次 key：`loginticket-account:<lower>` 与 `loginticket-client:<deviceKey>`；密码错/账号不存在累加，成功清零）。
5. **时间**：`INSERT ... issued_at=UNIX_TIMESTAMP(), expires_at=UNIX_TIMESTAMP()+?` 全在主库算；回读 `issued_at, expires_at` 作为回包的 `expiresAt`，`expiresIn` = TTL 秒。
6. **不落明文**：表只存 `SHA-256(ticket)` 小写 hex；日志只记摘要前 8 位与账号哈希。
7. **吊销**：`status=2` 为吊销（KBE 消费条件 `status=0 AND used_at IS NULL AND expires_at > UNIX_TIMESTAMP()`，写库即可立即失效）；本期未加后台吊销 API。

### 线上验证（2026-12-17 13:59）

- 新二进制 md5 `c8e15eb52c0ea81d22f3299426ea2cd6`（本地交叉编译，CGO 关闭、linux/amd64）；
  旧二进制备份 `bin/xuanmanager.bak-loginticket-202612171400`；`XuanManager started` 13:59:07，health=200。
- 用临时 Go 工具（用 runtime.env 的 DB 配置）直连主库确认：
  `mgr_schema_migration` 有 `083_login_ticket.sql`；`SHOW COLUMNS FROM mgr_login_ticket` 10 列与设计一致；当前 0 行。
- `login_ticket` 签发日志目前 0 条 —— 需等 8.0.35 热更到客户端并实际登录后产生。

## 客户端（NG Poker）改动

| 文件 | 内容 |
|---|---|
| `assets/scripts/logic/PasswordSecureClient.ts` | `PasswordAction` 加 `issueLoginTicket`；新增 `LoginTicketParams` 与 `issueLoginTicket({account, loginPassword})` → 加密帧 `{action:"issueLoginTicket", account, loginPwd, powNonce:""}` |
| `assets/scripts/GameDataManager.ts` | `loginGame`：`createLoginData` 后 `await this.requestLoginTicket(strUserName, strPass)`（pwd-ws 加密通道，8 秒超时）；成功则 `withLoginTicket(loginData, ticket)` 把 `login_ticket` 并入原 clientdatas JSON（保留 version/platform/device_id/scene）；取票失败只记日志、不拦登录（是否强制由 KBE 决定）；取票返回后再检查 `_loginAttempt`/停止标志，过期尝试不发送 |

- **每次 `loginGame` 都取新票**（包括「重连」——本客户端重连经 `KBEngine.Event.fire("login")` → `Loginapp_login`，必须有新票；`reloginBaseapp` 不受影响）。
- 非 JSON 的历史 clientdatas 保持原样，不强行包成 JSON。

### 构建与发布

- Cocos Creator 2.4.13 CLI（`env -u ELECTRON_RUN_AS_NODE ... --path /Volumes/SSD/qing --build "platform=android;debug=false"`）重建成功（14:02）；`build/jsb-link/js backups (useful for debugging)/main.index.js` 中可见 `issueLoginTicket` / `requestLoginTicket` / `login_ticket`。
- `python3 tools/generate_hot_update.py`：产出 `hot-update-output/8.0.35` 与 `ver_8_0_35.zip`（159.90 MB）；同步了 `assets/resources/{project,version}.manifest`，`.hot-update-config.json` 的 `next_version` 已推进到 8.0.36。
- `python3 tools/upload_latest_hot_update.py --config .hot-update-upload-config.prod.json`：上传部署成功；远端 `version.manifest` = 8.0.35，7063 项资源一致。
- 备份：重建前的 `build/jsb-link` 整体备在 `/tmp/qing-build-backup/jsb-link-140140`（本机临时，非长期）。

## 验证记录

```
cd XuanManager/server && go test ./...            全部通过
go test ./internal/api -run LoginTicket -count=1  通过
TS 语法（transpileModule）PasswordSecureClient.ts / GameDataManager.ts  语法 OK
```

## 未完成 / 待联调

1. **真机实测**：官方 Android 包吃 8.0.35 热更 → 登录 → 看 `/www/.xuanmanager/logs/xuanmanager.log` 出现 `login ticket issued`（hash 前缀 + account 哈希 + platform + trust）→ 核对 `mgr_login_ticket` 行状态由 0→1（used_by=kbe-interfaces）。
2. **KBE 强制开关状态**：本次未确认线上 `login_ticket_required` 是否已为 True；如已强制，未更新到 8.0.35 的旧客户端/非 Android 会按设计被拒（需账号/入口盘点与停用安排）。
3. **吊销 API**：目前仅支持 `status=2` 落库吊销；如需后台操作入口另行加。
4. 其它客户端登录入口若后续新增（绕过 `GameDataManager.loginGame` 直接 `KBEngine.login`），需同样带票。

## 补充：localhost 调试票据与安全收尾（2026-12-17 14:30）

- **localhost 调试证明**：客户端只在 localhost/127.0.0.1/[::1]/file: 计算 `debugProof`（`RegSecure.computeLoginTicketDebugProof`），密钥来自 `assets/scripts/logic/LoginTicketDebugKey.ts`（WEB_ONLY 段）；发布构建由 `strip_web_gateway.py` / `strip_build_output.py` 清空，APK/热更新/zip 已扫描不含该密钥。
- **服务端收紧** `issueLoginTicketCore`：trust<2 时只有同时满足 `platform=web`、`session.ClientProofOK()==true`（构建密钥 HMAC）且 debugProof HMAC 正确才签发；Android/iOS/自报其他平台不可走调试分支。所需调试密钥只在服务端 runtime.env `XUAN_LOGIN_TICKET_DEBUG_KEY` 与本地调试源码中存在，发布客户端不含。
- 已部署收紧后的 XuanManager（备份 `bin/xuanmanager.bak-loginticket-v2-20261217`），健康 8891=200；日志显示本地预览旧页面请求里 `client_proof_ok:true` 但 `debug_nonce_len/debug_proof_len:0`，说明页面跑的是不含 debugProof 的旧脚本；已通过 Edge 刷新 localhost:7456，待重新点击登录验证签发成功（日志应出现 `login ticket issued` 或 `accepted via local debug proof`）。
- **构建脱敏补漏**：`build/jsb-link/js backups (useful for debugging)/main.index.js` 曾保留明文调试密钥（未进 APK/热更新 zip）；已扩展 `tools/sanitize_build_output.py` 清理该目录（并做校验），重新扫描 APK、8.0.35/8.0.36 目录与 zip 均无密钥。
- **APK 重建**：Creator 重建后的官方签名 APK（181.62MB，包名 com.ngplay.game，证书 3362fb28…）已于 14:29 覆盖 `app/release/qing-release.apk` 并安装到 MI 9 SE（pid 存活、0 崩溃）；APK 内 index.jsc 含 `issueLoginTicket`。远端热更新仍为 8.0.35，8.0.36 本地产物已脱敏但未上传。
- **待验证**：刷新后的 localhost 登录能否签发成功；真机官方包取票→KBE 消费（KBE 开关由对方确认）。

## Git 说明

## 补充：自动化 worker 取票（2026-12-17 14:52）

- KBE 强制票据后，`XuanManager/agent-client/client.js` 的机器人登录也必须带 `login_ticket`。
- 新增 XuanManager 节点接口 `POST /agent/v1/login-ticket`（`internal/api/login_ticket_agent.go` + `automation_agent.go` 路由）：用 `X-Agent-Token` 租约认证，只允许为 `mgr_automation_robot.worker_id = 当前节点` 的机器人账号签发；票据写 `mgr_login_ticket`，`platform=worker`，其余字段/格式与 pwd-ws 相同（47 字符 lt1、SHA-256、TTL、主库时间）。
- `xuanagent`（`cmd/xuanagent/client.go/main.go/terminal.go`）：注册成功把 lease token 写到 `/tmp/xuanagent-lease-<code>-<pid>.token`（0600）；拉起 worker 子进程时注入 `XUAN_AGENT_SERVER`、`XUAN_AGENT_TOKEN_FILE`、`XUAN_AGENT_TOKEN`。重注册换租约时文件同步更新，子进程每次取票读最新值。
- `agent-client/client.js`：`fireLogin` 改为异步，先 POST 取票，再把 `login_ticket` 并入 clientdatas；每次登录/重连都重新申请；取票失败走 `scheduleRelogin` 退避，不带票直接连接旧行为只在未配置 agent 环境时保留。
- 已部署：XuanManager 新二进制（`bin/xuanmanager.bak-agentticket-20261217`），`agent-client/client.js` 已上传（备份 `client.js.bak-agentticket-20261217`，远端 node --check 通过），`bin/xuanagent` 已上传（备份 `xuanagent.bak-agentticket-20261217`）。
- **待运维**：后台 `mgr_automation_worker` 中 srv-01/srv-02/srv-04 当前均为 `disabled`（14:49 后台操作过停用），运行中的 3 个 xuanagent 还是旧二进制/旧进程。需先在后台恢复节点，再重启三个 xuanagent 进程加载新二进制（重启时保留原 `-server http://127.0.0.1:8891 -client-dir /www/.xuanmanager/agent-client -node /www/.xuanmanager/runtime/node/bin/node` 等参数），否则 worker 仍不会带票。XuanManager 新接口已随二进制上线。

## 补充：登录取票高并发隔离（2026-12-17 15:05）

- 原 `pwd-ws` 全局 8 次/秒、64 连接同时服务改密/客服票据/登录取票，是登录瓶颈；新增独立 `GET /api/game/login-ticket-ws`（`internal/api/login_ticket_ws.go`，注册在注册端口 28802 的前缀循环中），客户端 `PasswordSecureClient.issueLoginTicket` 改走该地址；改密/客服票据仍走 `pwd-ws`。
- 取票专用配额：`loginTicketHandshakeGate = newTokenBucket(800, 2000)`，`loginTicketConnSem = 4096`，hello/auth 读超时 5 秒、ready 后取帧 10 秒；认证后按账号和设备分别过 `loginTicketUserRate = newKeyedTokenBucket(0.5, 6, 10min)`（每 key 稳态 30 次/分、突发 6）。全局桶只兜总入口，匿名慢连接仍建议由高防做连接级 CC。
- `issueLoginTicketCore` 仍要求 pwd-ws 客户端 proof + Android Key Attestation（或 web 调试双密钥条件），服务端票据表、KBE 消费逻辑不变；KBE 登录仍只走主库 UPDATE。
- 已重建并上传正式热更新 **8.0.37**（`version.manifest` 已核对，zip/目录扫描无调试密钥；远程原 8.0.35 被替换），并重新打官方 APK（15:04，181.62MB，证书 3362fb28…）安装到 MI 9 SE（pid 9926，0 崩溃）。
- 服务端新二进制已部署（备份 `bin/xuanmanager.bak-ticketws2-20261217`），8891 health=200、28802 新路由可达；**未做**真实 2000 并发压测/高防 CC 策略配置，属于上线前需压测与边缘防护确认项。

## 补充：登录票据压测（2026-12-17 15:17）

- 用自写 Go 压测器（`crypto/ecdh` + ECDSA + HKDF + HMAC + gorilla/websocket）走完整安全通道 + localhost web 调试 proof，目标为源站回环 `ws://127.0.0.1:28802/api/game/login-ticket-ws`，使用临时账号 `ltloadxxxx`（2100 个，测试后已删除）。
- 结果：
  - 100 并发：100/100 成功，p50 18.6ms、p95 24.1ms、总耗时 25ms；
  - 2000 并发：2000/2000 成功，p50 209.0ms、p95 297.5ms、p99 340.1ms、max 360.2ms、总耗时 364ms（压测器与 XuanManager 同机，存在 CPU 竞争）；
  - 压测累计生成 6208 张 `ltload*` 票据（全部 status=0，未被 KBE 消费）；测试后已删除 6208 张票据与 2100 个临时账号，XuanManager health=200。
- 公网单 IP 直连路径（Mac Node 压测）100 并发仅 5 成功，服务端日志只收到少数 upgrade；失败发生在到达 XuanManager 之前（疑似高防或客户端连接限制），**尚未用分布式公网来源验证高防下的 2000 并发**。
- 未验证：KBE 真实登录消费票据、完整 2000 玩家端到端登录、持续 10 分钟稳定性与高防 CC 策略；上述回环数字仅代表 XuanManager 应用层取票能力。

## 补充：取票端口独立到 28806（2026-12-17 15:25）

- `config.go` 新增 `LoginTicketAddr`（env `XUAN_LOGIN_TICKET_ADDR`，默认 `:28806`）；`NewLoginTicketOnly` + main.go 启动独立 `ticketServer`，只挂 `GET /api/game/login-ticket-ws`（含 `/xuanmanager` 前缀），与注册/改密的 28802 分离。
- 为兼容已在用的 8.0.37 客户端，28802 暂时保留同名路由过渡；新客户端 `PasswordSecureClient.ts` 的 `LOGIN_TICKET_WS_URL` 已改为 `ws://<host>:28806/api/game/login-ticket-ws`。
- 服务端已部署（备份 `bin/xuanmanager.bak-port28806-20261217`、`bin/xuanmanager.bak-port28806b-20261217`；runtime.env 备份 `runtime.env.bak-port28806-20261217`）；回环验证：28802=200、28806=200、8891 health=200，日志 `login ticket endpoint started address :28806`。
- **阻塞**：公网 `<高防域名>:28806` 当前连接超时（curl 000），高防尚未新增 28806 → 源站 28806 的 TCP 映射；在端口对外可达前，**没有上传新客户端热更新/APK**（本地仍为 8.0.37，客户端源码头已指向 28806），避免客户端切到不可达端口导致取票失败。高防放行后需重新构建客户端（下一版 8.0.38）、上传热更新并压测/实测 28806，旧 28802 过渡路由待旧包淘汰后移除。

### 28806 压力测试结果（2026-12-17 15:33）

- 高防 28806 已放行：公网/回环 HTTP probe 200。客户端热更/APK 仍未切 28806（见上）。
- 临时 `ltload0001`..`ltload2100` 账号 + Go 压测器（完整 regsecure handshake + web debug proof + issueLoginTicket）；测试后已删除全部 ltload 票据/账号，XuanManager 8891 health=200。
- **内网回环 127.0.0.1:28806**：100 并发 100/100（p50 13.7ms、p95 24.4ms）；2000 并发 2000/2000（p50 224ms、p95 308ms、p99 336ms、max 370ms、总耗时 376ms）。
- **外网公网 28806（Mac 单 IP）**：100 并发 99/100（p50 517ms、p95 592ms、p99 622ms，1 个 dial unexpected EOF）；随后 200/500/2000 并发全部在 `dial` 阶段被拒（EOF/read timeout），XuanManager 日志没有收到这些 upgrade，确认失败发生在高防/边缘而非应用。约 30 秒后公网 28806 probe 恢复 200（高防临时封禁/限流）。
- 结论：应用层 2000 并发已实测通过；高防对单来源突发有强 CC 限制，需运维核对阈值/按单 IP 正常玩家规模放行；2000 个不同公网来源、KBE 侧消费、持续 10 分钟稳定性未测。

## 补充：构建后彻底清理网页测试代码（2026-12-17 16:22）

- 新增 `assets/scripts/logic/LocalFallback.ts`（原 RegSecure/GameDataManager 的 localhost proof/debugProof 逻辑移入独立模块，仅源码预览使用）。
- `tools/strip_build_output.py` 的 `sanitize()` 新增 `remove_web_only_modules`：在**构建后**直接处理编译 bundle，删除/替换 `GatewaySocket`、`GatewayNoiseNK`、`GatewayX25519`、`RegDebugSecret`、`LoginTicketDebugKey` 模块；`GatewayBootstrap` 与 `LocalFallback` 替换为返回空实现的原生壳；删除 GameDef 的 `GATEWAY_*` 导出及尾部脚本清单中的对应项；verify 增加网页/调试残留拦截。`sanitize_build_output.py` / `generate_hot_update.py` 都复用此逻辑。
- 重建并上传热更新 **8.0.41**（远端 version=8.0.41），APK 16:21 官方签名 `3362fb28…` 已安装真机（pid 19118，0 崩溃）。
- 扫描 APK 与 8.0.41 ZIP：`GatewayNoiseNK/GatewayX25519/GatewaySocket:[/RegDebugSecret[/LoginTicketDebugKey[/GATEWAY_*/__REG_DEBUG_SECRET__/xuan-login-ticket-debug-v1/getDebugBuildSecret/getLoginTicketDebugKey/computeLoginTicketDebugProof/debugNonce/debugProof` 均为 0；仅保留中性壳名 `setupGatewaySocket`/`LocalFallback` 等与原生网关/签名桥标识，以及历史 `Tool` 旧链接口令。旧本地 `8.0.39/8.0.40` 目录/ZIP 是修复前产物，仍含旧网页调试代码，不应再上传。

按 AGENTS.md：用户本次未明确要求提交/推送，**未执行 git commit/push**。工作区同时存在别的任务的未提交改动（Android Attestation 等），本次未触碰或回退那些改动；本任务修改/新增的文件为：上文服务端 6 个文件、客户端 2 个 TS 文件、rebuild 产出的 `assets/resources/{project,version}.manifest`（生成器更新）、`.hot-update-config.json`（本机配置）与本交接文档。
