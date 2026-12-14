#import <Foundation/Foundation.h>

NS_ASSUME_NONNULL_BEGIN

@interface QingDeviceBridge : NSObject

+ (NSString *)GetDeviceId;
+ (NSString *)RandomHex:(int)byteCount;

@end

NS_ASSUME_NONNULL_END
