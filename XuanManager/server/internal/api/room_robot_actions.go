package api

import (
	"context"
	"database/sql"
	"errors"
	"fmt"
	"net/http"
	"strconv"
	"strings"
	"time"
)

// 房间维护里的机器人改房指令：只负责把 REDIRECT_TERMINAL 排入机器人所在 Worker 的命令队列。
// 真正的离房时机由节点上的真实客户端掌握：有进行中的牌局时等本局结算，再进入目标房或重新找房。

type roomRobotRedirectRequest struct {
	Action       string `json:"action"`
	TargetRoomID int64  `json:"targetRoomId"`
}

type roomRobotBatchRedirectRequest struct {
	RobotIDs     []int64 `json:"robotIds"`
	Action       string  `json:"action"`
	TargetRoomID int64   `json:"targetRoomId"`
}

type roomRobotRedirectResponse struct {
	Queued        bool   `json:"queued"`
	CommandNo     string `json:"commandNo"`
	Action        string `json:"action"`
	RobotID       int64  `json:"robotId"`
	CurrentRoomID int64  `json:"currentRoomId"`
	TargetRoomID  int64  `json:"targetRoomId"`
	Message       string `json:"message"`
}

type roomRobotBatchRedirectItem struct {
	RobotID       int64  `json:"robotId"`
	OK            bool   `json:"ok"`
	CommandNo     string `json:"commandNo,omitempty"`
	CurrentRoomID int64  `json:"currentRoomId,omitempty"`
	Code          string `json:"code,omitempty"`
	Message       string `json:"message"`
}

type roomRobotBatchRedirectResponse struct {
	Action       string                       `json:"action"`
	TargetRoomID int64                        `json:"targetRoomId"`
	Requested    int                          `json:"requested"`
	Queued       int                          `json:"queued"`
	Failed       int                          `json:"failed"`
	Results      []roomRobotBatchRedirectItem `json:"results"`
}

type roomRobotRedirectFailure struct {
	Status  int
	Code    string
	Message string
}

type roomRobotClubRooms struct {
	ids map[int64]bool
	err error
}

func normalizeRoomRobotRedirectInput(actionInput string, targetRoomID int64) (string, int64, *roomRobotRedirectFailure) {
	action := strings.ToLower(strings.TrimSpace(actionInput))
	if action != "assign" && action != "rematch" {
		return "", 0, &roomRobotRedirectFailure{Status: http.StatusBadRequest, Code: "INVALID_ROBOT_ACTION", Message: "操作类型只能是 assign 或 rematch"}
	}
	if action == "assign" {
		if targetRoomID <= 0 {
			return "", 0, &roomRobotRedirectFailure{Status: http.StatusBadRequest, Code: "INVALID_TARGET_ROOM", Message: "请选择要指派的目标房间"}
		}
		return action, targetRoomID, nil
	}
	return action, 0, nil
}

func (s *Server) handleRedirectRoomRobot(w http.ResponseWriter, r *http.Request, p principal) {
	robotID, ok := parsePositivePathID(w, r, "robotId", "机器人 ID 不正确")
	if !ok {
		return
	}
	var input roomRobotRedirectRequest
	if !decodeJSON(w, r, &input) {
		return
	}
	action, targetRoomID, failure := normalizeRoomRobotRedirectInput(input.Action, input.TargetRoomID)
	if failure != nil {
		writeError(w, failure.Status, failure.Code, failure.Message)
		return
	}
	ctx, cancel := context.WithTimeout(r.Context(), 15*time.Second)
	defer cancel()
	result, failure := s.queueRoomRobotRedirect(ctx, robotID, action, targetRoomID, p, clientIP(r), map[string]*roomRobotClubRooms{})
	if failure != nil {
		writeError(w, failure.Status, failure.Code, failure.Message)
		return
	}
	writeData(w, http.StatusOK, result)
}

func (s *Server) handleRedirectRoomRobotsBatch(w http.ResponseWriter, r *http.Request, p principal) {
	var input roomRobotBatchRedirectRequest
	if !decodeJSON(w, r, &input) {
		return
	}
	action, targetRoomID, failure := normalizeRoomRobotRedirectInput(input.Action, input.TargetRoomID)
	if failure != nil {
		writeError(w, failure.Status, failure.Code, failure.Message)
		return
	}
	if len(input.RobotIDs) == 0 || len(input.RobotIDs) > 200 {
		writeError(w, http.StatusBadRequest, "INVALID_ROBOT_IDS", "请选择 1 到 200 台要调度的机器人")
		return
	}
	ids := make([]int64, 0, len(input.RobotIDs))
	seen := map[int64]bool{}
	for _, robotID := range input.RobotIDs {
		if robotID <= 0 {
			writeError(w, http.StatusBadRequest, "INVALID_ROBOT_ID", "机器人 ID 不正确")
			return
		}
		if !seen[robotID] {
			seen[robotID] = true
			ids = append(ids, robotID)
		}
	}

	ctx, cancel := context.WithTimeout(r.Context(), 30*time.Second)
	defer cancel()
	roomCache := map[string]*roomRobotClubRooms{}
	response := roomRobotBatchRedirectResponse{
		Action: action, TargetRoomID: targetRoomID, Requested: len(ids),
		Results: make([]roomRobotBatchRedirectItem, 0, len(ids)),
	}
	for _, robotID := range ids {
		result, failure := s.queueRoomRobotRedirect(ctx, robotID, action, targetRoomID, p, clientIP(r), roomCache)
		if failure != nil {
			response.Failed++
			response.Results = append(response.Results, roomRobotBatchRedirectItem{
				RobotID: robotID, OK: false, Code: failure.Code, Message: failure.Message,
			})
			continue
		}
		response.Queued++
		response.Results = append(response.Results, roomRobotBatchRedirectItem{
			RobotID: robotID, OK: true, CommandNo: result.CommandNo, CurrentRoomID: result.CurrentRoomID, Message: result.Message,
		})
	}
	writeData(w, http.StatusOK, response)
}

func (s *Server) queueRoomRobotRedirect(ctx context.Context, robotID int64, action string, targetRoomID int64, p principal, ip string, roomCache map[string]*roomRobotClubRooms) (roomRobotRedirectResponse, *roomRobotRedirectFailure) {
	var terminalNo, nickname, clubID, status, desiredStatus, joinStatus string
	var roomID, workerID sql.NullInt64
	var enabled bool
	var workerOnline int
	err := s.db.QueryRowContext(ctx, `SELECT COALESCE(r.terminal_no, ''), COALESCE(r.nickname, ''), COALESCE(r.club_id, ''),
r.room_id, r.worker_id, COALESCE(r.status, ''), r.enabled, COALESCE(r.desired_status, ''), COALESCE(r.join_status, ''),
CASE WHEN r.worker_id IS NOT NULL AND `+automationWorkerOnlineSQL+` THEN 1 ELSE 0 END
FROM mgr_automation_robot r
LEFT JOIN mgr_automation_worker w ON w.id = r.worker_id
WHERE r.id = ?`, robotID).Scan(&terminalNo, &nickname, &clubID, &roomID, &workerID, &status, &enabled, &desiredStatus, &joinStatus, &workerOnline)
	if errors.Is(err, sql.ErrNoRows) {
		return roomRobotRedirectResponse{}, &roomRobotRedirectFailure{Status: http.StatusNotFound, Code: "ROBOT_NOT_FOUND", Message: "没有找到这个机器人终端"}
	}
	if err != nil {
		if s.logger != nil {
			s.logger.Error("read room maintenance robot", "error", err, "robotId", robotID)
		}
		return roomRobotRedirectResponse{}, &roomRobotRedirectFailure{Status: http.StatusInternalServerError, Code: "QUERY_ERROR", Message: "读取机器人信息失败"}
	}
	if !enabled {
		return roomRobotRedirectResponse{}, &roomRobotRedirectFailure{Status: http.StatusConflict, Code: "ROBOT_DISABLED", Message: "该机器人终端已停用，请先启用"}
	}
	if joinStatus != "joined" {
		return roomRobotRedirectResponse{}, &roomRobotRedirectFailure{Status: http.StatusConflict, Code: "ROBOT_NOT_JOINED", Message: "该机器人尚未加入俱乐部，无法指派房间"}
	}
	if !workerID.Valid || workerOnline != 1 {
		return roomRobotRedirectResponse{}, &roomRobotRedirectFailure{Status: http.StatusConflict, Code: "ROBOT_WORKER_OFFLINE", Message: "机器人所在 Worker 当前不在线，指令无法送达"}
	}
	if !roomRobotActionStatusAllowed(status) || desiredStatus == "paused" || desiredStatus == "stopped" || desiredStatus == "draining" {
		return roomRobotRedirectResponse{}, &roomRobotRedirectFailure{Status: http.StatusConflict, Code: "ROBOT_NOT_RUNNING", Message: "机器人当前已暂停或未在运行，请先恢复运行后再操作"}
	}

	displayName := strings.TrimSpace(nickname)
	if displayName == "" {
		displayName = strings.TrimSpace(terminalNo)
	}
	if displayName == "" {
		displayName = fmt.Sprintf("机器人 %d", robotID)
	}
	currentRoomID := int64(0)
	if roomID.Valid {
		currentRoomID = roomID.Int64
	}
	target := int64(0)
	mode := "find"
	message := fmt.Sprintf("已下发退出重找：%s 将在完成当前这一局后离开房间并重新找房", displayName)
	if action == "assign" {
		target = targetRoomID
		if currentRoomID == target {
			return roomRobotRedirectResponse{}, &roomRobotRedirectFailure{Status: http.StatusConflict, Code: "ROBOT_ALREADY_IN_TARGET", Message: fmt.Sprintf("%s 当前已经在这个房间", displayName)}
		}
		club := strings.TrimSpace(clubID)
		if club == "" {
			return roomRobotRedirectResponse{}, &roomRobotRedirectFailure{Status: http.StatusConflict, Code: "ROBOT_WITHOUT_CLUB", Message: "机器人没有可用的所属俱乐部"}
		}
		entry := roomCache[club]
		if entry == nil {
			entry = &roomRobotClubRooms{}
			rooms, roomErr := s.queryClubRooms(ctx, club, "0", "")
			if roomErr != nil {
				entry.err = roomErr
				if s.logger != nil {
					s.logger.Warn("query robot club rooms for redirect failed", "error", roomErr, "clubId", club)
				}
			} else {
				entry.ids = make(map[int64]bool, len(rooms))
				for _, room := range rooms {
					entry.ids[room.RoomID] = true
				}
			}
			roomCache[club] = entry
		}
		if entry.err != nil {
			return roomRobotRedirectResponse{}, &roomRobotRedirectFailure{Status: http.StatusBadGateway, Code: "TARGET_ROOM_LOOKUP_FAILED", Message: "读取机器人所属俱乐部的房间列表失败，请稍后重试"}
		}
		if !entry.ids[target] {
			return roomRobotRedirectResponse{}, &roomRobotRedirectFailure{Status: http.StatusNotFound, Code: "TARGET_ROOM_NOT_FOUND", Message: "目标房间不在机器人所属俱乐部当前可见的房间列表中"}
		}
		mode = "room"
		message = fmt.Sprintf("已下发指派：%s 将在完成当前这一局后离开当前房间并前往房间 %d；到目标房若无位置则继续原自动找房流程", displayName, target)
	} else if currentRoomID <= 0 {
		return roomRobotRedirectResponse{}, &roomRobotRedirectFailure{Status: http.StatusConflict, Code: "ROBOT_NOT_IN_ROOM", Message: "机器人当前不在房间内，无需退出重找"}
	}

	commandNo, err := s.enqueueWorkerCommand(ctx, workerID.Int64, &robotID, "REDIRECT_TERMINAL", map[string]any{
		"mode": mode, "roomId": target,
	}, "", 10*time.Minute, automationOperator(p))
	if err != nil {
		if s.logger != nil {
			s.logger.Error("enqueue robot redirect command", "error", err, "robotId", robotID, "workerId", workerID.Int64)
		}
		return roomRobotRedirectResponse{}, &roomRobotRedirectFailure{Status: http.StatusInternalServerError, Code: "COMMAND_ERROR", Message: "下发机器人改房指令失败，请稍后重试"}
	}
	auditRequest := map[string]any{
		"action": action, "robotId": robotID, "currentRoomId": currentRoomID, "targetRoomId": target,
		"workerId": workerID.Int64, "commandNo": commandNo, "terminalNo": terminalNo,
	}
	s.audit(ctx, &p, "game.room_maintenance.robot_redirect", "automation_robot", strconv.FormatInt(robotID, 10),
		auditRequest, map[string]any{"roomId": currentRoomID, "status": status}, map[string]any{"queued": true, "mode": mode, "targetRoomId": target}, 0, message, ip)
	return roomRobotRedirectResponse{
		Queued: true, CommandNo: commandNo, Action: action, RobotID: robotID,
		CurrentRoomID: currentRoomID, TargetRoomID: target, Message: message,
	}, nil
}

func roomRobotActionStatusAllowed(status string) bool {
	switch strings.ToLower(strings.TrimSpace(status)) {
	case "idle", "entering", "seated", "playing", "shortage":
		return true
	default:
		return false
	}
}
