// Noise NK 状态机（Noise_NK_25519_AESGCM_SHA256），供安全网关使用。
//
// 复用 regcore 已有的 SHA-256 / HKDF / AES-GCM 原语，不自研密码学。
#ifndef QING_GATEWAY_NOISE_H
#define QING_GATEWAY_NOISE_H

#include <stddef.h>

#ifdef __cplusplus
extern "C" {
#endif

#define QING_GW_KEY_LEN      32
#define QING_GW_HASH_LEN     32
#define QING_GW_TAG_LEN      16
#define QING_GW_MAX_HANDSHAKE 256

typedef enum {
    QING_GW_ROLE_INITIATOR = 0,
    QING_GW_ROLE_RESPONDER = 1
} qing_gw_role;

typedef struct {
    unsigned char key[QING_GW_KEY_LEN];
    int has_key;
    unsigned long long n;
} qing_gw_cipher;

typedef struct {
    unsigned char ck[QING_GW_HASH_LEN];
    unsigned char h[QING_GW_HASH_LEN];
    qing_gw_cipher cipher;
} qing_gw_symmetric;

typedef struct {
    int role;
    qing_gw_symmetric sym;

    unsigned char s_priv[QING_GW_KEY_LEN];
    unsigned char s_pub[QING_GW_KEY_LEN];
    int has_s;

    unsigned char e_priv[QING_GW_KEY_LEN];
    unsigned char e_pub[QING_GW_KEY_LEN];
    int has_e;

    unsigned char rs[QING_GW_KEY_LEN];
    int has_rs;

    unsigned char re[QING_GW_KEY_LEN];
    int has_re;

    int msg_index;
    int premsg_hashed;
    int split_done;

    qing_gw_cipher send_cs;
    qing_gw_cipher recv_cs;
} qing_gw_handshake;

/**
 * 初始化握手状态。
 * @param prologue 已按协商格式拼好的 prologue
 * @return 0 成功
 */
int qing_gw_hs_init(qing_gw_handshake *hs, qing_gw_role role,
                    const unsigned char *prologue, size_t prologue_len);

/** initiator 用：预置对端（网关）静态公钥。 */
int qing_gw_hs_set_remote_static(qing_gw_handshake *hs, const unsigned char pub[32]);

/** responder 用：设置自身静态密钥对。 */
int qing_gw_hs_set_local_static(qing_gw_handshake *hs,
                                const unsigned char priv[32],
                                const unsigned char pub[32]);

/** 写出下一条握手消息。 */
int qing_gw_hs_write_message(qing_gw_handshake *hs,
                             unsigned char *out, size_t out_cap, size_t *out_len);

/** 读入对端握手消息。 */
int qing_gw_hs_read_message(qing_gw_handshake *hs,
                            const unsigned char *in, size_t in_len);

/** 是否握手完成。 */
int qing_gw_hs_complete(const qing_gw_handshake *hs);

/** 取握手摘要（32 字节）。 */
int qing_gw_hs_hash(const qing_gw_handshake *hs, unsigned char out[32]);

/** 拆分传输密钥；之后用 send/recv 两个 CipherState 收发。 */
int qing_gw_hs_split(qing_gw_handshake *hs);

/** 传输加密：输出 = 密文 + 16 字节 tag。 */
int qing_gw_encrypt(qing_gw_cipher *cs, const unsigned char *ad, size_t ad_len,
                    const unsigned char *plain, size_t plain_len,
                    unsigned char *out, size_t out_cap, size_t *out_len);

/** 传输解密：输入含 16 字节 tag。 */
int qing_gw_decrypt(qing_gw_cipher *cs, const unsigned char *ad, size_t ad_len,
                    const unsigned char *sealed, size_t sealed_len,
                    unsigned char *out, size_t out_cap, size_t *out_len);

/** 按服务端文档 3.2 构造 prologue。 */
int qing_gw_build_prologue(unsigned char *out, size_t out_cap, size_t *out_len,
                           int version, const char *environment, int component);

/** 清零敏感数据。 */
void qing_gw_zero(void *data, size_t len);

#ifdef __cplusplus
}
#endif
#endif
