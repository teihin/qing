// 安全网关桥接实现（槽位模式 + hex 字符串）。
//
// 不使用 64 位句柄：Cocos 2.4 的 callStaticMethod 会把 long 截断成 int32，
// 导致 delete 野指针。槽位索引只有 0/1，无精度风险。
#include "qing_gateway_bridge.h"
#include "qing_gateway_noise.h"
#include "qing_gateway_table.h"

#include <cstdlib>
#include <cstring>
#include <new>
#include <vector>

namespace {

const size_t kHeaderLen = 6;
const size_t kMaxRecordBody = 65535;
const size_t kTagLen = 16;
const size_t kMaxChunkPlain = kMaxRecordBody - kTagLen - 1;   // 65518
const size_t kMaxMessage = 1u << 20;                          // 1 MiB

struct Session {
    qing_gw_handshake hs;
    int component;
    int ready;
    int used;
    std::vector<unsigned char> recv_buf;
};

Session g_sessions[QING_GW_SLOT_COUNT];
int g_slot_used[QING_GW_SLOT_COUNT] = {0, 0};

Session *slot_get(int slot) {
    if (slot < 0 || slot >= QING_GW_SLOT_COUNT) return nullptr;
    if (!g_slot_used[slot]) return nullptr;
    return &g_sessions[slot];
}

char *hex_encode(const unsigned char *data, size_t len) {
    static const char *digits = "0123456789abcdef";
    char *out = static_cast<char *>(std::malloc(len * 2 + 1));
    if (!out) return nullptr;
    for (size_t i = 0; i < len; ++i) {
        out[i * 2] = digits[data[i] >> 4];
        out[i * 2 + 1] = digits[data[i] & 0x0f];
    }
    out[len * 2] = 0;
    return out;
}

int hex_value(char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

bool hex_decode(const char *hex, std::vector<unsigned char> *out) {
    if (!hex) return false;
    size_t len = std::strlen(hex);
    if (len % 2 != 0) return false;
    out->resize(len / 2);
    for (size_t i = 0; i < out->size(); ++i) {
        int hi = hex_value(hex[i * 2]);
        int lo = hex_value(hex[i * 2 + 1]);
        if (hi < 0 || lo < 0) return false;
        (*out)[i] = static_cast<unsigned char>((hi << 4) | lo);
    }
    return true;
}

void append_record(std::vector<unsigned char> *out, unsigned char type,
                   const unsigned char *body, size_t body_len) {
    out->push_back(1);
    out->push_back(type);
    out->push_back(0);
    out->push_back(0);
    out->push_back(static_cast<unsigned char>((body_len >> 8) & 0xff));
    out->push_back(static_cast<unsigned char>(body_len & 0xff));
    if (body_len) out->insert(out->end(), body, body + body_len);
}

}  // namespace

extern "C" {

int qing_gw_table_ready(void) {
    return qing_gateway_protocol_table_len > 0 ? 1 : 0;
}

int qing_gw_get_table(char **out) {
    if (!out || !qing_gw_table_ready()) return -1;
    {
        size_t len = qing_gateway_protocol_table_len;
        char *buf = static_cast<char *>(std::malloc(len + 1));
        if (!buf) return -2;
        std::memcpy(buf, qing_gateway_protocol_table, len);
        buf[len] = 0;
        *out = buf;
    }
    return 0;
}

int qing_gw_get_pubkey(char *out, size_t out_cap) {
    static const char *digits = "0123456789abcdef";
    if (!out || out_cap < 65) return -1;
    for (int i = 0; i < 32; i++) {
        out[i * 2] = digits[qing_gateway_server_pubkey[i] >> 4];
        out[i * 2 + 1] = digits[qing_gateway_server_pubkey[i] & 0x0f];
    }
    out[64] = 0;
    return 0;
}

void qing_gw_free(char *value) {
    std::free(value);
}

int qing_gw_parse_header_hex(const char *hex, int *body_len) {
    std::vector<unsigned char> bytes;
    if (!hex_decode(hex, &bytes)) return -1;
    if (bytes.size() < kHeaderLen) return -1;
    if (bytes[0] != 1) return -1;
    {
        size_t blen = (static_cast<size_t>(bytes[4]) << 8) | bytes[5];
        if (bytes.size() < kHeaderLen + blen) return -1;
        if (body_len) *body_len = static_cast<int>(blen);
        return bytes[1];
    }
}

int qing_gw_session_open(int component, const char *environment) {
    int slot = (component == 2) ? 1 : 0;
    unsigned char prologue[128];
    size_t pro_len = 0;
    Session *s;

    // 同槽位重复 open：先彻底关闭旧会话，避免句柄泄漏与状态串用
    if (g_slot_used[slot]) {
        qing_gw_session_close(slot);
    }

    s = &g_sessions[slot];
    new (s) Session();
    s->component = component;
    s->ready = 0;
    s->used = 0;

    if (qing_gw_build_prologue(prologue, sizeof(prologue), &pro_len, 1, environment, component) != 0) {
        s->~Session();
        return -1;
    }
    if (qing_gw_hs_init(&s->hs, QING_GW_ROLE_INITIATOR, prologue, pro_len) != 0) {
        s->~Session();
        return -1;
    }
    if (qing_gw_hs_set_remote_static(&s->hs, qing_gateway_server_pubkey) != 0) {
        s->~Session();
        return -1;
    }

    s->used = 1;
    g_slot_used[slot] = 1;
    return slot;
}

void qing_gw_session_close(int slot) {
    Session *s;
    if (slot < 0 || slot >= QING_GW_SLOT_COUNT) return;
    if (!g_slot_used[slot]) return;
    s = &g_sessions[slot];
    qing_gw_zero(&s->hs, sizeof(s->hs));
    if (!s->recv_buf.empty()) qing_gw_zero(s->recv_buf.data(), s->recv_buf.size());
    s->~Session();
    g_slot_used[slot] = 0;
}

int qing_gw_session_handshake_record_hex(int slot, char **out) {
    Session *s = slot_get(slot);
    unsigned char msg[QING_GW_MAX_HANDSHAKE];
    size_t msg_len = 0;
    std::vector<unsigned char> rec;
    if (!s || !out) return -1;
    if (qing_gw_hs_write_message(&s->hs, msg, sizeof(msg), &msg_len) != 0) return -2;
    append_record(&rec, 1, msg, msg_len);
    *out = hex_encode(rec.data(), rec.size());
    return *out ? 0 : -3;
}

int qing_gw_session_read_handshake_hex(int slot, const char *hex) {
    Session *s = slot_get(slot);
    std::vector<unsigned char> bytes;
    if (!s || !hex) return -1;
    if (!hex_decode(hex, &bytes)) return -2;
    if (qing_gw_hs_read_message(&s->hs, bytes.data(), bytes.size()) != 0) return -3;
    if (qing_gw_hs_complete(&s->hs)) {
        if (qing_gw_hs_split(&s->hs) == 0) s->ready = 1;
    }
    return 0;
}

int qing_gw_session_ready(int slot) {
    Session *s = slot_get(slot);
    return s ? s->ready : 0;
}

int qing_gw_session_seal_hex(int slot, const char *plain_hex, char **out) {
    Session *s = slot_get(slot);
    std::vector<unsigned char> plain;
    std::vector<unsigned char> result;
    if (!s || !out) return -1;
    if (!s->ready) return -2;
    if (!hex_decode(plain_hex ? plain_hex : "", &plain)) return -3;

    if (plain.empty()) {
        unsigned char chunk[1] = {0};
        unsigned char sealed[1 + kTagLen];
        size_t sealed_len = 0;
        if (qing_gw_encrypt(&s->hs.send_cs, nullptr, 0, chunk, 1,
                            sealed, sizeof(sealed), &sealed_len) != 0) return -4;
        append_record(&result, 2, sealed, sealed_len);
    } else {
        size_t off = 0;
        while (off < plain.size()) {
            size_t take = plain.size() - off;
            if (take > kMaxChunkPlain) take = kMaxChunkPlain;
            int is_last = (off + take >= plain.size()) ? 1 : 0;
            std::vector<unsigned char> chunk(take + 1);
            chunk[0] = is_last ? 0 : 1;
            std::memcpy(chunk.data() + 1, plain.data() + off, take);
            std::vector<unsigned char> sealed(take + 1 + kTagLen);
            size_t sealed_len = 0;
            if (qing_gw_encrypt(&s->hs.send_cs, nullptr, 0, chunk.data(), chunk.size(),
                                sealed.data(), sealed.size(), &sealed_len) != 0) {
                return -4;
            }
            append_record(&result, 2, sealed.data(), sealed_len);
            off += take;
        }
    }

    *out = hex_encode(result.data(), result.size());
    return *out ? 0 : -5;
}

int qing_gw_session_unseal_hex(int slot, const char *body_hex, char **out) {
    Session *s = slot_get(slot);
    std::vector<unsigned char> body;
    std::vector<unsigned char> plain;
    size_t plain_len = 0;
    if (!s || !out) return -1;
    *out = nullptr;
    if (!s->ready) return -2;
    if (!hex_decode(body_hex, &body) || body.empty()) return -3;

    plain.resize(body.size());
    if (qing_gw_decrypt(&s->hs.recv_cs, nullptr, 0, body.data(), body.size(),
                        plain.data(), plain.size(), &plain_len) != 0) {
        return -4;
    }
    if (plain_len < 1) return -5;
    {
        unsigned char more = plain[0];
        if (s->recv_buf.size() + plain_len - 1 > kMaxMessage) return -6;
        s->recv_buf.insert(s->recv_buf.end(), plain.begin() + 1, plain.begin() + plain_len);
        if (more == 0) {
            *out = hex_encode(s->recv_buf.data(), s->recv_buf.size());
            s->recv_buf.clear();
            return *out ? 0 : -7;
        }
    }
    return 0;
}

}  // extern "C"
