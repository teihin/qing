-- 批量测回：在房中的机器人先打完当前局，退出后再自动从俱乐部撤回机器人池。
-- release_pending=1 表示「已提交测回，等终端退出后完成撤回」。
ALTER TABLE mgr_automation_robot
  ADD COLUMN release_pending TINYINT NOT NULL DEFAULT 0 AFTER desired_status;
