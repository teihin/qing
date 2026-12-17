package api

import (
	"context"
	"database/sql"
	"database/sql/driver"
	"errors"
	"fmt"
	"io"
	"log/slog"
	"strings"
	"testing"
	"time"

	"xuanmanager/internal/config"
)

// 新注册账号首登取票回归：third_marketing_info.player_guuid 要 KBE 创建角色后才回写，
// 取票密码校验不能依赖它，否则新账号正确密码也会被拒为 1001。
type loginTicketPwdTestDB struct {
	storedPassword string
	found          bool
	inserted       int
}

type loginTicketPwdTestDriver struct{ state *loginTicketPwdTestDB }
type loginTicketPwdTestConn struct{ state *loginTicketPwdTestDB }
type loginTicketPwdTestRows struct {
	columns []string
	values  []driver.Value
	done    bool
}

func (d loginTicketPwdTestDriver) Open(string) (driver.Conn, error) {
	return &loginTicketPwdTestConn{state: d.state}, nil
}
func (c *loginTicketPwdTestConn) Prepare(string) (driver.Stmt, error) {
	return nil, errors.New("not used")
}
func (c *loginTicketPwdTestConn) Close() error { return nil }
func (c *loginTicketPwdTestConn) Begin() (driver.Tx, error) {
	return nil, errors.New("not used")
}
func (c *loginTicketPwdTestConn) ExecContext(_ context.Context, query string, _ []driver.NamedValue) (driver.Result, error) {
	if !strings.Contains(query, "INSERT INTO mgr_login_ticket") {
		return nil, fmt.Errorf("unexpected exec: %s", query)
	}
	c.state.inserted++
	return driver.RowsAffected(1), nil
}
func (c *loginTicketPwdTestConn) QueryContext(_ context.Context, query string, _ []driver.NamedValue) (driver.Rows, error) {
	switch {
	case strings.Contains(query, "SELECT t.player_wxpwd"):
		if !c.state.found {
			return &loginTicketPwdTestRows{columns: []string{"player_wxpwd"}}, nil
		}
		return &loginTicketPwdTestRows{columns: []string{"player_wxpwd"}, values: []driver.Value{c.state.storedPassword}}, nil
	case strings.Contains(query, "SELECT issued_at, expires_at FROM mgr_login_ticket"):
		now := time.Now().Unix()
		return &loginTicketPwdTestRows{columns: []string{"issued_at", "expires_at"}, values: []driver.Value{now, now + 120}}, nil
	default:
		return nil, fmt.Errorf("unexpected query: %s", query)
	}
}
func (r *loginTicketPwdTestRows) Columns() []string { return r.columns }
func (r *loginTicketPwdTestRows) Close() error      { return nil }
func (r *loginTicketPwdTestRows) Next(dest []driver.Value) error {
	if r.done || len(r.values) == 0 {
		return io.EOF
	}
	r.done = true
	copy(dest, r.values)
	return nil
}

func TestIssueLoginTicketNewAccountWithoutPlayerGuuidCanGetTicket(t *testing.T) {
	const account = "qav2test01"
	const password = "V2Pass2345"
	state := &loginTicketPwdTestDB{storedPassword: md5Hex(password), found: true}
	driverName := fmt.Sprintf("login-ticket-pwd-test-%d", time.Now().UnixNano())
	sql.Register(driverName, loginTicketPwdTestDriver{state: state})
	db, err := sql.Open(driverName, "")
	if err != nil {
		t.Fatal(err)
	}
	defer db.Close()
	s := &Server{
		db:                     db,
		cfg:                    config.Config{LoginTicketTTLSeconds: 120},
		logger:                 slog.New(slog.NewTextHandler(io.Discard, nil)),
		passwordAccountLimiter: newPasswordAttemptLimiter(5, time.Hour, 10*time.Minute),
		passwordIPLimiter:      newPasswordAttemptLimiter(20, time.Hour, 10*time.Minute),
	}

	// trust>=2 的旧内部兼容分支不经过会话对象，但会走到下面的口令校验与票据签发。
	ticket, expiresAt, ttl, code, message := s.issueLoginTicketCore(
		context.Background(), account, password, "127.0.0.1", "device-hash", 2, "android", false, "", "")
	if code != codePasswordOK || ticket == "" {
		t.Fatalf("new account without player_guuid should get ticket: code=%d message=%q ticket=%q", code, message, ticket)
	}
	if !strings.HasPrefix(ticket, loginTicketPrefix) || expiresAt <= 0 || ttl != 120 {
		t.Fatalf("unexpected ticket result: %q expiresAt=%d ttl=%d", ticket, expiresAt, ttl)
	}
	if state.inserted != 1 {
		t.Fatalf("expected ticket row insert, got %d", state.inserted)
	}

	// 错误密码仍统一返回账号或密码错误，不因 player_guuid 为空短路成其他错误。
	state.storedPassword = md5Hex("other-password")
	state.inserted = 0
	_, _, _, code, _ = s.issueLoginTicketCore(
		context.Background(), account, password, "127.0.0.1", "device-hash", 2, "android", false, "", "")
	if code != codeAccountOrPayPwdWrong || state.inserted != 0 {
		t.Fatalf("wrong password should be rejected without ticket insert: code=%d inserted=%d", code, state.inserted)
	}

	// 不存在的账号同样返回 1001。
	state.found = false
	state.inserted = 0
	_, _, _, code, _ = s.issueLoginTicketCore(
		context.Background(), "missingaccount", password, "127.0.0.1", "device-hash", 2, "android", false, "", "")
	if code != codeAccountOrPayPwdWrong || state.inserted != 0 {
		t.Fatalf("missing account should be rejected without ticket insert: code=%d inserted=%d", code, state.inserted)
	}
}
