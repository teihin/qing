-- +xuan Statement
-- 注册安全通道：按设备公钥哈希做配额与审计（deviceId 是自报的，不能当身份）。
CREATE TABLE IF NOT EXISTS mgr_registration_device (
  pubkey_hash CHAR(64) NOT NULL COMMENT '设备公钥 sha256 十六进制',
  platform VARCHAR(16) NOT NULL DEFAULT '' COMMENT 'android/ios/web',
  trust TINYINT NOT NULL DEFAULT 0 COMMENT '0 未验证 1 软件 2 硬件 3 硬件+平台证明',
  first_seen DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  last_seen DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  reg_count INT NOT NULL DEFAULT 0,
  status TINYINT NOT NULL DEFAULT 1 COMMENT '1 正常 0 封禁',
  PRIMARY KEY (pubkey_hash),
  KEY idx_last_seen (last_seen)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
