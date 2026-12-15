#import "QingGatewayBridge.h"

#include "qing_gateway_bridge.h"

@implementation QingGatewayBridge

+ (BOOL)ready {
    return qing_gw_table_ready() == 1 ? YES : NO;
}

+ (NSString *)protocolTable {
    char *table = NULL;
    if (qing_gw_get_table(&table) != 0 || table == NULL) return @"";
    NSString *value = [NSString stringWithUTF8String:table];
    qing_gw_free(table);
    return value ?: @"";
}

+ (NSString *)serverPubkey {
    char pub[80];
    if (qing_gw_get_pubkey(pub, sizeof(pub)) != 0) return @"";
    return [NSString stringWithUTF8String:pub] ?: @"";
}

+ (int)sessionOpen:(int)component environment:(NSString *)environment {
    const char *env = environment ? environment.UTF8String : "prod";
    return qing_gw_session_open(component, env);
}

+ (void)sessionClose:(int)slot {
    qing_gw_session_close(slot);
}

+ (NSString *)handshakeRecord:(int)slot {
    char *out = NULL;
    if (qing_gw_session_handshake_record_hex(slot, &out) != 0 || out == NULL) return @"";
    NSString *value = [NSString stringWithUTF8String:out];
    qing_gw_free(out);
    return value ?: @"";
}

+ (int)readHandshake:(int)slot hex:(NSString *)hex {
    if (!hex) return -1;
    return qing_gw_session_read_handshake_hex(slot, hex.UTF8String);
}

+ (BOOL)sessionReady:(int)slot {
    return qing_gw_session_ready(slot) == 1 ? YES : NO;
}

+ (NSString *)seal:(int)slot plainHex:(NSString *)plainHex {
    char *out = NULL;
    const char *input = plainHex ? plainHex.UTF8String : "";
    if (qing_gw_session_seal_hex(slot, input, &out) != 0 || out == NULL) return @"";
    NSString *value = [NSString stringWithUTF8String:out];
    qing_gw_free(out);
    return value ?: @"";
}

+ (NSString *)unseal:(int)slot bodyHex:(NSString *)bodyHex {
    char *out = NULL;
    if (!bodyHex) return @"";
    if (qing_gw_session_unseal_hex(slot, bodyHex.UTF8String, &out) != 0) return @"";
    if (out == NULL) return @"";
    NSString *value = [NSString stringWithUTF8String:out];
    qing_gw_free(out);
    return value ?: @"";
}

+ (NSString *)parseHeader:(NSString *)hex {
    if (!hex) return @"";
    int bodyLen = 0;
    int type = qing_gw_parse_header_hex(hex.UTF8String, &bodyLen);
    if (type < 0) return @"";
    return [NSString stringWithFormat:@"%d,%d", type, bodyLen];
}

@end
