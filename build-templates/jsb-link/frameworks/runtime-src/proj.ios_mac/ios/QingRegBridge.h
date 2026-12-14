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
+ (NSString *)proof:(NSString *)salt
              build:(NSString *)build
           platform:(NSString *)platform
           deviceId:(NSString *)deviceId
          devicePub:(NSString *)devicePub
             cnonce:(NSString *)cnonce
               cpub:(NSString *)cpub;
+ (void)resetSession;
+ (NSNumber *)ready;

@end

NS_ASSUME_NONNULL_END
