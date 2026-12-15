// ============================================================================
// X25519（RFC 7748）纯 JS 实现 —— ES5 兼容，不使用 BigInt
//
// 采用 TweetNaCl 的 16×16 位分肢表示（Float64Array(16)），
// 所有中间值都在 2^53 以内，整数运算精确。
// 正确性由 RFC 7748 官方测试向量校验。
//
// 仅用于网页版调试网关联调；原生构建由 tools/strip_web_gateway.py 删除。
// ============================================================================

type GF = Float64Array;

function gf(init?: number[]): GF {
    const r = new Float64Array(16);
    if (init) {
        for (let i = 0; i < init.length && i < 16; i++) r[i] = init[i];
    }
    return r;
}

const GF0: GF = gf();
const GF1: GF = gf([1]);

/** 121665 = (p-1)/4 * ... 用于 Montgomery ladder 的常数 */
const C121665: GF = gf([0xdb41, 1]);

function car25519(o: GF): void {
    let c = 1;
    for (let i = 0; i < 16; i++) {
        const v = o[i] + c + 65535;
        c = Math.floor(v / 65536);
        o[i] = v - c * 65536;
    }
    o[0] += c - 1 + 37 * (c - 1);
}

function sel25519(p: GF, q: GF, b: number): void {
    const c = ~(b - 1);
    for (let i = 0; i < 16; i++) {
        const t = c & (p[i] ^ q[i]);
        p[i] ^= t;
        q[i] ^= t;
    }
}

function pack25519(o: Uint8Array, n: GF): void {
    const m = gf();
    const t = gf();
    for (let i = 0; i < 16; i++) t[i] = n[i];
    car25519(t);
    car25519(t);
    car25519(t);
    for (let j = 0; j < 2; j++) {
        m[0] = t[0] - 0xffed;
        for (let i = 1; i < 15; i++) {
            m[i] = t[i] - 0xffff - ((m[i - 1] >> 16) & 1);
            m[i - 1] &= 0xffff;
        }
        m[15] = t[15] - 0x7fff - ((m[14] >> 16) & 1);
        const b = (m[15] >> 16) & 1;
        m[14] &= 0xffff;
        sel25519(t, m, 1 - b);
    }
    for (let i = 0; i < 16; i++) {
        o[2 * i] = t[i] & 0xff;
        o[2 * i + 1] = (t[i] >> 8) & 0xff;
    }
}

function unpack25519(o: GF, n: Uint8Array): void {
    for (let i = 0; i < 16; i++) {
        o[i] = n[2 * i] + (n[2 * i + 1] << 8);
    }
    o[15] &= 0x7fff;
}

function A(o: GF, a: GF, b: GF): void { for (let i = 0; i < 16; i++) o[i] = a[i] + b[i]; }
function Z(o: GF, a: GF, b: GF): void { for (let i = 0; i < 16; i++) o[i] = a[i] - b[i]; }

/** 域乘：16 分肢卷积 + 2^256 ≡ 38 (mod p) 归约 */
function M(o: GF, a: GF, b: GF): void {
    const t = new Float64Array(31);
    for (let i = 0; i < 16; i++) {
        const ai = a[i];
        if (ai === 0) continue;
        for (let j = 0; j < 16; j++) {
            t[i + j] += ai * b[j];
        }
    }
    for (let k = 0; k < 15; k++) {
        t[k] += 38 * t[k + 16];
    }
    let c = 0;
    for (let k = 0; k < 16; k++) {
        const v = t[k] + c;
        c = Math.floor(v / 65536);
        t[k] = v - c * 65536;
    }
    t[0] += c * 38;
    let c2 = 0;
    for (let k = 0; k < 16; k++) {
        const v = t[k] + c2;
        c2 = Math.floor(v / 65536);
        t[k] = v - c2 * 65536;
    }
    t[0] += c2 * 38;
    for (let k = 0; k < 16; k++) o[k] = t[k];
}

function S(o: GF, a: GF): void { M(o, a, a); }

function inv25519(o: GF, i: GF): void {
    const c = gf();
    for (let a = 0; a < 16; a++) c[a] = i[a];
    for (let a = 253; a >= 0; a--) {
        S(c, c);
        if (a !== 2 && a !== 4) M(c, c, i);
    }
    for (let a = 0; a < 16; a++) o[a] = c[a];
}

const BASE_POINT: Uint8Array = (function () {
    const b = new Uint8Array(32);
    b[0] = 9;
    return b;
})();

/**
 * X25519 标量乘。
 * @param n 32 字节标量（内部 clamping）
 * @param p 32 字节 u 坐标
 * @returns 32 字节共享值
 */
export function x25519(n: Uint8Array, p: Uint8Array): Uint8Array {
    if (n.length !== 32) throw new Error("x25519: scalar must be 32 bytes");
    if (p.length !== 32) throw new Error("x25519: u must be 32 bytes");

    const z = new Uint8Array(32);
    const x: GF = gf();
    const a: GF = gf();
    const b: GF = gf();
    const c: GF = gf();
    const d: GF = gf();
    const e: GF = gf();
    const f: GF = gf();

    for (let i = 0; i < 31; i++) z[i] = n[i];
    z[31] = (n[31] & 127) | 64;
    z[0] &= 248;

    unpack25519(x, p);
    for (let i = 0; i < 16; i++) {
        b[i] = x[i];
        d[i] = a[i] = c[i] = 0;
    }
    a[0] = d[0] = 1;

    for (let i = 254; i >= 0; --i) {
        const rbit = (z[i >>> 3] >>> (i & 7)) & 1;
        sel25519(a, b, rbit);
        sel25519(c, d, rbit);
        A(e, a, c);
        Z(a, a, c);
        A(c, b, d);
        Z(b, b, d);
        S(d, e);
        S(f, a);
        M(a, c, a);
        M(c, b, e);
        A(e, a, c);
        Z(a, a, c);
        S(b, a);
        Z(c, d, f);
        M(a, c, C121665);
        A(a, a, d);
        M(c, c, a);
        M(a, d, f);
        M(d, b, x);
        S(b, e);
        sel25519(a, b, rbit);
        sel25519(c, d, rbit);
    }
    sel25519(a, b, 0);
    sel25519(c, d, 0);
    inv25519(c, c);
    M(a, a, c);

    const out = new Uint8Array(32);
    pack25519(out, a);
    return out;
}

/** 由私钥推导公钥 */
export function x25519PublicKey(priv: Uint8Array): Uint8Array {
    return x25519(priv, BASE_POINT);
}

/** 计算共享密钥 */
export function x25519Shared(priv: Uint8Array, peerPub: Uint8Array): Uint8Array {
    return x25519(priv, peerPub);
}

/** 生成 32 字节随机私钥 */
export function randomScalar(): Uint8Array {
    const out = new Uint8Array(32);
    const g: any = typeof globalThis !== "undefined" ? globalThis : (typeof window !== "undefined" ? window : null);
    if (g && g.crypto && g.crypto.getRandomValues) {
        g.crypto.getRandomValues(out);
    } else if (typeof crypto !== "undefined" && crypto.getRandomValues) {
        crypto.getRandomValues(out);
    } else {
        for (let i = 0; i < 32; i++) out[i] = (Math.random() * 256) | 0;
    }
    return out;
}

export function hexToBytes(hex: string): Uint8Array {
    const s = hex.replace(/\s/g, "");
    if (s.length % 2 !== 0) throw new Error("hexToBytes: odd length");
    const out = new Uint8Array(s.length / 2);
    for (let i = 0; i < out.length; i++) out[i] = parseInt(s.substr(i * 2, 2), 16);
    return out;
}

export function bytesToHex(bytes: Uint8Array): string {
    let s = "";
    for (let i = 0; i < bytes.length; i++) s += (bytes[i] < 16 ? "0" : "") + bytes[i].toString(16);
    return s;
}
