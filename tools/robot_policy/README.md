# 机器人拟人决策器训练脚本

方案和背景见 `docs/memory/topics/robot-human-policy.md`。

## 约束

- 原始牌局数据只在正式服务器上导出、清洗、训练，不落到本机、不进 git。
- 仓库只保留脚本和模型结构说明；导出的 CSV、玩家哈希、模型指标留在服务器 `/www/.xuanmanager/policy/`。
- 模型输入只用决策时可得的信息：自己的手牌、公开动作/下注、圈次、余额、人设；**不使用对手隐藏牌**。
- 当前数据没有角色可用动作串，训练用动作序列和注额近似；运行时由 worker 用真实角色串做遮罩。

## 服务器环境

```bash
mkdir -p /www/.xuanmanager/policy/{scripts,data,runs,models}
python3 -m venv /www/.xuanmanager/policy/venv
/www/.xuanmanager/policy/venv/bin/pip install --upgrade \
  "pip==21.3.1" "setuptools==59.6.0" "wheel==0.37.1"
/www/.xuanmanager/policy/venv/bin/pip install \
  "numpy==1.19.5" "pandas==1.1.5" "scipy==1.5.4" \
  "scikit-learn==0.24.2" "lightgbm==3.3.5"
```

## 1. 数据审计

先用一天数据验证 join、remark 解析、手牌反推和动作分布：

```bash
cd /www/.xuanmanager/policy/scripts
set -a; . /www/.xuanmanager/runtime.env; set +a
/www/.xuanmanager/policy/venv/bin/python build_dataset.py \
  --start-date 2026-11-26 --end-date 2026-11-26 \
  --limit 20000 --out-prefix audit_1126
```

看 `data/audit_1126_audit.json`：

- `rounds_parse_failed` 是否接近 0；
- `rows` 与 `actions_total` 的比例；
- `skipped` 里 `robot/test/missing_round` 的占比；
- `strong_2card_fold.fold_rate` 是否符合预期（真人拿到强牌前两圈不会大量直接弃）。

## 2. 全量导出

```bash
... build_dataset.py \
  --start-date 2026-11-22 --end-date 2026-12-05 \
  --out-prefix dataset_v1
```

默认按 `id` 分页、每批 2 万条、失败重连重试。正式库是 MyISAM，不要并发扫全表；避开业务高峰。

输出：

- `data/dataset_v1.csv`：每行一个动作，含 `date/room/round/action_id/user_hash/label` 和特征列。
- `data/dataset_v1_audit.json`：数据审计。
- `data/policy_salt.txt`：玩家哈希盐，权限 600，不能离开服务器。

## 3. 训练与导出

```bash
... train_model.py \
  --data /www/.xuanmanager/policy/data/dataset_v1.csv \
  --model-out /www/.xuanmanager/policy/models/human_policy_v1.json \
  --run-dir /www/.xuanmanager/policy/runs/v1 \
  --personas 4
```

当前 v1 使用 k=4 人设：紧/弃牌多（70 人）、均衡偏激进（129 人）、松/多敲（35 人）、偏休/少跟（141 人）。

产出：

- `models/human_policy_v1.json`：worker 用的树模型（不含玩家明细）。
- `runs/v1/metrics.json`：时间切分指标、混淆矩阵、强牌弃牌率、Top 特征。
- `runs/v1/feature_importance.csv`。

切分：默认 `<= 2026-11-26` 训练、`11-27` 验证、`>= 11-28` 测试；验证集不足 1000 行时自动改为按日期比例切分。

## 4. 模型格式

```json
{
  "version": "human_policy_v1",
  "classes": ["丢", "休", "跟", "敲", "大"],
  "feature_names": ["card_count", "fen_hi", "..."],
  "persona_features": ["p_fold_rate", "..."],
  "persona_centroids": [[...], "..."],
  "trees": [{"c": 0, "n": {"f": 3, "t": 0.5, "l": {"v": -0.1}, "r": {"v": 0.2}}}],
  "metrics": {}
}
```

- 每棵树只输出一个类别的分数，`c` 是类别下标。
- 叶子 `{"v": score}`，内部节点 `{"f": feature_index, "t": threshold, "l": left, "r": right}`。
- worker 推理：所有树按 `c` 累加叶子分，5 类做 softmax；特征顺序必须与 `feature_names` 一致。
- 特征里没有字符串，所有 one-hot/数值都已在训练时展开；worker 需要按同样的特征顺序组装。

## 5. 已知口径

- `xiazhu_count` 1/2/3 对应动作时手牌前 2/3/4 张；导出时会检查手牌长度，不足则跳过。
- 机器人账号按 `webcm.mgr_automation_robot.nickname` 排除；测试号按名称含 `测试/test/worker` 排除。
- `label` 只保留 丢/休/跟/敲/大；`挨/未` 等忽略。
- 真人数据的 `usr_round_score.score`、`final_state` 是局后结果，不能作为特征。
- 人设由训练集玩家风格聚类得到；验证/测试里的新玩家按最近簇分配，连续特征用簇中心，和运行时一致。

## 资产清单与备份（2026-12-08）

- **模型**：`XuanManager/agent-client/models/human_policy_v*.json` 已入库（v1/v6/v7）。
  它们只含树结构、特征名、persona 质心和离线指标，不含玩家数据。
- **脚本**：`build_dataset.py`、`game_rules.py`、`train_model.py`、`train_amount_model.py`、
  `report_ab.py` 已入库；线上 A/B 统计脚本与仓库副本一致。
- **原始牌局数据不进程库**：`dataset_v*.csv` 含 `user_hash` 与对局明细，按上面的约束
  只留在正式服务器 `/www/.xuanmanager/policy/data/`。换机器前需要先把它拷走：

  ```bash
  # 在旧服务器
  tar czf /tmp/policy_data_$(date +%Y%m%d).tgz -C /www/.xuanmanager/policy data models runs
  # 拉回本地或新服务器
  scp -P 2233 -i ~/.ssh/id_ed25519_newserver \
    client_update@8.153.70.197:/tmp/policy_data_*.tgz .
  ```

- 训练产物（`runs/v*/`、`train_*.log`）同样只在服务器；关键指标已写进模型 JSON 的
  `metrics` 字段，可作为退化对比基线。
