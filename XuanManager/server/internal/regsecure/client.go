package regsecure

import (
	"crypto/ecdh"
	"crypto/ecdsa"
	"crypto/elliptic"
	"crypto/rand"
	"encoding/base64"
	"encoding/json"
	"errors"
	"strings"
	"time"
)

// ClientSession 是协议参考实现，供测试、联调工具和运维脚本使用。
// 正式客户端是 Cocos/JS + WebCrypto（或原生桥），但必须产生完全相同的字段。
type ClientSession struct {
	serverPub *ecdsa.PublicKey

	eph          *ecdh.PrivateKey
	cnonce       string
	device       *ecdsa.PrivateKey
	devicePubB64 string

	sid       string
	snonce    string
	challenge string
	powSeed   string
	powDiff   int
	key       []byte

	epoch   uint32
	sendSeq uint64
	recvSeq uint64
}

// NewClientSession 生成临时 ECDH 密钥与设备 P-256 私钥。
func NewClientSession(serverPubB64 string) (*ClientSession, error) {
	serverPub, err := ParseECDSAPublic(serverPubB64)
	if err != nil {
		return nil, err
	}
	eph, err := NewEphemeral()
	if err != nil {
		return nil, err
	}
	device, err := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	if err != nil {
		return nil, err
	}
	cnonce, err := RandomHex(16)
	if err != nil {
		return nil, err
	}
	return &ClientSession{
		serverPub:    serverPub,
		eph:          eph,
		cnonce:       cnonce,
		device:       device,
		devicePubB64: base64.StdEncoding.EncodeToString(elliptic.Marshal(elliptic.P256(), device.X, device.Y)),
		epoch:        1,
	}, nil
}

// Hello 生成第一条明文消息。
func (c *ClientSession) Hello(platform, build string) ([]byte, error) {
	if platform == "" {
		platform = "android"
	}
	return json.Marshal(Hello{
		Type:      "hello",
		V:         Version,
		Cpub:      base64.StdEncoding.EncodeToString(c.eph.PublicKey().Bytes()),
		Cnonce:    c.cnonce,
		Platform:  platform,
		Build:     build,
		DevicePub: c.devicePubB64,
	})
}

// HandleAck 校验服务端签名并派生会话密钥。
func (c *ClientSession) HandleAck(raw []byte) error {
	var ack HelloAck
	if err := json.Unmarshal(raw, &ack); err != nil {
		return err
	}
	if ack.Type != "hello_ack" || ack.V != Version {
		return ErrAuth
	}
	signature, err := base64.StdEncoding.DecodeString(strings.TrimSpace(ack.Sig))
	if err != nil {
		return ErrAuth
	}
	if !VerifyRaw(c.serverPub, []byte(CanonicalServerSig(ack)), signature) {
		return ErrAuth
	}
	shared, err := ECDHShared(c.eph, ack.Spub)
	if err != nil {
		return err
	}
	key, err := DeriveKey(shared, []byte(c.cnonce+ack.Snonce))
	if err != nil {
		return err
	}
	c.sid = ack.Sid
	c.snonce = ack.Snonce
	c.challenge = ack.Challenge
	c.powSeed = ack.PowSeed
	c.powDiff = ack.PowDiff
	c.key = key
	return nil
}

// Auth 生成 HMAC + 设备签名。
func (c *ClientSession) Auth(account string, now time.Time) ([]byte, error) {
	t := now.Unix()
	mac := HMACSHA256(c.key, []byte(CanonicalAuthHMAC(Version, c.sid, c.cnonce, c.snonce, account, t)))
	signature, err := SignRaw(c.device, []byte(CanonicalDeviceSig(Version, c.sid, c.challenge, account, t)))
	if err != nil {
		return nil, err
	}
	return json.Marshal(Auth{
		Type:      "auth",
		V:         Version,
		Account:   account,
		T:         t,
		Hmac:      base64.StdEncoding.EncodeToString(mac),
		DeviceSig: base64.StdEncoding.EncodeToString(signature),
	})
}

// HandleReady 解析 ready 消息。
func (c *ClientSession) HandleReady(raw []byte) error {
	var ready Ready
	if err := json.Unmarshal(raw, &ready); err != nil {
		return err
	}
	if ready.Type != "ready" || ready.V != Version {
		return ErrAuth
	}
	return nil
}

// SolvePoW 计算满足难度的工作量证明。
func (c *ClientSession) SolvePoW() (string, error) {
	if c.powDiff <= 0 {
		return "", errors.New("regsecure: missing pow challenge")
	}
	for i := 0; i < 1<<24; i++ {
		nonce := strings.ToLower(strconvHex(uint64(i)))
		if CheckPoW(c.powSeed, nonce, c.powDiff) {
			return nonce, nil
		}
	}
	return "", errors.New("regsecure: pow exhausted")
}

func strconvHex(value uint64) string {
	const digits = "0123456789abcdef"
	if value == 0 {
		return "0"
	}
	buf := make([]byte, 0, 16)
	for value > 0 {
		buf = append([]byte{digits[value&0xF]}, buf...)
		value >>= 4
	}
	return string(buf)
}

// Seal 生成客户端数据帧。
func (c *ClientSession) Seal(plain []byte, now time.Time) ([]byte, error) {
	c.sendSeq++
	return SealFrame(c.key, c.epoch, c.sendSeq, now.Unix(), plain)
}

// Open 解密服务端数据帧。
func (c *ClientSession) Open(frame []byte, now time.Time) ([]byte, error) {
	plain, seq, err := OpenFrame(c.key, frame, c.recvSeq, now, time.Minute)
	if err != nil {
		return nil, err
	}
	c.recvSeq = seq
	return plain, nil
}

// DevicePublicKeyB64 返回设备公钥，便于测试断言。
func (c *ClientSession) DevicePublicKeyB64() string { return c.devicePubB64 }
