// Package regsecure 实现注册链路的端到端安全通道。
//
// 设计目标：
//   - 不依赖 TLS：客户端内置服务端长期公钥，用签名确认对端身份；
//   - 每连接临时 ECDH（P-256）+ HKDF-SHA256 + AES-256-GCM；
//   - 序号严格 +1、时间窗校验，防重放；
//   - 状态机 hello -> auth -> ready，任何乱序直接关闭；
//   - 失败静默：协议层不返回具体原因，避免给攻击者探测反馈。
//
// 说明：本包只做协议与密码学，不碰数据库；注册业务仍在 internal/api。
package regsecure

import (
	"crypto/sha256"
	"encoding/base64"
	"encoding/json"
	"errors"
	"fmt"
	"strings"
)

const (
	// Version 是协议版本；v3 把客户端证明改为「服务端下发一次性 salt」。
	Version = 3
	// LegacyVersion 是仅支持静态 proof 的旧客户端版本。
	LegacyVersion = 2
	// FrameMagic 是二进制数据帧的首字节。
	FrameMagic = 0x51
	// FrameHeaderLen = magic(1) + version(1) + epoch(4) + seq(8) + ts(8)
	FrameHeaderLen = 22

	MaxHelloBytes = 8 << 10
	MaxAuthBytes  = 8 << 10
	MaxFrameBytes = 128 << 10
)

var (
	ErrState          = errors.New("regsecure: invalid state")
	ErrReplay         = errors.New("regsecure: replay")
	ErrClock          = errors.New("regsecure: clock skew")
	ErrAuth           = errors.New("regsecure: auth failed")
	ErrAuthAccount    = errors.New("regsecure: auth account invalid")
	ErrAuthVersion    = errors.New("regsecure: auth version mismatch")
	ErrAuthTime       = errors.New("regsecure: auth time invalid")
	ErrAuthHmac       = errors.New("regsecure: auth hmac mismatch")
	ErrAuthDevice     = errors.New("regsecure: auth device sig invalid")
	ErrAuthSalt       = errors.New("regsecure: salt missing or reused")
	ErrAuthSaltExpire = errors.New("regsecure: salt expired")
	ErrAuthProof      = errors.New("regsecure: client proof invalid")
	ErrFrame          = errors.New("regsecure: bad frame")
)

// Hello 是客户端第一条明文消息。
type Hello struct {
	Type      string `json:"kind"`
	V         int    `json:"v"`
	Cpub      string `json:"cpub"`
	Cnonce    string `json:"cnonce"`
	Platform  string `json:"platform"`
	Build     string `json:"build"`
	DevicePub string `json:"device_pub"`
	// DeviceID 是系统级稳定设备号（iOS Keychain UUID / Android SSAID）；用于绑定 challenge。
	DeviceID string `json:"device_id,omitempty"`
	// Proof 是原生客户端证明：HMAC(client_secret, build|platform|device_id|device_pub|cnonce|cpub)。
	Proof string `json:"proof,omitempty"`
	// Sig 是 APK 签名证书 SHA-256（安卓）；服务端用白名单比对，改包重签必然不匹配。
	Sig string `json:"sig,omitempty"`
	// FP 是多因子设备指纹（Build/屏幕/CPU/传感器/SSAID 的组合哈希），仅作风控信号。
	FP     string `json:"fp,omitempty"`
	Attest string `json:"attest,omitempty"`
}

// HelloAck 是服务端应答，带长期私钥签名。
type HelloAck struct {
	Type      string `json:"kind"`
	V         int    `json:"v"`
	Sid       string `json:"sid"`
	Spub      string `json:"spub"`
	Snonce    string `json:"snonce"`
	Time      int64  `json:"time"`
	Challenge string `json:"challenge"`
	PowSeed   string `json:"pow_seed"`
	PowDiff   int    `json:"pow_diff"`
	Sig       string `json:"sig"`
	// Salt 是 v3 一次性客户端证明盐；服务端签名已覆盖该字段。
	Salt       string `json:"salt,omitempty"`
	SaltExpire int64  `json:"salt_expire,omitempty"`
}

// Auth 是客户端证明自己持有会话密钥与设备私钥的消息。
type Auth struct {
	Type      string `json:"kind"`
	V         int    `json:"v"`
	Account   string `json:"account"`
	T         int64  `json:"t"`
	Hmac      string `json:"hmac"`
	DeviceSig string `json:"device_sig"`
	// Proof 是 v3 客户端证明：HMAC(client_secret, qing-reg-proof-v3|salt|...)。
	Proof string `json:"proof,omitempty"`
	// Attest 是平台设备证明（Android Key Attestation JSON 的 base64）。
	Attest string `json:"attest,omitempty"`
}

// Ready 表示认证通过，可以发送加密数据帧。
type Ready struct {
	Type  string `json:"kind"`
	V     int    `json:"v"`
	Trust int    `json:"trust"`
	Time  int64  `json:"time"`
	// PowRequired 为 false 表示构建证明已通过，注册帧无需再接 PoW。
	PowRequired *bool `json:"pow_required,omitempty"`
}

// ErrorFrame 是加密返回给客户端的业务结果（只在认证通过后出现）。
type ErrorFrame struct {
	OK    bool          `json:"ok"`
	Data  any           `json:"data,omitempty"`
	Error *ErrorPayload `json:"error,omitempty"`
}

type ErrorPayload struct {
	Code    string `json:"code"`
	Message string `json:"message"`
}

// CanonicalServerSig 是服务端长期签名的原文，字段顺序不能改。
// CanonicalClientProof 是原生客户端证明的 HMAC 原文。
func CanonicalClientProof(build, platform, deviceID, devicePub, cnonce, cpub string) string {
	return build + "|" + platform + "|" + deviceID + "|" + devicePub + "|" + cnonce + "|" + cpub
}

func CanonicalServerSig(ack HelloAck) string {
	base := fmt.Sprintf("qing-reg-srv|%d|%s|%s|%s|%d|%s|%s|%d",
		ack.V, ack.Sid, ack.Snonce, ack.Spub, ack.Time, ack.Challenge, ack.PowSeed, ack.PowDiff)
	if ack.V >= 3 {
		// v3 把盐和过期时间纳入签名，防止中间人替换后诱导客户端算出错误证明。
		return base + fmt.Sprintf("|%s|%d", ack.Salt, ack.SaltExpire)
	}
	return base
}

// CanonicalAuthHMAC 是客户端证明会话密钥的 HMAC 原文。
func CanonicalAuthHMAC(v int, sid, cnonce, snonce, account string, t int64) string {
	return fmt.Sprintf("qing-reg-auth|%d|%s|%s|%s|%s|%d", v, sid, cnonce, snonce, account, t)
}

// CanonicalDeviceSig 是设备私钥签名原文，把账号、挑战、时间绑在一起。
func CanonicalDeviceSig(v int, sid, challenge, account string, t int64) string {
	return fmt.Sprintf("qing-reg-dev|%d|%s|%s|%s|%d", v, sid, challenge, account, t)
}

// CheckPoW 校验工作量证明：sha256(seed + nonce) 的前 difficulty 位必须为 0。
func CheckPoW(seed, nonce string, difficulty int) bool {
	if difficulty <= 0 || difficulty > 32 {
		return false
	}
	if nonce == "" || len(nonce) > 64 {
		return false
	}
	for _, r := range nonce {
		if !((r >= '0' && r <= '9') || (r >= 'a' && r <= 'f') || (r >= 'A' && r <= 'F')) {
			return false
		}
	}
	sum := sha256.Sum256([]byte(seed + nonce))
	return leadingZeroBits(sum[:]) >= difficulty
}

func leadingZeroBits(data []byte) int {
	bits := 0
	for _, b := range data {
		if b == 0 {
			bits += 8
			continue
		}
		for mask := byte(0x80); mask > 0; mask >>= 1 {
			if b&mask != 0 {
				return bits
			}
			bits++
		}
		return bits
	}
	return bits
}

func marshal(value any) []byte {
	encoded, err := json.Marshal(value)
	if err != nil {
		return nil
	}
	return encoded
}

func decodeBase64(value string, want int) ([]byte, error) {
	raw, err := base64.StdEncoding.DecodeString(strings.TrimSpace(value))
	if err != nil {
		return nil, ErrAuth
	}
	if want > 0 && len(raw) != want {
		return nil, ErrAuth
	}
	return raw, nil
}

// CanonicalClientProofV3 是 v3 客户端证明原文：盐在前，其余字段顺序与 v2 保持一致。
func CanonicalClientProofV3(salt, build, platform, deviceID, devicePub, cnonce, cpub string) string {
	return "qing-reg-proof-v3|" + salt + "|" + build + "|" + platform + "|" +
		deviceID + "|" + devicePub + "|" + cnonce + "|" + cpub
}
