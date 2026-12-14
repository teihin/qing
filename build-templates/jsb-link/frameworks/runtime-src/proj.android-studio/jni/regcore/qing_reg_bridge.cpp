// 桥接实现：把原生核心包成 4 个字符串接口，JS 只做收发。
#include "qing_reg_bridge.h"
#include "qing_reg_core.h"
#include "qing_reg_crypto.h"

#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

namespace {

int hex_value(char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

std::vector<uint8_t> from_hex(const char *hex) {
    std::vector<uint8_t> out;
    if (!hex) return out;
    size_t len = std::strlen(hex);
    if (len % 2 != 0) return out;
    out.resize(len / 2);
    for (size_t i = 0; i < out.size(); ++i) {
        int hi = hex_value(hex[i * 2]);
        int lo = hex_value(hex[i * 2 + 1]);
        if (hi < 0 || lo < 0) return {};
        out[i] = uint8_t((hi << 4) | lo);
    }
    return out;
}

std::string to_hex(const uint8_t *data, size_t len) {
    static const char *digits = "0123456789abcdef";
    std::string out;
    out.resize(len * 2);
    for (size_t i = 0; i < len; ++i) {
        out[i * 2] = digits[data[i] >> 4];
        out[i * 2 + 1] = digits[data[i] & 0x0F];
    }
    return out;
}

char *copy_out(const std::string &value) {
    char *out = static_cast<char *>(std::malloc(value.size() + 1));
    if (!out) return nullptr;
    std::memcpy(out, value.c_str(), value.size() + 1);
    return out;
}

int sign_callback(const uint8_t *data, size_t len, uint8_t *out, size_t out_cap, size_t *out_len) {
    std::string message(reinterpret_cast<const char *>(data), len);
    char *signature = qing_platform_sign_hex(message.c_str());
    if (!signature) return -1;
    std::vector<uint8_t> raw;
    if (qing_base64_decode(signature, &raw) != 0) raw.clear();
    qing_bridge_free(signature);
    if (raw.empty() || raw.size() > out_cap) return -2;
    std::memcpy(out, raw.data(), raw.size());
    *out_len = raw.size();
    return 0;
}

int attest_callback(const uint8_t *challenge, size_t len, char *out, size_t out_cap) {
    std::string hex = to_hex(challenge, len);
    char *attest = qing_platform_attest(hex.c_str());
    if (!attest) return -1;
    size_t size = std::strlen(attest);
    if (size + 1 > out_cap) {
        qing_bridge_free(attest);
        return -2;
    }
    std::memcpy(out, attest, size + 1);
    qing_bridge_free(attest);
    return 0;
}

}  // namespace

extern "C" {

int qing_bridge_ready(void) { return qing_reg_has_secret(); }

void qing_bridge_free(char *value) { std::free(value); }

void qing_bridge_reset(void) { qing_reg_reset(); }

char *qing_bridge_hello(const char *server_pub_b64, const char *device_id,
                        const char *device_pub_b64, const char *platform, const char *build) {
    qing_reg_config config;
    config.server_pub_b64 = server_pub_b64;
    qing_reg_identity identity;
    identity.device_id = device_id;
    identity.device_pub_b64 = device_pub_b64;
    identity.platform = platform;
    identity.build = build;
    identity.sign = sign_callback;
    identity.attest = attest_callback;

    char buffer[4096] = {0};
    size_t length = 0;
    if (qing_reg_make_hello(&config, &identity, buffer, sizeof(buffer), &length) != 0) {
        return nullptr;
    }
    return copy_out(std::string(buffer, length));
}

char *qing_bridge_ack(const char *ack_json, const char *account, char *err, size_t err_cap) {
    char buffer[4096] = {0};
    size_t length = 0;
    if (qing_reg_handle_ack(ack_json, account ? account : "", buffer, sizeof(buffer), &length, err, err_cap) != 0) {
        return nullptr;
    }
    return copy_out(std::string(buffer, length));
}

char *qing_bridge_seal(const char *plain_json) {
    if (!plain_json) return nullptr;
    std::vector<uint8_t> out(64 * 1024);
    size_t length = 0;
    if (qing_reg_seal(reinterpret_cast<const uint8_t *>(plain_json),
                      std::strlen(plain_json), out.data(), out.size(), &length) != 0) {
        return nullptr;
    }
    return copy_out(to_hex(out.data(), length));
}

char *qing_bridge_open(const char *frame_hex) {
    std::vector<uint8_t> frame = from_hex(frame_hex);
    if (frame.empty()) return nullptr;
    std::vector<uint8_t> out(64 * 1024);
    size_t length = 0;
    if (qing_reg_open(frame.data(), frame.size(), out.data(), out.size(), &length) != 0) {
        return nullptr;
    }
    return copy_out(std::string(reinterpret_cast<const char *>(out.data()), length));
}

// JS 路径的客户端证明：只回 HMAC 结果，构建密钥始终留在原生。
// 原文必须与服务端 CanonicalClientProofV3 一致：
//   qing-reg-proof-v3|salt|build|platform|device_id|device_pub|cnonce|cpub
char *qing_bridge_proof(const char *salt, const char *build, const char *platform, const char *device_id,
                        const char *device_pub_b64, const char *cnonce, const char *cpub_b64) {
    std::string transcript = "qing-reg-proof-v3|";
    transcript += salt ? salt : "";
    transcript += "|";
    transcript += build ? build : "";
    transcript += "|";
    transcript += platform ? platform : "";
    transcript += "|";
    transcript += device_id ? device_id : "";
    transcript += "|";
    transcript += device_pub_b64 ? device_pub_b64 : "";
    transcript += "|";
    transcript += cnonce ? cnonce : "";
    transcript += "|";
    transcript += cpub_b64 ? cpub_b64 : "";
    uint8_t mac[32];
    if (qing_reg_proof_hmac(transcript.c_str(), mac) != 0) return nullptr;
    std::string encoded = qing_base64_encode(mac, sizeof(mac));
    qing_secure_zero(mac, sizeof(mac));
    return copy_out(encoded);
}

}  // extern "C"
