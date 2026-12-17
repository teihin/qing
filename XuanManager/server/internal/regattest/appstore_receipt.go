package regattest

import (
	"crypto/sha256"
	"crypto/x509"
	_ "embed"
	"encoding/asn1"
	"encoding/base64"
	"encoding/hex"
	"errors"
	"fmt"
	"strings"

	"github.com/fullsailor/pkcs7"
)

//go:embed roots/apple_roots.pem
var appleReceiptRootsPEM []byte

var (
	ErrReceiptFormat    = errors.New("receipt: bad format")
	ErrReceiptSignature = errors.New("receipt: signature invalid")
	ErrReceiptChain     = errors.New("receipt: untrusted chain")
	ErrReceiptBundle    = errors.New("receipt: bundle id mismatch")
)

// Apple 收据里的字段类型（PKCS#7 载荷是 SET 序列）。
const (
	receiptAttrBundleID = 2
	receiptAttrVersion  = 3
	receiptAttrOpaque   = 4
)

// ReceiptVerifier 校验 App Store / TestFlight 收据。
// 收据由 Apple 签名，攻击者拿不到 Apple 私钥，但收据本身不是设备绑定的，
// 所以调用方必须把 receiptHash 与设备公钥一对一绑定，否则收据可以被导出共享。
type ReceiptVerifier struct {
	roots     *x509.CertPool
	bundleIDs map[string]bool
	// patterns 支持前缀通配（例如 `WoodGrainCarver.com.app.*`）：
	// 第三方签名会改 bundle id，无法写死时用前缀兜住；能写死就优先写死。
	patterns []string
}

// NewReceiptVerifier 加载 Apple 根证书并记录允许的 bundle id（不含 team id 前缀）。
func NewReceiptVerifier(bundleIDs string) (*ReceiptVerifier, error) {
	pool := x509.NewCertPool()
	if !pool.AppendCertsFromPEM(appleReceiptRootsPEM) {
		return nil, errors.New("receipt: load Apple roots failed")
	}
	allowed := map[string]bool{}
	var patterns []string
	for _, item := range strings.Split(bundleIDs, ",") {
		item = strings.TrimSpace(item)
		if item == "" {
			continue
		}
		// 允许后台直接填 teamID.bundleID，比较时只取 bundle 部分。
		if idx := strings.LastIndex(item, "."); idx > 0 {
			parts := strings.SplitN(item, ".", 2)
			if len(parts) == 2 && len(parts[0]) == 10 {
				item = parts[1]
			}
		}
		if strings.HasSuffix(item, "*") {
			prefix := strings.TrimSuffix(item, "*")
			if prefix != "" {
				patterns = append(patterns, prefix)
			}
			continue
		}
		allowed[item] = true
	}
	if len(allowed) == 0 && len(patterns) == 0 {
		return nil, errors.New("receipt: no bundle id configured")
	}
	return &ReceiptVerifier{roots: pool, bundleIDs: allowed, patterns: patterns}, nil
}

// bundleAllowed 判断收据里的 bundle id 是否在允许列表内（精确优先，其次前缀通配）。
func (v *ReceiptVerifier) bundleAllowed(bundleID string) bool {
	bundleID = strings.TrimSpace(bundleID)
	if bundleID == "" {
		return false
	}
	if v.bundleIDs[bundleID] {
		return true
	}
	for _, prefix := range v.patterns {
		if strings.HasPrefix(bundleID, prefix) {
			return true
		}
	}
	return false
}

// ReceiptResult 是一次成功校验的结果。
type ReceiptResult struct {
	BundleID string
	Version  string
	Hash     string // 收据原文 SHA-256，用于和设备公钥做一对一绑定
}

// Verify 校验 base64 编码的收据，返回信任级别 2（Apple 签名，非设备绑定）。
func (v *ReceiptVerifier) Verify(receiptB64 string) (int, ReceiptResult, error) {
	raw, err := base64.StdEncoding.DecodeString(strings.TrimSpace(receiptB64))
	if err != nil || len(raw) == 0 {
		return 0, ReceiptResult{}, fmt.Errorf("%w: base64", ErrReceiptFormat)
	}
	p7, err := pkcs7.Parse(raw)
	if err != nil {
		return 0, ReceiptResult{}, fmt.Errorf("%w: pkcs7: %v", ErrReceiptFormat, err)
	}
	if err := p7.Verify(); err != nil {
		return 0, ReceiptResult{}, fmt.Errorf("%w: %v", ErrReceiptSignature, err)
	}
	if len(p7.Certificates) == 0 {
		return 0, ReceiptResult{}, fmt.Errorf("%w: no certificates", ErrReceiptFormat)
	}
	leaf := p7.Certificates[0]
	intermediates := x509.NewCertPool()
	for _, cert := range p7.Certificates[1:] {
		intermediates.AddCert(cert)
	}
	if _, err := leaf.Verify(x509.VerifyOptions{
		Roots:         v.roots,
		Intermediates: intermediates,
		KeyUsages:     []x509.ExtKeyUsage{x509.ExtKeyUsageAny},
	}); err != nil {
		return 0, ReceiptResult{}, fmt.Errorf("%w: %v", ErrReceiptChain, err)
	}

	bundleID, version, err := parseReceiptAttributes(p7.Content)
	if err != nil {
		return 0, ReceiptResult{}, err
	}
	if !v.bundleAllowed(bundleID) {
		return 0, ReceiptResult{}, fmt.Errorf("%w: %q", ErrReceiptBundle, bundleID)
	}
	sum := sha256.Sum256(raw)
	return 2, ReceiptResult{BundleID: bundleID, Version: version, Hash: hex.EncodeToString(sum[:])}, nil
}

// parseReceiptAttributes 从 PKCS#7 载荷里取 bundle id / 版本。
// 结构：SEQUENCE OF SET { INTEGER type, OCTET STRING value }
func parseReceiptAttributes(content []byte) (string, string, error) {
	var sets []asn1.RawValue
	if _, err := asn1.Unmarshal(content, &sets); err != nil {
		return "", "", fmt.Errorf("%w: payload: %v", ErrReceiptFormat, err)
	}
	var bundleID, version string
	for _, set := range sets {
		var inner asn1.RawValue
		if _, err := asn1.Unmarshal(set.FullBytes, &inner); err != nil {
			continue
		}
		var members []asn1.RawValue
		if _, err := asn1.Unmarshal(inner.FullBytes, &members); err != nil || len(members) < 2 {
			continue
		}
		var attrType int
		if _, err := asn1.Unmarshal(members[0].FullBytes, &attrType); err != nil {
			continue
		}
		var value []byte
		if _, err := asn1.Unmarshal(members[1].FullBytes, &value); err != nil {
			continue
		}
		switch attrType {
		case receiptAttrBundleID:
			bundleID = string(value)
		case receiptAttrVersion:
			version = string(value)
		}
	}
	if bundleID == "" {
		return "", "", fmt.Errorf("%w: bundle id missing", ErrReceiptFormat)
	}
	return bundleID, version, nil
}
