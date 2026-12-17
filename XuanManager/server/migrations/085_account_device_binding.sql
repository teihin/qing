-- +xuan Statement
-- 账号—原生设备公钥绑定（Android/iOS 共用）：一个账号绑定一把持久 P-256 设备公钥。
-- 首次绑定在注册成功或已有账号密码校验通过后写入；之后只接受同一公钥，换设备由后台解绑。
-- 保留旧的 mgr_ios_device_binding 表做历史迁移来源，不删除数据。
CREATE TABLE IF NOT EXISTS mgr_account_device_binding (
  account VARCHAR(64) CHARACTER SET ascii COLLATE ascii_general_ci NOT NULL,
  device_pub_hash CHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
  device_pub TEXT NOT NULL,
  device_id VARCHAR(128) NOT NULL DEFAULT '',
  platform VARCHAR(16) NOT NULL DEFAULT '',
  bound_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  last_seen DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (account),
  KEY idx_account_device_hash (device_pub_hash)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
-- +xuan Statement
-- 迁移已有 iOS 绑定（不改写原表，便于回滚核对）。
INSERT IGNORE INTO mgr_account_device_binding
(account, device_pub_hash, device_pub, device_id, platform, bound_at, last_seen)
SELECT account, device_pub_hash, device_pub, device_id, platform, bound_at, last_seen
FROM mgr_ios_device_binding
