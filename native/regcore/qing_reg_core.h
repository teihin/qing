// qing 注册安全核心（原生，Android/iOS 共用）。
//
// 设计目标：让"读 JS/抓包"无法复刻注册客户端。
//   - 协议、KDF 组合、帧格式都在这里，不进 JS；
//   - 每构建注入 CLIENT_SECRET，握手带 HMAC，服务端校验；
//   - 设备私钥由平台 Keystore/Secure Enclave 持有，这里只调用签名接口；
//   - 对外只暴露 3 个函数，JS 拿不到中间密钥。
#ifndef QING_REG_CORE_H
#define QING_REG_CORE_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

// 回调：由平台层实现，返回 0 表示成功。
//  out      : 输出缓冲区
//  out_cap  : 缓冲区容量
//  out_len  : 实际长度
typedef int (*qing_sign_fn)(const uint8_t *data, size_t len, uint8_t *out, size_t out_cap, size_t *out_len);
typedef int (*qing_attest_fn)(const uint8_t *challenge, size_t len, char *out, size_t out_cap);

typedef struct {
    // 稳定设备号（iOS Keychain UUID / Android SSAID），由平台层提供。
    const char *device_id;
    // 设备公钥（未压缩点，65 字节，base64 由平台层给出）。
    const char *device_pub_b64;
    // 平台：android / ios。
    const char *platform;
    // 构建号，例如 "8.0.0"。
    const char *build;
    // 设备签名回调（私钥不出原生/硬件）。
    qing_sign_fn sign;
    // 设备证明回调（Android Key Attestation）；无则传 NULL。
    qing_attest_fn attest;
} qing_reg_identity;

// 用构建密钥对任意原文做 HMAC-SHA256，供 JS 路径生成 hello.proof。
// 密钥不离开原生；transcript 必须与服务端 CanonicalClientProof 一致。
int qing_reg_proof_hmac(const char *transcript, uint8_t out[32]);

typedef struct {
    // 服务端长期公钥（未压缩点 base64），用于验证 hello_ack。
    const char *server_pub_b64;
} qing_reg_config;

// 生成 hello 明文 JSON，调用方负责发送。
// 返回 0 成功；负数为错误码。
int qing_reg_make_hello(const qing_reg_config *cfg, const qing_reg_identity *id,
                        char *out, size_t out_cap, size_t *out_len);

// 处理 hello_ack：验签、派生会话密钥、生成 auth 明文。
int qing_reg_handle_ack(const char *ack_json, const char *account, char *out, size_t out_cap, size_t *out_len,
                        char *err, size_t err_cap);

// 处理 ready 后，把注册字段加密成二进制帧。
int qing_reg_seal(const uint8_t *plain, size_t plain_len, uint8_t *out, size_t out_cap, size_t *out_len);

// 解密服务端结果帧。
int qing_reg_open(const uint8_t *frame, size_t frame_len, uint8_t *out, size_t out_cap, size_t *out_len);

// 释放内部会话状态（每次注册结束调用）。
void qing_reg_reset(void);

// 当前构建 secret 是否已注入（0=未注入）。
int qing_reg_has_secret(void);

#ifdef __cplusplus
}
#endif
#endif
