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

type clubGoldTestState struct {
	mu                sync.Mutex
	clubID            string
	clubName          string
	clubMode          string
	unionID           string
	quota             int64
	accountID         string
	accountName       string
	clubMake          string
	clubJoin          string
	clubMake2         string
	clubJoin2         string
	clubManage        string
	gold              map[string]int64
	gold2             map[string]int64
	mainRetCode       int
	mainErrorMessage  string
	quotaRetCode      int
	quotaError        string
	mainCalls         int
	quotaCalls        int
	lastMainParams    map[string]any
	lastQuotaParams   map[string]any
	auditWrites       int
	clubQuotaDisabled bool
}

func (st *clubGoldTestState) ensureDefaults() {
	if st.mainRetCode == 0 {
		st.mainRetCode = 512
	}
	if st.quotaRetCode == 0 {
		st.quotaRetCode = 512
	}
	if st.gold == nil {
		st.gold = map[string]int64{}
	}
	if st.gold2 == nil {
		st.gold2 = map[string]int64{}
	}
}

func (st *clubGoldTestState) addGoldLocked(delta int64) {
	target := st.gold
	if isSecondaryClubMode(st.clubMode) {
		target = st.gold2
	}
	target[st.clubID] += delta
}

func (st *clubGoldTestState) accountRow() []driver.Value {
	st.mu.Lock()
	defer st.mu.Unlock()
	if st.accountName == "" {
		return nil
	}
	encode := func(values map[string]int64) any {
		if len(values) == 0 {
			return ""
		}
		body, _ := json.Marshal(values)
		return string(body)
	}
	return []driver.Value{st.accountID, st.accountName, st.clubMake, st.clubJoin, st.clubMake2, st.clubJoin2, st.clubManage, encode(st.gold), encode(st.gold2)}
}

type clubGoldTestDriver struct{ state *clubGoldTestState }

func (d *clubGoldTestDriver) Open(string) (driver.Conn, error) {
	return &clubGoldTestConn{state: d.state}, nil
}

type clubGoldTestConn struct{ state *clubGoldTestState }

func (c *clubGoldTestConn) Prepare(string) (driver.Stmt, error) {
	return nil, errors.New("unexpected prepare")
}
func (c *clubGoldTestConn) Close() error              { return nil }
func (c *clubGoldTestConn) Begin() (driver.Tx, error) { return nil, errors.New("unexpected begin") }

func (c *clubGoldTestConn) QueryContext(_ context.Context, query string, _ []driver.NamedValue) (driver.Rows, error) {
	st := c.state
	switch {
	case strings.Contains(query, "FROM kbedm.usr_hash_info"):
		st.mu.Lock()
		defer st.mu.Unlock()
		rows := [][]driver.Value{}
		if st.clubQuotaDisabled {
			rows = append(rows, []driver.Value{int64(1), "0"})
		}
		return &clubGoldTestRows{columns: []string{"id", "hash_content"}, rows: rows}, nil
	case strings.Contains(query, "FROM kbedm.club_guuid_info") && strings.Contains(query, "club_mode"):
		st.mu.Lock()
		defer st.mu.Unlock()
		return &clubGoldTestRows{columns: []string{"club_guuid", "club_name", "club_status", "club_mode"}, rows: [][]driver.Value{{st.clubID, st.clubName, "used", st.clubMode}}}, nil
	case strings.Contains(query, "FROM kbedm.club_guuid_info") && strings.Contains(query, "union_quota"):
		st.mu.Lock()
		defer st.mu.Unlock()
		return &clubGoldTestRows{columns: []string{"union_id", "union_quota"}, rows: [][]driver.Value{{st.unionID, st.quota}}}, nil
	case strings.Contains(query, "FROM kbedm.tbl_Account a") && strings.Contains(query, "sm_club_gold2"):
		row := st.accountRow()
		rows := [][]driver.Value{}
		if row != nil {
			rows = append(rows, row)
		}
		return &clubGoldTestRows{columns: []string{"sm_guuid", "sm_name", "sm_club_make", "sm_club_join", "sm_club_make2", "sm_club_join2", "sm_club_manage", "sm_club_gold", "sm_club_gold2"}, rows: rows}, nil
	default:
		return nil, fmt.Errorf("unexpected query: %s", query)
	}
}

func (c *clubGoldTestConn) ExecContext(_ context.Context, query string, _ []driver.NamedValue) (driver.Result, error) {
	if !strings.Contains(query, "INSERT INTO mgr_audit_log") {
		return nil, fmt.Errorf("unexpected exec: %s", query)
	}
	c.state.mu.Lock()
	c.state.auditWrites++
	c.state.mu.Unlock()
	return driver.RowsAffected(1), nil
}

type clubGoldTestRows struct {
	columns []string
	rows    [][]driver.Value
	index   int
}

func (r *clubGoldTestRows) Columns() []string { return r.columns }
func (r *clubGoldTestRows) Close() error      { return nil }
func (r *clubGoldTestRows) Next(dest []driver.Value) error {
	if r.index >= len(r.rows) {
		return io.EOF
	}
	copy(dest, r.rows[r.index])
	r.index++
	return nil
}

func openClubGoldTestDB(t *testing.T, state *clubGoldTestState) *sql.DB {
	t.Helper()
	state.ensureDefaults()
	name := fmt.Sprintf("club-gold-test-%d", time.Now().UnixNano())
	sql.Register(name, &clubGoldTestDriver{state: state})
	db, err := sql.Open(name, "")
	if err != nil {
		t.Fatalf("open fake db: %v", err)
	}
	t.Cleanup(func() { _ = db.Close() })
	return db
}

func newClubGoldTestGame(t *testing.T, state *clubGoldTestState) *httptest.Server {
	t.Helper()
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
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
		retCode := 0
		message := ""
		switch header {
		case "添加_俱乐部_成员_积分":
			state.mainCalls++
			state.lastMainParams = params
			retCode = state.mainRetCode
			if retCode == 512 || retCode == 1280 {
				state.addGoldLocked(int64(params["user_add_gold"].(float64)))
			} else {
				message = state.mainErrorMessage
			}
		case clubQuotaCreditCommand:
			state.quotaCalls++
			state.lastQuotaParams = params
			retCode = state.quotaRetCode
			if retCode == 512 || retCode == 1280 {
				state.quota += int64(params["quota_fen"].(float64))
			} else {
				message = state.quotaError
			}
		default:
			t.Errorf("unexpected game command: %s", header)
			retCode = 769
		}
		state.mu.Unlock()
		body, _ := json.Marshal(map[string]any{"ret_code": retCode, "ret_result": map[string]any{"error": message}})
		w.Header().Set("Content-Type", "application/json")
		_, _ = w.Write(body)
	}))
	t.Cleanup(server.Close)
	return server
}

func newClubGoldHandlerServer(t *testing.T, state *clubGoldTestState, game *httptest.Server) *Server {
	t.Helper()
	return &Server{
		db: openClubGoldTestDB(t, state), cfg: config.Config{GameAdminURL: game.URL},
		gameHTTPClient: game.Client(), logger: slog.New(slog.NewTextHandler(io.Discard, nil)),
	}
}

func callClubGoldAdjustment(server *Server, playerID, body string) (*httptest.ResponseRecorder, clubRoomErrorEnvelope, *playerClubGoldAdjustmentResult) {
	recorder := httptest.NewRecorder()
	request := httptest.NewRequest(http.MethodPost, "/api/game/players/"+playerID+"/club-gold-adjustments", strings.NewReader(body))
	request.SetPathValue("playerId", playerID)
	server.handleAdjustPlayerClubGold(recorder, request, principal{ID: 7, Username: "admin"})
	var errorEnvelope clubRoomErrorEnvelope
	var success struct {
		OK   bool                            `json:"ok"`
		Data *playerClubGoldAdjustmentResult `json:"data"`
	}
	if recorder.Code == http.StatusOK {
		if err := json.Unmarshal(recorder.Body.Bytes(), &success); err != nil {
			return recorder, errorEnvelope, nil
		}
		if success.OK {
			return recorder, errorEnvelope, success.Data
		}
	}
	_ = json.Unmarshal(recorder.Body.Bytes(), &errorEnvelope)
	return recorder, errorEnvelope, nil
}

func int64Text(value *int64) string {
	if value == nil {
		return "<nil>"
	}
	return fmt.Sprintf("%d", *value)
}

func TestAdjustPlayerClubGoldUpUsesCustomerServiceFlowAndSyncsQuota(t *testing.T) {
	state := &clubGoldTestState{
		clubID: "100001", clubName: "测试俱乐部", clubMode: "1", unionID: "900001", quota: 500000,
		accountID: "200001", accountName: "玩家甲", clubJoin: "100001", gold: map[string]int64{"100001": 500},
	}
	game := newClubGoldTestGame(t, state)
	server := newClubGoldHandlerServer(t, state, game)
	recorder, _, data := callClubGoldAdjustment(server, "200001", `{"clubId":"100001","action":"up","amount":100,"syncUnionQuota":true}`)
	if recorder.Code != http.StatusOK || data == nil {
		t.Fatalf("status=%d body=%s", recorder.Code, recorder.Body.String())
	}
	if int64Text(data.BalanceBefore) != "500" || int64Text(data.Balance) != "600" || !data.BalanceVerified || data.RetCode != 512 || data.QuotaSyncError != "" {
		t.Fatalf("unexpected result: %+v", data)
	}
	if data.PlayerID != "200001" || data.PlayerName != "玩家甲" || data.ClubID != "100001" || data.ClubName != "测试俱乐部" || data.Action != "up" || data.Amount != 100 || data.Delta != 100 || !data.SyncUnionQuota {
		t.Fatalf("unexpected result metadata: %+v", data)
	}
	state.mu.Lock()
	defer state.mu.Unlock()
	if state.mainCalls != 1 || state.quotaCalls != 1 || state.auditWrites != 1 {
		t.Fatalf("calls main=%d quota=%d audit=%d", state.mainCalls, state.quotaCalls, state.auditWrites)
	}
	if state.lastMainParams["club_id"] != "100001" || state.lastMainParams["user_id"] != "200001" || state.lastMainParams["user_add_gold"] != float64(100) {
		t.Fatalf("unexpected main params: %#v", state.lastMainParams)
	}
	if ctx, _ := state.lastMainParams["context"].(string); !strings.HasPrefix(ctx, "xuan-admin-club-gold-") {
		t.Fatalf("unexpected main context: %#v", state.lastMainParams["context"])
	}
	if state.lastQuotaParams["club_id"] != "100001" || state.lastQuotaParams["quota_fen"] != float64(10000) {
		t.Fatalf("unexpected quota params: %#v", state.lastQuotaParams)
	}
	if _, exists := state.lastQuotaParams["union_id"]; exists {
		t.Fatalf("quota command must not send union_id: %#v", state.lastQuotaParams)
	}
	if state.gold["100001"] != 600 || state.quota != 510000 {
		t.Fatalf("state gold=%d quota=%d", state.gold["100001"], state.quota)
	}
}

func TestAdjustPlayerClubGoldDownUsesSecondaryModeAndHandlesAsyncResult(t *testing.T) {
	state := &clubGoldTestState{
		clubID: "100002", clubName: "茶楼俱乐部", clubMode: "2", unionID: "900002", quota: 300000,
		accountID: "200002", accountName: "玩家乙", clubJoin2: "100002",
		gold: map[string]int64{"100002": 999}, gold2: map[string]int64{"100002": 800}, mainRetCode: 1280,
	}
	game := newClubGoldTestGame(t, state)
	server := newClubGoldHandlerServer(t, state, game)
	recorder, _, data := callClubGoldAdjustment(server, "200002", `{"clubId":"100002","action":"down","amount":50,"syncUnionQuota":false}`)
	if recorder.Code != http.StatusOK || data == nil {
		t.Fatalf("status=%d body=%s", recorder.Code, recorder.Body.String())
	}
	if int64Text(data.BalanceBefore) != "800" || int64Text(data.Balance) != "750" || !data.BalanceVerified || data.RetCode != 1280 || data.Delta != -50 {
		t.Fatalf("unexpected result: %+v", data)
	}
	state.mu.Lock()
	defer state.mu.Unlock()
	if state.mainCalls != 1 || state.quotaCalls != 0 || state.gold["100002"] != 999 || state.gold2["100002"] != 750 {
		t.Fatalf("calls/state main=%d quota=%d gold=%v gold2=%v", state.mainCalls, state.quotaCalls, state.gold, state.gold2)
	}
}

func TestAdjustPlayerClubGoldRejectsOverdraftBeforeCallingGame(t *testing.T) {
	state := &clubGoldTestState{
		clubID: "100001", clubName: "测试俱乐部", clubMode: "1", accountID: "200001", accountName: "玩家甲", clubJoin: "100001", gold: map[string]int64{"100001": 50},
	}
	game := newClubGoldTestGame(t, state)
	server := newClubGoldHandlerServer(t, state, game)
	recorder, errorEnvelope, data := callClubGoldAdjustment(server, "200001", `{"clubId":"100001","action":"down","amount":100,"syncUnionQuota":false}`)
	if recorder.Code != http.StatusBadRequest || data != nil || errorEnvelope.Error.Code != "INSUFFICIENT_CLUB_GOLD" {
		t.Fatalf("status=%d body=%s", recorder.Code, recorder.Body.String())
	}
	state.mu.Lock()
	defer state.mu.Unlock()
	if state.mainCalls != 0 || state.quotaCalls != 0 || state.gold["100001"] != 50 {
		t.Fatalf("overdraft must not call game: main=%d quota=%d gold=%v", state.mainCalls, state.quotaCalls, state.gold)
	}
}

func TestAdjustPlayerClubGoldMapsGameRejectionAndQuotaWarning(t *testing.T) {
	t.Run("rejected", func(t *testing.T) {
		state := &clubGoldTestState{
			clubID: "100001", clubName: "测试俱乐部", clubMode: "1", accountID: "200001", accountName: "玩家甲", clubJoin: "100001", gold: map[string]int64{"100001": 500},
			mainRetCode: 769, mainErrorMessage: "玩家分数不能修改成负！",
		}
		game := newClubGoldTestGame(t, state)
		server := newClubGoldHandlerServer(t, state, game)
		recorder, errorEnvelope, data := callClubGoldAdjustment(server, "200001", `{"clubId":"100001","action":"down","amount":100,"syncUnionQuota":true}`)
		if recorder.Code != http.StatusBadRequest || data != nil || errorEnvelope.Error.Code != "CLUB_GOLD_REJECTED" || !strings.Contains(errorEnvelope.Error.Message, "玩家分数不能修改成负") {
			t.Fatalf("status=%d body=%s", recorder.Code, recorder.Body.String())
		}
		state.mu.Lock()
		defer state.mu.Unlock()
		if state.mainCalls != 1 || state.quotaCalls != 0 || state.auditWrites != 1 || state.gold["100001"] != 500 {
			t.Fatalf("unexpected rejected state: %+v", state)
		}
	})
	t.Run("quota sync warning", func(t *testing.T) {
		state := &clubGoldTestState{
			clubID: "100001", clubName: "测试俱乐部", clubMode: "1", unionID: "900001", quota: 500000,
			accountID: "200001", accountName: "玩家甲", clubJoin: "100001", gold: map[string]int64{"100001": 500},
			quotaRetCode: 769, quotaError: "联盟池额度不足",
		}
		game := newClubGoldTestGame(t, state)
		server := newClubGoldHandlerServer(t, state, game)
		recorder, _, data := callClubGoldAdjustment(server, "200001", `{"clubId":"100001","action":"up","amount":100,"syncUnionQuota":true}`)
		if recorder.Code != http.StatusOK || data == nil || !data.BalanceVerified || data.RetCode != 512 || !strings.Contains(data.QuotaSyncError, "联盟池额度不足") {
			t.Fatalf("status=%d body=%s", recorder.Code, recorder.Body.String())
		}
		if int64Text(data.Balance) != "600" || state.gold["100001"] != 600 || state.quota != 500000 {
			t.Fatalf("gold must still succeed when quota sync fails: result=%+v gold=%v quota=%d", data, state.gold, state.quota)
		}
		state.mu.Lock()
		defer state.mu.Unlock()
		if state.quotaCalls != 1 || state.auditWrites != 1 {
			t.Fatalf("unexpected warning state: quota=%d audit=%d", state.quotaCalls, state.auditWrites)
		}
	})
}

func TestAdjustPlayerClubGoldSkipsQuotaSyncWhenClubQuotaDisabled(t *testing.T) {
	state := &clubGoldTestState{
		clubID: "100001", clubName: "测试俱乐部", clubMode: "1", unionID: "900001", quota: 500000,
		accountID: "200001", accountName: "玩家甲", clubJoin: "100001", gold: map[string]int64{"100001": 500},
		clubQuotaDisabled: true,
	}
	game := newClubGoldTestGame(t, state)
	server := newClubGoldHandlerServer(t, state, game)
	recorder, _, data := callClubGoldAdjustment(server, "200001", `{"clubId":"100001","action":"up","amount":100,"syncUnionQuota":true}`)
	if recorder.Code != http.StatusOK || data == nil || !data.BalanceVerified || data.RetCode != 512 || data.SyncUnionQuota || data.QuotaSyncError != "" {
		t.Fatalf("status=%d body=%s", recorder.Code, recorder.Body.String())
	}
	if int64Text(data.Balance) != "600" || state.gold["100001"] != 600 || state.quota != 500000 {
		t.Fatalf("points adjustment should succeed without touching quota: result=%+v gold=%v quota=%d", data, state.gold, state.quota)
	}
	state.mu.Lock()
	defer state.mu.Unlock()
	if state.mainCalls != 1 || state.quotaCalls != 0 || state.auditWrites != 1 {
		t.Fatalf("unexpected global-disabled state: main=%d quota=%d audit=%d", state.mainCalls, state.quotaCalls, state.auditWrites)
	}
}

func TestAdjustPlayerClubGoldRequiresActiveMembership(t *testing.T) {
	state := &clubGoldTestState{clubID: "100001", clubName: "测试俱乐部", clubMode: "1", accountID: "200001"}
	game := newClubGoldTestGame(t, state)
	server := newClubGoldHandlerServer(t, state, game)
	recorder, errorEnvelope, data := callClubGoldAdjustment(server, "200001", `{"clubId":"100001","action":"up","amount":100,"syncUnionQuota":false}`)
	if recorder.Code != http.StatusNotFound || data != nil || errorEnvelope.Error.Code != "CLUB_MEMBER_NOT_FOUND" {
		t.Fatalf("status=%d body=%s", recorder.Code, recorder.Body.String())
	}
	state.mu.Lock()
	defer state.mu.Unlock()
	if state.mainCalls != 0 || state.quotaCalls != 0 || state.auditWrites != 0 {
		t.Fatalf("non-member must not call game: main=%d quota=%d audit=%d", state.mainCalls, state.quotaCalls, state.auditWrites)
	}
}
