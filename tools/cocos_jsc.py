import struct, gzip

DELTA = 0x9E3779B9
MASK = 0xFFFFFFFF

def _mx(sum_, y, z, p, e, k):
    return ((((z >> 5) ^ (y << 2)) + ((y >> 3) ^ (z << 4))) ^ ((sum_ ^ y) + (k[(p & 3) ^ e] ^ z))) & MASK

def _key_words(key: bytes):
    k = bytearray(16)
    k[:len(key)] = key[:16]
    return list(struct.unpack('<4I', bytes(k)))

def xxtea_decrypt(raw: bytes, key: bytes):
    """按 Cocos2d-x xxtea.cpp 的 do_xxtea_decrypt 实现。返回 (明文, 是否合法)。"""
    if len(raw) < 8:
        return None
    n = len(raw) // 4
    v = list(struct.unpack('<%dI' % n, raw[:n*4]))
    k = _key_words(key)
    rounds = 6 + 52 // n
    total = (rounds * DELTA) & MASK
    y = v[0]
    while total:
        e = (total >> 2) & 3
        for p in range(n - 1, -1, -1):
            z = v[p - 1] if p > 0 else v[n - 1]
            v[p] = (v[p] - _mx(total, y, z, p, e, k)) & MASK
            y = v[p]
        total = (total - DELTA) & MASK
    # Cocos: 最后一个 uint32 是原始长度
    total_len = n * 4
    m = v[-1]
    if m < total_len - 7 or m > total_len - 4:
        return None
    out = struct.pack('<%dI' % n, *v)[:m]
    return out

def xxtea_encrypt(plain: bytes, key: bytes):
    """按 Cocos2d-x do_xxtea_encrypt：长度写进最后一个 uint32。"""
    length = len(plain)
    pad = (-length) % 4
    body = plain + b'\x00' * pad
    n = len(body) // 4
    v = list(struct.unpack('<%dI' % n, body))
    v.append(length)          # 长度尾
    k = _key_words(key)
    vlen = n + 1
    q = 6 + 52 // vlen
    total = 0
    z = v[vlen - 1]
    while q > 0:
        total = (total + DELTA) & MASK
        e = (total >> 2) & 3
        for p in range(vlen - 1):
            y = v[p + 1]
            v[p] = (v[p] + _mx(total, y, z, p, e, k)) & MASK
            z = v[p]
        y = v[0]
        v[vlen - 1] = (v[vlen - 1] + _mx(total, y, z, vlen - 1, e, k)) & MASK
        z = v[vlen - 1]
        q -= 1
    return struct.pack('<%dI' % vlen, *v)

def jsc_decode(raw: bytes, key: bytes):
    """jsc -> 明文 js"""
    mid = xxtea_decrypt(raw, key)
    if mid is None:
        return None
    return gzip.decompress(mid)

def jsc_encode(js: bytes, key: bytes):
    """明文 js -> jsc"""
    return xxtea_encrypt(gzip.compress(js, compresslevel=9, mtime=0), key)

if __name__ == "__main__":
    key = b"86e2bb60-f89e-4d"
    p = "build/jsb-link/src/settings.jsc"
    raw = open(p,'rb').read()
    js = jsc_decode(raw, key)
    print("解码 OK:", len(js), "字节")
    re = jsc_encode(js, key)
    js2 = jsc_decode(re, key)
    print("回环一致:", js2 == js)
    print("重编码大小:", len(re), " 原始:", len(raw))
