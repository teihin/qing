package regsecure

import (
	"crypto/aes"
	"crypto/cipher"
	"crypto/ecdh"
	"crypto/ecdsa"
	"crypto/elliptic"
	"crypto/hmac"
	"crypto/rand"
	"crypto/sha256"
	"crypto/x509"
	"encoding/base64"
	"encoding/binary"
	"encoding/hex"
	"errors"
	"io"
	"math/big"
	"strings"
	"time"

	"golang.org/x/crypto/hkdf"
)

// GenerateSigningKey 生成服务端长期签名密钥（P-256）。
func GenerateSigningKey() (*ecdsa.PrivateKey, error) {
	return ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
}

// EncodeSigningKey 把私钥编码为 base64(PKCS8)，用于配置文件。
func EncodeSigningKey(key *ecdsa.PrivateKey) (string, error) {
	if key == nil {
		return "", errors.New("regsecure: nil signing key")
	}
	der, err := x509.MarshalPKCS8PrivateKey(key)
	if err != nil {
		return "", err
	}
	return base64.StdEncoding.EncodeToString(der), nil
}

// DecodeSigningKey 从 base64(PKCS8) 还原私钥。
func DecodeSigningKey(value string) (*ecdsa.PrivateKey, error) {
	der, err := base64.StdEncoding.DecodeString(strings.TrimSpace(value))
	if err != nil {
		return nil, err
	}
	parsed, err := x509.ParsePKCS8PrivateKey(der)
	if err != nil {
		return nil, err
	}
	key, ok := parsed.(*ecdsa.PrivateKey)
	if !ok || key.Curve != elliptic.P256() {
		return nil, errors.New("regsecure: signing key must be P-256")
	}
	return key, nil
}

// SigningPublicB64 返回未压缩点（65 字节）的 base64，客户端内置这个值做 pin。
func SigningPublicB64(key *ecdsa.PrivateKey) string {
	if key == nil {
		return ""
	}
	return base64.StdEncoding.EncodeToString(elliptic.Marshal(elliptic.P256(), key.X, key.Y))
}

// ParseECDSAPublic 解析未压缩点（0x04 || X || Y）的 base64 公钥。
func ParseECDSAPublic(value string) (*ecdsa.PublicKey, error) {
	raw, err := decodeBase64(value, 65)
	if err != nil {
		return nil, err
	}
	if raw[0] != 4 {
		return nil, ErrAuth
	}
	curve := elliptic.P256()
	x := new(big.Int).SetBytes(raw[1:33])
	y := new(big.Int).SetBytes(raw[33:65])
	if !curve.IsOnCurve(x, y) {
		return nil, ErrAuth
	}
	return &ecdsa.PublicKey{Curve: curve, X: x, Y: y}, nil
}

// SignRaw 生成 IEEE P1363 格式（r||s，各 32 字节）的签名，便于 WebCrypto 直接校验。
func SignRaw(key *ecdsa.PrivateKey, message []byte) ([]byte, error) {
	digest := sha256.Sum256(message)
	r, s, err := ecdsa.Sign(rand.Reader, key, digest[:])
	if err != nil {
		return nil, err
	}
	out := make([]byte, 64)
	r.FillBytes(out[:32])
	s.FillBytes(out[32:])
	return out, nil
}

// VerifyRaw 同时接受 P1363（64 字节）与 ASN.1 DER 两种签名格式。
func VerifyRaw(key *ecdsa.PublicKey, message, signature []byte) bool {
	if key == nil || len(signature) == 0 {
		return false
	}
	digest := sha256.Sum256(message)
	if len(signature) == 64 {
		r := new(big.Int).SetBytes(signature[:32])
		s := new(big.Int).SetBytes(signature[32:])
		return ecdsa.Verify(key, digest[:], r, s)
	}
	return ecdsa.VerifyASN1(key, digest[:], signature)
}

// RandomHex 生成 n 字节随机数的十六进制字符串。
func RandomHex(n int) (string, error) {
	buf := make([]byte, n)
	if _, err := rand.Read(buf); err != nil {
		return "", err
	}
	return hex.EncodeToString(buf), nil
}

// NewEphemeral 生成临时 P-256 ECDH 密钥。
func NewEphemeral() (*ecdh.PrivateKey, error) {
	return ecdh.P256().GenerateKey(rand.Reader)
}

// ECDHShared 计算共享密钥。
func ECDHShared(priv *ecdh.PrivateKey, peerPubB64 string) ([]byte, error) {
	raw, err := decodeBase64(peerPubB64, 65)
	if err != nil {
		return nil, err
	}
	peer, err := ecdh.P256().NewPublicKey(raw)
	if err != nil {
		return nil, ErrAuth
	}
	return priv.ECDH(peer)
}

// DeriveKey 用 HKDF-SHA256 派生 32 字节会话密钥。
func DeriveKey(shared, salt []byte) ([]byte, error) {
	reader := hkdf.New(sha256.New, shared, salt, []byte("qing/reg/v1"))
	key := make([]byte, 32)
	if _, err := io.ReadFull(reader, key); err != nil {
		return nil, err
	}
	return key, nil
}

// HMACSHA256 返回 HMAC-SHA256。
func HMACSHA256(key, message []byte) []byte {
	mac := hmac.New(sha256.New, key)
	_, _ = mac.Write(message)
	return mac.Sum(nil)
}

// SealFrame 生成 "头部 + AES-GCM 密文" 的数据帧。
func SealFrame(key []byte, epoch uint32, seq uint64, ts int64, plain []byte) ([]byte, error) {
	block, err := aes.NewCipher(key)
	if err != nil {
		return nil, err
	}
	gcm, err := cipher.NewGCM(block)
	if err != nil {
		return nil, err
	}
	header := make([]byte, FrameHeaderLen)
	header[0] = FrameMagic
	header[1] = Version
	binary.BigEndian.PutUint32(header[2:6], epoch)
	binary.BigEndian.PutUint64(header[6:14], seq)
	binary.BigEndian.PutUint64(header[14:22], uint64(ts))
	sealed := gcm.Seal(nil, header[2:14], plain, header)
	return append(header, sealed...), nil
}

// OpenFrame 校验并解密数据帧，返回明文和帧序号。
func OpenFrame(key, frame []byte, lastSeq uint64, now time.Time, skew time.Duration) ([]byte, uint64, error) {
	if len(frame) < FrameHeaderLen+16 || frame[0] != FrameMagic || frame[1] != Version {
		return nil, 0, ErrFrame
	}
	seq := binary.BigEndian.Uint64(frame[6:14])
	ts := int64(binary.BigEndian.Uint64(frame[14:22]))
	if lastSeq != 0 && seq != lastSeq+1 {
		return nil, 0, ErrReplay
	}
	if lastSeq == 0 && seq == 0 {
		return nil, 0, ErrReplay
	}
	if skew <= 0 {
		skew = time.Minute
	}
	delta := now.Unix() - ts
	if delta < 0 {
		delta = -delta
	}
	if delta > int64(skew/time.Second) {
		return nil, 0, ErrClock
	}
	block, err := aes.NewCipher(key)
	if err != nil {
		return nil, 0, err
	}
	gcm, err := cipher.NewGCM(block)
	if err != nil {
		return nil, 0, err
	}
	plain, err := gcm.Open(nil, frame[2:14], frame[FrameHeaderLen:], frame[:FrameHeaderLen])
	if err != nil {
		return nil, 0, ErrFrame
	}
	return plain, seq, nil
}
