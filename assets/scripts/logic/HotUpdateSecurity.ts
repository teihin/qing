// ============================================================================
// 热更新完整性校验（Android / iOS 原生可信根）
//
// - 清单 project.manifest / version.manifest 由离线私钥（ECDSA P-256/SHA-256）
//   各生成同名 .sig 文件；客户端原生 QingHotUpdateGuard 内置固定公钥验签。
// - 下载完成每个资源时，verifyFileMd5() 按已签名清单里的 md5 校验落盘文件。
// - 启动时 main.js 调用 QingHotUpdateGuard.verifyInstalled() 验缓存清单与脚本。
// - Android 走 org/cocos2dx/javascript/QingHotUpdateGuard；iOS 走同名 ObjC++ 类。
// - 其他平台返回 false（不应用热更新，回退内置资源）。
// ============================================================================

declare const jsb: any;
declare const cc: any;

const ANDROID_HOT_UPDATE_GUARD = "org/cocos2dx/javascript/QingHotUpdateGuard";
const IOS_HOT_UPDATE_GUARD = "QingHotUpdateGuard";

export interface HotUpdateSignatures {
    manifestSignature: string;
    versionSignature: string;
    /** 远端 version.manifest 原始内容（缓存用于引擎清理临时文件后复核签名）。 */
    versionManifestText: string;
    remoteManifestUrl: string;
    remoteVersionUrl: string;
}

function isAndroidNative(): boolean {
    return typeof cc !== "undefined" && cc.sys != null && cc.sys.os === cc.sys.OS_ANDROID;
}

function isIosNative(): boolean {
    return typeof cc !== "undefined" && cc.sys != null && cc.sys.os === cc.sys.OS_IOS;
}

function callGuardBool(androidMethod: string, androidSignature: string, iosSelector: string, ...args: any[]): boolean {
    if (typeof jsb === "undefined" || jsb.reflection == null) {
        return false;
    }
    try {
        let value: any;
        if (isAndroidNative()) {
            value = (jsb.reflection.callStaticMethod as any)(ANDROID_HOT_UPDATE_GUARD, androidMethod, androidSignature, ...args);
        } else if (isIosNative()) {
            value = (jsb.reflection.callStaticMethod as any)(IOS_HOT_UPDATE_GUARD, iosSelector, ...args);
        } else {
            return false;
        }
        return value === true || Number(value) === 1;
    } catch (error) {
        return false;
    }
}

/** 校验已安装热更新缓存（清单签名 + 清单内脚本/配置 md5）。仅 Android / iOS 原生可用。 */
export function verifyInstalledHotUpdate(): boolean {
    return callGuardBool("verifyInstalled", "()Z", "verifyInstalled");
}

/** 校验下载后的清单文件原始字节与远端 .sig 签名是否匹配。 */
export function verifyDownloadedManifest(manifestPath: string, signatureBase64: string): boolean {
    if (!signatureBase64) return false;
    return callGuardBool("verifyManifestSignature", "(Ljava/lang/String;Ljava/lang/String;)Z",
        "verifyManifestSignature:signatureBase64:", manifestPath, signatureBase64);
}

/** 校验下载完成的资源文件与签名清单里的 md5 是否一致。 */
export function verifyDownloadedFileMd5(filePath: string, expectedMd5: string): boolean {
    if (!expectedMd5) return false;
    return callGuardBool("verifyFileMd5", "(Ljava/lang/String;Ljava/lang/String;)Z",
        "verifyFileMd5:expectedMd5:", filePath, expectedMd5);
}

function fetchText(url: string, timeoutMs: number): Promise<string> {
    return new Promise<string>((resolve, reject) => {
        let finished = false;
        let timer: any = null;
        let xhr: XMLHttpRequest = null;
        const finish = (ok: boolean, value: any) => {
            if (finished) return;
            finished = true;
            if (timer != null) clearTimeout(timer);
            if (ok) resolve(String(value));
            else reject(new Error(String(value)));
        };
        try {
            xhr = new XMLHttpRequest();
            xhr.open("GET", url, true);
            xhr.onreadystatechange = () => {
                if (xhr.readyState !== 4) return;
                if (xhr.status >= 200 && xhr.status < 300) finish(true, String(xhr.responseText || "").trim());
                else finish(false, "HTTP " + xhr.status);
            };
            xhr.onerror = () => finish(false, "network");
            timer = setTimeout(() => {
                try { xhr.abort(); } catch (error) { /* ignore */ }
                finish(false, "timeout");
            }, timeoutMs);
            xhr.send();
        } catch (error) {
            finish(false, "xhr:" + error);
        }
    });
}

/** 读取本地签名清单里的远端地址，下载两份 manifest.sig 到内存（不信任未签名的远端清单内容）。 */
export function fetchRemoteSignatures(localManifestPath: string, timeoutMs: number): Promise<HotUpdateSignatures> {
    return new Promise<HotUpdateSignatures>((resolve, reject) => {
        let raw = "";
        try {
            raw = String(jsb.fileUtils.getStringFromFile(localManifestPath) || "");
        } catch (error) {
            reject(new Error("local manifest unreadable"));
            return;
        }
        let parsed: any = null;
        try { parsed = JSON.parse(raw); } catch (error) { parsed = null; }
        if (parsed == null || typeof parsed !== "object") {
            reject(new Error("local manifest invalid"));
            return;
        }
        const remoteManifestUrl = String(parsed.remoteManifestUrl || "");
        const remoteVersionUrl = String(parsed.remoteVersionUrl || "");
        if (!remoteManifestUrl || !remoteVersionUrl) {
            reject(new Error("remote manifest urls missing"));
            return;
        }
        Promise.all([
            fetchText(remoteManifestUrl + ".sig", timeoutMs),
            fetchText(remoteVersionUrl + ".sig", timeoutMs),
            fetchText(remoteVersionUrl, timeoutMs),
        ]).then((values) => {
            const manifestSig = String(values[0] || "").trim();
            const versionSig = String(values[1] || "").trim();
            const versionManifestText = String(values[2] || "");
            if (!manifestSig || !versionSig || !versionManifestText.trim()) {
                reject(new Error("empty signature"));
                return;
            }
            resolve({ manifestSignature: manifestSig, versionSignature: versionSig,
                versionManifestText: versionManifestText, remoteManifestUrl, remoteVersionUrl });
        }).catch((error) => reject(error));
    });
}
