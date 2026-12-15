# 发布构建流程：JS 明文清理与调试端口关闭

更新：2026-12-15
背景：2026-12-15 的 release APK 未做清理，包内含明文协议表、网关公钥与完整 JS Noise 实现。

---

## 一、当前问题（已修）

| 问题 | 状态 |
|---|---|
| APK 的 JS 包含明文协议表 | ✅ 已加入构建前置清理 |
| APK 的 JS 包含网关公钥 | ✅ 同上 |
| APK 的 JS 包含完整 Noise 实现 | ✅ 同上 |
| `jsb_enable_debugger("0.0.0.0", 9527)` 在 release 包内启用 | ✅ 已注释 |

### 泄露有多严重

- `.jsc` 用 XXTEA 加密，但**密钥硬编码在 `AppDelegate.cpp`**（`jsb_set_xxtea_key`），
  编进 `libcocos2djs.so`，可提取后解密。
- Cocos 还会在 `build/jsb-link/js backups (useful for debugging)/` 留下**加密前明文副本**。
- 因此「加密」对协议表与公钥不构成实际保护。

### 调试端口更严重

`jsb_enable_debugger("0.0.0.0", 9527, false)` 会让同网段任何人连上 9527 接管 JS 运行时。
源码注释已写明「发布前删除」，但 release 包未删。

---

## 二、现在的构建流程

### 构建前

双击 `8-1发布构建前置.command`，或：

```bash
python3 tools/prepare_native_release.py --write
```

它会做三件事并**拦截构建**：

1. 调用 `strip_web_gateway.py` 清理 JS
   - 移除 `GameDef.ts` 的 `GATEWAY_*`（含公钥）
   - 移除 `GatewayBootstrap.ts` 的 JS Noise
   - `kbengine.js` 静态表块 → `null`
   - 删除 `GatewaySocket/NoiseNK/X25519.ts`
2. 注释 `AppDelegate.cpp` 的 `jsb_enable_debugger`
3. 扫描校验，任一残留即返回非 0

通过时输出：

```
=== 3. 发布拦截检查 ===
通过：无明文协议表、无网关公钥、无 JS Noise 实现、调试端口已关
```

### 构建

Creator 构建 APK / Xcode 构建 IPA。

### 构建后

双击 `8-2构建后恢复.command`，或：

```bash
python3 tools/prepare_native_release.py --restore
```

恢复开发态（调试端口保持注释，需要时手工取消）。

---

## 三、拦截能力已验证

| 场景 | 结果 |
|---|---|
| 正常开发态 → `--write` | 清理 6 项，校验通过，退出码 0 |
| 故意在 GameDef 写回公钥 → 校验 | **发现 1 处问题，退出码 1** |
| `--restore` 后与备份 diff | 一致 |

---

## 四、构建后自检（可选但建议）

```bash
B="build/jsb-link/js backups (useful for debugging)/main.index.js"
echo "协议表明文: $(grep -c '__STATIC_PROTOCOL_RAW = {' "$B")"
echo "网关公钥:   $(grep -c '1e3d01387613e41e' "$B")"
echo "Noise 实现: $(grep -c 'GatewayNoiseNK' "$B")"
```

三个都应为 0。若非 0，说明构建用了未清理的源码。

另外检查 APK 内配置：

```bash
unzip -p app/release/qing-release.apk AndroidManifest.xml | strings | grep -i debuggable
```

应为空（无 debuggable="true"）。

---

## 五、已知残留风险（未在本轮处理）

| 项 | 说明 |
|---|---|
| XXTEA 密钥硬编码 | 用户决定本轮不换；密钥已知即可解密 .jsc |
| `js backups` 目录 | 构建机本地留存明文，**不要打包或上传该目录** |
| `allowBackup="true"` | AndroidManifest 允许 adb backup，可导出应用数据 |
| 静态表在运行时内存 | JS 解析时必然存在，Frida 可 dump |

---

## 六、文件清单

| 文件 | 作用 |
|---|---|
| `tools/prepare_native_release.py` | 构建前置：清理 + 关调试 + 拦截校验 |
| `8-1发布构建前置.command` | 双击执行前置 |
| `8-2构建后恢复.command` | 双击执行恢复 |
| `tools/strip_web_gateway.py` | 实际问题清理器（被 prepare 调用） |
