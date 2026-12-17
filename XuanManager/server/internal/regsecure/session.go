package regsecure

import (
	"crypto/ecdh"
	"crypto/ecdsa"
	"crypto/hmac"
	"crypto/sha256"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"strings"
	"time"
)

type state int

const (
	stateInit state = iota
	stateHello
	stateReady
	stateClosed
)

// saltTTL 是一次性客户端证明盐的有效期：够完成一次握手，又不给离线重放留窗口。
const saltTTL = 120 * time.Second

// Config 控制握手参数；由 api 层从环境变量注入。
type Config struct {
	PowDifficulty int
	ClockSkew     time.Duration
	AttestMode    string // off / optional / required
	// ClientSecrets 是 localhost 网页调试用的构建密钥；仅 platform=web 的会话会校验静态 proof。
	ClientSecrets [][]byte
	// RequireClientProof 为 true 时，web 调试会话缺少/错误静态 proof 直接拒绝；Android/iOS 不使用静态 proof。
	RequireClientProof bool
}

func (c Config) skew() time.Duration {
	if c.ClockSkew <= 0 {
		return time.Minute
	}
	return c.ClockSkew
}

func (c Config) powDifficulty() int {
	if c.PowDifficulty <= 0 {
		return 16
	}
	if c.PowDifficulty > 28 {
		return 28
	}
	return c.PowDifficulty
}

// ServerSession 是一条注册连接的完整状态。
type ServerSession struct {
	signer *ecdsa.PrivateKey
	cfg    Config

	state state

	sid       string
	cnonce    string
	cpubB64   string
	snonce    string
	challenge string
	powSeed   string
	powDiff   int
	eph       *ecdh.PrivateKey

	key       []byte
	altKeys   [][]byte
	debugInfo string
	epoch     uint32
	recvSeq   uint64
	sendSeq   uint64

	devicePub  []byte
	attest     string
	account    string
	platform   string
	deviceID   string
	build      string
	proofOK    bool
	clientSig  string
	deviceFP   string
	salt       string
	saltExpire int64
	saltUsed   bool
	version    int
	trust      int
	createdAt  time.Time
}

// NewServerSession 创建一条未握手的会话。
func NewServerSession(signer *ecdsa.PrivateKey, cfg Config) (*ServerSession, error) {
	if signer == nil {
		return nil, ErrAuth
	}
	return &ServerSession{
		signer:    signer,
		cfg:       cfg,
		state:     stateInit,
		powDiff:   cfg.powDifficulty(),
		epoch:     1,
		createdAt: time.Now(),
	}, nil
}

// HandleHello 处理第一条明文消息，返回带签名的 HelloAck。
func (s *ServerSession) HandleHello(raw []byte) ([]byte, error) {
	if s.state != stateInit || len(raw) == 0 || len(raw) > MaxHelloBytes {
		return nil, ErrState
	}
	var hello Hello
	if err := json.Unmarshal(raw, &hello); err != nil {
		return nil, fmt.Errorf("%w: json", ErrAuth)
	}
	if hello.Type != "" && hello.Type != "hello" {
		return nil, fmt.Errorf("%w: kind=%q", ErrAuth, hello.Type)
	}
	if hello.V != Version && hello.V != LegacyVersion {
		return nil, fmt.Errorf("%w: v=%d", ErrAuth, hello.V)
	}
	cpubRaw, err := decodeBase64(hello.Cpub, 65)
	if err != nil {
		return nil, fmt.Errorf("%w: cpub len=%d", ErrAuth, len(hello.Cpub))
	}
	// 长度对但可能不是合法 P-256 未压缩点：这里先判掉，避免后面握手报笼统错误。
	if _, err := ecdh.P256().NewPublicKey(cpubRaw); err != nil {
		return nil, fmt.Errorf("%w: cpub first=%02x point invalid", ErrAuth, cpubRaw[0])
	}
	if !validHex(hello.Cnonce, 16, 128) {
		return nil, fmt.Errorf("%w: cnonce len=%d", ErrAuth, len(hello.Cnonce))
	}
	switch hello.Platform {
	case "android", "ios", "web":
	default:
		return nil, fmt.Errorf("%w: platform=%q", ErrAuth, hello.Platform)
	}
	if len(hello.Build) > 64 {
		return nil, fmt.Errorf("%w: build len=%d", ErrAuth, len(hello.Build))
	}
	if len(hello.DeviceID) > 128 {
		return nil, fmt.Errorf("%w: device_id len=%d", ErrAuth, len(hello.DeviceID))
	}
	devicePub, err := decodeBase64(hello.DevicePub, 65)
	if err != nil {
		return nil, fmt.Errorf("%w: device_pub len=%d", ErrAuth, len(hello.DevicePub))
	}

	sid, err := RandomHex(16)
	if err != nil {
		return nil, err
	}
	snonce, err := RandomHex(16)
	if err != nil {
		return nil, err
	}
	challengeSum := sha256.Sum256([]byte("qing-reg-attest|1|" + sid + "|" + snonce + "|" +
		hello.DeviceID + "|" + hello.DevicePub + "|" + hello.Platform + "|" + hello.Build))
	challenge := hex.EncodeToString(challengeSum[:])
	powSeed, err := RandomHex(16)
	if err != nil {
		return nil, err
	}
	eph, err := NewEphemeral()
	if err != nil {
		return nil, err
	}
	shared, err := ECDHShared(eph, hello.Cpub)
	if err != nil {
		return nil, err
	}
	key, err := DeriveKey(shared, []byte(hello.Cnonce+snonce))
	if err != nil {
		return nil, err
	}
	// 诊断用：同时准备 salt 顺序相反的候选密钥，认证时任一命中即通过；
	// 定位到具体一端后应删掉多余候选。
	altKey, altErr := DeriveKey(shared, []byte(snonce+hello.Cnonce))
	if altErr != nil {
		altKey = nil
	}

	ack := HelloAck{
		Type:      "hello_ack",
		V:         Version,
		Sid:       sid,
		Spub:      base64.StdEncoding.EncodeToString(eph.PublicKey().Bytes()),
		Snonce:    snonce,
		Time:      time.Now().Unix(),
		Challenge: challenge,
		PowSeed:   powSeed,
		PowDiff:   s.powDiff,
	}
	// v3：证明盐必须在下发前生成，且被服务端签名覆盖，否则客户端无法确认盐未被替换。
	// 盐仅用于 localhost 网页调试的静态 proof；原生 Android/iOS 不再计算也不再采信静态 proof。
	// 非 web 会话不下发盐，减少误导性字段。
	if hello.V >= 3 && strings.EqualFold(hello.Platform, "web") {
		salt, err := RandomHex(32)
		if err != nil {
			return nil, ErrState
		}
		s.salt = salt
		s.saltExpire = time.Now().Add(saltTTL).Unix()
		ack.Salt = salt
		ack.SaltExpire = s.saltExpire
	}
	signature, err := SignRaw(s.signer, []byte(CanonicalServerSig(ack)))
	if err != nil {
		return nil, err
	}
	ack.Sig = base64.StdEncoding.EncodeToString(signature)

	s.sid = sid
	s.cnonce = hello.Cnonce
	s.cpubB64 = hello.Cpub
	s.snonce = snonce
	s.challenge = challenge
	s.powSeed = powSeed
	s.eph = eph
	s.key = key
	s.altKeys = [][]byte{altKey}
	if len(shared) >= 32 {
		h := sha256.Sum256(shared)
		k := sha256.Sum256(key)
		s.debugInfo = fmt.Sprintf("shared_sha=%x salt=%s key_sha=%x", h[:4], hello.Cnonce+snonce, k[:4])
	}
	s.devicePub = devicePub
	s.attest = hello.Attest
	s.version = hello.V
	s.platform = hello.Platform
	s.deviceID = hello.DeviceID
	s.build = hello.Build
	s.clientSig = strings.TrimSpace(hello.Sig)
	s.deviceFP = strings.TrimSpace(hello.FP)
	// 静态构建 proof 只保留给 localhost 网页调试（platform=web）。原生 Android/iOS 不再以静态 proof
	// 作为授权条件：设备公钥签名 + Android Key Attestation / iOS 账号设备绑定才是放行依据。
	if s.version < 3 && len(s.cfg.ClientSecrets) > 0 && strings.EqualFold(s.platform, "web") {
		expected := CanonicalClientProof(hello.Build, hello.Platform, hello.DeviceID, hello.DevicePub, hello.Cnonce, hello.Cpub)
		actual, err := decodeBase64(hello.Proof, 32)
		if err == nil {
			for _, secret := range s.cfg.ClientSecrets {
				// 用标准库常量时间比较，避免自研比较函数带来的隐患。
				if hmac.Equal(HMACSHA256(secret, []byte(expected)), actual) {
					s.proofOK = true
					break
				}
			}
		}
		if !s.proofOK && s.cfg.RequireClientProof {
			return nil, ErrAuth
		}
	}
	s.state = stateHello

	return json.Marshal(ack)
}

// HandleAuth 校验 HMAC 与设备签名；attestation 是否强制由 cfg.AttestMode 决定。
func (s *ServerSession) HandleAuth(raw []byte) error {
	if s.state != stateHello || len(raw) == 0 || len(raw) > MaxAuthBytes {
		return ErrState
	}
	var auth Auth
	if err := json.Unmarshal(raw, &auth); err != nil {
		return ErrAuth
	}
	if auth.Type != "" && auth.Type != "auth" {
		return ErrAuth
	}
	if auth.V != s.version {
		return ErrAuthVersion
	}
	if strings.TrimSpace(auth.Account) == "" || len(auth.Account) > 32 {
		return ErrAuthAccount
	}
	if delta := time.Since(time.Unix(auth.T, 0)); delta > s.cfg.skew() || delta < -s.cfg.skew() {
		return ErrAuthTime
	}

	// v3：先校验一次性 salt，再校验客户端证明。顺序固定，失败信息不区分细节。
	// 静态客户端 proof 只用于 localhost 网页调试（platform=web）；原生 Android/iOS 不校验也不采信
	// 静态 proof，避免 native proof key 泄露后伪造客户端。
	if s.version >= 3 && len(s.cfg.ClientSecrets) > 0 && strings.EqualFold(s.platform, "web") {
		if s.salt == "" || s.saltUsed {
			return ErrAuthSalt
		}
		if time.Now().Unix() > s.saltExpire {
			return ErrAuthSaltExpire
		}
		actual, err := decodeBase64(auth.Proof, 32)
		if err != nil {
			return ErrAuthProof
		}
		canonical := []byte(CanonicalClientProofV3(s.salt, s.build, s.platform, s.deviceID,
			base64.StdEncoding.EncodeToString(s.devicePub), s.cnonce, s.cpubB64))
		matched := false
		for _, secret := range s.cfg.ClientSecrets {
			if hmac.Equal(HMACSHA256(secret, canonical), actual) {
				matched = true
				break
			}
		}
		if !matched {
			return ErrAuthProof
		}
		s.saltUsed = true
		s.proofOK = true
	}

	actual, err := decodeBase64(auth.Hmac, 32)
	if err != nil {
		return ErrAuthHmac
	}
	canonical := []byte(CanonicalAuthHMAC(s.version, s.sid, s.cnonce, s.snonce, auth.Account, auth.T))
	matched := hmacEqual(HMACSHA256(s.key, canonical), actual)
	if !matched {
		for _, candidate := range s.altKeys {
			if len(candidate) == 0 {
				continue
			}
			if hmacEqual(HMACSHA256(candidate, canonical), actual) {
				s.key = candidate
				matched = true
				break
			}
		}
	}
	if !matched {
		return ErrAuthHmac
	}

	deviceKey, err := ParseECDSAPublic(base64.StdEncoding.EncodeToString(s.devicePub))
	if err != nil {
		return ErrAuth
	}
	signature, err := base64.StdEncoding.DecodeString(strings.TrimSpace(auth.DeviceSig))
	if err != nil {
		return ErrAuth
	}
	if !VerifyRaw(deviceKey, []byte(CanonicalDeviceSig(s.version, s.sid, s.challenge, auth.Account, auth.T)), signature) {
		return ErrAuthDevice
	}

	if strings.EqualFold(strings.TrimSpace(s.cfg.AttestMode), "required") && strings.TrimSpace(auth.Attest) == "" {
		return ErrAuth
	}
	if auth.Attest != "" {
		s.attest = auth.Attest
	}
	s.account = auth.Account
	s.state = stateReady
	return nil
}

func hmacEqual(a, b []byte) bool {
	if len(a) != len(b) {
		return false
	}
	var diff byte
	for i := range a {
		diff |= a[i] ^ b[i]
	}
	return diff == 0
}

// OpenFrame 解密一条客户端数据帧。
func (s *ServerSession) OpenFrame(frame []byte) ([]byte, error) {
	if s.state != stateReady {
		return nil, ErrState
	}
	if len(frame) > MaxFrameBytes {
		return nil, ErrFrame
	}
	plain, seq, err := OpenFrame(s.key, frame, s.recvSeq, time.Now(), s.cfg.skew())
	if err != nil {
		return nil, err
	}
	s.recvSeq = seq
	return plain, nil
}

// SealFrame 加密一条服务端数据帧。
func (s *ServerSession) SealFrame(plain []byte) ([]byte, error) {
	if s.state != stateReady {
		return nil, ErrState
	}
	s.sendSeq++
	frame, err := SealFrame(s.key, s.epoch, s.sendSeq, time.Now().Unix(), plain)
	if err != nil {
		return nil, err
	}
	s.state = stateClosed
	return frame, nil
}

func validHex(value string, minLen, maxLen int) bool {
	if len(value) < minLen || len(value) > maxLen || len(value)%2 != 0 {
		return false
	}
	_, err := hex.DecodeString(value)
	return err == nil
}

func (s *ServerSession) Sid() string         { return s.sid }
func (s *ServerSession) Challenge() string   { return s.challenge }
func (s *ServerSession) PowSeed() string     { return s.powSeed }
func (s *ServerSession) PowDifficulty() int  { return s.powDiff }
func (s *ServerSession) Account() string     { return s.account }
func (s *ServerSession) Platform() string    { return s.platform }
func (s *ServerSession) DeviceID() string    { return s.deviceID }
func (s *ServerSession) ClientProofOK() bool { return s.proofOK }
func (s *ServerSession) DebugInfo() string   { return s.debugInfo }
func (s *ServerSession) Build() string       { return s.build }
func (s *ServerSession) Attestation() string { return s.attest }
func (s *ServerSession) Trust() int          { return s.trust }
func (s *ServerSession) SetTrust(value int)  { s.trust = value }

// DevicePubHash 返回设备公钥的 sha256 十六进制，用于配额和审计。
func (s *ServerSession) DevicePubHash() string {
	sum := sha256.Sum256(s.devicePub)
	return hex.EncodeToString(sum[:])
}

// DevicePubBase64 返回握手时提交的未压缩 P-256 设备公钥（ANSI X9.63，base64）。
func (s *ServerSession) DevicePubBase64() string {
	if len(s.devicePub) == 0 {
		return ""
	}
	return base64.StdEncoding.EncodeToString(s.devicePub)
}

// ClientSignature 返回 hello 上报的 APK 签名摘要（安卓），供服务端白名单比对。
func (s *ServerSession) ClientSignature() string { return s.clientSig }

// DeviceFingerprint 返回 hello 上报的多因子设备指纹，仅用于风控聚合。
func (s *ServerSession) DeviceFingerprint() string { return s.deviceFP }
