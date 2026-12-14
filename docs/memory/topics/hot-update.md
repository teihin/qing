# 热更新资源：独立端口 28804 + 限速网关

更新：2026-12-14。范围：只防带宽滥用，不做防篡改。

## 为什么不做防篡改

热更资源被改只能影响**改动者自己的客户端**，服务端才是权威：注册、登录、资金都在服务端校验。
改了 JS 拿不到别人的账号，也改不了别人的数据。投入放在带宽保护上收益更大。

## 问题

源站出口 **50Mbps**，热更与游戏长连接共用。

Caddy 2.11 的 `file_server` **没有任何限速能力**（`caddy list-modules` 里没有 ratelimit），
任何人拿到 `project.manifest`（773KB，含 6188 个文件路径）就能并发拉走 134MB，把出口打满，
游戏长连接随即开始丢包——这就是历史上「带宽占满卡死」的成因。

引擎侧也有责任：`AssetsManagerEx` 默认 `_maxConcurrentTask = 32`，
单个玩家首次热更就并发 32 条连接，在 50Mbps 下每条只剩 200KB/s。

## 部署形态

```
玩家 → Caddy :28804/up/*  → reverse_proxy 127.0.0.1:8895 → hotupd → /www/html/up

:28800 的 /up/*   → 已关闭（respond 404），不再提供热更资源
```

**端口隔离**：热更在 28804，被打死也不影响 28800 的后台/客服、28802 的注册、20013+ 的游戏。

### 28800 必须显式拦截

`/www/html/up` 位于 28800 兜底 `handle` 的 root（`/www/html`）之下。
**只删掉原来的 `handle /up/*` 不够**——请求会落到兜底 `file_server` 继续对外提供。

必须替换为：

```caddy
handle /up/* {
    respond 404
}
```

## 关键前提：高防必须放通 28804

服务在高防之后。**必须先在服务商控制台把 28804 加入转发**，否则玩家连不上，热更全断。

## 闸门设计（都不依赖来源）

源站看到的是高防节点 IP，所以**按来源限流不可靠**。真正的闸门是全局约束：

| 维度 | 参数 | 默认 | 作用 |
|---|---|---|---|
| **全局带宽令牌桶** | `-bandwidth-mb` | **4**（32Mbps） | 所有连接共享，开再多连接总量也不超 |
| **大文件阈值** | `-big-file-threshold-kb` | **512** | 小于此值的文件直接放行，增量热更无感 |
| 全局并发 | `-max-global` | 24 | 防连接数耗尽 |
| accept 层连接数 | `-max-conn` | 256 | 超出直接在 TCP 层拒绝 |
| 单来源并发/速率 | `-max-per-ip` / `-max-per-sec` | 0（不限） | 高防后无意义，仅在能拿到真实 IP 时启用 |

留 18Mbps 给游戏长连接，热更最多 32Mbps。

## 抗打能力

| 攻击方式 | 结果 |
|---|---|
| 连接洪水 | `LimitListener` 在 accept 层封顶（256），超出直接拒绝 |
| 慢速攻击 | `ReadHeaderTimeout 3s` 强制断开 |
| 大文件并发刷 | 全局带宽桶封顶，总量恒定 |
| 单请求 panic | handler 内 `recover`，不会崩进程 |
| 进程崩溃 | 由 supervise/systemd 自动拉起 |

即使被打死，**注册（28802）与游戏（20013+）完全不受影响**。

## 实测数据（本地，限 1MB/s）

| 场景 | 结果 |
|---|---|
| 小文件 6 字节 | 0.002s（不限速，瞬时） |
| 大文件 2MB | 1.66s ≈ 1.2MB/s |
| **3 并发共 6MB** | **5.53s = 1.04MB/s**（总量封住） |
| 并发 14（上限 10） | 4 个 429 + 10 个 200 |
| 目录穿越 `/../../etc/passwd` | 404 |
| POST 请求 | 405 |

## 客户端配合

1. **并发改为 6**（`panelUpdate.ts`）：50Mbps 下并发越多反而越慢，
   6 并发能让每连接跑满、减少 TCP 慢启动，总吞吐通常提升 20–40%。
2. **进度改成易读文案**：`下载中 37%  49.3 MB / 134.2 MB  预计剩余 62 秒`。

## 预期体验（50Mbps + 134MB）

| 场景 | 表现 |
|---|---|
| 单人首更 | **33 秒** |
| 3 人同时 | 1.7 分钟 |
| 10 人同时 | 5.6 分钟 |
| 老用户增量 | **无感**（小文件不限速） |
| 游戏 | 始终保留 18Mbps，不卡 |

## 切换步骤（严格按顺序）

### 1. 先确认高防放通 28804

不放通就切，热更会全断。

### 2. 改 Caddy 配置

把 `deploy/caddy-hotupd-28804.conf` 的 site 块加进 `/etc/caddy/Caddyfile`，
并把 28800 块内的 `handle /up/* { ... file_server }` 换成 `respond 404`
（见 `deploy/caddy-hotupd-28800-blockup.conf`）。

```bash
caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile
sudo systemctl reload caddy
```

### 3. 部署网关

```bash
./tools/build_hotupd.sh deploy     # 编译 + 上传 + 启动，不需要 root
./tools/build_hotupd.sh status     # 看进程与回环自检
```

### 4. 生成热更包并重新打包 APK

`.hot-update-config.json` 的 `server_url` 已改为 `:28804/up`。

**必须重新执行一次热更包生成**，它会把新地址回写到：

```
assets/resources/project.manifest
assets/resources/version.manifest
```

这两个文件随 APK 打包，是客户端首次启动时读取的本地清单。
**不重新生成 + 重新打包 APK，客户端仍会指向 28800。**

### 5. 验证

```bash
curl -I http://<host>:28804/up/version.manifest   # 200
curl -I http://<host>:28800/up/version.manifest   # 404（已关闭）
```

## 老客户端的影响（重要）

已安装的旧 APK（7.0.18 及之前）内置清单指向 28800。
28800 关闭 `/up/*` 后，这些客户端**热更会失败**：

- Cocos 报「下载 manifest 失败」
- 游戏继续使用 APK 内置资源，**能正常玩，但拿不到新内容**
- 玩家需更新到新 APK 才能恢复热更

这是关闭 28800 的必然代价，按当前决定接受。

## 回滚

```bash
cp /etc/caddy/Caddyfile /etc/caddy/Caddyfile.bak-hotupd-$(date +%H%M%S)
# 把 28800 的 /up/* 改回 file_server，删除 28804 块，reload
```

hotupd 进程可保留，不占资源。

## 后续可选优化

| 项 | 收益 |
|---|---|
| PNG → WebP（114.7MB / 85%） | 包体减 50–70MB，首更缩短到 15 秒 |
| 首屏资源打进 APK | 减少首更量 |

包体优化是最大杠杆，且对任何分发方式都有益。

## 2026-12-14 15:50 部署完成（生产）

### 实际结果

| 检查项 | 结果 |
|---|---|
| hotupd 进程 | 运行中，root 指向 `/www/html`（见下方路径说明） |
| 公网 `:28804/up/version.manifest` | 200 |
| 公网 `:28804/up/project.manifest` | 200，6188 个文件 |
| 公网 `:28804/up/src/settings.jsc` | 200 |
| 公网 `:28800/up/*` | 404（已关闭） |
| 公网 `:28800/webhome/` | 200（后台正常） |
| 公网 `:28802` 注册 | 200 |
| **3 并发共 12MB** | **2.9 秒 = 4.14 MB/s**（带宽桶生效） |

配置备份：`/etc/caddy/Caddyfile.bak-hotupd-154749`
清单备份：`/www/html/up/*.manifest.bak-*`

### 两个必须记住的坑

**1. root 要指向 `/www/html` 而不是 `/www/html/up`**

Caddy 的 `handle /up/*` **不剥离路径前缀**（`handle_path` 才剥离），
所以 hotupd 收到的是 `/up/version.manifest`。root 必须是 `/www/html`，
否则会去找 `/www/html/up/up/version.manifest` 而 404。

暴露面仍然安全：Caddy 只把 `/up/*` 转发进来，外部无法借 hotupd 访问其他目录。

**2. 公网访问必须用带结尾点的 FQDN**

```
72679781.tjkdplus.com.cname.hcnamedns.com     -> 403 Beaver（阿里云备案拦截）
72679781.tjkdplus.com.cname.hcnamedns.com.    -> 200 OK
```

阿里云的未备案拦截按 `Host` 头做域名匹配，**带结尾点的绝对域名匹配不上、被放行**。
客户端配置（`GameDef.ts` 与热更清单）本来就是带点的写法，所以玩家访问正常；
只有手工 curl 测试时不带点，才会误判成「全站被拦」。

排查时务必使用带点的地址，否则会得出错误结论。

### 启动命令（当前生效）

```bash
cd /www/.xuanmanager
setsid nohup ./bin/hotupd -addr 127.0.0.1:8895 -root /www/html \
  -bandwidth-mb 4 -big-file-threshold-kb 512 -max-global 24 -max-conn 256 \
  >> logs/hotupd.log 2>&1 < /dev/null &
```

注意：`pkill -f "bin/hotupd -addr"` 会把执行该命令的 shell 一起匹配杀掉，
必须用 `pkill -x hotupd`。

### 仍需完成

1. 重新生成热更包（会把 28804 回写 `assets/resources/*.manifest`），再重新打包 APK；
   否则新装客户端的内置清单仍指向 28800。
2. 客户端并发 6 与进度文案需随下次构建生效。
3. 老客户端（内置清单指向 28800）热更会失败，游戏可用但拿不到新内容（已确认接受）。


## 2026-12-14 16:00 限速参数接入后台实时配置

### 机制

```
后台「安全 → 注册防护 → 热更限速」面板
  -> PUT /api/configuration/security（带权限校验）
  -> platform_settings 表
  -> GET /api/internal/hotupd-config（仅本机可访问）
  -> hotupd 每 10 秒轮询一次，值变化立即生效
```

改参数**不需要重启任何进程**，也不需要登录服务器。

### 四个可调参数

| 参数 | 键 | 默认 | 说明 |
|---|---|---|---|
| 全局带宽上限 | `hotupdate.bandwidth_mb` | 4 | MB/s，0 为不限；50Mbps 出口建议 4 |
| 大文件阈值 | `hotupdate.big_file_threshold_kb` | 512 | 小于此值不限速，增量热更无感 |
| 全局并发 | `hotupdate.max_global` | 24 | 同时进行的下载连接数 |
| 连接数硬上限 | `hotupdate.max_conn` | 256 | accept 层封顶，抗连接洪水 |

### 实现要点

- `cmd/hotupd` 新增 `-config-url` 与 `-poll-sec`；启动先拉一次，之后按间隔轮询；
  拉取失败沿用上一次的值，不会因为后台不可用而放开限速。
- 参数用 `atomic.Value` 保存，读路径无锁；`bandwidth.setRate` 与 `limiter.setLimits`
  支持运行时调整，不需要重建对象。
- 下发接口 `GET /api/internal/hotupd-config` 在 handler 内校验来源必须是回环地址，
  避免被公网借道读取配置。

### 端到端实测

用本地假配置服务指向 hotupd，2 秒轮询间隔下验证：

```
改动前 4MB/s:  4MB 用时 0.75s
改为 1MB/s:    4MB 用时 3.75s    <- 生效
改为不限速:    4MB 用时 0.00s    <- 生效

日志：
参数已更新 bandwidth=1MB/s bigFile=512KB global=24 maxConn=256
参数已更新 bandwidth=0MB/s bigFile=512KB global=24 maxConn=256
```

生产环境参数接口返回：

```json
{"data":{"bandwidth_mb":4,"big_file_threshold_kb":512,"max_global":24,"max_conn":256},"ok":true}
```

### 生产启动命令（已含后台参数）

```bash
cd /www/.xuanmanager
setsid nohup ./bin/hotupd -addr 127.0.0.1:8895 -root /www/html \
  -bandwidth-mb 4 -big-file-threshold-kb 512 -max-global 24 -max-conn 256 \
  -config-url http://127.0.0.1:8891/api/internal/hotupd-config -poll-sec 10 \
  >> logs/hotupd.log 2>&1 < /dev/null &
```

后台若不可用，hotupd 继续用上一次成功拉取的值；启动参数只是兜底初值。


### 2026-12-14 16:03 修复：保存后页面显示成 0

**现象**：后台修改热更限速参数并保存后，四个输入框全部显示 0。

**排查结果**：数据库里其实是正确的（`bandwidth_mb=10`、`max_global=40`），
hotupd 也正确收到并生效（日志 `参数已更新 bandwidth=10MB/s global=40`）。
问题只在界面显示。

**根因（两个叠加）**：

1. `handleUpdatePlatformSecurity` 返回给前端的 `current` 对象是在改动**之前**构造的，
   没有填 `Hotupdate*` 四个字段。Go 序列化 int 零值不做省略，于是 JSON 里是 `0`，
   前端 `applyResult(result)` 拿它覆盖输入框，看起来就是「保存后全变 0」。
2. `savePlatformSetting` 保存后没有失效配置缓存（TTL 10 秒），
   同一请求内回读会拿到旧值，表现为「保存了但显示的还是老数字」。

**修复**：

- PUT 返回的 `current` 补齐四个 `Hotupdate*` 字段；
- `savePlatformSetting` 成功后调用 `invalidatePlatformSettings()`；
- 前端保存后改为 `await load()` 重新拉权威值，不再只依赖 PUT 响应。

**验证**：重新部署后 `/api/internal/hotupd-config` 返回
`bandwidth_mb=10, big_file_threshold_kb=512, max_global=40, max_conn=256`，
与数据库一致；热更 200、后台 200、健康检查 200。


## 2026-12-14 16:35 并发上限取值依据

### 关键约束：客户端对 429 是硬失败

```
CCDownloader-curl.cpp:359   curl_easy_setopt(handle, CURLOPT_FAILONERROR, true)
重试逻辑                       无（grep retry 命中 0）
```

即 **HTTP >= 400 一律视为下载失败**，客户端不会重试，页面直接显示「更新失败」。
所以并发闸门**不能用来做常态限流**——一旦触发就是玩家热更彻底失败，
比慢一点严重得多。真正管住带宽的是 `bandwidth_mb`，并发只是洪水兜底。

### 实测证据（生产）

| 配置 | 压测 | 结果 |
|---|---|---|
| max-global=40 | 50 并发下 542KB 文件 | **9 个 429**，其余 41 个 200，耗时 5s |
| max-global=40 | 30 / 60 并发小文件 | 全部 200（小文件完成太快，不占并发位） |
| max-global=512 | 50 并发 542KB | **全部 200**，限流日志不再增长 |

结论：只有「大文件 + 高并发」才会真正占住并发位；小文件（JSON）几乎不占。

### 推荐取值与依据

| 参数 | 值 | 依据 |
|---|---|---|
| 全局并发 `max_global` | **512** | 约可承载 85 个客户端同时更新（每端 6 并发）；常态不触发 |
| 连接数上限 `max_conn` | **2048** | 进程 fd 上限 65535、当前仅用 8，内存 31GB；纯洪水兜底 |
| 全局带宽 `bandwidth_mb` | **5** | 40Mbps，50Mbps 出口留 10Mbps 给游戏 |
| 大文件阈值 `big_file_threshold_kb` | **512** | 小文件不限速，增量热更无感 |

### 必须诚实说明的物理限制

50Mbps 出口下，多人同时全量更新的耗时**由带宽决定，与并发参数无关**：

| 同时更新人数 | 5MB/s 下每人耗时（134MB） |
|---|---|
| 1 人 | 27 秒 |
| 3 人 | 80 秒 |
| 10 人 | 4.5 分钟 |
| 20 人 | 9 分钟 |

调高并发不会让这组数字变快，只会让失败变成「慢」。
真正的改善手段是**减小包体**（114.7MB 的 PNG 转 WebP 可减 50–70MB）与客户端错峰启动。


### 2026-12-14 16:45 补上守护（原先遗漏）

发现 hotupd 是 `setsid nohup` 手工启动，**不在 supervise.sh 里也没有 cron**，
服务器重启或进程崩溃后不会自动恢复。已补齐：

- 新增 `/www/.xuanmanager/hotupd.sh`（start / stop / restart / status），
  照 chattool、audio-server 的既有写法：已在运行时打印 `already running` 并退出 0；
- crontab 增加两条：
  ```
  @reboot        /www/.xuanmanager/hotupd.sh start
  * * * * *      /www/.xuanmanager/hotupd.sh start  (过滤 already running)
  ```
- 启动参数内置在脚本里：`-bandwidth-mb 5 -big-file-threshold-kb 512
  -max-global 512 -max-conn 2048 -config-url ... -poll-sec 10`。

**停止必须用 `pkill -x hotupd`**：`pkill -f "bin/hotupd -addr"` 会把执行该命令的
shell 自身一起匹配杀掉（已验证踩过）。

实测：手动 kill 后由 cron 在约 50 秒内自动拉起，热更 200 恢复。

### 生产最终状态（2026-12-14 16:45）

| 项 | 状态 |
|---|---|
| 公网 `28804/up/version.manifest` | 200 |
| 公网 `28804/up/src/settings.jsc` | 200 |
| 公网 `28800/up/*` | 404（已关闭） |
| 公网 `28800/xuanmanager/` | 200（后台正常） |
| 公网 `28802` 注册 | 200 |
| hotupd 进程 | 运行中，cron 守护 2 条 |
| 当前生效参数 | bandwidth 5MB/s、bigFile 512KB、global 512、maxConn 2048 |

