// ============================================================================
// Android 应用完整性本地门禁。
//
// 说明：
//   - 真正的强制点在服务端：注册/改密 WS 校验 Android Key Attestation
//     （包名 + 签名证书摘要 + 本次挑战 + 硬件密钥 + Verified Boot）。
//   - 热更新和游戏登录目前没有可注入服务端完整性的入口，这里用 APK 自身签名摘要
//     做本地门禁：测试签名、改包重签名的 APK 直接拒绝热更与登录。
//   - 网页版、iOS 不在此门禁范围内（返回 true）。
// ============================================================================

declare const jsb: any;
declare const cc: any;

/**
 * 官方 Android 发布证书 SHA-256，大写无冒号；与服务端签名白名单保持一致。
 * 换签名时必须新旧并存，否则旧包会被这里判成非官方包而停止热更。
 */
export const ANDROID_OFFICIAL_SIGNATURE_SHA256 = [
    "3362FB284319A3D59681D9C54A230498BAF899B3D3236AD3E597B02AA046BCBE",
    "BBAAA7F2BEB1B94297E0A5B4C7DFD3F83E8E6C1731CA5F10148CEF3B0DF0D196",
];

export const CLIENT_INTEGRITY_MESSAGE = "连接异常";

function isAndroidNative(): boolean {
    return typeof cc !== "undefined" && cc.sys != null && cc.sys.os === cc.sys.OS_ANDROID;
}

function callGuard(method: string, signature: string): string {
    if (!isAndroidNative() || typeof jsb === "undefined" || jsb.reflection == null) {
        return "";
    }
    try {
        const value = (jsb.reflection.callStaticMethod as any)(
            "org/cocos2dx/javascript/QingGuard", method, signature);
        return value == null ? "" : String(value);
    } catch (error) {
        return "";
    }
}

/** 当前 Android APK 的签名证书摘要；非 Android 或读取失败返回空串。 */
export function androidSignatureSha256(): string {
    return callGuard("signatureSha256", "()Ljava/lang/String;");
}

/** 当前安装包是否为官方签名包。非 Android 直接放行；Android 读取失败按不通过处理。 */
export function isOfficialAndroidClient(): boolean {
    if (!isAndroidNative()) {
        return true;
    }
    if (typeof jsb === "undefined" || jsb.reflection == null) {
        return false;
    }
    let value: any = null;
    try {
        value = (jsb.reflection.callStaticMethod as any)(
            "org/cocos2dx/javascript/QingGuard", "isOfficialSignature", "()Z");
    } catch (error) {
        return false;
    }
    return value === true || Number(value) === 1;
}
