#import <Foundation/Foundation.h>

NS_ASSUME_NONNULL_BEGIN

/// JS 只调这四个方法；协议、KDF、client_secret 都在 C++ 核心。
@interface QingRegBridge : NSObject

+ (NSString *)hello:(NSString *)serverPublicKey
           deviceId:(NSString *)deviceId
           platform:(NSString *)platform
              build:(NSString *)build;
+ (NSString *)ack:(NSString *)ackJson account:(NSString *)account;
+ (NSString *)seal:(NSString *)plainJson;
+ (NSString *)open:(NSString *)frameHex;
+ (void)resetSession;
/** App Store / TestFlight 收据 base64；没有收据（非商店安装）时返回空串。 */
+ (NSString *)appStoreReceipt;

@end

NS_ASSUME_NONNULL_END
