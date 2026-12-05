package api

import (
	"bufio"
	"context"
	"database/sql"
	"errors"
	"io"
	"net/http"
	"os"
	"path/filepath"
	"regexp"
	"sort"
	"strconv"
	"strings"
	"time"
)

// 节点控制台日志：xuanagent 把每个真实客户端 stdout 按「账号 时:分:秒: 内容」打到自己的控制台，
// 由启动器重定向到 <部署根>/logs/local-worker-<节点>.log（手工启动的节点是 /tmp/xuanagent-<节点>.log）。
// 这里按账号把这些行切出来给后台看 —— 和运维 ssh 上去 tail 控制台看到的是同一份内容，
// 但只显示某个账号，不用在几万行里翻。
//
// 只读本机文件：节点跑在后台服务器上才读得到；远端节点返回 available=false。
const (
	workerLogTailBytes   = 4 << 20 // 只看文件末尾 4MB，够覆盖最近的排查窗口
	workerLogDefaultTail = 300
	workerLogMaxTail     = 3000
)

// 控制台里客户端日志行的格式，例如：
//
//	worker003 23:43:58: C->S:reqHeart heart
var workerLogLinePattern = regexp.MustCompile(`^([A-Za-z0-9][A-Za-z0-9_.-]{0,63}) (\d{2}:\d{2}:\d{2}): ?(.*)$`)

// agent 自己的生命周期日志（进房、掉线、失败）不是「账号 时间:」前缀，而是 slog 字段，例如：
//
//	time=... level=INFO msg="client: 原房继续带入" terminal="Tworker003(robot=2)"
//	time=... level=WARN msg=... account=worker003
//
// 这些正是排查时要看的，按 terminal / account 字段归到对应账号。
var (
	workerLogTerminalPattern     = regexp.MustCompile(`terminal="T([A-Za-z0-9][A-Za-z0-9_.-]{0,63})\(`)
	workerLogAccountFieldPattern = regexp.MustCompile(`\baccount="?([A-Za-z0-9][A-Za-z0-9_.-]{0,63})"?`)
)

var workerCodePattern = regexp.MustCompile(`^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$`)

// workerLogLineAccount 判断这一行属于哪个账号；与账号无关的节点级日志返回 false。
func workerLogLineAccount(line string) (string, bool) {
	if match := workerLogLinePattern.FindStringSubmatch(line); match != nil {
		return match[1], true
	}
	if match := workerLogTerminalPattern.FindStringSubmatch(line); match != nil {
		return match[1], true
	}
	if match := workerLogAccountFieldPattern.FindStringSubmatch(line); match != nil {
		return match[1], true
	}
	return "", false
}

type workerLogAccount struct {
	Account    string `json:"account"`
	RobotID    int64  `json:"robotId,omitempty"`
	Nickname   string `json:"nickname,omitempty"`
	TerminalNo string `json:"terminalNo,omitempty"`
	Status     string `json:"status,omitempty"`
	Lines      int    `json:"lines"`
	LastAt     string `json:"lastAt,omitempty"`
	LastLine   string `json:"lastLine,omitempty"`
}

type workerLogFile struct {
	Path      string
	Size      int64
	UpdatedAt *time.Time
}

// workerAccountLogPaths 返回这个节点可能的控制台日志位置（按优先级）。
func workerAccountLogPaths(nodeCode string) []string {
	paths := []string{filepath.Join(deployRoot(), "logs", "local-worker-"+nodeCode+".log")}
	paths = append(paths, filepath.Join(os.TempDir(), "xuanagent-"+nodeCode+".log"))
	return paths
}

// openWorkerLog 找到第一个存在的日志文件。
func openWorkerLog(nodeCode string) (workerLogFile, bool) {
	for _, path := range workerAccountLogPaths(nodeCode) {
		info, err := os.Stat(path)
		if err != nil || info.IsDir() {
			continue
		}
		updated := info.ModTime()
		return workerLogFile{Path: path, Size: info.Size(), UpdatedAt: &updated}, true
	}
	return workerLogFile{}, false
}

// readLogTail 读文件末尾最多 limit 字节，按行切开；start>0 时丢掉被截断的第一行。
func readLogTail(path string, limit int64) ([]string, error) {
	file, err := os.Open(path)
	if err != nil {
		return nil, err
	}
	defer file.Close()
	info, err := file.Stat()
	if err != nil {
		return nil, err
	}
	start := info.Size() - limit
	if start < 0 {
		start = 0
	}
	if _, err := file.Seek(start, io.SeekStart); err != nil {
		return nil, err
	}
	reader := bufio.NewReaderSize(file, 64*1024)
	if start > 0 {
		// 从头开始读时第一条多半是半行，判断它是不是完整行：读到换行再开始。
		if _, err := reader.ReadString('\n'); err != nil && !errors.Is(err, io.EOF) {
			return nil, err
		}
	}
	lines := make([]string, 0, 4096)
	for {
		line, err := reader.ReadString('\n')
		if line != "" {
			lines = append(lines, strings.TrimRight(line, "\r\n"))
		}
		if errors.Is(err, io.EOF) {
			break
		}
		if err != nil {
			return lines, err
		}
	}
	return lines, nil
}

// workerLogRobotAccounts 取这个节点分到的机器人（日志里已经消失的账号也要能选到）。
func (s *Server) workerLogRobotAccounts(r *http.Request, workerID int64) ([]workerLogAccount, error) {
	rows, err := s.db.QueryContext(r.Context(), `SELECT id, terminal_no, account, nickname, status
FROM mgr_automation_robot WHERE worker_id = ? ORDER BY id`, workerID)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	items := make([]workerLogAccount, 0, 8)
	for rows.Next() {
		var item workerLogAccount
		if err := rows.Scan(&item.RobotID, &item.TerminalNo, &item.Account, &item.Nickname, &item.Status); err != nil {
			return nil, err
		}
		items = append(items, item)
	}
	return items, rows.Err()
}

func workerNodeCode(ctx context.Context, db *sql.DB, workerID int64) (string, bool) {
	var code string
	if err := db.QueryRowContext(ctx, "SELECT node_code FROM mgr_automation_worker WHERE id = ?", workerID).Scan(&code); err != nil {
		return "", false
	}
	return strings.TrimSpace(code), true
}

// handleWorkerLogAccounts 列出这个节点上的账号：分到该节点的机器人 + 日志里出现过的账号。
// 顺带给出每个账号在尾部窗口里的行数和最后一条，方便直接判断哪个账号在刷什么。
func (s *Server) handleWorkerLogAccounts(w http.ResponseWriter, r *http.Request, p principal) {
	id, ok := parsePositivePathID(w, r, "id", "节点 ID 不正确")
	if !ok {
		return
	}
	nodeCode, found := workerNodeCode(r.Context(), s.db, id)
	if !found {
		writeError(w, http.StatusNotFound, "WORKER_NOT_FOUND", "没有找到这个 Worker 节点")
		return
	}
	if !workerCodePattern.MatchString(nodeCode) {
		writeError(w, http.StatusConflict, "INVALID_WORKER_CODE", "节点编号不合法，读不到日志文件")
		return
	}
	robots, err := s.workerLogRobotAccounts(r, id)
	if err != nil {
		s.logger.Error("worker log robots", "error", err, "workerId", id)
		writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取节点上的账号失败")
		return
	}
	accounts := make([]workerLogAccount, 0, len(robots)+4)
	index := map[string]int{}
	for _, robot := range robots {
		if robot.Account == "" {
			continue
		}
		index[robot.Account] = len(accounts)
		accounts = append(accounts, robot)
	}

	file, available := openWorkerLog(nodeCode)
	response := map[string]any{
		"available": available,
		"path":      file.Path,
		"size":      file.Size,
		"accounts":  accounts,
	}
	if !available {
		response["message"] = "本机没有这个节点的控制台日志（节点不在后台服务器上运行，或还没启动过）"
		writeData(w, http.StatusOK, response)
		return
	}
	response["updatedAt"] = file.UpdatedAt
	lines, err := readLogTail(file.Path, workerLogTailBytes)
	if err != nil {
		s.logger.Error("worker log tail", "error", err, "path", file.Path)
		writeError(w, http.StatusInternalServerError, "LOG_READ_ERROR", "读取节点日志失败")
		return
	}
	for _, line := range lines {
		account, ok := workerLogLineAccount(line)
		if !ok {
			continue
		}
		stamp, text := "", line
		if match := workerLogLinePattern.FindStringSubmatch(line); match != nil {
			stamp, text = match[2], match[3]
		}
		position, exists := index[account]
		if !exists {
			accounts = append(accounts, workerLogAccount{Account: account})
			position = len(accounts) - 1
			index[account] = position
		}
		accounts[position].Lines++
		accounts[position].LastAt = stamp
		if cut := []rune(text); len(cut) > 120 {
			accounts[position].LastLine = string(cut[:120]) + "…"
		} else {
			accounts[position].LastLine = text
		}
	}
	// 有机器人的按终端编号排，只剩历史日志的账号排在后面。
	sort.SliceStable(accounts, func(i, j int) bool {
		left, right := accounts[i], accounts[j]
		if (left.RobotID > 0) != (right.RobotID > 0) {
			return left.RobotID > 0
		}
		if left.TerminalNo != right.TerminalNo {
			return left.TerminalNo < right.TerminalNo
		}
		return left.Account < right.Account
	})
	response["accounts"] = accounts
	writeData(w, http.StatusOK, response)
}

// handleWorkerAccountLog 返回某个账号在节点控制台里的最近若干行（原样，带时间戳）。
// grep 可选，按包含匹配过滤（大小写不敏感），便于只看「加注 / 769 / 额度」这类关键字。
func (s *Server) handleWorkerAccountLog(w http.ResponseWriter, r *http.Request, p principal) {
	id, ok := parsePositivePathID(w, r, "id", "节点 ID 不正确")
	if !ok {
		return
	}
	account := strings.TrimSpace(r.URL.Query().Get("account"))
	if account == "" {
		writeError(w, http.StatusBadRequest, "INVALID_PARAM", "缺少账号")
		return
	}
	limit := workerLogDefaultTail
	if value, err := strconv.Atoi(r.URL.Query().Get("lines")); err == nil && value > 0 {
		limit = clampInt(value, 20, workerLogMaxTail, workerLogDefaultTail)
	}
	keyword := strings.ToLower(strings.TrimSpace(r.URL.Query().Get("grep")))

	nodeCode, found := workerNodeCode(r.Context(), s.db, id)
	if !found {
		writeError(w, http.StatusNotFound, "WORKER_NOT_FOUND", "没有找到这个 Worker 节点")
		return
	}
	if !workerCodePattern.MatchString(nodeCode) {
		writeError(w, http.StatusConflict, "INVALID_WORKER_CODE", "节点编号不合法，读不到日志文件")
		return
	}
	file, available := openWorkerLog(nodeCode)
	if !available {
		writeData(w, http.StatusOK, map[string]any{
			"available": false,
			"account":   account,
			"lines":     []string{},
			"message":   "本机没有这个节点的控制台日志（节点不在后台服务器上运行，或还没启动过）",
		})
		return
	}
	all, err := readLogTail(file.Path, workerLogTailBytes)
	if err != nil {
		s.logger.Error("worker account log tail", "error", err, "path", file.Path)
		writeError(w, http.StatusInternalServerError, "LOG_READ_ERROR", "读取节点日志失败")
		return
	}
	matched := make([]string, 0, limit)
	total := 0
	for _, line := range all {
		if owner, ok := workerLogLineAccount(line); !ok || owner != account {
			continue
		}
		if keyword != "" && !strings.Contains(strings.ToLower(line), keyword) {
			continue
		}
		total++
		matched = append(matched, line)
	}
	truncated := len(matched) > limit
	if truncated {
		matched = matched[len(matched)-limit:]
	}
	writeData(w, http.StatusOK, map[string]any{
		"available": available,
		"path":      file.Path,
		"account":   account,
		"lines":     matched,
		"total":     total,
		"truncated": truncated,
		"size":      file.Size,
		"updatedAt": file.UpdatedAt,
	})
}
