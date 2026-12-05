package api

import (
	"os"
	"path/filepath"
	"testing"
)

func TestWorkerLogLinePattern(t *testing.T) {
	cases := []struct {
		line    string
		account string
		stamp   string
		text    string
		matched bool
	}{
		{"worker003 23:43:58: 牌局状态：东家_决策_第一次_下注_状态（role 丢休敲大不不，该我行动）", "worker003", "23:43:58", "牌局状态：东家_决策_第一次_下注_状态（role 丢休敲大不不，该我行动）", true},
		{"worker005 23:43:58: C->S:reqHeart heart", "worker005", "23:43:58", "C->S:reqHeart heart", true},
		{`time=2026-12-04T13:39:33.022+08:00 level=INFO msg=注册成功 workerId=56 node=srv-01`, "", "", "", false},
		{"worker003 23:43:58:", "worker003", "23:43:58", "", true},
	}
	for _, item := range cases {
		match := workerLogLinePattern.FindStringSubmatch(item.line)
		if !item.matched {
			if match != nil {
				t.Fatalf("不该匹配: %s", item.line)
			}
			continue
		}
		if match == nil {
			t.Fatalf("没有匹配: %s", item.line)
		}
		if match[1] != item.account || match[2] != item.stamp || match[3] != item.text {
			t.Fatalf("解析不对: %q -> %#v", item.line, match)
		}
	}
}

func TestReadLogTail(t *testing.T) {
	dir := t.TempDir()
	path := filepath.Join(dir, "worker.log")
	content := "worker001 10:00:00: 第一行\nworker002 10:00:01: 第二行很长很长\nworker001 10:00:02: 第三行\n"
	if err := os.WriteFile(path, []byte(content), 0o644); err != nil {
		t.Fatal(err)
	}
	lines, err := readLogTail(path, 1024)
	if err != nil {
		t.Fatal(err)
	}
	if len(lines) != 3 || lines[2] != "worker001 10:00:02: 第三行" {
		t.Fatalf("整文件读取不对: %#v", lines)
	}
	// 从中间截断时，第一行半截要被丢掉，不能当成完整行展示。
	lines, err = readLogTail(path, 40)
	if err != nil {
		t.Fatal(err)
	}
	if len(lines) == 0 || lines[len(lines)-1] != "worker001 10:00:02: 第三行" {
		t.Fatalf("尾部读取不对: %#v", lines)
	}
	for _, line := range lines {
		if line == "第一行" || line == "" {
			t.Fatalf("不应保留半行: %#v", lines)
		}
	}
}

func TestWorkerCodePattern(t *testing.T) {
	for _, code := range []string{"srv-01", "srv-02", "node_1", "abc.def"} {
		if !workerCodePattern.MatchString(code) {
			t.Fatalf("应允许: %s", code)
		}
	}
	for _, code := range []string{"../etc", "a/b", "", "srv 01", "x;rm"} {
		if workerCodePattern.MatchString(code) {
			t.Fatalf("应拒绝: %s", code)
		}
	}
}

func TestWorkerLogLineAccount(t *testing.T) {
	cases := []struct {
		line    string
		account string
		matched bool
	}{
		{"worker003 23:43:58: 轮到我（东家）：手牌 2 张", "worker003", true},
		{`time=2026-12-04T23:45:25+08:00 level=INFO msg="client: 原房继续带入" terminal="Tworker003(robot=2)"`, "worker003", true},
		{`time=2026-12-04T23:45:25+08:00 level=WARN msg=登录失败 account=worker005`, "worker005", true},
		{`time=2026-12-04T23:45:25+08:00 level=INFO msg="agent 已就绪" node=srv-01 heartbeat=5s`, "", false},
	}
	for _, item := range cases {
		account, ok := workerLogLineAccount(item.line)
		if ok != item.matched || account != item.account {
			t.Fatalf("归属判断不对: %q -> %q %v", item.line, account, ok)
		}
	}
}
