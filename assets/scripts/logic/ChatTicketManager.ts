/**
 * 客服 / 直聊 / 语音短时票据管理器。
 *
 * 票据由 XuanManager 在核验玩家登录密码后签发（dc1.*，HMAC-SHA256，5 分钟有效）。
 * 客户端只缓存票据串，不持有签发密钥，不能自报 guuid。
 */

import GameDataManager from "../GameDataManager";
import PasswordSecureClient from "./PasswordSecureClient";

export default class ChatTicketManager {
    private static cachedAccount: string = "";
    private static cachedTicket: string = "";
    private static cachedExpiresAt: number = 0;
    private static pending: Promise<string> = null;

    private static currentAccount(): { account: string; password: string } {
        let account = "";
        let password = "";
        try {
            const gm: any = GameDataManager.getInstance();
            account = String((gm && gm.strLastUserName) || "");
            password = String((gm && gm.strLastPass) || "");
        } catch (error) { /* ignore */ }
        try {
            if (account === "") account = String(cc.sys.localStorage.getItem("unionid") || "");
            if (password === "") password = String(cc.sys.localStorage.getItem("pass") || "");
        } catch (error) { /* ignore */ }
        return { account: account.trim(), password: password };
    }

    /** 返回仍在有效期内的票据；没有则返回空串（用于同步调用前预热）。 */
    static peek(): string {
        const current = ChatTicketManager.currentAccount();
        if (ChatTicketManager.cachedTicket !== "" &&
            ChatTicketManager.cachedAccount === current.account &&
            ChatTicketManager.cachedExpiresAt > Date.now() + 15000) {
            return ChatTicketManager.cachedTicket;
        }
        return "";
    }

    static clear(): void {
        ChatTicketManager.cachedAccount = "";
        ChatTicketManager.cachedTicket = "";
        ChatTicketManager.cachedExpiresAt = 0;
        ChatTicketManager.pending = null;
    }

    static getTicket(): Promise<string> {
        const current = ChatTicketManager.currentAccount();
        if (current.account === "" || current.password === "") {
            return Promise.reject(new Error("登录状态异常，请重新登录"));
        }
        const cached = ChatTicketManager.peek();
        if (cached !== "") return Promise.resolve(cached);
        if (ChatTicketManager.pending != null) return ChatTicketManager.pending;

        ChatTicketManager.pending = new Promise<string>((resolve, reject) => {
            PasswordSecureClient.issueChatTicket({
                account: current.account,
                loginPassword: current.password,
            }, (result) => {
                ChatTicketManager.pending = null;
                const data = result != null ? result.data : null;
                const ticket = data != null && data.ticket != null ? String(data.ticket) : "";
                if (!result.ok || ticket === "") {
                    const message = result.error != null && result.error.message
                        ? result.error.message : "客服票据获取失败，请稍后重试";
                    reject(new Error(message));
                    return;
                }
                let expiresAt = Number(data.expiresAt || 0) * 1000;
                if (!isFinite(expiresAt) || expiresAt <= Date.now()) {
                    expiresAt = Date.now() + Number(data.expiresIn || 240) * 1000;
                }
                ChatTicketManager.cachedAccount = current.account;
                ChatTicketManager.cachedTicket = ticket;
                ChatTicketManager.cachedExpiresAt = expiresAt;
                resolve(ticket);
            });
        });
        return ChatTicketManager.pending;
    }
}
