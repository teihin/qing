package api

import (
	"strings"
	"testing"
)

func TestSanitizePersistentRulesContentKeepsSupportedRichText(t *testing.T) {
	input := `<color=#ff0000><b>第一条</b></color><br/><size=30>加大</size>` + "\n" + `<outline color=#abc width=2>描边</outline>`
	got, chars, err := sanitizePersistentRulesContent(input)
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	want := `<color=#FF0000><b>第一条</b></color><br/><size=30>加大</size><br/><outline color=#AABBCC width=2>描边</outline>`
	if got != want {
		t.Fatalf("sanitized content mismatch:\n got: %s\nwant: %s", got, want)
	}
	if chars != len([]rune("第一条加大描边"))+2 {
		t.Fatalf("unexpected visible chars: %d", chars)
	}
}

func TestSanitizePersistentRulesContentEscapesUnknownAndSpecialChars(t *testing.T) {
	input := "1 < 2 & 3 > 2 <script>alert(1)</script> </unknown>"
	got, _, err := sanitizePersistentRulesContent(input)
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if strings.Contains(got, "<script>") {
		t.Fatalf("script tag must be escaped: %s", got)
	}
	if !strings.Contains(got, "&lt;script&gt;") {
		t.Fatalf("expected escaped script text, got: %s", got)
	}
	if !strings.Contains(got, "1 &lt; 2 &amp; 3 &gt; 2") {
		t.Fatalf("expected escaped special chars, got: %s", got)
	}
}

func TestSanitizePersistentRulesContentBalancesAndDropsBadClose(t *testing.T) {
	input := "<b><color=#fff>粗体<size=30>大</b>尾巴</color></size>"
	got, _, err := sanitizePersistentRulesContent(input)
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	want := "<b><color=#FFFFFF>粗体<size=30>大</size></color></b>尾巴"
	if got != want {
		t.Fatalf("Balanced content mismatch:\n got: %s\nwant: %s", got, want)
	}
}

func TestPersistentRulesGzipRoundTrip(t *testing.T) {
	raw := []byte(strings.Repeat("这是一条很长的秩序规则内容。\n", 500))
	packed, err := gzipPersistentRulesContent(raw)
	if err != nil {
		t.Fatalf("compress failed: %v", err)
	}
	if len(packed) >= len(raw) {
		t.Fatalf("expected compressed payload to be smaller: raw=%d packed=%d", len(raw), len(packed))
	}
	got, err := gunzipPersistentRulesContent(packed)
	if err != nil {
		t.Fatalf("decompress failed: %v", err)
	}
	if string(got) != string(raw) {
		t.Fatalf("round trip mismatch")
	}
}
