// iOS/macOS 平台后端：ECDH(P-256) 用 Security，AES-GCM/SHA/HMAC/HKDF 用 CommonCrypto。
// 私钥只在本文件内的临时结构里存在，不经过 JS。
#import <Foundation/Foundation.h>
#import <Security/Security.h>
#import <CommonCrypto/CommonCryptor.h>
#import <CommonCrypto/CommonDigest.h>
#import <CommonCrypto/CommonHMAC.h>

#include "qing_reg_crypto.h"

#include <cstring>
#include <vector>

namespace {
SecKeyRef g_private_key = NULL;

NSData *data_from(const std::vector<uint8_t> &value) {
    return [NSData dataWithBytes:value.data() length:value.size()];
}
}  // namespace

int qing_ecdh_generate(std::vector<uint8_t> *priv, std::vector<uint8_t> *pub) {
    CFErrorRef error = NULL;
    SecAccessControlRef access = SecAccessControlCreateWithFlags(
        kCFAllocatorDefault, kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly,
        kSecAccessControlPrivateKeyUsage, &error);
    if (!access) return -1;
    NSDictionary *attributes = @{
        (__bridge id)kSecAttrKeyType: (__bridge id)kSecAttrKeyTypeECSECPrimeRandom,
        (__bridge id)kSecAttrKeySizeInBits: @256,
        (__bridge id)kSecAttrTokenID: (__bridge id)kSecAttrTokenIDSecureEnclave,
        (__bridge id)kSecPrivateKeyAttrs: @{
            (__bridge id)kSecAttrIsPermanent: @NO,
            (__bridge id)kSecAttrAccessControl: (__bridge id)access,
        },
    };
    SecKeyRef key = SecKeyCreateRandomKey((__bridge CFDictionaryRef)attributes, &error);
    if (!key) {
        // Secure Enclave 不可用时退回普通 Keychain 密钥。
        attributes = @{
            (__bridge id)kSecAttrKeyType: (__bridge id)kSecAttrKeyTypeECSECPrimeRandom,
            (__bridge id)kSecAttrKeySizeInBits: @256,
        };
        key = SecKeyCreateRandomKey((__bridge CFDictionaryRef)attributes, &error);
    }
    CFRelease(access);
    if (!key) return -2;
    if (g_private_key) CFRelease(g_private_key);
    g_private_key = key;

    SecKeyRef publicKey = SecKeyCopyPublicKey(key);
    CFErrorRef exportError = NULL;
    NSData *raw = CFBridgingRelease(SecKeyCopyExternalRepresentation(publicKey, &exportError));
    CFRelease(publicKey);
    if (!raw) return -3;
    const uint8_t *bytes = (const uint8_t *)raw.bytes;
    pub->assign(bytes, bytes + raw.length);
    priv->assign(1, 0);
    return 0;
}

void qing_ecdh_keep(const std::vector<uint8_t> &) {
    // 私钥已保存在 g_private_key。
}

int qing_ecdh_shared_take(const std::vector<uint8_t> &peer_pub, std::vector<uint8_t> *out) {
    if (!g_private_key || peer_pub.size() != 65) return -1;
    NSDictionary *attributes = @{
        (__bridge id)kSecAttrKeyType: (__bridge id)kSecAttrKeyTypeECSECPrimeRandom,
        (__bridge id)kSecAttrKeyClass: (__bridge id)kSecAttrKeyClassPublic,
        (__bridge id)kSecAttrKeySizeInBits: @256,
    };
    CFErrorRef error = NULL;
    SecKeyRef peer = SecKeyCreateWithData((__bridge CFDataRef)data_from(peer_pub),
                                          (__bridge CFDictionaryRef)attributes, &error);
    if (!peer) return -2;
    NSDictionary *params = @{ (__bridge id)kSecKeyKeyExchangeParameterRequestedSize: @32 };
    CFErrorRef exchangeError = NULL;
    NSData *shared = CFBridgingRelease(SecKeyCopyKeyExchangeResult(
        g_private_key, kSecKeyAlgorithmECDHKeyExchangeStandard,
        peer, (__bridge CFDictionaryRef)params, &exchangeError));
    CFRelease(peer);
    if (!shared) return -3;
    const uint8_t *bytes = (const uint8_t *)shared.bytes;
    out->assign(bytes, bytes + shared.length);
    return 0;
}

int qing_random_bytes(uint8_t *out, size_t len) {
    return SecRandomCopyBytes(kSecRandomDefault, len, out) == errSecSuccess ? 0 : -1;
}

void qing_debug_log(const char *tag, const char *message) {
    NSLog(@"[%s] %s", tag ? tag : "QingReg", message ? message : "");
}
