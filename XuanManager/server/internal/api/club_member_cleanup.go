package api

// 俱乐部长期不活跃成员清理：后台按联盟 / 俱乐部筛选不活跃账号，并可踢出俱乐部。
//
// 口径（全部来自游戏服落库数据，同一份真相）：
//   - 最后登录：kbedm.kbe_accountinfos.lasttime（Unix 秒，与玩家管理页同源）
//   - 游戏记录：kbedm.usr_paipu_log 是否存在该玩家记录（打过牌）
//   - 俱乐部积分：tbl_Account.sm_club_gold / sm_club_gold2（按 club_mode 取列）
//   - 额度：club_agent_info.quota（分）
//   - 钻石：tbl_Account.sm_stone
//
// 第一类（疑似无效账号）：超过 N 天未登录 且 无游戏记录 且 俱乐部积分为 0。
// 第二类（需人工排查）：超过 N 天未登录，但有游戏记录或有积分。
// 第三类（搜索任意账号）：按玩家 ID / 昵称 / 登录账号搜索，可单独踢出。
//
// 踢出流程：先清空俱乐部积分（修改_俱乐部_成员_积分→0，回读确认），有钻石的用
// 异步_增加_玩家_钻石 扣为 0 并回读确认，最后 删除_俱乐部_玩家 并回读成员资格。
// 踢出失败时会尝试把已经清空的积分 / 钻石恢复原值。

import (
	"context"
	"database/sql"
	"errors"
	"fmt"
	"math"
	"net/http"
	"sort"
	"strconv"
	"strings"
	"sync"
	"time"
)

const (
	clubMemberCleanupDefaultDays = 3
	clubMemberCleanupMaxDays     = 3650
	// 单次请求最多处理的成员数：一次踢出包含多条游戏服命令与回读，太多会超过 30 秒写超时。
	clubMemberCleanupMaxBatch    = 30
	clubMemberCleanupSearchLimit = 50
)

var (
	clubMemberCleanupBeijing = time.FixedZone("Asia/Shanghai", 8*3600)
	clubMemberCleanupMu      sync.Mutex
)

var (
	errClubCleanupClubNotFound  = errors.New("club cleanup: club not found")
	errClubCleanupClubDisabled  = errors.New("club cleanup: club not active")
	errClubCleanupUnionNotFound = errors.New("club cleanup: union not found")
)

// clubMemberCleanupClubRef 是清理列表顶部的俱乐部摘要（联盟维度时为每个俱乐部的统计）。
type clubMemberCleanupClubRef struct {
	ClubID                 string `json:"clubId"`
	Name                   string `json:"name"`
	Mode                   string `json:"mode"`
	MemberCount            int    `json:"memberCount"`
	InactiveCount          int    `json:"inactiveCount"`
	Category1Count         int    `json:"category1Count"`
	Category2Count         int    `json:"category2Count"`
	KickableCategory1Count int    `json:"kickableCategory1Count"`
}

type clubMemberCleanupItem struct {
	ClubID            string `json:"clubId"`
	ClubName          string `json:"clubName"`
	PlayerID          string `json:"playerId"`
	Name              string `json:"name"`
	AccountName       string `json:"accountName"`
	Role              string `json:"role"` // owner / agent / member
	LastLoginAt       string `json:"lastLoginAt"`
	InactiveDays      *int   `json:"inactiveDays"`
	NeverLoggedIn     bool   `json:"neverLoggedIn"`
	LastGameAt        string `json:"lastGameAt"`
	GameRecordCount   int64  `json:"gameRecordCount"`
	HasGameRecord     bool   `json:"hasGameRecord"`
	ClubGold          int64  `json:"clubGold"`
	QuotaFen          int64  `json:"quotaFen"`
	Stone             int64  `json:"stone"`
	HasSubordinates   bool   `json:"hasSubordinates"`
	Kickable          bool   `json:"kickable"`
	KickBlockedReason string `json:"kickBlockedReason,omitempty"`
	Category          int    `json:"category"` // 0 活跃（不进入列表）/ 1 第一类 / 2 第二类
	InClub            bool   `json:"inClub"`

	lastLoginUnix int64 `json:"-"`
}

type clubMemberCleanupSummary struct {
	TotalMembers           int `json:"totalMembers"`
	ActiveCount            int `json:"activeCount"`
	InactiveCount          int `json:"inactiveCount"`
	Category1Count         int `json:"category1Count"`
	Category2Count         int `json:"category2Count"`
	KickableCategory1Count int `json:"kickableCategory1Count"`
	KickableCategory2Count int `json:"kickableCategory2Count"`
}

type clubMemberCleanupResponse struct {
	Scope     string                     `json:"scope"` // club / union
	ClubID    string                     `json:"clubId,omitempty"`
	ClubName  string                     `json:"clubName,omitempty"`
	UnionID   string                     `json:"unionId,omitempty"`
	UnionName string                     `json:"unionName,omitempty"`
	Days      int                        `json:"days"`
	LoadedAt  string                     `json:"loadedAt"`
	Summary   clubMemberCleanupSummary   `json:"summary"`
	Clubs     []clubMemberCleanupClubRef `json:"clubs"`
	Category1 []clubMemberCleanupItem    `json:"category1"`
	Category2 []clubMemberCleanupItem    `json:"category2"`
}

type clubMemberCleanupOtherClub struct {
	ClubID string `json:"clubId"`
	Name   string `json:"name"`
}

type clubMemberCleanupOtherAccount struct {
	PlayerID    string                       `json:"playerId"`
	Name        string                       `json:"name"`
	AccountName string                       `json:"accountName"`
	LastLoginAt string                       `json:"lastLoginAt"`
	Clubs       []clubMemberCleanupOtherClub `json:"clubs"`
}

type clubMemberCleanupSearchResponse struct {
	ClubID  string                          `json:"clubId"`
	Keyword string                          `json:"keyword"`
	Members []clubMemberCleanupItem         `json:"members"`
	Others  []clubMemberCleanupOtherAccount `json:"others"`
}

type clubMemberCleanupKickRequest struct {
	UserIDs []string `json:"userIds"`
	Mode    string   `json:"mode"` // selected（默认，按 userIds）/ category1（一键踢出第一类）
	Days    int      `json:"days"`
	Confirm bool     `json:"confirm"`
}

type clubMemberCleanupKickResult struct {
	UserID        string `json:"userId"`
	Name          string `json:"name"`
	OK            bool   `json:"ok"`
	Message       string `json:"message"`
	PointsCleared int64  `json:"pointsCleared"`
	StoneCleared  int64  `json:"stoneCleared"`
	QuotaFen      int64  `json:"quotaFen"`
}

type clubMemberCleanupKickResponse struct {
	ClubID    string                        `json:"clubId"`
	Requested int                           `json:"requested"`
	Succeeded int                           `json:"succeeded"`
	Failed    int                           `json:"failed"`
	Results   []clubMemberCleanupKickResult `json:"results"`
}

// ---------- 读取 ----------

type clubMemberCleanupGameStat struct {
	Count    int64
	LastGame string
}

type clubMemberCleanupRaw struct {
	clubMemberCleanupItem
	make, join, make2, join2, manage string
	gold, gold2                      string
}

func (s *Server) readClubCleanupClubMeta(ctx context.Context, clubID string) (clubMemberCleanupClubRef, string, error) {
	var club clubMemberCleanupClubRef
	var status, unionID string
	err := s.db.QueryRowContext(ctx, `SELECT club_guuid, COALESCE(club_name, ''), COALESCE(club_mode, ''),
COALESCE(club_status, ''), COALESCE(union_id, '')
FROM kbedm.club_guuid_info WHERE club_guuid = ? ORDER BY id LIMIT 1`, clubID).Scan(
		&club.ClubID, &club.Name, &club.Mode, &status, &unionID)
	if errors.Is(err, sql.ErrNoRows) {
		return club, "", errClubCleanupClubNotFound
	}
	if err != nil {
		return club, "", err
	}
	if status == "init" || status == "del" {
		return club, "", errClubCleanupClubDisabled
	}
	if strings.TrimSpace(club.Name) == "" {
		club.Name = club.ClubID
	}
	return club, strings.TrimSpace(unionID), nil
}

func (s *Server) readClubCleanupUnionName(ctx context.Context, unionID string) (string, error) {
	if strings.TrimSpace(unionID) == "" {
		return "", nil
	}
	var name string
	err := s.db.QueryRowContext(ctx, `SELECT COALESCE(union_name, '') FROM kbedm.club_union_info WHERE union_id = ? LIMIT 1`, unionID).Scan(&name)
	if errors.Is(err, sql.ErrNoRows) {
		return "", nil
	}
	return strings.TrimSpace(name), err
}

func (s *Server) readClubCleanupMemberRows(ctx context.Context, clubID, onlyUserID string) ([]clubMemberCleanupRaw, error) {
	args := []any{clubID, clubID, clubID, clubID, clubID}
	query := `SELECT a.sm_guuid, COALESCE(a.sm_name, ''),
COALESCE(a.sm_club_make, ''), COALESCE(a.sm_club_join, ''), COALESCE(a.sm_club_make2, ''),
COALESCE(a.sm_club_join2, ''), COALESCE(a.sm_club_manage, ''),
COALESCE(a.sm_club_gold, ''), COALESCE(a.sm_club_gold2, ''), COALESCE(a.sm_stone, 0),
COALESCE(k.accountName, ''), COALESCE(k.lasttime, 0)
FROM kbedm.tbl_Account a
LEFT JOIN kbedm.kbe_accountinfos k ON k.entityDBID = a.id
WHERE (` + membershipAnyColumnSQL("a") + `)`
	if onlyUserID != "" {
		query += ` AND a.sm_guuid = ?`
		args = append(args, onlyUserID)
	}
	rows, err := s.db.QueryContext(ctx, query, args...)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	raws := make([]clubMemberCleanupRaw, 0, 64)
	for rows.Next() {
		var raw clubMemberCleanupRaw
		if err := rows.Scan(&raw.PlayerID, &raw.Name, &raw.make, &raw.join, &raw.make2, &raw.join2,
			&raw.manage, &raw.gold, &raw.gold2, &raw.Stone, &raw.AccountName, &raw.lastLoginUnix); err != nil {
			return nil, err
		}
		if !containsClubID(raw.make, clubID) && !containsClubID(raw.join, clubID) &&
			!containsClubID(raw.make2, clubID) && !containsClubID(raw.join2, clubID) &&
			!containsClubID(raw.manage, clubID) {
			continue
		}
		raw.Role = "member"
		if containsClubID(raw.make, clubID) || containsClubID(raw.make2, clubID) {
			raw.Role = "owner"
		}
		raw.InClub = true
		raw.Name = strings.TrimSpace(raw.Name)
		if raw.Name == "" {
			raw.Name = raw.PlayerID
		}
		raws = append(raws, raw)
	}
	if err := rows.Err(); err != nil {
		return nil, err
	}
	return raws, nil
}

// readClubCleanupMembers 读取俱乐部全部成员的活动数据（不含按天分类，分类在返回前统一算）。
func (s *Server) readClubCleanupMembers(ctx context.Context, clubID, clubMode string) ([]clubMemberCleanupItem, error) {
	raws, err := s.readClubCleanupMemberRows(ctx, clubID, "")
	if err != nil {
		return nil, err
	}
	if len(raws) == 0 {
		return []clubMemberCleanupItem{}, nil
	}
	relations, err := s.clubAgentRelations(ctx, clubID)
	if err != nil {
		return nil, err
	}
	subordinateOwners := map[string]bool{}
	for uid, relation := range relations {
		if relation.UpperID != "" && relation.UpperID != uid {
			subordinateOwners[relation.UpperID] = true
		}
	}
	ids := make([]string, 0, len(raws))
	for i := range raws {
		ids = append(ids, raws[i].PlayerID)
	}
	stats, err := s.readClubCleanupGameStats(ctx, ids)
	if err != nil {
		return nil, err
	}
	items := make([]clubMemberCleanupItem, 0, len(raws))
	for i := range raws {
		raw := &raws[i]
		item := raw.clubMemberCleanupItem
		item.ClubID = clubID
		gold := clubMemberGoldBalance(raw.gold, raw.gold2, clubID, clubMode)
		// 读不到积分按 0 处理（这类成员的积分键通常就是 0）；有值用解析结果。
		if gold != nil {
			item.ClubGold = *gold
		}
		if relation, ok := relations[item.PlayerID]; ok {
			if relation.QuotaFen != nil {
				item.QuotaFen = *relation.QuotaFen
			}
			if item.Role != "owner" && relation.IsAgent {
				item.Role = "agent"
			}
		}
		item.HasSubordinates = subordinateOwners[item.PlayerID]
		if stat, ok := stats[item.PlayerID]; ok {
			item.GameRecordCount = stat.Count
			item.HasGameRecord = stat.Count > 0
			item.LastGameAt = stat.LastGame
		}
		items = append(items, item)
	}
	return items, nil
}

// readClubCleanupMember 读取单个成员的实时状态（踢出前复核、踢出后回读用）。
func (s *Server) readClubCleanupMember(ctx context.Context, clubID, clubMode, userID string) (clubMemberCleanupItem, error) {
	raws, err := s.readClubCleanupMemberRows(ctx, clubID, userID)
	if err != nil {
		return clubMemberCleanupItem{}, err
	}
	if len(raws) == 0 {
		return clubMemberCleanupItem{}, sql.ErrNoRows
	}
	raw := &raws[0]
	item := raw.clubMemberCleanupItem
	item.ClubID = clubID
	gold := clubMemberGoldBalance(raw.gold, raw.gold2, clubID, clubMode)
	if gold != nil {
		item.ClubGold = *gold
	}
	relations, err := s.clubAgentRelations(ctx, clubID)
	if err != nil {
		return clubMemberCleanupItem{}, err
	}
	for uid, relation := range relations {
		if relation.UpperID == item.PlayerID && relation.UpperID != uid {
			item.HasSubordinates = true
		}
	}
	if relation, ok := relations[item.PlayerID]; ok {
		if relation.QuotaFen != nil {
			item.QuotaFen = *relation.QuotaFen
		}
		if item.Role != "owner" && relation.IsAgent {
			item.Role = "agent"
		}
	}
	stats, err := s.readClubCleanupGameStats(ctx, []string{item.PlayerID})
	if err != nil {
		return clubMemberCleanupItem{}, err
	}
	if stat, ok := stats[item.PlayerID]; ok {
		item.GameRecordCount = stat.Count
		item.HasGameRecord = stat.Count > 0
		item.LastGameAt = stat.LastGame
	}
	return item, nil
}

func (s *Server) readClubCleanupGameStats(ctx context.Context, ids []string) (map[string]clubMemberCleanupGameStat, error) {
	result := map[string]clubMemberCleanupGameStat{}
	if len(ids) == 0 {
		return result, nil
	}
	const chunkSize = 400
	for start := 0; start < len(ids); start += chunkSize {
		end := start + chunkSize
		if end > len(ids) {
			end = len(ids)
		}
		chunk := ids[start:end]
		holder := strings.TrimRight(strings.Repeat("?, ", len(chunk)), ", ")
		args := make([]any, 0, len(chunk))
		for _, id := range chunk {
			args = append(args, id)
		}
		rows, err := s.db.QueryContext(ctx, `SELECT user_guuid, COUNT(*), COALESCE(MAX(CONCAT(date, ' ', time)), '')
FROM kbedm.usr_paipu_log WHERE user_guuid IN (`+holder+`) GROUP BY user_guuid`, args...)
		if err != nil {
			return nil, err
		}
		for rows.Next() {
			var id, last string
			var count int64
			if err := rows.Scan(&id, &count, &last); err != nil {
				rows.Close()
				return nil, err
			}
			result[strings.TrimSpace(id)] = clubMemberCleanupGameStat{Count: count, LastGame: last}
		}
		if err := rows.Err(); err != nil {
			rows.Close()
			return nil, err
		}
		rows.Close()
	}
	return result, nil
}

// ---------- 分类 ----------

// applyClubCleanupClassification 按「最后登录 + 游戏记录 + 积分」给成员归类并计算能否踢出。
func applyClubCleanupClassification(item *clubMemberCleanupItem, now time.Time, days int) {
	item.Category = 0
	item.InactiveDays = nil
	item.NeverLoggedIn = false
	item.LastLoginAt = ""
	item.Kickable, item.KickBlockedReason = clubCleanupMemberKickable(*item)
	inactive := true
	if item.lastLoginUnix > 0 {
		last := time.Unix(item.lastLoginUnix, 0).In(clubMemberCleanupBeijing)
		item.LastLoginAt = last.Format("2006-01-02 15:04:05")
		elapsed := now.Sub(last)
		if elapsed < 0 {
			elapsed = 0
		}
		d := int(math.Floor(elapsed.Hours() / 24))
		item.InactiveDays = &d
		inactive = elapsed > time.Duration(days)*24*time.Hour
	} else {
		item.NeverLoggedIn = true
	}
	if !inactive {
		return
	}
	if !item.HasGameRecord && item.ClubGold == 0 {
		item.Category = 1
	} else {
		item.Category = 2
	}
}

func clubCleanupMemberKickable(item clubMemberCleanupItem) (bool, string) {
	if item.Role == "owner" {
		return false, "群主不能踢出，需先在游戏内转让或解散俱乐部"
	}
	if item.HasSubordinates {
		return false, "该成员还有下级代理，不能退出俱乐部"
	}
	return true, ""
}

func clubCleanupInactiveDays(item clubMemberCleanupItem) int {
	if item.InactiveDays == nil {
		return math.MaxInt32
	}
	return *item.InactiveDays
}

func applyClubCleanupClassificationAll(items []clubMemberCleanupItem, now time.Time, days int) {
	for i := range items {
		applyClubCleanupClassification(&items[i], now, days)
	}
}

// buildClubCleanupResponse 把多个俱乐部的成员合并成响应：按天分类、统计、排序。
func buildClubCleanupResponse(scope, clubID, clubName, unionID, unionName string, days int, now time.Time,
	clubs []clubMemberCleanupClubRef, items []clubMemberCleanupItem) clubMemberCleanupResponse {
	resp := clubMemberCleanupResponse{
		Scope: scope, ClubID: clubID, ClubName: clubName, UnionID: unionID, UnionName: unionName,
		Days: days, LoadedAt: now.In(clubMemberCleanupBeijing).Format("2006-01-02 15:04:05"),
		Clubs: clubs, Category1: []clubMemberCleanupItem{}, Category2: []clubMemberCleanupItem{},
	}
	clubIndex := map[string]int{}
	for i := range resp.Clubs {
		clubIndex[resp.Clubs[i].ClubID] = i
	}
	for i := range items {
		item := &items[i]
		applyClubCleanupClassification(item, now, days)
		idx, ok := clubIndex[item.ClubID]
		if ok {
			resp.Clubs[idx].MemberCount++
		}
		resp.Summary.TotalMembers++
		switch item.Category {
		case 0:
			resp.Summary.ActiveCount++
		case 1:
			resp.Summary.InactiveCount++
			resp.Summary.Category1Count++
			if item.Kickable {
				resp.Summary.KickableCategory1Count++
			}
			resp.Category1 = append(resp.Category1, *item)
		case 2:
			resp.Summary.InactiveCount++
			resp.Summary.Category2Count++
			if item.Kickable {
				resp.Summary.KickableCategory2Count++
			}
			resp.Category2 = append(resp.Category2, *item)
		}
		if ok {
			if item.Category == 1 {
				resp.Clubs[idx].Category1Count++
				if item.Kickable {
					resp.Clubs[idx].KickableCategory1Count++
				}
			} else if item.Category == 2 {
				resp.Clubs[idx].Category2Count++
			}
			if item.Category != 0 {
				resp.Clubs[idx].InactiveCount++
			}
		}
	}
	sort.SliceStable(resp.Category1, func(i, j int) bool {
		a, b := resp.Category1[i], resp.Category1[j]
		aDays, bDays := clubCleanupInactiveDays(a), clubCleanupInactiveDays(b)
		if aDays != bDays {
			return aDays > bDays
		}
		if a.ClubID != b.ClubID {
			return a.ClubID < b.ClubID
		}
		return a.PlayerID < b.PlayerID
	})
	sort.SliceStable(resp.Category2, func(i, j int) bool {
		a, b := resp.Category2[i], resp.Category2[j]
		if a.LastGameAt != b.LastGameAt {
			return a.LastGameAt > b.LastGameAt
		}
		if a.ClubID != b.ClubID {
			return a.ClubID < b.ClubID
		}
		return a.PlayerID < b.PlayerID
	})
	return resp
}

// ---------- 读取入口 ----------

func (s *Server) buildClubMemberCleanup(ctx context.Context, clubID string, days int) (clubMemberCleanupResponse, error) {
	club, unionID, err := s.readClubCleanupClubMeta(ctx, clubID)
	if err != nil {
		return clubMemberCleanupResponse{}, err
	}
	unionName, err := s.readClubCleanupUnionName(ctx, unionID)
	if err != nil {
		return clubMemberCleanupResponse{}, err
	}
	items, err := s.readClubCleanupMembers(ctx, clubID, club.Mode)
	if err != nil {
		return clubMemberCleanupResponse{}, err
	}
	clubs := []clubMemberCleanupClubRef{club}
	return buildClubCleanupResponse("club", clubID, club.Name, unionID, unionName, days, time.Now(), clubs, items), nil
}

func (s *Server) buildUnionMemberCleanup(ctx context.Context, unionID string, days int) (clubMemberCleanupResponse, error) {
	unionName, err := s.readClubCleanupUnionName(ctx, unionID)
	if err != nil {
		return clubMemberCleanupResponse{}, err
	}
	if unionName == "" {
		// 名字为空可能是联盟表没有该行；再用俱乐部归属确认一次。
		var count int
		if err := s.db.QueryRowContext(ctx, `SELECT COUNT(*) FROM kbedm.club_guuid_info WHERE union_id = ? AND club_status NOT IN ('init', 'del')`, unionID).Scan(&count); err != nil {
			return clubMemberCleanupResponse{}, err
		}
		if count == 0 {
			return clubMemberCleanupResponse{}, errClubCleanupUnionNotFound
		}
	}
	rows, err := s.db.QueryContext(ctx, `SELECT club_guuid, COALESCE(club_name, ''), COALESCE(club_mode, '')
FROM kbedm.club_guuid_info WHERE union_id = ? AND club_status NOT IN ('init', 'del') ORDER BY number_count DESC, club_guuid ASC`, unionID)
	if err != nil {
		return clubMemberCleanupResponse{}, err
	}
	clubs := make([]clubMemberCleanupClubRef, 0, 8)
	for rows.Next() {
		var club clubMemberCleanupClubRef
		if err := rows.Scan(&club.ClubID, &club.Name, &club.Mode); err != nil {
			rows.Close()
			return clubMemberCleanupResponse{}, err
		}
		if strings.TrimSpace(club.Name) == "" {
			club.Name = club.ClubID
		}
		clubs = append(clubs, club)
	}
	if err := rows.Err(); err != nil {
		rows.Close()
		return clubMemberCleanupResponse{}, err
	}
	rows.Close()
	if len(clubs) == 0 {
		return clubMemberCleanupResponse{}, errClubCleanupUnionNotFound
	}
	allItems := make([]clubMemberCleanupItem, 0, 128)
	for i := range clubs {
		items, err := s.readClubCleanupMembers(ctx, clubs[i].ClubID, clubs[i].Mode)
		if err != nil {
			return clubMemberCleanupResponse{}, err
		}
		for j := range items {
			items[j].ClubName = clubs[i].Name
		}
		allItems = append(allItems, items...)
	}
	return buildClubCleanupResponse("union", "", "", unionID, unionName, days, time.Now(), clubs, allItems), nil
}

func parseClubCleanupDays(raw string) (int, error) {
	raw = strings.TrimSpace(raw)
	if raw == "" {
		return clubMemberCleanupDefaultDays, nil
	}
	value, err := strconv.Atoi(raw)
	if err != nil || value < 1 || value > clubMemberCleanupMaxDays {
		return 0, fmt.Errorf("未登录天数必须是 1 到 %d 之间的整数", clubMemberCleanupMaxDays)
	}
	return value, nil
}

func normalizeClubCleanupID(raw, label string) (string, error) {
	value := strings.TrimSpace(raw)
	if !isSixDigitCode(value) {
		return "", fmt.Errorf("%s必须是 6 位数字", label)
	}
	return value, nil
}

func writeClubCleanupError(w http.ResponseWriter, s *Server, err error, label string) {
	switch {
	case errors.Is(err, errClubCleanupClubNotFound):
		writeError(w, http.StatusNotFound, "CLUB_NOT_FOUND", "没有找到这个俱乐部")
	case errors.Is(err, errClubCleanupClubDisabled):
		writeError(w, http.StatusBadRequest, "CLUB_NOT_ACTIVE", "俱乐部未启用或已解散")
	case errors.Is(err, errClubCleanupUnionNotFound):
		writeError(w, http.StatusNotFound, "UNION_NOT_FOUND", "没有找到这个联盟")
	default:
		if s.logger != nil {
			s.logger.Error(label, "error", err)
		}
		writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取俱乐部成员清理数据失败")
	}
}

// handleGetClubMemberCleanup 按俱乐部返回超过 days 天未登录的成员（默认 3 天），分为第一类、第二类。
func (s *Server) handleGetClubMemberCleanup(w http.ResponseWriter, r *http.Request, _ principal) {
	clubID, err := normalizeClubCleanupID(r.PathValue("clubId"), "俱乐部 ID ")
	if err != nil {
		writeError(w, http.StatusBadRequest, "INVALID_CLUB_ID", err.Error())
		return
	}
	days, err := parseClubCleanupDays(r.URL.Query().Get("days"))
	if err != nil {
		writeError(w, http.StatusBadRequest, "INVALID_DAYS", err.Error())
		return
	}
	resp, err := s.buildClubMemberCleanup(r.Context(), clubID, days)
	if err != nil {
		writeClubCleanupError(w, s, err, "club member cleanup query failed")
		return
	}
	writeData(w, http.StatusOK, resp)
}

// handleGetUnionMemberCleanup 按联盟返回其下全部俱乐部的超期未登录成员。
func (s *Server) handleGetUnionMemberCleanup(w http.ResponseWriter, r *http.Request, _ principal) {
	unionID, err := normalizeClubCleanupID(r.PathValue("unionId"), "联盟 ID ")
	if err != nil {
		writeError(w, http.StatusBadRequest, "INVALID_UNION_ID", err.Error())
		return
	}
	days, err := parseClubCleanupDays(r.URL.Query().Get("days"))
	if err != nil {
		writeError(w, http.StatusBadRequest, "INVALID_DAYS", err.Error())
		return
	}
	resp, err := s.buildUnionMemberCleanup(r.Context(), unionID, days)
	if err != nil {
		writeClubCleanupError(w, s, err, "union member cleanup query failed")
		return
	}
	writeData(w, http.StatusOK, resp)
}

func clubCleanupMatchScore(item clubMemberCleanupItem, lowerKeyword string) int {
	playerID := strings.ToLower(item.PlayerID)
	accountName := strings.ToLower(strings.TrimSpace(item.AccountName))
	name := strings.ToLower(strings.TrimSpace(item.Name))
	switch {
	case playerID == lowerKeyword:
		return 0
	case accountName == lowerKeyword:
		return 1
	case name == lowerKeyword:
		return 2
	case strings.Contains(playerID, lowerKeyword):
		return 3
	case strings.Contains(accountName, lowerKeyword):
		return 4
	case strings.Contains(name, lowerKeyword):
		return 5
	}
	return -1
}

// handleSearchClubMemberCleanup 在本俱乐部内按玩家 ID / 昵称 / 登录账号搜索任意成员（不限于不活跃）。
func (s *Server) handleSearchClubMemberCleanup(w http.ResponseWriter, r *http.Request, _ principal) {
	clubID, err := normalizeClubCleanupID(r.PathValue("clubId"), "俱乐部 ID ")
	if err != nil {
		writeError(w, http.StatusBadRequest, "INVALID_CLUB_ID", err.Error())
		return
	}
	keyword := strings.TrimSpace(r.URL.Query().Get("keyword"))
	if keyword == "" {
		writeError(w, http.StatusBadRequest, "KEYWORD_REQUIRED", "请输入要搜索的账号（玩家 ID、昵称或登录账号）")
		return
	}
	if len([]rune(keyword)) > 64 {
		writeError(w, http.StatusBadRequest, "KEYWORD_TOO_LONG", "搜索内容不能超过 64 个字符")
		return
	}
	club, _, err := s.readClubCleanupClubMeta(r.Context(), clubID)
	if err != nil {
		writeClubCleanupError(w, s, err, "club member cleanup search failed")
		return
	}
	items, err := s.readClubCleanupMembers(r.Context(), clubID, club.Mode)
	if err != nil {
		writeClubCleanupError(w, s, err, "club member cleanup search failed")
		return
	}
	lowerKeyword := strings.ToLower(keyword)
	now := time.Now()
	type scored struct {
		score int
		item  clubMemberCleanupItem
	}
	matched := make([]scored, 0, 8)
	for i := range items {
		items[i].ClubName = club.Name
		applyClubCleanupClassification(&items[i], now, clubMemberCleanupDefaultDays)
		if score := clubCleanupMatchScore(items[i], lowerKeyword); score >= 0 {
			matched = append(matched, scored{score: score, item: items[i]})
		}
	}
	sort.SliceStable(matched, func(i, j int) bool {
		if matched[i].score != matched[j].score {
			return matched[i].score < matched[j].score
		}
		return matched[i].item.PlayerID < matched[j].item.PlayerID
	})
	resp := clubMemberCleanupSearchResponse{ClubID: clubID, Keyword: keyword,
		Members: []clubMemberCleanupItem{}, Others: []clubMemberCleanupOtherAccount{}}
	for i := range matched {
		if len(resp.Members) >= clubMemberCleanupSearchLimit {
			break
		}
		resp.Members = append(resp.Members, matched[i].item)
	}
	others, err := s.searchClubCleanupOtherAccounts(r.Context(), clubID, keyword)
	if err != nil {
		writeClubCleanupError(w, s, err, "club member cleanup search others failed")
		return
	}
	resp.Others = others
	writeData(w, http.StatusOK, resp)
}

// searchClubCleanupOtherAccounts 找到「不在当前俱乐部」的匹配账号，并列出他们当前所在的俱乐部，方便客服确认是否搜错俱乐部。
func (s *Server) searchClubCleanupOtherAccounts(ctx context.Context, clubID, keyword string) ([]clubMemberCleanupOtherAccount, error) {
	like := "%" + escapeLike(keyword) + "%"
	rows, err := s.db.QueryContext(ctx, `SELECT a.sm_guuid, COALESCE(a.sm_name, ''), COALESCE(k.accountName, ''), COALESCE(k.lasttime, 0),
COALESCE(a.sm_club_make, ''), COALESCE(a.sm_club_join, ''), COALESCE(a.sm_club_make2, ''), COALESCE(a.sm_club_join2, ''), COALESCE(a.sm_club_manage, '')
FROM kbedm.tbl_Account a
LEFT JOIN kbedm.kbe_accountinfos k ON k.entityDBID = a.id
WHERE a.sm_guuid = ? OR a.sm_wxID = ? OR a.sm_wxID LIKE ? OR a.sm_name LIKE ? OR k.accountName = ? OR k.accountName LIKE ?
ORDER BY (a.sm_guuid = ? OR a.sm_wxID = ? OR k.accountName = ?) DESC, a.id DESC
LIMIT 10`, keyword, keyword, like, like, keyword, like, keyword, keyword, keyword)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	type rawOther struct {
		account clubMemberCleanupOtherAccount
		clubIDs []string
		inClub  bool
	}
	raws := make([]rawOther, 0, 10)
	for rows.Next() {
		var item clubMemberCleanupOtherAccount
		var lastLogin int64
		var make, join, make2, join2, manage string
		if err := rows.Scan(&item.PlayerID, &item.Name, &item.AccountName, &lastLogin,
			&make, &join, &make2, &join2, &manage); err != nil {
			return nil, err
		}
		if lastLogin > 0 {
			item.LastLoginAt = time.Unix(lastLogin, 0).In(clubMemberCleanupBeijing).Format("2006-01-02 15:04:05")
		}
		item.Name = strings.TrimSpace(item.Name)
		if item.Name == "" {
			item.Name = item.PlayerID
		}
		inClub := containsClubID(make, clubID) || containsClubID(join, clubID) ||
			containsClubID(make2, clubID) || containsClubID(join2, clubID) || containsClubID(manage, clubID)
		raws = append(raws, rawOther{account: item, clubIDs: clubIDsFromMembershipColumns(make, join, make2, join2, manage), inClub: inClub})
	}
	if err := rows.Err(); err != nil {
		return nil, err
	}
	result := make([]clubMemberCleanupOtherAccount, 0, len(raws))
	for i := range raws {
		if raws[i].inClub {
			continue
		}
		entry := raws[i].account
		entry.Clubs = []clubMemberCleanupOtherClub{}
		if len(raws[i].clubIDs) > 0 {
			metas, metaErr := s.readActiveClubMeta(ctx, raws[i].clubIDs)
			if metaErr != nil {
				return nil, metaErr
			}
			for _, id := range raws[i].clubIDs {
				if meta, ok := metas[id]; ok {
					entry.Clubs = append(entry.Clubs, clubMemberCleanupOtherClub{ClubID: id, Name: meta.Name})
				}
			}
		}
		result = append(result, entry)
	}
	return result, nil
}

// ---------- 踢出 ----------

func (s *Server) waitForClubCleanupRemoved(ctx context.Context, clubID, clubMode, userID string) (bool, error) {
	for attempt := 0; attempt < 8; attempt++ {
		if attempt > 0 {
			select {
			case <-ctx.Done():
				return false, ctx.Err()
			case <-time.After(250 * time.Millisecond):
			}
		}
		_, err := s.readClubCleanupMember(ctx, clubID, clubMode, userID)
		if errors.Is(err, sql.ErrNoRows) {
			return true, nil
		}
		if err != nil {
			return false, err
		}
	}
	return false, nil
}

// rollbackClubCleanupCleared 在踢出失败时尽量把已清空的积分 / 钻石恢复原值，返回给客服看的说明。
func (s *Server) rollbackClubCleanupCleared(ctx context.Context, clubID, userID string, points, stone int64) string {
	failed := make([]string, 0, 2)
	if stone > 0 {
		result, err := s.callGameCommand(ctx, "异步_增加_玩家_钻石", map[string]any{
			"guuid": userID, "stone_number": stone, "context": gameOperationContext("club-cleanup-rollback"),
		})
		if err != nil || result.RetCode != 512 {
			failed = append(failed, fmt.Sprintf("钻石 %d 未恢复", stone))
		}
	}
	if points > 0 {
		result, err := s.callGameCommand(ctx, "修改_俱乐部_成员_积分", map[string]any{
			"club_id": clubID, "user_id": userID, "user_modify_gold": points, "context": gameOperationContext("club-cleanup-rollback"),
		})
		if err != nil || (result.RetCode != 512 && result.RetCode != 1280) {
			failed = append(failed, fmt.Sprintf("积分 %d 未恢复", points))
		}
	}
	if len(failed) > 0 {
		return "；注意：" + strings.Join(failed, "、") + "，请人工核对"
	}
	if points > 0 || stone > 0 {
		return "；已恢复已清空的积分/钻石"
	}
	return ""
}

// kickClubCleanupMember 对单个成员执行：复核 → 清积分 → 清钻石 → 踢出 → 回读确认。
func (s *Server) kickClubCleanupMember(ctx context.Context, p *principal, ip, clubID, clubName, clubMode, userID string) clubMemberCleanupKickResult {
	res := clubMemberCleanupKickResult{UserID: userID}
	auditRequest := map[string]any{"clubId": clubID, "userId": userID}
	finish := func(code int, message string) clubMemberCleanupKickResult {
		res.Message = message
		auditAfter := map[string]any{"ok": res.OK, "pointsCleared": res.PointsCleared, "stoneCleared": res.StoneCleared, "quotaFen": res.QuotaFen, "message": message}
		s.audit(ctx, p, "game.club.member_cleanup_kick", "game_club_member", clubID+":"+userID, auditRequest, nil, auditAfter, code, message, ip)
		return res
	}
	target, err := s.readClubCleanupMember(ctx, clubID, clubMode, userID)
	if errors.Is(err, sql.ErrNoRows) {
		return finish(404, "该账号不在本俱乐部")
	}
	if err != nil {
		s.logger.Error("read club cleanup member", "error", err, "clubId", clubID, "userId", userID)
		return finish(500, "读取成员状态失败，已跳过")
	}
	res.Name = target.Name
	res.QuotaFen = target.QuotaFen
	auditRequest["name"] = target.Name
	auditRequest["before"] = map[string]any{"clubGold": target.ClubGold, "quotaFen": target.QuotaFen, "stone": target.Stone}
	if kickable, reason := clubCleanupMemberKickable(target); !kickable {
		return finish(400, reason)
	}

	pointsCleared, stoneCleared := int64(0), int64(0)
	operationContext := gameOperationContext("club-cleanup-kick")

	if target.ClubGold != 0 {
		result, callErr := s.callGameCommand(ctx, "修改_俱乐部_成员_积分", map[string]any{
			"club_id": clubID, "user_id": userID, "user_modify_gold": 0, "context": operationContext,
		})
		if callErr != nil {
			return finish(502, "清空俱乐部积分失败：游戏服调用异常，未踢出")
		}
		if result.RetCode != 512 && result.RetCode != 1280 {
			return finish(400, "清空俱乐部积分被拒绝："+gameCommandErrorMessage(result, "游戏服拒绝修改积分")+"，未踢出")
		}
		before := target.ClubGold
		state, ok := s.waitForClubMemberGold(ctx, clubID, userID, &before, -before)
		if !ok {
			where := ""
			if state.Balance != nil {
				where = fmt.Sprintf("（当前 %d）", *state.Balance)
			}
			return finish(409, "积分清零未确认"+where+"，已停止踢出")
		}
		pointsCleared = target.ClubGold
		res.PointsCleared = pointsCleared
	}

	if target.Stone > 0 {
		result, callErr := s.callGameCommand(ctx, "异步_增加_玩家_钻石", map[string]any{
			"guuid": userID, "stone_number": -target.Stone, "context": operationContext,
		})
		if callErr != nil || result.RetCode != 512 {
			message := "清空钻石失败：游戏服调用异常"
			if callErr == nil {
				message = "清空钻石被拒绝：" + gameCommandErrorMessage(result, "游戏服拒绝扣减钻石")
			}
			return finish(400, message+"，未踢出"+s.rollbackClubCleanupCleared(ctx, clubID, userID, pointsCleared, 0))
		}
		if _, verifyErr := s.waitForPlayerStone(ctx, userID, 0); verifyErr != nil {
			return finish(409, "钻石清零未确认，已停止踢出"+s.rollbackClubCleanupCleared(ctx, clubID, userID, pointsCleared, 0))
		}
		stoneCleared = target.Stone
		res.StoneCleared = stoneCleared
	}

	delResult, delErr := s.callGameCommand(ctx, "删除_俱乐部_玩家", map[string]any{
		"club_id": clubID, "user_id": userID, "context": operationContext,
	})
	if delErr != nil {
		return finish(502, "踢出失败：游戏服调用异常"+s.rollbackClubCleanupCleared(ctx, clubID, userID, pointsCleared, stoneCleared))
	}
	if delResult.RetCode != 512 && delResult.RetCode != 1280 {
		return finish(400, "踢出失败："+gameCommandErrorMessage(delResult, "游戏服拒绝踢出")+s.rollbackClubCleanupCleared(ctx, clubID, userID, pointsCleared, stoneCleared))
	}
	removed, verifyErr := s.waitForClubCleanupRemoved(ctx, clubID, clubMode, userID)
	if verifyErr != nil || !removed {
		s.logger.Warn("club cleanup kick not confirmed", "clubId", clubID, "userId", userID, "error", verifyErr)
		return finish(409, "踢出未确认：成员仍在俱乐部（可能正在房间内或仍有未结清关系）"+s.rollbackClubCleanupCleared(ctx, clubID, userID, pointsCleared, stoneCleared))
	}
	res.OK = true
	cleared := []string{}
	if pointsCleared != 0 {
		cleared = append(cleared, fmt.Sprintf("清空积分 %d", pointsCleared))
	}
	if stoneCleared != 0 {
		cleared = append(cleared, fmt.Sprintf("清空钻石 %d", stoneCleared))
	}
	if target.QuotaFen != 0 {
		cleared = append(cleared, fmt.Sprintf("额度 %s 元已清空", formatFenYuan(target.QuotaFen)))
	}
	message := "已踢出俱乐部"
	if len(cleared) > 0 {
		message += "（" + strings.Join(cleared, "，") + "）"
	}
	return finish(0, message)
}

func formatFenYuan(fen int64) string {
	if fen == 0 {
		return "0.00"
	}
	return strconv.FormatFloat(float64(fen)/100, 'f', 2, 64)
}

// handleKickClubMemberCleanup 踢出单个俱乐部的成员：传 userIds（勾选）或 mode=category1（一键清理第一类）。
func (s *Server) handleKickClubMemberCleanup(w http.ResponseWriter, r *http.Request, p principal) {
	clubID, err := normalizeClubCleanupID(r.PathValue("clubId"), "俱乐部 ID ")
	if err != nil {
		writeError(w, http.StatusBadRequest, "INVALID_CLUB_ID", err.Error())
		return
	}
	var input clubMemberCleanupKickRequest
	if !decodeJSON(w, r, &input) {
		return
	}
	if !input.Confirm {
		writeError(w, http.StatusBadRequest, "CONFIRM_REQUIRED", "请先确认要踢出的成员以及会被清空的积分/额度/钻石")
		return
	}
	mode := strings.ToLower(strings.TrimSpace(input.Mode))
	if mode == "" {
		mode = "selected"
	}
	if mode != "selected" && mode != "category1" {
		writeError(w, http.StatusBadRequest, "INVALID_MODE", "mode 只能是 selected 或 category1")
		return
	}
	days := input.Days
	if days == 0 {
		days = clubMemberCleanupDefaultDays
	}
	if days < 1 || days > clubMemberCleanupMaxDays {
		writeError(w, http.StatusBadRequest, "INVALID_DAYS", fmt.Sprintf("未登录天数必须是 1 到 %d 之间的整数", clubMemberCleanupMaxDays))
		return
	}
	if mode == "selected" {
		seen := map[string]bool{}
		cleaned := make([]string, 0, len(input.UserIDs))
		for _, raw := range input.UserIDs {
			id := strings.TrimSpace(raw)
			if id == "" || seen[id] {
				continue
			}
			seen[id] = true
			cleaned = append(cleaned, id)
		}
		input.UserIDs = cleaned
		if len(input.UserIDs) == 0 {
			writeError(w, http.StatusBadRequest, "NO_MEMBERS_SELECTED", "请先勾选要踢出的成员")
			return
		}
		if len(input.UserIDs) > clubMemberCleanupMaxBatch {
			writeError(w, http.StatusBadRequest, "TOO_MANY_MEMBERS", fmt.Sprintf("一次最多踢出 %d 个成员，请分批操作", clubMemberCleanupMaxBatch))
			return
		}
	}
	clubMemberCleanupMu.Lock()
	defer clubMemberCleanupMu.Unlock()
	ctx, cancel := context.WithTimeout(r.Context(), 26*time.Second)
	defer cancel()

	club, _, metaErr := s.readClubCleanupClubMeta(ctx, clubID)
	if metaErr != nil {
		writeClubCleanupError(w, s, metaErr, "club cleanup kick meta failed")
		return
	}
	userIDs := input.UserIDs
	if mode == "category1" {
		items, loadErr := s.readClubCleanupMembers(ctx, clubID, club.Mode)
		if loadErr != nil {
			writeClubCleanupError(w, s, loadErr, "club cleanup kick list failed")
			return
		}
		now := time.Now()
		applyClubCleanupClassificationAll(items, now, days)
		userIDs = make([]string, 0, len(items))
		for i := range items {
			if items[i].Category == 1 && items[i].Kickable {
				userIDs = append(userIDs, items[i].PlayerID)
			}
		}
		if len(userIDs) == 0 {
			writeError(w, http.StatusBadRequest, "NO_MEMBERS_TO_KICK", "当前没有符合第一类条件且可踢出的账号")
			return
		}
		if len(userIDs) > clubMemberCleanupMaxBatch {
			writeError(w, http.StatusBadRequest, "TOO_MANY_MEMBERS", fmt.Sprintf("第一类有 %d 个可清理账号，一次最多 %d 个，请勾选分批或逐批清理", len(userIDs), clubMemberCleanupMaxBatch))
			return
		}
	}
	ip := clientIP(r)
	results := make([]clubMemberCleanupKickResult, 0, len(userIDs))
	succeeded, failed := 0, 0
	for _, id := range userIDs {
		result := s.kickClubCleanupMember(ctx, &p, ip, clubID, club.Name, club.Mode, id)
		if result.OK {
			succeeded++
		} else {
			failed++
		}
		results = append(results, result)
	}
	if len(results) == 0 {
		results = []clubMemberCleanupKickResult{}
	}
	writeData(w, http.StatusOK, clubMemberCleanupKickResponse{ClubID: clubID, Requested: len(userIDs), Succeeded: succeeded, Failed: failed, Results: results})
}
