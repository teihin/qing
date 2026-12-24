package api

import (
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func TestNormalizeSubmitReportRequest(t *testing.T) {
	normalized, err := normalizeSubmitReportRequest(submitReportRequest{
		ReporterID:        " 100001 ",
		RoomID:            "593037",
		Round:             292,
		ReportedPlayerIDs: []string{"285828", "628902", "285828"},
		Description:       "  两名玩家多次互相配合下注  ",
	})
	if err != nil {
		t.Fatalf("expected valid report, got %v", err)
	}
	if normalized.ReporterID != "100001" || normalized.RoomID != 593037 || normalized.Round != 292 {
		t.Fatalf("unexpected normalized identity fields: %#v", normalized)
	}
	if len(normalized.ReportedPlayerIDs) != 2 || normalized.ReportedPlayerIDs[0] != "285828" || normalized.ReportedPlayerIDs[1] != "628902" {
		t.Fatalf("expected deduplicated player ids, got %#v", normalized.ReportedPlayerIDs)
	}
	if normalized.Description != "两名玩家多次互相配合下注" {
		t.Fatalf("unexpected description: %q", normalized.Description)
	}

	invalidCases := []submitReportRequest{
		{ReporterID: "abc", RoomID: "593037", Round: 1, ReportedPlayerIDs: []string{"285828"}, Description: "x"},
		{ReporterID: "100001", RoomID: "0", Round: 1, ReportedPlayerIDs: []string{"285828"}, Description: "x"},
		{ReporterID: "100001", RoomID: "593037", Round: 0, ReportedPlayerIDs: []string{"285828"}, Description: "x"},
		{ReporterID: "100001", RoomID: "593037", Round: 1, ReportedPlayerIDs: []string{}, Description: "x"},
		{ReporterID: "100001", RoomID: "593037", Round: 1, ReportedPlayerIDs: []string{"285828"}, Description: "   "},
		{ReporterID: "100001", RoomID: "593037", Round: 1, ReportedPlayerIDs: []string{"285828"}, Description: strings.Repeat("测", 201)},
		{ReporterID: "100001", RoomID: "593037", Round: 1, ReportedPlayerIDs: []string{"285828"}, Description: "第一行\n第二行"},
	}
	for index, input := range invalidCases {
		if _, invalidErr := normalizeSubmitReportRequest(input); invalidErr == nil {
			t.Fatalf("case %d should be rejected: %#v", index, input)
		}
	}
}

func TestPublicSubmitReportOptionsAndValidation(t *testing.T) {
	optionsRecorder := httptest.NewRecorder()
	s := &Server{}
	s.handlePublicSubmitReportOptions(optionsRecorder, httptest.NewRequest(http.MethodOptions, "/api/game/report-requests", nil))
	if optionsRecorder.Code != http.StatusNoContent {
		t.Fatalf("expected 204 for OPTIONS, got %d", optionsRecorder.Code)
	}
	if optionsRecorder.Header().Get("Access-Control-Allow-Origin") != "*" ||
		optionsRecorder.Header().Get("Access-Control-Allow-Methods") == "" ||
		optionsRecorder.Header().Get("Access-Control-Allow-Headers") != "Content-Type" {
		t.Fatalf("unexpected CORS headers: %#v", optionsRecorder.Header())
	}

	request := httptest.NewRequest(http.MethodPost, "/api/game/report-requests",
		strings.NewReader(`{"reporterId":"100001","roomId":"593037","round":1,"reportedPlayerIds":[],"description":""}`))
	recorder := httptest.NewRecorder()
	s.handlePublicSubmitReportRequest(recorder, request)
	if recorder.Code != http.StatusBadRequest {
		t.Fatalf("expected 400 for invalid payload, got %d: %s", recorder.Code, recorder.Body.String())
	}
	if recorder.Header().Get("Access-Control-Allow-Origin") != "*" {
		t.Fatalf("POST response must expose CORS headers: %#v", recorder.Header())
	}
	if !strings.Contains(recorder.Body.String(), `"ok":false`) {
		t.Fatalf("unexpected error body: %s", recorder.Body.String())
	}
}
