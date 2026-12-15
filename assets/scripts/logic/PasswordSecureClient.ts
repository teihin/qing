/**
 * 改密安全通道（WS + Noise 风格握手 + AES-GCM 帧）。
 *
 * 与注册通道（RegSecure）共用同一套原生桥 QingRegBridge：
 *   hello -> hello_ack(签名) -> auth(HMAC+设备签名) -> ready -> 加密帧
 *
 * 为什么改密也要走这套：
 *   原来的 HTTP 版本把 account / pay_pwd / new_pwd 明文 POST 出去，
 *   公共 WiFi 下被抓包就等于交易密码泄露。走加密帧后，
 *   即使抓到流量也看不到交易密码。
 *
 * 与注册的差异：
 *   - 服务端 AttestMode=optional，换机也能改密（不强制设备绑定）；
 *   - 仍然要求 hello.proof（构建密钥 HMAC），挡掉自制客户端。
 *
 * 网页端：没有原生桥时直接用 WebCrypto 走同一协议（与 RegSecure 的 JS 路径同源）。
 */

import { REG_WS_URL, REG_SERVER_PUBKEY } from "../common/GameDef";
import { openSecureChannel } from "./RegSecure";

declare const jsb: any;
declare const cc: any;

export interface ChangePasswordParams {
    account: string;
    payPassword: string;
    newPassword: string;
}

export interface ChangePasswordResult {
    ok: boolean;
    error?: { code: string; message: string };
}

/** 改密端点：与注册同端口，路径不同。 */
const PWD_WS_URL = REG_WS_URL.replace(/\/reg-ws$/, "/pwd-ws");

function isNative(): boolean {
    return typeof cc !== "undefined" && cc.sys != null && cc.sys.isNative === true;
}

function isAndroid(): boolean {
    return isNative() && cc.sys.os === cc.sys.OS_ANDROID;
}

function hexToBytes(hex: string): Uint8Array {
    if (hex.length % 2 !== 0) return new Uint8Array(0);
    const out = new Uint8Array(hex.length / 2);
    for (let i = 0; i < out.length; i++) {
        out[i] = parseInt(hex.substr(i * 2, 2), 16) & 0xff;
    }
    return out;
}

function bytesToHex(bytes: Uint8Array): string {
    let s = "";
    for (let i = 0; i < bytes.length; i++) {
        s += (bytes[i] < 16 ? "0" : "") + bytes[i].toString(16);
    }
    return s;
}

export default class PasswordSecureClient {
    /**
     * 通过安全通道修改登录密码。
     *
     * @param params 账号 + 交易密码 + 新密码
     * @param callback 只会回调一次
     */
    /**
     * 网页版实现：走 JS 版安全通道（WebCrypto）。
     *
     * 与原生的唯一差别是密码学原语由 WebCrypto 承担，握手与帧格式完全相同，
     * 服务端不需要区分两种客户端。
     */
    private static async changeViaWebCrypto(
        params: ChangePasswordParams,
        finish: (result: ChangePasswordResult) => void): Promise<void> {
        try {
            const result = await openSecureChannel({
                url: PWD_WS_URL,
                account: params.account,
                buildPayload: () => ({
                    account: params.account,
                    payPwd: params.payPassword,
                    newPwd: params.newPassword,
                }),
                // 服务端改密端点不校验 powNonce，跳过以免白算 1-3 秒。
                skipPow: true,
            });
            if (result.ok) {
                finish({ ok: true });
                return;
            }
            const error = result.error;
            finish({
                ok: false,
                error: {
                    code: error != null && error.code ? error.code : "CHANGE_FAILED",
                    message: error != null && error.message ? error.message : "修改失败，请稍后再试",
                },
            });
        } catch (error) {
            finish({ ok: false, error: { code: "CLIENT_ERROR", message: "改密请求失败，请重试" } });
        }
    }

    static change(params: ChangePasswordParams, callback: (result: ChangePasswordResult) => void): void {
        let finished = false;
        const finish = (result: ChangePasswordResult) => {
            if (finished) return;
            finished = true;
            callback(result);
        };

        let socket: WebSocket = null;
        let closed = false;

        const fail = (code: string, message: string) => {
            if (closed) return;
            closed = true;
            if (socket != null) {
                try { socket.close(); } catch (error) { /* ignore */ }
            }
            finish({ ok: false, error: { code: code, message: message } });
        };

        // 原生桥调用封装（与 RegSecure 完全一致）
        const iosSelectors: any = {
            Hello: "hello:deviceId:platform:build:",
            Ack: "ack:account:",
            Seal: "seal:",
            Open: "open:",
            Reset: "resetSession",
        };
        const call = (method: string, signature: string, ...args: any[]): string => {
            if (!isNative() || typeof jsb === "undefined" || jsb.reflection == null) {
                return "";
            }
            try {
                if (isAndroid()) {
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

        const platform = isAndroid() ? "android" : "ios";

        // hello 需要 deviceId：改密不强制设备绑定，传空串由原生侧兜住。
        const hello = call("Hello", "(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;",
            REG_SERVER_PUBKEY, "", platform, "8.0.0");
        if (hello === "") {
            // 原生桥不可用（网页版）：走 JS 实现的同一套通道，
            // 协议完全一致，只是密码学原语由 WebCrypto 承担。
            // 绝不回退明文 HTTP——那等于把交易密码重新暴露出去。
            void PasswordSecureClient.changeViaWebCrypto(params, finish);
            return;
        }

        socket = new WebSocket(PWD_WS_URL);
        socket.binaryType = "arraybuffer";
        socket.onopen = () => {
            try { socket.send(hello); } catch (error) { fail("NETWORK", "连接失败，请重试"); }
        };
        socket.onerror = () => fail("NETWORK", "无法连接服务器，请检查网络后重试");
        socket.onclose = () => {
            if (!closed) fail("DISCONNECTED", "连接已断开，请重试");
        };
        socket.onmessage = (event: MessageEvent) => {
            if (typeof event.data === "string") {
                let message: any = null;
                try { message = JSON.parse(event.data); } catch (error) { message = null; }
                if (message == null) {
                    fail("BAD_RESPONSE", "服务器响应异常");
                    return;
                }
                if (message.kind === "hello_ack") {
                    // Hello 时传的是空 deviceId，Ack 的 account 参数要传真实账号，
                    // 服务端用它绑定会话与业务账号，避免拿 A 的会话改 B 的密码。
                    const auth = call("Ack", "(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;",
                        event.data, params.account);
                    if (auth === "") {
                        fail("native_ack_failed", "身份校验失败，请重试");
                        return;
                    }
                    try { socket.send(auth); } catch (error) { fail("NETWORK", "连接失败，请重试"); }
                    return;
                }
                if (message.kind === "ready") {
                    const payload = {
                        account: params.account,
                        payPwd: params.payPassword,
                        newPwd: params.newPassword,
                        powNonce: "",
                    };
                    const frame = call("Seal", "(Ljava/lang/String;)Ljava/lang/String;", JSON.stringify(payload));
                    if (frame === "") {
                        fail("native_seal_failed", "加密失败，请重试");
                        return;
                    }
                    try { socket.send(hexToBytes(frame)); } catch (error) { fail("NETWORK", "发送失败，请重试"); }
                }
                return;
            }

            // 二进制帧：加密的改密结果
            const bytes = new Uint8Array(event.data as ArrayBuffer);
            const result = call("Open", "(Ljava/lang/String;)Ljava/lang/String;", bytesToHex(bytes));
            call("Reset", "()V");
            if (result === "") {
                fail("native_open_failed", "结果解析失败，请重试");
                return;
            }
            let parsed: any = null;
            try { parsed = JSON.parse(result); } catch (error) { parsed = null; }
            if (closed) return;
            closed = true;
            try { socket.close(); } catch (error) { /* ignore */ }

            if (parsed != null && parsed.ok === true) {
                finish({ ok: true });
                return;
            }
            const error = parsed != null ? parsed.error : null;
            finish({
                ok: false,
                error: {
                    code: error != null && error.code != null ? String(error.code) : "CHANGE_FAILED",
                    message: error != null && error.message != null ? String(error.message) : "修改失败，请稍后再试",
                },
            });
        };
    }
}
