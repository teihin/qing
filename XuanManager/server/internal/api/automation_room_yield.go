package api

import (
	"net/http"
	"strconv"
	"strings"
	"time"
)

type agentRoomYieldClaimRequest struct {
	RoomID  int64 `json:"room_id"`
	RoundID int64 `json:"round_id"`
	RobotID int64 `json:"robot_id"`
}

// handleAgentRoomYieldClaim 是"给真人让座"的轻量令牌：
// 同一房间同一轮只批准一台机器人离桌让座（TTL 15 秒），其余机器人本轮正常续入。
// 客户端本地另有确定性兜底，网络不可用也不会全部同时离桌。
func (s *Server) handleAgentRoomYieldClaim(w http.ResponseWriter, r *http.Request, agent agentIdentity) {
	var input agentRoomYieldClaimRequest
	if !decodeJSON(w, r, &input) {
		return
	}
	if input.RoomID <= 0 || input.RoundID < 0 {
		writeError(w, http.StatusBadRequest, "INVALID_PARAMETERS", "房间或局号不正确")
		return
	}
	key := strconv.FormatInt(input.RoomID, 10) + ":" + strconv.FormatInt(input.RoundID, 10)
	now := time.Now()
	s.roomYieldMu.Lock()
	if s.roomYieldTokens == nil {
		s.roomYieldTokens = map[string]time.Time{}
	}
	for k, expires := range s.roomYieldTokens {
		if now.After(expires) {
			delete(s.roomYieldTokens, k)
		}
	}
	if _, exists := s.roomYieldTokens[key]; exists {
		s.roomYieldMu.Unlock()
		writeData(w, http.StatusOK, map[string]any{"grant": false, "reason": "already_yielded_this_round"})
		return
	}
	s.roomYieldTokens[key] = now.Add(15 * time.Second)
	s.roomYieldMu.Unlock()
	s.logger.Info("room yield token granted", "workerId", agent.WorkerID, "roomId", input.RoomID,
		"roundId", input.RoundID, "robotId", input.RobotID)
	writeData(w, http.StatusOK, map[string]any{"grant": true, "reason": "ok", "key": strings.TrimSpace(key)})
}
