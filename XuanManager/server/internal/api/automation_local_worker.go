package api

import (
	"context"
	"database/sql"
	"fmt"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"strconv"
	"strings"
	"sync"
	"syscall"
	"time"
)

// 本机（后台服务器）上的 xuanagent 进程管理：一键启动多个、单独停止。
// 场景：不想在运营自己的机器上挂 worker，直接在后台服务器跑节点。
// 约束：服务器上要有 node 运行时（部署在 <deploy>/runtime/node）、agent-client 目录和 bin/xuanagent。

type localWorkerProc struct {
	Code      string    `json:"code"`
	PID       int       `json:"pid"`
	StartedAt time.Time `json:"startedAt"`
	LogPath   string    `json:"logPath"`
	cmd       *exec.Cmd
}

var (
	localWorkersMu sync.Mutex
	localWorkers   = map[string]*localWorkerProc{}
)

// deployRoot 返回部署根目录（bin 的上一级）。
func deployRoot() string {
	exe, err := os.Executable()
	if err != nil {
		return "."
	}
	return filepath.Dir(filepath.Dir(exe))
}

func (p *localWorkerProc) alive() bool {
	if p == nil || p.cmd == nil || p.cmd.Process == nil {
		return false
	}
	return p.cmd.Process.Signal(syscall.Signal(0)) == nil
}

// recoverLocalWorkers 后台重启后把还在跑的 xuanagent 进程重新纳入托管（按 -code 识别），
// 这样列表不会显示「外部启动」，停止也走同一条路。
func recoverLocalWorkers() int {
	localWorkersMu.Lock()
	defer localWorkersMu.Unlock()
	recovered := 0
	entries, err := os.ReadDir("/proc")
	if err != nil {
		return recovered
	}
	for _, entry := range entries {
		if !entry.IsDir() {
			continue
		}
		pid, err := strconv.Atoi(entry.Name())
		if err != nil || pid <= 0 {
			continue
		}
		raw, err := os.ReadFile(filepath.Join("/proc", entry.Name(), "cmdline"))
		if err != nil || len(raw) == 0 {
			continue
		}
		cmdline := strings.ReplaceAll(string(raw), "\x00", " ")
		if !strings.Contains(cmdline, "xuanagent") || !strings.Contains(cmdline, "-code ") {
			continue
		}
		// 跳过启动脚本/父 shell（cmdline 里带 xuanagent 但本体是 bash），否则会记错 pid。
		if strings.Contains(cmdline, "bash") || strings.Contains(cmdline, "/bin/sh") {
			continue
		}
		idx := strings.Index(cmdline, "-code ")
		if idx < 0 {
			continue
		}
		rest := cmdline[idx+len("-code "):]
		code := strings.TrimSpace(strings.SplitN(rest, " ", 2)[0])
		if code == "" {
			continue
		}
		// 内存里还留着旧条目（进程已经换过/死了）时要以 /proc 为准覆盖，
		// 否则「关闭」会拿一个死 pid 去判活，直接返回「不在本机运行」。
		if current, exists := localWorkers[code]; exists && current.alive() {
			continue
		}
		started := time.Now()
		if info, err := os.Stat(filepath.Join("/proc", entry.Name())); err == nil {
			started = info.ModTime()
		}
		localWorkers[code] = &localWorkerProc{Code: code, PID: pid, StartedAt: started}
		recovered++
	}
	return recovered
}

func localWorkerSnapshot() []localWorkerProc {
	localWorkersMu.Lock()
	defer localWorkersMu.Unlock()
	items := make([]localWorkerProc, 0, len(localWorkers))
	for code, proc := range localWorkers {
		if !proc.alive() {
			delete(localWorkers, code)
			continue
		}
		items = append(items, *proc)
	}
	return items
}

func (s *Server) handleListLocalWorkers(w http.ResponseWriter, r *http.Request, p principal) {
	root := deployRoot()
	if n := recoverLocalWorkers(); n > 0 {
		s.logger.Info("recovered local workers from /proc", "count", n)
	}
	items := localWorkerSnapshot()
	// 合并 DB 里注册过的 srv-* 节点：命令行手工启动的进程不在内存表里，也要能看见。
	seen := map[string]bool{}
	for _, item := range items {
		seen[item.Code] = true
	}
	if rows, err := s.db.QueryContext(r.Context(), `SELECT node_code, status, last_heartbeat
FROM mgr_automation_worker WHERE node_code LIKE 'srv-%' AND status = 'online' ORDER BY node_code`); err == nil {
		for rows.Next() {
			var code, status string
			var beat sql.NullTime
			if rows.Scan(&code, &status, &beat) != nil {
				continue
			}
			if seen[code] {
				continue
			}
			item := localWorkerProc{Code: code}
			if beat.Valid {
				item.StartedAt = beat.Time
			}
			items = append(items, item)
		}
		rows.Close()
	}
	writeData(w, http.StatusOK, map[string]any{
		"items":     items,
		"agentBin":  filepath.Join(root, "bin", "xuanagent"),
		"clientDir": filepath.Join(root, "agent-client"),
		"nodeBin":   filepath.Join(root, "runtime", "node", "bin", "node"),
	})
}

// handleStartLocalWorkers 一键启动 N 个本机节点：code 自动取 srv-01、srv-02 …
func (s *Server) handleStartLocalWorkers(w http.ResponseWriter, r *http.Request, p principal) {
	var input struct {
		Count    int `json:"count"`
		Capacity int `json:"capacity"`
	}
	if !decodeJSON(w, r, &input) {
		return
	}
	count := clampInt(input.Count, 1, 10, 1)
	capacity := clampInt(input.Capacity, 1, 100, 20)

	root := deployRoot()
	agentBin := filepath.Join(root, "bin", "xuanagent")
	clientDir := filepath.Join(root, "agent-client")
	nodeBin := filepath.Join(root, "runtime", "node", "bin", "node")
	if _, err := os.Stat(agentBin); err != nil {
		writeError(w, http.StatusBadRequest, "AGENT_MISSING", "服务器上没有 bin/xuanagent，请先部署节点程序")
		return
	}
	if _, err := os.Stat(nodeBin); err != nil {
		writeError(w, http.StatusBadRequest, "NODE_MISSING", "服务器上没有 runtime/node（Node 运行时），无法运行真实客户端")
		return
	}

	// 后台重启后内存里的进程表是空的：先按 /proc 把还在跑的节点收回来，
	// 再避开数据库里在线的 srv-* 编号。否则会给已经在跑的 srv-01 再发一个进程，
	// 两个进程抢同一行 worker：max_robots 随心跳 10/20 来回跳，终端也互相顶号。
	if n := recoverLocalWorkers(); n > 0 {
		s.logger.Info("recovered local workers before start", "count", n)
	}
	reserved := s.reservedLocalWorkerCodes(r.Context())

	started := make([]localWorkerProc, 0, count)
	failed := make([]string, 0)
	localWorkersMu.Lock()
	defer localWorkersMu.Unlock()
	for i := 0; i < count; i++ {
		code, err := nextLocalWorkerCode(reserved)
		if err != nil {
			failed = append(failed, err.Error())
			break
		}
		proc, err := s.spawnLocalWorker(code, agentBin, clientDir, nodeBin, capacity)
		if err != nil {
			failed = append(failed, code+": "+err.Error())
			continue
		}
		localWorkers[code] = proc
		reserved[code] = true
		// 后台按钮里的「每节点承载」是操作者明确选的，覆盖老行的容量；
		// 手工/命令行重启不带这个语义，所以注册路径不再改 max_robots。
		if _, err := s.db.ExecContext(r.Context(), "UPDATE mgr_automation_worker SET max_robots = ? WHERE node_code = ?", capacity, code); err != nil {
			s.logger.Warn("sync local worker capacity", "error", err, "code", code)
		}
		started = append(started, *proc)
	}
	writeData(w, http.StatusOK, map[string]any{"started": started, "failed": failed})
}

// reservedLocalWorkerCodes 收集所有不该再分配的节点编号：本机还活着的进程 +
// 数据库里在线/排空中的 srv-*（进程是手工起的、或 /proc 看不到时也能兜住）。
func (s *Server) reservedLocalWorkerCodes(ctx context.Context) map[string]bool {
	reserved := map[string]bool{}
	for _, item := range localWorkerSnapshot() {
		reserved[item.Code] = true
	}
	rows, err := s.db.QueryContext(ctx, `SELECT node_code FROM mgr_automation_worker
WHERE node_code LIKE 'srv-%' AND status IN ('online', 'draining')
  AND (lease_expires_at IS NULL OR lease_expires_at > NOW())`)
	if err != nil {
		s.logger.Warn("read reserved local worker codes", "error", err)
		return reserved
	}
	defer rows.Close()
	for rows.Next() {
		var code string
		if rows.Scan(&code) == nil && code != "" {
			reserved[code] = true
		}
	}
	return reserved
}

// nextLocalWorkerCode 在 srv-01..srv-99 里找第一个没被占用的编号（调用方已持锁）。
func nextLocalWorkerCode(reserved map[string]bool) (string, error) {
	for i := 1; i <= 99; i++ {
		code := fmt.Sprintf("srv-%02d", i)
		if reserved[code] {
			continue
		}
		if proc, ok := localWorkers[code]; ok && proc.alive() {
			continue
		}
		return code, nil
	}
	return "", fmt.Errorf("本机节点编号已用满（srv-01~srv-99）")
}

func (s *Server) spawnLocalWorker(code, agentBin, clientDir, nodeBin string, capacity int) (*localWorkerProc, error) {
	root := deployRoot()
	serverURL := strings.TrimSpace(os.Getenv("XUAN_AGENT_SERVER_URL"))
	if serverURL == "" {
		port := strings.TrimSpace(os.Getenv("XUAN_HTTP_PORT"))
		if port == "" {
			port = "8891"
		}
		serverURL = "http://127.0.0.1:" + port
	}
	logDir := filepath.Join(root, "logs")
	_ = os.MkdirAll(logDir, 0o755)
	logPath := filepath.Join(logDir, "local-worker-"+code+".log")
	logFile, err := os.OpenFile(logPath, os.O_CREATE|os.O_WRONLY|os.O_APPEND, 0o644)
	if err != nil {
		return nil, fmt.Errorf("打开日志失败：%v", err)
	}

	cmd := exec.Command(agentBin,
		"-server", serverURL,
		"-code", code,
		"-client-dir", clientDir,
		"-node", nodeBin,
		"-capacity", strconv.Itoa(capacity),
	)
	cmd.Dir = root
	cmd.Stdout = logFile
	cmd.Stderr = logFile
	cmd.Env = append(os.Environ(), "XUAN_NODE_CODE="+code)
	// 节点进程与后台同生命周期独立：后台重启不影响已启动的节点（但进程表会丢，重启后需要重新托管）。
	if err := cmd.Start(); err != nil {
		_ = logFile.Close()
		return nil, fmt.Errorf("启动失败：%v", err)
	}
	proc := &localWorkerProc{
		Code:      code,
		PID:       cmd.Process.Pid,
		StartedAt: time.Now(),
		LogPath:   logPath,
		cmd:       cmd,
	}
	s.logger.Info("local worker started", "code", code, "pid", proc.PID, "server", serverURL)
	return proc, nil
}

// stopLocalWorkerByCode 关闭本机进程；不存在返回 false（远端节点走这里必然是 false）。
func (s *Server) stopLocalWorkerByCode(code string) bool {
	code = strings.TrimSpace(code)
	if code == "" {
		return false
	}
	localWorkersMu.Lock()
	proc, ok := localWorkers[code]
	if ok {
		delete(localWorkers, code)
	}
	localWorkersMu.Unlock()

	// 以 /proc 为准：同一个 code 可能有多个残留进程，全部关掉。
	pids := findAllXuanagentPIDs(code)
	if len(pids) == 0 && ok && proc.alive() {
		pids = []int{proc.PID}
	}
	if len(pids) == 0 {
		return false
	}
	s.logger.Info("local worker stopping", "code", code, "pids", len(pids), "pid", pids[0])
	s.killPIDs(pids, code)
	return true
}

// findAllXuanagentPIDs 扫 /proc，找「命令行里带 -code <code>」的所有 xuanagent 进程。
// 同一个 code 可能被重复启动过（比如手工起过一次、后台又起过一次），停止时要全杀，否则节点杀不干净。
func findAllXuanagentPIDs(code string) []int {
	entries, err := os.ReadDir("/proc")
	if err != nil {
		return nil
	}
	needle := "-code " + code
	pids := make([]int, 0, 2)
	for _, entry := range entries {
		if !entry.IsDir() {
			continue
		}
		pid, err := strconv.Atoi(entry.Name())
		if err != nil || pid <= 0 {
			continue
		}
		raw, err := os.ReadFile(filepath.Join("/proc", entry.Name(), "cmdline"))
		if err != nil || len(raw) == 0 {
			continue
		}
		cmdline := strings.ReplaceAll(string(raw), "\x00", " ")
		if strings.Contains(cmdline, "bash") || strings.Contains(cmdline, "/bin/sh") {
			continue
		}
		if strings.Contains(cmdline, "xuanagent") && strings.Contains(cmdline, needle) {
			pids = append(pids, pid)
		}
	}
	return pids
}

// killPIDs 先 SIGTERM，五秒后还在就 SIGKILL。
func (s *Server) killPIDs(pids []int, code string) {
	for _, pid := range pids {
		_ = syscall.Kill(pid, syscall.SIGTERM)
	}
	go func(targets []int) {
		deadline := time.Now().Add(5 * time.Second)
		for time.Now().Before(deadline) {
			alive := false
			for _, pid := range targets {
				if syscall.Kill(pid, syscall.Signal(0)) == nil {
					alive = true
					break
				}
			}
			if !alive {
				s.logger.Info("local worker stopped", "code", code)
				return
			}
			time.Sleep(200 * time.Millisecond)
		}
		for _, pid := range targets {
			_ = syscall.Kill(pid, syscall.SIGKILL)
		}
		s.logger.Warn("local worker killed", "code", code)
	}(pids)
}

func (s *Server) handleStopLocalWorker(w http.ResponseWriter, r *http.Request, p principal) {
	recoverLocalWorkers()
	code := strings.TrimSpace(r.PathValue("code"))
	if code == "" {
		writeError(w, http.StatusBadRequest, "INVALID_PARAM", "缺少节点编号")
		return
	}
	localWorkersMu.Lock()
	proc, ok := localWorkers[code]
	if ok {
		delete(localWorkers, code)
	}
	localWorkersMu.Unlock()
	if !ok || !proc.alive() {
		// 不是后台起的进程：按 node_code 反查全部 pid 再关（命令行手工启动的也能停）。
		if pids := findAllXuanagentPIDs(code); len(pids) > 0 {
			s.logger.Info("external local worker stopping", "code", code, "pids", len(pids), "pid", pids[0])
			s.killPIDs(pids, code)
			_, _ = s.db.ExecContext(r.Context(), `DELETE w FROM mgr_automation_worker w
WHERE w.node_code = ? AND NOT EXISTS (SELECT 1 FROM mgr_automation_robot r WHERE r.worker_id = w.id)`, code)
			writeData(w, http.StatusOK, map[string]any{"code": code, "pid": pids[0], "message": "已停止并清理节点记录"})
			return
		}
		writeError(w, http.StatusNotFound, "NOT_FOUND", "没有正在运行的本机节点："+code)
		return
	}
	pid := proc.PID
	_ = proc.cmd.Process.Signal(syscall.SIGTERM)
	go func() {
		deadline := time.Now().Add(5 * time.Second)
		for time.Now().Before(deadline) {
			if proc.cmd.Process.Signal(syscall.Signal(0)) != nil {
				return
			}
			time.Sleep(200 * time.Millisecond)
		}
		_ = proc.cmd.Process.Kill()
	}()
	s.logger.Info("local worker stopping", "code", code, "pid", pid)
	// 停掉就把节点记录一起清掉（只清没绑机器人的），列表里不留「离线」残影。
	_, _ = s.db.ExecContext(r.Context(), `DELETE w FROM mgr_automation_worker w
WHERE w.node_code = ? AND NOT EXISTS (SELECT 1 FROM mgr_automation_robot r WHERE r.worker_id = w.id)`, code)
	writeData(w, http.StatusOK, map[string]any{"code": code, "pid": pid, "message": "已停止并清理节点记录"})
}
