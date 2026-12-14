// 桥接层：给 JS 只暴露 4 个动作，密钥/协议都在原生内部。
#ifndef QING_REG_BRIDGE_H
#define QING_REG_BRIDGE_H

#include <stddef.h>

#ifdef __cplusplus
extern "C" {
#endif

// 返回 hello JSON；失败返回 NULL（调用方负责 free）。
char *qing_bridge_hello(const char *server_pub_b64, const char *device_id,
                        const char *device_pub_b64, const char *platform, const char *build);

// 处理 hello_ack，返回 auth JSON；失败返回 NULL。
char *qing_bridge_ack(const char *ack_json, const char *account, char *err, size_t err_cap);

// 加密注册字段（UTF-8 JSON），输出 hex 帧；失败返回 NULL。
char *qing_bridge_seal(const char *plain_json);

// 解密结果帧（hex），返回 UTF-8 JSON；失败返回 NULL。
char *qing_bridge_open(const char *frame_hex);

// 释放会话。
void qing_bridge_reset(void);

// 构建 secret 是否已注入。
int qing_bridge_ready(void);

// 用构建密钥算客户端证明（HMAC-SHA256），返回 base64；secret 不出原生。
// 供 JS 路径在 hello 里带 proof，避免把密钥拷进脚本。
char *qing_bridge_proof(const char *salt, const char *build, const char *platform, const char *device_id,
                        const char *device_pub_b64, const char *cnonce, const char *cpub_b64);

void qing_bridge_free(char *value);

// 平台层实现：设备签名（私钥不出原生）。
char *qing_platform_sign_hex(const char *message);

// 平台层实现：生成设备证明（安卓 Key Attestation）；返回空串表示不支持。
char *qing_platform_attest(const char *challenge_hex);

#ifdef __cplusplus
}
#endif
#endif
