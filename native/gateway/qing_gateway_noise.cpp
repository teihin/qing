// Noise NK（Noise_NK_25519_AESGCM_SHA256）状态机实现。
//
// 设计要点：
//   1. 只实现 NK，不实现 PSK/fallback/rekey；
//   2. 密码原语全部复用 regcore（SHA-256 / HKDF / AES-GCM），不自研；
//   3. AESGCM nonce = 4 字节零 + 8 字节大端计数器（与服务端一致，已实测确认）。
#include "qing_gateway_noise.h"
#include "qing_gateway_curve25519.h"

#include <string.h>

#define MAX_NONCE 0xffffffffffffffffULL

// regcore 提供的基础原语（仅用 C 声明，避免依赖其 C++ 头文件）
extern int qing_sha256(const unsigned char *data, size_t len, unsigned char out[32]);
extern int qing_hkdf_sha256(const unsigned char *secret, size_t slen,
                            const unsigned char *salt, size_t saltlen,
                            const unsigned char *info, size_t infolen,
                            unsigned char *out, size_t outlen);
extern int qing_aes_gcm_seal(const unsigned char key[32], const unsigned char nonce[12],
                             const unsigned char *aad, size_t aad_len,
                             const unsigned char *plain, size_t plain_len,
                             unsigned char *out, size_t out_cap, size_t *out_len);
extern int qing_aes_gcm_open(const unsigned char key[32], const unsigned char nonce[12],
                             const unsigned char *aad, size_t aad_len,
                             const unsigned char *sealed, size_t sealed_len,
                             unsigned char *out, size_t out_cap, size_t *out_len);
extern int qing_random_bytes(unsigned char *out, size_t len);

void qing_gw_zero(void *data, size_t len) {
    if (!data || len == 0) return;
    {
        volatile unsigned char *p = (volatile unsigned char *)data;
        while (len--) *p++ = 0;
    }
}

static void gw_hash_concat2(const unsigned char *a, size_t alen,
                            const unsigned char *b, size_t blen,
                            unsigned char out[32]) {
    unsigned char buf[256];
    size_t al = alen > sizeof(buf) ? sizeof(buf) : alen;
    size_t bl = blen > sizeof(buf) - al ? sizeof(buf) - al : blen;
    memcpy(buf, a, al);
    if (bl) memcpy(buf + al, b, bl);
    qing_sha256(buf, al + bl, out);
}

static void sym_mix_hash(qing_gw_symmetric *s, const unsigned char *data, size_t len) {
    unsigned char tmp[32];
    gw_hash_concat2(s->h, QING_GW_HASH_LEN, data, len, tmp);
    memcpy(s->h, tmp, 32);
}

// HKDF(ck, ikm, 2) -> (ck', k)
static void sym_mix_key(qing_gw_symmetric *s, const unsigned char *ikm, size_t ikm_len) {
    unsigned char out[64];
    qing_hkdf_sha256(ikm, ikm_len, s->ck, QING_GW_HASH_LEN, NULL, 0, out, sizeof(out));
    memcpy(s->ck, out, 32);
    memcpy(s->cipher.key, out + 32, 32);
    s->cipher.has_key = 1;
    s->cipher.n = 0;
    qing_gw_zero(out, sizeof(out));
}

static void cipher_nonce(const qing_gw_cipher *cs, unsigned char nonce[12]) {
    unsigned long long n = cs->n;
    memset(nonce, 0, 12);
    nonce[4]  = (unsigned char)((n >> 56) & 0xff);
    nonce[5]  = (unsigned char)((n >> 48) & 0xff);
    nonce[6]  = (unsigned char)((n >> 40) & 0xff);
    nonce[7]  = (unsigned char)((n >> 32) & 0xff);
    nonce[8]  = (unsigned char)((n >> 24) & 0xff);
    nonce[9]  = (unsigned char)((n >> 16) & 0xff);
    nonce[10] = (unsigned char)((n >> 8) & 0xff);
    nonce[11] = (unsigned char)(n & 0xff);
}

int qing_gw_encrypt(qing_gw_cipher *cs, const unsigned char *ad, size_t ad_len,
                    const unsigned char *plain, size_t plain_len,
                    unsigned char *out, size_t out_cap, size_t *out_len) {
    unsigned char nonce[12];
    if (!cs || !out || !out_len) return -1;
    if (!cs->has_key) {
        if (plain_len > out_cap) return -2;
        if (plain && plain_len) memcpy(out, plain, plain_len);
        *out_len = plain_len;
        return 0;
    }
    if (cs->n == MAX_NONCE) return -3;
    cipher_nonce(cs, nonce);
    if (qing_aes_gcm_seal(cs->key, nonce, ad, ad_len, plain, plain_len,
                          out, out_cap, out_len) != 0) return -4;
    cs->n++;
    return 0;
}

int qing_gw_decrypt(qing_gw_cipher *cs, const unsigned char *ad, size_t ad_len,
                    const unsigned char *sealed, size_t sealed_len,
                    unsigned char *out, size_t out_cap, size_t *out_len) {
    unsigned char nonce[12];
    if (!cs || !sealed || !out || !out_len) return -1;
    if (!cs->has_key) {
        if (sealed_len > out_cap) return -2;
        memcpy(out, sealed, sealed_len);
        *out_len = sealed_len;
        return 0;
    }
    if (cs->n == MAX_NONCE) return -3;
    cipher_nonce(cs, nonce);
    if (qing_aes_gcm_open(cs->key, nonce, ad, ad_len, sealed, sealed_len,
                          out, out_cap, out_len) != 0) return -4;
    cs->n++;
    return 0;
}

static int sym_encrypt_and_hash(qing_gw_symmetric *s,
                                const unsigned char *plain, size_t plain_len,
                                unsigned char *out, size_t out_cap, size_t *out_len) {
    if (qing_gw_encrypt(&s->cipher, s->h, QING_GW_HASH_LEN,
                        plain, plain_len, out, out_cap, out_len) != 0) return -1;
    sym_mix_hash(s, out, *out_len);
    return 0;
}

static int sym_decrypt_and_hash(qing_gw_symmetric *s,
                                const unsigned char *sealed, size_t sealed_len,
                                unsigned char *out, size_t out_cap, size_t *out_len) {
    if (qing_gw_decrypt(&s->cipher, s->h, QING_GW_HASH_LEN,
                        sealed, sealed_len, out, out_cap, out_len) != 0) return -1;
    sym_mix_hash(s, sealed, sealed_len);
    return 0;
}
int qing_gw_hs_init(qing_gw_handshake *hs, qing_gw_role role,
                    const unsigned char *prologue, size_t prologue_len) {
    static const char *NAME = "Noise_NK_25519_AESGCM_SHA256";
    unsigned char name[32];
    size_t name_len = strlen(NAME);
    if (!hs) return -1;
    memset(hs, 0, sizeof(*hs));
    hs->role = (int)role;

    memset(name, 0, sizeof(name));
    memcpy(name, NAME, name_len);   /* name_len(30) <= 32，按规范补零 */
    memcpy(hs->sym.h, name, 32);
    memcpy(hs->sym.ck, name, 32);
    hs->sym.cipher.has_key = 0;
    hs->sym.cipher.n = 0;

    sym_mix_hash(&hs->sym, prologue, prologue_len);
    return 0;
}

int qing_gw_hs_set_remote_static(qing_gw_handshake *hs, const unsigned char pub[32]) {
    if (!hs || !pub) return -1;
    memcpy(hs->rs, pub, 32);
    hs->has_rs = 1;
    return 0;
}

int qing_gw_hs_set_local_static(qing_gw_handshake *hs,
                                const unsigned char priv[32],
                                const unsigned char pub[32]) {
    if (!hs) return -1;
    if (priv) memcpy(hs->s_priv, priv, 32);
    if (pub) memcpy(hs->s_pub, pub, 32);
    hs->has_s = 1;
    return 0;
}

/* NK 的 pre-message 是 "<- s"：处理任何消息前先把 responder 静态公钥混入 h */
static int hs_apply_premessages(qing_gw_handshake *hs) {
    if (hs->premsg_hashed) return 0;
    if (hs->role == QING_GW_ROLE_INITIATOR) {
        if (!hs->has_rs) return -1;
        sym_mix_hash(&hs->sym, hs->rs, 32);
    } else {
        if (!hs->has_s) return -1;
        sym_mix_hash(&hs->sym, hs->s_pub, 32);
    }
    hs->premsg_hashed = 1;
    return 0;
}

int qing_gw_hs_write_message(qing_gw_handshake *hs,
                             unsigned char *out, size_t out_cap, size_t *out_len) {
    size_t off = 0;
    unsigned char ct[QING_GW_TAG_LEN];
    size_t ct_len = 0;

    if (!hs || !out || !out_len) return -1;
    if (hs_apply_premessages(hs) != 0) return -2;

    if (hs->msg_index == 0) {
        unsigned char shared[32];
        if (hs->role != QING_GW_ROLE_INITIATOR) return -3;
        if (!hs->has_rs) return -4;
        if (qing_random_bytes(hs->e_priv, 32) != 0) return -5;
        qing_gw_x25519_public(hs->e_pub, hs->e_priv);
        hs->has_e = 1;
        if (out_cap < 32) return -6;
        memcpy(out, hs->e_pub, 32);
        off = 32;
        sym_mix_hash(&hs->sym, hs->e_pub, 32);
        qing_gw_x25519_shared(shared, hs->e_priv, hs->rs);
        sym_mix_key(&hs->sym, shared, 32);
        qing_gw_zero(shared, 32);
    } else if (hs->msg_index == 1) {
        unsigned char shared[32];
        if (hs->role != QING_GW_ROLE_RESPONDER) return -3;
        if (!hs->has_s || !hs->has_re) return -4;
        if (qing_random_bytes(hs->e_priv, 32) != 0) return -5;
        qing_gw_x25519_public(hs->e_pub, hs->e_priv);
        hs->has_e = 1;
        if (out_cap < 32) return -6;
        memcpy(out, hs->e_pub, 32);
        off = 32;
        sym_mix_hash(&hs->sym, hs->e_pub, 32);
        qing_gw_x25519_shared(shared, hs->e_priv, hs->re);
        sym_mix_key(&hs->sym, shared, 32);
        qing_gw_zero(shared, 32);
    } else {
        return -7;
    }

    if (sym_encrypt_and_hash(&hs->sym, NULL, 0, ct, sizeof(ct), &ct_len) != 0) return -8;
    if (off + ct_len > out_cap) return -9;
    memcpy(out + off, ct, ct_len);
    off += ct_len;

    hs->msg_index++;
    *out_len = off;
    return 0;
}

int qing_gw_hs_read_message(qing_gw_handshake *hs,
                            const unsigned char *in, size_t in_len) {
    size_t off = 0;
    unsigned char plain[16];
    size_t plain_len = 0;

    if (!hs || !in) return -1;
    if (hs_apply_premessages(hs) != 0) return -2;
    if (in_len < 32) return -3;

    if (hs->msg_index == 0) {
        unsigned char shared[32];
        if (hs->role != QING_GW_ROLE_RESPONDER) return -4;
        if (!hs->has_s) return -5;
        memcpy(hs->re, in, 32);
        hs->has_re = 1;
        off = 32;
        sym_mix_hash(&hs->sym, hs->re, 32);
        qing_gw_x25519_shared(shared, hs->s_priv, hs->re);
        sym_mix_key(&hs->sym, shared, 32);
        qing_gw_zero(shared, 32);
    } else if (hs->msg_index == 1) {
        unsigned char shared[32];
        if (hs->role != QING_GW_ROLE_INITIATOR) return -4;
        if (!hs->has_e) return -5;
        memcpy(hs->re, in, 32);
        hs->has_re = 1;
        off = 32;
        sym_mix_hash(&hs->sym, hs->re, 32);
        qing_gw_x25519_shared(shared, hs->e_priv, hs->re);
        sym_mix_key(&hs->sym, shared, 32);
        qing_gw_zero(shared, 32);
    } else {
        return -6;
    }

    if (sym_decrypt_and_hash(&hs->sym, in + off, in_len - off,
                             plain, sizeof(plain), &plain_len) != 0) {
        return -7;   /* MAC 失败 */
    }

    hs->msg_index++;
    return 0;
}

int qing_gw_hs_complete(const qing_gw_handshake *hs) {
    return hs && hs->msg_index >= 2;
}

int qing_gw_hs_hash(const qing_gw_handshake *hs, unsigned char out[32]) {
    if (!hs || !out) return -1;
    memcpy(out, hs->sym.h, 32);
    return 0;
}

int qing_gw_hs_split(qing_gw_handshake *hs) {
    unsigned char out[64];
    if (!hs || hs->split_done) return -1;
    if (!qing_gw_hs_complete(hs)) return -2;
    qing_hkdf_sha256(NULL, 0, hs->sym.ck, QING_GW_HASH_LEN, NULL, 0, out, sizeof(out));
    if (hs->role == QING_GW_ROLE_INITIATOR) {
        memcpy(hs->send_cs.key, out, 32);
        memcpy(hs->recv_cs.key, out + 32, 32);
    } else {
        memcpy(hs->send_cs.key, out + 32, 32);
        memcpy(hs->recv_cs.key, out, 32);
    }
    hs->send_cs.has_key = 1;
    hs->send_cs.n = 0;
    hs->recv_cs.has_key = 1;
    hs->recv_cs.n = 0;
    hs->split_done = 1;
    qing_gw_zero(out, sizeof(out));
    return 0;
}

int qing_gw_build_prologue(unsigned char *out, size_t out_cap, size_t *out_len,
                           int version, const char *environment, int component) {
    static const char *PREFIX = "qing-kb-gateway-v1";
    size_t off = 0;
    size_t plen = strlen(PREFIX);
    size_t elen = environment ? strlen(environment) : 0;

    if (!out || !out_len) return -1;
    if (plen + 1 + 1 + 1 + elen + 1 + 1 > out_cap) return -2;

    memcpy(out + off, PREFIX, plen); off += plen;
    out[off++] = 0x00;
    out[off++] = (unsigned char)(version & 0xff);
    out[off++] = 0x00;
    if (elen) { memcpy(out + off, environment, elen); off += elen; }
    out[off++] = 0x00;
    out[off++] = (unsigned char)(component & 0xff);

    *out_len = off;
    return 0;
}