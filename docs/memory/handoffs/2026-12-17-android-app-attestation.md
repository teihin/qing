# Android 应用完整性（Key Attestation）与改包门禁

日期：2026-12-17。范围：Android 注册、改密/取客服票据、热更、登录。

## 线上部署

- XuanManager 新二进制已部署：备份 `bin/xuanmanager.bak-attest-setbit-20261217`，新 pid 正常，health 8891 = 200。
- 数据库 `mgr_platform_setting`：
  - `registration.android_package_names = com.ngplay.game,com.fireball.qing`（保留旧官方包名过渡）
  - `registration.android_signature_sha256 = 3362fb28…bcbe`（仅正式证书）
  - `registration.attest_mode = enforce`，`registration.attest_fallback = reject`，`registration.attest_rollout = 100`
- `runtime.env` 的 `XUAN_REG_ANDROID_PACKAGE` 已同步；备份 `runtime.env.bak-ngplay-20261217`。

## 关键修复

- **真机证明一直 trust=0 的根因**：`regattest/android.go` 把 `AttestationApplicationId` 的 `packageInfos`、`signatureDigests` 当成默认 SEQUENCE 反序列化，真实 Android Key Attestation 是 SET（0x31），报 `bad format`。已加 `asn1:"set"` 并同步合成测试。
- 用真机（MI 9 SE Android 11 / locked / green）真实证书链验证：官方包名+官方证书 → `trust=2`；测试签名摘要 → `app id mismatch` 拒绝。探针 APK 与临时 Go 测试在验证后已删除。
- `applySessionAttestation` 统一注册/改密策略，失败时记录 error、action、attest_len，不落证书链。
- `handlePasswordWS` 在 Ready 前强制校验 Android 证明；失败返回 `ATTEST_REQUIRED`（code 1006）。改密、交易密码、客服票据都走该通道。
- `RegSecure` 原生 hello 补 `sig`/`fp`；`PasswordSecureClient` 同步补，保持服务端签名日志一致。

## 客户端门禁（热更/登录）

- 新增 `assets/scripts/logic/AppIntegrity.ts`；`QingGuard.isOfficialSignature()` 比对官方证书 SHA-256。
- `panelUpdate` / `UpdateManager`：非官方签名不检查热更、不进入登录页，弹“客户端签名校验失败，请使用官方版本”。
- `GameDataManager.loginGame`：非官方签名在登录前拦截；`QingGatewayBridge.SessionOpen` 原生层再拦一次，原生网关不建会话。
- 说明：登录的服务端 KBE loginapp 源码不在仓库且 `/home/release/kbe` 对 client_update 不可读，本轮只能做客户端/原生网关门禁；彻底的服务端登录拒绝需要 KBE 侧校验 XuanManager 签发的 attestation ticket。热更同理（当前为客户端门禁，非服务端静态文件鉴权）。

## 构建与真机验证

- Creator 2.4.13 CLI 重建 `build/jsb-link`（须 `env -u ELECTRON_RUN_AS_NODE`）；Gradle `:qing:assembleRelease --rerun-tasks` 产出官方签名 APK 181.65MB，复制回 `app/release/qing-release.apk`。
- 真机 MI 9 SE：官方签名 APK 启动进入登录页，0 崩溃；用临时测试证书重签同一 APK → 启动即弹“客户端签名校验失败，请使用官方版本”，无法进入登录页。
- 真机已装回官方签名 APK。普通测试签名 APK（`qing-release.test-signed-…`）已从 release 目录移除。
- 未做：真机人工点按完成一次注册/改密（adb input 被 MIUI 拒绝 INJECT_EVENTS）；线上 `attest_fallback=reject` 后需用官方 APK 做一次真实注册/改密回归。若失败看 `/www/.xuanmanager/logs/xuanmanager.log` 的 `attestation verify failed`。
