#import <Foundation/Foundation.h>

NS_ASSUME_NONNULL_BEGIN

/// 安全网关原生桥：静态协议表、网关公钥与 Noise 会话都在原生层。
/// 会话用 int 槽位（0=loginapp，1=baseapp），二进制数据走 hex 字符串。
@interface QingGatewayBridge : NSObject

+ (BOOL)ready;
+ (NSString *)protocolTable;
+ (NSString *)serverPubkey;
+ (int)sessionOpen:(int)component environment:(NSString *)environment;
+ (void)sessionClose:(int)slot;
+ (NSString *)handshakeRecord:(int)slot;
+ (int)readHandshake:(int)slot hex:(NSString *)hex;
+ (BOOL)sessionReady:(int)slot;
+ (NSString *)seal:(int)slot plainHex:(NSString *)plainHex;
+ (NSString *)unseal:(int)slot bodyHex:(NSString *)bodyHex;
+ (NSString *)parseHeader:(NSString *)hex;

@end

NS_ASSUME_NONNULL_END
