package regattest

import (
	"encoding/asn1"
	"testing"
)

func TestParseAttestationApplicationIDBothEncodings(t *testing.T) {
	// 规范编码：SET OF PackageInfo, SET OF OCTET STRING
	type withSet struct {
		Infos   []packageInfo `asn1:"set"`
		Digests [][]byte      `asn1:"set"`
	}
	setDER, err := asn1.Marshal(withSet{
		Infos:   []packageInfo{{PackageName: []byte("com.ngplay.game"), Version: 1}},
		Digests: [][]byte{make([]byte, 32)},
	})
	if err != nil {
		t.Fatalf("marshal set: %v", err)
	}
	parsed, err := parseAttestationApplicationID(setDER)
	if err != nil {
		t.Fatalf("parse set: %v", err)
	}
	if len(parsed.PackageInfos) != 1 || len(parsed.SignatureDigests) != 1 {
		t.Fatalf("unexpected set parse: %+v", parsed)
	}

	// 部分 ROM 用 SEQUENCE 编码，也要能解析。
	type withSeq struct {
		Infos   []packageInfo
		Digests [][]byte
	}
	seqDER, err := asn1.Marshal(withSeq{
		Infos:   []packageInfo{{PackageName: []byte("com.ngplay.game"), Version: 1}},
		Digests: [][]byte{},
	})
	if err != nil {
		t.Fatalf("marshal seq: %v", err)
	}
	parsed, err = parseAttestationApplicationID(seqDER)
	if err != nil {
		t.Fatalf("parse seq: %v", err)
	}
	if len(parsed.PackageInfos) != 1 || len(parsed.SignatureDigests) != 0 {
		t.Fatalf("unexpected seq parse: %+v", parsed)
	}
}
