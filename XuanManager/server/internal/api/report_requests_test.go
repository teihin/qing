package api

import (
	"encoding/base64"
	"encoding/json"
	"net/url"
	"strings"
	"testing"
)

func TestDecodeReportInfoFromClientBase64(t *testing.T) {
	text := "该两名玩家多次互相配合下注，疑似伙牌。"
	raw := base64.StdEncoding.EncodeToString([]byte(url.QueryEscape(text)))
	if got := decodeReportInfo(raw); got != text {
		t.Fatalf("expected decoded description %q, got %q", text, got)
	}
	if got := decodeReportInfo(text); got != text {
		t.Fatalf("expected plain description to pass through, got %q", got)
	}
}

func TestSplitPlayerIDList(t *testing.T) {
	ids := splitPlayerIDList(" 1001, 1002，1003|1001 ")
	if len(ids) != 3 || ids[0] != "1001" || ids[1] != "1002" || ids[2] != "1003" {
		t.Fatalf("unexpected player id list: %#v", ids)
	}
}

func TestBuildReportTextLog(t *testing.T) {
	lines := buildReportTextLog([]roomRecordAction{
		{OccurredAt: "2026-12-24 15:01:02", PlayerID: "1001", PlayerName: "玩家A", Seat: 0, Stage: 1, Action: "丢", ActionScore: 20, RemainingScore: 980},
		{OccurredAt: "2026-12-24 15:01:05", PlayerID: "1002", PlayerName: "玩家B", Seat: 2, Stage: 1, Action: "跟", ActionScore: 20, RemainingScore: 880},
		{OccurredAt: "2026-12-24 15:01:08", PlayerID: "1001", PlayerName: "玩家A", Seat: 0, Stage: 2, Action: "敲", ActionScore: 40, RemainingScore: 940},
	})
	if len(lines) != 6 {
		t.Fatalf("unexpected log line count: %#v", lines)
	}
	if lines[0] != "【第 1 轮】" || lines[3] != "" || lines[4] != "【第 2 轮】" {
		t.Fatalf("unexpected stage grouping: %#v", lines)
	}
	if lines[1] != "15:01:02  玩家A（ID 1001 · 1号位）  丢 20，剩余 980" {
		t.Fatalf("unexpected action line: %q", lines[1])
	}
}

func TestReportRequestDetailJSONIncludesEmbeddedReport(t *testing.T) {
	detail := reportRequestDetail{
		Report: reportRequestDetailInfo{
			reportRequestListItem: reportRequestListItem{ID: 7, RoomID: "88", Description: "测试"},
			PlayerCount:           5,
		},
		Players: []roomRecordRoundPlayer{},
		Actions: []roomRecordAction{},
		TextLog: []string{},
	}
	raw, err := json.Marshal(detail)
	if err != nil {
		t.Fatal(err)
	}
	text := string(raw)
	for _, key := range []string{`"report":{"id":7`, `"roomId":"88"`, `"description":"测试"`, `"playerCount":5`, `"players":[]`, `"textLog":[]`} {
		if !strings.Contains(text, key) {
			t.Fatalf("detail json missing %s: %s", key, text)
		}
	}
}
