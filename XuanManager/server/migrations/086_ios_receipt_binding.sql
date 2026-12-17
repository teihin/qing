-- iOS 收据与设备公钥一对一绑定：一份收据只能给一台设备注册，防止导出共享。
CREATE TABLE IF NOT EXISTS mgr_ios_receipt_binding (
  receipt_hash CHAR(64) NOT NULL,
  device_key_hash CHAR(64) NOT NULL,
  account VARCHAR(64) NOT NULL DEFAULT '',
  bundle_id VARCHAR(128) NOT NULL DEFAULT '',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (receipt_hash),
  KEY idx_device (device_key_hash),
  KEY idx_account (account)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
