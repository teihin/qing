// Package regattest 校验 Android Key Attestation / iOS App Attest。
// 当前先实现 Android：证书链 + attestationChallenge + 安全级别 + 启动状态 +
// attestationApplicationId（包名 + 签名摘要）。
package regattest

import (
	"bytes"
	"crypto/x509"
	_ "embed"
	"encoding/asn1"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"encoding/pem"
	"errors"
	"fmt"
	"strings"
	"time"
)

//go:embed roots/google.pem
var googleRootsPEM []byte

var oidKeyAttestation = asn1.ObjectIdentifier{1, 3, 6, 1, 4, 1, 11129, 2, 1, 17}

var (
	ErrAttestationFormat = errors.New("attestation: bad format")
	// ErrAttestationUnsupported 表示设备 KeyMaster 不给证明扩展（部分 ROM / 模拟器 / 老机型）。
	// 与「格式错误」区分开：这是能力缺失，不是客户端写错。
	ErrAttestationUnsupported = errors.New("attestation: device has no attestation extension")
	ErrAttestationChain       = errors.New("attestation: bad chain")
	ErrAttestationChallenge   = errors.New("attestation: challenge mismatch")
	ErrAttestationSecurity    = errors.New("attestation: weak security level")
	ErrAttestationBoot        = errors.New("attestation: boot state not verified")
	ErrAttestationApplication = errors.New("attestation: app id mismatch")
)

// AndroidVerifier 由服务端配置构造；package/signature 必须与 APK 一致。
type AndroidVerifier struct {
	requireTrustedChain bool
	minTrust            int
	rootCerts           []*x509.Certificate
	roots               *x509.CertPool
	packageNames        map[string]bool
	signatureDigests    [][]byte
}

// NewAndroidVerifier 加载 Google 根证书并记录允许的包名/签名摘要。
// signatureHex 支持逗号分隔多个 SHA-256（渠道包多证书时使用）。
func NewAndroidVerifier(packageName, signatureHex string) (*AndroidVerifier, error) {
	pool := x509.NewCertPool()
	rest := googleRootsPEM
	if !pool.AppendCertsFromPEM(googleRootsPEM) {
		return nil, errors.New("attestation: load Google roots failed")
	}
	names := map[string]bool{}
	for _, name := range strings.Split(packageName, ",") {
		name = strings.TrimSpace(name)
		if name != "" {
			names[name] = true
		}
	}
	if len(names) == 0 {
		return nil, errors.New("attestation: package name required")
	}
	var digests [][]byte
	for _, item := range strings.Split(signatureHex, ",") {
		item = strings.TrimSpace(item)
		if item == "" {
			continue
		}
		raw, err := hex.DecodeString(item)
		if err != nil || len(raw) != 32 {
			return nil, fmt.Errorf("attestation: bad signature digest %q", item)
		}
		digests = append(digests, raw)
	}
	if len(digests) == 0 {
		return nil, errors.New("attestation: signature digest required")
	}
	var rootCerts []*x509.Certificate
	for len(rest) > 0 {
		var block *pem.Block
		block, rest = pem.Decode(rest)
		if block == nil {
			break
		}
		if cert, err := x509.ParseCertificate(block.Bytes); err == nil {
			rootCerts = append(rootCerts, cert)
		}
	}
	return &AndroidVerifier{roots: pool, packageNames: names, signatureDigests: digests,
		requireTrustedChain: true, minTrust: 2, rootCerts: rootCerts}, nil
}

// NewAndroidVerifierWithPolicy 允许后台调整链信任与最低信任等级：
//
//	requireTrustedChain=false 时不要求链尾落在内置 Google 根（用于软件证明链，
//	这些链的中间证书已过期、根也不在 Google 硬件根列表里）；
//	minTrust 最低信任等级：3=StrongBox，2=TEE，1=软件（较弱）。
func NewAndroidVerifierWithPolicy(packageName, signatureHex string, requireTrustedChain bool, minTrust int) (*AndroidVerifier, error) {
	verifier, err := NewAndroidVerifier(packageName, signatureHex)
	if err != nil {
		return nil, err
	}
	verifier.requireTrustedChain = requireTrustedChain
	if minTrust >= 1 && minTrust <= 3 {
		verifier.minTrust = minTrust
	}
	return verifier, nil
}

type androidAttestation struct {
	Platform string   `json:"platform"`
	Chain    []string `json:"chain"`
}

type keyDescription struct {
	AttestationVersion       int
	AttestationSecurityLevel asn1.Enumerated
	KeymasterVersion         int
	KeymasterSecurityLevel   asn1.Enumerated
	AttestationChallenge     []byte
	UniqueID                 []byte
	SoftwareEnforced         asn1.RawValue
	TEEEnforced              asn1.RawValue
}

type rootOfTrust struct {
	VerifiedBootKey   []byte
	DeviceLocked      bool
	VerifiedBootState asn1.Enumerated
	// verifiedBootHash 自 Android 8 起才出现在 RootOfTrust 里；老机型/软件证明链只有 3 个字段，
	// 不加 optional 会报 “sequence truncated”，把整条链判成格式错误。
	VerifiedBootHash []byte `asn1:"optional"`
}

type packageInfo struct {
	PackageName []byte
	Version     int
}

type attestationApplicationID struct {
	// Android Key Attestation 的 AttestationApplicationId 定义里两个字段都是 SET OF
	// （0x31），不是默认的 SEQUENCE（0x30）。真机证书链如果按默认反序列化会报
	// "tags don't match (16 vs {class:0 tag:17 ...})"，导致所有设备都验证失败。
	PackageInfos     []packageInfo `asn1:"set"`
	SignatureDigests [][]byte      `asn1:"set"`
}

// Verify 校验 Android 证明，返回 trust：2=TEE，3=StrongBox。
func (v *AndroidVerifier) Verify(attestJSON string, challenge []byte) (int, error) {
	var payload androidAttestation
	if err := json.Unmarshal([]byte(attestJSON), &payload); err != nil {
		return 0, fmt.Errorf("%w: json: %v", ErrAttestationFormat, err)
	}
	if !strings.EqualFold(payload.Platform, "android") {
		return 0, fmt.Errorf("%w: platform=%q", ErrAttestationFormat, payload.Platform)
	}
	if len(payload.Chain) == 0 {
		return 0, fmt.Errorf("%w: empty chain", ErrAttestationFormat)
	}
	certs := make([]*x509.Certificate, 0, len(payload.Chain))
	for _, encoded := range payload.Chain {
		der, err := base64.StdEncoding.DecodeString(strings.TrimSpace(encoded))
		if err != nil {
			return 0, fmt.Errorf("%w: chain base64: %v", ErrAttestationFormat, err)
		}
		cert, err := x509.ParseCertificate(der)
		if err != nil {
			return 0, fmt.Errorf("%w: chain x509: %v", ErrAttestationFormat, err)
		}
		certs = append(certs, cert)
	}
	leaf := certs[0]
	intermediates := x509.NewCertPool()
	for _, cert := range certs[1:] {
		intermediates.AddCert(cert)
	}
	chainOK, rootTrusted := verifyAttestationChain(certs, v.rootCerts)
	if !chainOK {
		return 0, ErrAttestationChain
	}
	// minTrust<=1 表示已明确接受软件证明：软件链的根本来就不在 Google 硬件根池里，
	// 此时再要求“链尾必须落在 Google 根”是自相矛盾的，会让开关看似生效实则永远拒绝。
	if !rootTrusted && v.requireTrustedChain && v.minTrust > 1 {
		return 0, fmt.Errorf("%w: root not in trusted pool (software attestation chain?)", ErrAttestationChain)
	}

	var extensionValue []byte
	for _, ext := range leaf.Extensions {
		if ext.Id.Equal(oidKeyAttestation) {
			extensionValue = ext.Value
			break
		}
	}
	if len(extensionValue) == 0 {
		// 证书链拿到了、也验签通过，但叶子证书没有 Key Attestation 扩展：
		// 说明这台设备的 KeyMaster 不提供证明（模拟器、部分定制 ROM、老机型）。
		return 0, ErrAttestationUnsupported
	}
	var description keyDescription
	if _, err := asn1.Unmarshal(extensionValue, &description); err != nil {
		return 0, fmt.Errorf("%w: extension asn1: %v", ErrAttestationFormat, err)
	}
	if !bytes.Equal(description.AttestationChallenge, challenge) {
		return 0, ErrAttestationChallenge
	}
	// securityLevel: 0=软件, 1=TEE, 2=StrongBox。按策略要求的最低等级判断；
	// 软件证明（0）本身可被伪造，只有在后台显式把 minTrust 降到 1 时才接受。
	level := int(description.AttestationSecurityLevel)
	trust := level + 1
	if level < 1 {
		trust = 1
	}
	if trust < v.minTrust {
		return 0, fmt.Errorf("%w: securityLevel=%d trust=%d minTrust=%d", ErrAttestationSecurity, level, trust, v.minTrust)
	}

	root, appID, err := parseAuthorizationLists(description)
	if err != nil {
		return 0, err
	}
	// VerifiedBootState: 0=Verified, 1=SelfSigned, 2=Unverified, 3=Failed。
	// 默认只认绿标（0）；后台把最低信任等级降到 1 时允许自签名（解锁/定制 ROM 常见 state=1），
	// 否则这类玩家会被一律挡在门外。
	if root == nil {
		return 0, ErrAttestationBoot
	}
	if v.minTrust <= 1 {
		if root.VerifiedBootState > 1 {
			return 0, fmt.Errorf("%w: verifiedBootState=%d", ErrAttestationBoot, root.VerifiedBootState)
		}
	} else if root.VerifiedBootState != 0 {
		return 0, fmt.Errorf("%w: verifiedBootState=%d", ErrAttestationBoot, root.VerifiedBootState)
	}
	if appID == nil || !v.applicationAllowed(appID) {
		return 0, ErrAttestationApplication
	}
	return trust, nil
}

func parseAuthorizationLists(description keyDescription) (*rootOfTrust, *attestationApplicationID, error) {
	var root *rootOfTrust
	var appID *attestationApplicationID
	for _, raw := range []asn1.RawValue{description.SoftwareEnforced, description.TEEEnforced} {
		var items []asn1.RawValue
		if len(raw.FullBytes) == 0 {
			continue
		}
		if _, err := asn1.Unmarshal(raw.FullBytes, &items); err != nil {
			return nil, nil, fmt.Errorf("%w: authorization list: %v", ErrAttestationFormat, err)
		}
		for _, item := range items {
			if item.Class != asn1.ClassContextSpecific {
				continue
			}
			switch item.Tag {
			case 704:
				var sequence asn1.RawValue
				if _, err := asn1.Unmarshal(item.Bytes, &sequence); err != nil {
					return nil, nil, fmt.Errorf("%w: rootOfTrust wrapper: %v", ErrAttestationFormat, err)
				}
				var parsed rootOfTrust
				if _, err := asn1.Unmarshal(sequence.FullBytes, &parsed); err != nil {
					return nil, nil, fmt.Errorf("%w: rootOfTrust: %v", ErrAttestationFormat, err)
				}
				root = &parsed
			case 709:
				var octets asn1.RawValue
				if _, err := asn1.Unmarshal(item.Bytes, &octets); err != nil {
					return nil, nil, fmt.Errorf("%w: appId wrapper: %v", ErrAttestationFormat, err)
				}
				parsed, err := parseAttestationApplicationID(octets.Bytes)
				if err != nil {
					return nil, nil, err
				}
				appID = parsed
			}
		}
	}
	return root, appID, nil
}

func (v *AndroidVerifier) applicationAllowed(appID *attestationApplicationID) bool {
	packageOK := false
	for _, info := range appID.PackageInfos {
		if v.packageNames[string(info.PackageName)] {
			packageOK = true
			break
		}
	}
	if !packageOK {
		return false
	}
	if len(appID.SignatureDigests) == 0 {
		// 软件证明链（国产 ROM 常见）不带签名摘要：此时只能核到包名。
		// 仅当后台把最低信任等级降到 1（明确接受软件证明）时才放行，TEE/StrongBox 仍然必须带摘要。
		return v.minTrust <= 1
	}
	for _, digest := range appID.SignatureDigests {
		for _, allowed := range v.signatureDigests {
			if bytes.Equal(digest, allowed) {
				return true
			}
		}
	}
	return false
}

// attestationVerifyTimeSkew 允许的设备时钟偏差。Key Attestation 叶子证书的有效期
// 通常只在生成时刻附近（有的机型只有几分钟），手机时间比服务端慢就会“刚过期”。
const attestationVerifyTimeSkew = 30 * time.Minute

// attestationVerifyTime 返回用于校验证书链的时间。
//
// Android Key Attestation 的叶子证书有效期可能极窄（实测 NotBefore / NotAfter 就落在
// 生成那一刻附近），而设备时钟与服务端常有 1~2 秒漂移，用“现在”去验必然落到区间外。
// 这里把校验时间夹进整条链的有效区间：
//
//	lo = 所有证书 NotBefore 的最大值，hi = 所有证书 NotAfter 的最小值
//	- 区间有宽度：把 now 夹到 [lo+1s, hi-1s]
//	- 区间窄到无法放 2 秒（含等宽）：直接取 lo，保证落在所有证书的有效覆盖内
//
// 只有偏差在容差内才调整，超过容差仍用当前时间，过期证书照旧被拒。
func attestationVerifyTime(certs []*x509.Certificate) time.Time {
	now := time.Now()
	if len(certs) == 0 {
		return now
	}
	var lo, hi time.Time
	for _, cert := range certs {
		if cert == nil {
			continue
		}
		if !cert.NotBefore.IsZero() && cert.NotBefore.After(lo) {
			lo = cert.NotBefore
		}
		if !cert.NotAfter.IsZero() && (hi.IsZero() || cert.NotAfter.Before(hi)) {
			hi = cert.NotAfter
		}
	}
	if lo.IsZero() || hi.IsZero() {
		return now
	}
	// 超出容差：不动时间，让真正的过期/未生效继续被拒。
	if now.Before(lo) && lo.Sub(now) > attestationVerifyTimeSkew {
		return now
	}
	if now.After(hi) && now.Sub(hi) > attestationVerifyTimeSkew {
		return now
	}
	if !hi.After(lo.Add(2 * time.Second)) {
		// 有效期太窄，只能取区间起点（等宽时正好落在边界上）。
		return lo
	}
	if now.Before(lo) {
		return lo.Add(time.Second)
	}
	if now.After(hi) {
		return hi.Add(-time.Second)
	}
	return now
}

// verifyAttestationChain 手工校验证书链：逐级验签、忽略有效期。
// 返回 (链结构是否成立, 根是否落在受信池)。忽略时间是因为 Google 的软件证明链
// 中间证书已于 2026-01 过期，大量没有 TEE keymaster 的机型仍依赖它。
func verifyAttestationChain(certs, roots []*x509.Certificate) (bool, bool) {
	if len(certs) == 0 {
		return false, false
	}
	for index := 0; index+1 < len(certs); index++ {
		if certs[index] == nil || certs[index+1] == nil {
			return false, false
		}
		if err := certs[index].CheckSignatureFrom(certs[index+1]); err != nil {
			return false, false
		}
	}
	last := certs[len(certs)-1]
	if last == nil {
		return false, false
	}
	if last.CheckSignatureFrom(last) == nil {
		for _, root := range roots {
			if root != nil && bytes.Equal(root.Raw, last.Raw) {
				return true, true
			}
		}
		return true, false
	}
	for _, root := range roots {
		if root != nil && last.CheckSignatureFrom(root) == nil {
			return true, true
		}
	}
	return true, false
}

// parseAttestationApplicationID 手动解析 AttestationApplicationId。
// 规范里两个字段是 SET OF，但部分 ROM 用 SEQUENCE 编码；按 tag 严格反序列化会直接失败，
// 这里改成遍历元素、按内容判断，两种编码都兼容。
func parseAttestationApplicationID(raw []byte) (*attestationApplicationID, error) {
	if len(raw) == 0 {
		return nil, fmt.Errorf("%w: empty appId", ErrAttestationFormat)
	}
	var outer asn1.RawValue
	if _, err := asn1.Unmarshal(raw, &outer); err != nil {
		return nil, fmt.Errorf("%w: appId sequence: %v", ErrAttestationFormat, err)
	}
	result := &attestationApplicationID{}
	rest := outer.Bytes
	for len(rest) > 0 {
		var field asn1.RawValue
		remaining, err := asn1.Unmarshal(rest, &field)
		if err != nil {
			return nil, fmt.Errorf("%w: appId field: %v", ErrAttestationFormat, err)
		}
		rest = remaining
		// 每组都是 SET/SEQUENCE OF；逐个元素判断是 PackageInfo（SEQUENCE）还是摘要（OCTET STRING）。
		inner := field.Bytes
		for len(inner) > 0 {
			var element asn1.RawValue
			next, err := asn1.Unmarshal(inner, &element)
			if err != nil {
				return nil, fmt.Errorf("%w: appId element: %v", ErrAttestationFormat, err)
			}
			inner = next
			switch {
			case element.Class == asn1.ClassUniversal && element.Tag == asn1.TagOctetString:
				result.SignatureDigests = append(result.SignatureDigests, element.Bytes)
			case element.Class == asn1.ClassUniversal && element.Tag == asn1.TagSequence:
				var info packageInfo
				if _, err := asn1.Unmarshal(element.FullBytes, &info); err != nil {
					return nil, fmt.Errorf("%w: packageInfo: %v", ErrAttestationFormat, err)
				}
				result.PackageInfos = append(result.PackageInfos, info)
			}
		}
	}
	return result, nil
}
