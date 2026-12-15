// ============================================================================
// 安全网关 WebSocket 封装（网页版实现）
//
// 协议依据：《KBEngine通讯加密与安全网关-客户端接口文档》
//   - 6 字节记录头：version(1) type(1) flags(1) reserved(1) length(2, BE)
//   - type=1 握手 / type=2 传输 / type=3 关闭
//   - type=2 明文格式：[more(1)][payload]
//   - 单条 Noise 记录 body 上限 65535（含 16 字节 tag）→ 明文 ≤65519
//   - 单条业务消息重组上限 1 MiB
//
// 用法：把本类当作 WebSocket 使用（onopen/onmessage/send/close 兼容）。
//
// 仅用于网页版调试；原生构建由 tools/strip_web_gateway.py 删除整段。
// ============================================================================

import { HandshakeState, CipherState, buildPrologue } from "./GatewayNoiseNK";

const REC_VERSION = 1;
const TYPE_HANDSHAKE = 1;
const TYPE_TRANSPORT = 2;
const TYPE_CLOSE = 3;

const HEADER_LEN = 6;
const MAX_RECORD_BODY = 65535;
const TAG_LEN = 16;
const MAX_NOISE_PLAINTEXT = MAX_RECORD_BODY - TAG_LEN;   // 65519
const MAX_CHUNK_PAYLOAD = MAX_NOISE_PLAINTEXT - 1;       // 65518（去掉 more 字节）
const MAX_MESSAGE_BYTES = 1 << 20;                       // 1 MiB

/** 握手/会话失败原因，供上层提示 */
export type GatewayFailReason =
    | "handshake_timeout"
    | "handshake_failed"
    | "record_version"
    | "record_truncated"
    | "record_type"
    | "decrypt_failed"
    | "message_too_large"
    | "backend_unavailable";

export interface GatewaySocketOptions {
    url: string;
    /** 网关静态公钥（32 字节 hex） */
    serverPublicKeyHex: string;
    environment: "test" | "prod";
    component: 1 | 2;
    /** 握手超时（毫秒），默认 10 秒 */
    handshakeTimeoutMs?: number;
    /** 失败回调 */
    onFail?: (reason: GatewayFailReason) => void;
}

function concatBytes(a: Uint8Array, b: Uint8Array): Uint8Array {
    const out = new Uint8Array(a.length + b.length);
    out.set(a, 0);
    out.set(b, a.length);
    return out;
}

function hexToBytes(hex: string): Uint8Array {
    const s = hex.replace(/\s/g, "");
    const out = new Uint8Array(s.length / 2);
    for (let i = 0; i < out.length; i++) out[i] = parseInt(s.substr(i * 2, 2), 16);
    return out;
}

export class GatewaySocket {
    // 与 WebSocket 兼容的对外接口
    onopen: ((evt?: any) => void) | null = null;
    onmessage: ((evt: { data: ArrayBuffer }) => void) | null = null;
    onclose: ((evt: any) => void) | null = null;
    onerror: ((evt: any) => void) | null = null;

    private ws: WebSocket;
    private opts: GatewaySocketOptions;
    private hs: HandshakeState;
    private sendCs: CipherState | null = null;
    private recvCs: CipherState | null = null;

    private established = false;
    private failed = false;
    private closed = false;

    /** 重组缓冲 */
    private recvParts: Uint8Array[] = [];
    private recvBytes = 0;

    private handshakeTimer: any = null;

    constructor(opts: GatewaySocketOptions) {
        this.opts = opts;
        this.hs = new HandshakeState("initiator", buildPrologue(opts.environment, opts.component));
        this.hs.setRemoteStatic(hexToBytes(opts.serverPublicKeyHex));

        this.ws = new WebSocket(opts.url);
        this.ws.binaryType = "arraybuffer";

        this.ws.onopen = () => this.handleOpen();
        this.ws.onmessage = (evt: MessageEvent) => this.handleRaw(evt);
        this.ws.onerror = (evt: any) => {
            if (this.onerror) this.onerror(evt);
        };
        this.ws.onclose = (evt: any) => {
            this.closed = true;
            if (this.handshakeTimer != null) {
                clearTimeout(this.handshakeTimer);
                this.handshakeTimer = null;
            }
            if (this.onclose) this.onclose(evt);
        };
    }

    // ---------------------------------------------------------------------
    // 握手
    // ---------------------------------------------------------------------

    private handleOpen(): void {
        const timeout = this.opts.handshakeTimeoutMs || 10000;
        this.handshakeTimer = setTimeout(() => {
            if (!this.established && !this.failed) {
                this.fail("handshake_timeout");
            }
        }, timeout);

        try {
            const msg1 = this.hs.writeMessage();
            this.sendRecord(TYPE_HANDSHAKE, msg1);
        } catch (e) {
            this.fail("handshake_failed");
        }
    }

    private completeHandshake(msg2: Uint8Array): void {
        try {
            this.hs.readMessage(msg2);
            const cs = this.hs.split();
            this.sendCs = cs.send;
            this.recvCs = cs.recv;
            this.established = true;
            if (this.handshakeTimer != null) {
                clearTimeout(this.handshakeTimer);
                this.handshakeTimer = null;
            }
            // 握手完成后才把控制权交给上层
            if (this.onopen) this.onopen();
        } catch (e) {
            this.fail("handshake_failed");
        }
    }

    private fail(reason: GatewayFailReason): void {
        if (this.failed) return;
        this.failed = true;
        if (this.handshakeTimer != null) {
            clearTimeout(this.handshakeTimer);
            this.handshakeTimer = null;
        }
        if (this.opts.onFail) {
            try { this.opts.onFail(reason); } catch (e) {}
        }
        try { this.ws.close(); } catch (e) {}
    }

    // ---------------------------------------------------------------------
    // 记录编解码
    // ---------------------------------------------------------------------

    private sendRecord(type: number, body: Uint8Array): void {
        const rec = new Uint8Array(HEADER_LEN + body.length);
        rec[0] = REC_VERSION;
        rec[1] = type;
        rec[2] = 0;
        rec[3] = 0;
        rec[4] = (body.length >> 8) & 0xff;
        rec[5] = body.length & 0xff;
        rec.set(body, HEADER_LEN);
        this.ws.send(rec.buffer);
    }

    private handleRaw(evt: MessageEvent): void {
        const raw = evt.data;
        if (!(raw instanceof ArrayBuffer)) {
            // 只接受二进制帧
            this.fail("record_type");
            return;
        }
        const bytes = new Uint8Array(raw);
        if (bytes.length < HEADER_LEN) {
            this.fail("record_truncated");
            return;
        }
        const version = bytes[0];
        const type = bytes[1];
        const len = (bytes[4] << 8) | bytes[5];

        if (version !== REC_VERSION) {
            this.fail("record_version");
            return;
        }
        if (bytes.length < HEADER_LEN + len) {
            this.fail("record_truncated");
            return;
        }
        const body = bytes.subarray(HEADER_LEN, HEADER_LEN + len);

        if (type === TYPE_HANDSHAKE) {
            if (this.established) return;   // 握手后不再接受 type=1
            this.completeHandshake(body);
            return;
        }
        if (type === TYPE_CLOSE) {
            this.closed = true;
            if (this.onclose) this.onclose({ code: 1000, reason: "gateway close record", wasClean: true });
            try { this.ws.close(); } catch (e) {}
            return;
        }
        if (type === TYPE_TRANSPORT) {
            this.handleTransport(body);
            return;
        }
        this.fail("record_type");
    }

    // ---------------------------------------------------------------------
    // 传输与重组
    // ---------------------------------------------------------------------

    private handleTransport(ciphertext: Uint8Array): void {
        if (!this.established || this.recvCs == null) {
            this.fail("record_type");
            return;
        }
        let plain: Uint8Array;
        try {
            plain = this.recvCs.decryptWithAd(new Uint8Array(0), ciphertext);
        } catch (e) {
            this.fail("decrypt_failed");
            return;
        }
        if (plain.length < 1) {
            this.fail("record_truncated");
            return;
        }
        const more = plain[0];
        const payload = plain.subarray(1);

        this.recvParts.push(payload);
        this.recvBytes += payload.length;
        if (this.recvBytes > MAX_MESSAGE_BYTES) {
            this.fail("message_too_large");
            return;
        }

        if (more === 0) {
            const full = new Uint8Array(this.recvBytes);
            let off = 0;
            for (const p of this.recvParts) {
                full.set(p, off);
                off += p.length;
            }
            this.recvParts = [];
            this.recvBytes = 0;
            if (this.onmessage) {
                this.onmessage({ data: full.buffer });
            }
        }
    }

    // ---------------------------------------------------------------------
    // 对外 send / close
    // ---------------------------------------------------------------------

    send(data: any): void {
        if (!this.established || this.sendCs == null) {
            // 握手未完成时不允许发业务数据（文档 5.1.2 要求）
            this.fail("handshake_failed");
            return;
        }
        let payload: Uint8Array;
        if (data instanceof ArrayBuffer) {
            payload = new Uint8Array(data);
        } else if (data instanceof Uint8Array) {
            payload = data;
        } else if (data && data.buffer) {
            payload = new Uint8Array(data.buffer, data.byteOffset || 0, data.byteLength || data.length);
        } else {
            throw new Error("GatewaySocket.send: unsupported data type");
        }

        if (payload.length === 0) {
            // 空业务消息：单条 [more=0]
            const plain = new Uint8Array([0]);
            this.sendRecord(TYPE_TRANSPORT, this.sendCs.encryptWithAd(new Uint8Array(0), plain));
            return;
        }

        let off = 0;
        while (off < payload.length) {
            const remain = payload.length - off;
            const take = Math.min(remain, MAX_CHUNK_PAYLOAD);
            const isLast = (off + take) >= payload.length;
            const plain = new Uint8Array(1 + take);
            plain[0] = isLast ? 0 : 1;
            plain.set(payload.subarray(off, off + take), 1);
            this.sendRecord(TYPE_TRANSPORT, this.sendCs.encryptWithAd(new Uint8Array(0), plain));
            off += take;
        }
    }

    close(): void {
        if (this.closed) return;
        this.closed = true;
        try {
            if (this.established) {
                this.sendRecord(TYPE_CLOSE, new Uint8Array(0));
            }
        } catch (e) {}
        try { this.ws.close(); } catch (e) {}
    }

    /** 当前是否已完成 Noise 握手 */
    isEstablished(): boolean {
        return this.established;
    }
}

/** 构造一个与 WebSocket 接口兼容的网关连接 */
export function createGatewaySocket(opts: GatewaySocketOptions): any {
    return new GatewaySocket(opts);
}
