package api

import (
	"context"
	"database/sql"
	"database/sql/driver"
	"encoding/json"
	"errors"
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"sort"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
)

func TestGlobalSettingRegistryHasClubQuotaSwitch(t *testing.T) {
	definition, ok := findGlobalSettingDefinition(globalSettingIDClubQuotaEnabled)
	if !ok {
		t.Fatal("club quota switch missing from registry")
	}
	if definition.HashKey != "是否启用俱乐部额度" || definition.Type != "bool" || !definition.DefaultBool {
		t.Fatalf("unexpected definition: %+v", definition)
	}
	if _, ok := findGlobalSettingDefinition("unknown"); ok {
		t.Fatal("unknown setting id should not resolve")
	}
}

func TestParseGlobalBoolSetting(t *testing.T) {
	truthy := []string{"1", " 1 ", "true", "TRUE", "on", "yes", "开", "开启"}
	for _, raw := range truthy {
		got, err := parseGlobalBoolSetting(raw)
		if err != nil || !got {
			t.Fatalf("parseGlobalBoolSetting(%q) = %v, %v; want true", raw, got, err)
		}
	}
	for _, raw := range []string{"0", "false", "False", "off", "no", "关", "关闭"} {
		got, err := parseGlobalBoolSetting(raw)
		if err != nil || got {
			t.Fatalf("parseGlobalBoolSetting(%q) = %v, %v; want false", raw, got, err)
		}
	}
	for _, raw := range []string{"", "abc", "2"} {
		if _, err := parseGlobalBoolSetting(raw); err == nil {
			t.Fatalf("parseGlobalBoolSetting(%q) should fail", raw)
		}
	}
}

func TestValidateUpdateGlobalSettingRequest(t *testing.T) {
	def, _ := findGlobalSettingDefinition(globalSettingIDClubQuotaEnabled)
	target, expected := false, true
	gotTarget, gotExpected, err := validateUpdateGlobalSettingRequest(def, updateGlobalSettingRequest{Value: target, ExpectedValue: expected, Confirm: true})
	if err != nil || gotTarget != false || gotExpected != true {
		t.Fatalf("unexpected validation result: %v %v %v", gotTarget, gotExpected, err)
	}
	if _, _, err := validateUpdateGlobalSettingRequest(def, updateGlobalSettingRequest{ExpectedValue: expected, Confirm: true}); err == nil {
		t.Fatal("missing value should be rejected")
	}
	if _, _, err := validateUpdateGlobalSettingRequest(def, updateGlobalSettingRequest{Value: target, Confirm: true}); err == nil {
		t.Fatal("missing expectedValue should be rejected")
	}
	if _, _, err := validateUpdateGlobalSettingRequest(def, updateGlobalSettingRequest{Value: target, ExpectedValue: expected}); err == nil {
		t.Fatal("missing confirm should be rejected")
	}
}

func TestValidateOptimizePasswordSetting(t *testing.T) {
	def, ok := findGlobalSettingDefinition(globalSettingIDOptimizeEntryPassword)
	if !ok || def.Type != "string" || def.HashKey != "进入优化界面密码" || !def.Secret {
		t.Fatalf("unexpected optimize password definition: %+v", def)
	}
	target, expected, err := validateUpdateGlobalSettingRequest(def, updateGlobalSettingRequest{Value: " abcd1234 ", ExpectedValue: "", Confirm: true})
	if err != nil || target != "abcd1234" || expected != "" {
		t.Fatalf("unexpected validation: %v %v %v", target, expected, err)
	}
	for _, value := range []any{"", "   ", 123, strings.Repeat("x", 33), "ab\ncd"} {
		if _, _, err := validateUpdateGlobalSettingRequest(def, updateGlobalSettingRequest{Value: value, ExpectedValue: "", Confirm: true}); err == nil {
			t.Fatalf("value %#v should be rejected", value)
		}
	}
}

// ---- 小型假 SQL 驱动：仅在内存模拟 usr_hash_info 与审计写入，验证 GET/PUT 完整流程。 ----
type gsFakeRow struct {
	id           int64
	key, content string
}
type gsFakeState struct {
	mu       sync.Mutex
	rows     []gsFakeRow
	nextID   int64
	audits   []string
	failHash bool
}
type gsFakeDriver struct{ state *gsFakeState }

func (d *gsFakeDriver) Open(string) (driver.Conn, error) { return &gsFakeConn{state: d.state}, nil }

type gsFakeConn struct{ state *gsFakeState }

func (c *gsFakeConn) Prepare(string) (driver.Stmt, error) {
	return nil, errors.New("prepare unsupported")
}
func (c *gsFakeConn) Close() error              { return nil }
func (c *gsFakeConn) Begin() (driver.Tx, error) { return nil, errors.New("tx unsupported") }

type gsFakeResult struct{ id int64 }

func (r gsFakeResult) LastInsertId() (int64, error) { return r.id, nil }
func (r gsFakeResult) RowsAffected() (int64, error) { return 1, nil }
func (c *gsFakeConn) ExecContext(_ context.Context, query string, args []driver.NamedValue) (driver.Result, error) {
	st := c.state
	st.mu.Lock()
	defer st.mu.Unlock()
	switch {
	case strings.Contains(query, "INSERT INTO mgr_audit_log"):
		st.audits = append(st.audits, ""+args[2].Value.(string)+"|"+args[4].Value.(string))
		return gsFakeResult{}, nil
	case strings.Contains(query, "INSERT INTO kbedm.usr_hash_info (hash_key, hash_content)"):
		if st.failHash {
			return nil, errors.New("injected hash write failure")
		}
		st.nextID++
		st.rows = append(st.rows, gsFakeRow{id: st.nextID, key: args[0].Value.(string), content: args[1].Value.(string)})
		return gsFakeResult{id: st.nextID}, nil
	case strings.HasPrefix(query, "UPDATE kbedm.usr_hash_info SET hash_content = ? WHERE hash_key = ?"):
		if st.failHash {
			return nil, errors.New("injected hash write failure")
		}
		content, key := args[0].Value.(string), args[1].Value.(string)
		for i := range st.rows {
			if st.rows[i].key == key {
				st.rows[i].content = content
			}
		}
		return gsFakeResult{}, nil
	case strings.HasPrefix(query, "UPDATE kbedm.usr_hash_info SET hash_content = ? WHERE id = ? AND hash_key = ?"):
		content, key, id := args[0].Value.(string), args[2].Value.(string), args[1].Value.(int64)
		for i := range st.rows {
			if st.rows[i].id == id && st.rows[i].key == key {
				st.rows[i].content = content
			}
		}
		return gsFakeResult{}, nil
	case strings.HasPrefix(query, "DELETE FROM kbedm.usr_hash_info WHERE id = ? AND hash_key = ?"):
		id, key := args[0].Value.(int64), args[1].Value.(string)
		kept := st.rows[:0]
		for _, row := range st.rows {
			if row.id != id || row.key != key {
				kept = append(kept, row)
			}
		}
		st.rows = kept
		return gsFakeResult{}, nil
	}
	return nil, errors.New("unexpected exec: " + query)
}
func (c *gsFakeConn) QueryContext(_ context.Context, query string, args []driver.NamedValue) (driver.Rows, error) {
	st := c.state
	st.mu.Lock()
	defer st.mu.Unlock()
	if !strings.Contains(query, "FROM kbedm.usr_hash_info") || !strings.Contains(query, "hash_key = ?") {
		return nil, errors.New("unexpected query: " + query)
	}
	key := args[0].Value.(string)
	var rows []gsFakeRow
	for _, row := range st.rows {
		if row.key == key {
			rows = append(rows, row)
		}
	}
	sort.Slice(rows, func(i, j int) bool { return rows[i].id < rows[j].id })
	values := make([][]driver.Value, 0, len(rows))
	for _, row := range rows {
		values = append(values, []driver.Value{row.id, row.content})
	}
	return &gsFakeRows{rows: values}, nil
}

type gsFakeRows struct {
	rows [][]driver.Value
	i    int
}

func (r *gsFakeRows) Columns() []string { return []string{"id", "content"} }
func (r *gsFakeRows) Close() error      { return nil }
func (r *gsFakeRows) Next(dest []driver.Value) error {
	if r.i >= len(r.rows) {
		return io.EOF
	}
	copy(dest, r.rows[r.i])
	r.i++
	return nil
}

var gsDriverSerial int64

func newGlobalSettingsTestServer(t *testing.T, state *gsFakeState) *Server {
	t.Helper()
	name := "gs-fake-" + strings.ReplaceAll(t.Name(), "/", "-") + "-" + strconvI(atomic.AddInt64(&gsDriverSerial, 1))
	sql.Register(name, &gsFakeDriver{state: state})
	db, err := sql.Open(name, "")
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { db.Close() })
	return &Server{db: db, logger: slog.New(slog.NewTextHandler(io.Discard, nil))}
}
func strconvI(v int64) string { b, _ := json.Marshal(v); return string(b) }
func putGlobalSetting(t *testing.T, s *Server, id, body string) *httptest.ResponseRecorder {
	t.Helper()
	req := httptest.NewRequest(http.MethodPut, "/api/configuration/global-settings/"+id, strings.NewReader(body))
	req.SetPathValue("settingId", id)
	rec := httptest.NewRecorder()
	s.handleUpdateGlobalSetting(rec, req, principal{ID: 1, Username: "admin", IsSuper: true})
	return rec
}

func TestGlobalSettingsListDefaultAndStoredValues(t *testing.T) {
	state := &gsFakeState{}
	s := newGlobalSettingsTestServer(t, state)
	listed, err := s.queryGlobalSettings(context.Background())
	if err != nil {
		t.Fatal(err)
	}
	if len(listed.Items) != 2 || listed.Storage != "kbedm.usr_hash_info" {
		t.Fatalf("unexpected list: %+v", listed)
	}
	item := listed.Items[0]
	if item.Configured || item.Value != true || item.HashKey != "是否启用俱乐部额度" {
		t.Fatalf("unexpected default item: %+v", item)
	}
	passwordItem := listed.Items[1]
	if passwordItem.ID != globalSettingIDOptimizeEntryPassword || passwordItem.Value != "" || passwordItem.HashKey != "进入优化界面密码" {
		t.Fatalf("unexpected default password item: %+v", passwordItem)
	}
	state.rows = []gsFakeRow{{1, globalSettingKeyClubQuotaEnabled, "0"}, {2, globalSettingKeyClubQuotaEnabled, "1"}}
	item, err = s.queryGlobalSetting(context.Background(), globalSettingDefinitions[0])
	if err != nil {
		t.Fatal(err)
	}
	if !item.Configured || item.Value != true || item.RawValue != "1" || item.RowCount != 2 || item.DuplicateRows != 1 {
		t.Fatalf("unexpected stored item: %+v", item)
	}
	state.rows = []gsFakeRow{{3, globalSettingKeyClubQuotaEnabled, "bad"}}
	item, _ = s.queryGlobalSetting(context.Background(), globalSettingDefinitions[0])
	if item.Value != true || item.ParseError == "" {
		t.Fatalf("invalid content should keep default and report parse error: %+v", item)
	}
}

func TestGlobalSettingUpdateWritesHashAndAudits(t *testing.T) {
	state := &gsFakeState{}
	s := newGlobalSettingsTestServer(t, state)
	rec := putGlobalSetting(t, s, globalSettingIDClubQuotaEnabled, `{"value":false,"expectedValue":true,"confirm":true}`)
	if rec.Code != http.StatusOK {
		t.Fatalf("status=%d body=%s", rec.Code, rec.Body.String())
	}
	if len(state.rows) != 1 || state.rows[0].key != "是否启用俱乐部额度" || state.rows[0].content != "0" {
		t.Fatalf("unexpected hash rows: %+v", state.rows)
	}
	var response struct {
		Ok   bool                `json:"ok"`
		Data globalSettingsState `json:"data"`
	}
	if err := json.Unmarshal(rec.Body.Bytes(), &response); err != nil {
		t.Fatal(err)
	}
	if !response.Ok || len(response.Data.Items) != 2 || response.Data.Items[0].Value != false || !response.Data.Items[0].Configured {
		t.Fatalf("unexpected response: %+v", response)
	}
	if len(state.audits) != 1 || !strings.Contains(state.audits[0], "configuration.global_setting.update|是否启用俱乐部额度") {
		t.Fatalf("missing audit: %+v", state.audits)
	}
	// 再切回启用：UPDATE 既有行而非重复插入
	rec = putGlobalSetting(t, s, globalSettingIDClubQuotaEnabled, `{"value":true,"expectedValue":false,"confirm":true}`)
	if rec.Code != http.StatusOK || len(state.rows) != 1 || state.rows[0].content != "1" {
		t.Fatalf("re-enable failed: code=%d rows=%+v body=%s", rec.Code, state.rows, rec.Body.String())
	}
}

func TestGlobalSettingUpdateGuardsAndFailureAudit(t *testing.T) {
	state := &gsFakeState{}
	s := newGlobalSettingsTestServer(t, state)
	cases := []struct {
		body     string
		code     int
		codeName string
	}{
		{`{"value":false,"expectedValue":true}`, http.StatusBadRequest, "INVALID_GLOBAL_SETTING"},
		{`{"value":false,"expectedValue":false,"confirm":true}`, http.StatusConflict, "GLOBAL_SETTING_CONFLICT"},
		{`{"value":true,"expectedValue":true,"confirm":false}`, http.StatusBadRequest, "INVALID_GLOBAL_SETTING"},
	}
	for _, tc := range cases {
		rec := putGlobalSetting(t, s, globalSettingIDClubQuotaEnabled, tc.body)
		if rec.Code != tc.code || !strings.Contains(rec.Body.String(), tc.codeName) {
			t.Fatalf("body=%s => code=%d resp=%s", tc.body, rec.Code, rec.Body.String())
		}
	}
	if len(state.rows) != 0 {
		t.Fatalf("failed guards must not write hash: %+v", state.rows)
	}
	// 已有值再写同值：未变更
	state.rows = []gsFakeRow{{1, globalSettingKeyClubQuotaEnabled, "0"}}
	rec := putGlobalSetting(t, s, globalSettingIDClubQuotaEnabled, `{"value":false,"expectedValue":false,"confirm":true}`)
	if rec.Code != http.StatusBadRequest || !strings.Contains(rec.Body.String(), "GLOBAL_SETTING_UNCHANGED") {
		t.Fatalf("unchanged: %d %s", rec.Code, rec.Body.String())
	}
	// 写失败保留原值并写失败审计
	state.failHash = true
	before := len(state.audits)
	rec = putGlobalSetting(t, s, globalSettingIDClubQuotaEnabled, `{"value":true,"expectedValue":false,"confirm":true}`)
	if rec.Code != http.StatusInternalServerError || !strings.Contains(rec.Body.String(), "GLOBAL_SETTING_UPDATE_FAILED") {
		t.Fatalf("write fail: %d %s", rec.Code, rec.Body.String())
	}
	if len(state.rows) != 1 || state.rows[0].content != "0" {
		t.Fatalf("failed write changed hash: %+v", state.rows)
	}
	if len(state.audits) != before+1 {
		t.Fatalf("failure audit missing: %+v", state.audits)
	}
	// 未知设置 ID
	rec = putGlobalSetting(t, s, "not_exists", `{"value":true,"expectedValue":true,"confirm":true}`)
	if rec.Code != http.StatusNotFound {
		t.Fatalf("unknown id status=%d", rec.Code)
	}
}

func TestGlobalSettingUpdatePasswordWritesHashAndAudits(t *testing.T) {
	state := &gsFakeState{}
	s := newGlobalSettingsTestServer(t, state)
	rec := putGlobalSetting(t, s, globalSettingIDOptimizeEntryPassword, `{"value":"abc12345","expectedValue":"","confirm":true}`)
	if rec.Code != http.StatusOK {
		t.Fatalf("status=%d body=%s", rec.Code, rec.Body.String())
	}
	if len(state.rows) != 1 || state.rows[0].key != globalSettingKeyOptimizeEntryPassword || state.rows[0].content != "abc12345" {
		t.Fatalf("unexpected hash rows: %+v", state.rows)
	}
	var response struct {
		Ok   bool                `json:"ok"`
		Data globalSettingsState `json:"data"`
	}
	if err := json.Unmarshal(rec.Body.Bytes(), &response); err != nil {
		t.Fatal(err)
	}
	if !response.Ok || len(response.Data.Items) != 2 || response.Data.Items[1].Value != "abc12345" || !response.Data.Items[1].Configured {
		t.Fatalf("unexpected response: %+v", response)
	}
	if len(state.audits) != 1 || strings.Contains(state.audits[0], "abc12345") {
		t.Fatalf("audit should mask password: %+v", state.audits)
	}
	// 更新已有密码
	rec = putGlobalSetting(t, s, globalSettingIDOptimizeEntryPassword, `{"value":"newpass99","expectedValue":"abc12345","confirm":true}`)
	if rec.Code != http.StatusOK || state.rows[0].content != "newpass99" || len(state.rows) != 1 {
		t.Fatalf("unexpected password update: code=%d rows=%+v body=%s", rec.Code, state.rows, rec.Body.String())
	}
}
