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

export interface LoginTicketParams {
    account: string;
    loginPassword: string;
    /** 设备标识（Android/iOS/网页调试统一传入，便于账号—设备绑定记录设备信息）。 */
    deviceId?: string;
    /** 仅 localhost 预览使用的附加字段；发布构建为空。 */
    extraFields?: { [key: string]: string };
}

type PasswordAction = "changeLoginPassword" | "changePayPassword" | "issueChatTicket" | "issueLoginTicket";

interface SecureSubmit {
    action: PasswordAction;
    account: string;
    fields: { [key: string]: string };
    successMessage: string;
    deviceId?: string;
}

/** 改密端点：与注册同端口，路径不同。 */
const PWD_WS_URL = REG_WS_URL.replace(/\/reg-ws$/, "/pwd-ws");
/** 登录取票独立通道（独立端口 28806）：与注册/改密/客服票据完全隔离。 */
const LOGIN_TICKET_WS_URL = REG_WS_URL.replace(/:\d+\/api\/game\/reg-ws$/, ":28806/api/game/login-ticket-ws");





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

    /**
     * 核验登录密码后向 XuanManager 申请 KBE 登录票据（lt1.*，默认 120 秒、一次性、绑定账号）。
     * 成功后由调用方放进 Loginapp_login 的 clientdatas.login_ticket。
     */
    static issueLoginTicket(params: LoginTicketParams,
                            callback: (result: ChangePasswordResult) => void): void {
        const fields: { [key: string]: string } = { loginPwd: params.loginPassword };
        if (params.extraFields) {
            for (const key in params.extraFields) {
                if (typeof params.extraFields[key] === "string") fields[key] = params.extraFields[key];
            }
        }
        PasswordSecureClient.submit({
            action: "issueLoginTicket",
            account: params.account,
            fields: fields,
            successMessage: "ok",
            deviceId: params.deviceId,
        }, callback);
    }

    private static submit(request: SecureSubmit, callback: (result: ChangePasswordResult) => void): void {
        const wsUrl = request.action === "issueLoginTicket" ? LOGIN_TICKET_WS_URL : PWD_WS_URL;
        // 旧 C++ 静态 proof 原生通道已退役。原生 Android/iOS 与网页统一走 JS 安全通道：
        // loadDeviceSigner 在原生端调用 AndroidKeyStore / Secure Enclave 持久私钥签名，
        // 私钥不进入 JS；静态构建 proof 仅 localhost 网页调试保留。
        void PasswordSecureClient.submitViaWebCrypto(request, (result) => {
            callback(result);
        }, wsUrl);
    }

    /**
     * 统一安全通道实现：网页用 WebCrypto/noble，原生用平台硬件设备私钥签名，
     * 握手与帧格式完全相同，服务端不需要区分两种客户端。
     */
    private static async submitViaWebCrypto(
        request: SecureSubmit,
        finish: (result: ChangePasswordResult) => void,
        wsUrl: string = PWD_WS_URL): Promise<void> {
        try {
            const result = await openSecureChannel({
                url: wsUrl,
                account: request.account,
                serverPub: REG_SERVER_PUBKEY,
                deviceId: request.deviceId,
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
