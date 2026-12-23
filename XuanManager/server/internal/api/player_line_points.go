package api

import (
	"context"
	"database/sql"
	"errors"
	"net/http"
	"sort"
	"strings"
)

// playerLinePointsSummary 是某玩家作为代理时，在单个俱乐部按代理树向下汇总的当前积分。
// 口径：本人 + 自己以下所有层级的下级成员（包含代理与普通成员），缺积分记录按 0 计算；
// 积分取自与俱乐部成员列表相同的 ClubGold（含二套模式的 sm_club_gold2）。
type playerLinePointsSummary struct {
	ClubID         string `json:"clubId"`
	ClubName       string `json:"clubName"`
	Role           string `json:"role"`
	RoleLabel      string `json:"roleLabel"`
	SelfPoints     int64  `json:"selfPoints"`
	DownlinePoints int64  `json:"downlinePoints"`
	TotalPoints    int64  `json:"totalPoints"`
	DownlineCount  int    `json:"downlineCount"`
}

type playerLinePointsTotal struct {
	Self     int64
	Downline int64
	Count    int
}

func linePointsValue(value *int64) int64 {
	if value == nil {
		return 0
	}
	return *value
}

// summarizeAgentLinePoints 从俱乐部成员快照计算代理整线积分。
// 只从本人沿 upperId 向下走（包含所有层级）；visited 防止脏数据成环导致重复累加。
// 非代理（如群主/普通成员/不在该俱乐部）返回 ok=false，前端不应显示整线积分。
func summarizeAgentLinePoints(members []clubMemberNode, agentID string) (playerLinePointsTotal, bool) {
	agentID = strings.TrimSpace(agentID)
	var total playerLinePointsTotal
	if agentID == "" {
		return total, false
	}
	byID := make(map[string]clubMemberNode, len(members))
	children := make(map[string][]string, len(members))
	for _, member := range members {
		id := strings.TrimSpace(member.PlayerID)
		if id == "" {
			continue
		}
		byID[id] = member
		upper := strings.TrimSpace(member.UpperID)
		if upper != "" && upper != id {
			children[upper] = append(children[upper], id)
		}
	}
	self, ok := byID[agentID]
	if !ok || self.Role != "agent" {
		return total, false
	}
	visited := make(map[string]bool)
	var walk func(string)
	walk = func(id string) {
		if visited[id] {
			return
		}
		visited[id] = true
		member, exists := byID[id]
		if !exists {
			return
		}
		if id == agentID {
			total.Self = linePointsValue(member.ClubGold)
		} else {
			total.Downline += linePointsValue(member.ClubGold)
			total.Count++
		}
		for _, child := range children[id] {
			walk(child)
		}
	}
	walk(agentID)
	return total, true
}

// handleGetPlayerLinePoints 查询玩家在「当前是代理」的启用俱乐部里的整线积分（含本人）。
func (s *Server) handleGetPlayerLinePoints(w http.ResponseWriter, r *http.Request, _ principal) {
	playerID, err := normalizeGamePlayerID(r.PathValue("playerId"))
	if err != nil {
		writeError(w, http.StatusBadRequest, "INVALID_PLAYER_ID", err.Error())
		return
	}
	clubIDs, err := s.readPlayerClubIDs(r.Context(), playerID)
	if errors.Is(err, sql.ErrNoRows) {
		writeError(w, http.StatusNotFound, "PLAYER_NOT_FOUND", "没有找到这个游戏玩家 ID")
		return
	}
	if err != nil {
		s.logger.Error("read player clubs for line points", "error", err, "playerId", playerID)
		writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取玩家所在俱乐部失败")
		return
	}
	items, err := s.loadPlayerLinePoints(r.Context(), playerID, clubIDs)
	if err != nil {
		s.logger.Error("load player line points", "error", err, "playerId", playerID)
		writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取玩家整线积分失败")
		return
	}
	writeData(w, http.StatusOK, map[string]any{"items": items})
}

func (s *Server) loadPlayerLinePoints(ctx context.Context, playerID string, clubIDs []string) ([]playerLinePointsSummary, error) {
	items := make([]playerLinePointsSummary, 0, len(clubIDs))
	if len(clubIDs) == 0 {
		return items, nil
	}
	metas, err := s.readActiveClubMeta(ctx, clubIDs)
	if err != nil {
		return nil, err
	}
	for _, clubID := range clubIDs {
		meta, ok := metas[clubID]
		if !ok {
			continue
		}
		members, err := s.readClubMembers(ctx, clubID, meta.Mode)
		if err != nil {
			return nil, err
		}
		total, isAgent := summarizeAgentLinePoints(members, playerID)
		if !isAgent {
			continue
		}
		items = append(items, playerLinePointsSummary{
			ClubID: meta.ClubID, ClubName: meta.Name, Role: "agent", RoleLabel: clubRoleLabel("agent"),
			SelfPoints: total.Self, DownlinePoints: total.Downline, TotalPoints: total.Self + total.Downline, DownlineCount: total.Count,
		})
	}
	sort.SliceStable(items, func(i, j int) bool {
		if items[i].ClubName != items[j].ClubName {
			return items[i].ClubName < items[j].ClubName
		}
		return items[i].ClubID < items[j].ClubID
	})
	return items, nil
}
