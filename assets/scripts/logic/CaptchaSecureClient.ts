/**
 * 注册滑动验证码的 WS 取码客户端：统一走 JS 安全通道。
 * 原生 Android/iOS 由 RegSecure.loadDeviceSigner 调平台硬件设备私钥签名。
 */

import { REG_WS_URL, REG_SERVER_PUBKEY } from "../common/GameDef";
import { openSecureChannel } from "./RegSecure";

const CAPTCHA_WS_URL = REG_WS_URL.replace(/\/reg-ws$/, "/captcha-ws");
const REQUEST_TIMEOUT_MS = 15000;

export default class CaptchaSecureClient {
    static fetch(account: string, deviceId: string, callback: (payload: any) => void): void {
        let finished = false;
        let timer: any = null;
        const finish = (payload: any) => {
            if (finished) return;
            finished = true;
            if (timer != null) { clearTimeout(timer); timer = null; }
            callback(payload == null ? null : payload);
        };
        timer = setTimeout(() => finish(null), REQUEST_TIMEOUT_MS);
        void CaptchaSecureClient.fetchViaSecureChannel(account, deviceId, finish);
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
