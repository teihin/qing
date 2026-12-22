-- 俱乐部长期不活跃成员清理：踢出俱乐部成员需要单独授权，默认只授予超级管理员（role_id=1）。
-- 查看清理列表沿用已有 game.club.view / game.union.view，不新增读权限。
-- +xuan Statement
INSERT INTO mgr_permission (id, module_id, code, name, action, description, status) VALUES
  (5847, 54, 'game.club.member_kick', '踢出俱乐部成员', 'member_kick', '后台成员清理时可把成员踢出俱乐部（有积分/额度/钻石会按规则清空并回读确认）', 'enabled')
ON DUPLICATE KEY UPDATE module_id = VALUES(module_id), name = VALUES(name), action = VALUES(action), description = VALUES(description), status = VALUES(status)

-- +xuan Statement
INSERT IGNORE INTO mgr_role_permission (role_id, permission_id)
SELECT 1, id FROM mgr_permission WHERE code = 'game.club.member_kick'
