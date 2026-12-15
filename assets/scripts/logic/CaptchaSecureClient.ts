/**
 * 注册滑动验证码的 WS 取码客户端：原生优先，网页/原生异常时走 JS 安全通道。
 */

import { REG_WS_URL, REG_SERVER_PUBKEY } from "../common/GameDef";
import { normalizeNativeHello, openSecureChannel } from "./RegSecure";

declare const jsb: any;
declare const cc: any;

const CAPTCHA_WS_URL = REG_WS_URL.replace(/\/reg-ws$/, "/captcha-ws");
const REQUEST_TIMEOUT_MS = 15000;

function isNative(): boolean {
    return typeof cc !== "undefined" && cc.sys != null && cc.sys.isNative === true;
}
function isAndroid(): boolean {
    return isNative() && cc.sys.os === cc.sys.OS_ANDROID;
}
function hexToBytes(hex: string): Uint8Array {
    if (hex.length % 2 !== 0) return new Uint8Array(0);
    const out = new Uint8Array(hex.length / 2);
    for (let i = 0; i < out.length; i++) out[i] = parseInt(hex.substr(i * 2, 2), 16) & 0xff;
    return out;
}
function bytesToHex(bytes: Uint8Array): string {
    let s = "";
    for (let i = 0; i < bytes.length; i++) s += (bytes[i] < 16 ? "0" : "") + bytes[i].toString(16);
    return s;
}

export default class CaptchaSecureClient {
    static fetch(account: string, deviceId: string, callback: (payload: any) => void): void {
        let finished = false;
        let socket: WebSocket = null;
        let closed = false;
        let timer: any = null;
        const finish = (payload: any) => {
            if (finished) return;
            finished = true;
            closed = true;
            if (timer != null) { clearTimeout(timer); timer = null; }
            if (socket != null) { try { socket.close(); } catch (error) { /* ignore */ } }
            callback(payload == null ? null : payload);
        };
        timer = setTimeout(() => finish(null), REQUEST_TIMEOUT_MS);
        const fallbackToJs = () => {
            if (finished) return;
            if (timer != null) { clearTimeout(timer); timer = null; }
            void CaptchaSecureClient.fetchViaSecureChannel(account, deviceId, finish);
        };

        const iosSelectors: any = { Hello: "hello:deviceId:platform:build:", Ack: "ack:account:", Seal: "seal:", Open: "open:", Reset: "resetSession" };
        const call = (method: string, signature: string, ...args: any[]): string => {
            if (!isNative() || typeof jsb === "undefined" || jsb.reflection == null) return "";
            try {
                if (isAndroid()) {
                    const value = (jsb.reflection.callStaticMethod as any)(
                        "org/cocos2dx/javascript/QingRegBridge", method, signature, ...args);
                    return value == null ? "" : String(value);
                }
                const selector = iosSelectors[method] || method;
                const value = (jsb.reflection.callStaticMethod as any)("QingRegBridge", selector, ...args);
                return value == null ? "" : String(value);
            } catch (error) { return ""; }
        };
        if (!isNative()) { fallbackToJs(); return; }
        const platform = isAndroid() ? "android" : "ios";
        const rawHello = call("Hello", "(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;",
            REG_SERVER_PUBKEY, deviceId == null ? "" : deviceId, platform, "8.0.0");
        const hello = normalizeNativeHello(rawHello);
        if (hello === "") { fallbackToJs(); return; }

        try { socket = new WebSocket(CAPTCHA_WS_URL); } catch (error) { finish(null); return; }
        socket.binaryType = "arraybuffer";
        socket.onopen = () => { try { socket.send(hello); } catch (error) { finish(null); } };
        socket.onerror = () => finish(null);
        socket.onclose = () => { if (!closed) finish(null); };
        socket.onmessage = (event: MessageEvent) => {
            if (typeof event.data === "string") {
                let message: any = null;
                try { message = JSON.parse(event.data); } catch (error) { message = null; }
                if (message == null) { finish(null); return; }
                if (message.kind === "hello_ack") {
                    const auth = call("Ack", "(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;", event.data, account);
                    if (auth === "") { finish(null); return; }
                    try { socket.send(auth); } catch (error) { finish(null); }
                    return;
                }
                if (message.kind === "ready") {
                    const frame = call("Seal", "(Ljava/lang/String;)Ljava/lang/String;", JSON.stringify({ action: "captcha", powNonce: "" }));
                    if (frame === "") { finish(null); return; }
                    try { socket.send(hexToBytes(frame)); } catch (error) { finish(null); }
                }
                return;
            }
            const result = call("Open", "(Ljava/lang/String;)Ljava/lang/String;", bytesToHex(new Uint8Array(event.data as ArrayBuffer)));
            call("Reset", "()V");
            let parsed: any = null;
            try { parsed = JSON.parse(result); } catch (error) { parsed = null; }
            if (parsed != null && parsed.ok === true && parsed.data != null) finish(parsed.data);
            else finish(null);
        };
    }

    private static async fetchViaSecureChannel(account: string, deviceId: string, finish: (payload: any) => void): Promise<void> {
        try {
            const result: any = await openSecureChannel({
                url: CAPTCHA_WS_URL, account: account, deviceId: deviceId == null ? "" : deviceId,
                serverPub: REG_SERVER_PUBKEY, buildPayload: () => ({ action: "captcha" }), skipPow: true,
            });
            finish(result.ok && result.data != null && result.data.data != null ? result.data.data : null);
        } catch (error) { finish(null); }
    }
}
