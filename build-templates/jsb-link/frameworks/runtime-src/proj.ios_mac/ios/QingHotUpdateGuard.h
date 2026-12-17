#import <Foundation/Foundation.h>

NS_ASSUME_NONNULL_BEGIN

/**
 * iOS 热更新离线签名守卫（原生可信根，不依赖 App Attest/DeviceCheck）。
 *
 * - 公钥固定在本文件编译出的 Mach-O 中，与 tools/hot_update_signing.py 私钥对应；
 * - 热更新清单 project.manifest / version.manifest 使用 ECDSA P-256 + SHA-256 (.sig)；
 * - 校验规范与 Android QingHotUpdateGuard、Python hot_update_signing.py 逐字节一致；
 * - iOS 12+ 的 Security.framework SecKeyVerifySignature，TestFlight/第三方重签不影响热更密钥；
 * - 只保护热更新内容，不证明 IPA 自身未被改包（这需要服务端/Apple 证明，本次不改 KBE/服务器）。
 */
@interface QingHotUpdateGuard : NSObject

/** 启动时校验 Documents/Remote/project.manifest 的签名及其中脚本/配置的 MD5；失败清理 Remote。 */
+ (BOOL)verifyInstalled;

/** 校验任意本地 manifest 文件的规范化摘要签名（Base64 DER ECDSA）。 */
+ (BOOL)verifyManifestSignature:(NSString *)manifestPath signatureBase64:(NSString *)signatureBase64;

/** 校验下载/落盘文件与签名清单中的 MD5 是否一致。 */
+ (BOOL)verifyFileMd5:(NSString *)filePath expectedMd5:(NSString *)expectedMd5;

@end

NS_ASSUME_NONNULL_END
