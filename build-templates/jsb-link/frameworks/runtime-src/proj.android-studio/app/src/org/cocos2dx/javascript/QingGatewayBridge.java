package org.cocos2dx.javascript;

/**
 * 安全网关原生桥：JS 通过它取静态协议表、网关公钥，并驱动 Noise 会话。
 *
 * 协议表与公钥编在 libcocos2djs 里（native/gateway），JS 侧不再持有明文。
 * 会话密钥只在 C++ 侧的槽位里，不回到 Java/JS。
 *
 * 重要：会话用 int 槽位（0=loginapp，1=baseapp），**不用 long 句柄**。
 * Cocos 2.4 的 callStaticMethod 会把 long 截断成 int32，导致 C++ 侧
 * delete 野指针崩溃（真机已复现）。二进制数据一律走 hex 字符串。
 */
public final class QingGatewayBridge {
    private QingGatewayBridge() {
    }

    private static boolean libraryLoaded = false;

    static {
        try {
            nativeRegister();
            libraryLoaded = nativeTableReady();
        } catch (Throwable error) {
            libraryLoaded = false;
            android.util.Log.e("QingGatewayBridge", "native init failed", error);
        }
    }

    // ---- JNI ----
    private static native void nativeRegister();
    private static native String nativeTable();
    private static native boolean nativeTableReady();
    private static native String nativePubkey();
    private static native int nativeSessionOpen(int component, String environment);
    private static native void nativeSessionClose(int slot);
    private static native String nativeHandshakeRecord(int slot);
    private static native int nativeReadHandshake(int slot, String hex);
    private static native boolean nativeSessionReady(int slot);
    private static native String nativeSeal(int slot, String plainHex);
    private static native String nativeUnseal(int slot, String bodyHex);
    private static native String nativeParseHeader(String hex);

    // ---- JS 入口 ----
    public static boolean Ready() {
        return libraryLoaded;
    }

    /** 静态协议表 JSON。不可用时返回空串。 */
    public static String ProtocolTable() {
        if (!libraryLoaded) return "";
        try {
            String value = nativeTable();
            return value == null ? "" : value;
        } catch (Throwable error) {
            return "";
        }
    }

    /** 网关静态公钥（X25519，64 字符 hex）。 */
    public static String ServerPubkey() {
        if (!libraryLoaded) return "";
        try {
            String value = nativePubkey();
            return value == null ? "" : value;
        } catch (Throwable error) {
            return "";
        }
    }

    /** 打开会话，返回槽位索引；失败 -1。 */
    public static int SessionOpen(int component, String environment) {
        if (!libraryLoaded) return -1;
        // 非官方签名（测试签名/改包重签名）禁止建立原生安全网关会话：登录在传输层前被拒。
        if (!QingGuard.isOfficialSignature()) {
            android.util.Log.w("QingGatewayBridge", "official signature required, session refused");
            return -1;
        }
        try {
            return nativeSessionOpen(component, environment);
        } catch (Throwable error) {
            return -1;
        }
    }

    public static void SessionClose(int slot) {
        if (!libraryLoaded || slot < 0) return;
        try {
            nativeSessionClose(slot);
        } catch (Throwable error) {
            // ignore
        }
    }

    /** 首条握手记录（含 6 字节头）的 hex。 */
    public static String HandshakeRecord(int slot) {
        if (!libraryLoaded || slot < 0) return "";
        try {
            String value = nativeHandshakeRecord(slot);
            return value == null ? "" : value;
        } catch (Throwable error) {
            return "";
        }
    }

    public static int ReadHandshake(int slot, String hex) {
        if (!libraryLoaded || slot < 0) return -1;
        try {
            return nativeReadHandshake(slot, hex);
        } catch (Throwable error) {
            return -1;
        }
    }

    public static boolean SessionReady(int slot) {
        if (!libraryLoaded || slot < 0) return false;
        try {
            return nativeSessionReady(slot);
        } catch (Throwable error) {
            return false;
        }
    }

    /** 加密明文（hex 进 hex 出），输出已含记录头。 */
    public static String Seal(int slot, String plainHex) {
        if (!libraryLoaded || slot < 0) return "";
        try {
            String value = nativeSeal(slot, plainHex);
            return value == null ? "" : value;
        } catch (Throwable error) {
            return "";
        }
    }

    /** 解密一条记录 body（hex），完整消息才返回非空。 */
    public static String Unseal(int slot, String bodyHex) {
        if (!libraryLoaded || slot < 0) return "";
        try {
            String value = nativeUnseal(slot, bodyHex);
            return value == null ? "" : value;
        } catch (Throwable error) {
            return "";
        }
    }

    /**
     * 解析 6 字节记录头，返回 "type,bodyLen"；失败返回空串。
     * 不能返回 int[] 或用 int[] 参数——Cocos 桥不支持数组，会段错误。
     */
    public static String ParseHeader(String hex) {
        if (!libraryLoaded) return "";
        try {
            String value = nativeParseHeader(hex);
            return value == null ? "" : value;
        } catch (Throwable error) {
            return "";
        }
    }
}
