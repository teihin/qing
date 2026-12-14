// 可移植部分：SHA-256 / HMAC / HKDF / base64 / 极简 JSON / 协议组合 / 帧格式。
#include "qing_reg_crypto.h"

#include <cstdio>
#include <ctime>
#include <cstring>
#include <string>
#include <vector>

namespace {

constexpr uint32_t kK[64] = {
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2};

inline uint32_t rotr(uint32_t x, int n) { return (x >> n) | (x << (32 - n)); }

void block(uint32_t st[8], const uint8_t b[64]) {
    uint32_t w[64];
    for (int i = 0; i < 16; ++i)
        w[i] = (uint32_t(b[i * 4]) << 24) | (uint32_t(b[i * 4 + 1]) << 16) |
               (uint32_t(b[i * 4 + 2]) << 8) | uint32_t(b[i * 4 + 3]);
    for (int i = 16; i < 64; ++i) {
        uint32_t s0 = rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^ (w[i - 15] >> 3);
        uint32_t s1 = rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^ (w[i - 2] >> 10);
        w[i] = w[i - 16] + s0 + w[i - 7] + s1;
    }
    uint32_t a = st[0], b2 = st[1], c = st[2], d = st[3], e = st[4], f = st[5], g = st[6], h = st[7];
    for (int i = 0; i < 64; ++i) {
        uint32_t s1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25);
        uint32_t ch = (e & f) ^ ((~e) & g);
        uint32_t t1 = h + s1 + ch + kK[i] + w[i];
        uint32_t s0 = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22);
        uint32_t maj = (a & b2) ^ (a & c) ^ (b2 & c);
        uint32_t t2 = s0 + maj;
        h = g; g = f; f = e; e = d + t1; d = c; c = b2; b2 = a; a = t1 + t2;
    }
    st[0] += a; st[1] += b2; st[2] += c; st[3] += d;
    st[4] += e; st[5] += f; st[6] += g; st[7] += h;
}

std::string hex_encode(const uint8_t *d, size_t n) {
    static const char *h = "0123456789abcdef";
    std::string o(n * 2, '0');
    for (size_t i = 0; i < n; ++i) { o[i * 2] = h[d[i] >> 4]; o[i * 2 + 1] = h[d[i] & 15]; }
    return o;
}

void put32(uint8_t *o, uint32_t v) { o[0]=uint8_t(v>>24); o[1]=uint8_t(v>>16); o[2]=uint8_t(v>>8); o[3]=uint8_t(v); }
void put64(uint8_t *o, uint64_t v) { for (int i = 7; i >= 0; --i) { o[i] = uint8_t(v & 255); v >>= 8; } }
uint64_t get64(const uint8_t *i) { uint64_t v = 0; for (int k = 0; k < 8; ++k) v = (v << 8) | i[k]; return v; }

std::string json_escape(const std::string &v) {
    std::string o;
    for (char c : v) {
        if (c == '"') o += "\\\"";
        else if (c == '\\') o += "\\\\";
        else if (c == '\n') o += "\\n";
        else o += c;
    }
    return o;
}

}  // namespace

int qing_sha256(const uint8_t *data, size_t len, uint8_t out[32]) {
    uint32_t st[8] = {0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a,
                      0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19};
    size_t off = 0;
    while (off + 64 <= len) { block(st, data + off); off += 64; }
    uint8_t tail[128] = {0};
    size_t rest = len - off;
    std::memcpy(tail, data + off, rest);
    tail[rest] = 0x80;
    size_t total = (rest + 9 <= 64) ? 64 : 128;
    uint64_t bits = uint64_t(len) * 8;
    for (int i = 0; i < 8; ++i) tail[total - 1 - i] = uint8_t(bits >> (8 * i));
    block(st, tail);
    if (total == 128) block(st, tail + 64);
    for (int i = 0; i < 8; ++i) put32(out + i * 4, st[i]);
    return 0;
}

int qing_hmac_sha256(const uint8_t *key, size_t klen, const uint8_t *data, size_t len, uint8_t out[32]) {
    uint8_t blk[64] = {0};
    if (klen > 64) qing_sha256(key, klen, blk);
    else if (klen) std::memcpy(blk, key, klen);
    uint8_t inner[64], outer[64];
    for (int i = 0; i < 64; ++i) { inner[i] = blk[i] ^ 0x36; outer[i] = blk[i] ^ 0x5c; }
    std::vector<uint8_t> first(64 + len);
    std::memcpy(first.data(), inner, 64);
    if (len) std::memcpy(first.data() + 64, data, len);
    uint8_t digest[32];
    qing_sha256(first.data(), first.size(), digest);
    std::vector<uint8_t> second(96);
    std::memcpy(second.data(), outer, 64);
    std::memcpy(second.data() + 64, digest, 32);
    qing_sha256(second.data(), second.size(), out);
    return 0;
}

int qing_hkdf_sha256(const uint8_t *secret, size_t slen, const uint8_t *salt, size_t saltlen,
                     const uint8_t *info, size_t infolen, uint8_t *out, size_t outlen) {
    uint8_t prk[32];
    qing_hmac_sha256(salt, saltlen, secret, slen, prk);
    std::vector<uint8_t> prev;
    size_t written = 0;
    uint8_t counter = 1;
    while (written < outlen) {
        std::vector<uint8_t> chunk;
        chunk.insert(chunk.end(), prev.begin(), prev.end());
        if (info && infolen) chunk.insert(chunk.end(), info, info + infolen);
        chunk.push_back(counter);
        uint8_t b[32];
        qing_hmac_sha256(prk, 32, chunk.data(), chunk.size(), b);
        size_t take = (outlen - written < 32) ? (outlen - written) : 32;
        std::memcpy(out + written, b, take);
        written += take;
        prev.assign(b, b + 32);
        ++counter;
    }
    qing_secure_zero(prk, sizeof(prk));
    return 0;
}

std::string qing_base64_encode(const uint8_t *d, size_t len) {
    static const char *t = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    std::string o;
    for (size_t i = 0; i < len; i += 3) {
        uint32_t a = d[i];
        uint32_t b = (i + 1 < len) ? d[i + 1] : 0;
        uint32_t c = (i + 2 < len) ? d[i + 2] : 0;
        uint32_t v = (a << 16) | (b << 8) | c;
        o += t[(v >> 18) & 63];
        o += t[(v >> 12) & 63];
        o += (i + 1 < len) ? t[(v >> 6) & 63] : '=';
        o += (i + 2 < len) ? t[v & 63] : '=';
    }
    return o;
}

int qing_base64_decode(const std::string &text, std::vector<uint8_t> *out) {
    out->clear();
    int buffer = 0, bits = 0;
    for (char c : text) {
        if (c == '=' || c == '\n' || c == '\r' || c == ' ') continue;
        int v;
        if (c >= 'A' && c <= 'Z') v = c - 'A';
        else if (c >= 'a' && c <= 'z') v = c - 'a' + 26;
        else if (c >= '0' && c <= '9') v = c - '0' + 52;
        else if (c == '+') v = 62;
        else if (c == '/') v = 63;
        else return -1;
        buffer = (buffer << 6) | v;
        bits += 6;
        if (bits >= 8) { bits -= 8; out->push_back(uint8_t((buffer >> bits) & 255)); }
    }
    return 0;
}

bool qing_json_get_string(const std::string &json, const std::string &key, std::string *out) {
    std::string pattern = "\"" + key + "\"";
    size_t pos = json.find(pattern);
    if (pos == std::string::npos) return false;
    pos = json.find(':', pos + pattern.size());
    if (pos == std::string::npos) return false;
    ++pos;
    while (pos < json.size() && (json[pos] == ' ' || json[pos] == '\t')) ++pos;
    if (pos >= json.size() || json[pos] != '"') return false;
    ++pos;
    std::string v;
    while (pos < json.size() && json[pos] != '"') {
        if (json[pos] == '\\' && pos + 1 < json.size()) ++pos;
        v += json[pos++];
    }
    *out = v;
    return true;
}

void qing_secure_zero(void *d, size_t n) {
    volatile uint8_t *p = (volatile uint8_t *)d;
    while (n--) *p++ = 0;
}

int qing_random_hex(size_t bytes, std::string *out) {
    std::vector<uint8_t> b(bytes);
    if (qing_random_bytes(b.data(), bytes) != 0) return -1;
    *out = hex_encode(b.data(), b.size());
    return 0;
}

int qing_seal_frame(const std::vector<uint8_t> &key, uint64_t seq,
                    const uint8_t *plain, size_t plen, uint8_t *out, size_t cap, size_t *out_len) {
    if (key.size() != 32) return -1;
    if (cap < 22) return -2;
    uint8_t h[22] = {0};
    h[0] = 0x51; h[1] = 0x01;
    put32(h + 2, 1);
    put64(h + 6, seq);
    put64(h + 14, uint64_t(std::time(nullptr)));
    std::memcpy(out, h, 22);
    size_t sealed = 0;
    int rc = qing_aes_gcm_seal(key.data(), h + 2, h, 22, plain, plen, out + 22, cap - 22, &sealed);
    if (rc != 0) return rc;
    *out_len = 22 + sealed;
    return 0;
}

int qing_open_frame(const std::vector<uint8_t> &key, const uint8_t *frame, size_t flen,
                    uint64_t last_seq, uint8_t *out, size_t cap, size_t *out_len, uint64_t *seq) {
    if (key.size() != 32 || flen < 38) return -1;
    if (frame[0] != 0x51 || frame[1] != 0x01) return -2;
    uint64_t v = get64(frame + 6);
    if (last_seq != 0 && v != last_seq + 1) return -3;
    *seq = v;
    return qing_aes_gcm_open(key.data(), frame + 2, frame, 22, frame + 22, flen - 22, out, cap, out_len);
}

int qing_build_hello_json(const std::vector<uint8_t> &eph_pub, const std::string &cnonce,
                          const char *platform, const char *build, const char *device_pub,
                          const char *device_id, const std::vector<uint8_t> &secret, std::string *out) {
    if (secret.size() < 32) return -1;
    std::string transcript = std::string(build) + "|" + platform + "|" + device_id + "|" + device_pub +
                             "|" + cnonce + "|" + qing_base64_encode(eph_pub.data(), eph_pub.size());
    uint8_t mac[32];
    qing_hmac_sha256(secret.data(), secret.size(), (const uint8_t *)transcript.data(), transcript.size(), mac);
    const char *q = "\"";
    std::string j = "{";
    j += q; j += "kind"; j += q; j += ":"; j += q; j += "hello"; j += q; j += ",";
    j += q; j += "v"; j += q; j += ":3,";
    j += q; j += "platform"; j += q; j += ":"; j += q; j += json_escape(platform); j += q; j += ",";
    j += q; j += "build"; j += q; j += ":"; j += q; j += json_escape(build); j += q; j += ",";
    j += q; j += "cpub"; j += q; j += ":"; j += q; j += qing_base64_encode(eph_pub.data(), eph_pub.size()); j += q; j += ",";
    j += q; j += "cnonce"; j += q; j += ":"; j += q; j += cnonce; j += q; j += ",";
    j += q; j += "device_pub"; j += q; j += ":"; j += q; j += json_escape(device_pub); j += q; j += ",";
    j += q; j += "device_id"; j += q; j += ":"; j += q; j += json_escape(device_id); j += q; j += ",";
    // v3：证明改到 auth 阶段，用服务端下发的一次性盐计算；hello 不再携带静态 proof。
    j += "}";
    *out = j;
    return 0;
}

int qing_process_ack(const std::string &ack_json, const std::string &cnonce, const std::string &account,
                     const std::string &client_proof_b64, const std::vector<uint8_t> &secret, qing_sign_fn sign, qing_attest_fn attest,
                     std::string *sid, std::string *snonce, std::string *challenge,
                     std::vector<uint8_t> *key, std::string *auth_json) {
    std::string spub, sn, ch, sidv;
    if (!qing_json_get_string(ack_json, "spub", &spub)) return -1;
    if (!qing_json_get_string(ack_json, "snonce", &sn)) return -2;
    if (!qing_json_get_string(ack_json, "challenge", &ch)) return -3;
    if (!qing_json_get_string(ack_json, "sid", &sidv)) return -4;

    std::vector<uint8_t> peer;
    if (qing_base64_decode(spub, &peer) != 0 || peer.size() != 65) return -5;
    std::vector<uint8_t> shared;
    if (qing_ecdh_shared_take(peer, &shared) != 0) return -6;

    std::string salt = cnonce + sn;
    {
        uint8_t h1[32], h2[32];
        qing_sha256(shared.data(), shared.size(), h1);
        char line[256];
        std::snprintf(line, sizeof(line), "shared_len=%zu shared_sha=%02x%02x%02x%02x salt=%s",
                      shared.size(), h1[0], h1[1], h1[2], h1[3], salt.c_str());
        qing_debug_log("QingRegShared", line);
        (void)h2;
    }
    uint8_t stage1[32], stage2[32];
    qing_hkdf_sha256(shared.data(), shared.size(), (const uint8_t *)salt.data(), salt.size(),
                     (const uint8_t *)"qing/reg/v1", 12, stage1, 32);
    qing_hmac_sha256(secret.data(), secret.size(), stage1, 32, stage2);
    key->assign(stage2, stage2 + 32);
    {
        uint8_t hk[32];
        qing_sha256(stage2, 32, hk);
        char line[128];
        std::snprintf(line, sizeof(line), "key_sha=%02x%02x%02x%02x", hk[0], hk[1], hk[2], hk[3]);
        qing_debug_log("QingRegKey", line);
    }
    qing_secure_zero(stage1, 32);
    qing_secure_zero(stage2, 32);

    *sid = sidv;
    *snonce = sn;
    *challenge = ch;

    std::string attest_text;
    if (attest) {
        std::vector<uint8_t> cb(ch.begin(), ch.end());
        char buf[65536] = {0};  // 证书链常见 5-8KB，留足余量避免被截断
        if (attest(cb.data(), cb.size(), buf, sizeof(buf)) == 0) attest_text = buf;
    }

    const int version = 2;
    const long long now = (long long)std::time(nullptr);
    char tbuf[32] = {0};
    std::snprintf(tbuf, sizeof(tbuf), "%lld", now);

    std::string auth_plain = "qing-reg-auth|" + std::to_string(version) + "|" + sidv + "|" + cnonce +
                             "|" + sn + "|" + account + "|" + tbuf;
    uint8_t mac[32];
    qing_hmac_sha256(key->data(), key->size(), (const uint8_t *)auth_plain.data(), auth_plain.size(), mac);
    std::string hmac_hex = qing_base64_encode(mac, 32);

    std::string dev_plain = "qing-reg-dev|" + std::to_string(version) + "|" + sidv + "|" + ch + "|" +
                            account + "|" + tbuf;
    std::string device_sig;
    if (sign) {
        std::vector<uint8_t> raw(512);
        size_t raw_len = 0;
        if (sign((const uint8_t *)dev_plain.data(), dev_plain.size(), raw.data(), raw.size(), &raw_len) == 0) {
            device_sig = qing_base64_encode(raw.data(), raw_len);
        }
    }
    if (device_sig.empty()) return -7;

    const char *q = "\"";
    std::string j = "{";
    j += q; j += "kind"; j += q; j += ":"; j += q; j += "auth"; j += q; j += ",";
    j += q; j += "v"; j += q; j += ":3,";
    j += q; j += "account"; j += q; j += ":"; j += q; j += json_escape(account); j += q; j += ",";
    j += q; j += "t"; j += q; j += ":"; j += tbuf; j += ",";
    j += q; j += "hmac"; j += q; j += ":"; j += q; j += hmac_hex; j += q; j += ",";
    j += q; j += "device_sig"; j += q; j += ":"; j += q; j += device_sig; j += q;
    if (!client_proof_b64.empty()) {
        j += ","; j += q; j += "proof"; j += q; j += ":"; j += q; j += client_proof_b64; j += q;
    }
    if (!attest_text.empty()) {
        j += ","; j += q; j += "attest"; j += q; j += ":"; j += q; j += json_escape(attest_text); j += q;
    }
    j += "}";
    *auth_json = j;
    return 0;
}

int qing_process_ack_b64(const std::string &ack_json, const std::string &cnonce,
                         const std::string &account, const std::vector<uint8_t> &secret,
                         const std::string &device_sig_b64, qing_attest_fn attest,
                         std::string *sid, std::string *snonce, std::string *challenge,
                         std::vector<uint8_t> *key, std::string *auth_json) {
    std::string spub, sn, ch, sidv;
    if (!qing_json_get_string(ack_json, "spub", &spub)) return -1;
    if (!qing_json_get_string(ack_json, "snonce", &sn)) return -2;
    if (!qing_json_get_string(ack_json, "challenge", &ch)) return -3;
    if (!qing_json_get_string(ack_json, "sid", &sidv)) return -4;
    if (device_sig_b64.empty()) return -7;

    std::vector<uint8_t> peer;
    if (qing_base64_decode(spub, &peer) != 0 || peer.size() != 65) return -5;
    std::vector<uint8_t> shared;
    if (qing_ecdh_shared_take(peer, &shared) != 0) return -6;

    std::string salt = cnonce + sn;
    uint8_t stage1[32], stage2[32];
    qing_hkdf_sha256(shared.data(), shared.size(), (const uint8_t *)salt.data(), salt.size(),
                     (const uint8_t *)"qing/reg/v1", 12, stage1, 32);
    qing_hmac_sha256(secret.data(), secret.size(), stage1, 32, stage2);
    key->assign(stage2, stage2 + 32);
    qing_secure_zero(stage1, 32);
    qing_secure_zero(stage2, 32);

    *sid = sidv;
    *snonce = sn;
    *challenge = ch;

    std::string attest_text;
    if (attest) {
        std::vector<uint8_t> cb(ch.begin(), ch.end());
        char buf[65536] = {0};  // 证书链常见 5-8KB，留足余量避免被截断
        if (attest(cb.data(), cb.size(), buf, sizeof(buf)) == 0) attest_text = buf;
    }

    const int version = 2;
    char tbuf[32] = {0};
    std::snprintf(tbuf, sizeof(tbuf), "%lld", (long long)std::time(nullptr));

    std::string auth_plain = "qing-reg-auth|" + std::to_string(version) + "|" + sidv + "|" + cnonce +
                             "|" + sn + "|" + account + "|" + tbuf;
    uint8_t mac[32];
    qing_hmac_sha256(key->data(), key->size(), (const uint8_t *)auth_plain.data(), auth_plain.size(), mac);
    std::string hmac_b64 = qing_base64_encode(mac, 32);

    const char *q = "\"";
    std::string j = "{";
    j += q; j += "kind"; j += q; j += ":"; j += q; j += "auth"; j += q; j += ",";
    j += q; j += "v"; j += q; j += ":3,";
    j += q; j += "account"; j += q; j += ":"; j += q; j += json_escape(account); j += q; j += ",";
    j += q; j += "t"; j += q; j += ":"; j += tbuf; j += ",";
    j += q; j += "hmac"; j += q; j += ":"; j += q; j += hmac_b64; j += q; j += ",";
    j += q; j += "device_sig"; j += q; j += ":"; j += q; j += device_sig_b64; j += q;
    if (!attest_text.empty()) {
        j += ","; j += q; j += "attest"; j += q; j += ":"; j += q; j += json_escape(attest_text); j += q;
    }
    j += "}";
    *auth_json = j;
    return 0;
}
int qing_ack_salt(const std::string &ack_json, std::string *salt) {
    if (!salt) return -1;
    std::string value;
    if (!qing_json_get_string(ack_json, "salt", &value)) return -2;
    if (value.empty()) return -3;
    *salt = value;
    return 0;
}

int qing_build_client_proof(const std::string &salt, const std::string &build, const std::string &platform,
                            const std::string &device_id, const std::string &device_pub_b64,
                            const std::string &cnonce, const std::string &cpub_b64,
                            const std::vector<uint8_t> &secret, std::string *proof_b64) {
    if (!proof_b64 || secret.size() < 32) return -1;
    std::string transcript = "qing-reg-proof-v3|" + salt + "|" + build + "|" + platform + "|" +
                             device_id + "|" + device_pub_b64 + "|" + cnonce + "|" + cpub_b64;
    uint8_t mac[32];
    if (qing_hmac_sha256(secret.data(), secret.size(),
                         reinterpret_cast<const uint8_t *>(transcript.data()), transcript.size(), mac) != 0) {
        return -2;
    }
    *proof_b64 = qing_base64_encode(mac, sizeof(mac));
    qing_secure_zero(mac, sizeof(mac));
    return 0;
}
