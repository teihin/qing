-- +xuan Statement
ALTER TABLE mgr_automation_robot ADD COLUMN personality VARCHAR(16) NOT NULL DEFAULT '' AFTER intelligence

-- +xuan Statement
UPDATE mgr_automation_robot
SET personality = ELT(1 + MOD(id, 3), 'aggressive', 'conservative', 'veteran')
WHERE personality = ''
