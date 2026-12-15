# APK 安全加固参考手册

> **来源**：《兰亭序》(com.xgm.ltx) 12-1 月全量逆向 + 渗透测试
> **投入**：逆向 19 小时 + 渗透 8 小时，累积 233 个反编译函数、104 个命令字、5 轮服务端攻击
> **定位**：**反面教材 + 正面示范**。把"被打穿的"写清楚怎么修，把"扛住了的"写清楚为什么能扛
> **读者**：另一个 APK 项目的加固实施者
> **日期**：2026-12-13

---

## 目录

| 章 | 内容 |
|---|---|
| 0 | 一句话结论与威胁模型（T1–T9） |
| 1 | 被攻破的 13 个问题（证据 + 原理 + 修复代码） |
| 2 | 客户端防线：从"全裸"到"可接受" |
| 3 | Lua 脚本保护（这个游戏最致命的暴露，5 级方案） |
| 4 | 热更新通道加固 |
| 5 | 通讯协议防篡改 / 防伪重放 |
| **5.5** | **SDK 与业务的分层（唯一做对的架构）** |
| **6** | **防止脱离 APK 独立实现协议（最重要的一章）** |
| 6.5 | 实战案例数据（可直接用于评审/说服） |
| 7 | 7 类客户端攻击的纵深防御 |
| 7.5 | 一个真实踩到的坑：线程安全与崩溃 |
| 8 | 分层加固的参考架构与完整代码骨架 |
| 9 | 自测清单（攻击者视角 12 项 + 评分表） |
| 10 | 附录：完整正反对照 + 7 天实施排期 |

---

## 第 0 章：一句话结论与威胁模型

### 0.1 一句话

> **这个游戏的服务器打得非常硬，客户端却没有任何保护。**

它是这样分工的：

```
客户端：明文 Lua / 明文设备串 / 外部存储明文密码 / 无加密校验 / 无反调试
服务器：会话级随机密钥 + 状态机校验 + 失败即沉默 + 高速率限制
```

结果就是：

| 攻击者目标 | 结果 | 原因 |
|---|---|---|
| 抓包看明文 | ❌ 做不到 | 业务帧会话级随机密钥（80 万次组合 0 命中） |
| 脱离 APK 自己发包 | ❌ 做不到 | 状态机前置校验，缺会话直接丢弃 |
| 进服务器 / 打崩 | ❌ 做不到 | 沉默 + 速率限制 |
| **改客户端逻辑、读内存、伪造身份** | ✅ **全部可行** | 客户端零保护 |

**结论：它的服务器值得借鉴，它的客户端必须反向设计。**

### 0.2 威胁模型（你另一个 APK 要防御的）

| 编号 | 攻击者能力 | 本项目是否已被用于攻击 |
|---|---|---|
| T1 | 反编译 APK / 脱壳 | ✅ 完全可行（APK 未加固） |
| T2 | 抓明文 Lua / 资源 | ✅ 完全可行（Lua 明文加载） |
| T3 | 内存读取（判断牌型、读字段） | ✅ 完全可行（无内存保护） |
| T4 | Hook 关键函数（发包 / 收包） | ✅ 完全可行（无 hook 检测） |
| T5 | 伪造设备 / 重放会话 | ✅ 可行（设备串自报、明文） |
| T6 | 篡改热更新包 | ⚠️ 部分可行（DB 可写，但包强加密） |
| T7 | 篡改通讯 | ❌ 不可行（业务帧加密） |
| T8 | 脱离 APK 实现协议 | ❌ 不可行（状态机 + 会话密钥） |
| T9 | 本地数据窃取 | ✅ 完全可行（明文/外部存储） |

**你另一个 APK 的加固，就是把 T1–T9 逐条堵上。**

---

## 第 1 章：被攻破的 13 个问题（直接抄修复方案）

### 1.1 高危 3 个

---

#### H1：越权读取群财务数据（服务端未校验关系）

**怎么被发现的**

```
协议：0x30060（读群内部数据）
入参：群号（6 位数字）
客户端行为：只有"我加入的群"才调用它
服务端行为：不看客户端，只看参数 → 任何群号都返回数据
```

**实测证据**

```
账号 A（408833，群 372942 成员）：读群 372942 → 额度 14614
账号 B（660276，从未加入任何群）：
  → 发送 0x30060(372942)
  → 客户端状态变成 club=372942, ujob=0（非成员）
  → 但拿到了：群名/群主/总额度 26898/运营模式/公告
```

`ujob=0` 是关键证据：**服务端知道他不是成员，但照样把数据给了**。

**为什么会这样**

```
客户端：只显示"我加入的群"的入口 → 攻击者绕过 UI 直接发协议
服务端：只校验"群存在"，没校验"请求者是否是成员"
```

**修复方案**（P0）

```
① 每个带"资源 ID"的接口，必须校验"请求者与该资源的关系"
   伪代码：
   function handle_read_club(conn, club_id):
       club = db.get_club(club_id)
       if not club: return 静默丢弃

       # 关键：关系校验
       relation = db.get_relation(conn.uid, club_id)
       if relation == nil:
           return 静默丢弃          # 不是成员，什么也不返回

       # 分级返回
       if relation == "admin":
           return full_data(club)          # 含额度/运营模式
       else:
           return basic_data(club)         # 只含群名

   # 财务字段（额度/带入/代扣）单独再校验一次
   if field in ["gedu","drzun","dkzun"] and relation != "owner":
       strip(field)
```

**通用规则**

> 任何形如 `read_by_id(id)` 的接口，必须额外做一次**关系校验**。
> 不要指望客户端"只请求自己的"。

---

#### H2：微信登录单因子 openid（可无限建号）

**怎么被发现的**

```
协议：0x20004（微信登录）
字段：账号(openid), 昵称, 头像, 设备识别码
        ↑ 没有密码、没有微信票据、没有签名
```

**实测证据**

| 输入 | 结果 |
|---|---|
| `wx4601`（一个**已存在的密码账号**的名字） | 建了 **新号 275203**，不是登录那个号 |
| `wx4601`（第二次） | 回到 275203（同号） |
| 任意随机串 | 都能建号，**每个号送 1000 雁豆** |

**三个致命点**

```
① 没有第三方票据校验：正常应该 "客户端拿 code → 服务端换 openid"
② openid 不存在时自动建号：等于把注册接口开在登录接口上
③ 赠送资产按账号维度（不是设备/实名维度）
```

**修复方案**（P0）

```python
# 错误做法（这个游戏）
def wx_login(openid, nick, avatar, device):
    user = db.get_by_openid(openid)
    if not user:
        user = db.create(openid)         # ← 直接建号
        grant(user, 1000)                # ← 直接发钱
    return login(user)

# 正确做法
def wx_login(code, device):
    # ① 服务端换票据，客户端不能给 openid
    openid = wechat.exchange_code(code)
    if not openid:
        return 静默丢弃

    # ② 校验设备
    if not verify_device(device):
        return 静默丢弃

    # ③ 首次登录不走"自动建号"，走绑定流程
    user = db.get_by_openid(openid)
    if not user:
        return {"need_bind": True}       # 要求手机/邀请码/人机

    return login(user)

# ④ 赠送资产按设备/实名维度
if not granted_before(device_id, real_name):
    grant(user, 1000)
```

**通用规则**

```
① 所有第三方凭证（微信/支付宝/支付）必须【服务端交换】，不接受客户端直传
② 登录接口不要自动建号，建号是独立接口且有风控
③ 资产赠送按【设备+实名】维度，不按账号
```

---

#### H3：交易密码明文存外部存储 + 本地 SQL 注入

**怎么被发现的**

```bash
# 库在外部存储，公开可读
/sdcard/Android/data/com.xgm.ltx/files/AppDataBase.db
-rw-rw----  u0_a175  ext_data_rw

# 直接读
adb shell sqlite3 /sdcard/.../AppDataBase.db '.tables'
# 账号薄  记住密码  热更新  牌局设置
```

源码里 10+ 处明文写入：

```lua
CS.SQLITE.Exec(string.format(
  "insert into 记住密码(ID,记住,密码)values(%d,%d,'%s')",
  CS.GLOBAL.myinfo.upid, jizhumima, sho))   -- sho 是交易密码原文
```

**实测 SQL 注入**

```
输入：x', 记住=1 where ID=1 --
生成：UPDATE 记住密码 SET 密码='x', 记住=1 WHERE ID=1 --' WHERE ID=2
结果：ID=1（别人的行）被改，ID=2 未动
```

**修复方案**（P0，四层一起改）

```
① 存储位置：从 /sdcard/Android/data/ 挪到 /data/data/<pkg>/databases/
   AndroidManifest 里 requestLegacyExternalStorage 要删掉
   （这个游戏设了 =true，直接导致外部可读）

② 密码不存明文：存 HMAC-SHA256(密码, 设备盐)
   或者干脆不存，只存服务端下发的短期 token

③ SQL 用参数化，禁止 string.format 拼接
   ❌ CS.SQLITE.Exec("update ... set 密码='" .. pwd .. "'")
   ✅ CS.SQLITE.Exec2("update ... set 密码=?", {pwd})
   （如果 SQLite 封装不支持参数化，至少转义单引号）

④ 敏感表加密：记住密码 / 账号薄 用 SQLCipher，密钥不能硬编码
```

---

### 1.2 中危 5 个

---

#### M1：`0x200017` 等调控接口暴露在玩家协议里

**问题**

服务端的 7 个"调控玩家输赢"的制度化能力，**全部通过普通玩家协议下发**：

| cmd | 功能 | 参数 |
|---|---|---|
| `0x200017` | 存储区域（给指定玩家设 winv/ctrl） | `upid, winv, ctrl` |
| `0x300059` | 平衡设置 | `club, upid, winv, 0` |
| `0x200025` | 全局平衡滑条 0–100 | `pinh` |
| `0x300053` | 牌型设置（指定出奖牌型/手数/比例） | `poli, paix, open, shou, bili` |
| `0x300051` | 奖池灌分 | `poli, gold` |
| `0x100018 / 0x100019` | **牌桌调试后门**（给指定玩家发指定 4 张牌） | `upid, dp1..dp4` |

**实测结果：这个游戏做得对（服务端强制拒绝）**

```
ujob=1 的账号 → 打这些接口 → 全部静默丢弃 → 重登 flag/ctrl 全未变
（但也只是"对"，因为门槛在服务端，客户端所有接口都暴露）
```

**修复方案**（P0）

```
① 把"调控/发牌/平衡"从玩家协议里移出去
   - 独立端口或独立 TLS 会话
   - 独立的 cmd 段（不要 0x2000xx 这种顺序号）
   - 独立的鉴权体系（不是玩家 token）

② 即使移出去，也必须做双重校验
   - 角色（是否管理员）
   - 动作（是否被授权做这个操作）
   - 频率（是否异常）
   - 审计（能否回溯）

③ 客户端里【不应该出现】这些接口的代码
   这个游戏在客户端保留了 7 个后门的发包函数 —— 等于把接口清单交给攻击者
```

---

#### M2：设备标识自报 + 明文传输

**问题**

```
格式：<Build.MANUFACTURER> <Build.MODEL>-<md5>
例：  Google sdk_gphone64_arm64-f05ca29fac8666ca84943fc0ed0db625
```

**服务端校验方式：精确字符串比对**

实测：

| 传的设备串 | 结果 |
|---|---|
| 原串 | ✅ 通过 |
| 只改型号 | ❌ `-11` |
| 改大小写 | ❌ `-11` |
| 多一个字符 | ❌ `-11` |
| 只给 md5 | ❌ `-11` |

**看起来很强，实际上很弱**

```
① 注册时这个字段由客户端给 → 攻击者可以预先用"任意目标设备串"注册
② 登录时明文上行（PAK 里就是一段字符串）
③ 本地 DB 里可能留痕
④ 一旦拿到这个串 = 换设备登录，等价于第二把密码且更弱
```

**修复方案**（P0）

```
① 设备证书：注册时签发证书，之后用【证书私钥签名挑战】登录
   而不是"报一个字符串让服务端比对"

② 签名挑战流程
   客户端 → server: "我是设备 X，请给挑战"
   server  → client: nonce（一次性）
   client  → server: nonce 签名 + 设备证书
   server  → 校验证书链 + 签名 + nonce 未用过

③ 硬件指纹只在注册时上报一次，之后不再传输
```

---

#### M3：热更新缓存可写 + 外部存储 DB

**问题**

```
/sdcard/Android/data/com.xgm.ltx/files/
├── 37b77c12abb6fdcaec1c2a6ebe31ee0e    （模块包，加密）
├── ffd10b2d29d2af8f86f5cb2270d94d9e    （模块包，加密）
├── AppDataBase.db                      ← 外部存储，可写
└── 热更新表：login | md5 | md5 | size | size
```

**这个游戏的实际情况**

| 攻击动作 | 结果 |
|---|---|
| 直接改模块内容 | ❌ 改了就校验失败（熵 7.997 强加密） |
| 改内容 + 改文件名 + 改 DB 的 md5 | ⚠️ 理论可行，但要先构造合法加密包 |
| 删掉缓存 | ✅ 客户端卡死（无自愈） |
| 模块互换 | ✅ 客户端崩溃 |

**做对了什么**：模块包是强加密的，文件名 = 内容 md5，改了文件名也对不上
**做错了什么**：DB 在外部存储可写（虽然模块包改不了，但 `热更新` 表可以改）；缓存损坏无自愈

**修复方案**（P0/P1）

```
① 模块包加【非对称签名】
   - 服务端私钥签名，客户端内置公钥验签
   - 即使攻击者能改文件，也无法伪造签名
   - 比"文件名=md5"强得多

② 缓存位置改私有目录
   data/data/<pkg>/files/   而不是 /sdcard/...

③ 校验失败要有自愈
   if not verify(mod):
       delete(mod)
       redownload()        ← 而不是卡死在加载页

④ 加载前扫内存，防止"磁盘上一份、内存里被改一份"
```

---

#### M4：通讯层会话密钥（做对了的，要抄）

**这是唯一一个"攻击者完全打不动"的地方，值得整体借鉴。**

**它的做法**

```
每次启动：
  客户端 ── 连接 ──▶ 服务器
  客户端 ── 协商 ──▶ 服务器
  服务器 ── 下发 ──▶ 本次会话随机密钥 K
  之后所有业务帧用 K 加密
  密钥不落盘、不硬编码、不跨会话复用
```

**实测攻击结果**

| 尝试 | 结果 |
|---|---|
| 静态提取密钥 | ❌ 没有静态密钥 |
| 穷举（80 万次） | ❌ 0 命中 |
| 录制重放 | ❌ 跨会话无效 |
| 离线构造包 | ❌ 根本做不到 |

**它还有第二道墙：状态机前置校验**

```
注册请求必须在完整会话上下文里发出：
  已连接 → 已握手 → 已认证 → 序号连续
缺任何一步 → 服务端直接丢弃（连错误码都不给）
```

**你要抄的是这两条合起来的：**

```
每会话协商随机密钥 + 服务端状态机校验
= 攻击者必须运行真实客户端
= 无法离线批量构造
```

**具体实现参考（第 6 章会展开）**

```python
# 客户端
session = handshake(server_pubkey)
K = ECDH(client_priv, server_pub)

def send_biz(cmd, payload):
    seq = next_seq
    plain = struct.pack("<II", seq, cmd) + payload
    cipher = K.encrypt(plain, nonce=counter)
    return frame(cipher)

# 服务端
def handle_biz(frame):
    # ① 会话有效性
    sess = sessions.get(frame.session_id)
    if not sess: return 静默丢弃        # 不给原因

    # ② 序号连续（防重放）
    if frame.seq != sess.last_seq + 1:
        return 静默丢弃

    # ③ 时效
    if abs(now - frame.ts) > 30:
        return 静默丢弃

    # ④ 解密
    plain = sess.K.decrypt(frame)

    # ⑤ 业务前置条件
    if cmd == "register" and not sess.handshaked:
        return 静默丢弃
```

---

#### M5：缓存损坏导致客户端永久卡死

**问题**

```
删改 files/ 下的模块文件或 热更新 表
  → 客户端卡"请稍候…"，进度条满格不动
  → 没有任何报错
  → 玩家只能清应用数据
```

**实测：我们误触发了 3 次，每次都只能 `pm clear` 恢复。**

**修复方案**（P1）

```
① 校验失败自动清除重下
② 加载超时（如 15s）回退到"重新下载"
③ 显示错误提示，而不是永远转圈
④ 考虑双份缓存（A/B 切换），损坏时用另一份
```

---

### 1.3 低危 5 个（也要改）

| # | 问题 | 修复 |
|---|---|---|
| L1 | `0x10005` / 空参 `0x10004` 能把客户端打崩（原生层） | 原生层入参校验；异常不直接 abort |
| L2 | 账号名归一化不一致（注册去前导空格不区分大小写，登录反之） | 统一归一化；唯一索引与查询路径用同一套 |
| L3 | `extractNativeLibs=true` + `requestLegacyExternalStorage=true` | 前者改 false 或做完整性校验；后者删掉 |
| L4 | 客户端零权限校验（所有校验靠服务端） | 客户端也加，但**不作为安全边界**（防误操作 + 防低级攻击者） |
| L5 | 命令号可枚举（0x2000xx 连续）+ 群号连续分配 | 命令号随机化；资源 ID 随机化 |

---

## 第 2 章：客户端防线（从"全裸"到"可接受"）

### 2.1 这个游戏的客户端防护评分

| 维度 | 得分 | 说明 |
|---|---|---|
| 反调试 | 0/10 | 完全无（我们可以随便 attach） |
| Hook 检测 | 0/10 | 无 |
| 完整性校验 | 0/10 | 无（`libcf-msc.so` 没校验自身） |
| Lua 保护 | 0/10 | **明文加载**，`luaL_loadbufferx` 一钩全拿 |
| 数据存储保护 | 0/10 | 明文 + 外部存储 |
| 通讯加密 | 9/10 | 会话级随机密钥（这个满分） |
| 服务端鉴权 | 8/10 | 严格，但有两处漏的（H1/M1） |

**总分：17/70。你的目标应该至少 45/70。**

### 2.2 加固实施顺序（按 ROI 排）

```
第一优先（成本低、效果大）
  ① 删掉 requestLegacyExternalStorage / WRITE_EXTERNAL_STORAGE
  ② 数据库挪回私有目录 + 敏感表加密
  ③ 混淆 + 反调试基础（让静态分析变贵）

第二优先（中成本）
  ④ Lua → 字节码 + 加密 AssetBundle
  ⑤ 完整性校验（签名校验 + .so 校验码）
  ⑥ Hook 检测（frida / xposed / 自注入）

第三优先（高成本、看需要）
  ⑦ 自定义解释器 / Lua 编译为原生
  ⑧ 通讯层增加"设备证书挑战"
  ⑨ 行为风控（服务端看异常模式）
```

### 2.3 具体做法（代码级）

#### 2.3.1 AndroidManifest 的 5 个必改项

```xml
<!-- ❌ 这个游戏全中了 -->
<application
    android:extractNativeLibs="true"          <!-- 改成 false，或加载时自校验 -->
    android:requestLegacyExternalStorage="true"  <!-- 删掉 -->
    android:debuggable="true"                 <!-- 绝对不能有 -->
/>

<!-- ❌ 不要的权限 -->
<uses-permission android:name="android.permission.WRITE_EXTERNAL_STORAGE"/>
<uses-permission android:name="android.permission.READ_EXTERNAL_STORAGE"/>
<!-- 改 targetSdk >= 30 并用 scoped storage -->

<!-- ✅ 加 -->
<application
    android:allowBackup="false"
    android:fullBackupContent="false"
    android:usesCleartextTraffic="false"
    android:networkSecurityConfig="@xml/nsc"/>
```

`res/xml/nsc.xml`：

```xml
<network-security-config>
    <base-config cleartextTrafficPermitted="false">
        <trust-anchors>
            <certificates src="system"/>
            <!-- 不要"src=user"，这会信任用户装的 CA -->
        </trust-anchors>
    </base-config>
    <domain-config>
        <domain includeSubdomains="true">your-api-domain.com</domain>
        <pin-set expiration="2027-01-01">
            <pin digest="SHA-256">AAAA...</pin>
        </pin-set>
    </domain-config>
</network-security-config>
```

#### 2.3.2 反调试（这个游戏完全没有）

```cpp
// ① ptrace 自保护
int ptrace_self_defending() {
    if (ptrace(PTRACE_TRACEME, 0, NULL, NULL) == -1) {
        // 已被 attach
        _exit(1);
    }
    return 0;
}

// ② 读 /proc/self/status 的 TracerPid
bool is_being_traced() {
    FILE *f = fopen("/proc/self/status", "r");
    char line[256];
    while (fgets(line, sizeof(line), f)) {
        if (strncmp(line, "TracerPid:", 10) == 0) {
            int pid = atoi(line + 10);
            fclose(f);
            return pid != 0;
        }
    }
    fclose(f);
    return false;
}

// ③ 检测 frida 特征
bool detect_frida() {
    // 端口
    if (connect_to("127.0.0.1:27042")) return true;
    // 线程名
    if (find_thread("gum-js-loop") || find_thread("frida")) return true;
    // 内存映射
    if (scan_file("/proc/self/maps", "frida")) return true;
    // 默认命名管道
    if (access("/data/local/tmp/re.frida.server", F_OK) == 0) return true;
    return false;
}

// ④ 定时轮询（不能只在启动时查）
void watchdog() {
    while (true) {
        if (is_being_traced() || detect_frida()) {
            // 策略：不要立刻退出（会提示攻击者"你被发现了"）
            // 而是：篡改返回值 / 静默降级 / 上报服务端
            inject_fake_behavior();
            report_to_server();
        }
        sleep(1);
    }
}
```

**关键原则**

```
❌ 检测到了就 exit()       → 等于告诉攻击者"这里有检测，绕过它"
✅ 检测到了不退出，而是：
   - 记录
   - 上报服务端
   - 返回假数据
   - 或延迟很久才生效
```

#### 2.3.3 完整性校验（这个游戏没有）

```cpp
// ① 校验 .so 自身
bool verify_self() {
    // 遍历 lib/arm64-v8a 下的 .so
    // 计算每个文件的哈希
    // 与硬编码（更好：远端的）哈希表比对
    // 注意：哈希表本身要加密存储
}

// ② 校验签名
bool verify_signature(JNIEnv *env) {
    // 通过 Java 反射拿 PackageManager.getPackageInfo
    // 取签名 → 与硬编码签名比对
    // 注意：这个容易被 hook，所以还要
    // ③ 在 native 里重复校验一次（不走 Java）
}

// ④ 校验内存中的代码段
bool verify_code_segment() {
    // 读 /proc/self/maps，找 .text 段
    // 计算哈希
    // 与磁盘文件比对（如果被 inline hook，会不一致）
}
```

#### 2.3.4 数据存储加固

```java
// ❌ 这个游戏的做法
ContentValues cv = new ContentValues();
cv.put("密码", pwd);      // ← 明文
db.insert("记住密码", null, cv);
// 而且库在 /sdcard/...

// ✅ 正确做法
String salt = getDeviceSalt();              // 设备唯一
String hashed = HMAC_SHA256(pwd, salt);     // 不可逆
// 或者更彻底：不存密码，只存服务端 token（24h 过期）

// 库位置
getDatabasePath("AppDataBase.db")            // 自动在私有目录
// 敏感表用 SQLCipher
SupportFactory factory = new SupportFactory(SQLiteDatabase.getBytes(passphrase));
// passphrase 不能硬编码，用 Android Keystore 派生
```

---

## 第 3 章：Lua 脚本保护（这个游戏最致命的暴露）

### 3.1 它是怎么被打穿的

```javascript
// 5 行 frida 脚本，拿到全部脚本
Interceptor.attach(Module.getExportByName("libxlua.so", "luaL_loadbufferx"), {
  onEnter(a) {
    var sz = a[2].toInt32();
    send({name: a[3].readUtf16String(), size: sz},
         a[1].readByteArray(sz));          // ← 明文一次性全部带走
  }
});
```

**结果**：

```
script_01.lua    1.2 KB
script_02.lua    11 KB
script_03.lua    4.9 KB
script_04.lua    1.2 KB
script_05.lua    292 KB    ← 主逻辑，6351 行
```

而且——

```
✅ 带完整中文注释
✅ 函数名、变量名全部可读
✅ 业务逻辑一目了然
```

后续我们靠它拿到了：

- 104 个命令字的业务语义（cmd → 功能的完整映射）
- 每个接口的字段结构和顺序
- 权限位的定义（`flag & 0x20` = 权限管理）
- 牌型解析、结算公式
- 调试后门的入口

**这等于把完整的设计文档交给了攻击者。**

### 3.2 根因

```
① Lua 是明文加载的（不是字节码，更不是加密的）
② libxlua 是标准版，导出表完整
③ 没有任何检测（hook 了不会被发现）
```

### 3.3 加固方案（分 5 级，按成本排）

#### 级别 1：编译成字节码（成本：极低）

```bash
# 把 .lua 编译成 .luac
luac -s -o script.luac script.lua     # -s 去符号
```

**效果**：需要反编译工具（unluac / luadec），5 分钟能搞定
**评价**：⭐⭐（只能挡住不会的人）

---

#### 级别 2：字节码 + 魔改 Lua 解释器（成本：中）

```
① 改 Lua 源码里的 LUAC_HEADER_SIGNATURE
② 用魔改后的 luac 编译
③ 客户端链接魔改后的 liblua
```

**效果**：标准 unluac 加载失败（版本/签名不匹配）
**破解方式**：patch 回去 / 用魔改版源码编译反编译器
**评价**：⭐⭐⭐（能挡住 90% 的人）

---

#### 级别 3：字节码 + 加密 AssetBundle（成本：中）

```
① 脚本编译成 .luac
② 放进 AssetBundle
③ AssetBundle 整体加密（密钥存在 .so 里）
④ 加载时：解 AssetBundle → 内存 → luaL_loadbuffer
```

**效果**：磁盘上不可见，内存中一次性存在
**破解方式**：hook 加载点（这个游戏就是死在这里）
**评价**：⭐⭐⭐

**关键**：即使放进 AssetBundle，最终还是要 `luaL_loadbuffer` —— **内存里一定有一次明文**。

---

#### 级别 4：加载时清空 / 分段加载（成本：中）

```cpp
// 不一次把整个脚本扔进去，而是：
// ① 只加载当前场景用到的函数
// ② 加载后立刻抹掉缓冲区
// ③ 用 setenv 把 luac 的匹配头改掉
```

**效果**：hook 点能拿到的最多是"单函数的明文"，不是整套
**评价**：⭐⭐⭐⭐

**这个游戏如果做了这个，我们就不能一次性 dump 出 6351 行。**

---

#### 级别 5：自定义解释器 / Lua 编译为原生（成本：高）

```
① 不用标准 Lua，自研字节码
② 或者把 Lua 编译成 C，再编译成 .so
```

**效果**：静态分析难度极高（需要逆向自定义 VM）
**评价**：⭐⭐⭐⭐⭐

---

### 3.4 关键：**检测 hook**

即使脚本是明文的，如果**一 hook 就被发现**，攻击者也不敢在赛场上用。

```lua
-- 不要在启动时只查一次
-- 要定时查

function check_loaded()
    -- 校验每个已加载函数的字节码
    -- 如果被替换（hook 通常会改函数）
    -- 返回 false
end

-- 每 30 秒
CS.APP.SetTimer(90001, 30, function()
    if not check_loaded() then
        -- 不要直接退出
        -- 上报服务端 / 静默降级
        report_anomaly()
    end
end)
```

**这个游戏在这一块是 0 分 —— 我们 hook 后用了几小时，从来没有被检测。**

---

### 3.5 补充：**别把业务逻辑放在 Lua 里**

这个游戏的 Lua 有 6351 行，包含：

```
权限位定义
金额校验
排队逻辑
牌局 UI 状态机
```

**建议划分**：

| 层 | 放什么 |
|---|---|
| Lua（可读） | 纯 UI 布局、动画、无敏感逻辑 |
| C# / C++（可混淆） | 业务状态机、按钮响应、场景切换 |
| 服务端（不可见） | 权限、金额、结算、发牌 |

**这个游戏把"权限位怎么判断"和"哪个接口是管理接口"都写在 Lua 里。**
我们拿到 Lua 就等于拿到了接口清单。

---

## 第 4 章：热更新通道加固

### 4.1 这个游戏的设计（有好有坏）

**好的部分**：

```
① 模块包强加密（熵 7.997 bits/byte，等于随机）
   → 我们花了几小时，解不开
   → "无法构造合法加密包" = 无法投毒
② 文件名 = 内容 md5
   → 无法通过"改内容"绕过
```

**坏的部分**：

```
① 缓存目录在 /sdcard/（外部存储，可写）
② 完整性校验用的 md5 存在【外部存储的 DB 里】（可改）
③ 缓存损坏后卡死（无自愈）
④ 没有签名（只有 md5）
```

### 4.2 这次测试的攻击面

| 攻击动作 | 结果 |
|---|---|
| 改模块内容 | ❌ 校验失败 |
| 改模块内容 + 改文件名 + 改 DB 的 md5 | ⚠️ 理论可行，但要能构造合法的加密包 |
| 删缓存 | ✅ 卡死（可用性攻击） |
| 模块互换 | ✅ 客户端崩溃 |
| 路径穿越 `UpdateMod('../x')` | ❌ 返回 -3（做了校验，这点对） |

### 4.3 正确做法

#### 4.3.1 三处一起：

```
① 包体签名（非对称）而不是 md5
   - 磁盘上 md5 可以被改
   - RSA/ECDSA 签名私钥在服务端，客户端只验
   - 除非拿到私钥，否则伪造不了

② 元数据不要存在可写的地方
   - 签名、版本号 存 SharedPreferences（私有）
   - 不要存 SQLite 且库在外部存储

③ 加载前做两件事
   - 校验签名
   - 校验"加载后内存里的内容"与磁盘一致
```

#### 4.3.2 代码骨架

```python
# 服务端：包体签名
def publish_module(name, content):
    enc = encrypt(content, module_key)        # 强加密（这个游戏是对的）
    digest = sha256(enc)
    sig = sign(digest, server_private_key)    # 服务端私钥
    return {
        "name": name,
        "url": f"/mods/{hash_of(enc)}",
        "digest": digest,
        "sig": sig,                            # ★ 签名
        "size": len(enc),
    }

# 客户端：验签 + 加载
def load_module(name):
    meta = fetch_meta(name)                    # 从服务端拿
    blob = download(meta["url"])

    # ① 验签（公钥内置）
    if not verify(sha256(blob), meta["sig"], builtin_pubkey):
        return fallback()                       # 不要卡死

    # ② 解密
    content = decrypt(blob, module_key)

    # ③ 加载前再算一次，防止"磁盘对、内存被改"
    if not verify(sha256(content), meta["sig_inner"]):
        return fallback()

    return load(content)
```

---

## 第 5 章：通讯协议防篡改 / 防伪重放

### 5.1 这个游戏做对的地方（整体抄）

**分层**：

```
游戏层（libil2cpp 内实现）             ← 你的事
  业务帧加密（每会话随机密钥）          ← ★ 核心
游戏 ↔ SDK 层（本地 socket）           ← 你的事
  帧长/序号
SDK 层（libcf-msc.so）                 ← 第三方
  XOR 0x36 → TLS → 节点池
```

**为什么这样分是对的**

> SDK 是通用商品，攻击者能拿到同款研究。
> 但**业务加密放在你自己手里**，SDK 被完全逆向也不影响业务安全。

这个游戏的 SDK（AppVest）已经被我们**完全逆向**（握手帧、C63FBE、日志通道、XOR 掩码全部解开），
但**业务加密一点都没破**。

### 5.2 关键设计

```
① 每会话协商随机密钥（不是固定密钥）
   启动 → 协商 → 拿到本次会话的 K
   密钥不落盘、不复用

② 密钥不硬编码
   这个游戏的握手密钥是硬编码 "fpleY7fB1Ew8tm"
   → 但那只用于 SDK 层，业务层不受影响

③ 即使被逆向，也不影响
   SDK 密钥全暴露 = 只泄露 SDK 层（不重要的）
   业务密钥每会话随机 = 拿不到
```

### 5.3 你还需要额外做两件事（这个游戏没做）

#### 5.3.1 增加"每帧防重放"

```
每个业务帧加：
  seq（序号，连续）
  ts（时间戳，±30s）
  nonce（一次性，服务端缓存已用的）

服务端：
  if seq != expected: 丢弃
  if |now - ts| > 30: 丢弃
  if nonce in used:  丢弃
      used.add(nonce)

否则：攻击者可以录制合法帧 + 重放
```

#### 5.3.2 增加"请求签名"

```
不只用对称加密（K 只保证"看不懂"），还要有签名（保证"改不了"）

plain = seq + cmd + payload
cipher = K.encrypt(plain)          ← 这个游戏只做了这个
sig = K.mac(plain)                 ← 你还要加这个

服务端：
  plain = K.decrypt(cipher)
  if not verify_mac(plain, sig): 丢弃
```

**原因**：有些加密模式（如 CTR）**改密文会改明文**，攻击者可以构造合法密文但语义被改。

---

## 第 5.5 章：SDK 与业务的分层（这个游戏唯一"完整正确"的设计）

### 5.5.1 它怎么做

```
┌─────────────────────────────────────────────────────┐
│ 游戏层（libil2cpp + Lua）                            │
│   业务帧加密：每次会话不同密钥（我们自己实现的）      │
│   ↓ 字节流（本地 socket）                            │
├─────────────────────────────────────────────────────┤
│ SDK 层（libcf-msc.so，第三方加固）                   │
│   XOR 0x36 固定掩码                                  │
│   → TLS                                              │
│   → 节点池（43.x / 115.x / 150.x 轮换）              │
│   ↓                                                  │
│ 服务器                                               │
└─────────────────────────────────────────────────────┘
```

### 5.5.2 为什么这是对的

| 设计 | 攻击者 | 防御效果 |
|---|---|---|
| SDK 只做"流量伪装 + 隧道" | 可以完全逆向 SDK | ⭐ 无所谓 |
| 业务加密在游戏自己手里 | 需要同时破两层 | ⭐⭐⭐⭐⭐ 关键 |
| 两层密钥无关 | 破了 SDK 层 ≠ 破业务层 | ⭐⭐⭐⭐⭐ 关键 |

**实测**：

```
SDK 层：  ✅ 全部逆向（固定密钥 "fpleY7fB1Ew8tm"、XOR 0x36、TLS 隧道）
业务层：  ❌ 完全没破（80 万次组合 0 命中）
```

**如果这个游戏把业务加密也交给 SDK**：

```
攻击者逆向一个 .so（148 小时的工作量 → 2 小时）
就看到全部业务数据
```

### 5.5.3 你该怎么分层

```
【必须自己做】业务加密
  每会话随机密钥
  由你的 C++/C# 代码实现
  不依赖任何第三方

【可以用】第三方的
  加固（梆梆/爱加密/腾讯乐固）
  通信隧道（TLS / 私有协议）
  完整性（签名校验）
  ⚠️ 但都不能替代"业务加密"

【绝对不要】
  把业务加密委托给 SDK
  （SDK 是通用商品，攻击者能拿到同款）
  假设"上了加固就安全"
```

### 5.5.4 具体实现建议

```
① 你的业务加密要满足
   - 每会话新密钥（不是硬编码）
   - 密钥不落盘
   - 密钥不出现在日志 / /proc 读得到的地方
   - 加密 + MAC（不能只用加密）

② 第三方 SDK
   - 只用来"伪装流量 + 隧道"
   - 它的密钥泄露不影响你
   - 但要防它"读你的明文"

③ 检测
   - SDK 层的密钥我们拿到了（因为硬编码）
   - 所以不要在里面放敏感数据
```

---

## 第 6 章：防止脱离 APK 独立实现协议（最重要）

### 6.1 这个游戏的核心经验

> **攻击者已经完全知道你的协议格式、字段顺序、命令字，仍然无法脱离客户端。**

这是我们花 80 万次密钥组合尝试后确认的：

```
录制的帧 → 重放 → 服务端丢弃（跨会话密钥）
逆向 SDK → 拿到固定密钥 → 但只能解 SDK 层
提取业务密钥 → 4 小时动态 hook → 0 命中
构造合法包 → 服务端丢弃（缺会话状态）
```

**为什么？答案在第 5 章：每会话随机密钥 + 状态机。**

### 6.2 你要抄的四个设计

#### 6.2.1 会话密钥协商

```
必备：每次连接都协商，不能复用

推荐：ECDH

客户端                          服务端
  │                              │
  ├─ ClientHello ───────────────▶│
  │  (支持的曲线/算法)            │
  │◀─ ServerHello + 公钥 ────────┤
  │                              │
  ├─ 客户端公钥 ────────────────▶│
  │                              │
  │  双方计算 shared_secret       │
  │  K = HKDF(shared, salt, ctx) │
```

Python 参考：

```python
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

# 客户端
client_priv = ec.generate_private_key(ec.SECP256R1())
client_pub = client_priv.public_key()

# ── 交换 ──

server_pub = load_pubkey(server_pub_bytes)
shared = client_priv.exchange(ec.ECDH(), server_pub)

K = HKDF(
    algorithm=hashes.SHA256(),
    length=32,
    salt=server_salt,
    info=b"ltx-session-v1",
).derive(shared)

# 之后所有业务帧用 K
```

**⚠️ 必须的**：

```
① salt 由服务端随机
② K 不落盘
③ K 不跨会话复用
④ 日志里不能出现 K 的明文
```

---

#### 6.2.2 服务端状态机

这是"防脱机"的第二道墙。**这个游戏的实现是对的**：

```
注册请求必须在：
  ① 已建立连接
  ② 已完成握手（0x10003）
  ③ 会话已认证（登录成功后）
  ④ 序号连续

缺任何一条 → 服务端静默丢弃（连错误码都不给）
```

实测：

```
用游戏的 Lua 接口直接构造 PAK 并 Send
  → 客户端返回成功
  → 服务器完全不理
  → 攻击者拿不到任何反馈
```

**实现骨架**：

```python
class Session:
    def __init__(self):
        self.state = "CONNECTED"   # CONNECTED → HANDSHAKED → AUTHED
        self.K = None
        self.last_seq = 0
        self.auth_uid = None

def handle_frame(conn, frame):
    sess = conn.session
    if sess is None:
        return SILENT_DROP

    # ① 状态机
    cmd = frame.cmd
    if cmd == HANDSHAKE:
        ...
    elif cmd == AUTH:
        if sess.state != "HANDSHAKED":
            return SILENT_DROP
        ...
        sess.state = "AUTHED"
    else:
        # 所有业务命令
        if sess.state != "AUTHED":
            return SILENT_DROP       # ← 关键

    # ② 序号连续
    if frame.seq != sess.last_seq + 1:
        return SILENT_DROP
    sess.last_seq = frame.seq

    # ③ 时间窗
    if abs(time.time() - frame.ts) > 30:
        return SILENT_DROP

    # ④ 解密
    plain = sess.K.decrypt(frame)

    # ⑤ 业务
    return dispatch(sess, frame.cmd, plain)
```

**关键：三个 SILENT_DROP**

```
❌ 不要返回 {"error": "需要先握手"}
✅ 直接不回包
```

原因：告诉攻击者"协议对了，但状态不对"，他会继续调试。
不回包 = 他无法区分"格式错"还是"状态错"。

---

#### 6.2.3 让"协议"依赖"客户端状态"

> 如果协议是纯无状态的，攻击者可以重放或修改任意包。

**这个游戏做了这么几件事**：

```
① 登录时下发 tokn（会话凭证）
   之后的请求都带 tokn

② 部分接口需要"当前状态"（房间/座位）
   服务端对照当前状态表

③ 序号连续
```

**你要做的是**：

```
① 每个业务请求都带 session_token（服务端签发，不落盘）
② 部分请求要求"前置状态"：
   - 例如"出牌"必须"在座 + 当前轮到我"
   - 服务端维护这个状态，缺了就丢弃
③ 序号连续
```

---

#### 6.2.4 密钥不出现在任何日志里

**这个游戏的坑**：

```
SDK 日志把 IP 打码成 150.*.*.65（看起来做了脱敏）
但 /proc/<pid>/net/tcp 完全没打码 → 直接读真实 IP
```

**自检**：

```bash
# 你的 APK 装到测试机
adb shell cat /proc/<pid>/net/tcp   # 能看到真实 IP 吗？
adb logcat | grep -iE "key|token|secret"   # 能看到密钥吗？
# 如果能看到 → 日志层没做干净
```

---

### 6.3 一句话总结第 6 章

```
密钥每次不同  +  服务端状态机  +  失败不回包
=  攻击者必须运行你的真实客户端
=  无法离线批量构造
```

**这三条是这个游戏唯一做对的核心，你直接从第一天就做进去。**

---

## 第 6.5 章：实战案例数据（帮你说服老板 / 评审）

> 下面全部是实测数字，不是估算。可以用来论证"为什么要做加固"。

### 6.5.1 攻击者成本表

| 攻击目标 | 用时 | 难度 | 结果 |
|---|---|---|---|
| 抓包看明文 | 30 分钟 | ⭐ | ❌ 全是密文 |
| 逆向 SDK 握手 | 2 小时 | ⭐ | ✅ 成功（固定密钥硬编码） |
| 逆向控制通道 | 3 小时 | ⭐⭐ | ✅ 成功 |
| 还原游戏协议 | 3 小时 | ⭐⭐ | ✅ 成功 |
| 静态密钥穷举 | 1 小时 | ⭐⭐ | ❌ 0 命中 |
| 动态 hook 抓业务密钥 | 4 小时 | ⭐⭐⭐ | ❌ 抓不到 |
| **dump 全部 Lua 脚本** | **5 分钟** | **⭐** | **✅ 292KB 全明文** |
| **读取他人的牌** | **15 分钟** | **⭐** | **✅ 成功** |
| **无限免费建号** | **2 分钟** | **⭐** | **✅ 成功** |
| **旁路读群财务数据** | **5 分钟** | **⭐** | **✅ 成功** |
| 读本地明文交易密码 | 3 分钟 | ⭐ | ✅ 成功（adb 直读） |
| 提权 / 改他人数据 | 2 小时 | ⭐⭐⭐⭐ | ❌ 服务端全拒 |

**结论**：

```
服务器：很强（19 小时只换来"能跑脚本"）
客户端：0 分（5 分钟拿到全部 Lua，15 分钟拿到牌面）
```

### 6.5.2 对比：如果这个游戏做了加固

| 加固项 | 投入 | 攻击成本变化 |
|---|---|---|
| Lua 字节码 + 魔改签名 | 1 天 | 5 分钟 → 2 小时（要 patch 反编译器） |
| 分段加载 + 加载后擦除 | 2 天 | 2 小时 → 1 天（只能单函数 dump） |
| 加 hook 检测 | 1 天 | 1 天 → 不可用（会被发现） |
| 反调试 | 1 天 | 所有动态分析 → 需先绕过 |
| 完整性自检 | 1 天 | 改客户端 → 会被发现 |
| DB 挪私有 + 加密 | 0.5 天 | adb 直读 → 不可读 |
| **合计** | **6.5 天** | **从"5 分钟"变成"至少一周，且有被发现风险"** |

**这是你可以直接拿去说服评审的 ROI 表。**

### 6.5.3 它为什么"服务器很硬、客户端很软"

从 19 小时逆向的记录看，这个游戏的设计者：

```
✅ 懂加密（业务帧每会话随机密钥，我们从没破）
✅ 懂状态机（服务端前置校验，我们是"能发但没用"）
✅ 懂静默（失败不返回错误）
❌ 不懂客户端（Lua 明文、无检测、DB 外部存储）
❌ 不懂"客户端可以被完全控制"
```

**这很典型：后台工程师做了服务器，客户端交给外包/初级开发。**

**你的项目千万不要重蹈这条路。**


---

## 第 7 章：7 类客户端攻击的纵深防御

### 7.1 攻击类型 → 防御对照表

| 攻击 | 这个游戏 | 你怎么防 |
|---|---|---|
| 反编译 APK | 未加固 | 加固 + 脱壳检测 |
| 提取 Lua 明文 | 明文加载 | 字节码 + 加密 AssetBundle + 分段加载 |
| 内存读写 | 无保护 | 关键数据加密 + 诱饵 + 检测 |
| Hook 发包 | hook 后行为如常 | 函数完整性校验 + 定时自检 |
| 篡改本地 DB | 外部存储 + 明文 | 私有目录 + SQLCipher + HMAC |
| 伪造设备 | 自报字符串 | 设备证书签名 |
| 重放包 | 会话密钥（防了） | 再加 seq/ts/nonce |

### 7.2 内存保护（这个游戏 0 分）

这个游戏的牌值**明文存在内存**里：

```lua
CS.XUAN.drins[i].poke[0..3]    -- 直接读，读到就是牌
```

**加固建议**：

```cpp
// ① 关键数值不存明文
struct Card {
    uint32_t encoded;         // 存的是加密后的
    uint32_t decode();        // 用时解密（内联，无符号）
};

// ② 每次访问都解密（不缓存明文）
uint32_t get_poke(int i) {
    return decrypt(g_state.poke_encrypted[i]);
}

// ③ 加诱饵
struct State {
    uint32_t real_poke[4];
    uint32_t fake_poke[4];     // 攻击者会读这个
    uint32_t magic;            // 用 magic 判断读的是真的还是假的
};

// ④ 检测内存 dump
//    定时校验关键结构体的 checksum
```

⚠️ **注意：这不是 100% 能防住的。** 只要有解密函数，攻击者就能调用它。
**但能大幅提高门槛 —— 从"15 行 Lua"变成"要逆向 .so 找到解密函数"。**

### 7.3 Hook 防护

这个游戏**完全没做**（我们 hook 了几小时没被发现）。

```cpp
// ① 校验函数前 16 字节（常见 hook 点）
bool verify_func_prologue(void *fn, const uint8_t *expected) {
    return memcmp(fn, expected, 16) == 0;
}

// ② 定时校验关键函数
void check_critical_functions() {
    struct { void *fn; const uint8_t *sig; int len; } targets[] = {
        {&send_packet,  expected_send,  16},
        {&recv_packet,  expected_recv,  16},
        {&decrypt,      expected_dec,   16},
    };

    for (auto &t : targets) {
        if (!verify_func_prologue(t.fn, t.sig)) {
            on_anomaly();             // 不要直接 exit
            return;
        }
    }
}

// ③ 定时器
void watchdog() {
    while (true) {
        check_critical_functions();
        sleep(30);
    }
}
```

**注意**：初始化时要记录"原始前 16 字节"（在 hook 之前）。

### 7.4 完整性校验的三个层次

```cpp
// ① 文件级
bool verify_files() {
    // 读 lib/arm64-v8a/*.so 的哈希
    // 与内置或远端哈希表比对
}

// ② 内存级
bool verify_memory() {
    // 读 /proc/self/maps，找 .text
    // 算哈希，与磁盘文件比对
    // 如果被 inline hook，不一致
}

// ③ 签名级
bool verify_signature() {
    // PackageManager.getPackageInfo → signatures
    // 与预期签名比对
}
```

**这个游戏的坑**：

```
它就是靠"签名校验"防住了重打包（我们重签后卡在加载页）
但它没有做文件级和内存级 → 我们直接 frida 注入原版 APK，绕过了
```

### 7.5 存储加密的三个工具

| 工具 | 用途 | 成本 |
|---|---|---|
| Android Keystore | 派生密钥 | 低 |
| SQLCipher | SQLite 加密 | 低 |
| Jetpack Security (SecurityCrypto) | 文件/偏好加密 | 低 |

**这个游戏一个都没用。**

---

## 第 7.5 章：一个真实踩到的坑（线程安全 / 崩溃）

> 这一章来自实测：我们在逆向这个游戏时，反复把客户端搞崩。

### 7.5.1 现象

```
客户端在 3 分钟内崩 5 次
崩溃线程：trd.int（SDK 内部）
崩溃栈：
    #00 index2addr      libxlua.so
    #01 lua_toboolean   libxlua.so
    #02 (null)
```

### 7.5.2 根因

```
libcf-msc.so 的 trd.int 线程
  +  Unity 的 Lua 线程
  +  同一个 lua_State
  =  竞态 → SIGSEGV
```

**这是第三方 SDK 的 bug，不是我们的代码。**

### 7.5.3 对我们的启示

**① 崩溃 = 最大的攻击面**

```
只要能让客户端崩，就能：
  - 打断正常玩家
  - 破坏缓存（导致之后无法加载）
  - 反复崩溃后 SDK 初始化状态变脏（"一登录就崩"）
```

**② 你的 APP 不要犯这个错**

```
所有跨线程的 Lua/C++ 调用必须加锁
    or
所有 Lua 调用收敛到单线程（Main Thread）
    or
不要在 C 层和 Lua 层同时持有同一个状态
```

**③ 崩溃要能恢复**

```
这个游戏：崩了之后卡住，只能清数据
你的 APP：
  - 启动时自恢复（检测缓存不一致就重下）
  - 单点崩溃不能让整个客户端的崩溃
  - 自动重启（很多进程管理 SDK 能做）
```

**④ 反调试检测要"容忍崩溃"**

```
检测到 = 上报 + 降级，不是直接 exit
  因为攻击者可以故意触发检测，看你的反应
  直接 exit 会告诉他"哪里被检测到了"
```

### 7.5.4 检查清单

```
□ 我的 Lua 调用是否所有都在主线程？
□ 如果有原生线程和 Lua 线程共享状态，有没有锁？
□ 崩溃后能否自动恢复（不丢数据）？
□ 反调试检测到后是否"静默降级"而不是"崩溃/退出"？
□ 是否能从"一次崩溃"恢复到"正常运行"？
```

---

## 第 8 章：分层加固的参考架构与代码骨架

### 8.1 架构（这个游戏的"对"的部分 + 你需要的"补"的部分）

```
┌──────────────────────────────────────────────────┐
│ 你的 APK                                          │
│                                                   │
│  ┌─────────────────────────────────────────────┐ │
│  │ 业务逻辑（C++ / C#，可混淆，编译成 .so）      │ │
│  │  ├ 基本校验（防误操作）                       │ │
│  │  └ 反调试 / 完整性自检（定时）                │ │
│  └─────────────────────────────────────────────┘ │
│                                                   │
│  ┌─────────────────────────────────────────────┐ │
│  │ Lua / 脚本层（字节码 + 加密 AssetBundle）     │ │
│  │  ├ 只放 UI 布局、动画、非敏感逻辑             │ │
│  │  ├ 加载后擦除缓冲区                           │ │
│  │  └ hook 检测（关键函数签名校验）              │ │
│  └─────────────────────────────────────────────┘ │
│                                                   │
│  ┌─────────────────────────────────────────────┐ │
│  │ 通讯层（自研，不依赖第三方 SDK 的业务加密）   │ │
│  │  ├ 会话密钥协商（ECDH，每次会话）            │ │
│  │  ├ 业务帧加密 + MAC（防篡改）                 │ │
│  │  ├ 序号 + 时间戳 + nonce（防重放）            │ │
│  │  └ 状态机校验（前置状态，防脱机）             │ │
│  └─────────────────────────────────────────────┘ │
│                                                   │
│  ┌─────────────────────────────────────────────┐ │
│  │ 存储（私有目录 + SQLCipher + Keystore）       │ │
│  └─────────────────────────────────────────────┘ │
└──────────────────────────────────────────────────┘
```

### 8.2 会话密钥协商（完整代码）

```python
# ============ 公共 ============
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
import os, time, struct

# ============ 服务端 ============
class ServerSession:
    def __init__(self):
        self.priv = ec.generate_private_key(ec.SECP256R1())
        self.pub_bytes = self.priv.public_key().public_bytes(
            encoding=serialization.Encoding.X962,
            format=serialization.PublicFormat.UncompressedPoint
        )
        self.salt = os.urandom(16)
        self.K = None
        self.state = "WAIT_CLIENT"
        self.last_seq = 0

    def on_hello(self):
        return {"server_pub": self.pub_bytes.hex(), "salt": self.salt.hex()}

    def on_client_pub(self, client_pub_bytes):
        client_pub = ec.EllipticCurvePublicKey.from_encoded_point(
            ec.SECP256R1(), bytes.fromhex(client_pub_bytes)
        )
        shared = self.priv.exchange(ec.ECDH(), client_pub)
        self.K = HKDF(
            algorithm=hashes.SHA256(),
            length=32,
            salt=self.salt,
            info=b"ltx-session-v1",
        ).derive(shared)
        self.state = "KEY_READY"

    def on_biz(self, frame: bytes) -> bytes:
        # ① 状态机
        if self.state != "KEY_READY":
            return None  # 静默丢弃

        # ② MAC 校验（防篡改）
        body, mac = frame[:-16], frame[-16:]
        expected = HKDF(hashes.SHA256(), 16, None, b"mac").derive(self.K)
        h = hmac.new(expected, body, hashlib.sha256).digest()[:16]
        if not hmac.compare_digest(mac, h):
            return None

        # ③ 解密
        nonce = body[:12]
        plain = AESGCM(self.K).decrypt(nonce, body[12:], None)

        # ④ 防重放
        seq, ts, cmd = struct.unpack("<IIH", plain[:10])
        if seq != self.last_seq + 1:
            return None
        if abs(time.time() - ts) > 30:
            return None
        self.last_seq = seq

        # ⑤ 业务
        return dispatch(cmd, plain[10:])

# ============ 客户端 ============
class ClientSession:
    def __init__(self):
        self.priv = ec.generate_private_key(ec.SECP256R1())
        self.K = None
        self.seq = 0

    def on_hello(self, hello):
        server_pub = ec.EllipticCurvePublicKey.from_encoded_point(
            ec.SECP256R1(), bytes.fromhex(hello["server_pub"])
        )
        shared = self.priv.exchange(ec.ECDH(), server_pub)
        self.K = HKDF(
            algorithm=hashes.SHA256(),
            length=32,
            salt=bytes.fromhex(hello["salt"]),
            info=b"ltx-session-v1",
        ).derive(shared)
        return self.priv.public_key().public_bytes(
            encoding=serialization.Encoding.X962,
            format=serialization.PublicFormat.UncompressedPoint
        ).hex()

    def send(self, cmd: int, payload: bytes) -> bytes:
        self.seq += 1
        ts = int(time.time())
        plain = struct.pack("<IIH", self.seq, ts, cmd) + payload

        nonce = self.seq.to_bytes(12, "big")
        body = nonce + AESGCM(self.K).encrypt(nonce, plain, None)

        mac_key = HKDF(hashes.SHA256(), 16, None, b"mac").derive(self.K)
        mac = hmac.new(mac_key, body, hashlib.sha256).digest()[:16]
        return body + mac
```

**关键点**：

```
① 每会话新密钥
② MAC 防篡改
③ seq + ts 防重放
④ 失败静默（不返回错误码）
```

### 8.3 服务端状态机（直接抄）

```python
SILENT_DROP = None

def handle(conn, raw_frame):
    sess = conn.session

    # ① 会话
    if sess is None:
        return SILENT_DROP

    # ② 解密
    frame = sess.decrypt(raw_frame)
    if frame is None:
        return SILENT_DROP

    # ③ 状态机
    if frame.cmd == CMD_HELLO:
        if sess.state != "CONNECTED":
            return SILENT_DROP
        conn.send(sess.on_hello())
        sess.state = "HELLO_SENT"
        return

    if frame.cmd == CMD_KEY_EXCHANGE:
        if sess.state != "HELLO_SENT":
            return SILENT_DROP
        sess.on_client_pub(frame.pub)
        sess.state = "KEY_READY"
        return

    if frame.cmd == CMD_LOGIN:
        if sess.state != "KEY_READY":
            return SILENT_DROP
        user = do_login(frame)
        if user is None:
            return SILENT_DROP
        sess.state = "AUTHED"
        sess.uid = user.id
        return respond_login(user)

    # 所有业务命令
    if sess.state != "AUTHED":
        return SILENT_DROP           # ← 关键

    # ④ 业务分发
    return dispatch(sess.uid, frame)

# ━━━━━━━━ 每一个业务 handler 都做关系校验 ━━━━━━━━

def handle_read_by_id(sess, resource_id):
    res = db.get(resource_id)
    if res is None:
        return SILENT_DROP

    # ★ 关系校验
    if not can_access(sess.uid, resource_id):
        return SILENT_DROP

    # ★ 字段分级
    return build_response(res, viewer=sess.uid)

def can_access(uid, resource_id):
    # 不同资源不同规则
    if resource_type(resource_id) == "club":
        return db.is_member(uid, resource_id)
    if resource_type(resource_id) == "user":
        return True                  # 公开信息
    return False
```

### 8.4 客户端反调试骨架（JNI 层）

```cpp
// security.cpp

static bool g_anomaly = false;

extern "C" JNIEXPORT jboolean JNICALL
Java_com_your_pkg_Security_check(JNIEnv *env, jobject) {
    if (is_being_traced())  { g_anomaly = true; }
    if (detect_frida())     { g_anomaly = true; }
    if (!verify_files())    { g_anomaly = true; }
    if (!verify_memory())   { g_anomaly = true; }
    return g_anomaly ? JNI_FALSE : JNI_TRUE;
}

// 定时上报（不要立刻退出）
static void watchdog() {
    while (true) {
        if (is_being_traced() || detect_frida()) {
            report_anomaly();
            // 静默降级，不要 return false 让客户端崩溃
            // 让攻击者以为成功了
        }
        sleep(30);
    }
}

__attribute__((constructor))
void start_watchdog() {
    std::thread(watchdog).detach();
}
```

---

## 第 9 章：自测清单（用攻击者视角验一遍）

### 9.1 直接可测的 12 项

```bash
# ① APK 重签后会怎样？
apksigner sign ...
# 期望：启动失败或功能受限
# 这个游戏：✅ 会卡在加载页（做对了）

# ② 能 hook 吗？
frida -U -p <pid>
# 期望：检测到异常（但不退出）
# 这个游戏：❌ 完全检测不到

# ③ Lua 能 dump 吗？
grep -r luaL_loadbufferx
# 期望：拿不到完整脚本
# 这个游戏：❌ 一次性全拿

# ④ 外部存储里有敏感数据吗？
adb shell find /sdcard/Android/data/<pkg>/ -name "*.db"
# 期望：无
# 这个游戏：❌ 有，且明文交易密码

# ⑤ 能脱机发包吗？
# 期望：需要真实客户端
# 这个游戏：✅ 做不到（做对了）

# ⑥ 数据库能读吗？
adb shell cat ...
# 期望：私有目录 + 加密

# ⑦ 日志里有密钥吗？
adb logcat | grep -iE "key|token"
# 期望：无

# ⑧ 能重放包吗？
# 期望：被 seq 拦截

# ⑨ 能改包吗？
# 期望：MAC 失败

# ⑩ 能伪造设备吗？
# 期望：证书不匹配

# ⑪ 设备指纹是硬件还是自报？
# 期望：服务端签发证书

# ⑫ 断网时会怎样？
# 期望：优雅降级，不卡死
# 这个游戏：❌ 会永久卡"请稍候"
```

### 9.2 评分表

| 检查项 | 这个游戏 | 你的目标 |
|---|---|---|
| 重签后无法运行 | ✅ 9/10 | 10/10 |
| Hook 检测 | ❌ 0/10 | 7/10 |
| 反调试 | ❌ 0/10 | 7/10 |
| Lua 保护 | ❌ 0/10 | 8/10 |
| 外部存储无敏感数据 | ❌ 0/10 | 10/10 |
| 脱机不可行 | ✅ 9/10 | 10/10 |
| 重放拦截 | ❌ 0/10 | 9/10 |
| 篡改拦截（MAC） | ❌ 5/10 | 9/10 |
| 设备证书 | ❌ 2/10 | 9/10 |
| 断网/失败降级 | ❌ 0/10 | 8/10 |
| 完整性校验 | ❌ 2/10 | 8/10 |
| 日志脱敏 | ❌ 3/10 | 9/10 |
| **合计** | **30/120** | **≥100/120** |

---

## 第 10 章：附录

### 10.1 这个游戏"做对了的"（直接抄）

| 做法 | 效果 |
|---|---|
| **每会话协商随机密钥** | 80 万次穷举 0 命中，无法离线构造 |
| **状态机前置校验** | 缺少会话状态，服务端静默丢弃 |
| **失败静默（不回错误码）** | 攻击者无法用"true/false"做盲注 |
| **重复失败整体沉默（不封号）** | 把 fuzz 成本拉到不可接受，且不误伤 |
| **业务加密与 SDK 加密分离** | 第三方 SDK 被完全逆向也不影响业务 |
| **固定 md5 文件名** | 改内容必然校验失败 |
| **强加密模块包（熵 7.997）** | 无法构造合法加密包 |

### 10.2 这个游戏"做错了的"（必须反着来）

| 做法 | 后果 |
|---|---|
| Lua 明文加载 | 5 行代码拿到全部脚本 6351 行 |
| 明文注释 | 攻击者直接看到业务语义 |
| 客户端零校验 | 所有通信都可以伪造（只是服务端拒了） |
| 调试/管理接口在客户端 | 等于把后门入口写在代码里 |
| DB 在外部存储 | adb 就能读，含明文交易密码 |
| 设备串自报明文 | 设备串 = 第二把密码，且更弱 |
| 无 hook 检测 | 攻击者可以连续挂 5 小时不被发现 |
| 无 frida 检测 | attach 就进去 |
| 无完整性自检 | 改了不被发现（SDK 只是签名，不校验自身） |
| 缓存失败卡死 | 删个文件就能 DoS 客户端 |
| 账号名归一化不一致 | 可造"克隆账号" |
| 只有第三方 SDK | SDK 被完全逆向（握手/控制/日志三层全破） |

### 10.3 一句话总结

> **这个游戏的服务器值得抄，客户端完全不值得学。**
>
> **唯一的"世界级"做法是：每会话协商随机密钥 + 服务端状态机 + 失败即沉默。**
> **这三条加起来，就等于"攻击者必须运行你的真实客户端"。**
>
> **其他全都是教科书式的反面案例。**

### 10.4 实施优先级（如果你的项目只有 1 周）

| 天 | 做 |
|---|---|
| D1 | 删 `requestLegacyExternalStorage`；DB 挪私有目录；敏感字段加密（H3） |
| D2 | 所有 `xxx_by_id` 接口加关系校验（H1）；登录不用自动建号（H2） |
| D3 | 会话密钥 ECDH + MAC + seq（M4） |
| D4 | 服务端状态机三连（6.2.2）；失败一律静默 |
| D5 | Lua → 字节码 + 加密 AssetBundle + 分段加载（3.3） |
| D6 | 反调试 + frida 检测 + 关键函数签名校验（2.3.2 / 7.3） |
| D7 | 按第 9 章自测，补漏 |

---

*本手册基于 `com.xgm.ltx` v1104 的完整渗透测试记录整理。所有"做对了"的结论都有实测支撑（攻击失败），所有"做错了"的结论都有实测证据（截图/样本/代码）。*

*相关原始报告（23 份）在 `/Users/yy/Documents/workEx/兰亭序/外挂开发/`，本手册为提炼版。*
