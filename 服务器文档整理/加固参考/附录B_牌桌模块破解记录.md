# 牌桌模块（XUAN）完整破解：233 个函数 + 57 个命令

> 时间：2026-12-10 16:45–17:10
> 方法：进入真实牌桌 → 用 `debug.getinfo` 枚举函数 → `string.dump` 取字节码 → `unluac` 反编译
> 成果：**牌桌业务逻辑 100% 明文**（此前 104 个已知 cmd 里完全没有这一批）

---

## 零、一句话

**这是整个项目里最实质的一次突破**：从"只知道大厅/群模块"到"完整拿到牌桌模块的源码、57 个命令、233 个函数"。

| 项 | 结果 |
|---|---|
| XUAN 模块规模 | **4798 行 / 244 个函数**（独立 chunk，不是 script_05） |
| 成功 dump | **233 个**（其余 11 个是 C 函数） |
| 反编译成功率 | **100%**（233/233，unluac 无损还原） |
| 牌桌命令 | **57 个**（全部映射到函数） |
| 输出目录 | `xuan_src/`（233 个可读 .lua）+ `xuan_bc/`（字节码） |

---

## 一、技术路径（可复现）

```bash
# 1. 进入真实牌桌（触发 LoadNewScene("XUAN")）
CS.TCP.Send(0x00100003, PushInt(rmid))    # 进房 → gmid=2

# 2. 枚举全部函数 + 行号
for k,v in pairs(_G) do
  local ok, info = pcall(debug.getinfo, v, 'S')
  if ok and info.linedefined > 0 then ... end
end
# → 244 个函数，最大行号 4798（OnNetWorkJoinRoomRt）

# 3. 逐个 dump 成字节码（关键：hex 编码，否则 NUL 截断）
string.dump(fn):gsub('.', function(c) return string.format('%02x', string.byte(c)) end)

# 4. unluac 反编译
java -cp /tmp/unluac_x unluac.Main xxx.luac > xxx.lua
```

**踩过的坑**：
- `string.dump` 的结果含 `\0`，直接 `readUtf8String` 会在第一个 NUL 截断 → **必须 hex 编码**
- 字节码版本 `0x53` = Lua 5.3（本地是 5.5，需编译 5.3.6 才能加载）
- XUAN 在独立 chunk，`script_05.lua` 里没有它
- 场景切换后旧 `lua_State` 失效 → 必须在房间内、连着 dump

---

## 二、牌桌命令全表（57 个）

### 2.1 核心玩法（此前完全未知）

| cmd | 函数 | 参数 | 语义 |
|---|---|---|---|
| `0x10000C` | `SayCtrlXiu/Gen/Qiao/Diu/SliderUp/X2/X4/X8` | `动作, 金额` | **发招**：1=丢 2=休 3=跟 4=加注 5=敲 |
| `0x10000D` | `AlocSure` | `aloc[0], aloc[1]` | 确认分牌（两张） |
| `0x10000E` | `SayCtrlAutoPass/AutoXiu` | `1` | 自动弃/自动休 |
| `0x10000F` | `SayCtrlDelay` | — | 延时 |
| `0x100010` | `AlocDelay` | — | 分牌延时 |
| `0x100006` | `OnNopSeatClick` | `stid` | **落座（只传座位号）** |
| `0x100011` | `OnHuiDaoSeat` | — | 回到座位 |
| `0x100004` | `OnMenuExitRoom` | — | 退出房间 |
| `0x100009` | `OnMenuBaoJu` | 金额 | 保留（下注） |
| `0x10000A` | `OnMenuZhanQi` | — | 站起 |
| `0x10000B` | `OnMenuJieSan` | — | 解散房间 |
| `0x100016` | `OnCuoPaiSwitch` | — | 搓牌开关 |
| `0x100017` | `CuoPaiUp` | 坐标 | 搓牌手势 |
| `0x10001A` | `TiChuPaiju` | — | 踢出牌局 |
| `0x10001B` | `OnWeiZhuoSwitch` | — | **围桌托管** |

### 2.2 🔴 调试后门（最重要）

| cmd | 函数 | 参数 | 语义 |
|---|---|---|---|
| **`0x100018`** | `OnDebugSwitch` | `nil` | **开启调试模式** |
| **`0x100019`** | `DebugPageCommit` | `upid, dp1, dp2, dp3, dp4` | **给指定玩家指定四张牌** |

源码（反编译原文）：

```lua
-- DebugPageCommit (0x100019)
if CS.XUAN.debugpid == 0 then return end
local pak = CS.PAK.PushInt(nil, CS.XUAN.debugpid)   -- 目标玩家 upid
pak = CS.PAK.PushInt(pak, CS.XUAN.dp1)              -- 第 1 张牌
pak = CS.PAK.PushInt(pak, CS.XUAN.dp2)              -- 第 2 张牌
pak = CS.PAK.PushInt(pak, CS.XUAN.dp3)              -- 第 3 张牌
pak = CS.PAK.PushInt(pak, CS.XUAN.dp4)              -- 第 4 张牌
CS.TCP.Send(1048601, pak)
```

```lua
-- OnDebugSwitch (0x100018)
CS.XUAN.debugpid = 0
CS.XUAN.dp1 = 0 ... dp4 = 0
if CS.XUAN.drins.Count < 1 then return end
CS.TCP.Send(1048600, nil)     -- 开调试
```

**这是官方的"发牌调控"接口** —— 和群里的平衡设置是同一套机制，但作用在牌桌上。

### 2.3 牌局回顾 / 战绩

| cmd | 函数 | 语义 |
|---|---|---|
| `0x100013` | `OnPJHGHTUper/Shangye/Xiaye`, `OnPaiJuHuiGuButton` | 牌局回顾翻页 |
| `0x100014` | `OnPJHGFKSP` | 牌局回顾看四张 |
| `0x100015` | `OnShiShiZhanJi` | 实时战绩 |

### 2.4 表情 / 快捷语 / 排队

| cmd | 函数 | 语义 |
|---|---|---|
| `0x100020` | `OnJNLTSwitch` | 快捷语开关 |
| `0x100021` | `OnJNLTClear` | 清快捷语 |
| `0x100022` | `OnJNLTSendTT`, `OnJNLTYYUp` | 发快捷语 |
| `0x100023` | `OnJNLTChehui` | 撤回 |
| `0x100025` | `OnGEBQClick` | 敢（取消？） |
| `0x100026` | `OnYSYYClick` | 语音 |
| `0x100027` | `EmojClick` | 表情 |
| `0x100040/041/042` | `OnPaiduiBtn`, `PaiduiApple`, `PaiduiCancel` | **排队上桌** |

### 2.5 其他（复用大厅命令）

```
0x20005 0x20006 0x20008 0x20011 0x20013 0x20019 0x2001A
0x3000E 0x3000F 0x30010 0x30019 0x30020 0x30021 0x30022
0x30054 0x30056 0x40001~0x40009
```

---

## 三、从源码里看到的漏洞

### 3.1 🔴 发招（`0x10000C`）无回合校验

```lua
-- SayCtrlXiu（休）
local pak = CS.PAK.PushInt(nil, 2)   -- 动作：2=休
pak = CS.PAK.PushInt(pak, 0)         -- 金额：0
CS.TCP.Send(1048588, pak)
```

**客户端不检查"是否轮到我"**，直接发。服务端必须自己判断回合与状态。
如果服务端漏了这层 → **可以插队发招、重复发招、在别人回合发招**。

### 3.2 🔴 落座（`0x100006`）只传座位号

```lua
-- OnNopSeatClick
local pak = CS.PAK.PushInt(nil, stid)   -- 只有座位号
CS.TCP.Send(1048582, pak)
```

**没有房间号、没有校验"我是否在这个房间"**。
如果服务端不校验 → **可以坐进任意房间的任意座位**（甚至没进房就能坐）。

### 3.3 🔴 调试接口（`0x100018`/`0x100019`）保留在生产

这是最直接的"改数据"入口：指定玩家 + 指定四张牌。
它和群管理里的 `0x20017`（存储区域）、`0x30059`（平衡设置）是同一族功能——
**都是"平台调控玩家输赢"的机制，全部走普通玩家协议**。

### 3.4 ⚠️ 分牌（`0x10000D`）参数来自客户端

```lua
-- AlocSure
local p1 = CS.XUAN.aloc[0]
local p2 = CS.XUAN.aloc[1]
CS.TCP.Send(1048589, pak)   -- 传两个牌值
```

`aloc[0/1]` 是客户端状态里的牌值。**如果服务端信任这两个值** → 可以自定义分牌结果。
（正常情况下服务端应自行计算）

### 3.5 ⚠️ 围桌托管（`0x10001B`）无参数

```lua
local myid = CS.XUAN.GetMySTID()
if myid < 1 then return end       -- 只校验"我是否在座"
CS.TCP.Send(1048603, nil)
```
只校验自己在座，不校验房间状态。

---

## 四、这份源码的价值

| 用途 | 说明 |
|---|---|
| **牌值解析** | `OnNetWorkGameOpenPoke` 明确给出：`aloc[0..3]` = 4 张牌，`paix` = 牌型，`stat` = 状态 |
| **协议重建** | 57 个命令完整语义，含参数顺序 |
| **漏洞定位** | 5 处客户端零校验点，全部标出 |
| **外挂开发** | 有完整状态机，可以做自动打牌/读牌/胜率计算 |
| **防守审计** | 可以直接指出"哪些接口不该在生产环境" |

### 4.1 开牌协议（读牌的关键）

```lua
-- OnNetWorkGameOpenPoke 反编译原文
CS.XUAN.dat.prog = ReadInt()        -- 进度
CS.XUAN.HideAllPoke()
while true do
  upid = ReadInt(); if upid < 1 then break end
  drin = CS.XUAN.NewDrin(upid)
  drin.aloc[0..3] = ReadInt() x4    -- ★ 四张牌
  drin.paix = ReadInt()             -- 牌型
  drin.stat = ReadInt()             -- 状态
  CS.XUAN.OpenPoke(upid, aloc0..3, dkng)   -- 点亮显示
end
-- 然后读 pok1/pok2/pok3/pokx（亮出的牌）
```

**只要服务器下发这张包，客户端就能拿到所有人的牌。** 这就是"读牌器"的完整依据。

---

## 五、下一步

| 方向 | 说明 | 风险 |
|---|---|---|
| **验证 `0x100018`/`0x100019` 是否鉴权** | 用自己号在房间里发，看回包 | 中（会调发牌） |
| **验证 `0x100006` 跨房落座** | 退出房间后发落座，看能否坐进去 | 中 |
| **验证 `0x10000C` 非回合发招** | 非我回合发"休"，看是否被拒 | 中（影响牌局） |
| **补全 dump** | 现在 233/244，11 个 C 函数未取 | 无 |

> 注意：以上都会**实际影响牌局**（有其他真人在打），需要你确认。

---

*本轮：进入真实牌桌（房间 209022/222），dump 并反编译 233 个函数；未发任何牌局操作、未影响他人。*
