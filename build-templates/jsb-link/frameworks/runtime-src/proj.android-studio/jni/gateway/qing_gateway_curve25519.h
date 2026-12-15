// X25519（RFC 7748）最小实现。
#ifndef QING_GATEWAY_CURVE25519_H
#define QING_GATEWAY_CURVE25519_H

#ifdef __cplusplus
extern "C" {
#endif

// 标量乘：out = scalar * u_point。三者均为 32 字节。
int qing_gw_x25519(unsigned char *out, const unsigned char *scalar,
                   const unsigned char *u_point);

// 由私钥推导公钥（基点为 u=9）。
int qing_gw_x25519_public(unsigned char *pub, const unsigned char *priv);

// 共享密钥。
int qing_gw_x25519_shared(unsigned char *out, const unsigned char *priv,
                          const unsigned char *peer_pub);

#ifdef __cplusplus
}
#endif
#endif
