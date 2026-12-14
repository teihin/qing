package api

import (
	"context"
	"net/http"
)

type registrationOutcome struct {
	Status  int
	Data    map[string]any
	Code    string
	Message string
}

func registrationFailure(status int, code, message string) registrationOutcome {
	return registrationOutcome{Status: status, Code: code, Message: message}
}

func registrationSuccess(data map[string]any) registrationOutcome {
	return registrationOutcome{Status: http.StatusCreated, Data: data}
}

// createRegistration 是入口统一调用的薄包装，测试可替换落库实现。
func (s *Server) createRegistration(ctx context.Context, input gameRegistrationRequest, ip, ipHash, deviceKey, stableKey string) registrationOutcome {
	if s.regCreateOverride != nil {
		return s.regCreateOverride(ctx, input, ip, ipHash, deviceKey)
	}
	return s.createGameRegistration(ctx, input, ip, ipHash, deviceKey, stableKey)
}

// createGameRegistration 是 HTTP 与 WS 两条入口共用的注册核心。
// 只负责业务与落库，不再做传输层校验（验证码、PoW、设备配额在各自入口完成）。
func (s *Server) createGameRegistration(ctx context.Context, input gameRegistrationRequest, ip, ipHash, deviceKey, stableKey string) registrationOutcome {
	registration, err := normalizeGameRegistration(input)
	if err != nil {
		return registrationFailure(http.StatusBadRequest, "INVALID_REGISTRATION", err.Error())
	}

	if s.cfg.RegInvitationRequired && registration.InvitationCode == "" {
		return registrationFailure(http.StatusBadRequest, "INVALID_REGISTRATION", "邀请码必须是 6 位数字")
	}

	upperChain := registrationUpperChain{}
	if registration.InvitationCode != "" {
		var validInvitation bool
		upperChain, validInvitation, err = s.registrationInvitationUpperChain(ctx, registration.InvitationCode)
		if err != nil {
			s.logger.Error("validate game registration invitation", "error", err)
			return registrationFailure(http.StatusInternalServerError, "REGISTRATION_FAILED", "暂时无法验证邀请码，请稍后再试")
		}
		if !validInvitation {
			return registrationFailure(http.StatusBadRequest, "INVALID_INVITATION_CODE", "邀请码无效，请核对后重试")
		}
	}

	registrationConn, err := s.db.Conn(ctx)
	if err != nil {
		s.logger.Error("reserve game registration database connection", "error", err)
		return registrationFailure(http.StatusInternalServerError, "REGISTRATION_FAILED", "暂时无法检查注册资料，请稍后再试")
	}
	defer registrationConn.Close()

	nicknameLockName := registrationNicknameLockName(registration.Nickname)
	locked, err := acquireRegistrationNicknameLock(ctx, registrationConn, nicknameLockName)
	if err != nil {
		s.logger.Error("acquire game registration nickname lock", "error", err)
		return registrationFailure(http.StatusInternalServerError, "REGISTRATION_FAILED", "暂时无法检查昵称，请稍后再试")
	}
	if !locked {
		return registrationFailure(http.StatusServiceUnavailable, "REGISTRATION_BUSY", "注册请求较多，请稍后再试")
	}
	defer s.releaseRegistrationNicknameLock(registrationConn, nicknameLockName)

	exists, err := gameNicknameExists(ctx, registrationConn, registration.Nickname)
	if err != nil {
		s.logger.Error("check game registration nickname", "error", err)
		return registrationFailure(http.StatusInternalServerError, "REGISTRATION_FAILED", "暂时无法检查昵称，请稍后再试")
	}
	if exists {
		return registrationFailure(http.StatusConflict, "ACCOUNT_UNAVAILABLE", "账号或昵称不可用，请更换后重试")
	}

	exists, err = gameLoginNameExists(ctx, registrationConn, registration.LoginName)
	if err != nil {
		s.logger.Error("check game registration login name", "error", err)
		return registrationFailure(http.StatusInternalServerError, "REGISTRATION_FAILED", "暂时无法检查登录账号，请稍后再试")
	}
	if exists {
		return registrationFailure(http.StatusConflict, "ACCOUNT_UNAVAILABLE", "账号或昵称不可用，请更换后重试")
	}

	// 旧游戏登录链路要求 third_marketing_info.player_wxpwd 保存 MySQL MD5。
	// 明文密码只作为 SQL 参数传入，不记录日志、审计或接口响应。
	antiTheftValue := 0
	deviceID := ""
	var devicePlatform any
	bindingRevision := int64(0)
	if registration.AntiTheftEnabled {
		antiTheftValue = 1
		deviceID = registration.DeviceID
		devicePlatform = registration.DevicePlatform
		bindingRevision = 1
	}
	result, err := registrationConn.ExecContext(ctx, `INSERT INTO kbedm.third_marketing_info
(date, time, upper_guuid, upper2_guuid, upper3_guuid, player_wxid, player_wxname, player_wxpwd, status, level,
 anti_theft_on, device_id, device_platform, device_version, device_bound_at, binding_revision)
VALUES (CURDATE(), CURTIME(), ?, ?, ?, ?, ?, MD5(?), '', 0, ?, ?, ?, ?, IF(? = 1, NOW(), NULL), ?)`,
		upperChain.Direct, upperChain.Second, upperChain.Third,
		registration.LoginName, registration.Nickname, registration.Password,
		antiTheftValue, deviceID, devicePlatform, registration.DeviceVersion, antiTheftValue, bindingRevision)
	if err != nil {
		if isDuplicateKey(err) {
			return registrationFailure(http.StatusConflict, "ACCOUNT_UNAVAILABLE", "账号或昵称不可用，请更换后重试")
		}
		s.logger.Error("create game registration", "error", err, "loginName", registration.LoginName)
		return registrationFailure(http.StatusInternalServerError, "REGISTRATION_FAILED", "注册失败，请稍后再试")
	}
	id, err := result.LastInsertId()
	if err != nil {
		s.logger.Error("read game registration id", "error", err, "loginName", registration.LoginName)
		return registrationFailure(http.StatusInternalServerError, "REGISTRATION_FAILED", "注册已写入但返回结果异常，请勿重复提交")
	}
	if err := s.savePlayerLoginPassword(ctx, registration.LoginName, registration.Password, playerPasswordSourceRegistration); err != nil {
		s.logger.Error("save registration login password", "error", err, "loginName", registration.LoginName)
	}

	upperIDs := upperChain.IDs()
	lowerCountsRefreshed := true
	if err := refreshRegistrationLowerCounts(ctx, registrationConn, upperIDs); err != nil {
		lowerCountsRefreshed = false
		s.logger.Error("refresh registration lower counts", "error", err, "registrationId", id, "upperChain", upperIDs)
		go s.retryRegistrationLowerCounts(upperIDs)
	}

	s.audit(ctx, nil, "game.registration.create", "third_marketing_info", numericID(id),
		map[string]any{
			"invitationCode":   registration.InvitationCode,
			"loginName":        registration.LoginName,
			"nickname":         registration.Nickname,
			"avatarIndex":      registration.AvatarIndex,
			"antiTheftEnabled": registration.AntiTheftEnabled,
			"devicePlatform":   registration.DevicePlatform,
			"deviceVersion":    registration.DeviceVersion,
		}, nil, map[string]any{
			"registrationId":       id,
			"upperChain":           upperIDs,
			"lowerCountsRefreshed": lowerCountsRefreshed,
		}, 0, "游戏账号注册成功", ip)
	go s.applyRegistrationAvatar(id, registration.AvatarIndex)
	s.registrationGuard.record(ctx, registrationEvent{
		IPHash:    ipHash,
		DeviceKey: deviceKey,
		StableKey: stableKey,
		LoginName: registration.LoginName,
		Result:    registrationResultOK,
	})
	s.recordRegistrationDevice(context.Background(), deviceKey)
	s.logger.Info("registration completed", "loginName", registration.LoginName, "registrationId", id, "remote", ip)
	return registrationSuccess(map[string]any{
		"registrationId":   id,
		"invitationCode":   registration.InvitationCode,
		"loginName":        registration.LoginName,
		"nickname":         registration.Nickname,
		"avatarIndex":      registration.AvatarIndex,
		"antiTheftEnabled": registration.AntiTheftEnabled,
		"message":          registrationSuccessMessage(registration.AntiTheftEnabled),
	})
}
