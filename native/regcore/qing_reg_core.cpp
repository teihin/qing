// qing 注册安全核心实现。
//
// 说明：文件里不出现明文算法名/常量；CLIENT_SECRET 由构建脚本注入为
// QING_CLIENT_SECRET 宏（十六进制）。没有 secret 时 has_secret 返回 0，
// 服务端会拒绝，避免"编译漏注入"静默上线。
#include "qing_reg_core.h"

#include <cstring>
#include <string>
#include <vector>

#include "qing_reg_crypto.h"

#include "qing_reg_secret.h"

namespace {
// 运行时还原构建密钥。
// 存储形态：4 个打包整数 + 每字节独立掩码（再异或 0x5A 存）+ 位旋转 + 减基值，
// 还原后与滚动校验值比对；任何一步不符就返回空，避免「混淆写错但静默上线」。
std::vector<uint8_t> qing_build_secret() {
    std::vector<uint8_t> out(QS_SECRET_LEN, 0);
    unsigned sum = 0;
    for (int i = 0; i < QS_SECRET_LEN; ++i) {
        uint8_t packed = uint8_t((QS_WORD[i >> 3] >> ((i & 7) * 8)) & 0xff);
        // QS_MASK 存的已经是「每字节掩码 ^ 0x5A」，这里直接用，不能再异或一次。
        uint8_t v = uint8_t(packed ^ QS_MASK[i]);
        v = uint8_t((v << 3) | (v >> 5));                     // rotl3
        v = uint8_t(v - uint8_t(QS_SUB_BASE + i));
        out[i] = v;
        sum = (sum * 131u + v) & 0xff;
    }
    if (sum != QS_CHECK_SUM) {
        qing_secure_zero(out.data(), out.size());
        return std::vector<uint8_t>();
    }
    return out;
}
}  // namespace

namespace {

struct SessionState {
    bool hello_sent = false;
    bool ack_done = false;
    bool ready_done = false;
    std::string sid;
    std::string cnonce;
    std::string snonce;
    std::string challenge;
    std::string account;
    // v3 证明原文需要的握手参数，在 make_hello 时留存。
    std::string build;
    std::string platform;
    std::string device_id;
    std::string device_pub_b64;
    std::string cpub_b64;
    std::vector<uint8_t> key;
    std::vector<uint8_t> secret;
    uint64_t send_seq = 0;
    uint64_t recv_seq = 0;
    qing_sign_fn sign = nullptr;
    qing_attest_fn attest = nullptr;
};

SessionState g_state;
const qing_reg_identity *g_identity = nullptr;

std::vector<uint8_t> hex_to_bytes(const char *hex) {
    std::vector<uint8_t> out;
    if (!hex) return out;
    size_t len = std::strlen(hex);
    if (len % 2 != 0) return out;
    out.resize(len / 2);
    for (size_t i = 0; i < out.size(); ++i) {
        char hi = hex[i * 2], lo = hex[i * 2 + 1];
        auto val = [](char c) -> int {
            if (c >= '0' && c <= '9') return c - '0';
            if (c >= 'a' && c <= 'f') return c - 'a' + 10;
            if (c >= 'A' && c <= 'F') return c - 'A' + 10;
            return -1;
        };
        int a = val(hi), b = val(lo);
        if (a < 0 || b < 0) return {};
        out[i] = static_cast<uint8_t>((a << 4) | b);
    }
    return out;
}

}  // namespace

extern "C" {

int qing_reg_has_secret(void) {
    std::vector<uint8_t> secret = qing_build_secret();
    const int ok = secret.size() >= 32 ? 1 : 0;
    if (!secret.empty()) {
        qing_secure_zero(secret.data(), secret.size());
    }
    return ok;
}

int qing_reg_proof_hmac(const char *transcript, uint8_t out[32]) {
    if (!transcript || !out) return -1;
    std::vector<uint8_t> secret = qing_build_secret();
    if (secret.size() < 32) return -2;
    qing_hmac_sha256(secret.data(), secret.size(),
                     reinterpret_cast<const uint8_t *>(transcript),
                     std::strlen(transcript), out);
    qing_secure_zero(secret.data(), secret.size());
    return 0;
}

void qing_reg_reset(void) {
    if (g_state.key.size() > 0) {
        qing_secure_zero(g_state.key.data(), g_state.key.size());
    }
    g_state = SessionState();
}

int qing_reg_make_hello(const qing_reg_config *cfg, const qing_reg_identity *id,
                        char *out, size_t out_cap, size_t *out_len) {
    if (!cfg || !id || !out || !out_len) return -1;
    if (!qing_reg_has_secret()) return -2;
    if (!id->device_id || !id->device_pub_b64 || !id->platform || !id->build) return -3;

    qing_reg_reset();
    g_identity = id;
    g_state.sign = id->sign;
    g_state.attest = id->attest;
    g_state.secret = qing_build_secret();
    if (g_state.secret.size() < 32) return -2;
    g_state.build = id->build;
    g_state.platform = id->platform;
    g_state.device_id = id->device_id;
    g_state.device_pub_b64 = id->device_pub_b64;

    std::vector<uint8_t> eph_priv, eph_pub;
    if (qing_ecdh_generate(&eph_priv, &eph_pub) != 0) return -4;

    std::string cnonce;
    if (qing_random_hex(16, &cnonce) != 0) return -5;

    std::string hello;
    if (qing_build_hello_json(eph_pub, cnonce, id->platform, id->build,
                              id->device_pub_b64, id->device_id, g_state.secret, &hello) != 0) {
        return -6;
    }
    if (hello.size() + 1 > out_cap) return -7;
    std::memcpy(out, hello.c_str(), hello.size());
    out[hello.size()] = 0;
    *out_len = hello.size();

    g_state.cnonce = cnonce;
    g_state.cpub_b64 = qing_base64_encode(eph_pub.data(), eph_pub.size());
    g_state.hello_sent = true;
    qing_ecdh_keep(eph_priv);
    return 0;
}

int qing_reg_handle_ack(const char *ack_json, const char *account, char *out, size_t out_cap, size_t *out_len,
                        char *err, size_t err_cap) {
    if (!ack_json || !out || !out_len) return -1;
    if (!g_state.hello_sent) return -2;

    std::string sid, snonce, challenge;
    std::string account_text = account ? account : "";
    std::string auth;
    // v3：先用服务端在 ack 里下发的一次性盐算出证明，再拼进 auth。
    std::string proof_b64;
    std::string salt;
    if (qing_ack_salt(ack_json, &salt) == 0) {
        if (qing_build_client_proof(salt, g_state.build, g_state.platform, g_state.device_id,
                                    g_state.device_pub_b64, g_state.cnonce, g_state.cpub_b64,
                                    g_state.secret, &proof_b64) != 0) {
            if (err && err_cap > 0) {
                std::snprintf(err, err_cap, "proof_failed");
            }
            return -8;
        }
    }
    int rc = qing_process_ack(ack_json, g_state.cnonce, account_text, proof_b64, g_state.secret, g_state.sign,
                              g_state.attest, &sid, &snonce, &challenge,
                              &g_state.key, &auth);
    if (rc != 0) {
        if (err && err_cap > 0) {
            std::snprintf(err, err_cap, "ack_failed_%d", rc);
        }
        return rc;
    }
    if (auth.size() + 1 > out_cap) return -7;
    std::memcpy(out, auth.c_str(), auth.size());
    out[auth.size()] = 0;
    *out_len = auth.size();

    g_state.sid = sid;
    g_state.snonce = snonce;
    g_state.challenge = challenge;
    g_state.ack_done = true;
    return 0;
}

int qing_reg_seal(const uint8_t *plain, size_t plain_len, uint8_t *out, size_t out_cap, size_t *out_len) {
    if (!plain || !out || !out_len) return -1;
    if (!g_state.ack_done || g_state.key.size() != 32) return -2;
    uint64_t seq = ++g_state.send_seq;
    int rc = qing_seal_frame(g_state.key, seq, plain, plain_len, out, out_cap, out_len);
    if (rc == 0) g_state.ready_done = true;
    return rc;
}

int qing_reg_open(const uint8_t *frame, size_t frame_len, uint8_t *out, size_t out_cap, size_t *out_len) {
    if (!frame || !out || !out_len) return -1;
    if (!g_state.ready_done || g_state.key.size() != 32) return -2;
    uint64_t seq = 0;
    int rc = qing_open_frame(g_state.key, frame, frame_len, g_state.recv_seq, out, out_cap, out_len, &seq);
    if (rc == 0) g_state.recv_seq = seq;
    return rc;
}

}  // extern "C"
