-- +xuan Statement
-- L1：稳定设备维度（iOS Keychain UUID / Android SSAID），用于识别“删 App 重装”。
ALTER TABLE mgr_registration_event
  ADD COLUMN stable_key VARCHAR(64) NOT NULL DEFAULT '' COMMENT '稳定设备哈希' AFTER device_key

-- +xuan Statement
ALTER TABLE mgr_registration_event
  ADD KEY idx_stable_time (stable_key, created_at)

-- +xuan Statement
-- L2 fallback=受限账号时打标；后续资金/提现接口可据此限制。
ALTER TABLE mgr_registration_device
  ADD COLUMN restricted TINYINT NOT NULL DEFAULT 0 COMMENT '1=受限账号（设备证明失败 fallback）' AFTER trust
