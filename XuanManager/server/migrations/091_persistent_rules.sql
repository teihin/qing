-- +xuan Statement
CREATE TABLE IF NOT EXISTS mgr_persistent_rules (
  id TINYINT UNSIGNED NOT NULL PRIMARY KEY,
  title VARCHAR(64) NOT NULL DEFAULT '持续规则',
  content_gzip LONGBLOB NOT NULL,
  content_encoding VARCHAR(16) NOT NULL DEFAULT 'gzip',
  content_format VARCHAR(32) NOT NULL DEFAULT 'cocos-richtext-v1',
  content_sha256 CHAR(64) NOT NULL,
  content_chars INT UNSIGNED NOT NULL DEFAULT 0,
  content_bytes INT UNSIGNED NOT NULL DEFAULT 0,
  compressed_bytes INT UNSIGNED NOT NULL DEFAULT 0,
  version BIGINT UNSIGNED NOT NULL DEFAULT 0,
  enabled TINYINT(1) NOT NULL DEFAULT 1,
  updated_by VARCHAR(64) NOT NULL DEFAULT '',
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci

-- +xuan Statement
INSERT INTO mgr_module (parent_id, code, name, route, icon, sort_order, visible, status) VALUES
  (30, 'configuration.persistent_rules', '持续规则', '/configuration/persistent-rules', 'rules', 15, 1, 'enabled')
ON DUPLICATE KEY UPDATE parent_id = VALUES(parent_id), name = VALUES(name), route = VALUES(route), icon = VALUES(icon), sort_order = VALUES(sort_order), visible = VALUES(visible), status = VALUES(status)

-- +xuan Statement
INSERT INTO mgr_permission (module_id, code, name, action, description, status) VALUES
  ((SELECT id FROM mgr_module WHERE code = 'configuration.persistent_rules'), 'configuration.persistent_rules.view', '查看持续规则', 'view', '查看游戏内「秩序规则」弹窗当前配置的富文本内容', 'enabled'),
  ((SELECT id FROM mgr_module WHERE code = 'configuration.persistent_rules'), 'configuration.persistent_rules.update', '修改持续规则', 'update', '编辑并保存游戏内「秩序规则」富文本内容，保存时自动清洗标签并压缩存储', 'enabled')
ON DUPLICATE KEY UPDATE module_id = VALUES(module_id), name = VALUES(name), action = VALUES(action), description = VALUES(description), status = VALUES(status)

-- +xuan Statement
INSERT IGNORE INTO mgr_role_permission (role_id, permission_id)
SELECT 1, id FROM mgr_permission WHERE code IN ('configuration.persistent_rules.view', 'configuration.persistent_rules.update')