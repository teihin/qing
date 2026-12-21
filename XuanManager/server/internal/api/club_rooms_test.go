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
	"testing"
	"time"

	"xuanmanager/internal/config"
)

type clubRoomErrorEnvelope struct {
	OK    bool `json:"ok"`
	Error struct {
		Code    string `json:"code"`
		Message string `json:"message"`
	} `json:"error"`
}

func TestListClubRoomsUsesClubRoomCommandAndKeepsOrder(t *testing.T) {
	calls := 0
	client := fakeGameHTTPClient(func(request *http.Request) (*http.Response, error) {
		calls++
		if request.URL.Path != "/hall/command" || request.URL.Query().Get("header") != "查询_俱乐部_房间_信息" {
			t.Fatalf("unexpected request: %s", request.URL.String())
		}
		var params map[string]any
		if err := json.Unmarshal([]byte(request.URL.Query().Get("param")), &params); err != nil {
			t.Fatalf("decode params: %v", err)
		}
		if params["club_id"] != "875111" || params["page"] != float64(0) || params["count"] != float64(50) {
			t.Fatalf("unexpected club/page params: %#v", params)
		}
		if params["is_have_site"] != "0" || params["fillter_01"] != "" || params["is_zip_result"] != "0" {
			t.Fatalf("unexpected filter/zip params: %#v", params)
		}
		contextValue, _ := params["context"].(string)
		if !strings.HasPrefix(contextValue, "xuan-admin-club-room-list-") {
			t.Fatalf("unexpected context: %#v", params["context"])
		}
		if _, exists := params["union_id"]; exists {
			t.Fatalf("union_id must not be sent to the game command: %#v", params)
		}
		body := `{"ret_code":512,"ret_result":[` +
			`{"room_id":851725,"union_name":"示例联盟","room_status":"准备","play_mode":"传销扯旋","special_rule":["地九王","底皮1/3"],"round_count":0,"game_round":10,"remark":"00:45","player_and_watcher_count":2,"max_number":8,"create_datetime":"2026-12-21 11:05:00","creater_name":"boss","creater_guuid":"648425","club_guuid":"875111","player_list":["甲"],"is_sitedowned":"False","room_count":2},` +
			`{"room_id":851724,"union_name":"示例联盟","room_status":"游戏中","play_mode":"传销扯旋","special_rule":null,"round_count":3,"game_round":10,"remark":"00:20","player_and_watcher_count":3,"max_number":8,"create_datetime":"2026-12-21 11:00:00","creater_name":"boss","creater_guuid":"648425","club_guuid":"875111","player_list":["乙","丙","丁"],"is_sitedowned":"False","room_count":2}` +
			`]}`
		return &http.Response{StatusCode: http.StatusOK, Body: io.NopCloser(strings.NewReader(body))}, nil
	})
	server := &Server{cfg: config.Config{GameAdminURL: "http://127.0.0.1:8890"}, gameHTTPClient: client}
	recorder := httptest.NewRecorder()
	request := httptest.NewRequest(http.MethodGet, "/api/game/room-maintenance/rooms?scope=club&id=875111", nil)
	server.handleListClubRooms(recorder, request, principal{})
	if recorder.Code != http.StatusOK {
		t.Fatalf("status = %d, body = %s", recorder.Code, recorder.Body.String())
	}
	var envelope struct {
		OK   bool                  `json:"ok"`
		Data clubRoomQueryResponse `json:"data"`
	}
	if err := json.Unmarshal(recorder.Body.Bytes(), &envelope); err != nil {
		t.Fatalf("decode response: %v", err)
	}
	data := envelope.Data
	if calls != 1 || !envelope.OK || !data.Available || data.Source != "kb_club_rooms" {
		t.Fatalf("unexpected response envelope: calls=%d body=%s", calls, recorder.Body.String())
	}
	if data.Target.Scope != "club" || data.Target.QueryID != "875111" || data.Target.ClubID != "875111" || data.Target.UnionName != "示例联盟" {
		t.Fatalf("unexpected target: %#v", data.Target)
	}
	if data.Total != 2 || len(data.Rooms) != 2 || data.PlayerAndWatcherCount != 5 || data.PlayingCount != 1 || data.ReadyCount != 1 {
		t.Fatalf("unexpected summary: %#v", data)
	}
	if data.Rooms[0].RoomID != 851725 || data.Rooms[1].RoomID != 851724 {
		t.Fatalf("server order must be preserved, got %#v", []int64{data.Rooms[0].RoomID, data.Rooms[1].RoomID})
	}
	if data.Rooms[1].SpecialRule == nil || len(data.Rooms[1].SpecialRule) != 0 {
		t.Fatalf("null special_rule should normalize to an empty slice: %#v", data.Rooms[1].SpecialRule)
	}
	if len(data.Rooms[0].PlayerList) != 1 || data.Rooms[0].PlayerList[0] != "甲" || data.Rooms[0].PlayerAndWatcherCount != 2 || data.Rooms[0].MaxNumber != 8 {
		t.Fatalf("unexpected first room: %#v", data.Rooms[0])
	}
}

func TestListClubRoomsPassesFiltersAndAcceptsEmptyArray(t *testing.T) {
	client := fakeGameHTTPClient(func(request *http.Request) (*http.Response, error) {
		if request.URL.Query().Get("header") != "查询_俱乐部_房间_信息" {
			t.Fatalf("unexpected header: %s", request.URL.Query().Get("header"))
		}
		var params map[string]any
		if err := json.Unmarshal([]byte(request.URL.Query().Get("param")), &params); err != nil {
			t.Fatalf("decode params: %v", err)
		}
		if params["club_id"] != "875111" || params["is_have_site"] != "1" || params["fillter_01"] != "小" {
			t.Fatalf("filters were not forwarded: %#v", params)
		}
		return &http.Response{StatusCode: http.StatusOK, Body: io.NopCloser(strings.NewReader(`{"ret_code":512,"ret_result":[]}`))}, nil
	})
	server := &Server{cfg: config.Config{GameAdminURL: "http://127.0.0.1:8890"}, gameHTTPClient: client}
	recorder := httptest.NewRecorder()
	request := httptest.NewRequest(http.MethodGet, "/api/game/room-maintenance/rooms?clubId=875111&isHaveSite=1&fillter01=%E5%B0%8F", nil)
	server.handleListClubRooms(recorder, request, principal{})
	if recorder.Code != http.StatusOK {
		t.Fatalf("status = %d, body = %s", recorder.Code, recorder.Body.String())
	}
	var envelope struct {
		Data clubRoomQueryResponse `json:"data"`
	}
	if err := json.Unmarshal(recorder.Body.Bytes(), &envelope); err != nil {
		t.Fatalf("decode response: %v", err)
	}
	if envelope.Data.Total != 0 || envelope.Data.Rooms == nil || len(envelope.Data.Rooms) != 0 || envelope.Data.Target.Scope != "club" || envelope.Data.Target.QueryID != "875111" {
		t.Fatalf("empty success should return a non-nil empty list: %#v", envelope.Data)
	}
}

func TestListClubRoomsRejectsInvalidQueryBeforeCallingGame(t *testing.T) {
	calls := 0
	client := fakeGameHTTPClient(func(request *http.Request) (*http.Response, error) {
		calls++
		return nil, errors.New("must not be called")
	})
	server := &Server{cfg: config.Config{GameAdminURL: "http://127.0.0.1:8890"}, gameHTTPClient: client}
	paths := []string{
		"/api/game/room-maintenance/rooms",
		"/api/game/room-maintenance/rooms?scope=club&id=12345",
		"/api/game/room-maintenance/rooms?scope=union&id=abc123",
		"/api/game/room-maintenance/rooms?scope=other&id=123456",
		"/api/game/room-maintenance/rooms?scope=club&id=123456&isHaveSite=yes",
		"/api/game/room-maintenance/rooms?scope=club&id=123456&fillter01=" + strings.Repeat("a", clubRoomQueryMaxFilterLength+1),
	}
	for _, path := range paths {
		recorder := httptest.NewRecorder()
		server.handleListClubRooms(recorder, httptest.NewRequest(http.MethodGet, path, nil), principal{})
		var envelope clubRoomErrorEnvelope
		if err := json.Unmarshal(recorder.Body.Bytes(), &envelope); err != nil {
			t.Fatalf("path %s decode response: %v", path, err)
		}
		if recorder.Code != http.StatusBadRequest || envelope.Error.Code != "INVALID_FILTER" {
			t.Fatalf("path %s status=%d body=%s", path, recorder.Code, recorder.Body.String())
		}
	}
	if calls != 0 {
		t.Fatalf("invalid input must not call game service, calls=%d", calls)
	}
}

func TestListClubRoomsMapsGameFailuresToSafeResponses(t *testing.T) {
	tests := []struct {
		name         string
		body         string
		networkError bool
		wantStatus   int
		wantCode     string
	}{
		{name: "missing club", body: `{"ret_code":769,"ret_result":[]}`, wantStatus: http.StatusNotFound, wantCode: "ROOM_CLUB_NOT_FOUND"},
		{name: "rejected", body: `{"ret_code":700,"ret_result":[]}`, wantStatus: http.StatusBadGateway, wantCode: "ROOM_LIST_REJECTED"},
		{name: "object instead of array", body: `{"ret_code":512,"ret_result":{}}`, wantStatus: http.StatusBadGateway, wantCode: "ROOM_LIST_BAD_RESPONSE"},
		{name: "string envelope", body: `{"ret_code":512,"ret_result":"[]"}`, wantStatus: http.StatusBadGateway, wantCode: "ROOM_LIST_BAD_RESPONSE"},
		{name: "room count below array length", body: `{"ret_code":512,"ret_result":[{"room_id":11,"round_count":0,"game_round":1,"player_and_watcher_count":0,"max_number":8,"room_count":0}]}`, wantStatus: http.StatusBadGateway, wantCode: "ROOM_LIST_BAD_RESPONSE"},
		{name: "negative count", body: `{"ret_code":512,"ret_result":[{"room_id":11,"round_count":0,"game_round":1,"player_and_watcher_count":-1,"max_number":8,"room_count":1}]}`, wantStatus: http.StatusBadGateway, wantCode: "ROOM_LIST_BAD_RESPONSE"},
		{name: "network error", networkError: true, wantStatus: http.StatusBadGateway, wantCode: "ROOM_LIST_UNAVAILABLE"},
	}
	for _, test := range tests {
		t.Run(test.name, func(t *testing.T) {
			client := fakeGameHTTPClient(func(request *http.Request) (*http.Response, error) {
				if test.networkError {
					return nil, errors.New("dial game service failed")
				}
				return &http.Response{StatusCode: http.StatusOK, Body: io.NopCloser(strings.NewReader(test.body))}, nil
			})
			server := &Server{cfg: config.Config{GameAdminURL: "http://127.0.0.1:8890"}, gameHTTPClient: client}
			recorder := httptest.NewRecorder()
			server.handleListClubRooms(recorder, httptest.NewRequest(http.MethodGet, "/api/game/room-maintenance/rooms?scope=club&id=875111", nil), principal{})
			var envelope clubRoomErrorEnvelope
			if err := json.Unmarshal(recorder.Body.Bytes(), &envelope); err != nil {
				t.Fatalf("decode response: %v body=%s", err, recorder.Body.String())
			}
			if recorder.Code != test.wantStatus || envelope.Error.Code != test.wantCode {
				t.Fatalf("status=%d code=%q body=%s", recorder.Code, envelope.Error.Code, recorder.Body.String())
			}
			if strings.Contains(recorder.Body.String(), "dial game service failed") {
				t.Fatalf("internal transport error leaked: %s", recorder.Body.String())
			}
		})
	}
}

type clubRoomUnionTestDriver struct {
	wantUnionID string
	ownerClubID string
	unionName   string
	gotQuery    string
	gotArg      string
}

func (d *clubRoomUnionTestDriver) Open(string) (driver.Conn, error) {
	return &clubRoomUnionTestConn{driver: d}, nil
}

type clubRoomUnionTestConn struct{ driver *clubRoomUnionTestDriver }

func (c *clubRoomUnionTestConn) Prepare(string) (driver.Stmt, error) {
	return nil, errors.New("unexpected prepare")
}
func (c *clubRoomUnionTestConn) Close() error { return nil }
func (c *clubRoomUnionTestConn) Begin() (driver.Tx, error) {
	return nil, errors.New("unexpected begin")
}
func (c *clubRoomUnionTestConn) QueryContext(_ context.Context, query string, args []driver.NamedValue) (driver.Rows, error) {
	if strings.Contains(query, "mgr_automation_robot") || strings.Contains(query, "usr_round_score") || strings.Contains(query, "usr_total_score") {
		return &roomOptionsTestRows{columns: []string{}}, nil
	}
	c.driver.gotQuery = query
	if len(args) == 1 {
		c.driver.gotArg = fmt.Sprint(args[0].Value)
	}
	return &clubRoomUnionTestRows{driver: c.driver}, nil
}

type clubRoomUnionTestRows struct {
	driver *clubRoomUnionTestDriver
	done   bool
}

func (r *clubRoomUnionTestRows) Columns() []string { return []string{"club_guuid", "union_name"} }
func (r *clubRoomUnionTestRows) Close() error      { return nil }
func (r *clubRoomUnionTestRows) Next(dest []driver.Value) error {
	if r.done {
		return io.EOF
	}
	r.done = true
	dest[0] = r.driver.ownerClubID
	dest[1] = r.driver.unionName
	return nil
}

func TestResolveActiveUnionOwnerClubUsesV2UnionTable(t *testing.T) {
	drv := &clubRoomUnionTestDriver{wantUnionID: "310521", ownerClubID: "875111", unionName: "示例联盟"}
	driverName := fmt.Sprintf("club-room-union-resolver-%d", time.Now().UnixNano())
	sql.Register(driverName, drv)
	db, err := sql.Open(driverName, "")
	if err != nil {
		t.Fatalf("open fake db: %v", err)
	}
	defer db.Close()
	server := &Server{db: db}
	clubID, unionName, err := server.resolveActiveUnionOwnerClub(context.Background(), "310521")
	if err != nil || clubID != "875111" || unionName != "示例联盟" {
		t.Fatalf("resolved owner = %q %q %v", clubID, unionName, err)
	}
	if !strings.Contains(drv.gotQuery, "kbedm.club_union_info") || !strings.Contains(drv.gotQuery, "status = 'used'") || strings.Contains(drv.gotQuery, "union_guuid_info") {
		t.Fatalf("unexpected union lookup SQL: %s", drv.gotQuery)
	}
	if drv.gotArg != drv.wantUnionID {
		t.Fatalf("union id arg = %q, want %q", drv.gotArg, drv.wantUnionID)
	}
}

func TestListClubRoomsResolvesUnionToOwnerClubBeforeGameQuery(t *testing.T) {
	drv := &clubRoomUnionTestDriver{wantUnionID: "500215", ownerClubID: "565107", unionName: "示例联盟"}
	driverName := fmt.Sprintf("club-room-union-handler-%d", time.Now().UnixNano())
	sql.Register(driverName, drv)
	db, err := sql.Open(driverName, "")
	if err != nil {
		t.Fatalf("open fake db: %v", err)
	}
	defer db.Close()
	client := fakeGameHTTPClient(func(request *http.Request) (*http.Response, error) {
		if request.URL.Query().Get("header") != "查询_俱乐部_房间_信息" {
			t.Fatalf("unexpected header: %s", request.URL.Query().Get("header"))
		}
		var params map[string]any
		if err := json.Unmarshal([]byte(request.URL.Query().Get("param")), &params); err != nil {
			t.Fatalf("decode params: %v", err)
		}
		if params["club_id"] != "565107" || params["is_zip_result"] != "0" {
			t.Fatalf("union query must send resolved owner club_id: %#v", params)
		}
		body := `{"ret_code":512,"ret_result":[{"room_id":280384,"union_name":"示例联盟","room_status":"准备","play_mode":"传销扯旋","special_rule":["底皮10/20"],"round_count":0,"game_round":99999,"remark":"166:39","player_and_watcher_count":1,"max_number":8,"create_datetime":"2026-12-21 13:02:30","creater_name":"boss","creater_guuid":"457577","club_guuid":"565107","player_list":["甲"],"room_count":1}]}`
		return &http.Response{StatusCode: http.StatusOK, Body: io.NopCloser(strings.NewReader(body))}, nil
	})
	server := &Server{db: db, cfg: config.Config{GameAdminURL: "http://127.0.0.1:8890"}, gameHTTPClient: client}
	recorder := httptest.NewRecorder()
	server.handleListClubRooms(recorder, httptest.NewRequest(http.MethodGet, "/api/game/room-maintenance/rooms?scope=union&id=500215", nil), principal{})
	if recorder.Code != http.StatusOK {
		t.Fatalf("status = %d, body = %s", recorder.Code, recorder.Body.String())
	}
	var envelope struct {
		Data clubRoomQueryResponse `json:"data"`
	}
	if err := json.Unmarshal(recorder.Body.Bytes(), &envelope); err != nil {
		t.Fatalf("decode response: %v", err)
	}
	data := envelope.Data
	if data.Target.Scope != "union" || data.Target.QueryID != "500215" || data.Target.ClubID != "565107" || data.Target.UnionID != "500215" || data.Target.UnionName != "示例联盟" {
		t.Fatalf("unexpected resolved target: %#v", data.Target)
	}
	if data.Total != 1 || len(data.Rooms) != 1 || data.Rooms[0].RoomID != 280384 {
		t.Fatalf("unexpected union room result: %#v", data)
	}
}

type roomOptionsTestDriver struct{}

func (d *roomOptionsTestDriver) Open(string) (driver.Conn, error) {
	return &roomOptionsTestConn{}, nil
}

type roomOptionsTestConn struct{}

func (c *roomOptionsTestConn) Prepare(string) (driver.Stmt, error) {
	return nil, errors.New("unexpected prepare")
}
func (c *roomOptionsTestConn) Close() error              { return nil }
func (c *roomOptionsTestConn) Begin() (driver.Tx, error) { return nil, errors.New("unexpected begin") }
func (c *roomOptionsTestConn) QueryContext(_ context.Context, query string, _ []driver.NamedValue) (driver.Rows, error) {
	switch {
	case strings.Contains(query, "FROM kbedm.club_union_info cu"):
		return &roomOptionsTestRows{columns: []string{"union_id", "union_name", "club_guuid", "club_name"}, rows: [][]driver.Value{
			{"500215", " 示例联盟 ", "565107", " 测奖池 "},
			{"500215", "重复联盟", "565107", "重复俱乐部"},
			{"", "无编号", "565107", "俱乐部"},
			{"500216", "另一个联盟", "565108", ""},
		}}, nil
	case strings.Contains(query, "FROM kbedm.club_guuid_info"):
		return &roomOptionsTestRows{columns: []string{"club_guuid", "club_name"}, rows: [][]driver.Value{
			{"535696", " 独立俱乐部 "},
			{"535696", "重复独立俱乐部"},
			{"", "无编号"},
			{"535697", "第二俱乐部"},
		}}, nil
	default:
		return nil, fmt.Errorf("unexpected options query: %s", query)
	}
}

type roomOptionsTestRows struct {
	columns []string
	rows    [][]driver.Value
	index   int
}

func (r *roomOptionsTestRows) Columns() []string { return r.columns }
func (r *roomOptionsTestRows) Close() error      { return nil }
func (r *roomOptionsTestRows) Next(dest []driver.Value) error {
	if r.index >= len(r.rows) {
		return io.EOF
	}
	copy(dest, r.rows[r.index])
	r.index++
	return nil
}

func TestMergeClubRoomParticipantsIncludesRobotsHumansAndRoomIsolatedWinLoss(t *testing.T) {
	rooms := []clubRoomItem{
		{RoomID: 200945, PlayerList: []string{"737012", "624298", "282026", "999001", "880001"}},
		{RoomID: 293567, PlayerList: []string{"762779"}},
		{RoomID: 1},
	}
	records := []clubRoomRobotRecord{
		{RoomID: 200945, Robot: clubRoomRobot{RobotID: 1, TerminalNo: "Tworker002", Nickname: "洛子霜", PlayerID: "737012", SeatNo: 1, Status: "seated"}},
		{RoomID: 200945, Robot: clubRoomRobot{RobotID: 11, TerminalNo: "Tworker012", Nickname: "安稳日子", PlayerID: "624298", SeatNo: 3, Status: "seated"}},
		{RoomID: 293567, Robot: clubRoomRobot{RobotID: 20, TerminalNo: "Tworker021", Nickname: "不羁的风", PlayerID: "762779", SeatNo: 2, Status: "playing"}},
	}
	roundScores := []clubRoomRoundScore{
		{RoomID: 200945, PlayerID: "737012", PlayerName: "洛子霜", Rounds: 14, NetWin: 3000},
		{RoomID: 200945, PlayerID: "624298", PlayerName: "安稳日子", Rounds: 8, NetWin: -240},
		{RoomID: 200945, PlayerID: "282026", PlayerName: "月色黯然", Rounds: 6, NetWin: -1000},
		{RoomID: 200945, PlayerID: "805931", PlayerName: "沈子川", Rounds: 8, NetWin: -820},
		{RoomID: 200945, PlayerID: "880001", PlayerName: "无终端机器人", Rounds: 2, NetWin: 150},
		{RoomID: 200945, PlayerID: "777777", PlayerName: "已离桌真人", Rounds: 3, NetWin: 500},
	}
	seatFour := 4
	totalPlayers := []clubRoomTotalScore{
		{RoomID: 200945, PlayerID: "737012", PlayerName: "洛子霜", SeatNo: &seatFour},
		{RoomID: 200945, PlayerID: "999001", PlayerName: "挂机真人", SeatNo: &seatFour},
	}
	robotGuuids := map[string]bool{"737012": true, "624298": true, "762779": true, "880001": true, "999002": true}
	mergeClubRoomParticipants(rooms, records, roundScores, totalPlayers, robotGuuids)
	room := rooms[0]
	if room.RobotCount != 3 || len(room.Players) != 5 {
		t.Fatalf("room 200945 should only keep seated players: robotCount=%d players=%+v", room.RobotCount, room.Players)
	}
	byID := map[string]clubRoomParticipant{}
	for _, player := range room.Players {
		byID[player.PlayerID] = player
	}
	if p := byID["737012"]; !p.IsRobot || p.RobotID != 1 || p.Rounds != 14 || p.NetWin != 3000 || p.SeatNo == nil || *p.SeatNo != 1 {
		t.Fatalf("unexpected in-room robot: %+v", p)
	}
	if p := byID["282026"]; p.IsRobot || p.Rounds != 6 || p.NetWin != -1000 || p.PlayerName != "月色黯然" {
		t.Fatalf("unexpected human participant: %+v", p)
	}
	if p := byID["999001"]; p.IsRobot || p.Rounds != 0 || p.NetWin != 0 || p.PlayerName != "挂机真人" || p.SeatNo == nil || *p.SeatNo != 4 {
		t.Fatalf("unexpected zero-round human participant: %+v", p)
	}
	if p := byID["880001"]; !p.IsRobot || p.RobotID != 0 || p.Rounds != 2 || p.NetWin != 150 {
		t.Fatalf("robot without current terminal record should still be marked by guuid: %+v", p)
	}
	if _, exists := byID["805931"]; exists {
		t.Fatalf("left human player 805931 must be filtered out: %+v", byID["805931"])
	}
	if _, exists := byID["777777"]; exists {
		t.Fatalf("left human player 777777 must be filtered out: %+v", byID["777777"])
	}
	if rooms[0].Players[0].NetWin != 3000 {
		t.Fatalf("participants should sort by net win descending: %+v", rooms[0].Players)
	}
	if rooms[1].RobotCount != 1 || len(rooms[1].Players) != 1 || rooms[1].Players[0].Rounds != 0 || rooms[1].Players[0].NetWin != 0 {
		t.Fatalf("robot without played rounds must not reuse another room's score: %+v", rooms[1].Players)
	}
	if rooms[2].RobotCount != 0 || rooms[2].Players == nil || len(rooms[2].Players) != 0 {
		t.Fatalf("room without participants should get non-nil empty list: %+v", rooms[2])
	}
}

func TestRoomMaintenanceOptionsReturnsActiveUnionsAndIndependentClubs(t *testing.T) {
	name := fmt.Sprintf("room-options-test-%d", time.Now().UnixNano())
	sql.Register(name, &roomOptionsTestDriver{})
	db, err := sql.Open(name, "")
	if err != nil {
		t.Fatalf("open fake db: %v", err)
	}
	defer db.Close()
	server := &Server{db: db}
	recorder := httptest.NewRecorder()
	server.handleRoomMaintenanceOptions(recorder, httptest.NewRequest(http.MethodGet, "/api/game/room-maintenance/options", nil), principal{})
	if recorder.Code != http.StatusOK {
		t.Fatalf("status=%d body=%s", recorder.Code, recorder.Body.String())
	}
	var envelope struct {
		OK   bool                           `json:"ok"`
		Data roomMaintenanceOptionsResponse `json:"data"`
	}
	if err := json.Unmarshal(recorder.Body.Bytes(), &envelope); err != nil {
		t.Fatalf("decode response: %v body=%s", err, recorder.Body.String())
	}
	if !envelope.OK || len(envelope.Data.Unions) != 2 || len(envelope.Data.Clubs) != 2 {
		t.Fatalf("unexpected options: %+v", envelope.Data)
	}
	firstUnion := envelope.Data.Unions[0]
	if firstUnion.UnionID != "500215" || firstUnion.UnionName != "示例联盟" || firstUnion.OwnerClubID != "565107" || firstUnion.OwnerClubName != "测奖池" {
		t.Fatalf("unexpected first union: %+v", firstUnion)
	}
	if envelope.Data.Unions[1].UnionID != "500216" || envelope.Data.Unions[1].OwnerClubName != "" {
		t.Fatalf("unexpected second union: %+v", envelope.Data.Unions[1])
	}
	if envelope.Data.Clubs[0].ClubID != "535696" || envelope.Data.Clubs[0].ClubName != "独立俱乐部" || envelope.Data.Clubs[1].ClubID != "535697" {
		t.Fatalf("unexpected clubs: %+v", envelope.Data.Clubs)
	}
}
