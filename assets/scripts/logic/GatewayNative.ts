// ============================================================================
// 原生安全网关接入（iOS / Android）
//
// 协议表、网关公钥、Noise 握手与加解密全部在 so/framework 内完成。
//
// 重要约束（真机崩溃后修正）：
//   Cocos 2.4 的 jsb.reflection.callStaticMethod 不支持 64 位句柄，
//   long 会被截断成 int32（实测 fault addr 0xffffffffb524ea00 段错误）。
//   因此会话改用 int 槽位（0=loginapp，1=baseapp），
//   二进制数据一律转 hex 字符串传递。
// ============================================================================

declare const jsb: any;
declare const cc: any;

const ANDROID_CLASS = "org/cocos2dx/javascript/QingGatewayBridge";
const IOS_CLASS = "QingGatewayBridge";

const SLOT_LOGINAPP = 0;
const SLOT_BASEAPP = 1;

function isNativePlatform(): boolean {
    return typeof cc !== "undefined" && cc.sys != null && cc.sys.isNative === true;
}

function isAndroid(): boolean {
    return isNativePlatform() && cc.sys.os === cc.sys.OS_ANDROID;
}

function callNative(method: string, selector: string, signature?: string, ...args: any[]): any {
    if (!isNativePlatform() || typeof jsb === "undefined" || jsb.reflection == null) {
        return null;
    }
    try {
        if (isAndroid()) {
            return (jsb.reflection.callStaticMethod as any)(ANDROID_CLASS, method, signature, ...args);
        }
        return (jsb.reflection.callStaticMethod as any)(IOS_CLASS, selector, ...args);
    } catch (error) {
        console.error("[网关] 原生调用失败 " + selector + ": " + error);
        return null;
    }
}

// ---------------------------------------------------------------------------
// hex 工具（二进制一律走字符串）
// ---------------------------------------------------------------------------

function bytesToHex(bytes: Uint8Array): string {
    let s = "";
    for (let i = 0; i < bytes.length; i++) {
        s += (bytes[i] < 16 ? "0" : "") + bytes[i].toString(16);
    }
    return s;
}

function hexToBytes(hex: any): Uint8Array {
    if (hex == null) {
        return new Uint8Array(0);
    }
    const text = String(hex);
    if (text.length === 0 || text.length % 2 !== 0) {
        return new Uint8Array(0);
    }
    const out = new Uint8Array(text.length / 2);
    for (let i = 0; i < out.length; i++) {
        out[i] = parseInt(text.substr(i * 2, 2), 16) & 0xff;
    }
    return out;
}

function toUint8Array(data: any): Uint8Array {
    if (data == null) {
        return new Uint8Array(0);
    }
    if (data instanceof Uint8Array) {
        return data;
    }
    if (data instanceof ArrayBuffer) {
        return new Uint8Array(data);
    }
    if (typeof data.length === "number") {
        const out = new Uint8Array(data.length);
        for (let i = 0; i < data.length; i++) {
            out[i] = Number(data[i]) & 0xff;
        }
        return out;
    }
    return new Uint8Array(0);
}

/** 原生网关是否可用。 */
export function nativeGatewayAvailable(): boolean {
    if (!isNativePlatform()) {
        return false;
    }
    const value = callNative("Ready", "ready", "()Z");
    return value === true || Number(value) === 1;
}

/** 取原生内置的静态协议表 JSON。 */
export function nativeProtocolTable(): string | null {
    const value = callNative("ProtocolTable", "protocolTable", "()Ljava/lang/String;");
    if (value == null) {
        return null;
    }
    const text = String(value);
    return text.length > 1 ? text : null;
}

/** 取原生内置的网关公钥（仅诊断用）。 */
export function nativeServerPubkey(): string {
    const value = callNative("ServerPubkey", "serverPubkey", "()Ljava/lang/String;");
    return value == null ? "" : String(value);
}

/**
 * 原生网关 Socket：接口与 WebSocket 兼容，供 kbengine.js 直接使用。
 * 会话以 int 槽位标识，规避 Cocos 桥的 long 截断问题。
 */
class NativeGatewaySocket {
    onopen: ((evt?: any) => void) | null = null;
    onmessage: ((evt: { data: ArrayBuffer }) => void) | null = null;
    onclose: ((evt: any) => void) | null = null;
    onerror: ((evt: any) => void) | null = null;

    private ws: WebSocket;
    private slot: number = -1;
    private established: boolean = false;
    private released: boolean = false;
    private environment: string;

    constructor(url: string, component: number, environment: string) {
        this.environment = environment;

        const slot = callNative(
            "SessionOpen", "sessionOpen:environment:", "(ILjava/lang/String;)I",
            component, environment);
        const parsed = slot == null ? -1 : Number(slot);
        this.slot = parsed >= 0 ? parsed : -1;

        this.ws = new WebSocket(url);
        this.ws.binaryType = "arraybuffer";
        this.ws.onopen = () => this.handleOpen();
        this.ws.onmessage = (evt: MessageEvent) => this.handleRaw(evt);
        this.ws.onerror = (evt: any) => {
            if (this.onerror) this.onerror(evt);
        };
        this.ws.onclose = (evt: any) => {
            this.release();
            if (this.onclose) this.onclose(evt);
        };

        if (this.slot < 0) {
            console.error("[网关] 原生会话打开失败（slot=" + parsed + "）");
        }
    }

    private release(): void {
        if (this.released) return;
        this.released = true;
        if (this.slot >= 0) {
            callNative("SessionClose", "sessionClose:", "(I)V", this.slot);
            this.slot = -1;
        }
    }

    private handleOpen(): void {
        if (this.slot < 0) {
            this.release();
            try { this.ws.close(); } catch (e) {}
            if (this.onclose) {
                this.onclose({ code: 1011, reason: "native gateway unavailable", wasClean: false });
            }
            return;
        }
        const record = callNative(
            "HandshakeRecord", "handshakeRecord:", "(I)Ljava/lang/String;", this.slot);
        const bytes = hexToBytes(record);
        if (bytes.length === 0) {
            console.error("[网关] 握手记录为空");
            this.release();
            try { this.ws.close(); } catch (e) {}
            return;
        }
        this.ws.send(bytes);
    }

    private handleRaw(evt: MessageEvent): void {
        const raw = evt.data;
        if (!(raw instanceof ArrayBuffer)) {
            return;
        }
        const hex = bytesToHex(new Uint8Array(raw));

        // 注意：不能传数组参数——Cocos 桥的 CallInfo 会因 argSize 不匹配越界崩溃。
        // ParseHeader 返回 "type,bodyLen"，失败返回空串。
        const parsed = String(callNative(
            "ParseHeader", "parseHeader:", "(Ljava/lang/String;)Ljava/lang/String;", hex) || "");
        const comma = parsed.indexOf(",");
        if (comma <= 0) {
            console.error("[网关] 记录头非法: " + parsed);
            this.release();
            try { this.ws.close(); } catch (e) {}
            return;
        }
        const type = Number(parsed.substring(0, comma));
        const bodyLen = Number(parsed.substring(comma + 1));
        if (!(type >= 0) || !(bodyLen >= 0)) {
            console.error("[网关] 记录头数值非法: " + parsed);
            this.release();
            try { this.ws.close(); } catch (e) {}
            return;
        }
        const bodyHex = hex.substr(12, bodyLen * 2);

        if (type === 1) {
            const rc = Number(callNative(
                "ReadHandshake", "readHandshake:hex:", "(ILjava/lang/String;)I",
                this.slot, bodyHex));
            if (rc !== 0) {
                console.error("[网关] 握手消息处理失败 rc=" + rc);
                this.release();
                try { this.ws.close(); } catch (e) {}
                return;
            }
            if (!this.established) {
                const ready = callNative(
                    "SessionReady", "sessionReady:", "(I)Z", this.slot);
                if (ready === true || Number(ready) === 1) {
                    this.established = true;
                    if (this.onopen) this.onopen();
                }
            }
            return;
        }
        if (type === 3) {
            this.release();
            try { this.ws.close(); } catch (e) {}
            if (this.onclose) {
                this.onclose({ code: 1000, reason: "gateway close record", wasClean: true });
            }
            return;
        }
        if (type === 2) {
            const plainHex = callNative(
                "Unseal", "unseal:bodyHex:", "(ILjava/lang/String;)Ljava/lang/String;",
                this.slot, bodyHex);
            const plain = hexToBytes(plainHex);
            if (plain.length > 0 && this.onmessage) {
                this.onmessage({ data: plain.buffer });
            }
        }
    }

    send(data: any): void {
        if (!this.established || this.slot < 0) {
            return;
        }
        const bytes = toUint8Array(data);
        const sealed = hexToBytes(callNative(
            "Seal", "seal:plainHex:", "(ILjava/lang/String;)Ljava/lang/String;",
            this.slot, bytesToHex(bytes)));
        if (sealed.length > 0) {
            this.ws.send(sealed);
        }
    }

    close(): void {
        this.release();
        try { this.ws.close(); } catch (e) {}
    }
}

/**
 * 原生构建入口：注入协议表 provider 与网关 Socket 工厂。
 * 原生网关不可用时不做任何注入，kbengine.js 保持原有行为。
 */
export function setupNativeGateway(kb: any, environment: string): boolean {
    if (!nativeGatewayAvailable()) {
        console.warn("[网关] 原生桥不可用，保持原有连接方式");
        return false;
    }

    kb.__nativeTableProvider = function () {
        return nativeProtocolTable();
    };

    kb.__gatewaySocketFactory = function (addr: string, component: 1 | 2) {
        return new NativeGatewaySocket(addr, component, environment);
    };

    kb.__setGatewayConfig({
        enabled: true,
        environment: environment,
    });
    console.log("[网关] 原生通道已启用，公钥=" + nativeServerPubkey());
    return true;
}
