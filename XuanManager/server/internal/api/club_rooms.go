package api

import (
	"context"
	"database/sql"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"sort"
	"strings"
	"time"
)

// 房间维护：按俱乐部或 V2 联盟只读查询当前客户端可见房间。
// 数据来自 /hall/command 的 查询_俱乐部_房间_信息（Hall.boss 同步返回）。
// 一次返回全部可见房间，不按 page/count 翻页，也禁止使用 is_zip_result=1 的压缩数组。

const (
	roomQueryScopeClub           = "club"
	roomQueryScopeUnion          = "union"
	clubRoomCommand              = "查询_俱乐部_房间_信息"
	clubRoomQueryDefaultCount    = 50
	clubRoomQueryMaxFilterLength = 100
)

var (
	errClubRoomNotFound    = errors.New("club room query: club not found")
	errClubRoomRejected    = errors.New("club room query: rejected")
	errClubRoomBadResponse = errors.New("club room query: bad response")
)

// clubRoomItem 对齐 查询_俱乐部_房间_信息 返回的命名字典字段，保留客户端原拼写。
type clubRoomItem struct {
	RoomID                int64                 `json:"room_id"`
	UnionName             string                `json:"union_name"`
	RoomStatus            string                `json:"room_status"`
	PlayMode              string                `json:"play_mode"`
	SpecialRule           []string              `json:"special_rule"`
	RoundCount            int                   `json:"round_count"`
	GameRound             int                   `json:"game_round"`
	Remark                string                `json:"remark"`
	PlayerAndWatcherCount int                   `json:"player_and_watcher_count"`
	MaxNumber             int                   `json:"max_number"`
	CreateDatetime        string                `json:"create_datetime"`
	CreaterName           string                `json:"creater_name"`
	CreaterGuuid          string                `json:"creater_guuid"`
	ClubGuuid             string                `json:"club_guuid"`
	PlayerList            []string              `json:"player_list"`
	RoomCount             int                   `json:"room_count"`
	RobotCount            int                   `json:"robot_count"`
	Players               []clubRoomParticipant `json:"players"`
}

type clubRoomParticipant struct {
	PlayerID   string `json:"playerId"`
	PlayerName string `json:"playerName"`
	IsRobot    bool   `json:"isRobot"`
	RobotID    int64  `json:"robotId,omitempty"`
	TerminalNo string `json:"terminalNo"`
	Account    string `json:"account"`
	SeatNo     *int   `json:"seatNo"`
	Status     string `json:"status"`
	Rounds     int64  `json:"rounds"`
	NetWin     int64  `json:"netWin"`
}

type clubRoomRobot struct {
	RobotID    int64  `json:"robotId"`
	TerminalNo string `json:"terminalNo"`
	Nickname   string `json:"nickname"`
	Account    string `json:"account"`
	PlayerID   string `json:"playerId"`
	SeatNo     int    `json:"seatNo"`
	Status     string `json:"status"`
	Rounds     int64  `json:"rounds"`
	NetWin     int64  `json:"netWin"`
}

type clubRoomRobotRecord struct {
	RoomID int64
	Robot  clubRoomRobot
}

type clubRoomRoundScore struct {
	RoomID     int64
	PlayerID   string
	PlayerName string
	Rounds     int64
	NetWin     int64
}

type clubRoomTotalScore struct {
	RoomID     int64
	PlayerID   string
	PlayerName string
	SeatNo     *int
}

type roomMaintenanceTarget struct {
	Scope             string `json:"scope"`
	QueryID           string `json:"queryId"`
	ClubID            string `json:"clubId"`
	ClubName          string `json:"clubName"`
	CreatorID         string `json:"creatorId"`
	CreatorName       string `json:"creatorName"`
	CreatorInviteCode string `json:"creatorInviteCode"`
	UnionID           string `json:"unionId"`
	UnionName         string `json:"unionName"`
}

type roomMaintenanceUnionOption struct {
	UnionID       string `json:"unionId"`
	UnionName     string `json:"unionName"`
	OwnerClubID   string `json:"ownerClubId"`
	OwnerClubName string `json:"ownerClubName"`
}

type roomMaintenanceClubOption struct {
	ClubID   string `json:"clubId"`
	ClubName string `json:"clubName"`
}

type roomMaintenanceOptionsResponse struct {
	Unions []roomMaintenanceUnionOption `json:"unions"`
	Clubs  []roomMaintenanceClubOption  `json:"clubs"`
}

type clubRoomQueryResponse struct {
	Available             bool                  `json:"available"`
	Target                roomMaintenanceTarget `json:"target"`
	Rooms                 []clubRoomItem        `json:"rooms"`
	Total                 int                   `json:"total"`
	PlayerAndWatcherCount int                   `json:"playerAndWatcherCount"`
	PlayingCount          int                   `json:"playingCount"`
	ReadyCount            int                   `json:"readyCount"`
	Source                string                `json:"source"`
	Message               string                `json:"message"`
	RefreshedAt           time.Time             `json:"refreshedAt"`
}

type clubRoomQueryParams struct {
	Scope      string
	ID         string
	IsHaveSite string
	Filter01   string
}

func parseClubRoomQueryParams(r *http.Request) (clubRoomQueryParams, error) {
	query := r.URL.Query()
	scope := strings.ToLower(strings.TrimSpace(query.Get("scope")))
	id := strings.TrimSpace(query.Get("id"))
	if scope == "" {
		switch {
		case strings.TrimSpace(query.Get("unionId")) != "":
			scope = roomQueryScopeUnion
		case strings.TrimSpace(query.Get("clubId")) != "":
			scope = roomQueryScopeClub
		default:
			scope = roomQueryScopeClub
		}
	}
	if id == "" {
		if scope == roomQueryScopeUnion {
			id = strings.TrimSpace(query.Get("unionId"))
		} else {
			id = strings.TrimSpace(query.Get("clubId"))
		}
	}

	var err error
	switch scope {
	case roomQueryScopeClub:
		id, err = normalizeClubID(id)
		if err != nil {
			return clubRoomQueryParams{}, err
		}
	case roomQueryScopeUnion:
		id, err = normalizeUnionID(id)
		if err != nil {
			return clubRoomQueryParams{}, err
		}
	default:
		return clubRoomQueryParams{}, errors.New("查询类型只能是俱乐部或联盟")
	}

	isHaveSite := strings.TrimSpace(query.Get("isHaveSite"))
	if isHaveSite == "" {
		isHaveSite = strings.TrimSpace(query.Get("is_have_site"))
	}
	switch isHaveSite {
	case "", "0":
		isHaveSite = "0"
	case "1":
	case "true":
		isHaveSite = "1"
	default:
		return clubRoomQueryParams{}, errors.New("是否只看有空位只能是 0 或 1")
	}

	filter01 := strings.TrimSpace(query.Get("fillter01"))
	if filter01 == "" {
		filter01 = strings.TrimSpace(query.Get("fillter_01"))
	}
	if len([]rune(filter01)) > clubRoomQueryMaxFilterLength {
		return clubRoomQueryParams{}, errors.New("底皮筛选不能超过 100 个字符")
	}

	return clubRoomQueryParams{Scope: scope, ID: id, IsHaveSite: isHaveSite, Filter01: filter01}, nil
}

// resolveActiveUnionOwnerClub 按 V2 联盟数据取 owner 俱乐部；新查询命令不接收 union_id。
func (s *Server) resolveActiveUnionOwnerClub(ctx context.Context, unionID string) (string, string, error) {
	if s.db == nil {
		return "", "", sql.ErrConnDone
	}
	var clubID, unionName string
	err := s.db.QueryRowContext(ctx, `SELECT COALESCE(club_guuid, ''), COALESCE(union_name, '')
FROM kbedm.club_union_info
WHERE union_id = ? AND status = 'used'
LIMIT 1`, unionID).Scan(&clubID, &unionName)
	if err != nil {
		return "", "", err
	}
	clubID = strings.TrimSpace(clubID)
	if clubID == "" {
		return "", "", sql.ErrNoRows
	}
	return clubID, strings.TrimSpace(unionName), nil
}

// handleRoomMaintenanceOptions 返回可直接选择的查询范围：已生效 V2 联盟 + 未加入联盟的启用俱乐部。
func (s *Server) handleRoomMaintenanceOptions(w http.ResponseWriter, r *http.Request, _ principal) {
	ctx, cancel := context.WithTimeout(r.Context(), 8*time.Second)
	defer cancel()
	if s.db == nil {
		writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取查询选项失败")
		return
	}
	unions, err := s.readRoomMaintenanceUnionOptions(ctx)
	if err != nil {
		if s.logger != nil {
			s.logger.Error("read room maintenance union options", "error", err)
		}
		writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取联盟选项失败")
		return
	}
	clubs, err := s.readRoomMaintenanceClubOptions(ctx)
	if err != nil {
		if s.logger != nil {
			s.logger.Error("read room maintenance independent club options", "error", err)
		}
		writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取独立俱乐部选项失败")
		return
	}
	writeData(w, http.StatusOK, roomMaintenanceOptionsResponse{Unions: unions, Clubs: clubs})
}

func (s *Server) readRoomMaintenanceUnionOptions(ctx context.Context) ([]roomMaintenanceUnionOption, error) {
	rows, err := s.db.QueryContext(ctx, `SELECT cu.union_id, COALESCE(cu.union_name, ''), COALESCE(cu.club_guuid, ''),
COALESCE((SELECT c.club_name FROM kbedm.club_guuid_info c
  WHERE c.club_guuid = cu.club_guuid AND c.club_status NOT IN ('init', 'del') ORDER BY c.id DESC LIMIT 1), '')
FROM kbedm.club_union_info cu
WHERE cu.status = 'used' AND TRIM(COALESCE(cu.club_guuid, '')) <> ''
  AND EXISTS (SELECT 1 FROM kbedm.club_guuid_info c2 WHERE c2.club_guuid = cu.club_guuid AND c2.club_status NOT IN ('init', 'del'))
ORDER BY cu.id DESC`)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	options := make([]roomMaintenanceUnionOption, 0, 16)
	seen := map[string]bool{}
	for rows.Next() {
		var item roomMaintenanceUnionOption
		if err := rows.Scan(&item.UnionID, &item.UnionName, &item.OwnerClubID, &item.OwnerClubName); err != nil {
			return nil, err
		}
		item.UnionID = strings.TrimSpace(item.UnionID)
		item.OwnerClubID = strings.TrimSpace(item.OwnerClubID)
		if item.UnionID == "" || item.OwnerClubID == "" || seen[item.UnionID] {
			continue
		}
		seen[item.UnionID] = true
		item.UnionName = strings.TrimSpace(item.UnionName)
		item.OwnerClubName = strings.TrimSpace(item.OwnerClubName)
		options = append(options, item)
	}
	return options, rows.Err()
}

func (s *Server) readRoomMaintenanceClubOptions(ctx context.Context) ([]roomMaintenanceClubOption, error) {
	rows, err := s.db.QueryContext(ctx, `SELECT club_guuid, COALESCE(club_name, '')
FROM kbedm.club_guuid_info
WHERE club_status NOT IN ('init', 'del') AND TRIM(COALESCE(union_id, '')) = ''
ORDER BY id DESC`)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	options := make([]roomMaintenanceClubOption, 0, 32)
	seen := map[string]bool{}
	for rows.Next() {
		var item roomMaintenanceClubOption
		if err := rows.Scan(&item.ClubID, &item.ClubName); err != nil {
			return nil, err
		}
		item.ClubID = strings.TrimSpace(item.ClubID)
		if item.ClubID == "" || seen[item.ClubID] {
			continue
		}
		seen[item.ClubID] = true
		item.ClubName = strings.TrimSpace(item.ClubName)
		options = append(options, item)
	}
	return options, rows.Err()
}

func (s *Server) handleListClubRooms(w http.ResponseWriter, r *http.Request, _ principal) {
	params, err := parseClubRoomQueryParams(r)
	if err != nil {
		writeError(w, http.StatusBadRequest, "INVALID_FILTER", err.Error())
		return
	}

	ctx, cancel := context.WithTimeout(r.Context(), 15*time.Second)
	defer cancel()

	target := roomMaintenanceTarget{Scope: params.Scope, QueryID: params.ID}
	if params.Scope == roomQueryScopeUnion {
		clubID, unionName, resolveErr := s.resolveActiveUnionOwnerClub(ctx, params.ID)
		if errors.Is(resolveErr, sql.ErrNoRows) {
			writeError(w, http.StatusNotFound, "ROOM_UNION_NOT_FOUND", "没有找到已生效的 V2 联盟")
			return
		}
		if resolveErr != nil {
			if s.logger != nil {
				s.logger.Error("resolve V2 union owner club for room maintenance failed", "error", resolveErr, "unionId", params.ID)
			}
			writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取联盟归属俱乐部失败")
			return
		}
		target.ClubID = clubID
		target.UnionID = params.ID
		target.UnionName = unionName
	} else {
		target.ClubID = params.ID
	}

	// 俱乐部名称、创建者、邀请码是展示增强；数据库查询失败时仍返回游戏服房间。
	if s.db != nil {
		infos, lookupErr := s.lookupClubInfo(ctx, []string{target.ClubID})
		if lookupErr != nil {
			if s.logger != nil {
				s.logger.Warn("lookup club metadata for room maintenance failed", "error", lookupErr, "clubId", target.ClubID)
			}
		} else if info, ok := infos[target.ClubID]; ok {
			target.ClubName = info.ClubName
			target.CreatorID = info.OwnerID
			target.CreatorName = info.OwnerName
			target.CreatorInviteCode = info.InviteCode
		}
	}

	rooms, err := s.queryClubRooms(ctx, target.ClubID, params.IsHaveSite, params.Filter01)
	if err != nil {
		switch {
		case errors.Is(err, errClubRoomNotFound):
			if s.logger != nil {
				s.logger.Warn("KB club room query rejected missing club", "error", err, "clubId", target.ClubID)
			}
			writeError(w, http.StatusNotFound, "ROOM_CLUB_NOT_FOUND", "俱乐部不存在或游戏服尚未加载，无法查询房间")
		case errors.Is(err, errClubRoomBadResponse):
			if s.logger != nil {
				s.logger.Warn("decode or validate KB club room list failed", "error", err, "clubId", target.ClubID)
			}
			writeError(w, http.StatusBadGateway, "ROOM_LIST_BAD_RESPONSE", "游戏服务返回的俱乐部房间列表格式不正确")
		case errors.Is(err, errClubRoomRejected):
			if s.logger != nil {
				s.logger.Warn("KB club room query rejected", "error", err, "clubId", target.ClubID)
			}
			writeError(w, http.StatusBadGateway, "ROOM_LIST_REJECTED", "游戏服务拒绝查询俱乐部房间，请稍后重试")
		default:
			if s.logger != nil {
				s.logger.Warn("read KB club room list failed", "error", err, "clubId", target.ClubID)
			}
			writeError(w, http.StatusBadGateway, "ROOM_LIST_UNAVAILABLE", "获取俱乐部房间列表失败，请稍后重试")
		}
		return
	}
	if err := s.attachClubRoomParticipants(ctx, rooms); err != nil {
		if s.logger != nil {
			s.logger.Warn("attach players to KB club room list failed", "error", err, "clubId", target.ClubID)
		}
		writeError(w, http.StatusInternalServerError, "ROOM_ROBOT_QUERY_FAILED", "读取房间玩家与机器人信息失败，请稍后重试")
		return
	}

	if target.UnionName == "" && len(rooms) > 0 {
		target.UnionName = strings.TrimSpace(rooms[0].UnionName)
	}
	peopleCount, playingCount, readyCount := 0, 0, 0
	for _, room := range rooms {
		peopleCount += room.PlayerAndWatcherCount
		switch strings.TrimSpace(room.RoomStatus) {
		case "游戏中":
			playingCount++
		case "准备":
			readyCount++
		}
	}

	writeData(w, http.StatusOK, clubRoomQueryResponse{
		Available:             true,
		Target:                target,
		Rooms:                 rooms,
		Total:                 len(rooms),
		PlayerAndWatcherCount: peopleCount,
		PlayingCount:          playingCount,
		ReadyCount:            readyCount,
		Source:                "kb_club_rooms",
		Message:               "已按接口查询当前俱乐部（含 V2 联盟共享）的可见房间",
		RefreshedAt:           time.Now(),
	})
}

func (s *Server) queryClubRooms(ctx context.Context, clubID, isHaveSite, filter01 string) ([]clubRoomItem, error) {
	result, err := s.callGameCommand(ctx, clubRoomCommand, map[string]any{
		"club_id":       clubID,
		"page":          0,
		"count":         clubRoomQueryDefaultCount,
		"is_have_site":  isHaveSite,
		"fillter_01":    filter01,
		"is_zip_result": "0",
		"context":       gameOperationContext("admin-club-room-list"),
	})
	if err != nil {
		return nil, fmt.Errorf("call club room command: %w", err)
	}
	if result.RetCode == 769 {
		return nil, fmt.Errorf("%w: ret_code %d", errClubRoomNotFound, result.RetCode)
	}
	if result.RetCode != 512 {
		return nil, fmt.Errorf("%w: ret_code %d", errClubRoomRejected, result.RetCode)
	}
	rooms, err := decodeClubRoomListResult(result.RetResult)
	if err != nil {
		return nil, fmt.Errorf("%w: %v", errClubRoomBadResponse, err)
	}
	if err := validateClubRoomList(rooms); err != nil {
		return nil, fmt.Errorf("%w: %v", errClubRoomBadResponse, err)
	}
	return rooms, nil
}

func decodeClubRoomListResult(raw json.RawMessage) ([]clubRoomItem, error) {
	if len(raw) == 0 {
		return nil, errors.New("ret_result 缺失")
	}
	var rooms []clubRoomItem
	if err := json.Unmarshal(raw, &rooms); err != nil {
		return nil, errors.New("ret_result 不是房间字典数组")
	}
	if rooms == nil {
		return nil, errors.New("ret_result 不是房间字典数组")
	}
	return rooms, nil
}

func validateClubRoomList(rooms []clubRoomItem) error {
	expectedRoomCount := -1
	for index := range rooms {
		room := &rooms[index]
		if room.RoomID <= 0 {
			return errors.New("房间号不正确")
		}
		if room.RoundCount < 0 || room.GameRound < 0 || room.PlayerAndWatcherCount < 0 || room.MaxNumber < 0 || room.RoomCount < 0 {
			return errors.New("房间人数、局数或 room_count 不正确")
		}
		if expectedRoomCount < 0 {
			expectedRoomCount = room.RoomCount
		} else if room.RoomCount != expectedRoomCount {
			return errors.New("同一批房间的 room_count 不一致")
		}
		if room.SpecialRule == nil {
			room.SpecialRule = []string{}
		}
		if room.PlayerList == nil {
			room.PlayerList = []string{}
		}
	}
	if expectedRoomCount >= 0 && expectedRoomCount < len(rooms) {
		return errors.New("room_count 小于返回的可见房间数")
	}
	return nil
}

// attachClubRoomParticipants 给当前房间列表补全部参与者与本房累计输赢。
// 在房机器人取 mgr_automation_robot.room_id；玩家名单合并 usr_total_score（含 0 局玩家）与 usr_round_score；
// 所有玩家是否机器人按 mgr_automation_robot.account → third_marketing_info.player_guuid 全量标记。
// 总输赢按 kbedm.usr_round_score 中同房同玩家的已结算逐局 score 求和，正数为赢、负数为输。
func (s *Server) attachClubRoomParticipants(ctx context.Context, rooms []clubRoomItem) error {
	for index := range rooms {
		rooms[index].RobotCount = 0
		rooms[index].Players = []clubRoomParticipant{}
	}
	if s.db == nil || len(rooms) == 0 {
		return nil
	}

	roomIDs := make([]int64, 0, len(rooms))
	seenRoom := map[int64]bool{}
	for _, room := range rooms {
		if room.RoomID > 0 && !seenRoom[room.RoomID] {
			seenRoom[room.RoomID] = true
			roomIDs = append(roomIDs, room.RoomID)
		}
	}
	if len(roomIDs) == 0 {
		return nil
	}
	roomArgs := make([]any, 0, len(roomIDs))
	for _, roomID := range roomIDs {
		roomArgs = append(roomArgs, roomID)
	}

	records, err := s.readClubRoomRobotRecords(ctx, roomIDs, roomArgs)
	if err != nil {
		return err
	}
	robotGuuids := map[string]bool{}
	for _, record := range records {
		if record.Robot.PlayerID != "" {
			robotGuuids[record.Robot.PlayerID] = true
		}
	}
	configured, err := s.readAllRobotGuuids(ctx)
	if err != nil {
		return err
	}
	for _, playerID := range configured {
		robotGuuids[playerID] = true
	}

	roundScores, err := s.readClubRoomRoundScores(ctx, roomIDs, roomArgs)
	if err != nil {
		return err
	}
	totalPlayers, err := s.readClubRoomTotalPlayers(ctx, roomIDs, roomArgs)
	if err != nil {
		return err
	}

	mergeClubRoomParticipants(rooms, records, roundScores, totalPlayers, robotGuuids)
	return nil
}

func (s *Server) readClubRoomRobotRecords(ctx context.Context, roomIDs []int64, roomArgs []any) ([]clubRoomRobotRecord, error) {
	rows, err := s.db.QueryContext(ctx, `SELECT r.id, COALESCE(r.terminal_no, ''), COALESCE(r.nickname, ''), COALESCE(r.account, ''),
r.room_id, COALESCE(r.seat_no, 0), COALESCE(r.status, ''),
COALESCE((SELECT CAST(m.player_guuid AS CHAR) FROM kbedm.third_marketing_info m
  WHERE m.player_wxid = r.account ORDER BY m.id DESC LIMIT 1), '')
FROM mgr_automation_robot r
WHERE r.room_id IN (`+placeholders(len(roomIDs))+`)
ORDER BY r.room_id, r.seat_no, r.id`, roomArgs...)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	records := make([]clubRoomRobotRecord, 0, 16)
	for rows.Next() {
		var record clubRoomRobotRecord
		if err := rows.Scan(&record.Robot.RobotID, &record.Robot.TerminalNo, &record.Robot.Nickname,
			&record.Robot.Account, &record.RoomID, &record.Robot.SeatNo, &record.Robot.Status, &record.Robot.PlayerID); err != nil {
			return nil, err
		}
		record.Robot.TerminalNo = strings.TrimSpace(record.Robot.TerminalNo)
		record.Robot.Nickname = strings.TrimSpace(record.Robot.Nickname)
		record.Robot.Account = strings.TrimSpace(record.Robot.Account)
		record.Robot.PlayerID = strings.TrimSpace(record.Robot.PlayerID)
		record.Robot.Status = strings.TrimSpace(record.Robot.Status)
		records = append(records, record)
	}
	return records, rows.Err()
}

func (s *Server) readAllRobotGuuids(ctx context.Context) ([]string, error) {
	rows, err := s.db.QueryContext(ctx, `SELECT DISTINCT CAST(t.player_guuid AS CHAR)
FROM mgr_automation_robot r
JOIN kbedm.third_marketing_info t ON t.player_wxid = r.account`)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	ids := make([]string, 0, 64)
	for rows.Next() {
		var playerID string
		if err := rows.Scan(&playerID); err != nil {
			return nil, err
		}
		playerID = strings.TrimSpace(playerID)
		if playerID != "" {
			ids = append(ids, playerID)
		}
	}
	return ids, rows.Err()
}

func (s *Server) readClubRoomRoundScores(ctx context.Context, roomIDs []int64, roomArgs []any) ([]clubRoomRoundScore, error) {
	rows, err := s.db.QueryContext(ctx, `SELECT roomID, user_guuid, COALESCE(MAX(user_name), ''), COUNT(*), COALESCE(SUM(score), 0)
FROM kbedm.usr_round_score
WHERE roomID IN (`+placeholders(len(roomIDs))+`)
GROUP BY roomID, user_guuid`, roomArgs...)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	scores := make([]clubRoomRoundScore, 0, 32)
	for rows.Next() {
		var score clubRoomRoundScore
		if err := rows.Scan(&score.RoomID, &score.PlayerID, &score.PlayerName, &score.Rounds, &score.NetWin); err != nil {
			return nil, err
		}
		score.PlayerID = strings.TrimSpace(score.PlayerID)
		score.PlayerName = strings.TrimSpace(score.PlayerName)
		if score.PlayerID != "" {
			scores = append(scores, score)
		}
	}
	return scores, rows.Err()
}

func (s *Server) readClubRoomTotalPlayers(ctx context.Context, roomIDs []int64, roomArgs []any) ([]clubRoomTotalScore, error) {
	rows, err := s.db.QueryContext(ctx, `SELECT roomID, user_guuid, COALESCE(MAX(user_name), ''), COALESCE(MAX(number), 0)
FROM kbedm.usr_total_score
WHERE roomID IN (`+placeholders(len(roomIDs))+`)
GROUP BY roomID, user_guuid`, roomArgs...)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	players := make([]clubRoomTotalScore, 0, 32)
	for rows.Next() {
		var player clubRoomTotalScore
		var seatNo int
		if err := rows.Scan(&player.RoomID, &player.PlayerID, &player.PlayerName, &seatNo); err != nil {
			return nil, err
		}
		player.PlayerID = strings.TrimSpace(player.PlayerID)
		player.PlayerName = strings.TrimSpace(player.PlayerName)
		if player.PlayerID == "" {
			continue
		}
		if seatNo > 0 {
			value := seatNo
			player.SeatNo = &value
		}
		players = append(players, player)
	}
	return players, rows.Err()
}

type clubRoomParticipantAccumulator struct {
	byID  map[string]*clubRoomParticipant
	order []string
}

func mergeClubRoomParticipants(rooms []clubRoomItem, records []clubRoomRobotRecord, roundScores []clubRoomRoundScore, totalPlayers []clubRoomTotalScore, robotGuuids map[string]bool) {
	byRoom := map[int64]*clubRoomParticipantAccumulator{}
	getRoom := func(roomID int64) *clubRoomParticipantAccumulator {
		room := byRoom[roomID]
		if room == nil {
			room = &clubRoomParticipantAccumulator{byID: map[string]*clubRoomParticipant{}}
			byRoom[roomID] = room
		}
		return room
	}
	for _, record := range records {
		room := getRoom(record.RoomID)
		player := &clubRoomParticipant{
			PlayerID: record.Robot.PlayerID, PlayerName: record.Robot.Nickname, IsRobot: true,
			RobotID: record.Robot.RobotID, TerminalNo: record.Robot.TerminalNo, Account: record.Robot.Account,
			Status: record.Robot.Status,
		}
		if record.Robot.SeatNo > 0 || robotSeatStatus(record.Robot.Status) {
			seat := record.Robot.SeatNo
			player.SeatNo = &seat
		}
		key := player.PlayerID
		if key == "" {
			key = fmt.Sprintf("robot:%d", player.RobotID)
		}
		if _, exists := room.byID[key]; !exists {
			room.order = append(room.order, key)
		}
		room.byID[key] = player
	}
	for _, row := range totalPlayers {
		room := getRoom(row.RoomID)
		if player, exists := room.byID[row.PlayerID]; exists {
			if player.PlayerName == "" {
				player.PlayerName = row.PlayerName
			}
			if player.SeatNo == nil && row.SeatNo != nil {
				seat := *row.SeatNo
				player.SeatNo = &seat
			}
			if robotGuuids[row.PlayerID] {
				player.IsRobot = true
			}
			continue
		}
		player := &clubRoomParticipant{PlayerID: row.PlayerID, PlayerName: row.PlayerName, IsRobot: robotGuuids[row.PlayerID]}
		if row.SeatNo != nil {
			seat := *row.SeatNo
			player.SeatNo = &seat
		}
		room.byID[row.PlayerID] = player
		room.order = append(room.order, row.PlayerID)
	}
	for _, score := range roundScores {
		room := getRoom(score.RoomID)
		player, exists := room.byID[score.PlayerID]
		if !exists {
			player = &clubRoomParticipant{PlayerID: score.PlayerID, IsRobot: robotGuuids[score.PlayerID]}
			room.byID[score.PlayerID] = player
			room.order = append(room.order, score.PlayerID)
		}
		if player.PlayerName == "" {
			player.PlayerName = score.PlayerName
		}
		if robotGuuids[score.PlayerID] {
			player.IsRobot = true
		}
		player.Rounds = score.Rounds
		player.NetWin = score.NetWin
	}
	for index := range rooms {
		seatedIDs := map[string]bool{}
		seatedNames := map[string]bool{}
		hasSeatedID := false
		// 以游戏服实时 PlayerList 为权威：在座的人即使没有 usr_total_score / usr_round_score 记录
		// （例如刚坐下的真人、没有自动化机器人档案的玩家），也要补进参与者列表。
		roomAcc := getRoom(rooms[index].RoomID)
		for _, raw := range rooms[index].PlayerList {
			value := strings.TrimSpace(raw)
			if value == "" || value == "init" {
				continue
			}
			if numericString(value) {
				seatedIDs[value] = true
				hasSeatedID = true
				if _, exists := roomAcc.byID[value]; !exists {
					roomAcc.byID[value] = &clubRoomParticipant{PlayerID: value, IsRobot: robotGuuids[value]}
					roomAcc.order = append(roomAcc.order, value)
				}
			} else {
				seatedNames[value] = true
				found := false
				for _, key := range roomAcc.order {
					if roomAcc.byID[key] != nil && roomAcc.byID[key].PlayerName == value {
						found = true
						break
					}
				}
				if !found {
					key := "name:" + value
					roomAcc.byID[key] = &clubRoomParticipant{PlayerName: value, IsRobot: false}
					roomAcc.order = append(roomAcc.order, key)
				}
			}
		}
		isSeated := func(player clubRoomParticipant) bool {
			if hasSeatedID && seatedIDs[player.PlayerID] {
				return true
			}
			return player.PlayerName != "" && seatedNames[player.PlayerName]
		}
		participants := make([]clubRoomParticipant, 0)
		if room := byRoom[rooms[index].RoomID]; room != nil {
			for _, key := range room.order {
				player := *room.byID[key]
				if !isSeated(player) {
					continue
				}
				if player.SeatNo != nil {
					seat := *player.SeatNo
					player.SeatNo = &seat
				}
				participants = append(participants, player)
			}
		}
		sort.SliceStable(participants, func(i, j int) bool {
			if participants[i].NetWin != participants[j].NetWin {
				return participants[i].NetWin > participants[j].NetWin
			}
			if participants[i].IsRobot != participants[j].IsRobot {
				return participants[i].IsRobot
			}
			return participants[i].PlayerID < participants[j].PlayerID
		})
		rooms[index].Players = participants
		rooms[index].RobotCount = 0
		for _, player := range participants {
			if player.IsRobot {
				rooms[index].RobotCount++
			}
		}
	}
}

func numericString(value string) bool {
	if value == "" {
		return false
	}
	for _, char := range value {
		if char < '0' || char > '9' {
			return false
		}
	}
	return true
}

func robotSeatStatus(status string) bool {
	switch strings.ToLower(strings.TrimSpace(status)) {
	case "seated", "playing", "paused":
		return true
	default:
		return false
	}
}
