package api

import (
	"context"
	"database/sql"
	"database/sql/driver"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"strings"
	"sync"
	"testing"
	"time"

	"xuanmanager/internal/config"
)

type clubCleanupTestMember struct {
	guuid, name, accountName string
	lastLoginUnix            int64
	gold, stone              int64
	make, join               string
	upper                    string
	isAgent                  bool
	gameRecords              int64
	roomID                   int64
}

type clubCleanupTestState struct {
	mu            sync.Mutex
	clubID        string
	clubName      string
	clubMode      string
	members       map[string]*clubCleanupTestMember
	gameCalls     []string
	deleteRetCode int
	deleteError   string
	auditWrites   int
}

type clubCleanupTestRows struct {
	columns []string
	rows    [][]driver.Value
	index   int
}

func (r *clubCleanupTestRows) Columns() []string { return r.columns }
func (r *clubCleanupTestRows) Close() error      { return nil }
func (r *clubCleanupTestRows) Next(dest []driver.Value) error {
	if r.index >= len(r.rows) {
		return io.EOF
	}
	copy(dest, r.rows[r.index])
	r.index++
	return nil
}

type clubCleanupTestDriver struct{ state *clubCleanupTestState }

func (d *clubCleanupTestDriver) Open(string) (driver.Conn, error) {
	return &clubCleanupTestConn{state: d.state}, nil
}

type clubCleanupTestConn struct{ state *clubCleanupTestState }

func (c *clubCleanupTestConn) Prepare(string) (driver.Stmt, error) {
	return nil, errors.New("unexpected prepare")
}
func (c *clubCleanupTestConn) Close() error              { return nil }
func (c *clubCleanupTestConn) Begin() (driver.Tx, error) { return nil, errors.New("unexpected begin") }

func (c *clubCleanupTestConn) QueryContext(_ context.Context, query string, args []driver.NamedValue) (driver.Rows, error) {
	st := c.state
	st.mu.Lock()
	defer st.mu.Unlock()
	if strings.Contains(query, "a.sm_wxID") {
		return &clubCleanupTestRows{columns: []string{"sm_guuid", "sm_name", "accountName", "lasttime", "make", "join", "make2", "join2", "manage"}, rows: [][]driver.Value{}}, nil
	}
	switch {
	case strings.Contains(query, "FROM kbedm.club_guuid_info") && strings.Contains(query, "AND club_status NOT IN"):
		return &clubCleanupTestRows{columns: []string{"club_guuid", "club_name", "club_status", "club_mode"},
			rows: [][]driver.Value{{st.clubID, st.clubName, "used", st.clubMode}}}, nil
	case strings.Contains(query, "FROM kbedm.club_guuid_info"):
		return &clubCleanupTestRows{columns: []string{"club_guuid", "club_name", "club_mode", "club_status", "union_id"},
			rows: [][]driver.Value{{st.clubID, st.clubName, st.clubMode, "used", ""}}}, nil
	case strings.Contains(query, "FROM kbedm.club_agent_info r"):
		rows := make([][]driver.Value, 0)
		for _, m := range st.members {
			if m.upper != "" || m.isAgent {
				var isAgent int64
				if m.isAgent {
					isAgent = 1
				}
				rows = append(rows, []driver.Value{m.guuid, m.upper, "", "", nil, isAgent})
			}
		}
		return &clubCleanupTestRows{columns: []string{"user_guuid", "upper_guuid", "note", "invite_code", "quota", "is_agent"}, rows: rows}, nil
	case strings.Contains(query, "FROM kbedm.usr_paipu_log"):
		rows := make([][]driver.Value, 0)
		for _, m := range st.members {
			if m.gameRecords > 0 {
				rows = append(rows, []driver.Value{m.guuid, m.gameRecords, "2026-12-10 12:00:00"})
			}
		}
		return &clubCleanupTestRows{columns: []string{"user_guuid", "cnt", "last"}, rows: rows}, nil
	case strings.Contains(query, "FROM kbedm.tbl_Account a") && strings.Contains(query, "kbe_accountinfos"):
		userFilter := ""
		if len(args) == 6 && args[5].Value != nil {
			userFilter, _ = args[5].Value.(string)
		}
		rows := make([][]driver.Value, 0)
		for _, m := range st.members {
			if userFilter != "" && m.guuid != userFilter {
				continue
			}
			if m.join == "" && m.make == "" {
				continue
			}
			gold := fmt.Sprintf(`{"%s": %d}`, st.clubID, m.gold)
			rows = append(rows, []driver.Value{m.guuid, m.name, m.make, m.join, "", "", "", gold, "{}", m.stone, m.accountName, m.lastLoginUnix})
		}
		return &clubCleanupTestRows{columns: []string{"sm_guuid", "sm_name", "sm_club_make", "sm_club_join", "sm_club_make2", "sm_club_join2", "sm_club_manage", "sm_club_gold", "sm_club_gold2", "sm_stone", "accountName", "lasttime"}, rows: rows}, nil
	case strings.Contains(query, "FROM kbedm.tbl_Account a") && strings.Contains(query, "sm_club_gold2"):
		playerID, _ := args[0].Value.(string)
		rows := make([][]driver.Value, 0)
		if m := st.members[playerID]; m != nil && (m.join != "" || m.make != "") {
			gold := fmt.Sprintf(`{"%s": %d}`, st.clubID, m.gold)
			rows = append(rows, []driver.Value{m.guuid, m.name, m.make, m.join, "", "", "", gold, "{}"})
		}
		return &clubCleanupTestRows{columns: []string{"sm_guuid", "sm_name", "sm_club_make", "sm_club_join", "sm_club_make2", "sm_club_join2", "sm_club_manage", "sm_club_gold", "sm_club_gold2"}, rows: rows}, nil
	case strings.Contains(query, "FROM kbedm.tbl_Account WHERE sm_guuid = ?"):
		playerID, _ := args[0].Value.(string)
		rows := make([][]driver.Value, 0)
		if m := st.members[playerID]; m != nil {
			rows = append(rows, []driver.Value{m.guuid, m.name, m.stone, m.roomID})
		}
		return &clubCleanupTestRows{columns: []string{"sm_guuid", "sm_name", "sm_stone", "sm_roomID"}, rows: rows}, nil
	default:
		return nil, fmt.Errorf("unexpected query: %s", query)
	}
}

func (c *clubCleanupTestConn) ExecContext(_ context.Context, query string, _ []driver.NamedValue) (driver.Result, error) {
	if !strings.Contains(query, "INSERT INTO mgr_audit_log") {
		return nil, fmt.Errorf("unexpected exec: %s", query)
	}
	c.state.mu.Lock()
	c.state.auditWrites++
	c.state.mu.Unlock()
	return driver.RowsAffected(1), nil
}

func openClubCleanupTestDB(t *testing.T, state *clubCleanupTestState) *sql.DB {
	t.Helper()
	name := fmt.Sprintf("club-cleanup-test-%d", time.Now().UnixNano())
	sql.Register(name, &clubCleanupTestDriver{state: state})
	db, err := sql.Open(name, "")
	if err != nil {
		t.Fatalf("open fake db: %v", err)
	}
	t.Cleanup(func() { _ = db.Close() })
	return db
}

func writeClubCleanupCommandJSON(w http.ResponseWriter, retCode int, retResult any) {
	_ = json.NewEncoder(w).Encode(map[string]any{"ret_code": retCode, "ret_result": retResult})
}

func newClubCleanupTestGame(t *testing.T, state *clubCleanupTestState) *httptest.Server {
	t.Helper()
	return httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/hall/command" {
			t.Errorf("unexpected game path: %s", r.URL.Path)
			w.WriteHeader(http.StatusNotFound)
			return
		}
		header := r.URL.Query().Get("header")
		var params map[string]any
		if err := json.Unmarshal([]byte(r.URL.Query().Get("param")), &params); err != nil {
			t.Errorf("decode game params: %v", err)
			w.WriteHeader(http.StatusBadRequest)
			return
		}
		state.mu.Lock()
		defer state.mu.Unlock()
		state.gameCalls = append(state.gameCalls, header)
		switch header {
		case "修改_俱乐部_成员_积分":
			userID, _ := params["user_id"].(string)
			m := state.members[userID]
			if m == nil {
				writeClubCleanupCommandJSON(w, 301, map[string]any{"error": "玩家不存在"})
				return
			}
			m.gold = int64(params["user_modify_gold"].(float64))
			writeClubCleanupCommandJSON(w, 1280, map[string]any{})
		case "异步_增加_玩家_钻石":
			guuid, _ := params["guuid"].(string)
			delta := int64(params["stone_number"].(float64))
			m := state.members[guuid]
			if m == nil {
				writeClubCleanupCommandJSON(w, 301, map[string]any{"error": "玩家不存在"})
				return
			}
			m.stone += delta
			writeClubCleanupCommandJSON(w, 512, map[string]any{"guuid": guuid, "add": delta, "stone": m.stone})
		case "删除_俱乐部_玩家":
			if state.deleteRetCode != 0 && state.deleteRetCode != 512 {
				writeClubCleanupCommandJSON(w, state.deleteRetCode, map[string]any{"error": state.deleteError})
				return
			}
			userID, _ := params["user_id"].(string)
			if m := state.members[userID]; m != nil {
				m.join = ""
				m.make = ""
			}
			writeClubCleanupCommandJSON(w, 512, map[string]any{})
		default:
			writeClubCleanupCommandJSON(w, 301, map[string]any{"error": "unknown command"})
		}
	}))
}

func newClubCleanupTestServer(t *testing.T, state *clubCleanupTestState, game *httptest.Server) *Server {
	t.Helper()
	return &Server{
		db:             openClubCleanupTestDB(t, state),
		cfg:            config.Config{GameAdminURL: game.URL},
		gameHTTPClient: game.Client(),
		logger:         slog.New(slog.NewTextHandler(io.Discard, nil)),
	}
}

func clubCleanupTestNow() int64 { return time.Now().Unix() }

func TestClubMemberCleanupListClassifiesAndCounts(t *testing.T) {
	now := clubCleanupTestNow()
	state := &clubCleanupTestState{clubID: "100001", clubName: "测试俱乐部", clubMode: "1", members: map[string]*clubCleanupTestMember{
		"1001": {guuid: "1001", name: "僵尸号", accountName: "zombie", lastLoginUnix: now - 5*86400, join: "100001"},
		"1002": {guuid: "1002", name: "老玩家", accountName: "player", lastLoginUnix: now - 4*86400, join: "100001", gameRecords: 12},
		"1003": {guuid: "1003", name: "活跃号", accountName: "active", lastLoginUnix: now - 86400, join: "100001"},
		"1004": {guuid: "1004", name: "群主", accountName: "owner", lastLoginUnix: now - 10*86400, make: "100001", join: "100001"},
		"1005": {guuid: "1005", name: "有分僵尸", accountName: "goldzombie", lastLoginUnix: now - 6*86400, join: "100001", gold: 88},
		"1006": {guuid: "1006", name: "有下级", accountName: "agent", lastLoginUnix: now - 6*86400, join: "100001", upper: "1005"},
	}}
	game := newClubCleanupTestGame(t, state)
	server := newClubCleanupTestServer(t, state, game)
	recorder := httptest.NewRecorder()
	request := httptest.NewRequest(http.MethodGet, "/api/game/clubs/100001/member-cleanup?days=3", nil)
	request.SetPathValue("clubId", "100001")
	server.handleGetClubMemberCleanup(recorder, request, principal{ID: 1, Username: "admin"})
	if recorder.Code != http.StatusOK {
		t.Fatalf("status=%d body=%s", recorder.Code, recorder.Body.String())
	}
	var envelope struct {
		OK   bool                      `json:"ok"`
		Data clubMemberCleanupResponse `json:"data"`
	}
	if err := json.Unmarshal(recorder.Body.Bytes(), &envelope); err != nil || !envelope.OK {
		t.Fatalf("decode: %v body=%s", err, recorder.Body.String())
	}
	resp := envelope.Data
	if resp.Summary.TotalMembers != 6 || resp.Summary.ActiveCount != 1 || resp.Summary.InactiveCount != 5 ||
		resp.Summary.Category1Count != 3 || resp.Summary.KickableCategory1Count != 2 || resp.Summary.Category2Count != 2 {
		t.Fatalf("unexpected summary: %+v", resp.Summary)
	}
	if len(resp.Category1) != 3 || len(resp.Category2) != 2 {
		t.Fatalf("unexpected categories: cat1=%+v cat2=%+v", resp.Category1, resp.Category2)
	}
	byID := map[string]clubMemberCleanupItem{}
	for _, item := range append(append([]clubMemberCleanupItem{}, resp.Category1...), resp.Category2...) {
		byID[item.PlayerID] = item
	}
	if byID["1001"].Category != 1 || !byID["1001"].Kickable {
		t.Fatalf("1001 should be kickable category1: %+v", byID["1001"])
	}
	if byID["1006"].Category != 1 || !byID["1006"].Kickable {
		t.Fatalf("1006 should be kickable category1: %+v", byID["1006"])
	}
	if byID["1004"].Category != 1 || byID["1004"].Kickable || byID["1004"].Role != "owner" || byID["1004"].KickBlockedReason == "" {
		t.Fatalf("owner must be listed but non-kickable: %+v", byID["1004"])
	}
	if byID["1002"].Category != 2 || !byID["1002"].HasGameRecord {
		t.Fatalf("1002 should be category2 with records: %+v", byID["1002"])
	}
	if byID["1005"].Category != 2 || byID["1005"].Kickable || !byID["1005"].HasSubordinates || byID["1005"].KickBlockedReason == "" {
		t.Fatalf("1005 should be non-kickable category2 (has subordinate): %+v", byID["1005"])
	}
}

func callClubCleanupKick(server *Server, body string) (*httptest.ResponseRecorder, clubMemberCleanupKickResponse) {
	recorder := httptest.NewRecorder()
	request := httptest.NewRequest(http.MethodPost, "/api/game/clubs/100001/member-cleanup/kick", strings.NewReader(body))
	request.SetPathValue("clubId", "100001")
	server.handleKickClubMemberCleanup(recorder, request, principal{ID: 1, Username: "admin"})
	var envelope struct {
		OK   bool                          `json:"ok"`
		Data clubMemberCleanupKickResponse `json:"data"`
	}
	_ = json.Unmarshal(recorder.Body.Bytes(), &envelope)
	return recorder, envelope.Data
}

func TestKickClubCleanupMemberClearsPointsAndStoneThenKicks(t *testing.T) {
	state := &clubCleanupTestState{clubID: "100001", clubName: "测试俱乐部", clubMode: "1", members: map[string]*clubCleanupTestMember{
		"1001": {guuid: "1001", name: "老玩家", accountName: "p1", lastLoginUnix: clubCleanupTestNow() - 5*86400, join: "100001", gold: 500, stone: 30, gameRecords: 3},
	}}
	game := newClubCleanupTestGame(t, state)
	server := newClubCleanupTestServer(t, state, game)
	recorder, data := callClubCleanupKick(server, `{"userIds":["1001"],"mode":"selected","confirm":true}`)
	if recorder.Code != http.StatusOK || data.Succeeded != 1 || data.Failed != 0 || len(data.Results) != 1 {
		t.Fatalf("status=%d body=%s", recorder.Code, recorder.Body.String())
	}
	result := data.Results[0]
	if !result.OK || result.PointsCleared != 500 || result.StoneCleared != 30 {
		t.Fatalf("unexpected result: %+v", result)
	}
	if !strings.Contains(result.Message, "清空积分 500") || !strings.Contains(result.Message, "清空钻石 30") {
		t.Fatalf("message should mention cleared assets: %s", result.Message)
	}
	state.mu.Lock()
	defer state.mu.Unlock()
	m := state.members["1001"]
	if m.join != "" || m.make != "" || m.gold != 0 || m.stone != 0 {
		t.Fatalf("member should be cleared and kicked: %+v", m)
	}
	want := []string{"修改_俱乐部_成员_积分", "异步_增加_玩家_钻石", "删除_俱乐部_玩家"}
	if strings.Join(state.gameCalls, ",") != strings.Join(want, ",") {
		t.Fatalf("unexpected game call order: %v", state.gameCalls)
	}
	if state.auditWrites == 0 {
		t.Fatal("expected audit write")
	}
}

func TestKickClubCleanupMemberRollsBackWhenKickRejected(t *testing.T) {
	state := &clubCleanupTestState{clubID: "100001", clubName: "测试俱乐部", clubMode: "1",
		deleteRetCode: 301, deleteError: "该成员还有下级代理，不能退出",
		members: map[string]*clubCleanupTestMember{
			"1001": {guuid: "1001", name: "老玩家", accountName: "p1", lastLoginUnix: clubCleanupTestNow() - 5*86400, join: "100001", gold: 500, stone: 30},
		}}
	game := newClubCleanupTestGame(t, state)
	server := newClubCleanupTestServer(t, state, game)
	recorder, data := callClubCleanupKick(server, `{"userIds":["1001"],"mode":"selected","confirm":true}`)
	if recorder.Code != http.StatusOK || data.Succeeded != 0 || data.Failed != 1 || len(data.Results) != 1 {
		t.Fatalf("status=%d body=%s", recorder.Code, recorder.Body.String())
	}
	result := data.Results[0]
	if result.OK || !strings.Contains(result.Message, "踢出失败") || !strings.Contains(result.Message, "已恢复") {
		t.Fatalf("unexpected result: %+v", result)
	}
	state.mu.Lock()
	defer state.mu.Unlock()
	m := state.members["1001"]
	if m.join != "100001" || m.gold != 500 || m.stone != 30 {
		t.Fatalf("member should be restored: %+v", m)
	}
}

func TestKickClubCleanupOwnerAndSubordinateBlocked(t *testing.T) {
	state := &clubCleanupTestState{clubID: "100001", clubName: "测试俱乐部", clubMode: "1", members: map[string]*clubCleanupTestMember{
		"1004": {guuid: "1004", name: "群主", accountName: "owner", lastLoginUnix: clubCleanupTestNow() - 10*86400, make: "100001", join: "100001"},
		"1006": {guuid: "1006", name: "有下级", accountName: "agent", lastLoginUnix: clubCleanupTestNow() - 6*86400, join: "100001", upper: "1001"},
		"1007": {guuid: "1007", name: "下级", accountName: "sub", lastLoginUnix: clubCleanupTestNow() - 1*86400, join: "100001", upper: "1006"},
	}}
	game := newClubCleanupTestGame(t, state)
	server := newClubCleanupTestServer(t, state, game)
	_, data := callClubCleanupKick(server, `{"userIds":["1004","1006"],"mode":"selected","confirm":true}`)
	if data.Succeeded != 0 || data.Failed != 2 {
		t.Fatalf("unexpected kick result: %+v", data)
	}
	state.mu.Lock()
	defer state.mu.Unlock()
	if len(state.gameCalls) != 0 {
		t.Fatalf("blocked kick must not call game: %v", state.gameCalls)
	}
}

func TestKickClubCleanupRequiresConfirm(t *testing.T) {
	state := &clubCleanupTestState{clubID: "100001", clubName: "测试俱乐部", clubMode: "1", members: map[string]*clubCleanupTestMember{}}
	game := newClubCleanupTestGame(t, state)
	server := newClubCleanupTestServer(t, state, game)
	recorder, _ := callClubCleanupKick(server, `{"userIds":["1001"],"confirm":false}`)
	if recorder.Code != http.StatusBadRequest || !strings.Contains(recorder.Body.String(), "CONFIRM_REQUIRED") {
		t.Fatalf("status=%d body=%s", recorder.Code, recorder.Body.String())
	}
}

func TestClubCleanupClassificationEdgeCases(t *testing.T) {
	now := time.Now().Truncate(time.Second)
	item := clubMemberCleanupItem{PlayerID: "1", Role: "member", ClubGold: 0}
	applyClubCleanupClassification(&item, now, 3)
	if item.Category != 1 || !item.NeverLoggedIn || item.InactiveDays != nil || !item.Kickable {
		t.Fatalf("never logged in without records/points must be category 1: %+v", item)
	}
	item2 := clubMemberCleanupItem{PlayerID: "2", Role: "member", ClubGold: 1, lastLoginUnix: now.Add(-4 * 24 * time.Hour).Unix()}
	applyClubCleanupClassification(&item2, now, 3)
	if item2.Category != 2 {
		t.Fatalf("inactive with points must be category 2: %+v", item2)
	}
	item3 := clubMemberCleanupItem{PlayerID: "3", Role: "member", ClubGold: 0, lastLoginUnix: now.Add(-3 * 24 * time.Hour).Unix()}
	applyClubCleanupClassification(&item3, now, 3)
	if item3.Category != 0 {
		t.Fatalf("exactly 3 days is not yet over 3 days: %+v", item3)
	}
}

func TestSearchClubCleanupMembersFindsActiveMember(t *testing.T) {
	state := &clubCleanupTestState{clubID: "100001", clubName: "测试俱乐部", clubMode: "1", members: map[string]*clubCleanupTestMember{
		"1003": {guuid: "1003", name: "活跃号", accountName: "active", lastLoginUnix: clubCleanupTestNow(), join: "100001", gold: 20, stone: 5},
	}}
	game := newClubCleanupTestGame(t, state)
	server := newClubCleanupTestServer(t, state, game)
	recorder := httptest.NewRecorder()
	request := httptest.NewRequest(http.MethodGet, "/api/game/clubs/100001/member-cleanup/search?keyword=active", nil)
	request.SetPathValue("clubId", "100001")
	server.handleSearchClubMemberCleanup(recorder, request, principal{ID: 1, Username: "admin"})
	if recorder.Code != http.StatusOK {
		t.Fatalf("status=%d body=%s", recorder.Code, recorder.Body.String())
	}
	var envelope struct {
		OK   bool                            `json:"ok"`
		Data clubMemberCleanupSearchResponse `json:"data"`
	}
	if err := json.Unmarshal(recorder.Body.Bytes(), &envelope); err != nil || !envelope.OK {
		t.Fatalf("decode: %v body=%s", err, recorder.Body.String())
	}
	if len(envelope.Data.Members) != 1 || envelope.Data.Members[0].PlayerID != "1003" {
		t.Fatalf("unexpected search members: %+v", envelope.Data.Members)
	}
	if len(envelope.Data.Others) != 0 {
		t.Fatalf("unexpected others: %+v", envelope.Data.Others)
	}
}

func TestKickClubCleanupCategory1ModeOnlyKicksKickableFirstCategory(t *testing.T) {
	state := &clubCleanupTestState{clubID: "100001", clubName: "测试俱乐部", clubMode: "1", members: map[string]*clubCleanupTestMember{
		"1001": {guuid: "1001", name: "僵尸号", accountName: "z1", lastLoginUnix: clubCleanupTestNow() - 5*86400, join: "100001"},
		"1002": {guuid: "1002", name: "老玩家", accountName: "p1", lastLoginUnix: clubCleanupTestNow() - 4*86400, join: "100001", gameRecords: 3},
		"1003": {guuid: "1003", name: "活跃号", accountName: "a1", lastLoginUnix: clubCleanupTestNow() - 3600, join: "100001"},
	}}
	game := newClubCleanupTestGame(t, state)
	server := newClubCleanupTestServer(t, state, game)
	recorder, data := callClubCleanupKick(server, `{"mode":"category1","days":3,"confirm":true}`)
	if recorder.Code != http.StatusOK || data.Requested != 1 || data.Succeeded != 1 || len(data.Results) != 1 || data.Results[0].UserID != "1001" {
		t.Fatalf("status=%d body=%s", recorder.Code, recorder.Body.String())
	}
	state.mu.Lock()
	defer state.mu.Unlock()
	if state.members["1001"].join != "" || state.members["1002"].join != "100001" || state.members["1003"].join != "100001" {
		t.Fatal("category1 mode must only kick kickable first-category members")
	}
}
