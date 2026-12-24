package api

import (
	"context"
	"database/sql"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"strconv"
	"strings"
	"sync"
	"time"
	"unicode"
	"unicode/utf8"
)

// 游戏内「伙牌举报」提交接口：客户端直接请求 XuanManager（经 :28800/xuanmanager 转发），
// 不经过游戏服 reqHallCommand。后台负责校验、按配置扣钻、写入管理库 mgr_report_request，
// 后台「举报申请」页面直接展示这条记录。

const (
	reportConsumeCode        = "举报"
	reportSubmitMaxPlayers   = 10
	reportSubmitMaxDescRunes = 200
	reportSubmitContext      = "举报"
	reportRefundContext      = "举报退回"
)

var reportSubmitMu sync.Mutex

var reportTimeZone = func() *time.Location {
	if loc, err := time.LoadLocation("Asia/Shanghai"); err == nil {
		return loc
	}
	return time.FixedZone("Asia/Shanghai", 8*3600)
}()

type submitReportRequest struct {
	ReporterID        string   `json:"reporterId"`
	RoomID            string   `json:"roomId"`
	Round             int64    `json:"round"`
	ReportedPlayerIDs []string `json:"reportedPlayerIds"`
	Description       string   `json:"description"`
}

type normalizedReportSubmission struct {
	ReporterID        string
	RoomID            int64
	Round             int64
	ReportedPlayerIDs []string
	Description       string
}

type submitReportResponse struct {
	ReportID int64  `json:"reportId"`
	Cost     int64  `json:"cost"`
	Stone    int64  `json:"stone"`
	Message  string `json:"message"`
}

func setPublicReportCORS(w http.ResponseWriter) {
	w.Header().Set("Access-Control-Allow-Origin", "*")
	w.Header().Set("Access-Control-Allow-Methods", "POST, OPTIONS")
	w.Header().Set("Access-Control-Allow-Headers", "Content-Type")
	w.Header().Set("Access-Control-Max-Age", "600")
}

func (s *Server) handlePublicSubmitReportOptions(w http.ResponseWriter, _ *http.Request) {
	setPublicReportCORS(w)
	w.Header().Set("Cache-Control", "no-store, max-age=0")
	w.WriteHeader(http.StatusNoContent)
}

func normalizeReportPlayerID(raw string) (string, error) {
	value := strings.TrimSpace(raw)
	if len(value) != 6 {
		return "", errors.New("玩家 ID 必须是 6 位数字")
	}
	for _, char := range value {
		if char < '0' || char > '9' {
			return "", errors.New("玩家 ID 必须是 6 位数字")
		}
	}
	return value, nil
}

func normalizeReportRoomID(raw string) (int64, error) {
	value := strings.TrimSpace(raw)
	if value == "" || len(value) > 10 {
		return 0, errors.New("房间号不正确")
	}
	for _, char := range value {
		if char < '0' || char > '9' {
			return 0, errors.New("房间号不正确")
		}
	}
	parsed, err := strconv.ParseInt(value, 10, 64)
	if err != nil || parsed <= 0 || parsed > 4294967295 {
		return 0, errors.New("房间号不正确")
	}
	return parsed, nil
}

func normalizeSubmitReportRequest(input submitReportRequest) (normalizedReportSubmission, error) {
	out := normalizedReportSubmission{}
	reporterID, err := normalizeReportPlayerID(input.ReporterID)
	if err != nil {
		return out, errors.New("举报人 ID 不正确")
	}
	roomID, err := normalizeReportRoomID(input.RoomID)
	if err != nil {
		return out, err
	}
	if input.Round <= 0 || input.Round > 1000000 {
		return out, errors.New("牌局局数不正确")
	}
	seen := map[string]bool{}
	ids := make([]string, 0, len(input.ReportedPlayerIDs))
	for _, raw := range input.ReportedPlayerIDs {
		id, idErr := normalizeReportPlayerID(raw)
		if idErr != nil {
			return out, idErr
		}
		if seen[id] {
			continue
		}
		seen[id] = true
		ids = append(ids, id)
	}
	if len(ids) == 0 {
		return out, errors.New("请选择要举报的玩家")
	}
	if len(ids) > reportSubmitMaxPlayers {
		return out, fmt.Errorf("一次最多举报 %d 名玩家", reportSubmitMaxPlayers)
	}
	description := strings.TrimSpace(input.Description)
	if description == "" {
		return out, errors.New("请输入举报描述")
	}
	if utf8.RuneCountInString(description) > reportSubmitMaxDescRunes {
		return out, errors.New("举报描述不能超过 200 字")
	}
	for _, char := range description {
		if unicode.IsControl(char) {
			return out, errors.New("举报描述不能包含换行或控制字符")
		}
	}
	out.ReporterID = reporterID
	out.RoomID = roomID
	out.Round = input.Round
	out.ReportedPlayerIDs = ids
	out.Description = description
	return out, nil
}

func (s *Server) reportConsumeStone(ctx context.Context) (int64, error) {
	state, err := s.queryStoneConsumePrice(ctx)
	if err != nil {
		return 0, err
	}
	for _, item := range state.Items {
		if item.Code == reportConsumeCode {
			if item.Stone < 0 {
				return 0, errors.New("举报费用配置不正确")
			}
			return int64(item.Stone), nil
		}
	}
	return 0, errors.New("未找到举报费用配置")
}

func (s *Server) handlePublicSubmitReportRequest(w http.ResponseWriter, r *http.Request) {
	setPublicReportCORS(w)
	w.Header().Set("Cache-Control", "no-store, max-age=0")

	var input submitReportRequest
	if !decodeJSON(w, r, &input) {
		return
	}
	normalized, err := normalizeSubmitReportRequest(input)
	if err != nil {
		writeError(w, http.StatusBadRequest, "INVALID_REPORT", err.Error())
		return
	}

	reportSubmitMu.Lock()
	defer reportSubmitMu.Unlock()

	ctx, cancel := context.WithTimeout(r.Context(), 18*time.Second)
	defer cancel()

	reporter, err := s.readPlayerStoneState(ctx, normalized.ReporterID)
	if errors.Is(err, sql.ErrNoRows) {
		writeError(w, http.StatusNotFound, "REPORTER_NOT_FOUND", "没有找到举报人的游戏账号")
		return
	}
	if err != nil {
		s.logger.Error("read report reporter", "error", err, "reporterId", normalized.ReporterID)
		writeError(w, http.StatusInternalServerError, "QUERY_ERROR", "读取举报人信息失败，请稍后重试")
		return
	}

	cost, err := s.reportConsumeStone(ctx)
	if err != nil {
		s.logger.Error("read report consume price", "error", err)
		writeError(w, http.StatusInternalServerError, "CONFIG_ERROR", "读取举报钻石费用失败，请稍后重试")
		return
	}

	stoneAfter := reporter.Stone
	if cost > 0 {
		if reporter.Stone < cost {
			writeError(w, http.StatusBadRequest, "INSUFFICIENT_STONE",
				fmt.Sprintf("钻石不足，本次举报需要 %d 钻石", cost))
			return
		}
		operationContext := reportSubmitContext
		result, callErr := s.callGameCommand(ctx, "异步_增加_玩家_钻石", map[string]any{
			"guuid": normalized.ReporterID, "stone_number": -cost, "context": operationContext,
		})
		if callErr != nil {
			s.logger.Error("deduct report stone", "error", callErr, "reporterId", normalized.ReporterID, "context", operationContext)
			writeError(w, http.StatusBadGateway, "STONE_DEDUCT_FAILED", "扣除钻石失败，请稍后重试")
			return
		}
		if result.RetCode != 512 {
			message := gameCommandErrorMessage(result, "扣除钻石失败")
			if gameCommandResultEmpty(result) {
				message = "游戏服暂未开放钻石扣减命令，请联系管理员"
			}
			writeError(w, http.StatusBadRequest, "STONE_DEDUCT_REJECTED", message)
			return
		}
		stoneAfter = reporter.Stone - cost
		var deductResult struct {
			Stone int64 `json:"stone"`
		}
		if unmarshalErr := json.Unmarshal(result.RetResult, &deductResult); unmarshalErr == nil && deductResult.Stone >= 0 {
			stoneAfter = deductResult.Stone
		}
	}

	now := time.Now().In(reportTimeZone)
	playerList := strings.Join(normalized.ReportedPlayerIDs, ",") + ","
	insertResult, err := s.db.ExecContext(ctx, `INSERT INTO mgr_report_request
(room_id, round_no, reporter_id, reporter_name, player_list, description, date, time, created_at)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)`,
		normalized.RoomID, normalized.Round, normalized.ReporterID, reporter.Name,
		playerList, normalized.Description, now.Format("2006-01-02"), now.Format("15:04:05"), now.Format("2006-01-02 15:04:05"))
	if err != nil {
		s.logger.Error("insert report request", "error", err, "reporterId", normalized.ReporterID, "roomId", normalized.RoomID)
		if cost > 0 {
			refundCtx, refundCancel := context.WithTimeout(context.Background(), 8*time.Second)
			defer refundCancel()
			refundResult, refundErr := s.callGameCommand(refundCtx, "异步_增加_玩家_钻石", map[string]any{
				"guuid": normalized.ReporterID, "stone_number": cost, "context": reportRefundContext,
			})
			if refundErr != nil || refundResult.RetCode != 512 {
				s.logger.Error("refund report stone", "error", refundErr, "reporterId", normalized.ReporterID, "cost", cost)
				writeError(w, http.StatusInternalServerError, "REPORT_SAVE_FAILED", "举报保存失败，钻石未能自动退回，请联系客服处理")
				return
			}
			writeError(w, http.StatusInternalServerError, "REPORT_SAVE_FAILED", "举报保存失败，已退回钻石，请稍后重试")
			return
		}
		writeError(w, http.StatusInternalServerError, "REPORT_SAVE_FAILED", "举报保存失败，请稍后重试")
		return
	}
	reportID, _ := insertResult.LastInsertId()
	writeData(w, http.StatusOK, submitReportResponse{
		ReportID: reportID,
		Cost:     cost,
		Stone:    stoneAfter,
		Message:  "举报成功！",
	})
}
