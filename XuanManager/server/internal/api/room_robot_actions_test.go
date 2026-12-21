package api

import (
	"context"
	"database/sql"
	"database/sql/driver"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"sync"
	"testing"
	"time"

	"xuanmanager/internal/config"
)

type roomRobotActionState struct {
	mu            sync.Mutex
	terminalNo    string
	nickname      string
	clubID        string
	roomID        any
	workerID      any
	status        string
	enabled       int64
	desiredStatus string
	joinStatus    string
	workerOnline  int64
	commands      []map[string]driver.Value
	auditWrites   int
}

type roomRobotActionDriver struct{ state *roomRobotActionState }

func (d *roomRobotActionDriver) Open(string) (driver.Conn, error) {
	return &roomRobotActionConn{state: d.state}, nil
}

type roomRobotActionConn struct{ state *roomRobotActionState }

func (c *roomRobotActionConn) Prepare(string) (driver.Stmt, error) {
	return nil, errors.New("unexpected prepare")
}
func (c *roomRobotActionConn) Close() error              { return nil }
func (c *roomRobotActionConn) Begin() (driver.Tx, error) { return nil, errors.New("unexpected begin") }
func (c *roomRobotActionConn) QueryContext(_ context.Context, query string, _ []driver.NamedValue) (driver.Rows, error) {
	if !strings.Contains(query, "FROM mgr_automation_robot r") || !strings.Contains(query, "mgr_automation_worker w") {
		return nil, fmt.Errorf("unexpected query: %s", query)
	}
	st := c.state
	st.mu.Lock()
	defer st.mu.Unlock()
	return &roomOptionsTestRows{columns: []string{"terminal_no", "nickname", "club_id", "room_id", "worker_id", "status", "enabled", "desired_status", "join_status", "worker_online"}, rows: [][]driver.Value{{
		st.terminalNo, st.nickname, st.clubID, st.roomID, st.workerID, st.status, st.enabled, st.desiredStatus, st.joinStatus, st.workerOnline,
	}}}, nil
}
func (c *roomRobotActionConn) ExecContext(_ context.Context, query string, args []driver.NamedValue) (driver.Result, error) {
	c.state.mu.Lock()
	defer c.state.mu.Unlock()
	switch {
	case strings.Contains(query, "INSERT IGNORE INTO mgr_automation_worker_command"):
		fields := []string{"command_no", "worker_id", "robot_id", "command_type", "params_json", "idem_key", "ttl", "created_by"}
		item := map[string]driver.Value{}
		for index, field := range fields {
			if index < len(args) {
				item[field] = args[index].Value
			}
		}
		c.state.commands = append(c.state.commands, item)
		return driver.RowsAffected(1), nil
	case strings.Contains(query, "INSERT INTO mgr_audit_log"):
		c.state.auditWrites++
		return driver.RowsAffected(1), nil
	default:
		return nil, fmt.Errorf("unexpected exec: %s", query)
	}
}

func openRoomRobotActionDB(t *testing.T, state *roomRobotActionState) *sql.DB {
	t.Helper()
	name := fmt.Sprintf("room-robot-action-%d", time.Now().UnixNano())
	sql.Register(name, &roomRobotActionDriver{state: state})
	db, err := sql.Open(name, "")
	if err != nil {
		t.Fatalf("open fake db: %v", err)
	}
	t.Cleanup(func() { _ = db.Close() })
	return db
}

func callRoomRobotRedirect(server *Server, robotID string, body string) (*httptest.ResponseRecorder, clubRoomErrorEnvelope, *roomRobotRedirectResponse) {
	recorder := httptest.NewRecorder()
	request := httptest.NewRequest(http.MethodPost, "/api/game/room-maintenance/robots/"+robotID+"/redirect", strings.NewReader(body))
	request.SetPathValue("robotId", robotID)
	server.handleRedirectRoomRobot(recorder, request, principal{ID: 7, Username: "admin"})
	var errorEnvelope clubRoomErrorEnvelope
	var success struct {
		OK   bool                      `json:"ok"`
		Data roomRobotRedirectResponse `json:"data"`
	}
	if recorder.Code == http.StatusOK {
		if err := json.Unmarshal(recorder.Body.Bytes(), &success); err == nil && success.OK {
			return recorder, errorEnvelope, &success.Data
		}
	}
	_ = json.Unmarshal(recorder.Body.Bytes(), &errorEnvelope)
	return recorder, errorEnvelope, nil
}

func TestRedirectRoomRobotAssignQueuesTargetRoomCommand(t *testing.T) {
	state := &roomRobotActionState{terminalNo: "Tworker002", nickname: "洛子霜", clubID: "678565", roomID: int64(200945), workerID: int64(7), status: "playing", enabled: 1, desiredStatus: "running", joinStatus: "joined", workerOnline: 1}
	db := openRoomRobotActionDB(t, state)
	client := fakeGameHTTPClient(func(request *http.Request) (*http.Response, error) {
		if request.URL.Query().Get("header") != clubRoomCommand {
			t.Fatalf("unexpected game command: %s", request.URL.Query().Get("header"))
		}
		return &http.Response{StatusCode: http.StatusOK, Body: io.NopCloser(strings.NewReader(`{"ret_code":512,"ret_result":[{"room_id":851724,"room_count":1}]}`))}, nil
	})
	server := &Server{db: db, cfg: config.Config{GameAdminURL: "http://127.0.0.1:8890"}, gameHTTPClient: client}
	recorder, _, data := callRoomRobotRedirect(server, "1", `{"action":"assign","targetRoomId":851724}`)
	if recorder.Code != http.StatusOK || data == nil || !data.Queued || data.CurrentRoomID != 200945 || data.TargetRoomID != 851724 {
		t.Fatalf("status=%d body=%s", recorder.Code, recorder.Body.String())
	}
	if !strings.HasPrefix(data.CommandNo, "WC") || !strings.Contains(data.Message, "当前这一局") || !strings.Contains(data.Message, "851724") {
		t.Fatalf("unexpected redirect result: %+v", data)
	}
	state.mu.Lock()
	defer state.mu.Unlock()
	if len(state.commands) != 1 || state.auditWrites != 1 {
		t.Fatalf("commands=%d audits=%d", len(state.commands), state.auditWrites)
	}
	command := state.commands[0]
	if command["command_type"] != "REDIRECT_TERMINAL" || command["worker_id"] != int64(7) || command["robot_id"] != int64(1) {
		t.Fatalf("unexpected queued command: %#v", command)
	}
	params, _ := command["params_json"].(string)
	if !strings.Contains(params, `"mode":"room"`) || !strings.Contains(params, `"roomId":851724`) {
		t.Fatalf("unexpected redirect params: %s", params)
	}
}

func TestRedirectRoomRobotRematchQueuesFindCommandWithoutGameCall(t *testing.T) {
	state := &roomRobotActionState{terminalNo: "Tworker002", nickname: "洛子霜", clubID: "678565", roomID: int64(200945), workerID: int64(7), status: "seated", enabled: 1, desiredStatus: "running", joinStatus: "joined", workerOnline: 1}
	db := openRoomRobotActionDB(t, state)
	gameCalls := 0
	client := fakeGameHTTPClient(func(request *http.Request) (*http.Response, error) {
		gameCalls++
		return nil, errors.New("must not call game")
	})
	server := &Server{db: db, cfg: config.Config{GameAdminURL: "http://127.0.0.1:8890"}, gameHTTPClient: client}
	recorder, _, data := callRoomRobotRedirect(server, "1", `{"action":"rematch","targetRoomId":0}`)
	if recorder.Code != http.StatusOK || data == nil || data.TargetRoomID != 0 || data.CurrentRoomID != 200945 || !strings.Contains(data.Message, "重新找房") {
		t.Fatalf("status=%d body=%s", recorder.Code, recorder.Body.String())
	}
	if gameCalls != 0 {
		t.Fatalf("rematch should not query game rooms, calls=%d", gameCalls)
	}
	state.mu.Lock()
	defer state.mu.Unlock()
	if len(state.commands) != 1 || state.commands[0]["command_type"] != "REDIRECT_TERMINAL" {
		t.Fatalf("unexpected commands: %#v", state.commands)
	}
	params, _ := state.commands[0]["params_json"].(string)
	if !strings.Contains(params, `"mode":"find"`) || !strings.Contains(params, `"roomId":0`) {
		t.Fatalf("unexpected rematch params: %s", params)
	}
}

func TestRedirectRoomRobotRejectsUnavailableTargetsAndStates(t *testing.T) {
	tests := []struct {
		name, body, wantCode string
		state                roomRobotActionState
		gameRooms            string
		wantStatus           int
	}{
		{name: "paused robot", body: `{"action":"rematch"}`, state: roomRobotActionState{clubID: "678565", roomID: int64(200945), workerID: int64(7), status: "paused", enabled: 1, desiredStatus: "paused", joinStatus: "joined", workerOnline: 1}, wantStatus: http.StatusConflict, wantCode: "ROBOT_NOT_RUNNING"},
		{name: "offline worker", body: `{"action":"rematch"}`, state: roomRobotActionState{clubID: "678565", roomID: int64(200945), workerID: int64(7), status: "playing", enabled: 1, desiredStatus: "running", joinStatus: "joined", workerOnline: 0}, wantStatus: http.StatusConflict, wantCode: "ROBOT_WORKER_OFFLINE"},
		{name: "same target room", body: `{"action":"assign","targetRoomId":200945}`, state: roomRobotActionState{clubID: "678565", roomID: int64(200945), workerID: int64(7), status: "playing", enabled: 1, desiredStatus: "running", joinStatus: "joined", workerOnline: 1}, wantStatus: http.StatusConflict, wantCode: "ROBOT_ALREADY_IN_TARGET"},
		{name: "target not visible", body: `{"action":"assign","targetRoomId":999999}`, state: roomRobotActionState{clubID: "678565", roomID: int64(200945), workerID: int64(7), status: "playing", enabled: 1, desiredStatus: "running", joinStatus: "joined", workerOnline: 1}, gameRooms: `{"ret_code":512,"ret_result":[{"room_id":851724,"room_count":1}]}`, wantStatus: http.StatusNotFound, wantCode: "TARGET_ROOM_NOT_FOUND"},
		{name: "not in room rematch", body: `{"action":"rematch"}`, state: roomRobotActionState{clubID: "678565", roomID: nil, workerID: int64(7), status: "idle", enabled: 1, desiredStatus: "running", joinStatus: "joined", workerOnline: 1}, wantStatus: http.StatusConflict, wantCode: "ROBOT_NOT_IN_ROOM"},
	}
	for _, test := range tests {
		t.Run(test.name, func(t *testing.T) {
			state := test.state
			db := openRoomRobotActionDB(t, &state)
			client := fakeGameHTTPClient(func(request *http.Request) (*http.Response, error) {
				if test.gameRooms == "" {
					t.Fatal("game service should not be called")
				}
				return &http.Response{StatusCode: http.StatusOK, Body: io.NopCloser(strings.NewReader(test.gameRooms))}, nil
			})
			server := &Server{db: db, cfg: config.Config{GameAdminURL: "http://127.0.0.1:8890"}, gameHTTPClient: client}
			recorder, envelope, data := callRoomRobotRedirect(server, "1", test.body)
			if recorder.Code != test.wantStatus || data != nil || envelope.Error.Code != test.wantCode {
				t.Fatalf("status=%d body=%s", recorder.Code, recorder.Body.String())
			}
			state.mu.Lock()
			defer state.mu.Unlock()
			if len(state.commands) != 0 || state.auditWrites != 0 {
				t.Fatalf("rejected action must not queue or audit: commands=%d audits=%d", len(state.commands), state.auditWrites)
			}
		})
	}
}

func TestRedirectRoomRobotBatchQueuesMultipleWithSharedRoomLookup(t *testing.T) {
	state := &roomRobotActionState{terminalNo: "Tworker002", nickname: "洛子霜", clubID: "678565", roomID: int64(200945), workerID: int64(7), status: "playing", enabled: 1, desiredStatus: "running", joinStatus: "joined", workerOnline: 1}
	db := openRoomRobotActionDB(t, state)
	gameCalls := 0
	client := fakeGameHTTPClient(func(request *http.Request) (*http.Response, error) {
		gameCalls++
		return &http.Response{StatusCode: http.StatusOK, Body: io.NopCloser(strings.NewReader(`{"ret_code":512,"ret_result":[{"room_id":851724,"room_count":1}]}`))}, nil
	})
	server := &Server{db: db, cfg: config.Config{GameAdminURL: "http://127.0.0.1:8890"}, gameHTTPClient: client}
	recorder := httptest.NewRecorder()
	request := httptest.NewRequest(http.MethodPost, "/api/game/room-maintenance/robots/redirect-batch", strings.NewReader(`{"robotIds":[1,2,2],"action":"assign","targetRoomId":851724}`))
	server.handleRedirectRoomRobotsBatch(recorder, request, principal{ID: 7, Username: "admin"})
	if recorder.Code != http.StatusOK {
		t.Fatalf("status=%d body=%s", recorder.Code, recorder.Body.String())
	}
	var envelope struct {
		OK   bool                           `json:"ok"`
		Data roomRobotBatchRedirectResponse `json:"data"`
	}
	if err := json.Unmarshal(recorder.Body.Bytes(), &envelope); err != nil {
		t.Fatalf("decode: %v", err)
	}
	data := envelope.Data
	if !envelope.OK || data.Requested != 2 || data.Queued != 2 || data.Failed != 0 || len(data.Results) != 2 {
		t.Fatalf("unexpected batch result: %+v", data)
	}
	if data.Results[0].RobotID != 1 || data.Results[1].RobotID != 2 || !data.Results[0].OK || !data.Results[1].OK {
		t.Fatalf("unexpected per-robot results: %+v", data.Results)
	}
	if gameCalls != 1 {
		t.Fatalf("same club target rooms should be queried once, calls=%d", gameCalls)
	}
	state.mu.Lock()
	defer state.mu.Unlock()
	if len(state.commands) != 2 || state.commands[0]["robot_id"] != int64(1) || state.commands[1]["robot_id"] != int64(2) {
		t.Fatalf("unexpected queued batch commands: %#v", state.commands)
	}
}

func TestRedirectRoomRobotBatchReportsFailuresForUnavailableRobots(t *testing.T) {
	state := &roomRobotActionState{terminalNo: "Tworker002", nickname: "洛子霜", clubID: "678565", roomID: int64(200945), workerID: int64(7), status: "paused", enabled: 1, desiredStatus: "paused", joinStatus: "joined", workerOnline: 1}
	db := openRoomRobotActionDB(t, state)
	server := &Server{db: db, cfg: config.Config{GameAdminURL: "http://127.0.0.1:8890"}}
	recorder := httptest.NewRecorder()
	request := httptest.NewRequest(http.MethodPost, "/api/game/room-maintenance/robots/redirect-batch", strings.NewReader(`{"robotIds":[1,2],"action":"rematch","targetRoomId":0}`))
	server.handleRedirectRoomRobotsBatch(recorder, request, principal{ID: 7, Username: "admin"})
	if recorder.Code != http.StatusOK {
		t.Fatalf("status=%d body=%s", recorder.Code, recorder.Body.String())
	}
	var envelope struct {
		Data roomRobotBatchRedirectResponse `json:"data"`
	}
	if err := json.Unmarshal(recorder.Body.Bytes(), &envelope); err != nil {
		t.Fatalf("decode: %v", err)
	}
	data := envelope.Data
	if data.Requested != 2 || data.Queued != 0 || data.Failed != 2 || len(data.Results) != 2 {
		t.Fatalf("unexpected batch failure summary: %+v", data)
	}
	for _, item := range data.Results {
		if item.OK || item.Code != "ROBOT_NOT_RUNNING" || item.Message == "" {
			t.Fatalf("unexpected failed item: %+v", item)
		}
	}
	state.mu.Lock()
	defer state.mu.Unlock()
	if len(state.commands) != 0 {
		t.Fatalf("failed robots must not queue commands: %#v", state.commands)
	}
}
