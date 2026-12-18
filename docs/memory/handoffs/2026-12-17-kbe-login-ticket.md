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

## 补充：iOS 客户端证明取票放行（2026-12-17 17:53）

- 线上日志确认 iOS 取票被拒根因：`issue login ticket rejected: attestation not verified`，`platform=ios trust=0 client_proof_ok=true`；登录票据未签发导致 KBE 返回 `SERVER_ERR_OP_FAILED datas(97/101)`。
- XuanManager `login_ticket.go` 新增 `loginTicketIntegrityMode`：`trust>=2`（Android Key Attestation）保持；`platform=ios && clientProofOK` 允许签发（日志 `issue login ticket accepted via ios client proof`）；localhost web 调试双证明保持原条件；android/web/worker 其他 `trust<2` 仍拒绝。
- 新增单测覆盖 iOS proof 放行、iOS 缺 proof 拒绝、Android `trust=0` 拒绝、大小写平台；`go test ./...` 通过。
- 新二进制已部署：备份 `bin/xuanmanager.bak-iosproof-20261217-175257`，pid 30076，8891/28806 health=200。线上日志 17:53:00 与 17:53:26 已出现 `issue login ticket accepted via ios client proof` + `login ticket issued ... platform=ios trust=0 debug=false`（账号 a000001）。KBE 消费状态待客户端继续登录回归确认。
- 安全边界：iOS 该路径是应用层原生构建密钥证明，不是 App Attest/硬件证明；仍要求正确密码、安全通道握手、设备签名和一次性票据。KBE 未改动。

## 补充：取票失败停止自动重试并弹窗（2026-12-17 18:00）

- 现象：iOS 注册成功但登录密码不一致时，取票返回“账号或登录密码错误”；旧 GameDataManager.loginGame 忽略取票失败继续向 KBE 发无票登录，KBE 返回泛化 SERVER_ERR_OP_FAILED，onLoginFailed 将其当可重试错误每 3 秒重试，直到取票限流。
- 修复 assets/scripts/GameDataManager.ts：requestLoginTicket 返回 {ok,ticket,code,message}；取票失败不再发 KBE 登录，调用 stopLoginOnTicketFailure 关闭 panelLoading、按错误码弹 panelMsgView，并设置 _loginTicketStopped 阻断 loginDelay/重连；手动重新登录会复位该标记。密码错误沿用本机 5 次/10 分钟锁定与“连接异常了，稍事休息”，限流/设备环境/网络错误显示对应文案。
- GameDataManager.ts TypeScript 转译检查 0 诊断；需重新生成热更新后客户端生效（本次未构建/上传）。

## 补充：后台临时限流封禁列表与手动解除（2026-12-17 18:06）

- 后台「封号管理」页新增「临时限流封禁」面板（复用 game.ban.view / game.ban.remove 权限）：列出 passwordAccountLimiter/passwordIPLimiter 内存中当前锁定的账号/设备条目，显示来源（登录取票/客服票据/改密等）、对象、失败次数、封禁时间、预计解除时间、实时剩余秒数倒计时；支持确认后手动解除并写审计日志 game.rate_limit.unlock。
- 后端新增 password_rate_limit_admin.go：GET /api/game/bans/rate-limits、POST /api/game/bans/rate-limits/unlock；仅列出当前已锁定的失败限流，不包含 2 秒恢复的令牌桶瞬时频率限制，也不改变永久游戏封号列表。锁是内存态，重启清空。
- 已部署：XuanManager 新二进制 PID 31827（备份 bin/xuanmanager.bak-rateadmin-20261217-180612），8891 health=200，未登录访问新接口 401；后台前端新构建已发布 web（旧目录备份 web.prev-rateadmin-20261217-180612），远程 asset index-Ci7SA6Oa.js 含面板。
- 验证：go test ./... 通过；web tsc -b 与新增页面 eslint 通过。

## 补充：修复后台限流列表看不到取票封禁（2026-12-17 18:14）

- 根因：XuanManager 同进程内同时创建主后台（8891）、注册/改密/过渡路由（28802）、独立取票（28806）三个 Server 实例，各自 newServer 创建独立 passwordAccountLimiter/passwordIPLimiter；列表接口在主实例查询，a000001 的取票锁实际在 28806 实例，所以为空。
- 修复：新增 SharedPasswordLimiters，main.go 创建一份并传给 NewWithGameDB / NewRegistrationOnly / NewLoginTicketOnly（构造器加可选可变参数，旧调用兼容）；三服务共享账号/设备失败计数器，后台列表和手动解除对 28806/28802 的锁同样生效。补单测：取票实例创建 5 次失败锁，主实例可见并可解除，取票实例观察解除。
- 已部署新二进制（备份 bin/xuanmanager.bak-sharedlimit-20261217-181417，PID 450，8891 health=200、28806=200、列表未登录 401）；部署重启清空了旧的 a000001 内存锁，之后新产生的锁才会显示在列表。


## 补充：iOS Secure Enclave 设备绑定 + 原生静态 proof 退役（2026-12-17 19:25，待构建/部署）

### 背景

iOS 上线使用企业签名 / TestFlight，拿不到 App Attest，无法从密码学上向服务端证明 IPA 未被重签；此前 iOS 取票依赖客户端原生静态构建密钥 HMAC（`ios_client_proof`）。该密钥无论怎样混淆，只要 APK/IPA 发到用户手里就可被逆向提取，进而用脚本批量伪造客户端。本阶段按已确认方案升级为「iOS Secure Enclave 持久设备公钥 + 服务端账号设备绑定」，并让 Android/iOS 原生安全通道不再使用静态构建 proof。

### 已完成代码（未构建、未部署、未提交）

- **iOS 设备密钥**：`QingRegBridge.mm` 的设备密钥改为 Secure Enclave 持久 P-256 私钥（`kSecAttrTokenIDSecureEnclave`，tag `com.fireball.qing.regdevice.se.v2`，AfterFirstUnlockThisDeviceOnly，不导出）；公钥只读 65 字节 X9.63 点，签名用 `kSecKeyAlgorithmECDSASignatureMessageX962SHA256`。旧软件/普通 Keychain tag 不再读取，升级后首次视为新设备。
- **Android**：`QingRegBridge.SignHex` 失败不再回退软件密钥；删除已禁用的 `softwareKey()` 生成代码；设备持久私钥仍为 AndroidKeyStore `qing_reg_device_v1`，Key Attestation 继续由 `QingDeviceBridge.GenerateAttestation` 生成。
- **静态 proof 退役**：
  - 五份 `native/regcore/qing_reg_core.cpp` 移除 `#include "qing_reg_secret.h"` 与密钥还原逻辑（`qing_build_secret()` 恒返回空）；`qing_reg_proof_hmac`、`qing_bridge_proof`、JNI `nativeProof`、Java `Proof()`、iOS `proof:...` 全部删除；`qing_bridge_ready()` 恒返回 0（旧 C++ 静态证明会话退役）。
  - 各模板/构建目录的 `QingRegBridge.java/.mm/.h`、JNI 与 bridge 头文件已同步。
- **客户端 TS**：
  - `RegSecure.ts`：`loadDeviceSigner()` 在原生 Android/iOS 优先调用 `QingRegBridge.EnsureDeviceKey()/SignHex()` 与 `QingRegBridge.devicePublicKey/sign:`；硬件密钥不可用时抛错，不回退 localStorage 软件密钥。删除旧静态 proof 原生注册路径（`runNative`/`nativeRegisterAvailable`/`normalizeNativeHello`）与 `computeClientProof`；注册及 `openSecureChannel` 仅在 `platform=web` 时使用 `computeLocalProofFallback`（localhost 调试），Android/iOS auth 不再发送静态 proof。
  - `PasswordSecureClient.ts` 删除旧原生 C++ 通道，改密/交易密码/客服票据/取票统一走 `openSecureChannel`（原生内部仍用硬件设备密钥签名）。
  - `CaptchaSecureClient.ts` 同样迁移到 `openSecureChannel`。
- **服务端**：
  - `regsecure/session.go`：静态 proof 校验仅对 `platform=web` 生效；`platform=ios/android` 不接收 proof 盐（v3 `HelloAck.salt` 仅 web 下发）、不校验/不标记静态 proof；设备签名仍按 `CanonicalDeviceSig` 校验，PoW 仍对注册强制。
  - `registration_ws.go` / `captcha_ws.go`：`registrationSaltGate` 仅对 web hello 生效；iOS 注册成功后在会话内把当前设备公钥写入绑定表。
  - 新增 `internal/api/ios_device_binding.go`：`mgr_ios_device_binding` 账号→设备公钥绑定（纯函数判定同设备/不同设备；只 INSERT IGNORE + 回读确认，不覆盖已有绑定）；后台 `GET /api/game/ios-device-binding` 查询、`POST /api/game/ios-device-binding/unbind` 解绑（权限 `game.anti_theft.view`/`unbind`，带审计）。
  - 新增迁移 `XuanManager/server/migrations/084_ios_device_binding.sql`（建表；服务启动自动执行）。
  - `login_ticket.go` / `login_ticket_ws.go` / `password_ws.go`：iOS 取票不再走静态 client proof；统一在密码校验通过后校验/首次绑定 Secure Enclave 设备公钥（错误密码不会抢绑）；已绑定账号换新设备在后台解绑前拒绝取票。Android 仍要求 Key Attestation `trust>=2`；web localhost 调试双证明保留；KBE 未改。
- **测试**：新增 `ios_device_binding_test.go`（绑定判定纯函数）及 `regsecure/session_test.go` 用例（原生 Android/iOS 无静态 proof 可通过设备签名握手且不下发盐；web 缺静态 proof 被拒）。

### 已验证（仅本机静态/单测）

- `cd XuanManager/server && go test ./... -count=1` 全绿。
- TS：用已有 TypeScript 编译器 `transpileModule` 检查 `RegSecure.ts`、`PasswordSecureClient.ts`、`CaptchaSecureClient.ts` 均 0 diagnostics。
- Android：`javac -source 8 -target 8`（android-35.jar）编译 `QingRegBridge.java` + `QingDeviceBridge.java` 通过；NDK clang 对 `native/regcore/qing_reg_jni.cpp`、`qing_reg_platform_android.cpp` 语法通过。
- iOS：`clang++ -x objective-c++ -fobjc-arc -fsyntax-only -isysroot iphoneos26.5.sdk -miphoneos-version-min=12.0` 检查 `QingRegBridge.mm` 通过。
- 原生 core/bridge：host clang++ `-fsyntax-only` 通过。

### 未完成 / 上线前必须做

1. **重新构建客户端**：Creator 重建 `build/jsb-link` + Android Gradle release / iOS Xcode 真机构建；重新上传热更新。注意：当前 `build/jsb-link` 中原生源文件已同步，但尚未实际 Gradle/Xcode 编译新二进制，也未真机验证 Secure Enclave 密钥生成/签名、AndroidKeyStore 持久签名 + Key Attestation 取票全链路。
2. **服务端部署**：编译 Linux 二进制并部署，启动时自动执行 `084_ios_device_binding.sql`。部署前旧版线上（PID450）仍接受静态 iOS proof；新版部署后旧客户端（仍带静态 proof）取票会被拒，需要同步发布新客户端，过渡期需评估旧包用户。
3. **首次绑定策略**：目前 iOS 注册成功自动绑定当前设备；已有账号首次正确登录后自动绑定当前设备（旧账号升级/换机需后台解绑）。若希望已绑定账号换设备必须后台解绑或二次验证，可在后续改为后台审批/验证码。
4. **安全边界**：iOS 第三方签名/TestFlight 无 App Attest，服务端无法从密码学上证明 iOS 设备私钥一定在 Secure Enclave 内，只能依赖账号—设备公钥绑定（新设备无旧绑定不能接管账号）+ 密码 + 一次性票据 + 服务端限流；无法证明 IPA 未被重签。Android 仍靠 Key Attestation `trust>=2` + 设备签名 + 绑定策略（后续如需可再给 Android 加账号设备绑定表）。
5. `qing_reg_secret.h` 与 `tools/generate_reg_secret.py`/`extract_reg_secret.py` 仍留在本机（未被 git 跟踪 / 旧工具），发布包不再 include 或使用它们；后续清理工具和旧 README 描述。
6. 未执行 git commit/push（按约定）；工作区保留其他任务未提交修改（限流面板、热更签名、网关同步、GameDef 等）。

## 补充：服务端已部署硬件设备模式（2026-12-17 19:37）

- 现象：新 APK 安装后登录提示「连接已断开，请重试」。服务端日志：login ticket ws auth rejected error="regsecure: client proof invalid"。原因：线上仍是 18:14 旧二进制，仍强制静态 client proof；新 APK 已按硬件设备签名模式不发静态 proof。
- 处理：本机交叉编译 Linux amd64 新二进制（sha256 16e771c9596a7bf0），备份旧二进制 bin/xuanmanager.bak-hwdevice-20261217-193709 与日志 logs/xuanmanager.log.bak-hwdevice-20261217-193709 后替换 bin/xuanmanager 并 restart。新 PID 9994，8891 health=200，28806=200；迁移 084_ios_device_binding.sql 已应用（mgr_ios_device_binding 表已建）。
- 验证：真机 MI 9 SE 重启应用后，服务端日志 platform=android device=abd972630b93 auth ok、login ticket issued trust=2 debug=false；KBE 已消费最新 Android 票据（status=1 used_by=kbe-interfaces），客户端 pid 23200 进入大厅正常收到俱乐部/房间消息。Android 硬件证明 + 新硬件签名安全通道端到端通过。iOS 新方案仍未真机验证。

## 补充：安全复核与旧静态/调试信任链关闭（2026-12-17 19:52）

- 用户确认 Android/iOS 均可正常登录。生产日志：iOS a000002 于 19:44:47 首次绑定（newly_bound=true）、19:45:04 复用绑定（newly_bound=false），trust=0、debug=false，mgr_ios_device_binding 已落库；Android a000001 trust=2 debug=false，KBE 已消费最新票据。
- 复核发现生产仍配置旧静态 client_secrets（指纹 3267ba361659，与本地旧 RegDebugSecret 同一把）与旧 XUAN_LOGIN_TICKET_DEBUG_KEY（指纹 ff978f8dd1ca），虽然原生 Android/iOS 已不使用静态 proof，但旧 web 调试信任链仍可能被利用。已备份 runtime.env（runtime.env.bak-disable-legacy-20261217-194854）后清空 mgr_platform_setting.registration.client_secrets 并移除 runtime.env 中 XUAN_LOGIN_TICKET_DEBUG_KEY；重启后 registration policy client_secrets=0 require_proof=false，8891 health=200，PID 12039。
- 修正 login_ticket_ws 日志：iOS 设备绑定不再误标 debug=true，仅 platform=web 且 trust<2 的 localhost 调试签发票标 debug。已部署修正版（sha256 7257369f98a868d9acda86f7），PID 12039；go test ./... 全绿。
- 发布物扫描：当前 APK 的 dex 已无 nativeProof/softwareKey/旧 proof 方法，原生 libcocos2djs.so 已无 qing_bridge_proof/qing_reg_proof/QS_WORD 等符号；APK、8.0.45 热更、main.index.js 备份中旧静态密钥/两个调试密钥（raw/hex/base64）均 0 命中；8.0.45 热更签名校验通过；远端仍为已签名 8.0.44，内容扫描无 debugNonce/debugProof/旧调试密钥字段。
- 仍需注意：1) Android Key Attestation 目前只验证 challenge/证书链/安全级别/包名签名，没有校验证书 leaf 公钥与 auth.device_pub 是同一把；2) 服务端信任客户端自报 platform=ios，不能密码学证明 iOS 设备私钥一定在 Secure Enclave，只能依赖账号—设备绑定 + 密码 + 设备签名；3) iOS 首次登录自动绑定当前设备，旧账号换机需后台解绑；4) qing_reg_portable.cpp 仍保留旧字符串常量但未导出调用；本地 qing_reg_secret.h 与调试密钥源码仍在（仅本机/未打包），生产 runtime.env 历史备份仍含旧密钥，需按需清理备份权限/轮换。

## 补充：账号—设备公钥绑定扩展到 Android/iOS 统一（2026-12-17 20:05）

- 问题：原 `mgr_ios_device_binding` 只绑定 iOS，同一账号换 iOS 被拒但换 Android 仍可登录，形成跨平台绕过。
- 代码：新增 `internal/api/account_device_binding.go`（原 `ios_device_binding.go` 重命名）与 `account_device_binding_test.go`；统一绑定表 `mgr_account_device_binding`，Android/iOS 共用同一账号绑定槽位，任一平台已绑定后另一平台必须使用同一设备公钥，否则取票拒绝。Android 还必须先通过 Key Attestation（trust>=2）。首次绑定仍只在注册成功或已有账号密码校验通过后写入；不覆盖已有绑定。Web/localhost 调试不参与。
- 取票：`login_ticket.go` 对 Android/iOS 均先密码校验再 `ensureAccountDeviceBinding`；`registration_ws.go` 对 Android/iOS 注册成功都写入绑定；`password_ws.go` 与 `login_ticket_ws.go` 两个入口均走同一核心。
- 后台：新增 `GET /api/game/account-device-binding` 与 `POST /api/game/account-device-binding/unbind`；旧 `/api/game/ios-device-binding` 路径保留兼容，读写统一绑定表。权限仍为 `game.anti_theft.view` / `game.anti_theft.unbind`。
- 迁移：新增 `migrations/085_account_device_binding.sql`，建 `mgr_account_device_binding` 并从 `mgr_ios_device_binding` 迁移已有 iOS 绑定（旧表保留）。
- 已部署：Linux amd64 新二进制 sha256 `12bd9da50c5d3c7f8fb88a70`，备份 `bin/xuanmanager.bak-unifiedbind-20261217-200505`，PID 13570，8891 health=200；迁移 085 已执行，旧 iOS 账号 a000002 已迁入统一表。Android 账号 a000001 此前没有绑定记录，部署后首次正确登录会自动绑定其当前 AndroidKeyStore 设备公钥。
- 验证：`go test ./... -count=1` 全绿；`git diff --check` 通过。未做 Android/iOS 真机跨平台拒绝的实机点击验证（当前手机已离线），但服务端单测与逻辑覆盖已通过。

## 补充：网页调试简化绑定 + 防盗号/公钥联合解绑（2026-12-17 20:36）

- 用户要求：网页版仅调试用，不再维护静态构建密钥/debugProof 复杂链路；网页使用与 deviceId 一样本地随机生成并持久化的设备密钥，Android/iOS/网页三平台共用统一账号—设备绑定。
- 取代上一节“Web/localhost 调试不参与绑定”的早期表述。
- 服务端绑定：account_device_binding.go 增加 deviceBindingEligible / deviceBindingPlatformAllowed；Android 需 Key Attestation trust>=2，iOS 依赖 Secure Enclave 设备签名，web 调试依赖浏览器本地持久随机 P-256 设备密钥 + 账号—设备公钥绑定；web 不再要求 ClientProofOK、静态构建 proof 或 debugProof。
- 取票：login_ticket.go 三平台都走“先密码校验，再 ensureAccountDeviceBinding”；首次正确登录/注册自动绑定，绑定不一致拒绝取票；debugIssued 对 web 调试仅作日志标记。旧无会话 trust>=2 内部兼容分支保留。
- 客户端：PasswordSecureClient.ts 的 LoginTicketParams/SecureSubmit/openSecureChannel 传递稳定 deviceId；GameDataManager.requestLoginTicket 从 DeviceIdentityManager.prepare() 取设备 ID。RegSecure.ts 网页注册/安全通道中旧静态 proof 仅作可选附带，缺失不再中断。浏览器设备密钥仍为本地随机生成并持久化（WebCrypto JWK localStorage / noble 随机私钥 localStorage）。
- 联合解绑：anti_theft.go 列表补充 publicKeyBound/publicKeyPlatform/publicKeyHashPrefix；防盗号解绑（含仅公钥绑定、防盗号开关未开启的账号）同时删除 mgr_account_device_binding 对应账号记录并清空 kbedm.third_marketing_info 的 anti_theft_on/device_id/device_platform/device_version/device_bound_at。account_device_binding.go 的 /api/game/account-device-binding/unbind 同样清 KBE 防盗号设备 ID；旧 /api/game/ios-device-binding* 路径保留兼容。
- 后台前端：AntiTheftPage.tsx / types.ts 展示公钥绑定平台与短哈希、仅公钥绑定时也显示解绑按钮；无玩家 ID 时用登录账号走 account-device-binding 解绑接口；弹窗文案说明同时解除防盗号设备 ID 与公钥绑定。
- 验证：go test ./... -count=1 全绿（新增 TestDeviceBindingPlatformAllowed、web 绑定 integrity mode 断言）；后台 tsc -b、eslint（AntiTheftPage/types）通过；vite build 通过；Cocos TS 转译检查 PasswordSecureClient/GameDataManager/RegSecure ok；git diff --check 通过。
- 部署：Linux amd64 二进制 sha256 前缀 58871dbcfca9c7e177444a52，备份 bin/xuanmanager.bak-webdebug-20261217-203642；后台新构建已替换 web/（旧目录备份 web.bak-webdebug-20261217-203642），新 index 引用 assets/index-CpkJiDl4.js；PID 17218，8891 health=200；启动日志 client_secrets=0 require_proof=false。生产二进制/前端已 grep 核实包含 web_debug_bound、公钥已绑定、解除设备绑定、account-device-binding/unbind；新接口未登录返回 401。
- 未做：未用真实网页浏览器点击走完整注册/登录/解绑链路；未重建 Android/iOS 发布包和热更新（本次客户端 TS 改动为源码；旧原生包仍可正常取票，deviceId 仅用于绑定信息记录/新版本生效）。

## 补充：KBE 关闭防盗号开关同步清理设备公钥绑定（2026-12-17 20:43）

- 新增本机服务间接口 POST /api/service/account-device-binding/unbind，走 serviceAuthorized（仅 127.0.0.1 等回环直连 + Authorization: Bearer XUAN_SERVICE_TOKEN）。
- 请求体：{"account":"登录账号","reason":"anti_theft_off"}；也兼容只传 {"playerId":"玩家ID"} 时按 kbedm.third_marketing_info.player_guuid 反查 player_wxid。
- 行为：按账号删除 XuanManager 主库 mgr_account_device_binding 记录；幂等，未绑定返回 200 {publicKeyBindingCleared:false} 且不写审计，成功清除返回 200 {publicKeyBindingCleared:true,account,devicePubHash,platform} 并写审计 game.account_device.kbe_unbind。该接口不修改 KBE 防盗号表，KBE 负责先完成自身的防盗号关闭/设备 ID 清理再调用。
- 部署：新二进制 sha256 前缀 7bc8b84c6c321fadb44f43c8，PID 17996，8891 health=200；未带令牌返回 401 SERVICE_UNAUTHORIZED。用临时测试账号插入 mgr_account_device_binding 测试行后调用接口，返回 publicKeyBindingCleared:true，查询剩余 0；测试行清理完毕。
- 密钥位置：服务端只存公钥绑定（mgr_account_device_binding.device_pub / device_pub_hash / device_id / platform / bound_at / last_seen），不存私钥。iOS 私钥在 Secure Enclave tag com.fireball.qing.regdevice.se.v2；Android 私钥在 AndroidKeyStore alias qing_reg_device_v1；网页调试私钥在浏览器 localStorage（qing_reg_device_jwk_v1 或回退 qing_reg_device_hex_v1），设备 ID 为 qing_device_id_v1/IndexedDB qing_device_identity。解绑只删服务端绑定记录，不删除本地系统密钥库私钥。

## 补充：确定保持两张表，由 KBE 双表清理（2026-12-17 20:52）

- 决策：不把公钥字段迁入 kbedm.third_marketing_info；保持 XuanManager 的 webcm.mgr_account_device_binding 与 KBE 的 kbedm.third_marketing_info 两张表分离，两者确认在同一 MySQL 实例 172.22.161.126:3306。
- KBE 侧责任：设置_防盗号_开关 关闭时在同一事务内更新 kbedm.third_marketing_info（anti_theft_on=0、清空 device_id/device_platform/device_version/device_bound_at、binding_revision+1）并 DELETE FROM webcm.mgr_account_device_binding WHERE account=LOWER(TRIM(player_wxid))。KBE 数据库账号需要 webcm.mgr_account_device_binding 的 SELECT/DELETE（按需 UPDATE/INSERT）权限，由 DBA 授予。
- KBE 开启/设置时只写 third_marketing_info 的 anti_theft_on/device_id/device_platform 等；公钥只能由 XuanManager 在设备签名验证通过后首次绑定/注册写入，KBE 不直接写入未验证的 device_pub。XuanManager 现有首次绑定/不一致拒绝逻辑无需改动。
- XuanManager 侧：保持现有两表读写与后台联合解绑；已部署的 POST /api/service/account-device-binding/unbind 保留作 KBE 不方便跨库/无 webcm 表权限时的幂等备选接口（仅回环 + XUAN_SERVICE_TOKEN）。
- 取票逻辑不变：mgr_account_device_binding 无记录时首次正确登录自动绑定当前设备公钥；已有绑定且公钥不一致拒绝取票；后台解绑/ KBE 双表清理后下一台设备可重新绑定。

## 补充：防盗号后台列表显示完整设备公钥（2026-12-17 20:56）

- 用户要求：防盗号管理列表除了显示设备 ID，也要显示公钥。
- 后端：XuanManager/server/internal/api/anti_theft.go 的 antiTheftAccountItem 新增 publicKey 完整公钥字段；fillAntiTheftPublicKeyBindings 查询 mgr_account_device_binding 时一并读取 COALESCE(device_pub,'')，保留 publicKeyBound/publicKeyPlatform/publicKeyHashPrefix。
- 后台前端：XuanManager/web/src/types.ts 增加 publicKey；AntiTheftPage.tsx 在绑定设备列同时显示设备 ID（若开启防盗号）和完整公钥（若有公钥绑定，含平台标签）；styles.css 增加公钥换行样式并加宽该列，避免长 base64 被截断。
- 验证与部署：go test ./... 全绿；web tsc -b、eslint、vite build 通过；新二进制 sha256 前缀 8e09ec2e848ccc915213c4df，PID 19760，8891 health=200；备份 bin/xuanmanager.bak-pubkey-20261217-205621、web.bak-pubkey-20261217-205621；新前端 assets/index-epb4B1H1.js / index-B6dVYtCx.css 已上线并核实包含 publicKeyBound、公钥缺失、anti-theft-public-key。

## 补充：修复网页/安卓登录后自动绑定防盗号未触发（2026-12-17 21:05）

- 现象：网页版/安卓登录后 KBE 未收到 设置_防盗号_开关，third_marketing_info.anti_theft_on 仍为 0、device_id 为空；虽然 XuanManager 取票会写 mgr_account_device_binding，但客户端自动绑定没有执行。
- 排查：原 TryAutoBindAntiTheft 只在 panelMain.onLoad 里一次性 scheduleOnce(1.5s)，若当时 GameDataManager.getAccount() 仍为空、账号面板被复用或设备标识尚未就绪就直接 return 且不再重试；网页还会因 identity.persistent 要求 IndexedDB+localStorage 同时健康而跳过；Android 同样可能受账号/面板时序影响。未改服务端取票逻辑。
- 修复 panelMain.ts：新增 ScheduleAntiTheftAutoBind/RetryAntiTheftAutoBind 轮询重试（最多约15秒，账号/设备标识/命令函数未就绪时0.5s重试）；onLoad 触发、onEnable 补触发、注册 onLoginSuccessfully 并在复用时重置本次自动绑定状态；已开启状态只标记本次跳过不重复覆盖；网页调试允许 identity.available（localStorage/IndexedDB 任一可用）即可自动绑定，Android/iOS 仍要求稳定原生设备ID；增加 [防盗号] 等待设备标识日志。
- 验证：panelMain.ts TypeScript transpileModule 0 diagnostics；git diff --check 通过。待验证：刷新 localhost:7456 网页预览并重新登录、安装/热更 Android 新脚本后检查 KBE 日志出现 设置_防盗号_开关 且 third_marketing_info 更新；未重建 Android APK/热更包。

## 补充：自动绑定修复二：总是发送幂等开启（2026-12-17 21:12）

- 用户复测：a000001 在 21:08:40 网页登录，仍只写 mgr_account_device_binding(device_id=cd0d59e9-...，platform=web)，third_marketing_info.anti_theft_on 仍 0/device_id 空。Cocos quick-scripts 在 21:08:30 已含第一版修复，说明仅做重试仍不足；怀疑客户端收到的 Account.anti_theft_on 属性残留/与服务端 DB 不一致导致旧逻辑跳过，或命令前异常被吞。
- 追加修复 panelMain.ts：自动绑定不再因 client IsAntiTheftEnabled()==true 跳过，登录后总是发送一次幂等的 设置_防盗号_开关(anti_theft_on=1)（KBE 设计承诺已绑定同设备幂等成功、不同设备拒绝，不覆盖绑定）；SendAntiTheftSetting 抛异常时重置 tried 并重试；增加日志包含 clientAntiTheftOn。
- 本地预览已通过 curl http://127.0.0.1:7456/update-db 重新编译，temp/quick-scripts/dst/assets/scripts/UI/panelMain.js 于 21:12:45 更新并包含 clientAntiTheftOn；panelMain.ts transpileModule 0 diagnostics。待用户刷新 localhost:7456 并重新登录验证 KBE 是否收到设置命令及 third_marketing_info 是否更新。Android 仍需新热更/打包。

## 补充：自动绑定收敛为每次登录只执行一次（2026-12-17 21:17）

- 复测确认：a000001 于 21:15:56 网页登录，21:16:04 KBE third_marketing_info 更新为 anti_theft_on=1、device_id=cd0d59e9-...、device_platform=web、binding_revision=35，公钥绑定在同次登录写入，说明登录后自动设置已生效。
- 用户指出不能每次进大厅都设置。原因：panMain 从牌桌返回重建时 onLoad 再次调度，且上一版为排除客户端旧属性误判改成总是发送幂等开启。
- 最终调整：GameDataManager 新增 antiTheftAutoBindDoneThisLogin，在 onLoginSuccessfully 重置；panelMain 登录后只处理一次，已开启（IsAntiTheftEnabled=true）直接标记本次完成并跳过，未绑定才发送一次 设置_防盗号_开关；移除 onEnable 的补触发；面板重建/进出牌桌不重复发送，异常重试仅限本次登录且未成功发出时。
- 本地预览已通过 update-db 重新编译（21:17:37），panelMain.ts / GameDataManager.ts transpile ok；待刷新 localhost:7456 后回归确认不再重复调用。Android 仍需新热更/打包生效。

## 补充：自动绑定最终频率：每次登录发送一次（2026-12-17 21:19）

- 用户反馈“登录之后没有调用”：查线上票据，21:18:39/21:19:11 最新登录账号都是 a000001，而 a000001 已在 21:16:04 成功绑定 anti_theft_on=1/device_id=cd0d59e9-...；上一版已开启就跳过，所以没有再次发送。用户要求登录时仍调用一次。
- 最终逻辑：移除 IsAntiTheftEnabled 跳过；每次 onLoginSuccessfully 重置 GameDataManager.antiTheftAutoBindDoneThisLogin，登录后只发送一次幂等 设置_防盗号_开关(anti_theft_on=1)；已绑定同设备由 KBE 幂等成功、不同设备拒绝；进出大厅/牌桌面板重建不再发送。
- 预览于 21:19:44 重新编译（temp/quick-scripts 已更新），panelMain.ts/GameDataManager.ts transpile ok；待刷新 localhost:7456 后重新登录验证 KBE 日志每次登录恰有一次设置命令。Android 仍需新热更/打包。

## 补充：已绑定账号换设备登录提示改为请先解绑（2026-12-17 21:28）

- 用户反馈：账号已绑定公钥后换设备登录提示“当前设备环境异常，请使用官方客户端后重试”，要求改为“设备已被其他设备绑定，请先解绑！”。
- 修改 XuanManager/server/internal/api/login_ticket.go 的 bindEligible 分支：区分数据库/服务错误（bindErr != nil，保留设备环境异常通用提示）和账号已绑定其他设备（!ok 且无 err），后者返回“设备已被其他设备绑定，请先解绑！”。客户端 GameDataManager.stopLoginOnTicketFailure 会直接展示服务端 message，无需改客户端。
- 已部署新二进制 sha256 前缀 d31ea244cce5a5dfc52aa061，备份 bin/xuanmanager.bak-bindmsg-20261217-212838，PID 24608，8891 health=200；go test ./... 全绿。

## 补充：Android 包名恢复 com.ngplay.game（2026-12-17 21:36）

- 现象：安装 release/qing-release.apk 后应用包名为 com.fireball.qing，不是正式 Android 包名 com.ngplay.game。
- 原因：settings/builder.json 的 android.packageName 仍为 com.ngplay.game，但生成工程 build/jsb-link/frameworks/runtime-src/proj.android-studio/app/build.gradle 的 namespace 被写成 com.fireball.qing，且未设置 applicationId，导致 APK 使用 com.fireball.qing。iOS 包名 com.fireball.qing 保持不变。
- 修复：build.gradle 改为 namespace com.ngplay.game，并在 defaultConfig 增加 applicationId com.ngplay.game；同时把修正后的 build.gradle 放入 build-templates/jsb-link/frameworks/runtime-src/proj.android-studio/app/build.gradle，避免 Creator 重建回退。
- 重新执行 ./gradlew assembleRelease 成功（37s），新 APK aapt2 badging 确认 package name=com.ngplay.game，产物已复制到 app/release/qing-release.apk（182M，21:35）；MI 9 SE(daf6fdbf) 安装成功，lastUpdateTime=21:35:57。此前误装的 com.fireball.qing 已移除，pm list 只剩 com.ngplay.game。

## 补充：APK 与热更 8.0.46 安全复检（2026-12-17 21:42）

- 检查对象：build/jsb-link/.../app/release/qing-release.apk（21:37:22，包名 com.ngplay.game，sha256 dcd6491b...）与 hot-update-output/ver_8_0_46.zip / 8.0.46。
- APK：解包后 jsc 均无法命中旧静态构建密钥、LoginTicketDebugKey、native_header 密钥（raw/hex/base64 均 0）；main/index.jsc 的 __STATIC_PROTOCOL_RAW 全部为 null，无 GATEWAY_SERVER_PUBKEY/GATEWAY_ENABLED、debugNonce/debugProof、GatewayNoiseNK/GatewayX25519/网页调试模块残留；dex 无 nativeProof/softwareKey/Proof()，有 EnsureDeviceKey/SignHex/AttestJson/GenerateAttestation/GetDeviceId；两架构 libcocos2djs.so 无 qing_bridge_proof/qing_reg_proof_hmac/qing_build_secret/qing_bridge_ready/QS_WORD/QS_MASK/nativeProof/softwareKey；apksigner 验证 v1/v2 通过，签名证书 SHA-256 3362fb28...。
- 热更 8.0.46 目录与 zip：assets/main/index.jsc 与 APK 内脚本一致（raw 596516，sha256 58b587d8...），脱敏复检 0 问题，无旧密钥/调试模块残留；hot_update_signing --verify 8.0.46 通过；zip 内含 project.manifest.sig/version.manifest.sig，zip 内 index 与目录哈希一致。
- 发现并修复：扫描时 build/jsb-link/assets/main/index.jsc 本身曾为未脱敏版本（协议表明文/网关公钥/调试模块/静态密钥），但当前 APK 与 8.0.46 已使用脱敏版本；已执行 strip_build_output.py --write --dir build/jsb-link 将中间构建目录清理，复验 build/jsb-link 与 hot-update-output/8.0.46 均为 0 问题。后续重打 APK 前仍需先脱敏构建目录。
- 发布状态：本地最新热更为 8.0.46，线上 /www/html/up/version.manifest 仍为 8.0.44（本次未上传），验证时间 21:42。

## 补充：修复安卓热更显示连接异常（清单验签失败）2026-12-17 21:56

- 现象：MI 9 SE logcat 显示本地 8.0.46、远端 8.0.47，随后 热更新清单验签:失败 -> 连接异常 -> resetHotUpdateCache 重启循环；并非网络不通（远端 version.manifest/project.manifest 和 .sig 均可访问，签名文件与本地 8.0.47 完全一致）。
- 根因：Cocos Creator 2.4.13 AssetsManagerEx::prepareUpdate() 在触发 NEW_VERSION_FOUND 前清理 Remote_temp（_tempManifest 非空走 else 分支），会把刚下载的 Remote_temp/version.manifest 删除；panelUpdate.verifyDownloadedProjectManifest() 此时再校验 tempDir/version.manifest 必然失败。用 Android app_process 复验远端原始 8.0.47 两份清单签名均 verify=true，带 updating/downloadState 的临时 project 也能验过，确定是版本临时文件被引擎提前删掉。
- 修复：HotUpdateSecurity.fetchRemoteSignatures 额外预取 remoteVersionUrl 原文保存 versionManifestText；panelUpdate.verifyDownloadedProjectManifest 若 tempDir/version.manifest 已不存在，就把预取的远端 version.manifest 原文写回该路径再用内置公钥复核 ECDSA 签名；日志细分为 project/version 结果。project.manifest.temp 仍按原流程验签。
- 验证：HotUpdateSecurity.ts、panelUpdate.ts transpileModule 0 diagnostics；未重建 APK。旧已安装 APK 内置脚本仍会验签失败，必须重新打包 APK（或安装包含修复的新包）后才能应用 8.0.47 热更；修复未上传热更包。

## 补充：修复安卓增量热更安装后完整性校验失败循环（2026-12-17 22:23）

- 现象：22:05 APK（内置 8.0.48，已含清单验签修复）升级远端 8.0.50 时反复重启：日志为 更新完成！@@@@3 -> QingHotUpdateGuard: hot-update script missing/unsafe path: src/assets/scripts/UI/qrcode.jsc -> 热更新安装后完整性校验:失败 -> 连接异常 -> 重启，再次检测到 8.0.50，循环。
- 根因：增量热更只下载与内置版本有差异的 3 个资源（src/settings.jsc 和两个 native .manifest），未变化脚本仍在内置 APK。QingHotUpdateGuard.verifyInstalled() 遍历完整清单中所有 .jsc/.js/.json，要求它们都存在于 Remote；Remote 中只有变化文件，未变化 qrcode.jsc 等缺失，导致 finalize 校验失败并清缓存重试。
- 修复：build-templates/.../QingHotUpdateGuard.java（并同步 build/jsb-link 工程）的 verifyInstalled：Remote 文件存在时按原逻辑校验大小/MD5（不一致直接失败，不回退）；仅当 Remote 不存在该条目时，从 APK 内置 assets/<relative> 读取并继续按同一份签名清单校验大小/MD5，通过才计入 verified。这样未变化内置脚本不会被误判缺失，同时保持清单完整性校验。
- 重新执行 gradlew assembleRelease 成功（21s），新 APK 内置版本 8.0.50，包名 com.ngplay.game，sha256 前缀 fa44f1207b2c49245ed90c48；已复制到 app/release/qing-release.apk 并安装到 MI 9 SE（daf6fdbf），lastUpdateTime=22:23:13。新 APK 与当前远端同为 8.0.50，不会再触发升级循环；增量升级到后续版本的完整性校验已具备内置资源回退。

## 补充：热更完整性校验改为仅校验 Remote 已有文件（2026-12-17 22:25）

- 用户确认规则：Remote 中实际存在的文件才校验；Remote 没有的文件表示未热更过（由内置资源提供），跳过不再校验。
- QingHotUpdateGuard.java verifyInstalled()：保留清单签名校验；遍历清单脚本/配置时，目标文件不存在直接 continue，存在才校验大小和 MD5；移除 builtInAssetMatches 内置资源回退及 verified==0 失败条件。下载阶段 setVerifyCallback -> verifyDownloadedFileMd5 的逐文件校验保留。
- 重新打包 release APK（内置 8.0.50，包名 com.ngplay.game，sha256 前缀 9430bfaa10b22ecbf05bf34e），已复制到 app/release/qing-release.apk 并安装到 MI 9 SE，lastUpdateTime=22:25:37。

## 补充：注册链路两处修复（2026-12-17 23:25）

### 1. 新账号首次取票被 player_guuid 挡住（已上线）
- 现象：新注册账号用正确密码 issueLoginTicket 恒返回 1001 ACCOUNT_OR_PAY_PASSWORD_WRONG（渗透文档 F-05）。
- 根因：login_ticket.go 用 `SELECT t.player_guuid, t.player_wxpwd` 且把 `TrimSpace(guuid)==""` 当密码错误条件；而 player_guuid 要等 KBE 首次创建角色才回写，取票又是创建角色的前置，形成死锁。线上核对 qav2test01 的 player_wxpwd 确为 MD5(V2Pass2345)，guuid 为空。
- 修复：取票只查 `player_wxpwd` 并只比对哈希；账号不存在/密码不符仍统一返回 1001。新增 `login_ticket_password_test.go`：guuid 为空正确密码可取票、错误密码与不存在账号不签发。
- 实测：部署后 qav2test01 取票返回 lt1.* 票据并写入 mgr_login_ticket（platform=ios, status=0）。

### 2. 强制设备证明模式下 ios/web 可绕过（已上线）
- 现象：渗透文档 F-03 用自生成 P-256 软件密钥、自报 platform=ios 就注册成功（qav2test01 / registrationId 10038）。
- 根因：registration.attest_mode=enforce 但 attest_platforms=android，`applySessionAttestation` 对不在平台列表的会话直接 `return true` 放行；平台只是客户端自报字符串。
- 修复：registration_attest.go 的 applyRegistrationAttestation 先判断强制生效（enforce，或 high_risk 且新设备）且 verifierReady、且该设备命中灰度；此时平台不在 attest_platforms 内即按 attest_fallback 处理：reject → ATTEST_REQUIRED，restricted → 允许注册但写 restricted=1。off/observe/灰度外行为不变。
- 新增 registration_attest_test.go 覆盖：ios/web 强制拒绝、ios 列入平台但无 App Attest 仍拒绝、off/observe/灰度外/restricted 放行、android 无证明仍拒绝。
- 实测：部署后伪造 ios 注册返回 ATTEST_REQUIRED，日志 `registration attestation platform rejected platform=ios mode=enforce fallback=reject`；android 在 attest_platforms 内，路径未改动。
- **业务影响（重要）**：现网 iOS 客户端没有 App Attest，此改动后 iOS 无法新注册。如需恢复 iOS 注册，三条路：接入 App Attest 并把 ios 加入 attest_platforms；把 attest_fallback 改 restricted（可注册但受限）；或改为邀请码/后台审批。后台下拉框可直接切换，无需重启。
- 部署：二进制 sha256 前缀 fb27fb9de7b2e937eaf6d8a1，备份 `bin/xuanmanager.bak-registerfix-20261217-232304`，PID 5799，8891 health 200。
- 未验证：真机 Android 官方包完整注册（attestation 链路未变，未实测）；iOS App Attest 尚未实现。

### 3. 放行 localhost 网页注册（2026-12-17 23:28）
- 现象：上线「强制模式拒绝未列明平台」后，本地 localhost 预览网页注册返回「当前设备环境异常，请使用官方客户端后重试」。
- 原因：网页无硬件证明，attest_platforms 只有 android，被新策略统一拒绝；这同时也挡住了本地调试。
- 方案：网页端走一次性调试证明（服务端 registration.client_secrets 校验，session.ClientProofOK）。registration_attest.go 在拒绝分支前增加：platform=web 且 ClientProofOK 时放行并记 `registration accepted via local debug proof`。公网伪造端拿不到密钥，仍被拒。
- 密钥轮换：旧值 98d1722acb27… 已出现在外部 PoC 里，作废；生成新 32 字节密钥写入 `assets/scripts/logic/RegDebugSecret.ts`（<WEB_ONLY> 段，发布脱敏会清空）并写入线上 `registration.client_secrets`（64 字符，updated_by=web-debug-rotate）。
- 客户端前提：浏览器必须跑新版 TS（Creator 预览热编译即可），否则仍用旧密钥会被 auth 拒绝（日志 `regsecure: client proof invalid`）。
- 线上实测（23:26）：web + 有效 proof → 通过设备证明关卡并进入验证码流程（CAPTCHA_REQUIRED）；web 无 proof → auth 直接拒绝；伪造 ios → ATTEST_REQUIRED。
- 部署：二进制 sha256 前缀 ea0bc51e9405407c82c274a1，备份 `bin/xuanmanager.bak-webdebug-*`，PID 6243，8891 health 200。
- 风险：调试密钥随源码仓库跟踪；一旦有人拿到仓库或误把 LocalFallback/RegDebugSecret 打进发布包，web 通道即可被复刻。发布构建必须保持脱敏（tools/strip_build_output.py）。

### 4. iOS 测试机白名单（2026-12-17 23:36）
- 背景：iOS 没有 App Attest，服务端无法证明 device_pub 来自 Secure Enclave；强制模式下所有 iOS 注册都被拒，现网 iOS 用户无法注册。
- 方案：新增 `registration.debug_device_allowlist`（设备公钥哈希，允许 12–64 位十六进制前缀，逗号/分号/空白分隔）。registration_attest.go 在拒绝分支前检查白名单，命中记 `registration accepted via device allowlist`。清单外 iOS 仍 ATTEST_REQUIRED；配置写坏（过短/非十六进制）一律不匹配。
- 设备哈希来源：服务端日志 `registration ws auth ok device=<前12位>`。iOS 首次尝试注册（被拒）后从日志取该前缀加入白名单即可。
- 新增测试 `TestRegistrationAttestationAllowlistAllowsSpecificDeviceOnly`：命中放行、非命中拒绝、脏配置不放行。
- 线上实测（23:36）：ios + 白名单设备 → 通过关卡进入 CAPTCHA_REQUIRED；未登记设备 → ATTEST_REQUIRED。当前白名单仅含 595adb716a8b（PoC 测试设备，验证后应删除）。
- 部署：二进制 sha256 前缀 792eded6da39f9c26fd2bc6e，备份 `bin/xuanmanager.bak-allowlist-*`，PID 7361，8891 health 200。
- 仍需：真正 iOS 用户放行要么接 App Attest，要么临时把其设备哈希加入白名单（运维手工）。

### 5. iOS 无证明平台的硬化放行（2026-12-17 23:43，替代白名单）
- 背景：App Attest 用不了、不接受白名单和邀请码。iOS 服务端拿不到任何硬件证据，无法「认证」客户端，只能「抬高成本 + 压低权限」。
- 新增 attest_fallback=harden：未列入 attest_platforms 的平台（ios/web）放行注册，但 1) PoW 难度按平台提高（XUAN_REG_UNATTESTED_POW_DIFFICULTY，默认 20，实测 iOS 下发 pow_diff=20，Android 仍 16）；2) 设备维度配额收紧到 1 个/24 小时、指纹 3 个/24 小时；3) 设备记录写 restricted=1；4) 打日志 `registration hardened without device proof`。
- 已列入 attest_platforms 的平台（Android）证明失败仍按 reject 处理，harden 不会放宽安卓硬证明；off/observe/灰度外行为不变。
- 持有本地调试证明（ClientProofOK）的网页会话不受硬化配额限制，避免本机反复测试被 1/24h 卡住。
- 同时删除先前加的 registration.debug_device_allowlist 实现与配置（用户明确不要白名单），线上该键已 DELETE。
- 后台「注册防护 → 证明失败时」下拉新增「放行但硬化」选项；线上 registration.attest_fallback 已置 harden。
- 线上实测：iOS 新设备 → 通过关卡、pow_diff=20、进入 CAPTCHA_REQUIRED，mgr_registration_device 记录 restricted=1；重复注册同设备 → STABLE_DEVICE_RATE_LIMIT(1/24h)。
- 部署：二进制 sha256 前缀 686c24179d984812b7028523，备份 `bin/xuanmanager.bak-harden2-*`，PID 8291，8891 health 200；后台前端已重新构建。
- 遗留风险：restricted 目前只是标记，提现/大额赠送等资金接口还没有按它拦截，需要在 KBE 侧或对应接口里消费该标记才真正止血。

### 6. 硬化配额改为后台可配、开服默认不收紧（2026-12-17 23:47）
- 起因：固定「iOS 设备 1 个/24 小时 + 指纹 3 个/24 小时」在开服高峰会误伤同机玩家与家庭共用设备。
- 改动：硬化配额从硬编码改为后台配置 `registration.hardened_device_limit`、`registration.hardened_device_window_hours`、`registration.hardened_fingerprint_limit`；**留空或 0 表示不额外收紧**，沿用普通配额。线上三项均未配置，即当前只保留硬化中的 PoW 难度与 restricted 标记。
- 补充事实：`clientHardwareFingerprint` 只在 Android 生效，iOS 返回空串，因此 iOS 从来不走指纹配额；iOS 硬化实际只涉及设备维度与 PoW。
- 线上实测：iOS 新设备 → pow_diff=20、`registration hardened without device proof`、进入 CAPTCHA_REQUIRED，无 STABLE_DEVICE_RATE_LIMIT。
- 部署：二进制 sha256 前缀 3759b604cf04a851ca7a789a，备份 `bin/xuanmanager.bak-harden3-*`，PID 8827，8891 health 200。
- 运营开关：确认出现批量注册后再填 hardened_device_limit=1/24h、hardened_fingerprint_limit=3；开服期保持留空。

### 7. 硬化配额进后台可配（2026-12-17 23:52）
- 新增后台「注册防护 → 无证明平台硬化配额（iOS / 公网网页）」三项：同一设备最多 N 个 / X 小时（`registration.hardened_device_limit`、`registration.hardened_device_window_hours`）、同一指纹最多 N 个（`registration.hardened_fingerprint_limit`）。0 表示不额外收紧，沿用普通配额。
- 后端：platformSecuritySettings / updatePlatformSecurityRequest / 校验 / 保存 / 审计快照 全部接入；GET/PUT `/api/configuration/security` 字段 hardenedDeviceLimit、hardenedDeviceWindowHours、hardenedFingerprintLimit。
- 前端：SecurityConfigurationPage 新增中文说明与三个输入框、脏检查、校验、放弃修改回填。构建产物已部署到 `/www/.xuanmanager/web`（旧目录备份 web.bak-hardcfg-*）。
- 线上当前值：1 个 / 24 小时、指纹 3 个（按用户要求写入）。开服压力大时把「同一设备最多」改 0 即可立即放开，无需重启。
- iOS 不参与指纹维度（clientHardwareFingerprint 仅 Android 有实现），所以对 iOS 实际生效的只有设备维度与 PoW 20。
- 部署：二进制 sha256 前缀 6d7efa797d707cf0ed65ce08，备份 `bin/xuanmanager.bak-hardcfg-*`，PID 9359，8891 health 200；后台首页 200。

### 8. iOS 注册卡在「正在建立安全连接」（2026-12-18 00:05）
- 现象：iOS 点注册停在「正在建立安全连接…」不动。
- 根因：前一版给无证明平台把 PoW 难度拉到 20。客户端 `solvePow` 是同步纯 JS 循环（RegSecure.ts），20 位约 100 万次 SHA-256，在 JavaScriptCore 上把主线程冻住几十秒，界面既不报错也不前进。
- 修复：`XUAN_REG_UNATTESTED_POW_DIFFICULTY` 默认改为 0（= 与常规难度一致），并在 registrationPowDifficulty 里把该值上限压到 18（约 26 万次哈希）。线上 iOS 实测 pow_diff 回到 16。
- 教训：PoW 难度是给机器算的，客户端在 JS 里同步算，任何上调都要按「每加 1 位耗时翻倍」评估；硬化优先用配额而不是难度。
- 部署：二进制 sha256 前缀 34baccc483a4b36dbb71e4a7，备份 `bin/xuanmanager.bak-powfix-*`，PID 10336，8891 health 200。

### 9. PoW 难度降到 12，注册提速（2026-12-18 00:04）
- 实测服务端不慢：用 PoC 走完整注册（含验证码、PoW 16、落库）端到端 real 0.60s，说明「拖完滑块到成功弹窗」的等待主要来自客户端 JS，PoW 是主要项（solvePow 为同步纯 JS 循环）。
- 处理：线上 `XUAN_REG_POW_DIFFICULTY` 16 → 12（4096 次哈希，JS 里约几十毫秒），已重启生效，实测 iOS 下发 pow_diff=12。备份 `runtime.env.bak-pow12-*`，PID 10969。
- 判断依据：PoW 对能复刻协议的对手只有 0.03–0.05 秒成本（渗透文档 F-04），继续维持高难度只惩罚真实玩家，因此按「只当路障」的思路压到 12。
- 如仍需更快：可把 solvePow 改成分片异步（不阻塞渲染）或服务端对原生平台直接 pow_required=false；两者都需要客户端改版。

### 10. 收敛可读性：统一环境判定与拒绝码（2026-12-18 00:16）
- 客户端：GameDef 新增 `isBrowserRuntime()` / `isNativeRuntime()` / `clientPlatform()`，运行环境判定集中一处；RegSecure 的两处 `cc.sys.isNative ? (OS_IOS ? …)` 三元与两处 `platform === "web"` 分支改为能力判定；panelLogin / panelMain / panelKefu 的 `identity.platform === "web"` 与平台三元同样改为能力判定。协议字段未改，平台字符串仍只在握手时上报一次。
- 服务端：注册与改密的环境校验拒绝码由 `ATTEST_REQUIRED` 统一改为 `ENV_REJECTED`（常量 codeClientEnvironmentRejected），不再从错误码名字直接暴露使用哪种证明策略。
- 客户端 GameDataManager 增加 ENV_REJECTED 文案映射，同时保留 ATTEST_REQUIRED 兼容旧服务端。
- 部署：二进制 sha256 前缀 2e9256b8de71e0aa324aa6af，备份 `bin/xuanmanager.bak-codes-*`，PID 12693，8891 health 200。
- 注意：客户端属源码改动，需重新打 APK / iOS 包或走热更才生效；服务端已先行生效，对老客户端无破坏（协议未变）。
- 未做：未把 platform 字段从协议里移除（成本高、收益低，需全链路兼容期）；未改动 DeviceIdentityManager 的 android/ios 桥分发（功能性分发，不是安全分支）。

### 11. iOS App Attest 方案落地（默认不校验，签名不对自动降级）（2026-12-18 00:38）
- 服务端：新增 `internal/regattest/appattest.go`（内嵌 Apple App Attest 根证书 `roots/appattest.pem`，CBOR/COSE 解析、证书链、nonce=sha256(authData||clientDataHash)、rpIdHash=sha256(AppID)、counter=0、aaguid=appattest/appattestdevelop、credId=sha256(pubkey)）；`verifyRegistrationAttestation` 增加 ios 分支。
- 依赖：新增 github.com/fxamacker/cbor/v2；go 指令被 go get 提到 1.24（本机 1.25 编译正常）。
- 配置：后台 `registration.ios_app_ids`（teamID.bundleID，逗号分隔）或环境变量 `XUAN_REG_IOS_APP_IDS`。**留空=完全不校验 iOS 证明**，iOS 继续走 harden 放行，行为与之前一致；填了并且把 ios 加进 attest_platforms 才会强制。
- iOS 客户端：`QingRegBridge.mm` 新增 `appAttest:`——iOS14+、`DCAppAttestService.isSupported`、Keychain 复用 keyId、attestKey(clientDataHash=sha256(challenge))，返回 {platform,appId,keyId,attestation}；任何一步不满足直接返回空串。appId 用内置 team id `7Q54T2MBWP` + 运行时 bundleIdentifier 拼出。
- 注册 JS：新增 `loadIosAttestation` / `loadNativeAttestation`，注册与安全通道两处 attest 取值统一走它；取不到就传空，服务端按当前策略处理。
- 降级语义（用户要求）：TestFlight 签名/能力没配好 → 原生返回空 → 服务端当没有证明 → 与现在完全一致，不会挡注册。
- 部署：二进制 sha256 前缀 78004522967def767277be7b，备份 `bin/xuanmanager.bak-appattest-*`，PID 14028，8891 health 200；实测 iOS 仍 pow_diff=12 且日志 `registration hardened without device proof`，说明默认路径未变。
- 待验证（需 TestFlight 包）：真机 App Attest 证明生成、服务端校验通过（trust=3）、把 ios 加入 attest_platforms 后切 enforce 的拦截效果。
- 注意：iOS 工程仍需 entitlements `com.apple.developer.devicecheck.appattest-environment`（TestFlight 用 production）与 iOS 14+ 部署目标，否则原生会一直返回空串（即降级）。

### 12. iOS 三级降级：App Attest → App Store 收据 → 现状（2026-12-18 00:52）
- 服务端 `verifyIOSRegistrationProof`：解析客户端上报的证明 JSON；有 attestation 先验 App Attest（trust=3），失败或无则验 receipt（trust=2），两者都不可用返回 errAttestationUnsupported，由上层按 harden 放行——即“不行就保持现状”。
- 收据校验 `internal/regattest/appstore_receipt.go`：fullsailor/pkcs7 解 SignedData、验签名、链到内嵌 Apple 根（Apple Root CA / G2 / G3，来自系统钥匙串），取载荷里的 bundle id(2) 与版本(3) 并校验在 `registration.ios_app_ids` 允许列表内；返回收据 SHA-256。
- 收据绑定：迁移 `086_ios_receipt_binding.sql` 新建 `mgr_ios_receipt_binding`（receipt_hash 主键、device_key_hash、account、bundle_id），一份收据只能绑一台设备，重复使用直接拒绝，防止收据导出共享。
- 客户端：`QingRegBridge` 新增 `appStoreReceipt`（appStoreReceiptURL → base64），`RegSecure.ts` 新增 `loadAppStoreReceipt` 与 `loadNativeAttestation` 三级降级；App Attest 拿不到就带 receipt，receipt 也没有就传空串。
- 依赖：新增 github.com/fullsailor/pkcs7。
- 部署：二进制 sha256 前缀 465c64aceefe2115a880a700，备份 `bin/xuanmanager.bak-receipt-*`，PID 14631，8891 health 200；启动时已自动建表（mgr_ios_receipt_binding 存在）。
- 当前线上：`registration.ios_app_ids` 未配置、ios 不在 attest_platforms → 三级都跳过，行为与之前完全一致（harden 放行）。
- 待验证（需 TestFlight 真机）：App Attest 证明通过、收据校验通过、收据复用被拒、配置 ios_app_ids 后切强制的拦截效果。
- 注意：客户端改动需重新打包；iOS 工程仍需 entitlements 与 iOS 14+ 部署目标，否则 App Attest 恒返回空、只剩收据路径。

### 13. 老版本 Xcode 兼容：App Attest 加编译期保护（2026-12-18 01:00）
- 现场约束：出包用的是老 Xcode，没有 Signing & Capabilities 面板，也编不了 iOS 14 SDK 的 App Attest API。
- 处理：`QingRegBridge.mm` 的 DeviceCheck 头与 `appAttest:` 方法体都用 `#if __IPHONE_OS_VERSION_MAX_ALLOWED >= 140000` 保护；老 SDK 编译时该方法直接返回空串，客户端自动降级到 App Store 收据。
- 结论：老 Xcode 也能正常出包，只是 App Attest 不生效；收据校验不依赖任何 Xcode 能力，可立即使用。
- DeviceCheck 两位不需要 entitlement，只需后台 App ID 勾能力 + 重新生成描述文件；老 Xcode 里只要重新选一次 profile 即可。
- 注意：在老 Xcode / 未开 App Attest 的情况下**不要**加 `appattest-environment` 的 entitlements，否则 codesign 会因描述文件不含该能力而失败。

### 14. 收敛为「只保留 App Store 收据」（2026-12-18 01:15）

- 决定：第三方签名 + TestFlight 的流程下，只有收据能稳定用；App Attest 与 DeviceCheck 全部撤回。
- 删除：`internal/regattest/appattest.go`、其测试、`roots/appattest.pem`、Server 里的 iosAttest 字段与 iosVerifier、客户端 `loadIosAttestation`/`appAttest:` OC 方法与 DeviceCheck 引用；`github.com/fxamacker/cbor/v2` 依赖已 tidy 移除。
- 保留：`internal/regattest/appstore_receipt.go`（PKCS#7 + Apple 根链 + bundle id + 收据 SHA-256）、迁移 `086_ios_receipt_binding.sql`、`bindIOSReceipt` 一收据一设备绑定、客户端 `appStoreReceipt` 与 `loadNativeAttestation`。
- 配置改名：`registration.ios_app_ids` → `registration.ios_receipt_bundles`（env `XUAN_REG_IOS_RECEIPT_BUNDLES`），语义是收据允许的 bundle id，可带 team 前缀（校验时自动剥离）。线上旧键已删除，当前未配置。
- 语义：可验证收据 → trust=2；没有收据/验签失败/收据被别的设备占用 → 按 harden 放行（不行就退回现在）。
- 部署：二进制 sha256 前缀 3bebd3b6c7383fc84d9d8540，备份 `bin/xuanmanager.bak-receiptonly-*`，PID 16267，8891 health 200。
- 待办：后台填入 bundle id（如 `com.fireball.qing`）并观察日志 `ios receipt verified` / `ios receipt rejected`，确认通过率后再考虑切强制。

### 15. iOS 收据优先、缺失即绕过（2026-12-18 01:30）

- 语义修正：iOS 不再依赖 attest_platforms 是否包含 ios。applyRegistrationAttestation 里对 ios 单独处理（mode != off 时）：先验收据，验过记为正常注册（trust=2，不标受限）；验不过/没配置/没上报，一律按硬化放行并标 restricted=1。即「有收据就走，没有就绕过」。
- 日志：通过 `registration accepted via ios receipt`；降级 `ios receipt unavailable, fallback to hardened registration`。
- 测试：原来断言 ios 强制拒绝的两条用例改为断言「无收据仍放行」（含配置了 bundle 但收据损坏的情况）。
- 部署：二进制 sha256 前缀 4f2b24b61866800a23447dcb，备份 `bin/xuanmanager.bak-rc2-*`，PID 16692，8891 health 200；线上实测伪造 ios 注册仍进入 CAPTCHA_REQUIRED，日志出现降级记录。
- 说明：收据只与「安装来源」有关（TestFlight/App Store 才有），与机型、iOS 版本、是否越狱无关；企业签名/自签/模拟器没有收据，必然走降级放行。

### 16. 跟随签名商 bundle id：收据白名单支持前缀通配（2026-12-18 01:05）

- 背景：第三方签名会把 bundle id 改成他们的（实测手机上 BF 包为 `WoodGrainCarver.com.app.JyHMPKIH`，原包 `com.fireball.qing` 是 NG Poker），且签名商不接受改回。
- 改动：`NewReceiptVerifier` 支持尾部 `*` 前缀通配（如 `WoodGrainCarver.com.app.*`），精确值优先；新增 `bundleAllowed` 与单测。
- 线上配置：`registration.ios_receipt_bundles = com.fireball.qing,WoodGrainCarver.com.app.*`。
- 实测：带坏收据的请求返回 `ios receipt rejected: bad format: base64` → 说明校验器已按新配置加载；无收据仍按 `ios receipt unavailable, fallback to hardened registration` 放行。
- 部署：二进制 sha256 前缀 5476b971ae635e90a3187d1e，备份 `bin/xuanmanager.bak-wild-*`，PID 17580，8891 health 200。
- 风险提示：通配会把“同一签名商账号下任意 App”的收据都认作有效，比精确匹配弱；签名商若每版换前缀，需要同步改配置。优先争取签名商固定 `WoodGrainCarver.com.app.*` 这一段。

### 17. iOS 收据 bundle 白名单进后台（2026-12-18 01:20）

- 后台「注册防护 → 设备证明」区块新增「iOS 收据 bundle id（App Store / TestFlight）」文本框，保存即生效，无需重启。
- 后端：platformSecuritySettings/updatePlatformSecurityRequest 增加 `iosReceiptBundles`；新增 `normalizeIOSReceiptBundles` 校验（字母数字点横线下划线，结尾可 `*` 通配）；GET/PUT `/api/configuration/security` 全链路接入。
- 前端：SecurityConfigurationPage 增加输入框、脏检查、格式校验、放弃修改回填。
- 当前线上值：`com.fireball.qing,WoodGrainCarver.com.app.*`。
- 部署：二进制 sha256 前缀 ca0f094a845f53857a336577，备份 `bin/xuanmanager.bak-uibundles-*`，后台 web 备份 `web.bak-uibundles-*`，PID 18603，8891 health 200、后台首页 200。

### 18. iOS 收据强制认证开关（2026-12-18 01:10）

- 新增 `registration.ios_receipt_enforce`（后台「注册防护 → iOS 收据 bundle id」下方复选框，中文名「强制认证」）。
- 关闭（默认 false）：收据验不过按硬化放行（现状）。开启：注册侧与所有 iOS 安全通道（取票/改密/客服票据）收据缺失或不匹配一律返回 `ENV_REJECTED`，即「不匹配就不允许后续注册或登录」。
- 实现：`iosReceiptEnforced(ctx)` 读开关；applyRegistrationAttestation 的 ios 分支按开关拒绝；applySessionAttestation 入口对 ios 会话先验收据再放行，通过时 SetTrust。
- 后端 GET/PUT `/api/configuration/security` 增加 `iosReceiptEnforce`；前端增加复选框与红色警示文案（企业签名/自签/模拟器无收据会全部被拒）。
- 实测：开启后伪造 ios 注册返回 ENV_REJECTED、日志 `ios receipt unavailable ... enforced=true`；关闭后恢复 CAPTCHA_REQUIRED 放行。当前线上为 false。
- 部署：二进制 sha256 前缀 77258693b4ae4fe151810e30，备份 `bin/xuanmanager.bak-enforce-*`、`web.bak-enforce-*`，PID 19414，8891 health 200。
- 注意：开启前必须确认线上 iOS 只通过 TestFlight/App Store 分发；老客户端（没上报收据）也会被拒。

### 19. 后台界面按设计系统重排（2026-12-18 01:22）

- 问题：硬化配额与 iOS 收据两段是内联样式拼的，输入框宽度与页面其它表单不一致、长说明文字溢出、勾选框与文字挤在一起，看起来“全乱”。
- 修复：改用现成设计系统类——`activity-step`（区块）、`two-column-fields`（两列/三列栅格）、`field` + `field__label` + `field__hint`（表单与说明）、`switch-row`（带说明的开关行）。数字输入改为整宽一致，说明文字自动换行；“强制认证”改为标准 switch-row，开启后红色提示用 `field__hint is-error`。
- 前端已重建并部署，旧目录备份 `web.bak-uifix-*`；首页 200，产物含 `switch-row`/`two-column-fields`。

### 20. iOS 未签名 IPA 构建（2026-12-18 01:25）

- Creator 命令行构建（platform=ios）需用 `open -a ... --args --path ... --build "platform=ios;debug=false"`，直接执行二进制会把参数当 node 参数报 bad option。
- xcodebuild：target 名是 `8L-mobile`（不是 8L），命令 `xcodebuild -project 8L.xcodeproj -target 8L-mobile -configuration Release -sdk iphoneos -arch arm64 CODE_SIGNING_ALLOWED=NO CODE_SIGNING_REQUIRED=NO CODE_SIGN_IDENTITY="" build`，Xcode 26.5 下 BUILD SUCCEEDED。
- 产物：`build/jsb-link/.../build/Release-iphoneos/8L-mobile.app`（210MB），打包为 `dist-ios/qing-unsigned-1.0.0.ipa`（168MB，arm64，bundle id com.fireball.qing，1.0.0/1.0，内置资源 8.0.54，无签名无 entitlements）。
- 已校验：二进制含 appStoreReceipt 符号；JS bundle 内含 `QingRegBridge appStoreReceipt ()NSString` 调用与 `{platform:"ios",receipt:...}` 上报逻辑。
- 注意：服务端当前 `ios_receipt_enforce=true`，未上报收据的旧 iOS 包会被拒；这份新包带收据上报。

## 修复：iOS 收据开关把登录也拦了（2026-12-18 10:45）

- 现象：账号 tt000001 用 iOS 登录返回 1006 ENV_REJECTED，日志 `ios receipt enforced rejection action=login_ticket error="verifier not configured"`。
- 与 DeviceCheck 无关：DeviceCheck 从未实现，早已从代码删除。客户端传的是 auth.attest 里的 App Store 收据。
- 两个叠加原因：1) 线上跑的是 01:05 的旧二进制，读的是后来被改名的 `registration.ios_app_ids`（已删除）→ 收据校验器构建失败；2) `ios_receipt_enforce` 被我同时套在了取票/改密通道上，配置缺失直接拒绝。
- 修复：登录类通道改为只记录收据状态、不做拦截（登录已依赖账号绑定的设备私钥）；注册侧仍按开关拦截；配置缺失（errIOSReceiptConfigMissing）时 fail-open 并记 ERROR 日志。
- 同时发现并清理了重复守护：两个 `supervise.sh` 同时存在，一个每 3 秒拉起实例并报 28802/28806/8891 端口被占用。已杀光旧守护与实例后单实例启动。
- 实测：tt000001 取票不再返回 1006，错误密码返回 1001；日志 `ios receipt not used for login channel`。
- 部署：二进制 sha256 前缀 5a3a5b6a9f239ef2baf9287a，PID 30249，超级守护 30242，8891 health 200。

## 更正：强制开关必须管住登录与注册（2026-12-18 10:52）

- 用户明确要求：`registry.ios_receipt_enforce` 就是「强制认证」总开关，用来测试有/无收据设备的行为，没有收据被拦是正确结果，不要把登录通道改成只记录。
- 因此恢复严格语义：开关打开时，iOS 的注册、取票、改密、客服票据全部走收据校验，缺失或不匹配一律 `ENV_REJECTED`；开关关闭才放行。
- 同时把「客户端没带收据」和「服务端校验器没配置」区分开：前者返回 errAttestationRequired（日志 `registration attestation required`），后者才是 verifier not configured，便于定位。
- 实测：无收据的 ios 登录 → 1006 ENV_REJECTED、日志 `ios receipt enforced rejection ... registration attestation required`；无收据的 ios 注册 → ENV_REJECTED、日志 `ios receipt unavailable ... enforced=true`。
- 部署：二进制 sha256 前缀 46c527e03ead4287ad91177c，实例 389→新版，8891 health 200。

## TestFlight 包登录被拦：收据为空（2026-12-18 13:00）

- 现象：用户装三方签名的 TestFlight 包（bundle com.Vesperakongzhongyinhe.cn，build 1.2），打开强制后登录返回 ENV_REJECTED。
- 日志：`ios receipt enforced rejection action=login_ticket error="registration attestation required"` → session.Attestation() 为空，客户端没带上收据。
- 判断：TestFlight 新装设备 appStoreReceiptURL 常为空（收据还没落盘），原实现直接返回空串。
- 修复：QingRegBridge 增加 `readReceiptData`/`refreshReceiptDataWithTimeout:`，为空时用 SKReceiptRefreshRequest 在主队列刷新并等待 12 秒；工程补 StoreKit.framework 链接（pbxproj 新增 BuildFile/FileReference 与 8L-mobile Frameworks 阶段）。
- 产物：dist-ios/unsigned-20261218-1300.ipa（MinimumOSVersion 13.0，含 receipt 刷新、收据上报、循环热更修复）。
- 注意：现网 TestFlight 包需重新签名该版本才能通过强制；临时可把 ios_receipt_enforce 关掉以便登录测试。

## 真正根因：iOS 反射调用多传了类型串（2026-12-18 13:06）

- 现象：TestFlight 包里登录/注册时 `auth.attest` 为空，服务端强制开关下返回 ENV_REJECTED，但客户端代码看起来是调了收据上报的。
- 根因：`RegSecure.ts` 的 `loadAppStoreReceipt` 写成 `callStaticMethod("QingRegBridge","appStoreReceipt","()NSString")`。Cocos iOS 的反射约定是「方法名里用冒号表示参数、零参方法不传类型串」，多出来的 `"()NSString"` 被当成第一个实参 → 方法找不到 → 抛异常被 catch → 返回空串。Android 才用 `()Ljava/lang/String;` 这种签名。
- 修复：改为 `callStaticMethod("QingRegBridge","appStoreReceipt")`；同文件其它 iOS 调用（devicePublicKey / sign:）本来就是正确写法，可对照。
- 交付方式：不需要重签名 IPA。直接改 `build/jsb-link/assets/main/index.jsc`（解码→替换字符串→重新编码），再生成热更 8.0.57 上传；远端已验证 index.jsc 内 `old_sig=0, fixed_call=1`。
- 顺带修：`.hot-update-upload-config.json` 的 host 从 154.37.155.17 改为 8.153.70.197（154 上没有 /www/html，sftp 报 No such file or directory），并加 `remote_unzip: true`。
- 线上：/up/version.manifest = 8.0.57，project.manifest 与抽检资源校验通过。
- 备注：若热更后收据仍为空，才需要上带 SKReceiptRefreshRequest 的新原生包（dist-ios/unsigned-20261218-1300.ipa 已备好）。

## 结论：TestFlight 包调用收据方法被判 INVALID_ARGUMENTS（2026-12-18 13:15）

- 设备端控制台（devicectl --console）抓到：`[ERROR] JavaScriptObjCBridge.mm:418 call (QingRegBridge.appStoreReceipt) failed, result code: -2`。
- Cocos 错误码：-2 = JSO_ERR_INVALID_ARGUMENTS（参数个数不匹配），-3 才是方法找不到。说明原生方法存在，但调用时仍按旧写法多传了一个参数。
- 设备 Documents/Remote 已是 8.0.58，Remote/assets/main/index.jsc 里调用已是两参写法（旧签名串出现 0 次）→ 热更并没有让运行中的主包脚本换成新版本（主包脚本在启动早期就从 App 内加载，热更目录只被资源扫描读到）。
- 结论：光靠热更改不动这个调用；必须有带修复 JS 的原生包（dist-ios/unsigned-20261218-1300.ipa 已含修复 + 收据刷新）。
- 过渡方案（已于 2026-12-18 18:40 撤销）：曾新增 `registration.ios_receipt_enforce_login` 把登录与注册拆开，因配置过多易混淆，现合并回单一开关 `ios_receipt_enforce`，统一控制注册、取票、改密、客服票据。
- **重要发现（2026-12-18 18:35）**：TestFlight 安装包在无内购交易时不会生成收据文件——设备容器 `Library/StoreKit/` 目录根本不存在，`mgr_ios_receipt_binding` 表 0 条。因此 `ios_receipt_enforce=true` 下 iOS 注册/登录必然全部拒绝；要让收据生效必须先让客户端主动 `SKReceiptRefreshRequest` 并由付费账号签名发布。

## 部分安卓机取票「环境异常」：attestation 证书因设备时钟偏差被判过期（2026-12-18 14:25）

- 日志：`attestation verify failed ... error="attestation: bad chain: x509: certificate has expired or is not yet valid: current time 2026-12-18T14:19:05+08:00 is after 2026-12-18T06:19:05Z" platform=android device=15e2b78fb654`。
- 含义：手机生成的 Key Attestation 叶子证书有效期在生成时刻附近（有的机型只有几分钟），设备时钟比服务端慢，验链时证书“刚过期”，于是被当成环境异常拒绝。换一台时钟正常的手机就正常——所以出现“有的机子行、有的不行”。
- 修复：`regattest/android.go` 增加 `attestationVerifyTime`，仅在证书刚好过期/未生效且偏差 <= 30 分钟时，用证书自身边界时间做校验；其余情况仍用当前时间，链校验强度不变。
- 根治：让用户在手机上开启「自动设置时间」。
- 待部署：需要重新编译并发布 XuanManager。

## 更正：容差要按整条链的有效区间夹时间（2026-12-18 14:27）

- 首次修复只夹叶子证书边界，实测仍报 `current time 06:25:52Z is before 06:25:53Z`：证书 NotBefore 比服务器当前时间晚 1–2 秒（手机时钟略快），叶子夹完后中间证书/根证书的有效期仍可能不覆盖该时刻，链校验依旧失败。
- 改为 `attestationVerifyTime(certs []*x509.Certificate)`：取整链 NotBefore 最大值 +1s、NotAfter 最小值 -1s，在 30 分钟容差内把校验时间夹进这个区间；超差仍用当前时间。
- 新增 `android_time_test.go`：小偏差（快 2 秒）通过、过期 3 分钟通过、超差 2 小时仍判过期。
- 部署：二进制 sha256 前缀 b86f8a0fdff5d79bfc341ed0，备份 `bin/xuanmanager.bak-clock2-*`，PID 28669，8891 health 200。
- 待用户真机复测；不通过则需要打印实际证书 NotBefore/NotAfter 再定位。

## 大面积「环境异常」根因：设备给的是软件证明链且中间证书 2026-01 已过期（2026-12-18 14:40）

- 诊断日志（新增，打印整条链）：`[0 Android Keystore Key notBefore=… notAfter=…(同一秒)] [1 Android Keystore Software Attestation Intermediate notAfter=2026-01-08] [2 Android Keystore Software Attestation Root notAfter=2036]`。
- 两类主因（按失败次数）：`signed by unknown authority` 19 次（软件证明根不在内置 Google 硬件根池）、`certificate has expired` 19 次（软件链中间证书 2026-01-08 过期）、`app id mismatch` 18 次（安装包签名/包名与后台白名单不一致）。
- 结论：证书有效期与设备时钟都不是主因；大量无 TEE keymaster 的机型只能提供 Software Attestation 链，这类链在 2026-01 之后必然验不过。
- 代码改动：
  1) `verifyAttestationChain` 改手工逐级验签、忽略有效期（软件链中间证书已过期）；
  2) `AndroidVerifier` 增加策略：`requireTrustedChain`（是否要求链尾落在 Google 根）与 `minTrust`（1=软件 2=TEE 3=StrongBox）；
  3) 后台配置 `registration.android_require_trusted_chain`（默认 true）与 `registration.android_min_trust`（默认 2）；缓存键包含策略，改完立即生效；
  4) 失败时日志打印链上每张证书的 notBefore/notAfter，便于定位。
- 让这批机器能登录的开关：`android_require_trusted_chain=false` + `android_min_trust=1`（接受软件证明，安全性下降，需权衡）。
- 另需处理：`app id mismatch` 说明部分测试机装的是 debug 包或旧签名包，需要在 `registration.android_signature_sha256` 里补对应证书摘要，或改装 release 包。

## 安卓证明策略进后台可配（2026-12-18 14:45）

- 后台「注册防护 → 安卓证明策略（兼容国产机型）」新增两项，保存即生效：
  - 是否要求证书链落在 Google 硬件根：`registration.android_require_trusted_chain`（默认 true）
  - 最低信任等级：`registration.android_min_trust`（1=软件 2=TEE 3=StrongBox，默认 2）
- 后端：platformSecuritySettings/updatePlatformSecurityRequest 增加 `androidRequireTrustedChain`、`androidMinTrust`；新增 `androidMinTrust(ctx)` 统一读取并夹取 1..3；缺口校验与保存逻辑接入。
- 前端：SecurityConfigurationPage 增加开关 + 下拉（中文说明），宽松模式下显示红色提示「软件证明可被伪造」。
- 国产机型要能登录：关闭「要求证书链落在 Google 硬件根」并把最低信任等级选 1。
- 未提交/未部署：改动仅在工作区，需用户自行构建、部署服务端与后台前端。

## 安卓无 GMS 机型（荣耀等）取票被拒：三道关卡只有第一道读 fallback（2026-12-18 19:34）

- 现象：真实用户（账号 137123456，荣耀新机 device_id 86b0ab1b4dcb9c13）取票一直 ENV_REJECTED，后台把 `registration.attest_fallback` 改成 `restricted` 后仍然进不去。
- 根因：客户端 `QingDeviceBridge.GenerateAttestation` 返回空串（`attest_len: 0`）——荣耀独立后国内版 MagicOS 无 GMS 认证，keymaster 不签发 attestation 证书链。`client_sig` 与白名单完全一致，确认是官方包、非重签。
- 关键缺陷：放行策略只在第①道生效，后面还有两道硬判断按 `trust>=2` 拒绝：
  1) `applySessionAttestation`（读 fallback，已放行）
  2) `loginTicketIntegrityModeWithDevice`：android 要求 trust>=2，否则返回 "rejected"
  3) `ensureAccountDeviceBinding`：android `session.Trust() < 2` 直接报 `android device attestation not verified`
- 修复：新增 `attestFallbackPermitsUnattestedBinding(ctx, platform)`——仅当 `attest_mode != off` 且 `fallback == restricted` 时，允许 android 在 trust<2 下走设备公钥绑定；②③两处都接上。仍强制：登录密码 + device_sig 签名 + 公钥绑定一致 + APK 签名白名单。
- 验证：19:34:04 `login ticket issued account=137123456 platform=android trust=0`，随后 `chat ticket issued` 进游戏成功。
- 遗留：`mgr_registration_device.restricted` 只有写入没有读取，所以“受限”当前无任何实际约束（提现/大额赠送仍可用）。需把 restricted 接到资金接口。
- 另：客户端 `BUILD_VERSION` 写死 `"8.0.0"`，日志里的 build 无法区分版本，需改成真实版本号。
- 部署：二进制 `0a5f3e8d4bb8fbaa55c98568552bcbbc`，备份 `bin/xuanmanager.bak-b2-*`。

## 换签名后热更停止：客户端硬编码旧证书指纹（2026-12-18 20:45）

- 现象：用新证书 qing2 出包并安装后，安卓不再检查热更，logcat 停在 `加载updaste完成` / `进入BASE-onload`，没有 `开始检查更新`。
- 根因：`QingGuard.java` 的 `OFFICIAL_SIGNATURE_SHA256` 写死旧证书 `3362FB28…6BCBE`，新包实际是 `BBAAA7F2…0D196` → `isOfficialSignature()` false → `isOfficialAndroidClient()` false → `panelUpdate.checkUpdate()` 在 `ensureOfficialClient()` 处直接 return。
- 修复：`OFFICIAL_SIGNATURE_SHA256` 改为数组并遍历比对，保留新旧两把；`AppIntegrity.ts` 的同名常量同步改成数组。`build-templates` 与 `build/jsb-link` 两份 Java 都已改。
- 教训：换签名时必须同时改三处白名单——服务端 `registration.android_signature_sha256`、`QingGuard.java`、`AppIntegrity.ts`，漏任何一处都会导致老包或新包异常。
- 另：卸载重装会重建 AndroidKeyStore 密钥，`device_pub_hash` 变化会导致账号设备绑定冲突，换签前应先提供自助解绑。
