// 可移植 AES-256-GCM（只用于本协议；标准算法，避免依赖平台 GCM 接口差异）。
#include "qing_reg_crypto.h"

#include <cstring>
#include <vector>

namespace {

constexpr uint8_t kSbox[256] = {
    0x63,0x7c,0x77,0x7b,0xf2,0x6b,0x6f,0xc5,0x30,0x01,0x67,0x2b,0xfe,0xd7,0xab,0x76,
    0xca,0x82,0xc9,0x7d,0xfa,0x59,0x47,0xf0,0xad,0xd4,0xa2,0xaf,0x9c,0xa4,0x72,0xc0,
    0xb7,0xfd,0x93,0x26,0x36,0x3f,0xf7,0xcc,0x34,0xa5,0xe5,0xf1,0x71,0xd8,0x31,0x15,
    0x04,0xc7,0x23,0xc3,0x18,0x96,0x05,0x9a,0x07,0x12,0x80,0xe2,0xeb,0x27,0xb2,0x75,
    0x09,0x83,0x2c,0x1a,0x1b,0x6e,0x5a,0xa0,0x52,0x3b,0xd6,0xb3,0x29,0xe3,0x2f,0x84,
    0x53,0xd1,0x00,0xed,0x20,0xfc,0xb1,0x5b,0x6a,0xcb,0xbe,0x39,0x4a,0x4c,0x58,0xcf,
    0xd0,0xef,0xaa,0xfb,0x43,0x4d,0x33,0x85,0x45,0xf9,0x02,0x7f,0x50,0x3c,0x9f,0xa8,
    0x51,0xa3,0x40,0x8f,0x92,0x9d,0x38,0xf5,0xbc,0xb6,0xda,0x21,0x10,0xff,0xf3,0xd2,
    0xcd,0x0c,0x13,0xec,0x5f,0x97,0x44,0x17,0xc4,0xa7,0x7e,0x3d,0x64,0x5d,0x19,0x73,
    0x60,0x81,0x4f,0xdc,0x22,0x2a,0x90,0x88,0x46,0xee,0xb8,0x14,0xde,0x5e,0x0b,0xdb,
    0xe0,0x32,0x3a,0x0a,0x49,0x06,0x24,0x5c,0xc2,0xd3,0xac,0x62,0x91,0x95,0xe4,0x79,
    0xe7,0xc8,0x37,0x6d,0x8d,0xd5,0x4e,0xa9,0x6c,0x56,0xf4,0xea,0x65,0x7a,0xae,0x08,
    0xba,0x78,0x25,0x2e,0x1c,0xa6,0xb4,0xc6,0xe8,0xdd,0x74,0x1f,0x4b,0xbd,0x8b,0x8a,
    0x70,0x3e,0xb5,0x66,0x48,0x03,0xf6,0x0e,0x61,0x35,0x57,0xb9,0x86,0xc1,0x1d,0x9e,
    0xe1,0xf8,0x98,0x11,0x69,0xd9,0x8e,0x94,0x9b,0x1e,0x87,0xe9,0xce,0x55,0x28,0xdf,
    0x8c,0xa1,0x89,0x0d,0xbf,0xe6,0x42,0x68,0x41,0x99,0x2d,0x0f,0xb0,0x54,0xbb,0x16};

constexpr uint8_t kRcon[10] = {0x01,0x02,0x04,0x08,0x10,0x20,0x40,0x80,0x1b,0x36};

uint8_t xtime(uint8_t value) { return uint8_t((value << 1) ^ ((value & 0x80) ? 0x1b : 0)); }

void aes_expand(const uint8_t key[32], uint8_t round[240]) {
    std::memcpy(round, key, 32);
    for (int i = 8; i < 60; ++i) {
        uint8_t temp[4];
        std::memcpy(temp, round + (i - 1) * 4, 4);
        if (i % 8 == 0) {
            uint8_t first = temp[0];
            temp[0] = kSbox[temp[1]] ^ kRcon[i / 8 - 1];
            temp[1] = kSbox[temp[2]];
            temp[2] = kSbox[temp[3]];
            temp[3] = kSbox[first];
        } else if (i % 8 == 4) {
            for (int j = 0; j < 4; ++j) temp[j] = kSbox[temp[j]];
        }
        for (int j = 0; j < 4; ++j) round[i * 4 + j] = round[(i - 8) * 4 + j] ^ temp[j];
    }
}

void gmul(uint8_t *x, const uint8_t *y) {
    uint8_t z[16] = {0};
    uint8_t v[16];
    std::memcpy(v, y, 16);
    for (int i = 0; i < 128; ++i) {
        if ((x[i / 8] >> (7 - i % 8)) & 1) {
            for (int j = 0; j < 16; ++j) z[j] ^= v[j];
        }
        bool lsb = (v[15] & 1) != 0;
        for (int j = 15; j > 0; --j) v[j] = uint8_t((v[j] >> 1) | (v[j - 1] << 7));
        v[0] >>= 1;
        if (lsb) v[0] ^= 0xe1;
    }
    std::memcpy(x, z, 16);
}

void ghash(const uint8_t h[16], const uint8_t *data, size_t len, uint8_t out[16]) {
    uint8_t y[16] = {0};
    for (size_t i = 0; i < len; i += 16) {
        uint8_t block[16] = {0};
        size_t take = (len - i < 16) ? (len - i) : 16;
        std::memcpy(block, data + i, take);
        for (int j = 0; j < 16; ++j) y[j] ^= block[j];
        gmul(y, h);
    }
    std::memcpy(out, y, 16);
}

void aes_block(const uint8_t round[240], const uint8_t in[16], uint8_t out[16]) {
    uint8_t state[16];
    std::memcpy(state, in, 16);
    for (int j = 0; j < 16; ++j) state[j] ^= round[j];
    for (int r = 1; r <= 14; ++r) {
        for (int j = 0; j < 16; ++j) state[j] = kSbox[state[j]];
        uint8_t t[16];
        t[0]=state[0];t[1]=state[5];t[2]=state[10];t[3]=state[15];
        t[4]=state[4];t[5]=state[9];t[6]=state[14];t[7]=state[3];
        t[8]=state[8];t[9]=state[13];t[10]=state[2];t[11]=state[7];
        t[12]=state[12];t[13]=state[1];t[14]=state[6];t[15]=state[11];
        std::memcpy(state, t, 16);
        if (r != 14) {
            for (int c = 0; c < 4; ++c) {
                uint8_t *s = state + c * 4;
                uint8_t a0=s[0],a1=s[1],a2=s[2],a3=s[3];
                uint8_t all = a0 ^ a1 ^ a2 ^ a3;
                s[0] ^= all ^ xtime(a0 ^ a1);
                s[1] ^= all ^ xtime(a1 ^ a2);
                s[2] ^= all ^ xtime(a2 ^ a3);
                s[3] ^= all ^ xtime(a3 ^ a0);
            }
        }
        for (int j = 0; j < 16; ++j) state[j] ^= round[r * 16 + j];
    }
    std::memcpy(out, state, 16);
}

void ctr_xor(const uint8_t round[240], const uint8_t nonce[12], const uint8_t *in, size_t len, uint8_t *out) {
    uint8_t counter[16];
    std::memcpy(counter, nonce, 12);
    counter[12] = 0; counter[13] = 0; counter[14] = 0; counter[15] = 2;
    uint8_t stream[16];
    for (size_t i = 0; i < len; i += 16) {
        aes_block(round, counter, stream);
        size_t take = (len - i < 16) ? (len - i) : 16;
        for (size_t j = 0; j < take; ++j) out[i + j] = in[i + j] ^ stream[j];
        for (int j = 15; j >= 12; --j) { if (++counter[j] != 0) break; }
    }
}

void build_tag(const uint8_t h[16], const uint8_t nonce[12], const uint8_t *aad, size_t aad_len,
               const uint8_t *cipher, size_t cipher_len, uint8_t tag[16]) {
    // GHASH: AAD 补零到 16 字节 + 密文补零到 16 字节 + 64/64 位长度
    std::vector<uint8_t> blocks;
    size_t aad_pad = (aad_len + 15) / 16 * 16;
    blocks.insert(blocks.end(), aad, aad + aad_len);
    blocks.insert(blocks.end(), aad_pad - aad_len, 0);
    size_t cipher_pad = (cipher_len + 15) / 16 * 16;
    blocks.insert(blocks.end(), cipher, cipher + cipher_len);
    blocks.insert(blocks.end(), cipher_pad - cipher_len, 0);
    uint8_t lengths[16] = {0};
    uint64_t aad_bits = uint64_t(aad_len) * 8, cipher_bits = uint64_t(cipher_len) * 8;
    for (int i = 0; i < 8; ++i) {
        lengths[i] = uint8_t(aad_bits >> (56 - i * 8));
        lengths[8 + i] = uint8_t(cipher_bits >> (56 - i * 8));
    }
    blocks.insert(blocks.end(), lengths, lengths + 16);
    uint8_t y[16] = {0};
    for (size_t i = 0; i < blocks.size(); i += 16) {
        for (int j = 0; j < 16; ++j) y[j] ^= blocks[i + j];
        gmul(y, h);
    }
    std::memcpy(tag, y, 16);
}

}  // namespace

int qing_aes_gcm_seal(const uint8_t key[32], const uint8_t nonce[12],
                      const uint8_t *aad, size_t aad_len,
                      const uint8_t *plain, size_t plain_len,
                      uint8_t *out, size_t out_cap, size_t *out_len) {
    if (out_cap < plain_len + 16) return -1;
    uint8_t E[16] = {0}, H[16];
    uint8_t round[240];
    aes_expand(key, round);
    aes_block(round, E, H);
    ctr_xor(round, nonce, plain, plain_len, out);
    uint8_t tag[16];
    build_tag(H, nonce, aad, aad_len, out, plain_len, tag);
    uint8_t counter[16] = {0};
    std::memcpy(counter, nonce, 12);
    counter[15] = 1;
    uint8_t ek[16];
    aes_block(round, counter, ek);
    for (int i = 0; i < 16; ++i) out[plain_len + i] = tag[i] ^ ek[i];
    *out_len = plain_len + 16;
    return 0;
}

int qing_aes_gcm_open(const uint8_t key[32], const uint8_t nonce[12],
                      const uint8_t *aad, size_t aad_len,
                      const uint8_t *sealed, size_t sealed_len,
                      uint8_t *out, size_t out_cap, size_t *out_len) {
    if (sealed_len < 16 || out_cap < sealed_len - 16) return -1;
    size_t body = sealed_len - 16;
    uint8_t E[16] = {0}, H[16];
    uint8_t round[240];
    aes_expand(key, round);
    aes_block(round, E, H);
    uint8_t tag[16];
    build_tag(H, nonce, aad, aad_len, sealed, body, tag);
    uint8_t counter[16] = {0};
    std::memcpy(counter, nonce, 12);
    counter[15] = 1;
    uint8_t ek[16];
    aes_block(round, counter, ek);
    uint8_t diff = 0;
    for (int i = 0; i < 16; ++i) diff |= uint8_t(tag[i] ^ ek[i]) ^ sealed[body + i];
    if (diff != 0) return -2;
    ctr_xor(round, nonce, sealed, body, out);
    *out_len = body;
    return 0;
}
