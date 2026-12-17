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
	"errors"
	"fmt"
	"strings"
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
	roots            *x509.CertPool
	packageNames     map[string]bool
	signatureDigests [][]byte
}

// NewAndroidVerifier 加载 Google 根证书并记录允许的包名/签名摘要。
// signatureHex 支持逗号分隔多个 SHA-256（渠道包多证书时使用）。
func NewAndroidVerifier(packageName, signatureHex string) (*AndroidVerifier, error) {
	pool := x509.NewCertPool()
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
	return &AndroidVerifier{roots: pool, packageNames: names, signatureDigests: digests}, nil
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
	VerifiedBootHash  []byte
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
	if _, err := leaf.Verify(x509.VerifyOptions{
		Roots:         v.roots,
		Intermediates: intermediates,
		KeyUsages:     []x509.ExtKeyUsage{x509.ExtKeyUsageAny},
	}); err != nil {
		return 0, fmt.Errorf("%w: %v", ErrAttestationChain, err)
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
	if description.AttestationSecurityLevel < 1 {
		return 0, ErrAttestationSecurity
	}

	root, appID, err := parseAuthorizationLists(description)
	if err != nil {
		return 0, err
	}
	if root == nil || root.VerifiedBootState != 0 {
		return 0, ErrAttestationBoot
	}
	if appID == nil || !v.applicationAllowed(appID) {
		return 0, ErrAttestationApplication
	}
	if description.AttestationSecurityLevel >= 2 {
		return 3, nil
	}
	return 2, nil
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
			return nil, nil, ErrAttestationFormat
		}
		for _, item := range items {
			if item.Class != asn1.ClassContextSpecific {
				continue
			}
			switch item.Tag {
			case 704:
				var sequence asn1.RawValue
				if _, err := asn1.Unmarshal(item.Bytes, &sequence); err != nil {
					return nil, nil, ErrAttestationFormat
				}
				var parsed rootOfTrust
				if _, err := asn1.Unmarshal(sequence.FullBytes, &parsed); err != nil {
					return nil, nil, ErrAttestationFormat
				}
				root = &parsed
			case 709:
				var octets asn1.RawValue
				if _, err := asn1.Unmarshal(item.Bytes, &octets); err != nil {
					return nil, nil, ErrAttestationFormat
				}
				var parsed attestationApplicationID
				if _, err := asn1.Unmarshal(octets.Bytes, &parsed); err != nil {
					return nil, nil, ErrAttestationFormat
				}
				appID = &parsed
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
	for _, digest := range appID.SignatureDigests {
		for _, allowed := range v.signatureDigests {
			if bytes.Equal(digest, allowed) {
				return true
			}
		}
	}
	return false
}
