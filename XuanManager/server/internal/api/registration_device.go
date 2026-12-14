package api

import (
	"context"
	"crypto/sha256"
	"database/sql"
	"encoding/hex"
	"strings"
	"time"
)

// registrationStableKey 把系统级稳定设备标识压成配额 key。
// iOS 是 Keychain UUID，Android 是 SSAID；Web 是本地 ID（清数据会变）。
func registrationStableKey(platform, deviceID string) string {
	deviceID = strings.TrimSpace(deviceID)
	if deviceID == "" {
		return ""
	}
	platform = strings.ToLower(strings.TrimSpace(platform))
	sum := sha256.Sum256([]byte("xuanmanager:registration:stable:" + platform + ":" + deviceID))
	return hex.EncodeToString(sum[:])
}

// ensureRegistrationDevice 在认证通过后登记设备公钥（只记哈希）。
func (s *Server) ensureRegistrationDevice(ctx context.Context, deviceKey, platform string) error {
	return s.ensureRegistrationDeviceWithFingerprint(ctx, deviceKey, platform, "")
}

// ensureRegistrationDeviceWithFingerprint 额外记录多因子指纹，供聚合风控使用。
func (s *Server) ensureRegistrationDeviceWithFingerprint(ctx context.Context, deviceKey, platform, fingerprint string) error {
	if s.db == nil || len(deviceKey) != 64 {
		return nil
	}
	_, err := s.db.ExecContext(ctx, `INSERT INTO mgr_registration_device
(pubkey_hash, platform, fp_key, last_seen) VALUES (?, ?, ?, NOW())
ON DUPLICATE KEY UPDATE platform = VALUES(platform), last_seen = NOW(),
  fp_key = IF(VALUES(fp_key) = '', fp_key, VALUES(fp_key))`, deviceKey, platform, fingerprint)
	return err
}

// registrationFingerprintAllowed 按多因子指纹聚合：同一台机器换密钥反复注册会被计数。
// 空指纹（旧包 / iOS）直接放行，避免把没升级的客户端挡掉。
func (s *Server) registrationFingerprintAllowed(ctx context.Context, fingerprint string, limit int, window time.Duration) (bool, string) {
	fingerprint = strings.TrimSpace(fingerprint)
	if fingerprint == "" {
		return true, ""
	}
	if limit <= 0 || window <= 0 || s.db == nil {
		return true, ""
	}
	var devices int
	err := s.db.QueryRowContext(ctx, `SELECT COUNT(*) FROM mgr_registration_device
WHERE fp_key = ? AND last_seen >= ?`, fingerprint, time.Now().Add(-window)).Scan(&devices)
	if err != nil {
		// 库异常放行：不能让统计失败阻断正常注册。
		return true, ""
	}
	if devices >= limit {
		return false, "FINGERPRINT_RATE_LIMIT"
	}
	return true, ""
}

// registrationDeviceAllowed 检查设备公钥在 window 小时内的成功注册数是否达到 limit。
func (s *Server) registrationDeviceAllowed(ctx context.Context, deviceKey string, limit int, window time.Duration) (bool, string) {
	if deviceKey == "" {
		return false, "DEVICE_REQUIRED"
	}
	if limit <= 0 || window <= 0 || s.db == nil || s.registrationGuard == nil {
		return true, ""
	}
	var status int
	err := s.db.QueryRowContext(ctx,
		`SELECT status FROM mgr_registration_device WHERE pubkey_hash = ? LIMIT 1`, deviceKey).
		Scan(&status)
	if err != nil && err != sql.ErrNoRows {
		// 库异常时放行，注册本身还要写游戏库，没必要在这里 500。
		return true, ""
	}
	if err == nil {
		if status != 1 {
			return false, "DEVICE_BLOCKED"
		}
	}
	used, _, countErr := s.registrationGuard.countOK(ctx, registrationDimensionDevice, deviceKey, time.Now().Add(-window))
	if countErr == nil && used >= limit {
		return false, "DEVICE_RATE_LIMIT"
	}
	return true, ""
}

// registrationStableDeviceAllowed 检查稳定设备（重装不变）在窗口内的成功注册数。
func (s *Server) registrationStableDeviceAllowed(ctx context.Context, stableKey string, limit int, window time.Duration) (bool, string) {
	if stableKey == "" {
		// 客户端拿不到稳定标识时只按设备公钥算，不影响注册。
		return true, ""
	}
	if limit <= 0 || window <= 0 || s.registrationGuard == nil {
		return true, ""
	}
	used, _, err := s.registrationGuard.countOK(ctx, registrationDimensionStable, stableKey, time.Now().Add(-window))
	if err == nil && used >= limit {
		return false, "STABLE_DEVICE_RATE_LIMIT"
	}
	return true, ""
}

// recordRegistrationDevice 成功注册后累加设备计数。
func (s *Server) recordRegistrationDevice(ctx context.Context, deviceKey string) {
	if s.db == nil || len(deviceKey) != 64 {
		return
	}
	writeCtx, cancel := context.WithTimeout(ctx, 3*time.Second)
	defer cancel()
	if _, err := s.db.ExecContext(writeCtx, `UPDATE mgr_registration_device
SET reg_count = reg_count + 1, last_seen = NOW() WHERE pubkey_hash = ?`, deviceKey); err != nil {
		s.logger.Warn("record registration device failed", "error", err)
	}
}
