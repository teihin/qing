-- +xuan Statement
-- iOS 设备公钥绑定：一个账号绑定一把持久 P-256 设备公钥（Secure Enclave 私钥不导出）。
-- 首次绑定在注册成功或已有账号密码校验通过后写入；之后只接受同一公钥，换设备由后台解绑。
CREATE TABLE IF NOT EXISTS mgr_ios_device_binding (
  account VARCHAR(64) CHARACTER SET ascii COLLATE ascii_general_ci NOT NULL,
  device_pub_hash CHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
  device_pub TEXT NOT NULL,
  device_id VARCHAR(128) NOT NULL DEFAULT '',
  platform VARCHAR(16) NOT NULL DEFAULT 'ios',
  bound_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  last_seen DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (account),
  KEY idx_ios_device_hash (device_pub_hash)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
