package api

import (
	"context"
	"database/sql"
	"errors"
	"fmt"
	"net/http"
	"strings"
	"time"
)

// 玩家管理列表的俱乐部上下分：与客服托管上下分共用 runClubMemberGoldChange。
// 实际效果是修改 tbl_Account.sm_club_gold / sm_club_gold2 中该俱乐部的积分，
// 而不是旧 balance-adjustments 修改的平台金币；默认同时按 1:100 同步盟主额度。

const clubMemberGoldMaxAmount int64 = 1_000_000_000

type adjustPlayerClubGoldRequest struct {
	ClubID         string `json:"clubId"`
	Action         string `json:"action"`
	Amount         int64  `json:"amount"`
	SyncUnionQuota bool   `json:"syncUnionQuota"`
}

type playerClubGoldAdjustmentResult struct {
	PlayerID        string `json:"playerId"`
	PlayerName      string `json:"playerName"`
	ClubID          string `json:"clubId"`
	ClubName        string `json:"clubName"`
	Action          string `json:"action"`
	Amount          int64  `json:"amount"`
	Delta           int64  `json:"delta"`
	BalanceBefore   *int64 `json:"balanceBefore"`
	Balance         *int64 `json:"balance"`
	BalanceVerified bool   `json:"balanceVerified"`
	RetCode         int    `json:"retCode"`
	SyncUnionQuota  bool   `json:"syncUnionQuota"`
	QuotaSyncError  string `json:"quotaSyncError"`
	Context         string `json:"context"`
	Message         string `json:"message"`
}

type clubMemberGoldState struct {
	ClubID     string
	ClubName   string
	ClubMode   string
	PlayerID   string
	PlayerName string
	Balance    *int64
}

func (s *Server) handleAdjustPlayerClubGold(w http.ResponseWriter, r *http.Request, p principal) {
	playerID, err := normalizeGamePlayerID(r.PathValue("playerId"))
	if err != nil {
		writeError(w, http.StatusBadRequest, "INVALID_PLAYER_ID", err.Error())
		return
	}
	var input adjustPlayerClubGoldRequest
	if !decodeJSON(w, r, &input) {
		return
	}
	clubID, err := normalizeClubID(input.ClubID)
	if err != nil {
		writeError(w, http.StatusBadRequest, "INVALID_CLUB_ID", err.Error())
		return
	}
	action := strings.ToLower(strings.TrimSpace(input.Action))
	if action != "up" && action != "down" {
		writeError(w, http.StatusBadRequest, "INVALID_ADJUSTMENT_ACTION", "请选择上分或下分")
		return
	}
	if input.Amount < 1 || input.Amount > clubMemberGoldMaxAmount {
		writeError(w, http.StatusBadRequest, "INVALID_ADJUSTMENT_AMOUNT", "单次上下分必须是 1 到 1,000,000,000 的整数积分")
		return
	}

	delta := input.Amount
	verb := "上分"
	if action == "down" {
		delta = -input.Amount
		verb = "下分"
	}

	playerBalanceMutationMu.Lock()
	defer playerBalanceMutationMu.Unlock()
	ctx, cancel := context.WithTimeout(r.Context(), 25*time.Second)
	defer cancel()

	before, err := s.readClubMemberGoldState(ctx, clubID, playerID)
	if errors.Is(err, sql.ErrNoRows) {
		writeError(w, http.StatusNotFound, "CLUB_MEMBER_NOT_FOUND", "玩家不在该俱乐部，或俱乐部已停用，请刷新玩家列表后重试")
		return
	}
	if err != nil {
		if s.logger != nil {
			s.logger.Error("read club member gold before adjustment", "error", err, "clubId", clubID, "playerId", playerID)
		}
		writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取玩家俱乐部积分失败")
		return
	}
	if action == "down" {
		if before.Balance == nil {
			writeError(w, http.StatusBadRequest, "INSUFFICIENT_CLUB_GOLD", "玩家在该俱乐部暂无积分记录，无法下分")
			return
		}
		if input.Amount > *before.Balance {
			writeError(w, http.StatusBadRequest, "INSUFFICIENT_CLUB_GOLD", "下分数量不能超过玩家在该俱乐部的当前积分")
			return
		}
	}

	operationContext := gameOperationContext("admin-club-gold")
	auditRequest := map[string]any{
		"clubId": clubID, "playerId": playerID, "action": action, "amount": input.Amount,
		"delta": delta, "source": "admin_player_list", "context": operationContext,
		"syncUnionQuota": input.SyncUnionQuota,
	}
	auditBefore := map[string]any{"clubId": before.ClubID, "clubName": before.ClubName, "clubMode": before.ClubMode, "balance": before.Balance}
	outcome, callErr := s.runClubMemberGoldChange(ctx, clubID, playerID, delta, operationContext, input.SyncUnionQuota)
	if callErr != nil {
		if s.logger != nil {
			s.logger.Error("adjust player club gold command failed", "error", callErr, "clubId", clubID, "playerId", playerID, "context", operationContext)
		}
		s.audit(ctx, &p, "game.club.member_gold_adjust", "game_club_member", clubID+":"+playerID,
			auditRequest, auditBefore, nil, 502, "游戏服务未确认上下分成功", clientIP(r))
		writeError(w, http.StatusBadGateway, "CLUB_GOLD_COMMAND_FAILED", "游戏服务未确认上下分成功，请先刷新俱乐部积分核对，切勿重复提交")
		return
	}
	if !outcome.Accepted() {
		message := strings.TrimSpace(outcome.RejectedMessage)
		if message == "" {
			message = "上下分被游戏服务拒绝"
		}
		s.audit(ctx, &p, "game.club.member_gold_adjust", "game_club_member", clubID+":"+playerID,
			auditRequest, auditBefore, map[string]any{"retCode": outcome.RetCode}, 400, message, clientIP(r))
		writeError(w, http.StatusBadRequest, "CLUB_GOLD_REJECTED", message)
		return
	}

	afterState, verified := s.waitForClubMemberGold(ctx, clubID, playerID, before.Balance, delta)
	balance := afterState.Balance
	if balance == nil {
		balance = before.Balance
	}
	displayName := strings.TrimSpace(before.PlayerName)
	if displayName == "" {
		displayName = playerID
	}
	displayClub := strings.TrimSpace(before.ClubName)
	if displayClub == "" {
		displayClub = clubID
	}
	message := fmt.Sprintf("玩家 %s（%s）在俱乐部 %s（%s）%s %d 积分成功", displayName, playerID, displayClub, clubID, verb, input.Amount)
	if !verified {
		message = fmt.Sprintf("游戏服已受理玩家 %s 在俱乐部 %s %s %d 积分，但暂未回读到积分变化，请刷新核对，切勿重复提交", displayName, displayClub, verb, input.Amount)
	}
	auditMessage := message
	if outcome.QuotaSyncError != "" {
		auditMessage += "；盟主额度同步失败：" + outcome.QuotaSyncError
	} else if outcome.QuotaSyncSkipped {
		auditMessage += "；俱乐部额度全局停用，已跳过盟主额度同步"
	}
	auditCode := 0
	if !verified {
		auditCode = 500
	}
	auditAfter := map[string]any{
		"retCode": outcome.RetCode, "balance": balance, "balanceVerified": verified,
		"quotaSyncError": outcome.QuotaSyncError, "quotaSyncSkipped": outcome.QuotaSyncSkipped,
	}
	s.audit(ctx, &p, "game.club.member_gold_adjust", "game_club_member", clubID+":"+playerID,
		auditRequest, auditBefore, auditAfter, auditCode, auditMessage, clientIP(r))
	writeData(w, http.StatusOK, playerClubGoldAdjustmentResult{
		PlayerID: playerID, PlayerName: displayName, ClubID: clubID, ClubName: displayClub,
		Action: action, Amount: input.Amount, Delta: delta,
		BalanceBefore: before.Balance, Balance: balance, BalanceVerified: verified,
		RetCode: outcome.RetCode, SyncUnionQuota: input.SyncUnionQuota && !outcome.QuotaSyncSkipped,
		QuotaSyncError: outcome.QuotaSyncError, Context: operationContext, Message: message,
	})
}

// readClubMemberGoldState 校验俱乐部仍启用、玩家仍属于该俱乐部，并按 club_mode 读取正确的一份积分字段。
func (s *Server) readClubMemberGoldState(ctx context.Context, clubID, playerID string) (clubMemberGoldState, error) {
	metas, err := s.readActiveClubMeta(ctx, []string{clubID})
	if err != nil {
		return clubMemberGoldState{}, err
	}
	meta, ok := metas[clubID]
	if !ok {
		return clubMemberGoldState{}, sql.ErrNoRows
	}
	args := []any{playerID, clubID, clubID, clubID, clubID, clubID}
	var state clubMemberGoldState
	state.ClubID = meta.ClubID
	state.ClubName = meta.Name
	state.ClubMode = meta.Mode
	state.PlayerID = playerID
	var name string
	var make, join, make2, join2, manage sql.NullString
	var gold, gold2 any
	err = s.db.QueryRowContext(ctx, `SELECT a.sm_guuid, COALESCE(a.sm_name, ''),
COALESCE(a.sm_club_make, ''), COALESCE(a.sm_club_join, ''), COALESCE(a.sm_club_make2, ''),
COALESCE(a.sm_club_join2, ''), COALESCE(a.sm_club_manage, ''), a.sm_club_gold, a.sm_club_gold2
FROM kbedm.tbl_Account a
WHERE a.sm_guuid = ? AND (`+membershipAnyColumnSQL("a")+`)
LIMIT 1`, args...).Scan(&state.PlayerID, &name, &make, &join, &make2, &join2, &manage, &gold, &gold2)
	if err != nil {
		return state, err
	}
	if !containsClubID(make.String, clubID) && !containsClubID(join.String, clubID) &&
		!containsClubID(make2.String, clubID) && !containsClubID(join2.String, clubID) &&
		!containsClubID(manage.String, clubID) {
		return state, sql.ErrNoRows
	}
	state.PlayerName = strings.TrimSpace(name)
	state.Balance = clubMemberGoldBalance(gold, gold2, clubID, meta.Mode)
	return state, nil
}

func clubMemberGoldBalance(gold, gold2 any, clubID, clubMode string) *int64 {
	if isSecondaryClubMode(strings.TrimSpace(clubMode)) {
		if value := clubGoldFrom(gold2, clubID); value != nil {
			return value
		}
		return clubGoldFrom(gold, clubID)
	}
	if value := clubGoldFrom(gold, clubID); value != nil {
		return value
	}
	return clubGoldFrom(gold2, clubID)
}

// waitForClubMemberGold 与客服一致短轮询回读：旧命令 512/1280 都只是回执，观察余额变化后才算确认。
func (s *Server) waitForClubMemberGold(ctx context.Context, clubID, playerID string, before *int64, delta int64) (clubMemberGoldState, bool) {
	hasExpected := before != nil
	var expected int64
	if hasExpected {
		expected = *before + delta
	}
	var last clubMemberGoldState
	lastRead := false
	for attempt := 0; attempt < 6; attempt++ {
		if attempt > 0 {
			timer := time.NewTimer(300 * time.Millisecond)
			select {
			case <-ctx.Done():
				timer.Stop()
				return last, false
			case <-timer.C:
			}
		}
		state, err := s.readClubMemberGoldState(ctx, clubID, playerID)
		if err != nil {
			continue
		}
		last = state
		lastRead = true
		if state.Balance == nil {
			continue
		}
		if !hasExpected {
			return state, true
		}
		if *state.Balance == expected || *state.Balance != *before {
			return state, true
		}
	}
	if lastRead {
		return last, false
	}
	return clubMemberGoldState{}, false
}
