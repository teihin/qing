#import "QingRegBridge.h"

#include "qing_reg_bridge.h"

#import <Security/Security.h>

static NSString *const QingRegKeyTag = @"com.fireball.qing.regdevice.se.v2";

@implementation QingRegBridge

+ (SecKeyRef)deviceKey {
    NSDictionary *query = @{
        (__bridge id)kSecClass: (__bridge id)kSecClassKey,
        (__bridge id)kSecAttrApplicationTag: [QingRegKeyTag dataUsingEncoding:NSUTF8StringEncoding],
        (__bridge id)kSecAttrKeyType: (__bridge id)kSecAttrKeyTypeECSECPrimeRandom,
        (__bridge id)kSecAttrTokenID: (__bridge id)kSecAttrTokenIDSecureEnclave,
        (__bridge id)kSecReturnRef: @YES,
    };
    CFTypeRef result = NULL;
    if (SecItemCopyMatching((__bridge CFDictionaryRef)query, &result) == errSecSuccess) {
        return (SecKeyRef)result;
    }
    NSDictionary *attributes = @{
        (__bridge id)kSecAttrKeyType: (__bridge id)kSecAttrKeyTypeECSECPrimeRandom,
        (__bridge id)kSecAttrKeySizeInBits: @256,
        // 私钥只生成在 Secure Enclave，不可导出；企业签名/TestFlight 不依赖 App Attest。
        (__bridge id)kSecAttrTokenID: (__bridge id)kSecAttrTokenIDSecureEnclave,
        (__bridge id)kSecPrivateKeyAttrs: @{
            (__bridge id)kSecAttrIsPermanent: @YES,
            (__bridge id)kSecAttrApplicationTag: [QingRegKeyTag dataUsingEncoding:NSUTF8StringEncoding],
            (__bridge id)kSecAttrAccessible: (__bridge id)kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly,
        },
    };
    CFErrorRef error = NULL;
    SecKeyRef key = SecKeyCreateRandomKey((__bridge CFDictionaryRef)attributes, &error);
    return key;
}

+ (NSString *)devicePublicKey {
    SecKeyRef key = [self deviceKey];
    if (!key) return @"";
    SecKeyRef publicKey = SecKeyCopyPublicKey(key);
    if (!publicKey) return @"";
    CFErrorRef error = NULL;
    NSData *raw = CFBridgingRelease(SecKeyCopyExternalRepresentation(publicKey, &error));
    CFRelease(publicKey);
    if (!raw) return @"";
    return [raw base64EncodedStringWithOptions:0];
}

+ (NSString *)sign:(NSString *)message {
    SecKeyRef key = [self deviceKey];
    if (!key) return @"";
    CFErrorRef error = NULL;
    NSData *data = [message dataUsingEncoding:NSUTF8StringEncoding];
    NSData *signature = CFBridgingRelease(SecKeyCreateSignature(
        key, kSecKeyAlgorithmECDSASignatureMessageX962SHA256, (__bridge CFDataRef)data, &error));
    if (!signature) return @"";
    return [signature base64EncodedStringWithOptions:0];
}

+ (NSString *)hello:(NSString *)serverPublicKey
           deviceId:(NSString *)deviceId
           platform:(NSString *)platform
              build:(NSString *)build {
    if (!qing_bridge_ready()) return @"";
    char *value = qing_bridge_hello(serverPublicKey.UTF8String, deviceId.UTF8String,
                                    [self devicePublicKey].UTF8String, platform.UTF8String,
                                    build.UTF8String);
    return [self take:value];
}

+ (NSString *)ack:(NSString *)ackJson account:(NSString *)account {
    char error[128] = {0};
    char *value = qing_bridge_ack(ackJson.UTF8String, account.UTF8String, error, sizeof(error));
    return [self take:value];
}

+ (NSString *)seal:(NSString *)plainJson {
    return [self take:qing_bridge_seal(plainJson.UTF8String)];
}

+ (NSString *)open:(NSString *)frameHex {
    return [self take:qing_bridge_open(frameHex.UTF8String)];
}

+ (void)resetSession { qing_bridge_reset(); }

/**
 * App Store / TestFlight 收据（base64）。
 * 只有从 App Store 或 TestFlight 安装的包才有收据；企业签名、自签、模拟器一律为空。
 * 返回空串表示这一端拿不到可验证材料，服务端按现有放行策略处理。
 */
+ (NSString *)appStoreReceipt {
    NSURL *url = [[NSBundle mainBundle] appStoreReceiptURL];
    if (url == nil) return @"";
    NSData *data = [NSData dataWithContentsOfURL:url];
    if (data.length == 0) return @"";
    return [data base64EncodedStringWithOptions:0];
}



+ (NSString *)take:(char *)value {
    if (!value) return @"";
    NSString *text = [NSString stringWithUTF8String:value];
    qing_bridge_free(value);
    return text ?: @"";
}

@end

// 平台回调：C++ 核心调用。
char *qing_platform_sign_hex(const char *message) {
    NSString *input = message ? [NSString stringWithUTF8String:message] : @"";
    NSString *signature = [QingRegBridge sign:input];
    if (signature.length == 0) return NULL;
    return strdup(signature.UTF8String);
}

char *qing_platform_attest(const char *challenge) {
    (void)challenge;
    return NULL; // iOS 暂不做 L2（三方签名拿不到 App Attest）。
}
