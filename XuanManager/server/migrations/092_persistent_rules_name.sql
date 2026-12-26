-- +xuan Statement
UPDATE mgr_module SET name = '秩序规则' WHERE code = 'configuration.persistent_rules'

-- +xuan Statement
UPDATE mgr_permission SET name = '查看秩序规则' WHERE code = 'configuration.persistent_rules.view'

-- +xuan Statement
UPDATE mgr_permission SET name = '修改秩序规则' WHERE code = 'configuration.persistent_rules.update'

-- +xuan Statement
ALTER TABLE mgr_persistent_rules MODIFY COLUMN title VARCHAR(64) NOT NULL DEFAULT '秩序规则'
