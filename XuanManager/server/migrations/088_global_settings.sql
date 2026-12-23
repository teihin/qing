-- 系统配置 → 全局设置：系统全局 HASH 配置的统一列表（首项：是否启用俱乐部额度）。
-- 模块/权限使用自增 id，权限按稳定 code 授权超级管理员；不写死可能被占用的数字 id。
-- +xuan Statement
INSERT INTO mgr_module (parent_id, code, name, route, icon, sort_order, visible, status) VALUES
  (30, 'configuration.global_settings', '全局设置', '/configuration/global-settings', 'global-settings', 5, 1, 'enabled')
ON DUPLICATE KEY UPDATE parent_id = VALUES(parent_id), name = VALUES(name), route = VALUES(route), icon = VALUES(icon), sort_order = VALUES(sort_order), visible = VALUES(visible), status = VALUES(status)

-- +xuan Statement
INSERT INTO mgr_permission (module_id, code, name, action, description, status) VALUES
  ((SELECT id FROM mgr_module WHERE code = 'configuration.global_settings'), 'configuration.global_settings.view', '查看全局设置', 'view', '查看系统全局 HASH 配置列表', 'enabled'),
  ((SELECT id FROM mgr_module WHERE code = 'configuration.global_settings'), 'configuration.global_settings.update', '修改全局设置', 'update', '修改系统全局 HASH 配置并写入审计', 'enabled')
ON DUPLICATE KEY UPDATE module_id = VALUES(module_id), name = VALUES(name), action = VALUES(action), description = VALUES(description), status = VALUES(status)

-- +xuan Statement
INSERT IGNORE INTO mgr_role_permission (role_id, permission_id)
SELECT 1, id FROM mgr_permission WHERE code IN ('configuration.global_settings.view', 'configuration.global_settings.update')
