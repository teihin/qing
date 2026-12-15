// ============================================================================
// 安全网关引导：把网关 Socket 工厂注入 kbengine.js
//
// 调用点：GameDataManager.initKBE()，在 KBEngine.create(args) 之前。
//
// 网页版：注入纯 JS 的 Noise NK 实现，协议表也内嵌在 kbengine.js。
// 原生版：tools/strip_web_gateway.py 删除下方 WEB_ONLY 块与三个实现文件，
//         本文件只剩空实现；协议表、公钥与 Noise 全部由 native/gateway 提供。
// ============================================================================

//<WEB_ONLY_BEGIN>
import {
    GATEWAY_ENABLED,
    GATEWAY_SERVER_PUBKEY,
    GATEWAY_ENVIRONMENT,
} from "../common/GameDef";
import { createGatewaySocket, GatewayFailReason } from "./GatewaySocket";

/** 上一次失败原因，供 UI 提示 */
let lastFailReason: GatewayFailReason | null = null;
//<WEB_ONLY_END>

declare const KBEngine: any;

/** 取上一次网关连接失败原因（网页版有效；原生版返回 null）。 */
export function getLastGatewayFailReason(): string | null {
    //<WEB_ONLY_BEGIN>
    return lastFailReason;
    //<WEB_ONLY_END>
    return null;
}

/**
 * 把网关 Socket 工厂注入 kbengine.js。
 *
 * 网页版：用 JS 实现 Noise。
 * 原生版：不注入（本函数为空），由 so 层接管；协议表与公钥也不在 JS。
 */
export function setupGatewaySocket(kb: any): void {
    //<WEB_ONLY_BEGIN>
    if (!GATEWAY_ENABLED) {
        return;
    }
    if (!GATEWAY_SERVER_PUBKEY || GATEWAY_SERVER_PUBKEY.length !== 64) {
        console.error("[网关] 服务端公钥未配置或长度错误，回退明文直连");
        return;
    }

    kb.__gatewaySocketFactory = function (addr: string, component: 1 | 2) {
        return createGatewaySocket({
            url: addr,
            serverPublicKeyHex: GATEWAY_SERVER_PUBKEY,
            environment: GATEWAY_ENVIRONMENT,
            component: component,
            handshakeTimeoutMs: 10000,
            onFail: (reason: GatewayFailReason) => {
                lastFailReason = reason;
                console.error("[网关] 连接失败: " + reason);
            },
        });
    };

    kb.__setGatewayConfig({
        enabled: true,
        environment: GATEWAY_ENVIRONMENT,
    });
    //<WEB_ONLY_END>
}
