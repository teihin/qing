-- 游戏内伙牌举报提交记录：由 XuanManager 公开接口写入（管理库账号无游戏库 usr_report_info 写权限）。
CREATE TABLE IF NOT EXISTS mgr_report_request (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  room_id INT UNSIGNED NOT NULL DEFAULT 0,
  round_no INT UNSIGNED NOT NULL DEFAULT 0,
  reporter_id VARCHAR(50) NOT NULL DEFAULT '',
  reporter_name VARCHAR(128) NOT NULL DEFAULT '',
  player_list VARCHAR(250) NOT NULL DEFAULT '',
  description TEXT,
  date VARCHAR(20) NOT NULL DEFAULT '',
  time VARCHAR(10) NOT NULL DEFAULT '',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_report_request_date (date),
  KEY idx_report_request_room (room_id),
  KEY idx_report_request_reporter (reporter_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
