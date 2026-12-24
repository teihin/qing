package api

import (
	"context"
	"database/sql"
	"encoding/base64"
	"errors"
	"fmt"
	"net/http"
	"net/url"
	"strconv"
	"strings"
	"time"
	"unicode/utf8"
)

type reportRequestPlayerRef struct {
	PlayerID   string `json:"playerId"`
	PlayerName string `json:"playerName"`
}

type reportRequestListItem struct {
	ID                  int64                    `json:"id"`
	RoomID              string                   `json:"roomId"`
	Round               int64                    `json:"round"`
	ReporterID          string                   `json:"reporterId"`
	ReporterName        string                   `json:"reporterName"`
	ReportedPlayerIDs   []string                 `json:"reportedPlayerIds"`
	ReportedPlayers     []reportRequestPlayerRef `json:"reportedPlayers"`
	ReportedPlayerNames []string                 `json:"reportedPlayerNames"`
	Description         string                   `json:"description"`
	CreatedAt           string                   `json:"createdAt"`
}

type reportRequestDetailInfo struct {
	reportRequestListItem
	PlayerCount int `json:"playerCount"`
}

type reportRequestDetail struct {
	Report   reportRequestDetailInfo `json:"report"`
	Room     *roomRecordOverview     `json:"room,omitempty"`
	Players  []roomRecordRoundPlayer `json:"players"`
	Actions  []roomRecordAction      `json:"actions"`
	TextLog  []string                `json:"textLog"`
	RoomName string                  `json:"roomName"`
}

func (s *Server) handleListReportRequests(w http.ResponseWriter, r *http.Request, _ principal) {
	page, size := pageParams(r)
	query := r.URL.Query()
	keyword := strings.TrimSpace(query.Get("keyword"))
	dateFrom := strings.TrimSpace(query.Get("dateFrom"))
	dateTo := strings.TrimSpace(query.Get("dateTo"))
	if len([]rune(keyword)) > 100 {
		writeError(w, http.StatusBadRequest, "INVALID_FILTER", "查询文字不能超过 100 个字符")
		return
	}
	for label, value := range map[string]string{"开始日期": dateFrom, "结束日期": dateTo} {
		if value != "" {
			if _, err := time.Parse("2006-01-02", value); err != nil {
				writeError(w, http.StatusBadRequest, "INVALID_FILTER", label+"格式必须是 YYYY-MM-DD")
				return
			}
		}
	}
	if dateFrom != "" && dateTo != "" && dateFrom > dateTo {
		writeError(w, http.StatusBadRequest, "INVALID_FILTER", "开始日期不能晚于结束日期")
		return
	}
	clauses := []string{"1 = 1"}
	args := []any{}
	if keyword != "" {
		like := "%" + keyword + "%"
		clauses = append(clauses, `(r.room_id = ? OR r.round_no = ? OR r.reporter_id = ? OR r.reporter_name LIKE ? OR r.player_list LIKE ? OR r.description LIKE ?)`)
		args = append(args, keyword, keyword, keyword, like, like, like)
		if resolved := s.resolvePlayerInput(r.Context(), keyword); resolved != "" && resolved != keyword {
			clauses = append(clauses, `(r.reporter_id = ? OR FIND_IN_SET(?, REPLACE(COALESCE(r.player_list, ''), ' ', '')) > 0)`)
			args = append(args, resolved, resolved)
		}
	}
	if dateFrom != "" {
		clauses = append(clauses, "r.date >= ?")
		args = append(args, dateFrom)
	}
	if dateTo != "" {
		clauses = append(clauses, "r.date <= ?")
		args = append(args, dateTo)
	}
	where := strings.Join(clauses, " AND ")

	var total int64
	if err := s.db.QueryRowContext(r.Context(), `SELECT COUNT(*) FROM mgr_report_request r WHERE `+where, args...).Scan(&total); err != nil {
		s.logger.Error("count report requests", "error", err)
		writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取举报申请数量失败")
		return
	}

	queryArgs := append(append([]any{}, args...), size, (page-1)*size)
	rows, err := s.db.QueryContext(r.Context(), `SELECT r.id, r.room_id, r.round_no, r.reporter_id, r.reporter_name,
COALESCE(r.player_list, ''), COALESCE(r.description, ''), COALESCE(r.date, ''), COALESCE(r.time, '')
FROM mgr_report_request r WHERE `+where+` ORDER BY r.id DESC LIMIT ? OFFSET ?`, queryArgs...)
	if err != nil {
		s.logger.Error("list report requests", "error", err)
		writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取举报申请列表失败")
		return
	}
	defer rows.Close()

	items := make([]reportRequestListItem, 0, size)
	for rows.Next() {
		var item reportRequestListItem
		var date, clock, playerListRaw, reportRaw string
		if err := rows.Scan(&item.ID, &item.RoomID, &item.Round, &item.ReporterID, &item.ReporterName,
			&playerListRaw, &reportRaw, &date, &clock); err != nil {
			s.logger.Error("scan report request", "error", err)
			writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取举报申请列表失败")
			return
		}
		item.RoomID = strings.TrimSpace(item.RoomID)
		item.ReporterID = strings.TrimSpace(item.ReporterID)
		item.ReporterName = strings.TrimSpace(item.ReporterName)
		item.CreatedAt = strings.TrimSpace(date + " " + clock)
		item.ReportedPlayerIDs = splitPlayerIDList(playerListRaw)
		item.Description = decodeReportInfo(reportRaw)
		items = append(items, item)
	}
	if err := rows.Err(); err != nil {
		s.logger.Error("iterate report requests", "error", err)
		writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取举报申请列表失败")
		return
	}

	for index := range items {
		names := s.lookupReportPlayerNames(r.Context(), items[index].RoomID, items[index].Round, items[index].ReportedPlayerIDs)
		items[index].ReportedPlayers = make([]reportRequestPlayerRef, 0, len(items[index].ReportedPlayerIDs))
		items[index].ReportedPlayerNames = make([]string, 0, len(items[index].ReportedPlayerIDs))
		for _, id := range items[index].ReportedPlayerIDs {
			name := names[id]
			items[index].ReportedPlayers = append(items[index].ReportedPlayers, reportRequestPlayerRef{PlayerID: id, PlayerName: name})
			if name == "" {
				name = id
			}
			items[index].ReportedPlayerNames = append(items[index].ReportedPlayerNames, name)
		}
	}

	writeData(w, http.StatusOK, map[string]any{
		"items": items, "page": page, "pageSize": size, "total": total,
	})
}

func (s *Server) handleReportRequestDetail(w http.ResponseWriter, r *http.Request, _ principal) {
	id, err := strconv.ParseInt(strings.TrimSpace(r.PathValue("id")), 10, 64)
	if err != nil || id <= 0 {
		writeError(w, http.StatusBadRequest, "INVALID_REPORT_ID", "举报记录编号不正确")
		return
	}
	var item reportRequestListItem
	var date, clock, playerListRaw, reportRaw string
	err = s.db.QueryRowContext(r.Context(), `SELECT id, room_id, round_no, reporter_id, reporter_name,
COALESCE(player_list, ''), COALESCE(description, ''), COALESCE(date, ''), COALESCE(time, '')
FROM mgr_report_request WHERE id = ?`, id).Scan(&item.ID, &item.RoomID, &item.Round, &item.ReporterID, &item.ReporterName,
		&playerListRaw, &reportRaw, &date, &clock)
	if errors.Is(err, sql.ErrNoRows) {
		writeError(w, http.StatusNotFound, "REPORT_NOT_FOUND", "没有找到这条举报记录")
		return
	}
	if err != nil {
		s.logger.Error("query report request detail", "error", err, "id", id)
		writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取举报申请详情失败")
		return
	}
	item.RoomID = strings.TrimSpace(item.RoomID)
	item.ReporterID = strings.TrimSpace(item.ReporterID)
	item.ReporterName = strings.TrimSpace(item.ReporterName)
	item.CreatedAt = strings.TrimSpace(date + " " + clock)
	item.ReportedPlayerIDs = splitPlayerIDList(playerListRaw)
	item.Description = decodeReportInfo(reportRaw)

	players := []roomRecordRoundPlayer{}
	if item.RoomID != "" && item.Round > 0 {
		roundPlayers, roundErr := s.queryRoomRecordRoundPlayers(r, item.RoomID, item.Round)
		if roundErr == nil {
			players = roundPlayers
		} else if !errors.Is(roundErr, sql.ErrNoRows) {
			s.logger.Error("query report round players", "error", roundErr, "roomId", item.RoomID, "round", item.Round)
		}
	}

	actions := []roomRecordAction{}
	if item.RoomID != "" && item.Round > 0 {
		list, actionErr := s.queryRoomRecordActions(r, item.RoomID, item.Round)
		if actionErr != nil {
			s.logger.Error("query report round actions", "error", actionErr, "roomId", item.RoomID, "round", item.Round)
		} else {
			actions = list
		}
	}

	var room *roomRecordOverview
	if item.RoomID != "" {
		if _, overview, roomErr := s.queryRoomRecordPlayers(r, item.RoomID); roomErr == nil {
			copied := overview
			room = &copied
		}
	}

	names := make(map[string]string, len(players))
	for _, player := range players {
		if player.PlayerID != "" {
			names[player.PlayerID] = player.PlayerName
		}
	}
	if len(item.ReportedPlayerIDs) > 0 {
		fallback := s.lookupReportPlayerNames(r.Context(), item.RoomID, item.Round, item.ReportedPlayerIDs)
		for key, value := range fallback {
			if names[key] == "" {
				names[key] = value
			}
		}
	}
	item.ReportedPlayers = make([]reportRequestPlayerRef, 0, len(item.ReportedPlayerIDs))
	item.ReportedPlayerNames = make([]string, 0, len(item.ReportedPlayerIDs))
	for _, playerID := range item.ReportedPlayerIDs {
		name := names[playerID]
		item.ReportedPlayers = append(item.ReportedPlayers, reportRequestPlayerRef{PlayerID: playerID, PlayerName: name})
		if name == "" {
			name = playerID
		}
		item.ReportedPlayerNames = append(item.ReportedPlayerNames, name)
	}

	detail := reportRequestDetailInfo{reportRequestListItem: item, PlayerCount: len(players)}
	roomName := ""
	if room != nil {
		roomName = room.RoomName
	}
	writeData(w, http.StatusOK, reportRequestDetail{
		Report: detail, Room: room, Players: players, Actions: actions,
		TextLog: buildReportTextLog(actions), RoomName: roomName,
	})
}

func splitPlayerIDList(raw string) []string {
	fields := strings.FieldsFunc(raw, func(r rune) bool {
		return r == ',' || r == '，' || r == '|' || r == ';' || r == ' '
	})
	ids := make([]string, 0, len(fields))
	seen := map[string]bool{}
	for _, field := range fields {
		id := strings.TrimSpace(field)
		if id == "" || seen[id] {
			continue
		}
		seen[id] = true
		ids = append(ids, id)
	}
	return ids
}

func decodeReportInfo(raw string) string {
	raw = strings.TrimSpace(raw)
	if raw == "" {
		return ""
	}
	// 客户端使用 btoa(encodeURIComponent(str)) 提交：先 base64，再 URI 解码。
	for _, decoder := range []*base64.Encoding{base64.StdEncoding, base64.RawStdEncoding} {
		decoded, err := decoder.DecodeString(raw)
		if err != nil || len(decoded) == 0 || !utf8.Valid(decoded) {
			continue
		}
		text := string(decoded)
		if strings.Contains(text, "%") {
			if unescaped, unescapeErr := url.QueryUnescape(text); unescapeErr == nil && utf8.ValidString(unescaped) {
				return unescaped
			}
		}
		return text
	}
	return raw
}

func (s *Server) lookupReportPlayerNames(ctx context.Context, roomID string, round int64, ids []string) map[string]string {
	names := map[string]string{}
	if roomID == "" || len(ids) == 0 {
		return names
	}
	if round > 0 {
		rows, err := s.db.QueryContext(ctx, `SELECT user_guuid, user_name FROM kbedm.usr_round_score WHERE roomID = ? AND rounds = ?`, roomID, round)
		if err == nil {
			for rows.Next() {
				var id, name string
				if scanErr := rows.Scan(&id, &name); scanErr == nil {
					names[strings.TrimSpace(id)] = strings.TrimSpace(name)
				}
			}
			rows.Close()
		}
	}
	missing := false
	for _, id := range ids {
		if names[id] == "" {
			missing = true
			break
		}
	}
	if missing {
		rows, err := s.db.QueryContext(ctx, `SELECT user_guuid, user_name FROM kbedm.usr_total_score WHERE roomID = ?`, roomID)
		if err == nil {
			for rows.Next() {
				var id, name string
				if scanErr := rows.Scan(&id, &name); scanErr == nil {
					id = strings.TrimSpace(id)
					if names[id] == "" {
						names[id] = strings.TrimSpace(name)
					}
				}
			}
			rows.Close()
		}
	}
	return names
}

func buildReportTextLog(actions []roomRecordAction) []string {
	lines := make([]string, 0, len(actions)+8)
	currentStage := int64(-1)
	for _, action := range actions {
		if action.Stage != currentStage {
			if len(lines) > 0 {
				lines = append(lines, "")
			}
			currentStage = action.Stage
			lines = append(lines, fmt.Sprintf("【第 %d 轮】", currentStage))
		}
		clock := strings.TrimSpace(action.OccurredAt)
		if parsed, err := time.Parse("2006-01-02 15:04:05", clock); err == nil {
			clock = parsed.Format("15:04:05")
		}
		name := strings.TrimSpace(action.PlayerName)
		if name == "" {
			name = action.PlayerID
		}
		lines = append(lines, fmt.Sprintf("%s  %s（ID %s · %d号位）  %s %d，剩余 %d",
			clock, name, action.PlayerID, action.Seat+1, action.Action, action.ActionScore, action.RemainingScore))
	}
	if len(lines) == 0 {
		return []string{}
	}
	return lines
}
