-- +xuan Statement
-- 注册加固：多因子设备指纹，用于识别「同一台机器换密钥反复注册」。
ALTER TABLE mgr_registration_device
  ADD COLUMN fp_key VARCHAR(64) NOT NULL DEFAULT '' COMMENT '多因子设备指纹哈希' AFTER platform

-- +xuan Statement
ALTER TABLE mgr_registration_device
  ADD KEY idx_fp_time (fp_key, last_seen)
