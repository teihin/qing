-- +xuan Statement
-- KBE 登录票据（lt1.*）：XuanManager 签发，KBE interfaces 用主库条件 UPDATE 原子消费。
-- 只存 SHA-256(明文票据) 的小写十六进制摘要，不存明文；时间以 MySQL UNIX_TIMESTAMP() 为准。
-- status: 0=有效 1=已消费 2=已吊销；used_at IS NULL 表示尚未消费。
CREATE TABLE IF NOT EXISTS mgr_login_ticket (
  ticket_hash      CHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
  account          VARCHAR(64) CHARACTER SET ascii COLLATE ascii_general_ci NOT NULL,
  platform         VARCHAR(16) NOT NULL DEFAULT '',
  attest_trust     TINYINT NOT NULL DEFAULT 0,
  device_key_hash  VARCHAR(64) NOT NULL DEFAULT '',
  issued_at        BIGINT NOT NULL,
  expires_at       BIGINT NOT NULL,
  used_at          BIGINT NULL,
  used_by          VARCHAR(32) NULL,
  status           TINYINT NOT NULL DEFAULT 0,
  PRIMARY KEY (ticket_hash),
  KEY idx_account (account),
  KEY idx_expires (expires_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
