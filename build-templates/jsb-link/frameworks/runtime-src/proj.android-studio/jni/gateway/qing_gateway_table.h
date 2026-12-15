// 自动生成，勿手改。生成命令：python3 tools/gen_protocol_native.py --write
//
// 静态协议表与网关公钥编进原生层，避免出现在 JS 源码里。
#ifndef QING_GATEWAY_TABLE_H
#define QING_GATEWAY_TABLE_H

#include <stddef.h>

#ifdef __cplusplus
extern "C" {
#endif

// 静态协议表（UTF-8 JSON，长度不含结尾 NUL）
extern const unsigned char qing_gateway_protocol_table[];
extern const unsigned int qing_gateway_protocol_table_len;

// 网关静态公钥（X25519，32 字节）
extern const unsigned char qing_gateway_server_pubkey[32];

#ifdef __cplusplus
}
#endif
#endif
