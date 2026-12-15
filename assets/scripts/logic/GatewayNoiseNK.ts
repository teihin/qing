// ============================================================================
// Noise Protocol Framework — NK 模式（网页版实现）
//
// 协议名：Noise_NK_25519_AESGCM_SHA256
//   Pattern NK:  <- s  ...  -> e, es  <- e, ee
//   客户端（initiator）预置网关（responder）静态公钥
//
// 依赖：
//   X25519      —— 本目录 GatewayX25519.ts（已用 RFC 7748 向量验证）
//   SHA-256     —— QingRegCryptoLib.sha256（noble-hashes）
//   HKDF-SHA256 —— QingRegCryptoLib.hkdf（已用 RFC 5869 向量验证）
//   AES-256-GCM —— QingRegCryptoLib.gcm（已与 noise-c 输出逐字节比对）
//
// 仅用于网页版调试；原生构建由 tools/strip_web_gateway.py 删除整段。
// ============================================================================

import { x25519, x25519PublicKey, randomScalar, bytesToHex, hexToBytes } from "./GatewayX25519";

declare const QingRegCryptoLib: any;

const HASHLEN = 32;
const TAGLEN = 16;
// ES5 目标不支持 BigInt：计数器用 number，上限取 2^53-1（远超实际会话量）
const MAXNONCE = 9007199254740991;

export const NOISE_PROTOCOL_NAME = "Noise_NK_25519_AESGCM_SHA256";

// ---------------------------------------------------------------------------
// 基础原语封装
// ---------------------------------------------------------------------------

function hash(data: Uint8Array): Uint8Array {
    return QingRegCryptoLib.sha256(data);
}

function hashConcat(a: Uint8Array, b: Uint8Array): Uint8Array {
    const buf = new Uint8Array(a.length + b.length);
    buf.set(a, 0);
    buf.set(b, a.length);
    return hash(buf);
}

/**
 * Noise 的 HKDF(chaining_key, input_key_material, num_outputs)。
 * 用 noble 的 HKDF 以 chaining_key 作 salt 派生 num_outputs*32 字节后切片，
 * 与 Noise 规范定义的 HMAC 链完全等价。
 */
function hkdf(ck: Uint8Array, ikm: Uint8Array, numOutputs: number): Uint8Array[] {
    const out = QingRegCryptoLib.hkdf(QingRegCryptoLib.sha256, ikm, ck, new Uint8Array(0), numOutputs * HASHLEN);
    const result: Uint8Array[] = [];
    for (let i = 0; i < numOutputs; i++) {
        result.push(out.slice(i * HASHLEN, (i + 1) * HASHLEN));
    }
    return result;
}

function concat(...parts: Uint8Array[]): Uint8Array {
    let total = 0;
    for (const p of parts) total += p.length;
    const out = new Uint8Array(total);
    let off = 0;
    for (const p of parts) {
        out.set(p, off);
        off += p.length;
    }
    return out;
}

// ---------------------------------------------------------------------------
// CipherState：AES-256-GCM + 8 字节大端计数器 nonce
// ---------------------------------------------------------------------------

/**
 * noble 的 AES-GCM 内部会用 Uint32Array 视图访问输入，
 * 要求 byteOffset 是 4 的倍数。subarray 产生的视图常常不对齐，
 * 这里在不满足条件时复制一份，避免 "start offset should be a multiple of 4"。
 */
function alignCopy(src: Uint8Array): Uint8Array {
    if (src == null || src.length === 0) return new Uint8Array(0);
    if (src.byteOffset % 4 === 0 && src.byteLength === src.buffer.byteLength) return src;
    const out = new Uint8Array(src.length);
    out.set(src, 0);
    return out;
}

export class CipherState {
    private key: Uint8Array | null = null;
    private n: number = 0;

    initializeKey(key: Uint8Array): void {
        this.key = key;
        this.n = 0;
    }

    hasKey(): boolean {
        return this.key != null;
    }

    getNonce(): number {
        return this.n;
    }

    /** AESGCM nonce = 4 字节零 || 8 字节大端计数器（与 noise-c / flynn-noise 一致） */
    private nonceBytes(): Uint8Array {
        const nb = new Uint8Array(12);
        let v = this.n;
        for (let i = 11; i >= 4; i--) {
            nb[i] = v % 256;
            v = Math.floor(v / 256);
        }
        return nb;
    }

    encryptWithAd(ad: Uint8Array, plaintext: Uint8Array): Uint8Array {
        if (this.key == null) return plaintext;   // 无密钥时明文直通（Noise 规范）
        if (this.n >= MAXNONCE) throw new Error("Noise: nonce exhausted");
        // 注意：QingRegCryptoLib 的 gcm(key, nonce, aad) 把 AAD 绑在构造时，
        // encrypt() 不接受 AAD。传错位置会导致对端 MAC 校验失败。
        const cipher = QingRegCryptoLib.gcm(this.key, this.nonceBytes(), alignCopy(ad));
        const ct = cipher.encrypt(alignCopy(plaintext));
        this.n += 1;
        return ct;
    }

    decryptWithAd(ad: Uint8Array, ciphertext: Uint8Array): Uint8Array {
        if (this.key == null) return ciphertext;
        if (this.n >= MAXNONCE) throw new Error("Noise: nonce exhausted");
        const cipher = QingRegCryptoLib.gcm(this.key, this.nonceBytes(), alignCopy(ad));
        const pt = cipher.decrypt(alignCopy(ciphertext));
        this.n += 1;
        return pt;
    }

    /** Noise Rekey：对 key 用 2^64-1 nonce 加密 32 字节零 */
    rekey(): void {
        if (this.key == null) return;
        const nb = new Uint8Array(12);
        nb.set([0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff], 4);
        const cipher = QingRegCryptoLib.gcm(this.key, nb, new Uint8Array(0));
        const out = cipher.encrypt(new Uint8Array(32));
        this.key = out.slice(0, 32);
        this.n = 0;
    }
}

// ---------------------------------------------------------------------------
// SymmetricState
// ---------------------------------------------------------------------------

class SymmetricState {
    ck: Uint8Array;
    h: Uint8Array;
    cipher: CipherState;

    constructor(protocolName: string) {
        this.cipher = new CipherState();
        const nameBytes = new Uint8Array(protocolName.length);
        for (let i = 0; i < protocolName.length; i++) nameBytes[i] = protocolName.charCodeAt(i) & 0xff;

        if (nameBytes.length <= HASHLEN) {
            this.h = new Uint8Array(HASHLEN);
            this.h.set(nameBytes, 0);
        } else {
            this.h = hash(nameBytes);
        }
        this.ck = this.h.slice();
    }

    mixHash(data: Uint8Array): void {
        this.h = hashConcat(this.h, data);
    }

    mixKey(ikm: Uint8Array): void {
        const outputs = hkdf(this.ck, ikm, 2);
        this.ck = outputs[0];
        this.cipher.initializeKey(outputs[1]);
    }

    encryptAndHash(plaintext: Uint8Array): Uint8Array {
        const ct = this.cipher.encryptWithAd(this.h, plaintext);
        this.mixHash(ct);
        return ct;
    }

    decryptAndHash(ciphertext: Uint8Array): Uint8Array {
        const pt = this.cipher.decryptWithAd(this.h, ciphertext);
        this.mixHash(ciphertext);
        return pt;
    }

    split(): [CipherState, CipherState] {
        const outputs = hkdf(this.ck, new Uint8Array(0), 2);
        const c1 = new CipherState();
        c1.initializeKey(outputs[0]);
        const c2 = new CipherState();
        c2.initializeKey(outputs[1]);
        return [c1, c2];
    }
}

// ---------------------------------------------------------------------------
// HandshakeState — 仅 NK
// ---------------------------------------------------------------------------

export type NoiseRole = "initiator" | "responder";

export class HandshakeState {
    private role: NoiseRole;
    private ss: SymmetricState;
    private sPriv: Uint8Array | null = null;
    private sPub: Uint8Array | null = null;
    private ePriv: Uint8Array | null = null;
    private ePub: Uint8Array | null = null;
    private rs: Uint8Array | null = null;      // 对端静态公钥
    private re: Uint8Array | null = null;      // 对端临时公钥
    private msgIndex = 0;
    private preMessageHashed = false;
    private splitDone = false;
    // NK 只有 2 条握手消息
    private readonly totalMessages = 2;

    constructor(role: NoiseRole, prologue: Uint8Array) {
        this.role = role;
        this.ss = new SymmetricState(NOISE_PROTOCOL_NAME);
        this.ss.mixHash(prologue);
    }

    /** initiator 用：预置 responder 静态公钥 */
    setRemoteStatic(pub: Uint8Array): void {
        if (pub.length !== 32) throw new Error("Noise: remote static must be 32 bytes");
        this.rs = pub;
    }

    /** responder 用：设置自身静态密钥对 */
    setLocalStatic(priv: Uint8Array, pub: Uint8Array): void {
        this.sPriv = priv;
        this.sPub = pub;
    }

    getLocalStaticPublic(): Uint8Array | null {
        return this.sPub;
    }

    /**
     * NK 的 pre-message 是 `<- s`：responder 静态公钥必须在处理任何消息前混入 h。
     * 双方都混入 responder 的静态公钥（initiator 用 rs，responder 用自己的 s）。
     * 漏掉这一步会导致对端 MAC 校验失败。
     */
    private applyPreMessages(): void {
        if (this.preMessageHashed) return;
        if (this.role === "initiator") {
            if (this.rs == null) throw new Error("Noise NK: remote static not set before handshake");
            this.ss.mixHash(this.rs);
        } else {
            if (this.sPub == null) throw new Error("Noise NK: local static not set before handshake");
            this.ss.mixHash(this.sPub);
        }
        this.preMessageHashed = true;
    }

    getHandshakeHash(): Uint8Array {
        return this.ss.h.slice();
    }

    isComplete(): boolean {
        return this.msgIndex >= this.totalMessages;
    }

    /**
     * 写出下一条握手消息。
     * @param payload 业务载荷（NK 一期为空）
     */
    writeMessage(payload?: Uint8Array): Uint8Array {
        this.applyPreMessages();
        const parts: Uint8Array[] = [];
        const pl = payload || new Uint8Array(0);

        if (this.msgIndex === 0) {
            // -> e, es   （initiator）
            if (this.role !== "initiator") throw new Error("Noise NK: msg0 must be initiator");
            if (this.rs == null) throw new Error("Noise NK: remote static not set");
            this.ePriv = randomScalar();
            this.ePub = x25519PublicKey(this.ePriv);
            parts.push(this.ePub);
            this.ss.mixHash(this.ePub);
            this.ss.mixKey(x25519(this.ePriv, this.rs));
        } else if (this.msgIndex === 1) {
            // <- e, ee   （responder）
            if (this.role !== "responder") throw new Error("Noise NK: msg1 must be responder");
            if (this.sPriv == null) throw new Error("Noise NK: local static not set");
            if (this.re == null) throw new Error("Noise NK: remote ephemeral not set");
            this.ePriv = randomScalar();
            this.ePub = x25519PublicKey(this.ePriv);
            parts.push(this.ePub);
            this.ss.mixHash(this.ePub);
            this.ss.mixKey(x25519(this.ePriv, this.re));
        } else {
            throw new Error("Noise NK: unexpected writeMessage at index " + this.msgIndex);
        }

        parts.push(this.ss.encryptAndHash(pl));
        this.msgIndex += 1;
        return concat(...parts);
    }

    /**
     * 读入握手消息。
     * @returns 解密后的业务载荷
     */
    readMessage(message: Uint8Array): Uint8Array {
        this.applyPreMessages();
        let off = 0;

        if (this.msgIndex === 0) {
            // initiator 读 responder 的第一条不可能；responder 读 initiator 的 msg0
            if (this.role !== "responder") throw new Error("Noise NK: msg0 must be read by responder");
            if (this.sPriv == null) throw new Error("Noise NK: local static not set");
            if (message.length < 32) throw new Error("Noise NK: msg0 too short");
            this.re = message.slice(0, 32);
            off = 32;
            this.ss.mixHash(this.re);
            this.ss.mixKey(x25519(this.sPriv, this.re));
        } else if (this.msgIndex === 1) {
            // initiator 读 responder 的 msg1
            if (this.role !== "initiator") throw new Error("Noise NK: msg1 must be read by initiator");
            if (this.ePriv == null) throw new Error("Noise NK: local ephemeral not set");
            if (message.length < 32) throw new Error("Noise NK: msg1 too short");
            this.re = message.slice(0, 32);
            off = 32;
            this.ss.mixHash(this.re);
            this.ss.mixKey(x25519(this.ePriv, this.re));
        } else {
            throw new Error("Noise NK: unexpected readMessage at index " + this.msgIndex);
        }

        const ct = message.slice(off);
        const pt = this.ss.decryptAndHash(ct);
        this.msgIndex += 1;
        return pt;
    }

    /**
     * 拆分出传输用的两个 CipherState。
     * initiator: [send, recv]；responder: [recv, send]（规范定义 c1 为发起方向）
     */
    split(): { send: CipherState; recv: CipherState } {
        if (this.splitDone) throw new Error("Noise NK: already split");
        if (!this.isComplete()) throw new Error("Noise NK: handshake not complete");
        const [c1, c2] = this.ss.split();
        this.splitDone = true;
        if (this.role === "initiator") {
            return { send: c1, recv: c2 };
        }
        return { send: c2, recv: c1 };
    }
}

// ---------------------------------------------------------------------------
// Prologue 构造
// ---------------------------------------------------------------------------

/**
 * 按服务端接口文档 3.2 构造 prologue：
 *   "qing-kb-gateway-v1" || 0x00 || version(1) || 0x00 ||
 *   environment || 0x00 || component(1)
 */
export function buildPrologue(environment: "test" | "prod", component: 1 | 2): Uint8Array {
    const prefix = "qing-kb-gateway-v1";
    const env = environment;
    const bytes: number[] = [];
    for (let i = 0; i < prefix.length; i++) bytes.push(prefix.charCodeAt(i));
    bytes.push(0x00);
    bytes.push(0x01);           // version
    bytes.push(0x00);
    for (let i = 0; i < env.length; i++) bytes.push(env.charCodeAt(i));
    bytes.push(0x00);
    bytes.push(component);
    return new Uint8Array(bytes);
}

export { bytesToHex, hexToBytes };
