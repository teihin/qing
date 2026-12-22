package api

import (
	"context"
	"database/sql"
	"errors"
	"fmt"
	"net/http"
	"sort"
	"strconv"
	"strings"
	"time"
)

// 投放管理以俱乐部为单位：先列出已经投放了机器人的俱乐部，再进详情看组、策略、房间、状态和输赢。
// 投放时用邀请码定位俱乐部，并把账号加入该俱乐部。

type deployClubItem struct {
	ClubID       string     `json:"clubId"`
	Name         string     `json:"name"`
	InviteCode   string     `json:"inviteCode"`
	Status       string     `json:"status"`
	RobotQuota   int        `json:"robotQuota"`
	MaxPerRoom   int        `json:"maxPerRoom"`
	RobotCount   int        `json:"robotCount"`
	EnabledCount int        `json:"enabledCount"`
	SeatedCount  int        `json:"seatedCount"`
	GroupCount   int        `json:"groupCount"`
	JoinedCount  int        `json:"joinedCount"`
	PendingCount int        `json:"pendingCount"`
	FailedCount  int        `json:"failedCount"`
	TodayRounds  int        `json:"todayRounds"`
	TodayNet     int64      `json:"todayNet"`
	Since        *time.Time `json:"since"`
	// 投放只是把账号放进俱乐部；真正跑起来还要挂到某个 Worker 节点上执行。
	// 这三个字段用来在界面上讲清楚"当前卡在哪一步"。
	WorkerAssigned int `json:"workerAssigned"`
	WorkerWaiting  int `json:"workerWaiting"`
	WorkersOnline  int `json:"workersOnline"`
}

type deployGroupItem struct {
	ID               int64  `json:"id"`
	Name             string `json:"name"`
	StrategyName     string `json:"strategyName"`
	DefaultIntensity int    `json:"defaultIntelligence"`
	ProfitMode       string `json:"profitMode"`
	ProfitTarget     int64  `json:"profitTarget"`
	RobotCount       int    `json:"robotCount"`
	SeatedCount      int    `json:"seatedCount"`
	TodayRounds      int    `json:"todayRounds"`
	TodayNet         int64  `json:"todayNet"`
}

type deployRobotItem struct {
	ID           int64      `json:"id"`
	TerminalNo   string     `json:"terminalNo"`
	Account      string     `json:"account"`
	Nickname     string     `json:"nickname"`
	Avatar       int        `json:"avatar"`
	GroupName    string     `json:"groupName"`
	StrategyName string     `json:"strategyName"`
	Intelligence int        `json:"intelligence"`
	RoomID       *int64     `json:"roomId"`
	SeatNo       int        `json:"seatNo"`
	Status       string     `json:"status"`
	Enabled      bool       `json:"enabled"`
	JoinStatus   string     `json:"joinStatus"`
	InviteCode   string     `json:"inviteCode"`
	JoinedAt     *time.Time `json:"joinedAt"`
	LastError    string     `json:"lastError"`
	TodayRounds  int        `json:"todayRounds"`
	TodayNet     int64      `json:"todayNet"`
	PeriodNet    int64      `json:"periodNet"`
	Buyin        int        `json:"buyin"`
	RoomPi       string     `json:"roomPi"`
	// 周计划：非空表示这台机器人按周时段跑，界面上直接展示人话。
	ProfitSchedule string `json:"profitSchedule"`
	ScheduleState  string `json:"scheduleState"`
	WorkerID       *int64 `json:"workerId"`
	WorkerName     string `json:"workerName"`
	DispatchNote   string `json:"dispatchNote"` // 当前卡在哪个环节，直接给界面显示
	// ClubGold 是这台机器人在当前投放俱乐部里的积分（kbedm.tbl_Account.sm_club_gold / sm_club_gold2）。
	ClubGold *int64 `json:"clubGold"`
	// 性格：personality=机器人单独设置（空表示跟随策略）；StrategyPersonality=绑定策略默认；
	// EffectivePersonality=实际生效值（robot 覆盖优先，否则策略默认）。
	Personality          string `json:"personality"`
	StrategyPersonality  string `json:"strategyPersonality"`
	EffectivePersonality string `json:"effectivePersonality"`
}

type deployHistory struct {
	Sessions     int        `json:"sessions"`
	Rounds       int        `json:"rounds"`
	Net          int64      `json:"net"`
	Since        *time.Time `json:"since"`
	LastActiveAt *time.Time `json:"lastActiveAt"`
}

type deployClubDetail struct {
	Club       deployClubItem    `json:"club"`
	Groups     []deployGroupItem `json:"groups"`
	Robots     []deployRobotItem `json:"robots"`
	Strategies []deployStrategy  `json:"strategies"`
	History    deployHistory     `json:"history"`
}

type deployStrategy struct {
	ID         string `json:"id"`
	Name       string `json:"name"`
	RobotCount int    `json:"robotCount"`
}

type deployLookup struct {
	ClubID     string `json:"clubId"`
	Name       string `json:"name"`
	InviteCode string `json:"inviteCode"`
	Status     string `json:"status"`
	RobotQuota int    `json:"robotQuota"`
	RobotCount int    `json:"robotCount"`
	MaxPerRoom int    `json:"maxPerRoom"`
	Remaining  int    `json:"remaining"`
	// 联盟层级：投放界面按「联盟 → 俱乐部」树形展开。没有联盟的俱乐部 unionId 为空。
	UnionID   string `json:"unionId"`
	UnionName string `json:"unionName"`
}

// deployClubOption 是「选择俱乐部」下拉里的一项。
// 只列游戏库里邀请码可用（status=used）的俱乐部 —— 没码的俱乐部投放时也定位不到。
type deployClubOption struct {
	ClubID     string `json:"clubId"`
	Name       string `json:"name"`
	InviteCode string `json:"inviteCode"`
	Status     string `json:"status"`
	RobotQuota int    `json:"robotQuota"`
	RobotCount int    `json:"robotCount"`
	Remaining  int    `json:"remaining"`
	// 联盟层级：投放界面按「联盟 → 俱乐部」树形展开；没有联盟的俱乐部 unionId 为空。
	UnionID   string `json:"unionId"`
	UnionName string `json:"unionName"`
}

type deployRequest struct {
	InviteCode     string               `json:"inviteCode"`
	RobotIDs       []int64              `json:"robotIds"`
	GroupIDs       []int64              `json:"groupIds"`
	StrategyID     int64                `json:"strategyId"`
	ProfitMode     string               `json:"profitMode"`
	ProfitTarget   int64                `json:"profitTarget"`
	PeriodStart    string               `json:"periodStart"`
	PeriodEnd      string               `json:"periodEnd"`
	ProfitSchedule []profitScheduleItem `json:"profitSchedule"`
	// RoomPi 是这批机器人只进的底皮档位（逗号分隔），空串表示不限。
	RoomPi string `json:"roomPi"`
}

func (s *Server) registerAutomationDeployRoutes() {
	s.mux.Handle("GET /api/automation/deploy/clubs", s.authorized("automation.deploy.view", false, s.handleListDeployClubs))
	s.mux.Handle("GET /api/automation/deploy/clubs/{clubId}", s.authorized("automation.deploy.view", false, s.handleGetDeployClub))
	s.mux.Handle("GET /api/automation/deploy/lookup", s.authorized("automation.deploy.manage", false, s.handleLookupDeployClub))
	// 投放弹窗的「选择俱乐部」下拉：按名称/编号/邀请码搜索游戏库里有可用邀请码的俱乐部。
	s.mux.Handle("GET /api/automation/deploy/club-options", s.authorized("automation.deploy.manage", false, s.handleListDeployClubOptions))
	s.mux.Handle("GET /api/automation/deploy/club-tree", s.authorized("automation.deploy.manage", false, s.handleDeployClubTree))
	s.mux.Handle("POST /api/automation/deploy", s.authorized("automation.deploy.manage", true, s.handleDeployByInvite))
	s.mux.Handle("POST /api/automation/robots/{id}/join", s.authorized("automation.deploy.manage", true, s.handleJoinAutomationRobot))
	s.mux.Handle("POST /api/automation/deploy/clubs/{clubId}/dispatch", s.authorized("automation.deploy.manage", true, s.handleDispatchAutomationClub))
}

// deployDispatchNote 把「投放之后还差哪一步」翻成一句话，直接给界面显示。
func deployDispatchNote(item deployRobotItem) string {
	switch {
	case item.JoinStatus == "pending":
		return "等待加入俱乐部"
	case item.JoinStatus == "failed":
		return "加入俱乐部失败，可重试"
	case item.JoinStatus == "unassigned" || item.JoinStatus == "":
		return "未投放"
	case !item.Enabled:
		return "已停用，不参与调度"
	case item.JoinStatus == "joined" && item.WorkerID == nil && item.ScheduleState == "released":
		return "不在周计划时段，已让出 Worker"
	case item.WorkerID == nil:
		return "等待分配 Worker"
	default:
		return "已分配 Worker"
	}
}

// assignAutomationWorkers 给俱乐部里「已入会 + 已启用 + 还没挂节点」的机器人分配 Worker。
// 只挑在线（租约有效）、没排空、还有容量的节点，按剩余容量从多到少填。
// 返回 (本次分配台数, 仍等待台数, error)。
func (s *Server) assignAutomationWorkers(ctx context.Context, clubID string) (int, int, error) {
	type workerSlot struct {
		id   int64
		free int
	}
	rows, err := s.db.QueryContext(ctx, `SELECT w.id, w.max_robots - w.robot_count
FROM mgr_automation_worker w
WHERE `+automationWorkerOnlineSQL+`
  AND w.robot_count < w.max_robots
ORDER BY (w.max_robots - w.robot_count) DESC, w.id`)
	if err != nil {
		return 0, 0, err
	}
	slots := []*workerSlot{}
	for rows.Next() {
		slot := &workerSlot{}
		if err := rows.Scan(&slot.id, &slot.free); err != nil {
			rows.Close()
			return 0, 0, err
		}
		if slot.free > 0 {
			slots = append(slots, slot)
		}
	}
	rows.Close()
	if err := rows.Err(); err != nil {
		return 0, 0, err
	}

	type waitingRobot struct {
		id         int64
		account    string
		terminalNo string
	}
	pending, err := s.db.QueryContext(ctx, `SELECT id, account, terminal_no FROM mgr_automation_robot
WHERE club_id = ? AND worker_id IS NULL AND enabled = 1 AND join_status = 'joined'
  AND COALESCE(schedule_state, '') <> 'released'
ORDER BY id`, clubID)
	if err != nil {
		return 0, 0, err
	}
	waiting := []waitingRobot{}
	for pending.Next() {
		var item waitingRobot
		if err := pending.Scan(&item.id, &item.account, &item.terminalNo); err != nil {
			pending.Close()
			return 0, 0, err
		}
		waiting = append(waiting, item)
	}
	pending.Close()
	if err := pending.Err(); err != nil {
		return 0, 0, err
	}
	if len(waiting) == 0 {
		return 0, 0, s.refreshAutomationWorkerLoad(ctx)
	}

	assigned := 0
	slotIndex := 0
	for _, robot := range waiting {
		for slotIndex < len(slots) && slots[slotIndex].free <= 0 {
			slotIndex++
		}
		if slotIndex >= len(slots) {
			break
		}
		slot := slots[slotIndex]
		result, err := s.db.ExecContext(ctx, `UPDATE mgr_automation_robot
SET worker_id = ?, status = 'idle', desired_status = 'running', schedule_state = '', last_error = '', last_heartbeat = NOW()
WHERE id = ? AND worker_id IS NULL`, slot.id, robot.id)
		if err != nil {
			return assigned, len(waiting) - assigned, err
		}
		if affected, _ := result.RowsAffected(); affected == 0 {
			continue // 被别的节点先抢走了（心跳/巡检也会分配）
		}
		slot.free--
		assigned++
		recordWorkerEvent(ctx, s.db, slot.id, workerEventRobotAssigned, robot.id, robot.terminalNo, map[string]any{
			"account":    robot.account,
			"terminalNo": robot.terminalNo,
			"clubId":     clubID,
			"message":    "分配账号 " + robot.account + "（投放时自动分配）",
		})
	}
	if assigned > 0 {
		if err := s.refreshAutomationWorkerLoad(ctx); err != nil {
			return assigned, len(waiting) - assigned, err
		}
	}
	return assigned, len(waiting) - assigned, nil
}

// refreshAutomationWorkerLoad 用机器人表重算每个节点的 robot_count，避免加减法漂移。
func (s *Server) refreshAutomationWorkerLoad(ctx context.Context) error {
	refreshWorkerLoad(ctx, s.db)
	return nil
}

func (s *Server) countOnlineWorkers(ctx context.Context) int {
	var count int
	if err := s.db.QueryRowContext(ctx, `SELECT COUNT(*) FROM mgr_automation_worker w
WHERE `+automationWorkerOnlineSQL).Scan(&count); err != nil {
		return 0
	}
	return count
}

// handleDispatchAutomationClub 手动触发一次节点分配（页面上的「重新分配」按钮）。
func (s *Server) handleDispatchAutomationClub(w http.ResponseWriter, r *http.Request, p principal) {
	clubID := r.PathValue("clubId")
	scope, err := s.automationScope(r.Context(), p)
	if err != nil {
		writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取数据范围失败")
		return
	}
	if !s.automationClubOrError(w, r, scope, clubID) {
		return
	}
	assigned, waiting, err := s.assignAutomationWorkers(r.Context(), clubID)
	if err != nil {
		s.logger.Error("dispatch automation club", "error", err, "clubId", clubID)
		writeError(w, http.StatusInternalServerError, "DISPATCH_ERROR", "分配 Worker 失败")
		return
	}
	online := s.countOnlineWorkers(r.Context())
	message := ""
	switch {
	case assigned > 0:
		message = fmt.Sprintf("已给 %d 台机器人分配 Worker", assigned)
	case waiting == 0:
		message = "所有机器人都有 Worker 了"
	case online == 0:
		message = fmt.Sprintf("当前没有在线 Worker 节点，%d 台机器人等待分配", waiting)
	default:
		message = fmt.Sprintf("%d 台机器人等待分配，在线节点容量已满", waiting)
	}
	s.audit(r.Context(), &p, "automation.deploy.dispatch", "automation_club", clubID, nil, nil,
		map[string]any{"assigned": assigned, "waiting": waiting, "workersOnline": online}, 0, message, clientIP(r))
	writeData(w, http.StatusOK, map[string]any{
		"assigned": assigned, "waiting": waiting, "workersOnline": online, "message": message,
	})
}

func (s *Server) handleListDeployClubs(w http.ResponseWriter, r *http.Request, p principal) {
	scope, err := s.automationScope(r.Context(), p)
	if err != nil {
		writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取数据范围失败")
		return
	}
	keyword := strings.TrimSpace(r.URL.Query().Get("keyword"))
	scopeSQL, scopeArgs := scopeClause("c.club_id", scope)
	conditions := []string{scopeSQL, "r.club_id <> ''"}
	args := append([]any{}, scopeArgs...)
	if keyword != "" {
		conditions = append(conditions, "(c.club_id LIKE ? OR c.name LIKE ? OR c.invite_code LIKE ?)")
		like := "%" + keyword + "%"
		args = append(args, like, like, like)
	}
	rows, err := s.db.QueryContext(r.Context(), `SELECT
c.club_id, c.name, c.invite_code, c.status, c.robot_quota, c.max_per_room,
COUNT(r.id),
COALESCE(SUM(r.enabled = 1), 0),
COALESCE(SUM(r.room_id IS NOT NULL), 0),
COUNT(DISTINCT r.group_id),
COALESCE(SUM(r.join_status = 'joined'), 0),
COALESCE(SUM(r.join_status = 'pending'), 0),
COALESCE(SUM(r.join_status = 'failed'), 0),
COALESCE(SUM(r.today_rounds), 0),
COALESCE(SUM(r.today_net), 0),
MIN(r.joined_at),
COALESCE(SUM(r.worker_id IS NOT NULL), 0),
COALESCE(SUM(r.join_status = 'joined' AND r.worker_id IS NULL AND r.enabled = 1
  AND COALESCE(r.schedule_state, '') <> 'released'), 0),
(SELECT COUNT(*) FROM mgr_automation_worker w WHERE `+automationWorkerOnlineSQL+`)
FROM mgr_automation_club c
JOIN mgr_automation_robot r ON r.club_id = c.club_id
WHERE `+strings.Join(conditions, " AND ")+`
GROUP BY c.club_id, c.name, c.invite_code, c.status, c.robot_quota, c.max_per_room
ORDER BY COUNT(r.id) DESC, c.club_id`, args...)
	if err != nil {
		s.logger.Error("list deploy clubs", "error", err)
		writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取已投放俱乐部失败")
		return
	}
	defer rows.Close()
	items := []deployClubItem{}
	for rows.Next() {
		var item deployClubItem
		var since sql.NullTime
		if err := rows.Scan(&item.ClubID, &item.Name, &item.InviteCode, &item.Status, &item.RobotQuota, &item.MaxPerRoom,
			&item.RobotCount, &item.EnabledCount, &item.SeatedCount, &item.GroupCount,
			&item.JoinedCount, &item.PendingCount, &item.FailedCount,
			&item.TodayRounds, &item.TodayNet, &since,
			&item.WorkerAssigned, &item.WorkerWaiting, &item.WorkersOnline); err != nil {
			writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取已投放俱乐部失败")
			return
		}
		if since.Valid {
			item.Since = &since.Time
		}
		items = append(items, item)
	}
	writeData(w, http.StatusOK, map[string]any{"items": items})
}

func (s *Server) handleGetDeployClub(w http.ResponseWriter, r *http.Request, p principal) {
	clubID := r.PathValue("clubId")
	scope, err := s.automationScope(r.Context(), p)
	if err != nil {
		writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取数据范围失败")
		return
	}
	if !s.automationClubOrError(w, r, scope, clubID) {
		return
	}
	detail := deployClubDetail{Groups: []deployGroupItem{}, Robots: []deployRobotItem{}, Strategies: []deployStrategy{}}
	var club deployClubItem
	var since sql.NullTime
	err = s.db.QueryRowContext(r.Context(), `SELECT c.club_id, c.name, c.invite_code, c.status, c.robot_quota, c.max_per_room,
(SELECT COUNT(*) FROM mgr_automation_robot r WHERE r.club_id = c.club_id),
(SELECT COUNT(*) FROM mgr_automation_robot r WHERE r.club_id = c.club_id AND r.enabled = 1),
(SELECT COUNT(*) FROM mgr_automation_robot r WHERE r.club_id = c.club_id AND r.room_id IS NOT NULL),
(SELECT COUNT(DISTINCT r.group_id) FROM mgr_automation_robot r WHERE r.club_id = c.club_id),
(SELECT COUNT(*) FROM mgr_automation_robot r WHERE r.club_id = c.club_id AND r.join_status = 'joined'),
(SELECT COUNT(*) FROM mgr_automation_robot r WHERE r.club_id = c.club_id AND r.join_status = 'pending'),
(SELECT COUNT(*) FROM mgr_automation_robot r WHERE r.club_id = c.club_id AND r.join_status = 'failed'),
(SELECT COALESCE(SUM(r.today_rounds), 0) FROM mgr_automation_robot r WHERE r.club_id = c.club_id),
(SELECT COALESCE(SUM(r.today_net), 0) FROM mgr_automation_robot r WHERE r.club_id = c.club_id),
(SELECT MIN(r.joined_at) FROM mgr_automation_robot r WHERE r.club_id = c.club_id),
(SELECT COUNT(*) FROM mgr_automation_robot r WHERE r.club_id = c.club_id AND r.worker_id IS NOT NULL),
(SELECT COUNT(*) FROM mgr_automation_robot r WHERE r.club_id = c.club_id AND r.join_status = 'joined' AND r.worker_id IS NULL AND r.enabled = 1
  AND COALESCE(r.schedule_state, '') <> 'released'),
(SELECT COUNT(*) FROM mgr_automation_worker w WHERE `+automationWorkerOnlineSQL+`)
FROM mgr_automation_club c WHERE c.club_id = ?`, clubID).
		Scan(&club.ClubID, &club.Name, &club.InviteCode, &club.Status, &club.RobotQuota, &club.MaxPerRoom,
			&club.RobotCount, &club.EnabledCount, &club.SeatedCount, &club.GroupCount,
			&club.JoinedCount, &club.PendingCount, &club.FailedCount,
			&club.TodayRounds, &club.TodayNet, &since,
			&club.WorkerAssigned, &club.WorkerWaiting, &club.WorkersOnline)
	if errors.Is(err, sql.ErrNoRows) {
		writeError(w, http.StatusNotFound, "CLUB_NOT_FOUND", "没有找到这个自动化俱乐部")
		return
	}
	if err != nil {
		s.logger.Error("get deploy club", "error", err)
		writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取俱乐部投放详情失败")
		return
	}
	if since.Valid {
		club.Since = &since.Time
	}
	detail.Club = club

	if err := s.queryDeployGroups(r.Context(), clubID, &detail); err != nil {
		writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取俱乐部机器人组失败")
		return
	}
	if err := s.queryDeployRobots(r.Context(), clubID, &detail); err != nil {
		writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取俱乐部机器人失败")
		return
	}
	if err := s.queryDeployHistory(r.Context(), clubID, &detail); err != nil {
		writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取投放历史失败")
		return
	}
	writeData(w, http.StatusOK, detail)
}

func (s *Server) queryDeployGroups(ctx context.Context, clubID string, detail *deployClubDetail) error {
	rows, err := s.db.QueryContext(ctx, `SELECT g.id, g.name, COALESCE(st.name, ''), g.default_intelligence,
g.profit_mode, g.profit_target,
COUNT(r.id), COALESCE(SUM(r.room_id IS NOT NULL), 0),
COALESCE(SUM(r.today_rounds), 0), COALESCE(SUM(r.today_net), 0)
FROM mgr_automation_group g
JOIN mgr_automation_robot r ON r.group_id = g.id AND r.club_id = ?
LEFT JOIN mgr_automation_strategy st ON st.id = g.strategy_id
GROUP BY g.id, g.name, st.name, g.default_intelligence, g.profit_mode, g.profit_target
ORDER BY COUNT(r.id) DESC, g.id`, clubID)
	if err != nil {
		return err
	}
	defer rows.Close()
	for rows.Next() {
		var item deployGroupItem
		if err := rows.Scan(&item.ID, &item.Name, &item.StrategyName, &item.DefaultIntensity,
			&item.ProfitMode, &item.ProfitTarget, &item.RobotCount, &item.SeatedCount,
			&item.TodayRounds, &item.TodayNet); err != nil {
			return err
		}
		detail.Groups = append(detail.Groups, item)
	}
	return rows.Err()
}

func (s *Server) queryDeployRobots(ctx context.Context, clubID string, detail *deployClubDetail) error {
	rows, err := s.db.QueryContext(ctx, `SELECT r.id, r.terminal_no, r.account, r.nickname, r.avatar,
COALESCE(g.name, ''), COALESCE(rs.name, gs.name, ''),
COALESCE(NULLIF(r.intelligence, 0), g.default_intelligence, 0),
r.room_id, r.seat_no, r.status, r.enabled, r.join_status, r.invite_code, r.joined_at, r.last_error,
r.today_rounds, r.today_net, r.period_net, r.buyin, r.room_pi,
r.personality, COALESCE(rs.config_json, gs.config_json, ''),
r.profit_schedule, r.schedule_state,
r.worker_id, COALESCE(w.node_code, '')
FROM mgr_automation_robot r
LEFT JOIN mgr_automation_group g ON g.id = r.group_id
LEFT JOIN mgr_automation_strategy rs ON rs.id = r.strategy_id
LEFT JOIN mgr_automation_strategy gs ON gs.id = g.strategy_id
LEFT JOIN mgr_automation_worker w ON w.id = r.worker_id
WHERE r.club_id = ?
ORDER BY r.id`, clubID)
	if err != nil {
		return err
	}
	defer rows.Close()
	strategyCount := map[string]*deployStrategy{}
	order := []string{}
	for rows.Next() {
		var item deployRobotItem
		var roomID sql.NullInt64
		var joinedAt sql.NullTime
		var workerID sql.NullInt64
		var robotPersonality, strategyConfigRaw string
		if err := rows.Scan(&item.ID, &item.TerminalNo, &item.Account, &item.Nickname, &item.Avatar,
			&item.GroupName, &item.StrategyName, &item.Intelligence,
			&roomID, &item.SeatNo, &item.Status, &item.Enabled, &item.JoinStatus, &item.InviteCode, &joinedAt, &item.LastError,
			&item.TodayRounds, &item.TodayNet, &item.PeriodNet, &item.Buyin, &item.RoomPi,
			&robotPersonality, &strategyConfigRaw,
			&item.ProfitSchedule, &item.ScheduleState,
			&workerID, &item.WorkerName); err != nil {
			return err
		}
		item.Personality = strings.TrimSpace(robotPersonality)
		item.StrategyPersonality = strategyPersonalityFromConfig(strategyConfigRaw)
		if item.Personality != "" {
			item.EffectivePersonality = item.Personality
		} else {
			item.EffectivePersonality = item.StrategyPersonality
		}
		if workerID.Valid {
			value := workerID.Int64
			item.WorkerID = &value
		}
		item.DispatchNote = deployDispatchNote(item)
		if roomID.Valid {
			value := roomID.Int64
			item.RoomID = &value
		}
		if joinedAt.Valid {
			value := joinedAt.Time
			item.JoinedAt = &value
		}
		detail.Robots = append(detail.Robots, item)
		name := strings.TrimSpace(item.StrategyName)
		if name == "" {
			name = "未绑定策略"
		}
		if existing, found := strategyCount[name]; found {
			existing.RobotCount++
		} else {
			strategyCount[name] = &deployStrategy{ID: name, Name: name, RobotCount: 1}
			order = append(order, name)
		}
	}
	if err := rows.Err(); err != nil {
		return err
	}
	_ = rows.Close()
	// 机器人在当前俱乐部的积分（用于投放详情展示 + 单台/批量上下分）。
	if len(detail.Robots) > 0 {
		ids := make([]int64, 0, len(detail.Robots))
		for _, robot := range detail.Robots {
			ids = append(ids, robot.ID)
		}
		if targets, goldErr := s.loadRobotClubGoldTargets(ctx, ids, clubID); goldErr == nil {
			byID := make(map[int64]robotClubGoldTarget, len(targets))
			for _, target := range targets {
				byID[target.robotID] = target
			}
			for i := range detail.Robots {
				if target, ok := byID[detail.Robots[i].ID]; ok && target.hasCurrent {
					value := target.current
					detail.Robots[i].ClubGold = &value
				}
			}
		} else if s.logger != nil {
			s.logger.Warn("query deploy robot club gold failed", "clubId", clubID, "error", goldErr)
		}
	}
	sort.Slice(order, func(i, j int) bool {
		return strategyCount[order[i]].RobotCount > strategyCount[order[j]].RobotCount
	})
	for _, name := range order {
		detail.Strategies = append(detail.Strategies, *strategyCount[name])
	}
	return nil
}

func (s *Server) queryDeployHistory(ctx context.Context, clubID string, detail *deployClubDetail) error {
	var sessions, rounds int
	var net int64
	var since, last sql.NullTime
	err := s.db.QueryRowContext(ctx, `SELECT COUNT(*), COALESCE(SUM(rounds), 0), COALESCE(SUM(net_win), 0),
MIN(started_at), MAX(started_at)
FROM mgr_automation_session WHERE club_id = ?`, clubID).Scan(&sessions, &rounds, &net, &since, &last)
	if err != nil {
		return err
	}
	detail.History = deployHistory{Sessions: sessions, Rounds: rounds, Net: net}
	if since.Valid {
		detail.History.Since = &since.Time
	}
	if last.Valid {
		detail.History.LastActiveAt = &last.Time
	}
	return nil
}

// handleListDeployClubOptions 给投放弹窗的「选择俱乐部」用：
// 以游戏库里的可用邀请码为入口倒查俱乐部（俱乐部表近百万行，不能整表列出来），
// 关键词匹配邀请码 / 俱乐部编号 / 俱乐部名称，只返回有投放权限的。
func (s *Server) handleListDeployClubOptions(w http.ResponseWriter, r *http.Request, p principal) {
	keyword := strings.TrimSpace(r.URL.Query().Get("keyword"))
	limit := agentDefaultLimit
	if value, err := strconv.Atoi(r.URL.Query().Get("limit")); err == nil && value > 0 {
		limit = clampInt(value, 1, 300, agentDefaultLimit)
	}
	scope, err := s.automationScope(r.Context(), p)
	if err != nil {
		writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取数据范围失败")
		return
	}
	like := "%" + keyword + "%"
	// 先按邀请码分支筛（used 的码只有几十条），再回俱乐部表取名称，避免扫百万行。
	rows, err := s.db.QueryContext(r.Context(), `SELECT i.invite_code, i.club_guuid, COALESCE(c.club_name, ''),
COALESCE(c.club_status, ''),
COALESCE(c.union_id, ''),
COALESCE((SELECT NULLIF(ui.union_name, '') FROM kbedm.club_union_info ui
  WHERE ui.union_id = c.union_id AND COALESCE(ui.union_name, '') <> '' LIMIT 1), NULLIF(un.union_name, ''), ''),
COALESCE(m.robot_quota, 0),
(SELECT COUNT(*) FROM mgr_automation_robot rb WHERE rb.club_id = i.club_guuid)
FROM kbedm.club_invite_code_info i
LEFT JOIN kbedm.club_guuid_info c ON c.club_guuid = i.club_guuid
LEFT JOIN kbedm.union_guuid_info un ON un.union_guuid = c.union_id
LEFT JOIN mgr_automation_club m ON m.club_id = i.club_guuid
WHERE i.status = 'used' AND COALESCE(i.club_guuid, '') <> ''
  AND (? = '' OR i.invite_code LIKE ? OR i.club_guuid LIKE ? OR c.club_name LIKE ?)
ORDER BY i.id DESC LIMIT ?`, keyword, like, like, like, limit*4)
	if err != nil {
		s.logger.Error("list deploy club options", "error", err, "keyword", keyword)
		writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取俱乐部列表失败")
		return
	}
	defer rows.Close()
	items := make([]deployClubOption, 0, limit)
	seen := map[string]bool{}
	for rows.Next() {
		var item deployClubOption
		if err := rows.Scan(&item.InviteCode, &item.ClubID, &item.Name, &item.Status, &item.UnionID, &item.UnionName, &item.RobotQuota, &item.RobotCount); err != nil {
			s.logger.Error("scan deploy club option", "error", err)
			writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取俱乐部列表失败")
			return
		}
		// 同一俱乐部可能有多个代理各自的邀请码，只留最近的一个。
		if seen[item.ClubID] || !scope.Allows(item.ClubID) {
			continue
		}
		seen[item.ClubID] = true
		if strings.TrimSpace(item.Name) == "" {
			item.Name = item.ClubID
		}
		if item.RobotQuota > 0 {
			item.Remaining = max(0, item.RobotQuota-item.RobotCount)
		}
		items = append(items, item)
		if len(items) >= limit {
			break
		}
	}
	if err := rows.Err(); err != nil {
		s.logger.Error("iterate deploy club options", "error", err)
	}
	// 排查用：返回了多少个俱乐部 / 关键词 / 数据范围命中情况
	s.logger.Info("deploy club options", "count", len(items), "keyword", keyword, "limit", limit)
	writeData(w, http.StatusOK, map[string]any{"items": items})
}

func (s *Server) handleLookupDeployClub(w http.ResponseWriter, r *http.Request, p principal) {
	code := strings.TrimSpace(r.URL.Query().Get("inviteCode"))
	if !isSixDigitCode(code) {
		writeError(w, http.StatusBadRequest, "INVALID_INVITE_CODE", "邀请码必须是 6 位数字")
		return
	}
	scope, err := s.automationScope(r.Context(), p)
	if err != nil {
		writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取数据范围失败")
		return
	}
	clubID, message, err := s.resolveDeployClub(r.Context(), code)
	if err != nil {
		s.logger.Error("lookup deploy club", "error", err, "inviteCode", code)
		writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "按邀请码查询俱乐部失败")
		return
	}
	if message != "" {
		writeError(w, http.StatusNotFound, "CLUB_NOT_FOUND", message)
		return
	}
	if !scope.Allows(clubID) {
		writeError(w, http.StatusForbidden, "FORBIDDEN", "没有这个俱乐部的投放权限")
		return
	}
	var item deployLookup
	err = s.db.QueryRowContext(r.Context(), `SELECT c.club_id, c.name, c.status, c.robot_quota, c.max_per_room,
(SELECT COUNT(*) FROM mgr_automation_robot r WHERE r.club_id = c.club_id)
FROM mgr_automation_club c WHERE c.club_id = ?`, clubID).
		Scan(&item.ClubID, &item.Name, &item.Status, &item.RobotQuota, &item.MaxPerRoom, &item.RobotCount)
	if err != nil {
		s.logger.Error("lookup deploy club row", "error", err, "clubId", clubID)
		writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "按邀请码查询俱乐部失败")
		return
	}
	item.InviteCode = code
	if item.RobotQuota > 0 {
		item.Remaining = max(0, item.RobotQuota-item.RobotCount)
	}
	writeData(w, http.StatusOK, item)
}

// resolveDeployClub 把玩家在游戏里看到的「俱乐部邀请码」解析成俱乐部 ID。
// 游戏库 club_invite_code_info 才是真实码（每个码带归属代理），解析成功后顺手登记进
// mgr_automation_club，投放配置与统计仍然落在后台表里。游戏库查不到时回退到后台自配的码。
func (s *Server) resolveDeployClub(ctx context.Context, code string) (string, string, error) {
	invite, err := s.gameClubByInviteCode(ctx, code)
	if err != nil {
		return "", "", err
	}
	if invite == nil {
		return s.automationClubByInviteCode(ctx, code)
	}
	switch {
	case strings.TrimSpace(invite.ClubID) == "":
		return "", "这个邀请码还没有被俱乐部使用，请让俱乐部重新生成邀请码", nil
	case invite.CodeStatus != "used":
		return "", "这个邀请码已失效，请让俱乐部重新生成邀请码", nil
	case invite.ClubStatus != "" && invite.ClubStatus != "used":
		return "", "这个邀请码所属的俱乐部已解散或不可用", nil
	}
	name := strings.TrimSpace(invite.ClubName)
	if name == "" {
		name = invite.ClubID
	}
	if err := s.ensureAutomationClub(ctx, invite.ClubID, name, code); err != nil {
		return "", "", err
	}
	return invite.ClubID, "", nil
}

type gameClubInvite struct {
	InviteCode string
	ClubID     string
	ClubName   string
	AgentID    string
	CodeStatus string
	ClubStatus string
}

// gameClubByInviteCode 用游戏里显示的邀请码反查俱乐部：club_invite_code_info → club_guuid_info。
func (s *Server) gameClubByInviteCode(ctx context.Context, code string) (*gameClubInvite, error) {
	var item gameClubInvite
	err := s.db.QueryRowContext(ctx, `SELECT i.invite_code, i.club_guuid, COALESCE(c.club_name, ''),
i.user_guuid, i.status, COALESCE(c.club_status, '')
FROM kbedm.club_invite_code_info i
LEFT JOIN kbedm.club_guuid_info c ON c.club_guuid = i.club_guuid
WHERE i.invite_code = ? LIMIT 1`, code).
		Scan(&item.InviteCode, &item.ClubID, &item.ClubName, &item.AgentID, &item.CodeStatus, &item.ClubStatus)
	if errors.Is(err, sql.ErrNoRows) {
		return nil, nil
	}
	if err != nil {
		return nil, err
	}
	return &item, nil
}

// ensureAutomationClub 把游戏里的俱乐部登记到后台表；已存在时只刷新名称与邀请码，
// 不动投放数量、每房上限、启停这些后台配置。
func (s *Server) ensureAutomationClub(ctx context.Context, clubID, name, inviteCode string) error {
	_, err := s.db.ExecContext(ctx, `INSERT INTO mgr_automation_club
(club_id, name, robot_quota, seat_ratio, max_per_room, invite_code, status, is_demo)
VALUES (?, ?, 20, 50, 2, ?, 'enabled', 0)
ON DUPLICATE KEY UPDATE name = VALUES(name), invite_code = VALUES(invite_code)`, clubID, name, inviteCode)
	return err
}

func (s *Server) handleDeployByInvite(w http.ResponseWriter, r *http.Request, p principal) {
	var input deployRequest
	if !decodeJSON(w, r, &input) {
		return
	}
	code := strings.TrimSpace(input.InviteCode)
	if !isSixDigitCode(code) {
		writeError(w, http.StatusBadRequest, "INVALID_INVITE_CODE", "邀请码必须是 6 位数字")
		return
	}
	scope, err := s.automationScope(r.Context(), p)
	if err != nil {
		writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取数据范围失败")
		return
	}
	clubID, message, err := s.resolveDeployClub(r.Context(), code)
	if err != nil {
		writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "按邀请码查询俱乐部失败")
		return
	}
	if message != "" {
		writeError(w, http.StatusNotFound, "CLUB_NOT_FOUND", message)
		return
	}
	if !scope.Allows(clubID) {
		writeError(w, http.StatusForbidden, "FORBIDDEN", "没有这个俱乐部的投放权限")
		return
	}
	outcome, apiErr := s.performAutomationDeploy(r, clubID, input.RobotIDs, input.GroupIDs, input.StrategyID,
		input.ProfitMode, input.ProfitTarget, input.PeriodStart, input.PeriodEnd, input.ProfitSchedule, input.RoomPi)
	if apiErr != nil {
		writeError(w, apiErr.Status, apiErr.Code, apiErr.Message)
		return
	}
	s.audit(r.Context(), &p, "automation.robot.deploy", "automation_club", clubID, input, nil,
		map[string]any{"count": outcome.Count, "inviteCode": outcome.InviteCode}, 0, outcome.Message, clientIP(r))
	s.startAutomationJoins(clubID, outcome.RobotIDs, outcome.InviteCode)
	// 投放只是把账号放进俱乐部，真正跑起来要挂 Worker；这里先把能分配的分配掉，并把"还差什么"告诉前端。
	_, waiting, dispatchErr := s.assignAutomationWorkers(r.Context(), clubID)
	if dispatchErr != nil {
		s.logger.Error("dispatch after deploy", "error", dispatchErr, "clubId", clubID)
	}
	online := s.countOnlineWorkers(r.Context())
	finalMessage := outcome.Message
	switch {
	case online == 0:
		finalMessage += "；当前没有在线 Worker 节点，入会完成后会停在「等待分配 Worker」"
	case waiting > 0:
		finalMessage += fmt.Sprintf("；还有 %d 台等待分配 Worker（在线节点容量不足）", waiting)
	}
	writeData(w, http.StatusOK, map[string]any{
		"count": outcome.Count, "clubId": clubID, "inviteCode": outcome.InviteCode,
		"joinPending": len(outcome.RobotIDs), "message": finalMessage,
		"workerWaiting": waiting, "workersOnline": online,
	})
}

func (s *Server) automationClubByInviteCode(ctx context.Context, code string) (string, string, error) {
	rows, err := s.db.QueryContext(ctx, "SELECT club_id FROM mgr_automation_club WHERE invite_code = ?", code)
	if err != nil {
		return "", "", err
	}
	defer rows.Close()
	ids := []string{}
	for rows.Next() {
		var id string
		if err := rows.Scan(&id); err != nil {
			return "", "", err
		}
		ids = append(ids, id)
	}
	if err := rows.Err(); err != nil {
		return "", "", err
	}
	if len(ids) == 0 {
		return "", "没有俱乐部使用这个邀请码，请核对后重试", nil
	}
	if len(ids) > 1 {
		return "", "多个俱乐部使用了同一个邀请码，请先到俱乐部接入里改成唯一邀请码", nil
	}
	return ids[0], "", nil
}

// startAutomationJoins 把刚投放的账号自动加入俱乐部：调用游戏服 添加_俱乐部_玩家，
// 成功后 join_status=joined，失败保留原因供页面重试。
func (s *Server) startAutomationJoins(clubID string, robotIDs []int64, inviteCode string) {
	if len(robotIDs) == 0 {
		return
	}
	ids := append([]int64{}, robotIDs...)
	go func() {
		ctx, cancel := context.WithTimeout(context.Background(), 2*time.Minute)
		defer cancel()
		for _, id := range ids {
			s.joinAutomationRobotToClub(ctx, id, clubID, inviteCode)
		}
	}()
}

func (s *Server) joinAutomationRobotToClub(ctx context.Context, robotID int64, clubID, inviteCode string) {
	var account string
	if err := s.db.QueryRowContext(ctx, "SELECT account FROM mgr_automation_robot WHERE id = ?", robotID).Scan(&account); err != nil {
		s.logger.Error("join robot club: read account", "error", err, "robot", robotID)
		return
	}
	if _, err := s.db.ExecContext(ctx, `UPDATE mgr_automation_robot
SET join_status = 'pending', invite_code = ?, joined_at = NULL, last_error = '' WHERE id = ?`, inviteCode, robotID); err != nil {
		s.logger.Error("join robot club: mark pending", "error", err, "robot", robotID)
		return
	}
	result, err := s.callGameCommand(ctx, "添加_俱乐部_玩家", map[string]any{
		"club_id": clubID,
		"user_id": account,
		"context": "automation-join",
	})
	if err != nil {
		s.markAutomationJoinFailed(ctx, robotID, "调用游戏服加入俱乐部失败："+err.Error())
		return
	}
	if result.RetCode != 512 && result.RetCode != 1280 {
		s.markAutomationJoinFailed(ctx, robotID, fmt.Sprintf("游戏服返回 ret_code %d", result.RetCode))
		return
	}
	if _, err := s.db.ExecContext(ctx, `UPDATE mgr_automation_robot
SET join_status = 'joined', joined_at = NOW(), last_error = '' WHERE id = ?`, robotID); err != nil {
		s.logger.Error("join robot club: mark joined", "error", err, "robot", robotID)
		return
	}
	// 入会成功后立刻尝试挂 Worker：没有可用节点时保持"等待分配"，界面能看到卡在哪一步。
	if _, _, err := s.assignAutomationWorkers(ctx, clubID); err != nil {
		s.logger.Error("join robot club: assign worker", "error", err, "robot", robotID)
	}
}

func (s *Server) markAutomationJoinFailed(ctx context.Context, robotID int64, message string) {
	if _, err := s.db.ExecContext(ctx, "UPDATE mgr_automation_robot SET join_status = 'failed', last_error = ? WHERE id = ?", message, robotID); err != nil {
		s.logger.Error("join robot club: mark failed", "error", err, "robot", robotID)
	}
}

func (s *Server) handleJoinAutomationRobot(w http.ResponseWriter, r *http.Request, p principal) {
	id, ok := parsePositivePathID(w, r, "id", "机器人 ID 不正确")
	if !ok {
		return
	}
	var clubID, inviteCode, joinStatus string
	err := s.db.QueryRowContext(r.Context(), "SELECT club_id, invite_code, join_status FROM mgr_automation_robot WHERE id = ?", id).
		Scan(&clubID, &inviteCode, &joinStatus)
	if errors.Is(err, sql.ErrNoRows) {
		writeError(w, http.StatusNotFound, "ROBOT_NOT_FOUND", "没有找到这个机器人")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取机器人失败")
		return
	}
	if clubID == "" {
		writeError(w, http.StatusConflict, "ROBOT_NOT_DEPLOYED", "机器人还没有投放到俱乐部")
		return
	}
	if joinStatus == "joined" {
		writeData(w, http.StatusOK, map[string]any{"message": "机器人已经在俱乐部里", "joinStatus": joinStatus})
		return
	}
	s.joinAutomationRobotToClub(r.Context(), id, clubID, inviteCode)
	var next string
	if err := s.db.QueryRowContext(r.Context(), "SELECT join_status FROM mgr_automation_robot WHERE id = ?", id).Scan(&next); err != nil {
		writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取加入状态失败")
		return
	}
	if next == "joined" {
		writeData(w, http.StatusOK, map[string]any{"message": "已加入俱乐部", "joinStatus": next})
		return
	}
	var lastError string
	_ = s.db.QueryRowContext(r.Context(), "SELECT last_error FROM mgr_automation_robot WHERE id = ?", id).Scan(&lastError)
	writeError(w, http.StatusBadGateway, "JOIN_FAILED", strings.TrimSpace(lastError)+"；请稍后重试或到游戏里手动加入")
}

func joinInt64List(values []int64) string {
	parts := make([]string, 0, len(values))
	for _, value := range values {
		parts = append(parts, strconv.FormatInt(value, 10))
	}
	return strings.Join(parts, ",")
}

// deployTreeNode 投放树的一个节点：联盟 / 盟主 / 代理 / 俱乐部。
type deployTreeNode struct {
	Type       string `json:"type"` // union | leader | agent | club
	ID         string `json:"id"`
	Name       string `json:"name"`
	Subtitle   string `json:"subtitle,omitempty"`
	InviteCode string `json:"inviteCode,omitempty"`
	ClubID     string `json:"clubId,omitempty"`
	Children   int    `json:"children"` // >0 表示还能继续展开
	// 展开下一级用的参数
	UnionID  string `json:"unionId,omitempty"`
	MemberID string `json:"memberId,omitempty"`
}

// handleDeployClubTree 投放弹窗的树形数据。按需逐级查：联盟 → 盟主 → 代理 → 俱乐部。
// level=unions            根：联盟 + 独立俱乐部；带关键词时直接平铺命中的联盟 / 盟主 / 俱乐部
// level=leaders&unionId=  某个联盟下的盟主；unionId=__indep__ 时列「无联盟的俱乐部」本身
// level=agents&unionId=&memberId= 某盟主/代理下的下级代理 + 直挂俱乐部
// level=clubs&unionId=&memberId=  某个成员名下的俱乐部
func (s *Server) handleDeployClubTree(w http.ResponseWriter, r *http.Request, p principal) {
	q := r.URL.Query()
	level := strings.TrimSpace(q.Get("level"))
	if level == "" {
		level = "unions"
	}
	unionID := strings.TrimSpace(q.Get("unionId"))
	memberID := strings.TrimSpace(q.Get("memberId"))
	keyword := strings.TrimSpace(q.Get("keyword"))
	ctx := r.Context()
	items := make([]deployTreeNode, 0, 32)

	switch level {
	case "unions":
		unions, err := s.queryDeployUnionNodes(ctx, keyword)
		if err != nil {
			s.logger.Error("deploy tree unions", "error", err)
			writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取联盟失败")
			return
		}
		items = append(items, unions...)
		if keyword == "" {
			// 独立俱乐部：没有联盟的那些，作为一个可展开的虚拟根（点开再查）。俱乐部表近百万行，
			// 绝大多数是没启用的占位行，不能整表列出来，展开时只取「已启用 + 有可用邀请码」的。
			items = append(items, deployTreeNode{Type: "union", ID: "__indep__", Name: "独立俱乐部（无联盟）", UnionID: "__indep__", Children: 1})
			break
		}
		// 带关键词时按「名称 / 编号 / 邀请码」平铺命中结果：联盟下面还套着盟主和俱乐部，
		// 只按联盟名匹配会让搜俱乐部名或邀请码的人一条都看不到。
		leaders, err := s.queryDeployLeaderNodes(ctx, "", keyword, 50)
		if err != nil {
			s.logger.Error("deploy tree matched leaders", "error", err, "keyword", keyword)
			writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取盟主失败")
			return
		}
		clubs, err := s.queryDeployClubNodes(ctx, keyword, "", "", 50)
		if err != nil {
			s.logger.Error("deploy tree matched clubs", "error", err, "keyword", keyword)
			writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取俱乐部失败")
			return
		}
		items = append(items, leaders...)
		if len(leaders) > 0 {
			// 盟主节点本身就代表他那个俱乐部，同一个俱乐部不用再出一条俱乐部节点。
			picked := make(map[string]bool, len(leaders))
			for _, node := range leaders {
				picked[node.ClubID] = true
			}
			filtered := clubs[:0]
			for _, node := range clubs {
				if !picked[node.ClubID] {
					filtered = append(filtered, node)
				}
			}
			clubs = filtered
		}
		items = append(items, clubs...)

	case "leaders":
		if unionID == "" {
			writeError(w, http.StatusBadRequest, "INVALID_PARAM", "缺少 unionId")
			return
		}
		if unionID == "__indep__" {
			// 独立俱乐部直接列俱乐部本身：这些俱乐部大多没有代理层级（线上一条无联盟的盟主记录都没有），
			// 按「盟主」查永远是空的，展开自然什么都看不到。
			clubs, err := s.queryDeployClubNodes(ctx, keyword, "indep", "", 200)
			if err != nil {
				s.logger.Error("deploy tree indep clubs", "error", err)
				writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取独立俱乐部失败")
				return
			}
			items = append(items, clubs...)
			break
		}
		// 只列「能投放」的节点：必须绑定了俱乐部（才有邀请码）。没绑俱乐部的玩家/空代理不显示。
		leaders, err := s.queryDeployLeaderNodes(ctx, unionID, keyword, 200)
		if err != nil {
			s.logger.Error("deploy tree leaders", "error", err, "unionId", unionID)
			writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取盟主失败")
			return
		}
		items = append(items, leaders...)
		// 补齐：联盟里没有盟主记录、但已有俱乐部（带 used 邀请码）时，直接列俱乐部，
		// 否则「扯旋联盟」这类只有俱乐部的联盟展开会误显示「没有可投放的盟主」。
		clubs, err := s.queryDeployClubNodes(ctx, keyword, "union", unionID, 200)
		if err != nil {
			s.logger.Error("deploy tree union clubs", "error", err, "unionId", unionID)
		} else if len(clubs) > 0 {
			seen := make(map[string]bool, len(leaders))
			for _, node := range leaders {
				seen[node.ClubID] = true
			}
			for _, node := range clubs {
				if node.ClubID != "" && !seen[node.ClubID] {
					items = append(items, node)
				}
			}
		}

	case "agents":
		if memberID == "" {
			writeError(w, http.StatusBadRequest, "INVALID_PARAM", "缺少 memberId")
			return
		}
		rows, err := s.db.QueryContext(ctx, `SELECT m.agent_id, COALESCE(NULLIF(m.name, ''), m.agent_id), COALESCE(m.role, ''),
  COALESCE(m.club_id, ''),
  (SELECT COUNT(*) FROM mgr_agent_reward_member c WHERE c.upper_id = m.agent_id)
FROM mgr_agent_reward_member m
WHERE m.upper_id = ? AND COALESCE(m.club_id, '') <> ''
ORDER BY m.agent_id LIMIT 200`, memberID)
		if err != nil {
			s.logger.Error("deploy tree agents", "error", err, "memberId", memberID)
			writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取下级代理失败")
			return
		}
		defer rows.Close()
		invites := s.loadDeployInviteIndex(ctx)
		for rows.Next() {
			var node deployTreeNode
			var role string
			var children int
			if err := rows.Scan(&node.ID, &node.Name, &role, &node.ClubID, &children); err != nil {
				continue
			}
			node.Type = "agent"
			node.MemberID = node.ID
			node.InviteCode = invites.code(node.ID, node.ClubID)
			node.Subtitle = roleLabel(role)
			node.Children = children
			items = append(items, node)
		}

	case "clubs":
		// 某个成员名下（agent_id = memberID）的俱乐部，带邀请码
		rows, err := s.db.QueryContext(ctx, `SELECT DISTINCT m.club_id,
  COALESCE(c.club_name, ''), COALESCE(c.club_status, '')
FROM mgr_agent_reward_member m
LEFT JOIN kbedm.club_guuid_info c ON c.club_guuid = m.club_id
WHERE m.agent_id = ? AND COALESCE(m.club_id, '') <> ''
ORDER BY c.club_name LIMIT 200`, memberID)
		if err != nil {
			s.logger.Error("deploy tree clubs", "error", err, "memberId", memberID)
			writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取俱乐部失败")
			return
		}
		defer rows.Close()
		invites := s.loadDeployInviteIndex(ctx)
		for rows.Next() {
			var node deployTreeNode
			var status string
			if err := rows.Scan(&node.ID, &node.Name, &status); err != nil {
				continue
			}
			node.Type = "club"
			node.ClubID = node.ID
			node.InviteCode = invites.code(memberID, node.ID)
			if strings.TrimSpace(node.Name) == "" {
				node.Name = node.ID
			}
			items = append(items, node)
		}

	default:
		writeError(w, http.StatusBadRequest, "INVALID_PARAM", "未知的 level")
		return
	}
	s.logger.Info("deploy club tree", "level", level, "unionId", unionID, "memberId", memberID, "keyword", keyword, "count", len(items))
	writeData(w, http.StatusOK, map[string]any{"items": items})
}

// queryDeployUnionNodes 投放树根部的联盟列表（关键词匹配联盟编号 / 名称）。
func (s *Server) queryDeployUnionNodes(ctx context.Context, keyword string) ([]deployTreeNode, error) {
	like := "%" + keyword + "%"
	rows, err := s.db.QueryContext(ctx, `SELECT u.union_id, COALESCE(NULLIF(ui.union_name, ''), u.union_id)
FROM (SELECT DISTINCT union_id FROM kbedm.club_guuid_info WHERE COALESCE(union_id, '') <> '') u
LEFT JOIN (SELECT union_id, MAX(union_name) AS union_name FROM kbedm.club_union_info GROUP BY union_id) ui
  ON ui.union_id = u.union_id
WHERE (? = '' OR u.union_id LIKE ? OR COALESCE(ui.union_name, '') LIKE ?)
ORDER BY u.union_id DESC LIMIT 200`, keyword, like, like)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	nodes := make([]deployTreeNode, 0, 8)
	for rows.Next() {
		var node deployTreeNode
		if err := rows.Scan(&node.ID, &node.Name); err != nil {
			continue
		}
		node.Type = "union"
		node.UnionID = node.ID
		node.Children = 1 // 具体数量展开时才知道
		nodes = append(nodes, node)
	}
	return nodes, rows.Err()
}

// queryDeployLeaderNodes 盟主节点：本身就是可投放的俱乐部（群主拿自己的邀请码就能投）。
// unionID 为空表示不限联盟（根节点搜索用）；关键词同时匹配盟主名/ID、名下俱乐部名和邀请码。
func (s *Server) queryDeployLeaderNodes(ctx context.Context, unionID, keyword string, limit int) ([]deployTreeNode, error) {
	where := "m.role = 'leader' AND COALESCE(m.club_id, '') <> ''"
	args := make([]any, 0, 8)
	if unionID != "" {
		where += " AND m.union_id = ?"
		args = append(args, unionID)
	}
	if keyword != "" {
		// 不能用「相关 EXISTS + 前导通配符」查邀请码：线上 club_invite_code_info 有 90 万行，
		// 每行成员都会退化成一次全表扫描（实测 13.7 秒，超过数据库读超时，整棵树卡在「正在读取联盟…」）。
		// 改成不带相关条件的 IN 子查询，只扫 status='used' 的 150 多条码，10ms 内返回。
		// 俱乐部名称命中不再在这里判断：俱乐部节点自己会按名称命中，同样可直接点选。
		like := "%" + keyword + "%"
		where += ` AND (m.name LIKE ? OR m.agent_id LIKE ?
  OR m.club_id IN (SELECT ki.club_guuid FROM kbedm.club_invite_code_info ki
    WHERE ki.status = 'used' AND ki.invite_code LIKE ?))`
		args = append(args, like, like, like)
	}
	args = append(args, limit)
	// 邀请码不再逐个盟主做相关子查询（user_guuid 没有前导索引，15 个盟主实测 8.5 秒）；
	// 先查盟主本身，再在内存里从 used 码表（约 150 条）匹配。
	rows, err := s.db.QueryContext(ctx, `SELECT m.agent_id, COALESCE(NULLIF(m.name, ''), m.agent_id),
  COALESCE(m.club_id, ''),
  (SELECT COUNT(*) FROM mgr_agent_reward_member c WHERE c.upper_id = m.agent_id),
  (SELECT COUNT(*) FROM mgr_agent_reward_member c WHERE c.upper_id = m.agent_id AND COALESCE(c.club_id, '') <> '')
FROM mgr_agent_reward_member m WHERE `+where+` ORDER BY m.agent_id LIMIT ?`, args...)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	invites := s.loadDeployInviteIndex(ctx)
	nodes := make([]deployTreeNode, 0, 16)
	for rows.Next() {
		var node deployTreeNode
		var childAgents, childClubs int
		if err := rows.Scan(&node.ID, &node.Name, &node.ClubID, &childAgents, &childClubs); err != nil {
			continue
		}
		node.Type = "leader"
		node.MemberID = node.ID
		node.InviteCode = invites.code(node.ID, node.ClubID)
		node.Subtitle = "盟主"
		node.Children = childAgents + childClubs
		nodes = append(nodes, node)
	}
	return nodes, rows.Err()
}

// deployInviteIndex 是所有「已使用」邀请码的内存索引（线上约 150 条）。
// 树的盟主/代理/俱乐部节点都从这里取码，避免逐行对 90 万行的邀请码表做相关子查询。
type deployInviteIndex struct {
	byClub     map[string]string
	byUser     map[string]string
	byUserClub map[string]string
}

func (s *Server) loadDeployInviteIndex(ctx context.Context) deployInviteIndex {
	idx := deployInviteIndex{
		byClub:     make(map[string]string, 256),
		byUser:     make(map[string]string, 256),
		byUserClub: make(map[string]string, 256),
	}
	rows, err := s.db.QueryContext(ctx, `SELECT club_guuid, user_guuid, invite_code
FROM kbedm.club_invite_code_info
WHERE status = 'used' AND COALESCE(club_guuid, '') <> '' AND COALESCE(user_guuid, '') <> ''
ORDER BY id DESC`)
	if err != nil {
		s.logger.Error("deploy invite index", "error", err)
		return idx
	}
	defer rows.Close()
	for rows.Next() {
		var clubID, userID, code string
		if rows.Scan(&clubID, &userID, &code) != nil {
			continue
		}
		if _, ok := idx.byClub[clubID]; !ok {
			idx.byClub[clubID] = code
		}
		if _, ok := idx.byUser[userID]; !ok {
			idx.byUser[userID] = code
		}
		if key := userID + "|" + clubID; idx.byUserClub[key] == "" {
			idx.byUserClub[key] = code
		}
	}
	return idx
}

func (idx deployInviteIndex) code(userID, clubID string) string {
	if userID != "" && clubID != "" {
		if code := idx.byUserClub[userID+"|"+clubID]; code != "" {
			return code
		}
	}
	if clubID != "" {
		if code := idx.byClub[clubID]; code != "" {
			return code
		}
	}
	return idx.byUser[userID]
}

// queryDeployClubNodes 直接按「已启用、有可用邀请码」的俱乐部出节点，一个俱乐部只出一条（取最新的码）。
// scope 为空表示不限；indep 只要没有联盟的；union 只要已入盟的。
// 走邀请码表倒查（used 的码只有几百条），避免扫俱乐部表近百万行。
func (s *Server) queryDeployClubNodes(ctx context.Context, keyword, scope, unionID string, limit int) ([]deployTreeNode, error) {
	like := "%" + keyword + "%"
	filter := ""
	args := []any{}
	switch scope {
	case "indep":
		filter = " AND COALESCE(c.union_id, '') = ''"
	case "union":
		filter = " AND COALESCE(c.union_id, '') <> ''"
	}
	if unionID != "" {
		filter += " AND c.union_id = ?"
		args = append(args, unionID)
	}
	args = append(args, keyword, like, like, like, limit*4)
	rows, err := s.db.QueryContext(ctx, `SELECT i.invite_code, i.club_guuid,
  COALESCE(NULLIF(c.club_name, ''), i.club_guuid),
  COALESCE(c.union_id, ''), COALESCE(cu.union_name, '')
FROM kbedm.club_invite_code_info i
LEFT JOIN kbedm.club_guuid_info c ON c.club_guuid = i.club_guuid
LEFT JOIN kbedm.club_union_info cu ON cu.union_id = c.union_id AND cu.status = 'used'
WHERE i.status = 'used' AND COALESCE(i.club_guuid, '') <> ''
  AND COALESCE(c.club_status, '') = 'used'`+filter+`
  AND (? = '' OR i.invite_code LIKE ? OR i.club_guuid LIKE ? OR c.club_name LIKE ?)
ORDER BY i.id DESC LIMIT ?`, args...)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	nodes := make([]deployTreeNode, 0, limit)
	seen := make(map[string]bool, limit)
	for rows.Next() {
		var code, clubID, name, unionID, unionName string
		if err := rows.Scan(&code, &clubID, &name, &unionID, &unionName); err != nil {
			continue
		}
		if seen[clubID] {
			continue
		}
		seen[clubID] = true
		node := deployTreeNode{Type: "club", ID: clubID, ClubID: clubID, Name: name, InviteCode: code}
		if strings.TrimSpace(unionName) != "" {
			node.Subtitle = unionName + " 联盟"
		} else {
			node.Subtitle = "独立俱乐部"
		}
		nodes = append(nodes, node)
		if len(nodes) >= limit {
			break
		}
	}
	return nodes, rows.Err()
}

func roleLabel(role string) string {
	switch role {
	case "leader":
		return "盟主"
	case "partner":
		return "合伙人"
	case "grand":
		return "总代"
	case "boss":
		return "老板"
	case "agent":
		return "代理"
	default:
		if role == "" {
			return "代理"
		}
		return role
	}
}
