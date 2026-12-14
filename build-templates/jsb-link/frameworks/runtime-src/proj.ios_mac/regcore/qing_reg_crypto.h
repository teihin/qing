// 原生注册核心的密码学适配层。
//
// 只提供"标准原语"，私有组合（KDF 顺序、帧格式、nonce 规则、HMAC 原文）
// 全部留在 qing_reg_core.cpp，避免自研密码原语带来实现漏洞。
#ifndef QING_REG_CRYPTO_H
#define QING_REG_CRYPTO_H

#include <stddef.h>
#include <stdint.h>
#include <string>
#include <vector>

#include "qing_reg_core.h"

// 生成 P-256 临时密钥对（priv 32 字节，pub 65 字节未压缩点）。
int qing_ecdh_generate(std::vector<uint8_t> *priv, std::vector<uint8_t> *pub);

// 保存临时私钥（供后续 derive 使用）。
void qing_ecdh_keep(const std::vector<uint8_t> &priv);

// 用临时私钥与对端公钥做 ECDH。
int qing_ecdh_shared_take(const std::vector<uint8_t> &peer_pub,
                     std::vector<uint8_t> *out);

// SHA-256 / HMAC-SHA256 / HKDF-SHA256。
int qing_sha256(const uint8_t *data, size_t len, uint8_t out[32]);
int qing_hmac_sha256(const uint8_t *key, size_t key_len, const uint8_t *data, size_t len, uint8_t out[32]);
int qing_hkdf_sha256(const uint8_t *secret, size_t secret_len, const uint8_t *salt, size_t salt_len,
                     const uint8_t *info, size_t info_len, uint8_t *out, size_t out_len);

// AES-256-GCM。
int qing_aes_gcm_seal(const uint8_t key[32], const uint8_t nonce[12],
                      const uint8_t *aad, size_t aad_len,
                      const uint8_t *plain, size_t plain_len,
                      uint8_t *out, size_t out_cap, size_t *out_len);
int qing_aes_gcm_open(const uint8_t key[32], const uint8_t nonce[12],
                      const uint8_t *aad, size_t aad_len,
                      const uint8_t *sealed, size_t sealed_len,
                      uint8_t *out, size_t out_cap, size_t *out_len);

// 调试日志（定位协议不一致用；发布前应关闭）。
void qing_debug_log(const char *tag, const char *message);

// 安全擦除。
void qing_secure_zero(void *data, size_t len);

// 随机数（平台 CSPRNG）。
int qing_random_bytes(uint8_t *out, size_t len);
int qing_random_hex(size_t bytes, std::string *out);

// base64。
std::string qing_base64_encode(const uint8_t *data, size_t len);
int qing_base64_decode(const std::string &text, std::vector<uint8_t> *out);

// json 极简提取（只处理本协议自己的扁平对象，够用且不引第三方）。
bool qing_json_get_string(const std::string &json, const std::string &key, std::string *out);

// 协议高层步骤：构造 hello / 处理 ack。
int qing_build_hello_json(const std::vector<uint8_t> &eph_pub, const std::string &cnonce,
                          const char *platform, const char *build,
                          const char *device_pub_b64, const char *device_id,
                          const std::vector<uint8_t> &secret, std::string *out);

int qing_process_ack(const std::string &ack_json, const std::string &cnonce, const std::string &account,
                     const std::string &client_proof_b64, const std::vector<uint8_t> &secret,
                     qing_sign_fn sign, qing_attest_fn attest,
                     std::string *sid, std::string *snonce, std::string *challenge,
                     std::vector<uint8_t> *key, std::string *auth_json);

// v3：从 hello_ack 取出一次性盐；没有盐（v2 服务端）返回非 0。
int qing_ack_salt(const std::string &ack_json, std::string *salt);

// v3：构造客户端证明原文并算出 base64 证明；失败返回非 0。
int qing_build_client_proof(const std::string &salt, const std::string &build, const std::string &platform,
                            const std::string &device_id, const std::string &device_pub_b64,
                            const std::string &cnonce, const std::string &cpub_b64,
                            const std::vector<uint8_t> &secret, std::string *proof_b64);

// 数据帧。
// 直接接收平台返回的 base64(DER) 签名，避免解了又编的往返。
int qing_process_ack_b64(const std::string &ack_json, const std::string &cnonce,
                         const std::string &account, const std::vector<uint8_t> &secret,
                         const std::string &device_sig_b64, qing_attest_fn attest,
                         std::string *sid, std::string *snonce, std::string *challenge,
                         std::vector<uint8_t> *key, std::string *auth_json);

int qing_seal_frame(const std::vector<uint8_t> &key, uint64_t seq,
                    const uint8_t *plain, size_t plain_len,
                    uint8_t *out, size_t out_cap, size_t *out_len);
int qing_open_frame(const std::vector<uint8_t> &key, const uint8_t *frame, size_t frame_len,
                    uint64_t last_seq, uint8_t *out, size_t out_cap, size_t *out_len, uint64_t *seq);

#endif
