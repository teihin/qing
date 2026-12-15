// 安全网关桥接：把静态协议表、网关公钥与 Noise 会话暴露给 JS。
//
// 关键约束（真机崩溃后修正）：
//   Cocos 2.4 的 jsb.reflection.callStaticMethod **不支持 64 位句柄**，
//   long 参数/返回值会被截断并按 int32 符号扩展，导致 delete 野指针崩溃
//   （实测 fault addr 0xffffffffb524ea00）。
//   因此会话不再用指针句柄，改为固定槽位索引：
//     slot 0 = loginapp，slot 1 = baseapp
//   同时所有二进制数据改走 hex 字符串，与 QingRegBridge 保持一致。
#ifndef QING_GATEWAY_BRIDGE_H
#define QING_GATEWAY_BRIDGE_H

#include <stddef.h>

#ifdef __cplusplus
extern "C" {
#endif

#define QING_GW_SLOT_COUNT 2

/** 静态协议表是否可用（1 = 可用）。 */
int qing_gw_table_ready(void);

/** 取静态协议表 JSON（调用方 qing_gw_free）。 */
int qing_gw_get_table(char **out);

/** 取网关静态公钥（32 字节 hex，65 字符含结尾 NUL）。 */
int qing_gw_get_pubkey(char *out, size_t out_cap);

/** 释放桥接返回的字符串。 */
void qing_gw_free(char *value);

/**
 * 开始一次会话的 Noise NK 握手。
 * @param component 1 = loginapp，2 = baseapp
 * @param environment "prod" | "test"
 * @return 槽位索引（0/1）；失败返回 -1
 */
int qing_gw_session_open(int component, const char *environment);

/** 关闭槽位会话并清零密钥。 */
void qing_gw_session_close(int slot);

/**
 * 生成第一条握手记录（type=1，含 6 字节头），输出 hex。
 * @param out 调用方 qing_gw_free
 */
int qing_gw_session_handshake_record_hex(int slot, char **out);

/** 处理对端第二条握手消息（hex 输入）。 */
int qing_gw_session_read_handshake_hex(int slot, const char *hex);

/** 握手是否完成（1 = 完成）。 */
int qing_gw_session_ready(int slot);

/**
 * 加密业务明文，自动分片，输出**已含记录头**的 hex。
 * @param plain_hex 业务明文 hex
 */
int qing_gw_session_seal_hex(int slot, const char *plain_hex, char **out);

/**
 * 解密一条 type=2 记录 body（hex），按 more 重组。
 * 只有完整业务消息才输出 hex；分片未齐时 *out 为 NULL。
 */
int qing_gw_session_unseal_hex(int slot, const char *body_hex, char **out);

/**
 * 解析 6 字节记录头。
 * @return type（1/2/3）；非法返回 -1。body_len 通过 out 返回。
 */
int qing_gw_parse_header_hex(const char *hex, int *body_len);

#ifdef __cplusplus
}
#endif
#endif
