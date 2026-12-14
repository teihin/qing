# 原生注册核心（qing_reg_core）

目标：让"读 JS / 抓包"无法独立复刻注册客户端。

## 结构

| 文件 | 作用 |
|---|---|
| `qing_reg_core.h/.cpp` | 对外接口与会话状态；协议组合、KDF 顺序、帧格式都在这 |
| `qing_reg_portable.cpp` | SHA-256 / HMAC / HKDF / base64 / 极简 JSON / hello·ack 组合 / 帧封装 |
| `qing_reg_aesgcm.cpp` | 可移植 AES-256-GCM（已与 Go 标准实现对拍一致） |
| `qing_reg_platform_apple.mm` | iOS：Security ECDH（Secure Enclave 优先）+ SecRandom |
| `QingRegCrypto.java`（安卓） | ECDH 原语（Conscrypt） |

## 关键设计

1. **CLIENT_SECRET**：构建时注入 `-DQING_CLIENT_SECRET="<64位hex>"`，编译进原生；
   hello 带 `proof = HMAC(secret, build|platform|device_id|device_pub|cnonce|cpub)`；
   服务端持有同一份，独立脚本没有 secret 就无法通过。
2. **私有组合**：HKDF 后再与 secret 做一次 HMAC 派生会话密钥；帧格式、nonce、错误码不公开。
3. **不自研密码原语**：AES-GCM / SHA-256 / ECDH 都标准，只私有化组合。

## 构建

```bash
python3 tools/generate_reg_secret.py --build 8.0.0   # 生成 secret
# 把 secret 追加到后台「原生构建密钥」
-DQING_CLIENT_SECRET="<secret>"                       # 编译时注入
```

没有注入 secret 时 `qing_reg_has_secret()` 返回 0，客户端拒绝发起注册。

## 已验证

- AES-GCM 与 Go `cipher.NewGCM` 对拍：相同 key/nonce/aad/明文，密文完全一致。
- `qing_reg_portable.cpp`、`qing_reg_core.cpp`、`qing_reg_platform_apple.mm` 语法检查通过。
- 安卓 `QingRegCrypto.java` 用 android-35 编译通过。

## 待完成

- Android/iOS 桥接层，把 `qing_reg_make_hello` 等暴露给 JS。
- 接入 Cocos 原生编译（CMake / Xcode）。
- 真机联调与发布密钥轮换。
