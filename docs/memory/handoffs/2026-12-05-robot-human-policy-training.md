# 2026-12-05 机器人拟人决策器 v1 训练交接

## 目录 / 分支

- 仓库：`/Volumes/SSD/qing`
- 分支：`codex/club-ui`
- 正式服务器：`8.153.70.197`（`154.37.155.17` 是测试服，数据不能用）

## 目标

用正式服真实玩家牌局训练一个「当前手牌/局面下真人通常怎么操作」的动作先验模型，后续与现有挣赢/挣输策略合成，让机器人打得像人。

## 已完成

- 方案与数据口径：[topics/robot-human-policy.md](../topics/robot-human-policy.md)。
- 服务器训练环境：`/www/.xuanmanager/policy/venv`，Python 3.6.8，numpy 1.19.5 / pandas 1.1.5 / scipy 1.5.4 / scikit-learn 0.24.2 / lightgbm 3.3.5 / pymysql 1.0.2。
- 脚本：`tools/robot_policy/`，已部署到 `/www/.xuanmanager/policy/scripts/robot_policy/`。
  - `build_dataset.py`：分页只读导出、join、remark 解析、按圈次反推 2/3/4 张手牌、机器人/测试号过滤、审计。
  - `train_model.py`：人设聚类、LightGBM 多分类、时间切分、强牌弃牌率、JSON 树导出与导出校验。
  - `evaluate_player_holdout.py`：留出 20% 玩家做冷启动评估。
- 数据：
  - 动作 397,583 条，局记录 260,373 条，样本 393,680 行。
  - join 缺失 0、remark 解析失败 0、机器人动作排除 3,897 条。
  - 日期 2026-11-22 ~ 11-28 为主，12-05 只有 140 行。
- 模型：
  - `/www/.xuanmanager/policy/models/human_policy_v1.json`（2.56 MB，58 个运行时可得特征，2,080 棵树，k=4 人设）。
  - 指标 `/www/.xuanmanager/policy/runs/v1/metrics.json`、`player_holdout.json`、`feature_importance.csv`。
  - 数据 `/www/.xuanmanager/policy/data/dataset_v1.csv`（68 MB）和 `policy_salt.txt`（600 权限）只在服务器。
- 关键指标（运行时安全特征版）：
  - 验证 11-27：41,692 行，Top-1 88.68%，LogLoss 0.2895。
  - 测试 11-28+：12,729 行，Top-1 85.84%，LogLoss 0.3529。
  - 冷启动玩家：1,625 行，Top-1 87.51%，LogLoss 0.3179。
  - 强牌前两圈弃牌率：验证 31.76%/29.43%，测试 30.02%/25.92%，冷启动 26.15%/23.03%（实际/模型）。
  - JSON 树与 LightGBM 预测最大误差 3.86e-6。
- 人设 k=4：紧/弃牌多 70 人、均衡偏激进 129 人、松/多敲 35 人、偏休/少跟 141 人。
- 运行时已接：
  - `policy.js` 已实现（模型加载、58 特征、合法性遮罩、意图合成、温度采样）。
  - `client.js` 已接 `safeDecide`、动作历史、弃牌座位、自己上一手/动作次数。
  - `policy.env` 默认全部机器人 `blend`、权重 0.3、人设 1；`off` 重启即回滚。
  - 本地模型 `agent-client/models/human_policy_v1.json`；测试服/正式服后台静态 `/xuanmanager/policy-model/human_policy_v1.json` 已放好（测试 URL 实测 200/2.5MB）。
  - 强牌保护已收窄：只有牌型分≥9、对子或四张保护线才拦弃；`2+10` 这类弱牌可以正常丢，避免“为保护而硬送”。
- 正式服已部署：
  - `/www/.xuanmanager/agent-client` 的 `client.js`/`policy.js`/`policy.env`/模型已替换，旧 `client.js` 备份为 `client.js.bak-policy-*`。
  - srv-01 / srv-02 已于 22:06 重启，9 个客户端加载模型；日志无模型异常，已有真人模型决策记录。

### 2026-12-05 22:55 v2 训练与陷阱牌 dry-run

- v2 模型：`/www/.xuanmanager/policy/models/human_policy_v2.json`（2,275 棵树，58 特征，强牌样本权重 4 倍），指标在 `runs/v2/`。
  - 验证 88.61%、测试 85.78%、冷启动 87.69%（和 v1 基本持平）。
  - 四张强牌动作分布：验证丢 8.5% / 真人 8.8%，测试丢 6.7% / 真人 8.0%，冷启动丢 7.3% / 真人 9.1%；比 v1 明显更接近真人。
  - 但“膏药对+9、当前角色没有跟/敲”这一手，v2 最想选的仍是“跟”（非法），合法动作里偏向“休”；纯模型仍需合法动作感知训练，强牌保护暂时不能删。
- 陷阱牌：
  - 新增 `pair_trap.js`：按 `next_order` 分组，`group k = next_order[i*N+k]`，严格组 `click=11+k`。
  - 目标：前两张牌型分≥8、整手第 2/3 名；没有合适目标就不配牌。
  - `policy.env` 已设 `XUAN_PAIR_LOSE_MODE=trap-dry`、`XUAN_PAIR_DRY_ACCOUNT=worker019`；dry-run 只记录，不实际配牌。
- **阻塞项（已解决）**：`worker016~019`（本次 4 台）先前没有服务端 `查询_房间_游戏_信息` 权限，日志 `769（账号可能未开通）`，拿不到 `next_order`。用户已在后台开通；重启清掉 `roomInfoDenied` 后 `worker019` 已能拿到 `牌桌快照：4 人，4 人手牌可见`。
- dry-run 首个有效目标（23:00:21）：
  - `陷阱牌 dry-run：下一局目标 click=12，组1 开9 整手9（3:4 1:5 1:6 0:10）；全场最强 组2 开2 整手17（0:4 1:8 2:4 1:7）`
  - 含义：前两张 9 点（看起来能打），整手 9 < 全场 17（摊牌打不过）；dry-run 只记录，不实际配牌。
- 服务端确认（2026-12-06）：
  - `click=11~18` 是严格组，`k = click - 11`（0-based）；`N` 是实际在座人数。
  - 4 人桌只合法 `click=11~14`；`next_order` 32 张只使用前 16 张；`click=17` 越界，不会配牌。
  - 申请到开局之间 `next_order` 不变；配牌成功时 `now_pai` 的**集合**等于目标组，顺序可能被 `_apply_hands/_rearrange_pai/_reverse_pai` 重排，不能按数组顺序比。
  - `512/GC_OK` 只代表登记，不代表成功；yellow 的 `yield_pai` 只重排同一手 4 张，不增删；空座不建组。
  - 关键对照：00:46:28 `click=13` 实际 round3 集合 `[3:4,0:2,2:12,0:12]` 正好等于 **N=4 组2** `[2:12,0:2,0:12,3:4]`；说明严格组逻辑本身有效，**我们之前按 N=8 取组是错的**（target 日志里的 N=8 组2 不是服务端实际组的组2）。已改回按实际在座人数分组。
  - 服务端同时说“正式服当前申请被清空，实际没有执行严格组逻辑”；最新 N=4 测试仍未匹配，需服务端修复申请保留后重测。
  - 客户端已改为 N=4；另加了临时 `XUAN_TRAP_FIXED_CLICK` 调试入口，用于固定 click 单次验证。
  - **2026-12-06 01:30 click=13 N=4 单次验证成功**：
    - 目标组2 `[2:6,2:10,3:7,1:9]`，实际第2局 `[1:9,2:10,2:6,3:7]`，集合命中（顺序重排）。
    - 目标组2 `[1:6,1:7,3:9,3:4]`，实际第3局 `[1:7,3:9,1:6,3:4]`，集合命中。
    - 结论：服务端申请保留已修复；N=4/click=13/组2 正确；比较按集合。
  - 当前 `XUAN_TRAP_FIXED_CLICK=13` 仍在、`worker019` 目标 -1000；验证完成后应关闭固定 click（0）并在后台 UI 把目标改 0，或继续保持实际 trap 跑。
  - 直接改库 `profit_target=0` 会被后台回写成 `-1000`（已试两次）；要停止争输必须在后台 UI 把 worker019 目标改 0 或停止机器人。
- 当前线上仍跑 v1 + 强牌保护；v2 未替换，等权限和 dry-run 验证后再切。
- v3 近似合法动作（2026-12-06）：
  - 在 58 特征上增加 `legal_diu/xiu/gen/qiao/da` 近似特征，共 63 个；训练 `human_policy_v3.json`，指标在 `runs/v3/`。
  - 验证 88.77%、测试 85.70%、冷启动 87.08%；四张强牌丢牌率仍约 8.5%/6.9%/7.3%，和 v2 接近；`legal_gen` 进入前 30 重要特征。
  - v4：对 `legal_gen=0 + 四张强牌` 样本再 20 倍加权；验证 88.36%、测试 85.15%、冷启动 85.85%，弱于 v3。
  - 关键一手“膏药对+9、角色没有跟/敲”：v3 仍给 `跟 0.878`，v4 更偏 `跟 0.954`；近似 legal_gen/过采样反而把“跟”学重了，不能替代真实角色串。
  - 结论：v3/v4 都不部署；v1+强牌保护继续。要纯模型必须拿真实决策时的 role/合法动作（或服务端 masked loss 数据），当前 `usr_paipu_log` 没有。
- 真实 role 数据（2026-12-06）：
  - 新增 `real_decisions.jsonl` 采集非自己的 `当前_玩家_消息`（role/注额/余额/芒果/休芒）；目前 128 行、12 个 guuid，**全部是机器人**，说明当前桌没有真人。
  - 历史 raw log 扫描到 **808 条非机器人 role 样本**，来自 4 个真人 guuid（756590、887525、525883、457577），角色包括 `丢休敲大不不`、`丢不敲大跟滚`、`看牌/搓牌`。
  - 这是 v5 的真实 role 数据源；需要写 `build_role_dataset.py`：raw log 去重 + 按 guuid/时间对齐 `usr_paipu_log` 动作 + `usr_round_score` 手牌，过滤机器人，生成带真实 role 的样本。
  - v5（2026-12-06）：`enrich_role_dataset.py` 从 raw log 去重出 143 条真人 role，按时间对齐到 `usr_paipu_log` 后 **96 条**能对应动作，写入 `dataset_v5.csv`（`role_known=1`）。
  - 训练 `human_policy_v5.json`（64 特征：58+5 legal+role_known，真人 role 20 倍权重）：验证 88.70%、测试 85.86%，强牌分布接近 v2；但“膏药对+9、角色没有跟/敲”仍给 `跟 0.843`，强牌保护仍不能删。96 条真实 role 太少，v5 不部署。
  - 结论：v3/v4/v5 均不部署；v1+强牌保护继续。要纯模型，必须让 KBE 在 `usr_paipu_log`/动作日志为所有真人写入真实 role（393k 级），或持续采集真人同桌。
- 2026-12-06 用户最终口径：**role 是这一手的决策范围，不需要训练模型猜 role**；模型首选动作不在 role 内时，若 `大` 可用且加得起，就点**最小大**；大不可用才继续跟/敲/丢。
  - `policy.js` 已加通用回退：模型首选非法 → `da` 最小档（`canRaise` 校验）；膏药对+9 那一手输出 `大 96`，理由 `模型跟不可用→最小大`。
  - v3/v4/v5 不需要用于 role 修正；线上 v1 + 强牌保护 + 该回退即可。真实 role 数据仍可留作后续 v6，但不再阻塞。

### 2026-12-05 22:25 强牌误弃事件（已修）

- 牌局：room 310096 第 4 局，奋斗（worker019 / 911200）手牌 `[0,12],[1,7],[2,7],[0,7]`，按牌型是 **膏药对 + 9 点**，最终弃牌 -48；对手是 9 点 / 6 点。
- 日志原文：22:25:12 `WARN 轮到我 3 秒还没出牌，兜底过牌`；这一手不是模型选择丢，是 Worker 超时兜底。
- 根因 1：22:25:09 先到 `搓牌_决策_东家_决策_第三次_下注_状态` 中间态，被当成下注窗口排了定时器；真正的 `东家_决策_第三次` 到达时 `state.actionTimer` 非空，`scheduleAction` 直接返回；旧定时器没跑出动作，3 秒兜底先 `reqPass`。
- 根因 2：训练 `pot_amount` 用“当前桌面注额”，线上却用了 `all_bei_shu` 总底池（121 vs 48）；模型看到异常大底池，给出 **99.7% 丢**；四张 `protect_big` 没有硬保护。
- 修复：
  - `client.js`：跳过 `搓牌_决策/搓牌_等待` 中间态；新 `turnKey` 直接取消旧 `actionTimer` 再排；有 `actionTimer` 时兜底不抢；兜底阈值 3 秒改 5 秒。
  - `policy.js`：`pot_amount` 改用 `tableBet`/`genScore`（当前注额）；四张 `protect_big` 禁止乱丢；极强牌（`fen_hi>=13`）能加注就加注；加不起时休/跟，不丢。
  - 重放：该手 `大 96`，不再弃；弱牌 `2+10` 仍可丢；余额不足时 `休`，不丢。
- 部署：`client.js` sha256 `7fc58b...`、`policy.js` sha256 `a9d1b2...`；22:31 重启 srv-01/02，13 个客户端加载；无模型异常。

## 重要口径

- `xiazhu_score` 对「大」是加注后的总额、`money_score` 是动作后的余额；训练已还原为动作前跟注额/余额，避免泄漏动作。
- 数据没有角色可用动作串，训练用动作序列/注额近似；运行时必须用真实角色串做遮罩。
- 不使用对手隐藏牌，只用公开动作/下注/圈次/余额/人设。
- `xiazhu_count` 1/2/3 对应动作时手牌 2/3/4 张，已审计成立。

## 未完成 / 下一步

1. 已部署到正式服 `/www/.xuanmanager/agent-client` 并重启 srv-01/srv-02；接下来做正式牌桌观察，重点看弱牌弃牌是否自然、强牌型是否不再乱丢。
2. 全部机器人一起上（用户明确要求）：`policy.env` 默认 `mode=blend`、`weight=0.3`、`persona=1`；neutral 实际是模型 0.7 + 规则 0.3，win/lose 才是模型 0.3 + 意图效用。
3. 每日看整体净分曲线、目标达成率、单局最大损失、强牌前两圈弃牌率、动作分布、模型回退次数。
4. 异常时把 `policy.env` 改 `XUAN_POLICY_MODE=off` 并重启 Worker；模型加载/推理异常会自动回退规则。
5. 如果实盘偏松/偏凶，先调 `XUAN_POLICY_WEIGHT`（0.2~0.5）或按簇分人设，不要直接改模型。
6. 后续可补：按人设给不同机器人分簇、动作序列特征、模型月度重训。

## 复现命令

```bash
ssh -p 2233 -i ~/.ssh/id_ed25519_newserver client_update@8.153.70.197
set -a; . /www/.xuanmanager/runtime.env; set +a
cd /www/.xuanmanager/policy/scripts/robot_policy
/www/.xuanmanager/policy/venv/bin/python build_dataset.py \
  --start-date 2026-11-22 --end-date 2026-12-05 \
  --out-prefix dataset_v1 --out-dir /www/.xuanmanager/policy/data
/www/.xuanmanager/policy/venv/bin/python train_model.py \
  --data /www/.xuanmanager/policy/data/dataset_v1.csv \
  --model-out /www/.xuanmanager/policy/models/human_policy_v1.json \
  --run-dir /www/.xuanmanager/policy/runs/v1 --personas 4
/www/.xuanmanager/policy/venv/bin/python evaluate_player_holdout.py \
  --data /www/.xuanmanager/policy/data/dataset_v1.csv \
  --run-dir /www/.xuanmanager/policy/runs/v1 --personas 4
```
