// X25519（RFC 7748）最小实现，用于网关 Noise NK 握手。
//
// 采用 16×16 位分肢表示（gf = long long[16]），与 TweetNaCl 同构。
// 无外部依赖；正确性由 RFC 7748 官方测试向量校验。
#include "qing_gateway_curve25519.h"

#include <string.h>

typedef long long gf[16];

static const gf GF0 = {0};
static const gf GF1 = {1};
static const gf C121665 = {0xdb41, 1};

static void car25519(gf o) {
    int i;
    long long c = 1;
    for (i = 0; i < 16; i++) {
        long long v = o[i] + c + 65535LL;
        c = v / 65536LL;
        o[i] = v - c * 65536LL;
    }
    o[0] += c - 1 + 37 * (c - 1);
}

static void sel25519(gf p, gf q, int b) {
    int i;
    long long c = ~(long long)(b - 1);
    for (i = 0; i < 16; i++) {
        long long t = c & (p[i] ^ q[i]);
        p[i] ^= t;
        q[i] ^= t;
    }
}

static void pack25519(unsigned char *o, const gf n) {
    int i, j, b;
    gf m, t;
    for (i = 0; i < 16; i++) t[i] = n[i];
    car25519(t);
    car25519(t);
    car25519(t);
    for (j = 0; j < 2; j++) {
        m[0] = t[0] - 0xffed;
        for (i = 1; i < 15; i++) {
            m[i] = t[i] - 0xffff - ((m[i - 1] >> 16) & 1);
            m[i - 1] &= 0xffff;
        }
        m[15] = t[15] - 0x7fff - ((m[14] >> 16) & 1);
        b = (int)((m[15] >> 16) & 1);
        m[14] &= 0xffff;
        sel25519(t, m, 1 - b);
    }
    for (i = 0; i < 16; i++) {
        o[2 * i] = (unsigned char)(t[i] & 0xff);
        o[2 * i + 1] = (unsigned char)((t[i] >> 8) & 0xff);
    }
}

static void unpack25519(gf o, const unsigned char *n) {
    int i;
    for (i = 0; i < 16; i++) o[i] = n[2 * i] + ((long long)n[2 * i + 1] << 8);
    o[15] &= 0x7fff;
}

static void fadd(gf o, const gf a, const gf b) { int i; for (i = 0; i < 16; i++) o[i] = a[i] + b[i]; }
static void fsub(gf o, const gf a, const gf b) { int i; for (i = 0; i < 16; i++) o[i] = a[i] - b[i]; }

// 域乘：16 分肢卷积 + 2^256 ≡ 38 (mod p) 归约
static void fmul(gf o, const gf a, const gf b) {
    long long t[31];
    int i, j;
    memset(t, 0, sizeof(t));
    for (i = 0; i < 16; i++) {
        if (a[i] == 0) continue;
        for (j = 0; j < 16; j++) t[i + j] += a[i] * b[j];
    }
    for (i = 0; i < 15; i++) t[i] += 38 * t[i + 16];
    {
        long long c = 0;
        for (i = 0; i < 16; i++) {
            long long v = t[i] + c;
            c = v / 65536LL;
            t[i] = v - c * 65536LL;
        }
        t[0] += c * 38;
    }
    {
        long long c = 0;
        for (i = 0; i < 16; i++) {
            long long v = t[i] + c;
            c = v / 65536LL;
            t[i] = v - c * 65536LL;
        }
        t[0] += c * 38;
    }
    for (i = 0; i < 16; i++) o[i] = t[i];
}

static void fsqr(gf o, const gf a) { fmul(o, a, a); }

static void finv(gf o, const gf i) {
    gf c;
    int a;
    for (a = 0; a < 16; a++) c[a] = i[a];
    for (a = 253; a >= 0; a--) {
        fsqr(c, c);
        if (a != 2 && a != 4) fmul(c, c, i);
    }
    for (a = 0; a < 16; a++) o[a] = c[a];
}

int qing_gw_x25519(unsigned char *out, const unsigned char *scalar,
                   const unsigned char *u_point) {
    unsigned char z[32];
    gf x, a, b, c, d, e, f;
    int i;

    if (!out || !scalar || !u_point) return -1;

    memcpy(z, scalar, 32);
    z[31] = (unsigned char)((z[31] & 127) | 64);
    z[0] &= 248;

    unpack25519(x, u_point);
    for (i = 0; i < 16; i++) {
        b[i] = x[i];
        d[i] = a[i] = c[i] = 0;
    }
    a[0] = d[0] = 1;

    for (i = 254; i >= 0; --i) {
        int rbit = (z[i >> 3] >> (i & 7)) & 1;
        sel25519(a, b, rbit);
        sel25519(c, d, rbit);
        fadd(e, a, c);
        fsub(a, a, c);
        fadd(c, b, d);
        fsub(b, b, d);
        fsqr(d, e);
        fsqr(f, a);
        fmul(a, c, a);
        fmul(c, b, e);
        fadd(e, a, c);
        fsub(a, a, c);
        fsqr(b, a);
        fsub(c, d, f);
        fmul(a, c, C121665);
        fadd(a, a, d);
        fmul(c, c, a);
        fmul(a, d, f);
        fmul(d, b, x);
        fsqr(b, e);
        sel25519(a, b, rbit);
        sel25519(c, d, rbit);
    }
    sel25519(a, b, 0);
    sel25519(c, d, 0);
    finv(c, c);
    fmul(a, a, c);
    pack25519(out, a);

    // 清零中间量
    memset(z, 0, sizeof(z));
    memset(x, 0, sizeof(x));
    memset(a, 0, sizeof(a));
    memset(b, 0, sizeof(b));
    memset(c, 0, sizeof(c));
    memset(d, 0, sizeof(d));
    memset(e, 0, sizeof(e));
    memset(f, 0, sizeof(f));
    return 0;
}

int qing_gw_x25519_public(unsigned char *pub, const unsigned char *priv) {
    unsigned char base[32];
    memset(base, 0, sizeof(base));
    base[0] = 9;
    return qing_gw_x25519(pub, priv, base);
}

int qing_gw_x25519_shared(unsigned char *out, const unsigned char *priv,
                          const unsigned char *peer_pub) {
    return qing_gw_x25519(out, priv, peer_pub);
}
