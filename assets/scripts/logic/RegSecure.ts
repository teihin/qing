/**
 * 注册安全通道客户端（WS + ECDH + AES-GCM + 设备签名 + PoW）。
 *
 * 服务端：XuanManager internal/regsecure。
 * 协议：hello(明文) -> hello_ack(签名) -> auth(HMAC+设备签名) -> ready -> 加密注册帧。
 *
 * 说明：
 * - 浏览器/Node 用 WebCrypto；Cocos 原生没有 WebCrypto 时走 window.QingRegDevice 原生桥。
 * - 设备私钥优先放原生 Keystore/Secure Enclave；Web 端退回 localStorage JWK（仅提高成本）。
 * - 服务端公钥必须内置（GameDef.REG_SERVER_PUBKEY）；为空时开发期 TOFU 拉取并缓存。
 */
import { REG_WS_URL, REG_SERVER_PUBKEY } from "../common/GameDef";
import { getDebugBuildSecret } from "./RegDebugSecret";

export interface RegSecureForm {
    nickname: string;
    loginName: string;
    password: string;
    avatarIndex: string;
    antiTheftEnabled: boolean;
    deviceId?: string;
    devicePlatform?: string;
    deviceVersion?: number;
}

export interface RegSecureCaptcha {
    captchaId: string;
    captchaOffset: number;
    captchaElapsed: number;
    captchaTrack: number[];
}

export interface RegSecureResult {
    ok: boolean;
    data?: any;
    error?: { code: string; message: string };
    networkError?: boolean;
}

interface DeviceSigner {
    publicKeyB64: string;
    sign(message: string): Promise<string>;
}

// 必须与服务端 regsecure.Version 一致：握手、auth 与数据帧头共用该值。
const PROTOCOL_VERSION = 3;
const FRAME_MAGIC = 0x51;
const FRAME_HEADER_LEN = 22;
const SESSION_TIMEOUT_MS = 25000;
// 客户端构建号：握手 hello.build 与 proof 原文都用它，必须与注册保持一致。
const BUILD_VERSION = "8.0.0";
const DEVICE_JWK_KEY = "qing_reg_device_jwk_v1";
const DEVICE_HEX_KEY = "qing_reg_device_hex_v1";
const TOFU_KEY = "qing_reg_server_pub_v1";

function hasSubtle(): boolean {
    return typeof crypto !== "undefined" && (crypto as any).subtle != null;
}

function utf8(value: string): Uint8Array {
    if (typeof TextEncoder !== "undefined") {
        return new TextEncoder().encode(value);
    }
    const out: number[] = [];
    for (let i = 0; i < value.length; i++) {
        let code = value.charCodeAt(i);
        if (code < 0x80) out.push(code);
        else if (code < 0x800) out.push(0xC0 | (code >> 6), 0x80 | (code & 0x3F));
        else out.push(0xE0 | (code >> 12), 0x80 | ((code >> 6) & 0x3F), 0x80 | (code & 0x3F));
    }
    return new Uint8Array(out);
}

function concat(parts: Uint8Array[]): Uint8Array {
    let total = 0;
    for (let i = 0; i < parts.length; i++) total += parts[i].length;
    const out = new Uint8Array(total);
    let offset = 0;
    for (let i = 0; i < parts.length; i++) {
        out.set(parts[i], offset);
        offset += parts[i].length;
    }
    return out;
}

function utf8Decode(bytes: Uint8Array): string {
    if (typeof TextDecoder !== "undefined") {
        return new TextDecoder().decode(bytes);
    }
    let out = "";
    for (let i = 0; i < bytes.length; i++) {
        const first = bytes[i];
        if (first < 0x80) {
            out += String.fromCharCode(first);
        } else if (first < 0xE0) {
            out += String.fromCharCode(((first & 0x1F) << 6) | (bytes[++i] & 0x3F));
        } else {
            out += String.fromCharCode(((first & 0x0F) << 12) | ((bytes[++i] & 0x3F) << 6) | (bytes[++i] & 0x3F));
        }
    }
    return out;
}

function b64encode(bytes: Uint8Array): string {
    const table = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    let out = "";
    for (let i = 0; i < bytes.length; i += 3) {
        const a = bytes[i];
        const b = i + 1 < bytes.length ? bytes[i + 1] : 0;
        const c = i + 2 < bytes.length ? bytes[i + 2] : 0;
        out += table[a >> 2];
        out += table[((a & 3) << 4) | (b >> 4)];
        out += i + 1 < bytes.length ? table[((b & 15) << 2) | (c >> 6)] : "=";
        out += i + 2 < bytes.length ? table[c & 63] : "=";
    }
    return out;
}

function b64decode(value: string): Uint8Array {
    const clean = value.replace(/[^A-Za-z0-9+/=]/g, "");
    const table = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    const out: number[] = [];
    for (let i = 0; i < clean.length; i += 4) {
        const a = table.indexOf(clean.charAt(i));
        const b = table.indexOf(clean.charAt(i + 1));
        const c = clean.charAt(i + 2) === "=" ? -1 : table.indexOf(clean.charAt(i + 2));
        const d = clean.charAt(i + 3) === "=" ? -1 : table.indexOf(clean.charAt(i + 3));
        out.push((a << 2) | (b >> 4));
        if (c >= 0) out.push(((b & 15) << 4) | (c >> 2));
        if (d >= 0) out.push(((c & 3) << 6) | d);
    }
    return new Uint8Array(out);
}

function randomBytes(length: number): Uint8Array {
    return secureRandomBytes(length);
}

function secureRandomBytes(length: number): Uint8Array {
    if (typeof crypto !== "undefined" && (crypto as any).getRandomValues != null) {
        const out = new Uint8Array(length);
        (crypto as any).getRandomValues(out);
        return out;
    }
    const bridge = typeof window !== "undefined" ? (window as any).QingRegDevice : null;
    if (bridge != null && typeof bridge.randomBytes === "function") {
        const hex = String(bridge.randomBytes(length * 2));
        if (hex.length === length * 2) return hexToBytes(hex);
    }
    try {
        if (typeof jsb !== "undefined" && jsb.reflection != null && typeof cc !== "undefined") {
            let hex = "";
            if (cc.sys.os === cc.sys.OS_ANDROID) {
                hex = jsb.reflection.callStaticMethod(
                    "org/cocos2dx/javascript/QingDeviceBridge", "RandomHex", "(I)Ljava/lang/String;", length);
            } else if (cc.sys.os === cc.sys.OS_IOS) {
                hex = (jsb.reflection.callStaticMethod as any)("QingDeviceBridge", "RandomHex:", length);
            }
            if (hex != null && hex.length === length * 2) return hexToBytes(hex);
        }
    } catch (error) {
        // fallthrough
    }
    throw new Error("当前客户端缺少安全随机数，请升级版本");
}

function randomHex(length: number): string {
    const bytes = randomBytes(length);
    let out = "";
    for (let i = 0; i < bytes.length; i++) out += (bytes[i] < 16 ? "0" : "") + bytes[i].toString(16);
    return out;
}

// ---------------------------------------------------------------- SHA-256（PoW 用）
const SHA_K = [
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2
];

function sha256Sync(input: Uint8Array): Uint8Array {
    const withPadding = new Uint8Array((((input.length + 9) >> 6) + 1) << 6);
    withPadding.set(input);
    withPadding[input.length] = 0x80;
    const bitLength = input.length * 8;
    const view = new DataView(withPadding.buffer);
    view.setUint32(withPadding.length - 8, Math.floor(bitLength / 0x100000000));
    view.setUint32(withPadding.length - 4, bitLength >>> 0);

    const h = [0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19];
    const w = new Array<number>(64);
    for (let offset = 0; offset < withPadding.length; offset += 64) {
        for (let i = 0; i < 16; i++) w[i] = view.getUint32(offset + i * 4);
        for (let i = 16; i < 64; i++) {
            const s0 = (w[i - 15] >>> 7 | w[i - 15] << 25) ^ (w[i - 15] >>> 18 | w[i - 15] << 14) ^ (w[i - 15] >>> 3);
            const s1 = (w[i - 2] >>> 17 | w[i - 2] << 15) ^ (w[i - 2] >>> 19 | w[i - 2] << 13) ^ (w[i - 2] >>> 10);
            w[i] = (w[i - 16] + s0 + w[i - 7] + s1) | 0;
        }
        let a = h[0], b = h[1], c = h[2], d = h[3], e = h[4], f = h[5], g = h[6], hh = h[7];
        for (let i = 0; i < 64; i++) {
            const s1 = (e >>> 6 | e << 26) ^ (e >>> 11 | e << 21) ^ (e >>> 25 | e << 7);
            const ch = (e & f) ^ (~e & g);
            const t1 = (hh + s1 + ch + SHA_K[i] + w[i]) | 0;
            const s0 = (a >>> 2 | a << 30) ^ (a >>> 13 | a << 19) ^ (a >>> 22 | a << 10);
            const maj = (a & b) ^ (a & c) ^ (b & c);
            const t2 = (s0 + maj) | 0;
            hh = g; g = f; f = e; e = (d + t1) | 0;
            d = c; c = b; b = a; a = (t1 + t2) | 0;
        }
        h[0] = (h[0] + a) | 0; h[1] = (h[1] + b) | 0; h[2] = (h[2] + c) | 0; h[3] = (h[3] + d) | 0;
        h[4] = (h[4] + e) | 0; h[5] = (h[5] + f) | 0; h[6] = (h[6] + g) | 0; h[7] = (h[7] + hh) | 0;
    }
    const out = new Uint8Array(32);
    const outView = new DataView(out.buffer);
    for (let i = 0; i < 8; i++) outView.setUint32(i * 4, h[i] >>> 0);
    return out;
}

function leadingZeroBits(bytes: Uint8Array): number {
    let bits = 0;
    for (let i = 0; i < bytes.length; i++) {
        const value = bytes[i];
        if (value === 0) { bits += 8; continue; }
        for (let mask = 0x80; mask > 0; mask >>= 1) {
            if ((value & mask) !== 0) return bits;
            bits++;
        }
    }
    return bits;
}

function solvePow(seed: string, difficulty: number): string {
    const prefix = utf8(seed);
    for (let i = 0; i < 0x7fffffff; i++) {
        const nonce = i.toString(16);
        if (leadingZeroBits(sha256Sync(concat([prefix, utf8(nonce)]))) >= difficulty) return nonce;
    }
    throw new Error("pow exhausted");
}

// ---------------------------------------------------------------- 密码学后端
// 浏览器/Node 用 WebCrypto；Cocos 原生没有 WebCrypto，用打包进 assets 的 noble 纯 JS 实现。
declare const QingRegCryptoLib: any;
function noble(): any {
    if (typeof QingRegCryptoLib !== "undefined" && QingRegCryptoLib != null) return QingRegCryptoLib;
    if (typeof window !== "undefined" && (window as any).QingRegCryptoLib != null) return (window as any).QingRegCryptoLib;
    if (typeof cc !== "undefined" && (cc as any).QingRegCryptoLib != null) return (cc as any).QingRegCryptoLib;
    return null;
}

function bytesToHex(bytes: Uint8Array): string {
    let out = "";
    for (let i = 0; i < bytes.length; i++) out += (bytes[i] < 16 ? "0" : "") + bytes[i].toString(16);
    return out;
}

function hexToBytes(value: string): Uint8Array {
    const out = new Uint8Array(value.length >> 1);
    for (let i = 0; i < out.length; i++) out[i] = parseInt(value.substr(i * 2, 2), 16);
    return out;
}

async function generateEcdh(): Promise<{ privateKey: any; publicB64: string }> {
    if (hasSubtle()) {
        const pair = await crypto.subtle.generateKey({ name: "ECDH", namedCurve: "P-256" }, false, ["deriveBits"]) as CryptoKeyPair;
        const raw = await crypto.subtle.exportKey("raw", pair.publicKey);
        return { privateKey: pair.privateKey, publicB64: b64encode(new Uint8Array(raw)) };
    }
    const lib = noble();
    if (lib == null) throw new Error("no crypto backend");
    let privateKey = secureRandomBytes(32);
    while (!lib.p256.utils.isValidPrivateKey(privateKey)) privateKey = secureRandomBytes(32);
    const publicKey = lib.p256.getPublicKey(privateKey, false);
    return { privateKey: privateKey, publicB64: b64encode(publicKey) };
}

async function deriveKeyBytes(privateKey: any, serverPubB64: string, salt: string): Promise<Uint8Array> {
    if (hasSubtle()) {
        const serverPub = await crypto.subtle.importKey(
            "raw", b64decode(serverPubB64), { name: "ECDH", namedCurve: "P-256" }, false, []);
        const shared = await crypto.subtle.deriveBits({ name: "ECDH", public: serverPub }, privateKey, 256);
        const hkdf = await crypto.subtle.importKey("raw", shared, "HKDF", false, ["deriveBits"]);
        const bits = await crypto.subtle.deriveBits(
            { name: "HKDF", hash: "SHA-256", salt: utf8(salt), info: utf8("qing/reg/v1") }, hkdf, 256);
        return new Uint8Array(bits);
    }
    const lib = noble();
    if (lib == null) throw new Error("no crypto backend");
    const sharedFull = lib.p256.getSharedSecret(privateKey, b64decode(serverPubB64), false);
    const shared = sharedFull.slice(1, 33);
    return lib.hkdf(lib.sha256, shared, utf8(salt), utf8("qing/reg/v1"), 32);
}

async function hmacWithKey(keyBytes: Uint8Array, message: Uint8Array): Promise<Uint8Array> {
    if (hasSubtle()) {
        const key = await crypto.subtle.importKey("raw", keyBytes, { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
        return new Uint8Array(await crypto.subtle.sign("HMAC", key, message));
    }
    const lib = noble();
    return lib.hmac(lib.sha256, keyBytes, message);
}

async function verifyServerSignature(pubB64: string, message: string, signatureB64: string): Promise<boolean> {
    try {
        if (hasSubtle()) {
            const key = await crypto.subtle.importKey(
                "raw", b64decode(pubB64), { name: "ECDSA", namedCurve: "P-256" }, false, ["verify"]);
            return await crypto.subtle.verify({ name: "ECDSA", hash: "SHA-256" }, key, b64decode(signatureB64), utf8(message));
        }
        const lib = noble();
        return lib.p256.verify(b64decode(signatureB64), lib.sha256(utf8(message)), b64decode(pubB64));
    } catch (error) {
        return false;
    }
}

async function sealWithKey(keyBytes: Uint8Array, iv: Uint8Array, aad: Uint8Array, plain: Uint8Array): Promise<Uint8Array> {
    if (hasSubtle()) {
        const key = await crypto.subtle.importKey("raw", keyBytes, { name: "AES-GCM", length: 256 }, false, ["encrypt", "decrypt"]);
        return new Uint8Array(await crypto.subtle.encrypt({ name: "AES-GCM", iv: iv, additionalData: aad, tagLength: 128 }, key, plain));
    }
    // noble 的 GCM 要求独立且对齐的缓冲：subarray 的 byteOffset 非 0 时会解错或抛错。
    return noble().gcm(Uint8Array.from(keyBytes), Uint8Array.from(iv), Uint8Array.from(aad))
        .encrypt(Uint8Array.from(plain));
}

async function openWithKey(keyBytes: Uint8Array, iv: Uint8Array, aad: Uint8Array, sealed: Uint8Array): Promise<Uint8Array> {
    if (hasSubtle()) {
        const key = await crypto.subtle.importKey("raw", keyBytes, { name: "AES-GCM", length: 256 }, false, ["encrypt", "decrypt"]);
        return new Uint8Array(await crypto.subtle.decrypt({ name: "AES-GCM", iv: iv, additionalData: aad, tagLength: 128 }, key, sealed));
    }
    return noble().gcm(Uint8Array.from(keyBytes), Uint8Array.from(iv), Uint8Array.from(aad))
        .decrypt(Uint8Array.from(sealed));
}

function writeU64(view: DataView, offset: number, value: number): void {
    const high = Math.floor(value / 0x100000000);
    view.setUint32(offset, high >>> 0);
    view.setUint32(offset + 4, value >>> 0);
}

function readU64(view: DataView, offset: number): number {
    return view.getUint32(offset) * 0x100000000 + view.getUint32(offset + 4);
}

function buildFrame(epoch: number, seq: number, ts: number, sealed: Uint8Array): Uint8Array {
    const header = new Uint8Array(FRAME_HEADER_LEN);
    const view = new DataView(header.buffer);
    header[0] = FRAME_MAGIC;
    header[1] = PROTOCOL_VERSION;
    view.setUint32(2, epoch);
    writeU64(view, 6, seq);
    writeU64(view, 14, ts);
    return concat([header, sealed]);
}

function parseFrame(frame: Uint8Array): { epoch: number; seq: number; ts: number; header: Uint8Array; body: Uint8Array } {
    if (frame.length < FRAME_HEADER_LEN + 16 || frame[0] !== FRAME_MAGIC || frame[1] !== PROTOCOL_VERSION) {
        throw new Error("bad frame");
    }
    const view = new DataView(frame.buffer, frame.byteOffset, frame.byteLength);
    return {
        epoch: view.getUint32(2),
        seq: readU64(view, 6),
        ts: readU64(view, 14),
        // 用 slice 复制成独立对齐的缓冲，避免 subarray 的 byteOffset 影响 AES-GCM 与读帧。
        header: frame.slice(0, FRAME_HEADER_LEN),
        body: frame.slice(FRAME_HEADER_LEN)
    };
}

async function loadDeviceSigner(): Promise<DeviceSigner> {
    const bridge = typeof window !== "undefined" ? (window as any).QingRegDevice : null;
    if (bridge != null && typeof bridge.getPublicKey === "function" && typeof bridge.sign === "function") {
        const publicKeyB64 = String(bridge.getPublicKey());
        return {
            publicKeyB64: publicKeyB64,
            sign: async (message: string) => String(await bridge.sign(message))
        };
    }

    const lib = noble();
    if (!hasSubtle() && lib != null) {
        let privateKey: Uint8Array = null;
        try {
            const saved = cc.sys.localStorage.getItem(DEVICE_HEX_KEY);
            if (saved != null && saved.length === 64) privateKey = hexToBytes(saved);
        } catch (error) {
            privateKey = null;
        }
        if (privateKey == null) {
            privateKey = secureRandomBytes(32);
            while (!lib.p256.utils.isValidPrivateKey(privateKey)) privateKey = secureRandomBytes(32);
            try { cc.sys.localStorage.setItem(DEVICE_HEX_KEY, bytesToHex(privateKey)); } catch (error) { /* ignore */ }
        }
        const publicKey = lib.p256.getPublicKey(privateKey, false);
        return {
            publicKeyB64: b64encode(publicKey),
            sign: async (message: string) => b64encode(lib.p256.sign(lib.sha256(utf8(message)), privateKey).toCompactRawBytes())
        };
    }

    if (!hasSubtle()) {
        throw new Error("当前客户端不支持安全注册，请升级版本");
    }
    let jwk: any = null;
    try {
        const raw = cc.sys.localStorage.getItem(DEVICE_JWK_KEY);
        if (raw != null && raw !== "") jwk = JSON.parse(raw);
    } catch (error) {
        jwk = null;
    }
    const cleanJwk = (value: any): any => {
        const copy = JSON.parse(JSON.stringify(value));
        delete copy.ext;
        delete copy.key_ops;
        return copy;
    };
    let pair: any;
    if (jwk != null) {
        pair = {
            privateKey: await crypto.subtle.importKey("jwk", cleanJwk(jwk.privateKey), { name: "ECDSA", namedCurve: "P-256" }, false, ["sign"]),
            // 公钥必须可导出：注册时要 exportKey("raw") 取未压缩点；私钥仍不可导出。
            publicKey: await crypto.subtle.importKey("jwk", cleanJwk(jwk.publicKey), { name: "ECDSA", namedCurve: "P-256" }, true, ["verify"])
        };
    } else {
        pair = await crypto.subtle.generateKey({ name: "ECDSA", namedCurve: "P-256" }, true, ["sign", "verify"]);
        try {
            const exportPair = {
                privateKey: await crypto.subtle.exportKey("jwk", pair.privateKey),
                publicKey: await crypto.subtle.exportKey("jwk", pair.publicKey)
            };
            cc.sys.localStorage.setItem(DEVICE_JWK_KEY, JSON.stringify(exportPair));
        } catch (error) {
            // 忽略持久化失败：本次仍可注册，只是下次会生成新设备密钥。
        }
    }
    const rawPublic = await crypto.subtle.exportKey("raw", pair.publicKey);
    return {
        publicKeyB64: b64encode(new Uint8Array(rawPublic)),
        sign: async (message: string) => {
            const signature = await crypto.subtle.sign({ name: "ECDSA", hash: "SHA-256" }, pair.privateKey, utf8(message));
            return b64encode(new Uint8Array(signature));
        }
    };
}

function resolveServerPublicKey(done: (value: string) => void, failed: () => void): void {
    if (REG_SERVER_PUBKEY != null && REG_SERVER_PUBKEY !== "") {
        done(REG_SERVER_PUBKEY);
        return;
    }
    try {
        const cached = cc.sys.localStorage.getItem(TOFU_KEY);
        if (cached != null && cached !== "") {
            done(cached);
            return;
        }
    } catch (error) {
        // 继续走网络拉取
    }
    const request = new XMLHttpRequest();
    request.onreadystatechange = () => {
        if (request.readyState !== 4) return;
        try {
            const parsed = JSON.parse(request.responseText);
            const value = parsed != null && parsed.data != null ? String(parsed.data.pubkey || "") : "";
            if (value !== "") {
                cc.sys.localStorage.setItem(TOFU_KEY, value);
                done(value);
                return;
            }
        } catch (error) {
            // fallthrough
        }
        failed();
    };
    request.onerror = failed;
    request.ontimeout = failed;
    request.open("GET", REG_WS_URL.replace(/^ws/, "http").replace(/\/api\/game\/reg-ws$/, "/api/game/reg-server-key"), true);
    request.timeout = 8000;
    request.send();
}

async function loadAndroidAttestation(challenge: string): Promise<string> {
    if (typeof cc === "undefined" || cc.sys == null || cc.sys.os !== cc.sys.OS_ANDROID) {
        return "";
    }
    if (typeof jsb === "undefined" || jsb.reflection == null) {
        return "";
    }
    try {
        const raw = (jsb.reflection.callStaticMethod as any)(
            "org/cocos2dx/javascript/QingDeviceBridge",
            "GenerateAttestation",
            "(Ljava/lang/String;)Ljava/lang/String;",
            challenge);
        return raw == null ? "" : String(raw);
    } catch (error) {
        return "";
    }
}

// 原生注册核心：存在时优先走它（协议、KDF、client_secret 都在原生）。
function nativeBridge(): any {
    if (typeof jsb === "undefined" || jsb.reflection == null) {
        return null;
    }
    return jsb.reflection;
}

/**
 * 生成 hello.proof：构建密钥留在原生（Android JNI / iOS ObjC++），
 * JS 只传参与收结果，脚本里不出现 secret，复刻客户端无法凭空算出证明。
 * 原文与服务端 CanonicalClientProof 一致：build|platform|deviceId|devicePub|cnonce|cpub。
 */

// ---------------------------------------------------------------- 本地调试证明
//
// 网页版（localhost）拿不到原生构建密钥，服务端 v3 会拒绝 hello.proof。
// 为了让本地能跑完整注册/改密，这里允许通过两种途径注入调试密钥：
//   1. window.__REG_DEBUG_SECRET__（运行时手动注入，最轻）；
//   2. RegDebugSecret.ts（tools/extract_reg_secret.py 生成，构建时会被删除）。
//
// 三重保护：
//   - 仅 localhost / 127.0.0.1 / file: 生效，任何线上域名一律失效；
//   - tools/strip_web_gateway.py 在发布构建时删除 RegDebugSecret.ts 并清空本段；
//   - .gitignore 忽略该文件，密钥不进仓库。
//
// 这样即使代码被误打进发布包，线上域名下这条路径也不会启用。

/** 当前是否本地调试环境（只认本机地址）。 */
function isLocalDebugHost(): boolean {
    try {
        if (typeof window === "undefined" || window.location == null) {
            // Cocos 预览器跑在 localhost 的 iframe 里，location 一定存在；
            // 原生环境没有 window.location，不进入调试分支。
            return false;
        }
        const host = String(window.location.hostname || "").toLowerCase();
        const proto = String(window.location.protocol || "").toLowerCase();
        if (proto === "file:") return true;
        return host === "localhost" || host === "127.0.0.1" || host === "[::1]" || host === "";
    } catch (error) {
        return false;
    }
}

/** 取本地调试用的构建密钥（hex）；不可用时返回空串。 */
function debugBuildSecretHex(): string {
    if (!isLocalDebugHost()) {
        return "";
    }
    try {
        const injected = typeof window !== "undefined" ? (window as any).__REG_DEBUG_SECRET__ : null;
        if (injected != null && String(injected).length === 64) {
            return String(injected).toLowerCase();
        }
    } catch (error) {
        return "";
    }
    // 本地生成的文件：strip 之后函数仍存在，只是返回空串，
    // 因此静态 import 在发布包里也是安全的。
    try {
        const value = String(getDebugBuildSecret() || "");
        if (value.length === 64) return value.toLowerCase();
    } catch (error) {
        return "";
    }
    return "";
}

/**
 * 用调试密钥算 v3 客户端证明（HMAC-SHA256）。
 * 原文必须与服务端 CanonicalClientProofV3 逐字节一致：
 *   qing-reg-proof-v3|salt|build|platform|deviceId|devicePub|cnonce|cpub
 */
async function computeClientProofDebug(salt: string, build: string, platform: string,
                                       deviceId: string, devicePub: string,
                                       cnonce: string, cpub: string): Promise<string> {
    const secretHex = debugBuildSecretHex();
    if (secretHex === "") return "";
    const canonical = "qing-reg-proof-v3|" + salt + "|" + build + "|" + platform + "|" +
        deviceId + "|" + devicePub + "|" + cnonce + "|" + cpub;
    try {
        const mac = await hmacWithKey(hexToBytes(secretHex), utf8(canonical));
        return b64encode(new Uint8Array(mac));
    } catch (error) {
        return "";
    }
}

function computeClientProof(salt: string, build: string, platform: string, deviceId: string,
                            devicePub: string, cnonce: string, cpub: string): string {
    if (typeof jsb === "undefined" || jsb.reflection == null || typeof cc === "undefined") {
        return "";
    }
    try {
        if (cc.sys.os === cc.sys.OS_ANDROID) {
            const value = (jsb.reflection.callStaticMethod as any)(
                "org/cocos2dx/javascript/QingRegBridge", "Proof",
                "(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;",
                salt, build, platform, deviceId, devicePub, cnonce, cpub);
            return value == null ? "" : String(value);
        }
        if (cc.sys.os === cc.sys.OS_IOS) {
            const value = (jsb.reflection.callStaticMethod as any)(
                "QingRegBridge", "proof:build:platform:deviceId:devicePub:cnonce:cpub:",
                salt, build, platform, deviceId, devicePub, cnonce, cpub);
            return value == null ? "" : String(value);
        }
    } catch (error) {
        return "";
    }
    return "";
}

/** 当前平台是否真能出证明，用于给服务端强制模式做兼容判断。 */
function clientProofAvailable(): boolean {
    return computeClientProof("", "", "", "", "", "", "").length > 0;
}

/**
 * 读取 APK 签名证书摘要（安卓）。改包必然重签，摘要必然变化，
 * 因此服务端可以用白名单把它变成硬约束，而不是仅靠客户端自检。
 */
function clientSignature(): string {
    if (typeof jsb === "undefined" || jsb.reflection == null || typeof cc === "undefined") {
        return "";
    }
    try {
        if (cc.sys.os === cc.sys.OS_ANDROID) {
            const value = (jsb.reflection.callStaticMethod as any)(
                "org/cocos2dx/javascript/QingGuard", "signatureSha256", "()Ljava/lang/String;");
            return value == null ? "" : String(value);
        }
    } catch (error) {
        return "";
    }
    return "";
}

/** 客户端环境自检：返回空串表示正常，否则是风险标记（debugger/tracer/hook）。 */
function clientRuntimeRisk(): string {
    if (typeof jsb === "undefined" || jsb.reflection == null || typeof cc === "undefined") {
        return "";
    }
    try {
        if (cc.sys.os === cc.sys.OS_ANDROID) {
            const value = (jsb.reflection.callStaticMethod as any)(
                "org/cocos2dx/javascript/QingGuard", "runtimeCheck", "()Ljava/lang/String;");
            return value == null ? "" : String(value);
        }
    } catch (error) {
        return "";
    }
    return "";
}

/**
 * 多因子设备指纹（安卓）。只作服务端风控信号，不用作配额主键：
 * 系统升级会改变部分字段，拿来当主键会让配额被意外重置。
 */
function clientHardwareFingerprint(): string {
    if (typeof jsb === "undefined" || jsb.reflection == null || typeof cc === "undefined") {
        return "";
    }
    try {
        if (cc.sys.os === cc.sys.OS_ANDROID) {
            const value = (jsb.reflection.callStaticMethod as any)(
                "org/cocos2dx/javascript/QingGuard", "hardwareFingerprint", "()Ljava/lang/String;");
            return value == null ? "" : String(value);
        }
    } catch (error) {
        return "";
    }
    return "";
}

// 临时开关：原生通道修复期间回退 JS 路径，保证注册可用。
const NATIVE_REG_DISABLED = false;
// 原生 Hello 返回内容先做 JSON 校验与清理，防止 JNI 返回尾部 NUL/空串等异常直接发给服务器。
export function normalizeNativeHello(raw: string): string {
    if (raw == null) return "";
    let text = String(raw).replace(/^\uFEFF/, "").replace(/\u0000+$/g, "").trim();
    try {
        const parsed = JSON.parse(text);
        if (parsed != null && parsed.kind === "hello" && typeof parsed.cpub === "string" && parsed.cpub.length > 0) {
            return text;
        }
    } catch (error) { /* fall through */ }
    console.log("[安全通道] 原生 Hello 非合法 JSON: len=" + String(raw).length +
        " head=" + text.substring(0, 24).replace(/[^ -~]/g, "?"));
    return "";
}



function normalizeTrack(value: any): number[] {
    if (!value || typeof value.length !== "number") {
        return [];
    }
    const out: number[] = [];
    for (let i = 0; i < value.length; i++) {
        const n = Number(value[i]);
        out.push(isFinite(n) ? n : 0);
    }
    return out;
}

function nativeRegisterAvailable(): boolean {
    if (NATIVE_REG_DISABLED) {
        return false;
    }
    if (typeof cc === "undefined" || cc.sys == null || !cc.sys.isNative) {
        return false;
    }
    if (nativeBridge() == null) {
        return false;
    }
    try {
        if (cc.sys.os === cc.sys.OS_ANDROID) {
            return (jsb.reflection.callStaticMethod as any)(
                "org/cocos2dx/javascript/QingRegBridge", "Ready", "()Z") === true;
        }
        if (cc.sys.os === cc.sys.OS_IOS) {
            return Number((jsb.reflection.callStaticMethod as any)("QingRegBridge", "ready")) === 1;
        }
    } catch (error) {
        return false;
    }
    return false;
}

export default class RegSecureClient {
    static register(form: RegSecureForm, captcha: RegSecureCaptcha | null, callback: (result: RegSecureResult) => void): void {
        let finished = false;
        const finish = (result: RegSecureResult) => {
            if (finished) return;
            finished = true;
            callback(result);
        };

        if (!hasSubtle() && noble() == null && (typeof window === "undefined" || (window as any).QingRegDevice == null)) {
            finish({ ok: false, error: { code: "CLIENT_UNSUPPORTED", message: "当前客户端不支持安全注册，请升级版本" } });
            return;
        }

        resolveServerPublicKey((serverPub) => {
            if (nativeRegisterAvailable()) {
                this.runNative(form, captcha, serverPub, finish);
            } else {
                this.run(form, captcha, serverPub, finish);
            }
        }, () => finish({ ok: false, networkError: true, error: { code: "SERVER_KEY_UNAVAILABLE", message: "无法连接注册服务器" } }));
    }

    // 原生路径：JS 只负责收发，密钥与协议在原生。
    private static runNative(form: RegSecureForm, captcha: RegSecureCaptcha | null, serverPub: string, finish: (result: RegSecureResult) => void): void {
        const iosSelectors: any = {
            Hello: "hello:deviceId:platform:build:",
            Ack: "ack:account:",
            Seal: "seal:",
            Open: "open:",
            Reset: "resetSession",
            Ready: "ready",
        };
        const call = (method: string, signature: string, ...args: any[]): string => {
            try {
                if (cc.sys.os === cc.sys.OS_ANDROID) {
                    const value = (jsb.reflection.callStaticMethod as any)(
                        "org/cocos2dx/javascript/QingRegBridge", method, signature, ...args);
                    return value == null ? "" : String(value);
                }
                const selector = iosSelectors[method] || method;
                const value = (jsb.reflection.callStaticMethod as any)("QingRegBridge", selector, ...args);
                return value == null ? "" : String(value);
            } catch (error) {
                return "";
            }
        };

        let socket: WebSocket = null;
        let closed = false;
        let platform = cc.sys.os === cc.sys.OS_IOS ? "ios" : "android";
        const fail = (code: string, message: string) => {
            if (closed) return;
            closed = true;
            if (socket != null) {
                try { socket.close(); } catch (error) { /* ignore */ }
            }
            call("Reset", "()V");
            finish({ ok: false, error: { code: code, message: message } });
        };

        const rawHello = call("Hello", "(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;",
            serverPub, form.deviceId == null ? "" : form.deviceId, platform, "8.0.0");
        const hello = normalizeNativeHello(rawHello);
        if (hello === "") {
            // 原生未注入 client_secret、设备密钥不可用或返回值非法：退回 JS 路径，保证玩家能注册。
            this.run(form, captcha, serverPub, finish);
            return;
        }

        socket = new WebSocket(REG_WS_URL);
        socket.binaryType = "arraybuffer";
        socket.onopen = () => socket.send(hello);
        socket.onerror = () => fail("NETWORK", "无法连接注册服务器，请检查网络后重试");
        socket.onclose = () => {
            if (!closed) fail("DISCONNECTED", "注册连接已断开，请重试");
        };
        socket.onmessage = (event: MessageEvent) => {
            if (typeof event.data === "string") {
                const message = JSON.parse(event.data);
                if (message.kind === "hello_ack") {
                    const auth = call("Ack", "(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;", event.data, form.loginName);
                    if (auth === "") {
                        fail("native_ack_failed", "设备验证失败，请重试");
                        return;
                    }
                    socket.send(auth);
                    return;
                }
                if (message.kind === "ready") {
                    const payload: any = {
                        loginName: form.loginName,
                        nickname: form.nickname,
                        password: form.password,
                        avatarIndex: form.avatarIndex,
                        antiTheftEnabled: form.antiTheftEnabled,
                        deviceId: form.deviceId,
                        devicePlatform: platform,
                        deviceVersion: form.deviceVersion,
                        powNonce: "",
                    };
                    if (captcha != null) {
                        payload.captchaId = captcha.captchaId;
                        payload.captchaOffset = captcha.captchaOffset;
                        payload.captchaElapsed = captcha.captchaElapsed;
                        payload.captchaTrack = normalizeTrack(captcha.captchaTrack);
                    }
                    const frame = call("Seal", "(Ljava/lang/String;)Ljava/lang/String;", JSON.stringify(payload));
                    if (frame === "") {
                        fail("native_seal_failed", "注册失败，请稍后再试");
                        return;
                    }
                    socket.send(frame);
                }
                return;
            }
            const bytes = new Uint8Array(event.data as ArrayBuffer);
            let hex = "";
            for (let i = 0; i < bytes.length; i++) {
                hex += (bytes[i] < 16 ? "0" : "") + bytes[i].toString(16);
            }
            const result = call("Open", "(Ljava/lang/String;)Ljava/lang/String;", hex);
            if (result === "") {
                fail("native_open_failed", "注册结果解析失败");
                return;
            }
            const parsed = JSON.parse(result);
            if (closed) return;
            closed = true;
            try { socket.close(); } catch (error) { /* ignore */ }
            call("Reset", "()V");
            if (parsed != null && parsed.ok === true) {
                finish({ ok: true, data: parsed.data });
            } else {
                const error = parsed != null ? parsed.error : null;
                finish({
                    ok: false,
                    error: {
                        code: error != null ? String(error.code) : "REGISTRATION_FAILED",
                        message: error != null ? String(error.message) : "注册失败，请稍后再试"
                    }
                });
            }
        };
    }

    private static run(form: RegSecureForm, captcha: RegSecureCaptcha | null, serverPub: string, finish: (result: RegSecureResult) => void): void {
        let socket: WebSocket = null;
        let closed = false;
        let keyBytes: Uint8Array = null;
        let sid = "";
        let cnonce = "";
        let snonce = "";
        let challenge = "";
        let powSeed = "";
        let powDiff = 0;
        let epoch = 1;
        let sendSeq = 0;
        let recvSeq = 0;
        let device: DeviceSigner = null;
        let ecdhPrivate: any = null;
        let powNonce = "";
        let clockOffset = 0;
        let cpubB64 = "";
        let platform = "web";

        const close = () => {
            if (socket != null) {
                try { socket.close(); } catch (error) { /* ignore */ }
                socket = null;
            }
        };
        const fail = (code: string, message: string, networkError?: boolean) => {
            if (closed) return;
            closed = true;
            close();
            finish({ ok: false, error: { code: code, message: message }, networkError: networkError === true });
        };
        const finishOk = (data: any) => {
            if (closed) return;
            closed = true;
            close();
            finish({ ok: true, data: data });
        };

        const timer = setTimeout(() => fail("TIMEOUT", "注册超时，请检查网络后重试", true), SESSION_TIMEOUT_MS);
        const clearTimer = () => {
            if (timer != null) clearTimeout(timer);
        };

        const sendSealed = async (payload: any) => {
            sendSeq++;
            const ts = Math.floor(Date.now() / 1000) + clockOffset;
            const header = new Uint8Array(FRAME_HEADER_LEN);
            const view = new DataView(header.buffer);
            header[0] = FRAME_MAGIC;
            header[1] = PROTOCOL_VERSION;
            view.setUint32(2, epoch);
            writeU64(view, 6, sendSeq);
            writeU64(view, 14, ts);
            const iv = header.subarray(2, 14);
            const sealed = await sealWithKey(keyBytes, iv, header, utf8(JSON.stringify(payload)));
            socket.send(buildFrame(epoch, sendSeq, ts, sealed));
        };

        const onBinary = async (buffer: ArrayBuffer) => {
            try {
                const parsed = parseFrame(new Uint8Array(buffer));
                if (parsed.seq <= recvSeq) return fail("REPLAY", "网络异常，请重试", true);
                recvSeq = parsed.seq;
                const iv = parsed.header.subarray(2, 14);
                const plain = await openWithKey(keyBytes, iv, parsed.header, parsed.body);
                const result = JSON.parse(utf8Decode(plain));
                clearTimer();
                if (result != null && result.ok === true) {
                    finishOk(result.data);
                } else {
                    const error = result != null && result.error != null ? result.error : null;
                    fail(error != null ? String(error.code) : "REGISTRATION_FAILED",
                        error != null ? String(error.message) : "注册失败，请稍后再试");
                }
            } catch (error) {
                const reason = error != null && (error as any).message != null ? String((error as any).message) : "unknown";
                // 只打错误类型，不含密钥与账号，便于在 logcat 定位解密/解析问题。
                console.error("[注册] 服务端回帧解析失败: " + reason);
                fail("BAD_FRAME", "注册响应解析失败，请重试", false);
            }
        };

        const onText = async (text: string) => {
            try {
                const message = JSON.parse(text);
                if (message.kind === "hello_ack") {
                    let signed = "qing-reg-srv|" + message.v + "|" + message.sid + "|" + message.snonce + "|" +
                        message.spub + "|" + message.time + "|" + message.challenge + "|" + message.pow_seed + "|" + message.pow_diff;
                    if (Number(message.v) >= 3) {
                        // v3 起服务端签名覆盖盐与过期时间，防止盐被替换后诱导客户端算出错误证明。
                        signed += "|" + String(message.salt == null ? "" : message.salt) + "|" +
                            String(message.salt_expire == null ? 0 : message.salt_expire);
                    }
                    if (!await verifyServerSignature(serverPub, signed, message.sig)) {
                        fail("SERVER_AUTH_FAILED", "服务器身份校验失败，请检查网络");
                        return;
                    }
                    keyBytes = await deriveKeyBytes(ecdhPrivate, message.spub, cnonce + message.snonce);
                    clockOffset = Number(message.time) - Math.floor(Date.now() / 1000);
                    sid = message.sid;
                    snonce = message.snonce;
                    challenge = message.challenge;
                    powSeed = message.pow_seed;
                    powDiff = message.pow_diff;
                    const account = form.loginName;
                    const t = Math.floor(Date.now() / 1000) + clockOffset;
                    const attest = await loadAndroidAttestation(challenge);
                    const mac = await hmacWithKey(keyBytes,
                        utf8("qing-reg-auth|" + PROTOCOL_VERSION + "|" + sid + "|" + cnonce + "|" + snonce + "|" + account + "|" + t));
                    const deviceSig = await device.sign("qing-reg-dev|" + PROTOCOL_VERSION + "|" + sid + "|" + challenge + "|" + account + "|" + t);
                    // v3 客户端证明：必须用本次握手下发的盐，过后即失效。
                    const saltValue = message.salt == null ? "" : String(message.salt);
                    let proof = computeClientProof(saltValue, "8.0.0", platform,
                        form.deviceId == null ? "" : form.deviceId, device.publicKeyB64, cnonce, cpubB64);
                    if (proof === "") {
                        // 网页版没有原生桥：本地调试时用调试密钥算证明（仅 localhost 生效）。
                        proof = await computeClientProofDebug(saltValue, "8.0.0", platform,
                            form.deviceId == null ? "" : form.deviceId, device.publicKeyB64, cnonce, cpubB64);
                    }
                    if (proof === "") {
                        fail("CLIENT_UNSUPPORTED", "当前客户端无法生成注册证明，请升级版本");
                        return;
                    }
                    socket.send(JSON.stringify({
                        kind: "auth",
                        v: PROTOCOL_VERSION,
                        account: account,
                        t: t,
                        hmac: b64encode(new Uint8Array(mac)),
                        device_sig: deviceSig,
                        proof: proof,
                        attest: attest
                    }));
                    return;
                }
                if (message.kind === "ready") {
                    // 服务端构建证明已校验通过时（pow_required=false）注册帧不再要求 PoW，
                    // 不再在纯 JS 里白算几万次 SHA-256；仅未配密钥的环境才需要 PoW。
                    if (powNonce === "" && message.pow_required !== false) {
                        // 放在 ready 之后算：服务端给这一步 30 秒，低端机也不会被握手的 15 秒超时误杀。
                        await new Promise((resolve) => setTimeout(resolve, 30));
                        powNonce = solvePow(powSeed, powDiff);
                    }
                    const payload: any = {
                        loginName: form.loginName,
                        nickname: form.nickname,
                        password: form.password,
                        avatarIndex: form.avatarIndex,
                        antiTheftEnabled: form.antiTheftEnabled,
                        deviceId: form.deviceId,
                        devicePlatform: platform,
                        deviceVersion: form.deviceVersion,
                        powNonce: powNonce
                    };
                    if (captcha != null) {
                        payload.captchaId = captcha.captchaId;
                        payload.captchaOffset = captcha.captchaOffset;
                        payload.captchaElapsed = captcha.captchaElapsed;
                        payload.captchaTrack = normalizeTrack(captcha.captchaTrack);
                    }
                    await sendSealed(payload);
                }
            } catch (error) {
                fail("PROTOCOL_ERROR", "注册失败，请稍后再试");
            }
        };

        const start = async () => {
            try {
                // 环境自检：检测到调试器 / 注入框架时直接拒绝，不把协议暴露在可分析状态下。
                const risk = clientRuntimeRisk();
                if (risk !== "") {
                    console.error("[注册] 运行环境异常: " + risk);
                    fail("ENV_RISK", "当前运行环境存在风险，注册已中止", false);
                    return;
                }
                const ecdh = await generateEcdh();
                cpubB64 = ecdh.publicB64;
                ecdhPrivate = ecdh.privateKey;
                device = await loadDeviceSigner();
                platform = cc.sys.isNative ? (cc.sys.os === cc.sys.OS_IOS ? "ios" : "android") : "web";
                cnonce = randomHex(16);
                const url = REG_WS_URL;
                socket = new WebSocket(url);
                socket.binaryType = "arraybuffer";
                socket.onopen = () => {
                    const hello: any = {
                        kind: "hello",
                        v: PROTOCOL_VERSION,
                        cpub: cpubB64,
                        cnonce: cnonce,
                        platform: platform,
                        build: "8.0.0",
                        device_pub: device.publicKeyB64,
                        device_id: form.deviceId == null ? "" : form.deviceId
                    };
                    // v3：证明改用服务端在 hello_ack 下发的一次性盐，这里不再带 proof。
                    // 签名摘要供服务端比对白名单：改包重签后这里必然变化。
                    const signature = clientSignature();
                    if (signature !== "") {
                        hello.sig = signature;
                    }
                    // 多因子设备指纹：服务端用来识别「同一台机器换密钥反复注册」。
                    const fingerprint = clientHardwareFingerprint();
                    if (fingerprint !== "") {
                        hello.fp = fingerprint;
                    }
                    // 只打长度与平台，不含密钥内容，便于定位握手被拒。
                    console.log("[注册] hello v=" + hello.v +
                        " cpub=" + String(hello.cpub || "").length +
                        " device_pub=" + String(hello.device_pub || "").length +
                        " platform=" + String(hello.platform) +
                        " device_id=" + String(hello.device_id || "").length);
                    socket.send(JSON.stringify(hello));
                };
                // iOS(JSC) 与安卓(V8) 的 jsb WebSocket 交付类型不一致：可能给 ArrayBuffer，
                // 也可能给 TypedArray 甚至带 offset 的视图，这里统一归一化后再解析。
                const toArrayBuffer = (data: any): ArrayBuffer => {
                    if (data instanceof ArrayBuffer) return data;
                    if (data != null && data.buffer instanceof ArrayBuffer) {
                        return data.buffer.slice(data.byteOffset, data.byteOffset + data.byteLength);
                    }
                    if (data != null && typeof data.length === "number") {
                        return new Uint8Array(data).buffer;
                    }
                    return null;
                };
                socket.onmessage = (event: MessageEvent) => {
                    if (typeof event.data === "string") {
                        onText(event.data);
                        return;
                    }
                    const buffer = toArrayBuffer(event.data);
                    if (buffer == null) {
                        console.error("[注册] 无法识别的消息类型: " + Object.prototype.toString.call(event.data));
                        fail("PROTOCOL_ERROR", "注册响应格式不支持，请重试", false);
                        return;
                    }
                    onBinary(buffer);
                };
                socket.onerror = () => fail("NETWORK", "无法连接注册服务器，请检查网络后重试", true);
                socket.onclose = (event: CloseEvent) => {
                    if (!closed) fail("DISCONNECTED", "注册连接已断开，请重试", true);
                };
            } catch (error) {
                const raw = error != null && (error as any).message != null ? String((error as any).message) : "";
                const friendly = raw.indexOf("extractable") >= 0
                    ? "设备密钥读取失败，请清除应用数据后重试，或升级到最新版本"
                    : (raw !== "" ? raw : "当前客户端不支持安全注册");
                fail("CLIENT_UNSUPPORTED", friendly);
            }
        };

        start();
    }
}


// ============================================================================
// 通用安全通道（JS 路径）
//
// 与 RegSecureClient.run 共用同一套原语与握手协议，但把「业务载荷」解耦出来。
// 用途：改密（/pwd-ws）等不含注册字段的业务，避免各自实现握手导致协议漂移。
//
// 只在原生桥不可用时使用（网页版）；原生永远走 QingRegBridge。
// ============================================================================

export interface SecureChannelOptions {
    /** WebSocket 地址 */
    url: string;
    /** 业务账号：参与 auth 签名，服务端据此把会话与账号绑定 */
    account: string;
    /** 业务载荷工厂：ready 之后加密发送，powNonce 由通道填充 */
    buildPayload: () => any;
    /** 设备号，可空 */
    deviceId?: string;
    /** 服务端长期公钥（base64）；不传则按 RegSecure 的解析逻辑获取 */
    serverPub?: string;
    /**
     * 跳过 PoW。仅当服务端端点不校验 powNonce 时使用（如改密通道），
     * 否则白算 1-3 秒。注册通道必须保留 PoW。
     */
    skipPow?: boolean;
}

export interface SecureChannelResult {
    ok: boolean;
    data?: any;
    error?: { code: string; message: string };
}

/**
 * 打开一次安全通道、发送一帧、等一帧加密回包。
 * 失败一律返回 {ok:false}，不抛异常。
 */
export async function openSecureChannel(options: SecureChannelOptions): Promise<SecureChannelResult> {
    const fail = (code: string, message: string): SecureChannelResult => ({
        ok: false, error: { code: code, message: message },
    });

    const serverPub = options.serverPub || await new Promise<string>((resolve) => {
        resolveServerPublicKey((value) => resolve(value), () => resolve(""));
    });
    if (serverPub === "") {
        return fail("SERVER_KEY_UNAVAILABLE", "无法连接服务器，请检查网络后重试");
    }

    const risk = clientRuntimeRisk();
    if (risk !== "") {
        console.error("[安全通道] 运行环境异常: " + risk);
        return fail("ENV_RISK", "当前运行环境存在风险，操作已中止");
    }

    let device: DeviceSigner;
    let ecdh: { privateKey: any; publicB64: string };
    try {
        device = await loadDeviceSigner();
        ecdh = await generateEcdh();
    } catch (error) {
        return fail("CLIENT_ERROR", "客户端初始化失败，请重试");
    }

    const cnonce = randomHex(16);
    const cpubB64 = ecdh.publicB64;
    const platform = (typeof cc !== "undefined" && cc.sys != null && cc.sys.isNative)
        ? (cc.sys.os === cc.sys.OS_IOS ? "ios" : "android") : "web";

    return await new Promise<SecureChannelResult>((resolve) => {
        let socket: WebSocket = null;
        let settled = false;
        let keyBytes: Uint8Array = null;
        let clockOffset = 0;
        let sendSeq = 0;
        let recvSeq = 0;
        // PoW 参数由 hello_ack 下发，ready 阶段才需要用到。
        let powSeed = "";
        let powDiff = 0;
        const epoch = 1;

        const closeSocket = () => {
            if (socket != null) {
                try { socket.close(); } catch (error) { /* ignore */ }
                socket = null;
            }
        };
        const finish = (result: SecureChannelResult) => {
            if (settled) return;
            settled = true;
            closeSocket();
            if (timer != null) clearTimeout(timer);
            resolve(result);
        };
        const timer = setTimeout(() => finish(fail("TIMEOUT", "请求超时，请检查网络后重试")),
            SESSION_TIMEOUT_MS);

        const sendSealed = async (payload: any) => {
            sendSeq++;
            const ts = Math.floor(Date.now() / 1000) + clockOffset;
            const header = new Uint8Array(FRAME_HEADER_LEN);
            const view = new DataView(header.buffer);
            header[0] = FRAME_MAGIC;
            header[1] = PROTOCOL_VERSION;
            view.setUint32(2, epoch);
            writeU64(view, 6, sendSeq);
            writeU64(view, 14, ts);
            const iv = header.subarray(2, 14);
            const sealed = await sealWithKey(keyBytes, iv, header, utf8(JSON.stringify(payload)));
            socket.send(buildFrame(epoch, sendSeq, ts, sealed));
        };

        const toArrayBuffer = (data: any): ArrayBuffer => {
            if (data instanceof ArrayBuffer) return data;
            if (data != null && data.buffer instanceof ArrayBuffer) {
                return data.buffer.slice(data.byteOffset, data.byteOffset + data.byteLength);
            }
            if (data != null && typeof data.length === "number") {
                return new Uint8Array(data).buffer;
            }
            return null;
        };

        const onText = async (text: string) => {
            try {
                const message = JSON.parse(text);
                if (message.kind === "hello_ack") {
                    let signed = "qing-reg-srv|" + message.v + "|" + message.sid + "|" + message.snonce +
                        "|" + message.spub + "|" + message.time + "|" + message.challenge + "|" +
                        message.pow_seed + "|" + message.pow_diff;
                    if (Number(message.v) >= 3) {
                        signed += "|" + String(message.salt == null ? "" : message.salt) + "|" +
                            String(message.salt_expire == null ? 0 : message.salt_expire);
                    }
                    if (!await verifyServerSignature(serverPub, signed, message.sig)) {
                        finish(fail("SERVER_AUTH_FAILED", "服务器身份校验失败，请检查网络"));
                        return;
                    }
                    keyBytes = await deriveKeyBytes(ecdh.privateKey, message.spub,
                        cnonce + message.snonce);
                    clockOffset = Number(message.time) - Math.floor(Date.now() / 1000);
                    powSeed = String(message.pow_seed == null ? "" : message.pow_seed);
                    powDiff = Number(message.pow_diff == null ? 0 : message.pow_diff);

                    const sidValue = String(message.sid || "");
                    const snonceValue = String(message.snonce || "");
                    const challenge = String(message.challenge || "");
                    const t = Math.floor(Date.now() / 1000) + clockOffset;
                    const attest = await loadAndroidAttestation(challenge);
                    const mac = await hmacWithKey(keyBytes,
                        utf8("qing-reg-auth|" + PROTOCOL_VERSION + "|" + sidValue + "|" + cnonce + "|" +
                            snonceValue + "|" + options.account + "|" + t));
                    const deviceSig = await device.sign("qing-reg-dev|" + PROTOCOL_VERSION + "|" +
                        sidValue + "|" + challenge + "|" + options.account + "|" + t);
                    const saltValue = message.salt == null ? "" : String(message.salt);
                    let proof = computeClientProof(saltValue, BUILD_VERSION, platform,
                        options.deviceId == null ? "" : options.deviceId,
                        device.publicKeyB64, cnonce, cpubB64);
                    if (proof === "") {
                        // 本地调试兜底：只有 localhost 才可能拿到调试密钥。
                        proof = await computeClientProofDebug(saltValue, BUILD_VERSION, platform,
                            options.deviceId == null ? "" : options.deviceId,
                            device.publicKeyB64, cnonce, cpubB64);
                    }
                    if (proof === "") {
                        finish(fail("CLIENT_UNSUPPORTED", "当前客户端无法生成请求证明，请升级版本"));
                        return;
                    }
                    socket.send(JSON.stringify({
                        kind: "auth",
                        v: PROTOCOL_VERSION,
                        account: options.account,
                        t: t,
                        hmac: b64encode(new Uint8Array(mac)),
                        device_sig: deviceSig,
                        proof: proof,
                        attest: attest,
                    }));
                    return;
                }
                if (message.kind === "ready") {
                    const payload = options.buildPayload() || {};
                    if (powDiff > 0 && options.skipPow !== true) {
                        // 让出一帧再算：PoW 是同步循环，直接算会卡住界面，
                        // 而服务端给这一步 30 秒，低端机也不会被握手超时误杀。
                        await new Promise((resolve) => setTimeout(resolve, 30));
                        payload.powNonce = solvePow(powSeed, powDiff);
                    } else {
                        payload.powNonce = "";
                    }
                    await sendSealed(payload);
                }
            } catch (error) {
                finish(fail("PROTOCOL_ERROR", "请求失败，请稍后再试"));
            }
        };

        const onBinary = async (buffer: ArrayBuffer) => {
            try {
                const parsed = parseFrame(new Uint8Array(buffer));
                if (parsed.seq <= recvSeq) {
                    finish(fail("REPLAY", "网络异常，请重试"));
                    return;
                }
                recvSeq = parsed.seq;
                const iv = parsed.header.subarray(2, 14);
                const plain = await openWithKey(keyBytes, iv, parsed.header, parsed.body);
                const result = JSON.parse(utf8Decode(plain));
                if (result != null && result.ok === true) {
                    finish({ ok: true, data: result });
                } else {
                    const error = result != null && result.error != null ? result.error : null;
                    finish({
                        ok: false,
                        error: {
                            code: error != null && error.code != null ? String(error.code) : "FAILED",
                            message: error != null && error.message != null
                                ? String(error.message) : "请求失败，请稍后再试",
                        },
                    });
                }
            } catch (error) {
                const reason = error != null && (error as any).message != null
                    ? String((error as any).message) : "unknown";
                console.error("[安全通道] 回帧解析失败: " + reason);
                finish(fail("BAD_FRAME", "响应解析失败，请重试"));
            }
        };

        try {
            socket = new WebSocket(options.url);
        } catch (error) {
            finish(fail("CLIENT_ERROR", "无法建立连接，请重试"));
            return;
        }
        socket.binaryType = "arraybuffer";
        socket.onopen = () => {
            const hello: any = {
                kind: "hello",
                v: PROTOCOL_VERSION,
                cpub: cpubB64,
                cnonce: cnonce,
                platform: platform,
                build: BUILD_VERSION,
                device_pub: device.publicKeyB64,
                device_id: options.deviceId == null ? "" : options.deviceId,
            };
            const signature = clientSignature();
            if (signature !== "") hello.sig = signature;
            const fingerprint = clientHardwareFingerprint();
            if (fingerprint !== "") hello.fp = fingerprint;
            socket.send(JSON.stringify(hello));
        };
        socket.onmessage = (event: MessageEvent) => {
            if (typeof event.data === "string") {
                void onText(event.data);
                return;
            }
            const buffer = toArrayBuffer(event.data);
            if (buffer == null) {
                finish(fail("PROTOCOL_ERROR", "响应格式不支持，请重试"));
                return;
            }
            void onBinary(buffer);
        };
        socket.onerror = () => finish(fail("NETWORK", "无法连接服务器，请检查网络后重试"));
        socket.onclose = () => {
            if (!settled) finish(fail("DISCONNECTED", "连接已断开，请重试"));
        };
    });
}
