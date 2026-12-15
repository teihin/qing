# 构建产物脱敏（生成即脱敏）

更新：2026-12-15
原则：**只改构建产物，不动开发源码，因此不需要恢复步骤。**

---

## 一、顺序修正

### 之前（错的）

```text
[1/2] 扫描脱敏   ← 此时新版本还没生成，扫的是上一个版本（8.0.20）
[2/2] 生成热更新包 ← 新生成的内容是未脱敏的
```

问题：扫错对象 + 新产物仍然脏。

### 现在（对的）

```text
[1/2] 生成热更新包（复制时同步脱敏）
[2/2] 复检 + 关闭远程调试端口
```

**生成即脱敏**，一次性覆盖三个位置：

| 位置 | 谁用 | 处理时机 |
|---|---|---|
| `hot-update-output/<新版本>/**/*.jsc` | 热更新下发 | 复制时脱敏 |
| `hot-update-output/ver_X.zip` | 热更新下发 | ZIP 由已脱敏目录打包 |
| `build/jsb-link/assets`、`build/jsb-link/src` | Gradle 打 APK、Xcode 打 IPA | 生成结束后就地脱敏 |

第三条与**图片批量加密**（`encrypt_native_build_pngs`）同一思路：
Gradle / Xcode 从 `build/jsb-link` 复制资源进包，所以直接处理源目录。

---

## 二、代码实现

### 复制时脱敏（热更新包）

`copy_runtime_files` 里对 `.jsc` 先脱敏再写入：

```python
if path.suffix.lower() == ".jsc":
    raw = path.read_bytes()
    out, hits = jsc_tool.sanitize_bytes(raw)
    if out is not None and sum(hits.values()) > 0:
        target.write_bytes(out)          # 已脱敏
    else:
        shutil.copy2(path, target)       # 无需处理，原样复制
```

### Native 打包目录脱敏

新增 `sanitize_native_jsc(build_dir)`，在 ZIP 打包之后无条件执行：

```python
# Native 打包读取的 jsc 脱敏（无条件执行）
native_jsc_stats = sanitize_native_jsc(build_dir)
```

处理 `build/jsb-link/assets` 与 `build/jsb-link/src` 下全部 `.jsc`。

---

## 三、进度显示

### 复制阶段

```
复制运行时文件，共 N 个...
  [20/N  12.34%] assets/main/index.jsc
复制完成，共 N 个文件。
```

### Native 脱敏阶段

```
开始脱敏 Native 待打包 jsc，共 6 个...
  已脱敏 assets/main/index.jsc  变量1 内联0 公钥1 开关0  579612 -> 579548 字节
  [6/6  100.00%] src/settings.jsc
Native jsc 脱敏完成：扫描 6 个，改动 1 个，耗时 0.9s
```

每行带累计耗时，终端里单行原地刷新。

---

## 四、脱敏内容

Cocos 的 `.jsc = xxtea(gzip(js))`，密钥 `86e2bb60-f89e-4d`，
格式按引擎 `xxtea.cpp`（末尾 4 字节存原始长度）。

| 目标 | 替换 |
|---|---|
| `__STATIC_PROTOCOL_RAW = '<11KB JSON>'` | `null` |
| `JSON.parse('{"protocolMD5"...}')`（压缩器内联） | `null` |
| `GATEWAY_SERVER_PUBKEY = "<64 hex>"` | `""` |
| `GATEWAY_ENABLED = !0` | `!1` |
| `jsb_enable_debugger("0.0.0.0", 9527)` | 注释掉 |
| `android:allowBackup="true"` | `false`（防 adb backup / 云备份导出数据） |

内联形式必须单独处理：webpack 会把 `var RAW="..."; JSON.parse(RAW)`
优化成 `JSON.parse('...')`，只替换变量名会漏。

---

## 五、实测

### 注入脏数据后验证

```
注入：公钥 1 处、协议表 1 处
运行 sanitize_native_jsc(build/jsb-link)
  → 扫描 6 个，改动 1 个，耗时 0.9s
复查：公钥 0、协议表 0
```

### 全流程复检

```
扫描 18 个 jsc，命中 0 个，耗时 1.5s
=== 远程调试端口 ===
  OK   已关闭或无调用
=== 校验 ===
  通过：无协议表明文、无网关公钥、调试端口已关
总耗时 3.1s
```

---

## 六、操作

双击 **1生成热更新包.command**：

```text
[1/2] 生成热更新包（同步脱敏）
        ↓ 复制时脱敏 → 热更新包目录 + ZIP
        ↓ sanitize_native_jsc → build/jsb-link/assets + src
[2/2] 复检与调试端口
        ↓ 全局复检 + 注释 jsb_enable_debugger
  完成：产物已脱敏，可以打包 APK / IPA
```

命令行等价：

```bash
python3 tools/generate_hot_update.py          # 含脱敏
python3 tools/sanitize_build_output.py --write # 复检 + 关端口
```

只打包 APK、不生成热更新时，单独双击 **8构建产物脱敏.command**。

---

## 七、注意事项

1. **脱敏后必须重新打包 APK/IPA**：`build/jsb-link` 已变。
2. **`js backups` 目录别外传**：Cocos 保留的加密前明文副本。
3. **源码仍是明文**：`assets/` 永远含协议表与公钥（开发需要）。
4. **运行时仍可 dump**：脱敏解决「发布包静态可见」，不是「运行时不可提取」。

---

## 八、文件清单

| 文件 | 作用 |
|---|---|
| `tools/strip_build_output.py` | jsc 编解码 + 脱敏 + 进度（提供 `sanitize_bytes`/`sanitize_file`） |
| `tools/sanitize_build_output.py` | 复检入口 + 关调试端口 |
| `tools/generate_hot_update.py` | 已集成：复制时脱敏 + `sanitize_native_jsc` |
| `tools/cocos_jsc.py` | 独立 jsc 编解码工具 |
| `1生成热更新包.command` | **主入口** |
| `8构建产物脱敏.command` | 只打包 APK 时单独用 |

---

## 九、allowBackup

已改为 `false`，三处同步：

- `build/.../app/AndroidManifest.xml`（APK 用）
- `build-templates/.../app/AndroidManifest.xml`（Creator 重建时用）
- `build/.../instantapp/AndroidManifest.xml`

`sanitize_build_output.py` 会检测并在被改回时自动修复为 `false`（已反向测试）。

### 影响

| 项 | 影响 |
|---|---|
| 游戏运行 | 无 |
| 登录 / 进房 / 出牌 | 无 |
| 本地数据读写 | 无 |
| 换机自动恢复 | 不再恢复账号密码与热更新缓存，需重新输入/下载 |
| adb backup 导出 | 被阻止（安全收益） |
| 设备指纹 | 换机后视为新设备（风控信号变化） |

国内机型多数无 Google 服务，Auto Backup 本就不生效，因此改 `false` 对玩家几乎无感。

## 十、遗留

| 项 | 说明 |
|---|---|
| XXTEA 密钥 | 仍在 `AppDelegate.cpp` 与 `.so` 中，可提取；本轮不换 |
| 密码明文存 localStorage | `panelLogin.ts` 里 `setItem("pass", 明文)`，建议后续用 Keystore 加密 |
| `usesCleartextTraffic="true"` | 热更新/语音走 HTTP 需要，但存在中间人风险 |
| 真机验证 | 脱敏后的 APK 需真机跑登录、进房、出牌 |
