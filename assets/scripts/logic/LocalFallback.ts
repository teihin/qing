// 本地网页调试回退：仅在 localhost / 127.0.0.1 / file: 下生效。
// 发布构建的脱敏脚本会把本模块替换成只返回空值的壳，并删除密钥模块；
// 源码只在开发/本地预览中使用，不进原生发布包。

import { getDebugBuildSecret } from "./RegDebugSecret";
import { getLoginTicketDebugKey } from "./LoginTicketDebugKey";

declare const crypto: any;
declare const window: any;

function hexToBytes(value: string): Uint8Array {
    const out = new Uint8Array(value.length / 2);
    for (let i = 0; i < out.length; i++) out[i] = parseInt(value.substr(i * 2, 2), 16) & 0xff;
    return out;
}

function bytesToHex(bytes: Uint8Array): string {
    let s = "";
    for (let i = 0; i < bytes.length; i++) s += (bytes[i] < 16 ? "0" : "") + bytes[i].toString(16);
    return s;
}

function utf8(value: string): Uint8Array {
    return new TextEncoder().encode(value);
}

function b64encode(bytes: Uint8Array): string {
    let s = "";
    for (let i = 0; i < bytes.length; i++) s += String.fromCharCode(bytes[i]);
    return btoa(s);
}

async function hmacWithKey(keyBytes: Uint8Array, message: Uint8Array): Promise<Uint8Array> {
    const key = await crypto.subtle.importKey("raw", keyBytes, { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
    return new Uint8Array(await crypto.subtle.sign("HMAC", key, message));
}

function isLocalHost(): boolean {
    try {
        if (typeof window === "undefined" || window.location == null) return false;
        const host = String(window.location.hostname || "").toLowerCase();
        const proto = String(window.location.protocol || "").toLowerCase();
        if (proto === "file:") return true;
        return host === "localhost" || host === "127.0.0.1" || host === "[::1]" || host === "";
    } catch (error) { return false; }
}

function buildSecretHex(): string {
    if (!isLocalHost()) return "";
    try {
        const injected = typeof window !== "undefined" ? window.__REG_DEBUG_SECRET__ : null;
        if (injected != null && String(injected).length === 64) return String(injected).toLowerCase();
    } catch (error) { /* ignore */ }
    try {
        const value = String(getDebugBuildSecret() || "");
        if (value.length === 64) return value.toLowerCase();
    } catch (error) { /* ignore */ }
    return "";
}

function ticketDebugKeyHex(): string {
    if (!isLocalHost()) return "";
    try {
        const value = String(getLoginTicketDebugKey() || "");
        if (/^[0-9a-fA-F]{64}$/.test(value)) return value.toLowerCase();
    } catch (error) { /* ignore */ }
    return "";
}

export async function computeLocalProofFallback(salt: string, build: string, platform: string,
                                                deviceId: string, devicePub: string,
                                                cnonce: string, cpub: string): Promise<string> {
    const secretHex = buildSecretHex();
    if (secretHex === "") return "";
    const canonical = "qing-reg-proof-v3|" + salt + "|" + build + "|" + platform + "|" +
        deviceId + "|" + devicePub + "|" + cnonce + "|" + cpub;
    try {
        const mac = await hmacWithKey(hexToBytes(secretHex), utf8(canonical));
        return b64encode(new Uint8Array(mac));
    } catch (error) { return ""; }
}

export async function buildLocalTicketExtras(account: string): Promise<{ [key: string]: string }> {
    const keyHex = ticketDebugKeyHex();
    if (keyHex === "") return {};
    let nonce = "";
    try {
        if (typeof crypto !== "undefined" && crypto.getRandomValues != null) {
            const raw = new Uint8Array(16);
            crypto.getRandomValues(raw);
            nonce = bytesToHex(raw).toLowerCase();
        }
    } catch (error) { nonce = ""; }
    if (!/^[0-9a-f]{16,64}$/.test(nonce)) return {};
    try {
        const canonical = "xuan-login-ticket-debug-v1|" + String(account || "").trim().toLowerCase() + "|" + nonce;
        const mac = await hmacWithKey(hexToBytes(keyHex), utf8(canonical));
        return { debugNonce: nonce, debugProof: bytesToHex(new Uint8Array(mac)).toLowerCase() };
    } catch (error) { return {}; }
}

