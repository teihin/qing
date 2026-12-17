#import "QingHotUpdateGuard.h"

#import <CommonCrypto/CommonDigest.h>
#import <Security/Security.h>
#import <string.h>

// 同一把 P-256 公钥的 ANSI X9.63 未压缩点格式（04||X||Y，65 字节）；
// 由 Android/Python 使用的 SPKI DER 公钥去掉 26 字节头得到，对应同一私钥。
static NSString *const kQingHotUpdatePublicKeyX963Base64 =
    @"BA8z1M4lfj/v1qSmjDyIkoj4Cx2+H52Ug9KSumPGjkkcDVhxZADScP7czqyzY1GxbtPf8V0D7m5lpH9GIIDsNvw=";

static NSString *const kQingHotUpdateCanonicalHeader = @"QING-HOT-MANIFEST-V1";
static NSUInteger const kQingHotUpdateMaxManifestBytes = 16u * 1024u * 1024u;
static NSUInteger const kQingHotUpdateMaxSignatureBytes = 4096u;

static BOOL QingHUGIsBool(id value) {
    return value != nil && CFGetTypeID((__bridge CFTypeRef)value) == CFBooleanGetTypeID();
}

static BOOL QingHUGIsIntegerNumber(id value) {
    if (![value isKindOfClass:[NSNumber class]] || QingHUGIsBool(value)) {
        return NO;
    }
    return !CFNumberIsFloatType((__bridge CFNumberRef)value);
}

static BOOL QingHUGIsHexMd5(NSString *value) {
    if (value.length != 32) {
        return NO;
    }
    const char *chars = value.UTF8String;
    if (chars == NULL || strlen(chars) != 32) {
        return NO;
    }
    for (NSUInteger i = 0; i < 32; i++) {
        char ch = chars[i];
        BOOL ok = (ch >= '0' && ch <= '9') || (ch >= 'a' && ch <= 'f') || (ch >= 'A' && ch <= 'F');
        if (!ok) {
            return NO;
        }
    }
    return YES;
}

static BOOL QingHUGIsAllowedRootKey(NSString *key) {
    return [key isEqualToString:@"version"] || [key isEqualToString:@"packageUrl"] ||
           [key isEqualToString:@"remoteManifestUrl"] || [key isEqualToString:@"remoteVersionUrl"] ||
           [key isEqualToString:@"searchPaths"] || [key isEqualToString:@"assets"] ||
           [key isEqualToString:@"updating"];
}

static BOOL QingHUGIsAllowedAssetKey(NSString *key) {
    return [key isEqualToString:@"size"] || [key isEqualToString:@"md5"] ||
           [key isEqualToString:@"compressed"] || [key isEqualToString:@"downloadState"];
}

static NSString * _Nullable QingHUGRequiredString(NSDictionary *object, NSString *key) {
    id value = object[key];
    if (![value isKindOfClass:[NSString class]]) {
        return nil;
    }
    return (NSString *)value;
}

/**
 * 规范化文本，必须与 Python canonical_manifest_bytes / Java canonicalManifestBytes 逐字节一致。
 * 只允许生成器字段 + Cocos 运行时写回的 updating / downloadState；出现 path/group 等未知字段直接拒绝。
 */
static NSData * _Nullable QingHUGCanonicalManifest(NSDictionary *root) {
    if (![root isKindOfClass:[NSDictionary class]]) {
        return nil;
    }
    for (id keyObj in root) {
        if (![keyObj isKindOfClass:[NSString class]] || !QingHUGIsAllowedRootKey((NSString *)keyObj)) {
            return nil;
        }
    }
    if (root[@"updating"] != nil && !QingHUGIsBool(root[@"updating"])) {
        return nil;
    }
    NSString *version = QingHUGRequiredString(root, @"version");
    NSString *packageUrl = QingHUGRequiredString(root, @"packageUrl");
    NSString *remoteManifestUrl = QingHUGRequiredString(root, @"remoteManifestUrl");
    NSString *remoteVersionUrl = QingHUGRequiredString(root, @"remoteVersionUrl");
    if (version == nil || packageUrl == nil || remoteManifestUrl == nil || remoteVersionUrl == nil) {
        return nil;
    }
    NSMutableString *out = [NSMutableString stringWithCapacity:4096];
    [out appendString:kQingHotUpdateCanonicalHeader];
    [out appendString:@"\n"];
    [out appendFormat:@"version=%@\n", version];
    [out appendFormat:@"packageUrl=%@\n", packageUrl];
    [out appendFormat:@"remoteManifestUrl=%@\n", remoteManifestUrl];
    [out appendFormat:@"remoteVersionUrl=%@\n", remoteVersionUrl];
    [out appendString:@"searchPaths="];
    id pathsObject = root[@"searchPaths"];
    if (pathsObject != nil) {
        if (![pathsObject isKindOfClass:[NSArray class]]) {
            return nil;
        }
        NSArray *paths = (NSArray *)pathsObject;
        for (NSUInteger i = 0; i < paths.count; i++) {
            id item = paths[i];
            if (![item isKindOfClass:[NSString class]]) {
                return nil;
            }
            if (i > 0) {
                [out appendString:@"\x1f"];
            }
            [out appendString:(NSString *)item];
        }
    }
    [out appendString:@"\n"];
    id assetsObject = root[@"assets"];
    NSDictionary *assets = @{};
    if (assetsObject != nil) {
        if (![assetsObject isKindOfClass:[NSDictionary class]]) {
            return nil;
        }
        assets = (NSDictionary *)assetsObject;
    }
    NSArray<NSString *> *keys = [[assets allKeys] sortedArrayUsingSelector:@selector(compare:)];
    [out appendFormat:@"assets=%lu\n", (unsigned long)keys.count];
    for (NSString *key in keys) {
        if (![key isKindOfClass:[NSString class]]) {
            return nil;
        }
        id entryObject = assets[key];
        if (![entryObject isKindOfClass:[NSDictionary class]]) {
            return nil;
        }
        NSDictionary *entry = (NSDictionary *)entryObject;
        for (id nameObj in entry) {
            if (![nameObj isKindOfClass:[NSString class]] || !QingHUGIsAllowedAssetKey((NSString *)nameObj)) {
                return nil;
            }
        }
        id md5Object = entry[@"md5"];
        if (![md5Object isKindOfClass:[NSString class]]) {
            return nil;
        }
        NSString *md5 = [(NSString *)md5Object lowercaseString];
        if (!QingHUGIsHexMd5(md5)) {
            return nil;
        }
        id sizeObject = entry[@"size"];
        if (!QingHUGIsIntegerNumber(sizeObject)) {
            return nil;
        }
        long long size = [sizeObject longLongValue];
        if (size < 0) {
            return nil;
        }
        BOOL compressed = NO;
        id compressedObject = entry[@"compressed"];
        if (compressedObject != nil) {
            if (!QingHUGIsBool(compressedObject)) {
                return nil;
            }
            compressed = [compressedObject boolValue];
        }
        id stateObject = entry[@"downloadState"];
        if (stateObject != nil && !QingHUGIsIntegerNumber(stateObject)) {
            return nil;
        }
        [out appendFormat:@"%@\t%lld\t%@\t%@\n", key, size, md5, compressed ? @"1" : @"0"];
    }
    return [out dataUsingEncoding:NSUTF8StringEncoding];
}

static NSData * _Nullable QingHUGReadData(NSString *path, NSUInteger maxBytes) {
    if (path.length == 0) {
        return nil;
    }
    NSError *error = nil;
    NSData *data = [NSData dataWithContentsOfFile:path options:NSDataReadingMappedIfSafe error:&error];
    if (data == nil || data.length > maxBytes) {
        return nil;
    }
    return data;
}

static BOOL QingHUGVerifyDerSignature(NSData *message, NSString *signatureBase64) {
    if (message == nil || signatureBase64.length == 0) {
        return NO;
    }
    NSData *signature = [[NSData alloc] initWithBase64EncodedString:signatureBase64
                                                             options:NSDataBase64DecodingIgnoreUnknownCharacters];
    NSData *publicDer = [[NSData alloc] initWithBase64EncodedString:kQingHotUpdatePublicKeyX963Base64
                                                              options:NSDataBase64DecodingIgnoreUnknownCharacters];
    if (signature.length == 0 || publicDer.length == 0) {
        return NO;
    }
    NSDictionary *attributes = @{
        (__bridge id)kSecAttrKeyType: (__bridge id)kSecAttrKeyTypeECSECPrimeRandom,
        (__bridge id)kSecAttrKeyClass: (__bridge id)kSecAttrKeyClassPublic
    };
    CFErrorRef keyError = NULL;
    SecKeyRef publicKey = SecKeyCreateWithData((__bridge CFDataRef)publicDer,
                                               (__bridge CFDictionaryRef)attributes, &keyError);
    if (publicKey == NULL) {
        if (keyError != NULL) {
            CFRelease(keyError);
        }
        return NO;
    }
    CFErrorRef verifyError = NULL;
    BOOL verified = SecKeyVerifySignature(publicKey,
                                          kSecKeyAlgorithmECDSASignatureMessageX962SHA256,
                                          (__bridge CFDataRef)message,
                                          (__bridge CFDataRef)signature,
                                          &verifyError) ? YES : NO;
    if (verifyError != NULL) {
        CFRelease(verifyError);
    }
    CFRelease(publicKey);
    return verified;
}

static NSString * _Nullable QingHUGMd5HexOfFile(NSString *path) {
    NSFileHandle *handle = [NSFileHandle fileHandleForReadingAtPath:path];
    if (handle == nil) {
        return nil;
    }
    CC_MD5_CTX context;
    CC_MD5_Init(&context);
    BOOL failed = NO;
    @try {
        while (YES) {
            @autoreleasepool {
                NSData *chunk = [handle readDataOfLength:64u * 1024u];
                if (chunk.length == 0) {
                    break;
                }
                CC_MD5_Update(&context, chunk.bytes, (CC_LONG)chunk.length);
            }
        }
    } @catch (NSException *exception) {
        failed = YES;
    }
    @try {
        [handle closeFile];
    } @catch (NSException *exception) {
        failed = YES;
    }
    if (failed) {
        return nil;
    }
    unsigned char digest[CC_MD5_DIGEST_LENGTH];
    CC_MD5_Final(digest, &context);
    NSMutableString *hex = [NSMutableString stringWithCapacity:CC_MD5_DIGEST_LENGTH * 2];
    for (int i = 0; i < CC_MD5_DIGEST_LENGTH; i++) {
        [hex appendFormat:@"%02x", digest[i]];
    }
    return hex;
}

static void QingHUGRemoveCache(NSString *remoteDir) {
    if (remoteDir.length == 0) {
        return;
    }
    NSError *error = nil;
    [[NSFileManager defaultManager] removeItemAtPath:remoteDir error:&error];
}

static NSString * _Nullable QingHUGRemoteDirectory(void) {
    NSArray<NSString *> *documents = NSSearchPathForDirectoriesInDomains(NSDocumentDirectory, NSUserDomainMask, YES);
    NSString *base = documents.firstObject;
    if (base.length == 0) {
        return nil;
    }
    // 与 Cocos FileUtilsApple::getWritablePath()+"Remote" 一致（Documents/Remote）。
    return [base stringByAppendingPathComponent:@"Remote"];
}

@implementation QingHotUpdateGuard

+ (BOOL)verifyInstalled
{
    NSString *remoteDir = QingHUGRemoteDirectory();
    if (remoteDir.length == 0) {
        return NO;
    }
    @try {
        NSString *manifestPath = [remoteDir stringByAppendingPathComponent:@"project.manifest"];
        NSString *signaturePath = [manifestPath stringByAppendingString:@".sig"];
        NSFileManager *fileManager = [NSFileManager defaultManager];
        BOOL isDirectory = NO;
        if (![fileManager fileExistsAtPath:manifestPath isDirectory:&isDirectory] || isDirectory ||
            ![fileManager fileExistsAtPath:signaturePath isDirectory:&isDirectory] || isDirectory) {
            // 未签名/残缺缓存直接清理，回退安装包内置资源。
            QingHUGRemoveCache(remoteDir);
            return NO;
        }
        NSData *signatureData = QingHUGReadData(signaturePath, kQingHotUpdateMaxSignatureBytes);
        NSData *manifestData = QingHUGReadData(manifestPath, kQingHotUpdateMaxManifestBytes);
        if (signatureData == nil || manifestData == nil) {
            QingHUGRemoveCache(remoteDir);
            return NO;
        }
        NSString *signature = [[NSString alloc] initWithData:signatureData encoding:NSUTF8StringEncoding];
        signature = [signature stringByTrimmingCharactersInSet:[NSCharacterSet whitespaceAndNewlineCharacterSet]];
        NSError *jsonError = nil;
        id rootObject = [NSJSONSerialization JSONObjectWithData:manifestData options:0 error:&jsonError];
        if (![rootObject isKindOfClass:[NSDictionary class]]) {
            QingHUGRemoveCache(remoteDir);
            return NO;
        }
        NSDictionary *root = (NSDictionary *)rootObject;
        NSData *canonical = QingHUGCanonicalManifest(root);
        if (canonical == nil || !QingHUGVerifyDerSignature(canonical, signature)) {
            QingHUGRemoveCache(remoteDir);
            return NO;
        }
        id assetsObject = root[@"assets"];
        if (![assetsObject isKindOfClass:[NSDictionary class]]) {
            QingHUGRemoveCache(remoteDir);
            return NO;
        }
        NSDictionary *assets = (NSDictionary *)assetsObject;
        NSString *resolvedRemote = [[remoteDir stringByStandardizingPath] stringByResolvingSymlinksInPath];
        NSString *resolvedPrefix = [resolvedRemote stringByAppendingString:@"/"];
        NSUInteger verifiedCount = 0;
        for (id keyObject in assets) {
            if (![keyObject isKindOfClass:[NSString class]]) {
                QingHUGRemoveCache(remoteDir);
                return NO;
            }
            NSString *relative = (NSString *)keyObject;
            NSString *lower = relative.lowercaseString;
            if (![lower hasSuffix:@".jsc"] && ![lower hasSuffix:@".js"] && ![lower hasSuffix:@".json"]) {
                continue;
            }
            if ([relative hasPrefix:@"/"] || [relative.pathComponents containsObject:@".."]) {
                QingHUGRemoveCache(remoteDir);
                return NO;
            }
            id entryObject = assets[relative];
            if (![entryObject isKindOfClass:[NSDictionary class]]) {
                QingHUGRemoveCache(remoteDir);
                return NO;
            }
            NSDictionary *entry = (NSDictionary *)entryObject;
            id md5Object = entry[@"md5"];
            if (![md5Object isKindOfClass:[NSString class]]) {
                QingHUGRemoveCache(remoteDir);
                return NO;
            }
            NSString *expectedMd5 = [(NSString *)md5Object lowercaseString];
            if (!QingHUGIsHexMd5(expectedMd5)) {
                QingHUGRemoveCache(remoteDir);
                return NO;
            }
            id sizeObject = entry[@"size"];
            if (!QingHUGIsIntegerNumber(sizeObject)) {
                QingHUGRemoveCache(remoteDir);
                return NO;
            }
            long long expectedSize = [sizeObject longLongValue];
            if (expectedSize < 0) {
                QingHUGRemoveCache(remoteDir);
                return NO;
            }
            BOOL compressed = NO;
            id compressedObject = entry[@"compressed"];
            if (compressedObject != nil) {
                if (!QingHUGIsBool(compressedObject)) {
                    QingHUGRemoveCache(remoteDir);
                    return NO;
                }
                compressed = [compressedObject boolValue];
            }
            NSString *targetPath = [remoteDir stringByAppendingPathComponent:relative];
            NSString *resolvedTarget = [[targetPath stringByStandardizingPath] stringByResolvingSymlinksInPath];
            if (![resolvedTarget hasPrefix:resolvedPrefix]) {
                QingHUGRemoveCache(remoteDir);
                return NO;
            }
            BOOL targetIsDirectory = NO;
            BOOL targetExists = [fileManager fileExistsAtPath:targetPath isDirectory:&targetIsDirectory];
            if (!targetExists) {
                // 增量热更只下载变化的文件，未变化的脚本仍在 App 内置资源里，
                // 这里不能当作“文件缺失”处理，否则每次更新完都会被判失败并清缓存重下（循环热更）。
                continue;
            }
            if (targetIsDirectory) {
                QingHUGRemoveCache(remoteDir);
                return NO;
            }
            if (!compressed) {
                NSDictionary<NSFileAttributeKey, id> *attributes =
                    [fileManager attributesOfItemAtPath:targetPath error:nil];
                NSNumber *fileSize = attributes[NSFileSize];
                if (fileSize == nil || [fileSize longLongValue] != expectedSize) {
                    QingHUGRemoveCache(remoteDir);
                    return NO;
                }
            }
            NSString *actualMd5 = QingHUGMd5HexOfFile(targetPath);
            if (actualMd5 == nil || ![actualMd5 isEqualToString:expectedMd5]) {
                QingHUGRemoveCache(remoteDir);
                return NO;
            }
            verifiedCount++;
        }
        NSLog(@"[QingHotUpdateGuard] hot-update cache verified, scripts=%lu", (unsigned long)verifiedCount);
        return YES;
    } @catch (NSException *exception) {
        NSLog(@"[QingHotUpdateGuard] verifyInstalled failed: %@", exception.reason);
        QingHUGRemoveCache(remoteDir);
        return NO;
    }
}

+ (BOOL)verifyManifestSignature:(NSString *)manifestPath signatureBase64:(NSString *)signatureBase64
{
    @try {
        if (manifestPath.length == 0 || signatureBase64.length == 0) {
            return NO;
        }
        NSData *manifestData = QingHUGReadData(manifestPath, kQingHotUpdateMaxManifestBytes);
        if (manifestData == nil) {
            return NO;
        }
        NSError *jsonError = nil;
        id rootObject = [NSJSONSerialization JSONObjectWithData:manifestData options:0 error:&jsonError];
        if (![rootObject isKindOfClass:[NSDictionary class]]) {
            return NO;
        }
        NSData *canonical = QingHUGCanonicalManifest((NSDictionary *)rootObject);
        if (canonical == nil) {
            return NO;
        }
        NSString *trimmed = [signatureBase64 stringByTrimmingCharactersInSet:[NSCharacterSet whitespaceAndNewlineCharacterSet]];
        return QingHUGVerifyDerSignature(canonical, trimmed);
    } @catch (NSException *exception) {
        return NO;
    }
}

+ (BOOL)verifyFileMd5:(NSString *)filePath expectedMd5:(NSString *)expectedMd5
{
    @try {
        if (filePath.length == 0 || expectedMd5.length != 32) {
            return NO;
        }
        NSString *expected = expectedMd5.lowercaseString;
        if (!QingHUGIsHexMd5(expected)) {
            return NO;
        }
        BOOL isDirectory = NO;
        if (![[NSFileManager defaultManager] fileExistsAtPath:filePath isDirectory:&isDirectory] || isDirectory) {
            return NO;
        }
        NSString *actual = QingHUGMd5HexOfFile(filePath);
        return actual != nil && [actual isEqualToString:expected];
    } @catch (NSException *exception) {
        return NO;
    }
}

@end
