/**
 * 改密安全通道（WS + 握手 + AES-GCM 帧）。
 *
 * 与注册通道（RegSecure）共用同一套原生桥 QingRegBridge：
 *   hello -> hello_ack(签名) -> auth(HMAC+设备签名) -> ready -> 加密帧
 *
 * 服务端已下线 HTTP 明文改密接口，登录密码与交易密码都只走这里。
 * 网页版没有原生桥时走 RegSecure 的 WebCrypto 安全通道，不回退 HTTP。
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

export interface ChangePayPasswordParams {
    /** 登录账号（与握手绑定） */
    account: string;
    /** 玩家角色 guuid */
    playerId: string;
    /** 当前登录密码 */
    loginPassword: string;
    /** 新交易密码 */
    newPayPassword: string;
}

export interface ChangePasswordResult {
    ok: boolean;
    data?: any;
    error?: { code: string; message: string };
}

export interface ChatTicketParams {
    account: string;
    loginPassword: string;
}

type PasswordAction = "changeLoginPassword" | "changePayPassword" | "issueChatTicket";

interface SecureSubmit {
    action: PasswordAction;
    account: string;
    fields: { [key: string]: string };
    successMessage: string;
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

function buildPayload(request: SecureSubmit): any {
    const payload: any = { action: request.action, account: request.account };
    for (const key in request.fields) {
        payload[key] = request.fields[key];
    }
    payload.powNonce = "";
    return payload;
}

export default class PasswordSecureClient {
    /** 通过安全通道修改登录密码（账号 + 交易密码 + 新登录密码）。 */
    static change(params: ChangePasswordParams, callback: (result: ChangePasswordResult) => void): void {
        PasswordSecureClient.submit({
            action: "changeLoginPassword",
            account: params.account,
            fields: {
                payPwd: params.payPassword,
                newPwd: params.newPassword,
            },
            successMessage: "登录密码修改成功",
        }, callback);
    }

    /** 通过安全通道修改交易密码（登录账号 + 玩家 guuid + 登录密码 + 新交易密码）。 */
    static changePayPassword(params: ChangePayPasswordParams,
                             callback: (result: ChangePasswordResult) => void): void {
        PasswordSecureClient.submit({
            action: "changePayPassword",
            account: params.account,
            fields: {
                playerId: params.playerId,
                loginPwd: params.loginPassword,
                newPayPwd: params.newPayPassword,
            },
            successMessage: "交易密码修改成功",
        }, callback);
    }

    /** 核验登录密码后向游戏服（XuanManager）申请短时客服/直聊/语音票据。 */
    static issueChatTicket(params: ChatTicketParams,
                           callback: (result: ChangePasswordResult) => void): void {
        PasswordSecureClient.submit({
            action: "issueChatTicket",
            account: params.account,
            fields: { loginPwd: params.loginPassword },
            successMessage: "ok",
        }, callback);
    }

    private static submit(request: SecureSubmit, callback: (result: ChangePasswordResult) => void): void {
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
            // 原生桥不可用（网页版）：走 JS 实现的同一套通道。
            void PasswordSecureClient.submitViaWebCrypto(request, finish);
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
                    // Hello 时传的是空 deviceId，Ack 的 account 参数传真实账号，
                    // 服务端用它绑定会话与业务账号，避免拿 A 的会话改 B 的密码。
                    const auth = call("Ack", "(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;",
                        event.data, request.account);
                    if (auth === "") {
                        fail("native_ack_failed", "身份校验失败，请重试");
                        return;
                    }
                    try { socket.send(auth); } catch (error) { fail("NETWORK", "连接失败，请重试"); }
                    return;
                }
                if (message.kind === "ready") {
                    const frame = call("Seal", "(Ljava/lang/String;)Ljava/lang/String;", JSON.stringify(buildPayload(request)));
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
                finish({ ok: true, data: parsed.data });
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

    /**
     * 网页版实现：走 JS 版安全通道（WebCrypto）。
     *
     * 与原生的唯一差别是密码学原语由 WebCrypto 承担，握手与帧格式完全相同，
     * 服务端不需要区分两种客户端。
     */
    private static async submitViaWebCrypto(
        request: SecureSubmit,
        finish: (result: ChangePasswordResult) => void): Promise<void> {
        try {
            const result = await openSecureChannel({
                url: PWD_WS_URL,
                account: request.account,
                buildPayload: () => buildPayload(request),
                // 服务端改密端点不校验 powNonce，跳过以免白算 1-3 秒。
                skipPow: true,
            });
            if (result.ok) {
                const serverFrame: any = result.data;
                finish({ ok: true, data: serverFrame != null ? serverFrame.data : undefined });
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
}
