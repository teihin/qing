# NG Poker 牌九机器人：现状、训练方案与后加规则交接（给接手重设计/重训的模型）

- 日期：2026-12-17
- 仓库：`/Volumes/SSD/qing`，分支 `codex/club-ui`
- 生产服务器：`8.153.70.197`，部署目录 `/www/.xuanmanager`
- 目标：机器人打牌要**像真人**（自然、不机械、不假），同时保留原有输赢控制/配牌能力。
- 本文件用途：把当前训练方案、训练结果、线上真实表现、**后加的大量规则**、以及已定位的问题完整交代给接手的模型；建议先通读 §1~§5，再看 §6 的改造方案和 §7 的附录规则清单。

---

## 0. 一句话结论（接手前必读）

1. **模型并没有在真正决策**：2026-12-17 抽样正式服最近 2.47 万条决策日志，`refineDecision` 规则命中率 **98.0%~98.9%**；纯模型自己定的只占 1%~2%。
2. **规则是在客服截图反馈上逐条 append 的**：`policy.js` 从 12-07 的 499 行涨到 3,579 行；`refineDecision` 1,981 行、369 个 `if`、234 个 `return`、178 处 note（164 种不同文案）、33 处手调 `Math.random()`。规则互相覆盖、靠“放最前面/加例外”生效。
3. **训练条件和数据确实有缺**：对手可见明牌、逐家本圈动作、真实底皮/带入、芒果状态、合法动作（role）、分底皮归一化金额目标等缺失或失真；动作标签只有 丢/休/下注 三类，跟/大/敲混在一起。
4. **模型泛化差且已过时**：v7 测试集动作准确率 70.92%（v6 81.05%）；测试集下注金额中位误差 22.58（v6 6.78）；12-08 之后未再训练，期间只改规则。
5. **评测全绿不代表像真人**：`regress-all.js` / `audit-rules.js` / `simulate.js` 只是固有案例与自证规则，不能证明“像人”。
6. 结论：要重新设计/重训。**先解耦规则、别让它覆盖模型；再补条件重训 v8；再用真实留出牌局评测 + 灰度。** 具体见 §6。

---

## 1. 系统与运行时决策链路

### 1.1 组件与文件

| 文件 | 作用 |
|---|---|
| `XuanManager/agent-client/client.js` | KBE 客户端（协议收发）；`strategyContext(role)` 组装决策 ctx；调用 `strategy.decide` → `policy.decide`；`refreshPublicTable` 只暴露对手买出的最后两张有效牌（暗牌不可见）|
| `XuanManager/agent-client/strategy.js` | 牌型/点数/拆牌/牌力表；`handGrade`、`pairFen`、`chooseSplit`、`handStats` 等；`strategy.decide` 仍作为规则兜底/意图逻辑 |
| `XuanManager/agent-client/policy.js` | 加载树模型、`amountFeatures`、`inferAction`、`inferAmount`；`decideAmount` 生成候选；`refineDecision` 是 1,981 行的规则改写器；之后还有 `postChanges` 后置改写 |
| `XuanManager/agent-client/models/human_policy_v6.json` / `human_policy_v7.json` | 当前两种 amount 模型（v7 线上；v6 指标更好）|
| `XuanManager/agent-client/policy.env` | 运行配置（mode/persona/阈值等）|
| `tools/robot_policy/` | 数据导出、训练、评估脚本（见 §2）|
| 生产目录 | `/www/.xuanmanager/agent-client/`；日志 `/www/.xuanmanager/logs/agent-srv-0*.out`；训练数据 `/www/.xuanmanager/policy/{data,runs,models}` |

### 1.2 一次决策的流程（现状）

```
client.js strategyContext(role)
   -> strategy.decide(ctx)                // 规则先做一个 decision（兜底/意图）
   -> policy.decide(ctx, ruleDecision)
        -> amountFeatures(ctx, stats)     // 67 个特征，按 model.feature_names 取值（缺失默认 0）
        -> inferAction(features)          // GBDT 三类：丢 / 休 / 下注
        -> inferAmount(features)          // GBDT 回归：预测下注总额
        -> 在合法候选（跟/敲/大 档位）中选“金额最接近”的候选
        -> refineDecision(input)          // <<< 1,981 行规则；参数只有 chosen 字符串（无概率）
        -> postChanges 后置改写            // 例如 改写 大→休：弱牌不下注
   -> {action, amount, reason}
```

- `refineDecision(input)` 的入参只有 `chosen`（模型选的动作）与各种 ctx，**没有传入模型概率/预测金额置信度**；规则只看局面直接 final return。
- 因此“规则覆盖率 98%+”意味着模型的概率分布和金额预测基本被绕过。
- 决策日志格式：`第 N 局出牌：大 1360（金额模型 丢0.05 休0.00 下注0.95；预测下注 205，候选 大400，选择 大1360；底皮 20，跟注 140，余额 1300（深码）；牌力 11 含主；意图 neutral；人设 1；激进 0.30；芒果 200；九点以上推；角色 丢休敲大不滚，跟注 200，底池 1000）`
  - `金额模型 丢x 休y 下注z` 是模型原始输出；`预测下注`/`候选` 来自模型的金额映射；后面的中文短句就是 `refineDecision` 命中的规则 note。

### 1.3 线上配置（policy.env 摘要）

- `XUAN_POLICY_MODE=amount`（v6/v7 amount 模型）
- `XUAN_POLICY_PERSONA=1` —— **30 台机器人全部人设 1**；模型训练时有 4 个人设簇
- `XUAN_POLICY_WEAK_BET_MIN_FEN=7`
- `XUAN_POLICY_AGGRESSION=auto`（按账号 0.35~0.89 散开）
- 其余大量 `COUNTER_RAISE/CALL_GATE/GAMBLE/MANGO/PAIR_LOSE_MODE=trap` 等，均会被规则使用

### 1.4 关于输赢控制

- `strategy.js` 有 `profitIntent/planRound` 按净分目标决定 win/lose/neutral；`pair_trap.js` 负责“争输陷阱牌”配牌。早已存在于 v6 之前。
- 建议：**配牌/控分只作用于发牌；手牌到手后的动作应遵循统一的人性化策略**。否则“争输/争赢”会让机器人做出违和动作。
- 当前规则层完全不读 `intent`（模型特征也没有），但这层配牌会改变手牌分布，同样影响观感（如总是出现“看起来很能打但实际输”的牌）。

---

## 2. 现有训练方案（v1 → v7）

### 2.1 数据来源

正式库 `kbedm`（MySQL；本地/测试服数据不能用于训练）：

| 表 | 用途 / 关键字段 |
|---|---|
| `kbedm.usr_paipu_log` | 每个玩家每次动作一行：`roomID, round_count, user_guuid, xiazhu_count, xiazhu_type, xiazhu_score, money_score, player_number, time`；标签来源（丢/休/跟/敲/大）|
| `kbedm.usr_round_score` | 每玩家每局一行，`remark` 含最终状态、手牌、庄闲等；`rounds`、`roomID` 用于 join 与手牌重建 |
| `webcm.mgr_automation_robot` | 机器人账号名单，训练排除 |
| 其它 | `usr_total_score`（房间结算/异常过滤）、`usr_hash_info` 等未直接用于训练 |

`remark` 解析（`build_dataset.py::parse_remark`）：`arr[0]` 最终状态、`arr[1]` 前两张/部分牌、`arr[6]` 庄/闲、`arr[7]` 完整四张牌、`arr[8]` `turn_pai`（当前样本几乎恒为 `"00"`，未使用）。

数据口径（已审计的口径，来自 2026-12-05 handoff）：

- `usr_paipu_log`：396,451 行(11-22~12-05)，411 个玩家；
- `xiazhu_score` 是动作后的**累计下注总额**；`大` 是加注后的新总额；`跟` 跟到桌面总额；`敲` 是全下、`money_score` 为 0；`丢/休` 保留原注额；
- `money_score` 是动作后的余额，动作前余额 = 动作后余额 + 本次实际付出；
- `xiazhu_count` 1/2/3 对应动作时手牌 2/3/4 张（已审计成立）；
- 数据是 MyISAM 分页导出、`id` 断点重试；原数据/CSV 不离开正式服。

### 2.2 样本构造（`tools/robot_policy/build_dataset.py`）

- 按 `(roomID, round_count)` 分组，组内按 `usr_paipu_log.id`（时间顺序）重放动作；用 `usr_round_score.remark` 关联每个玩家手牌。
- **手牌按轮次反推**：`n = min(2 + (bet_round - 1), len(hand))`，用 `hand[:n]` 算 `hand_stats`。→ 依赖 `remark` 的 4 张牌顺序等于真实发牌顺序，**存在被扯牌/重排破坏的风险，需验证**。
- 底皮 `unit`：`unit = min(a.bet_score for 丢/休/跟 and bet_score>0)`（本局最小正注），不是读取房间配置的真实底皮/盲注。
- 下注前状态重建：
  - `player_bets[actor]` 记录各家累计注；`table_bet_before = max(player_bets)`；`pot_total_before = sum(player_bets)`；
  - `max_other_bet = max(others)`，`last_bet`；
  - `my_bet_before`、`call_amount = max(0, table_bet_before - my_bet_before)`；
  - `paid = target_total - my_bet_before`；`money_before = money_score + paid`；
  - `pot_odds = call_amount / (pot_total_before + call_amount)`；
  - `players_start/players_left/folds_so_far` 由 active 集合等近似；
  - `is_banker = '庄' in remark[6]`；`position = seat / (players_start-1)`。
- 生成字段（v7 CSV 列，见 §7.3）比实际训练用的列多；**train_amount_model.py 的 feature_columns 只挑 HAND_FEATURES+STATE_FEATURES+own_last_action one-hot+persona**。

### 2.3 训练（`tools/robot_policy/train_amount_model.py`）

- 只跑在正式服务器 `/www/.xuanmanager/policy/venv`（Python 3.6，lightgbm 3.3.5 / pandas 1.1.5 / numpy 1.19.5 / scikit-learn 0.24.2）。
- **动作头**：`action3` = 丢(0) / 休(1) / 下注(2)；LightGBM 多分类 **800 棵树**，`num_leaves=31`, `learning_rate=0.05`, `min_child_samples=100`, `subsample=.8`, `colsample=.8`, `reg_lambda=1`。
- **金额头**：`LGBMRegressor`，目标 `log1p(target_total)`（**原始金额，不是 target_units/unit**），`n_estimators=1000`, `objective=regression_l1`, `num_leaves=31`, `min_child_samples=50`，只在 `action3==2 且 target_total>0` 的样本上训练。
- 样本权重：`1/sqrt(每用户样本数)`，裁剪到 [0.2,5] 再归一化。
- **划分**：`date <= 2026-11-26` 训练、`== 2026-11-27` 验证、`>= 2026-11-28` 测试（时间切分，非随机）。若验证不足 1000 行才按日期前 70% 重切。
- 人设：9 个 persona 统计特征（p_fold_rate/p_rest_rate/p_call_rate/p_knock_rate/p_raise_rate/p_early_fold_rate/p_avg_bet_ratio/p_avg_action_index/p_avg_players_left），k=4 的 KMeans 聚类，导出 centroids + persona one-hot；线上可传 0~3。
- 导出：树模型 JSON（action_trees + amount.trees + feature_names + persona_centroids + metrics），worker `policy.js` 用纯 JS 遍历树推理（`inferAction`/`inferAmount`）。
- 版本：`human_policy_v1..v5` 是 5 类动作（丢/休/跟/敲/大）旧模型；`v6/v7` 起改为 amount（3 类 + 金额回归）。

### 2.4 v6/v7 实际使用的 67 个特征（`models/human_policy_v7.json` feature_names）

手牌类：
`card_count, fen_hi, fen_lo, fen_diff, first_pair_fen, best3_fen, max_single, min_single, is_pair, hi_is_special, has_2, has_8, has_9, has_q, first_has_2, first_has_8, first_has_9, first_has_q, hand_is_big, protect_big, grade, main_count`

局面类：
`bet_round, is_last_round, bet_amount, call_amount, money_left, bet_ratio, unit, bet_units, table_bet_before, table_units, pot_amount, pot_total_before, pot_units, pot_ratio, pot_odds, my_bet_before, my_bet_ratio, max_other_bet, last_bet, players_start, players_left, position, seat, is_banker, folds_so_far, own_action_count, own_last_action_none/丢/休/跟/敲/大(one-hot 6列)`

人设类：
`p_fold_rate, p_rest_rate, p_call_rate, p_knock_rate, p_raise_rate, p_early_fold_rate, p_avg_bet_ratio, p_avg_action_index, p_avg_players_left, persona_0..persona_3`

> 结论：`card_count`/`bet_round`/`is_last_round` 已在（2/3/4 张有区分）；`unit`/`bet_units`/`pot_units`/`table_units`/`stack_units`/各 ratio 已在（底皮比例有部分处理）。
> **没有的**：对手可见明牌、`mangAmount/mangTimes/mangState/xiuMangCount/...`、`raiserRaises/raiserMoney/minOppMoney`、`roundActs`、`role/合法动作`、真实房间底皮/带入、对手逐家动作与逐家下注、对手余额。详见 §3/§5。

### 2.5 复现命令（正式服务器，需先 source runtime.env）

```bash
set -a; . /www/.xuanmanager/runtime.env; set +a
cd /www/.xuanmanager/policy/scripts/robot_policy
# 数据（示例：v1）
/www/.xuanmanager/policy/venv/bin/python build_dataset.py \
  --start-date 2026-11-22 --end-date 2026-12-05 \
  --out-prefix dataset_v1 --out-dir /www/.xuanmanager/policy/data
# v6/v7 金额模型
/www/.xuanmanager/policy/venv/bin/python train_amount_model.py \
  --data /www/.xuanmanager/policy/data/dataset_v6.csv \
  --model-out /www/.xuanmanager/policy/models/human_policy_v6.json \
  --run-dir /www/.xuanmanager/policy/runs/v6 --version human_policy_v6
```

数据文件：`/www/.xuanmanager/policy/data/dataset_v7.csv`（96,643,546 bytes，12-08 15:44）；模型：`/www/.xuanmanager/policy/models/human_policy_v{1..7}.json`；指标：`runs/v{1..7}/metrics.json`。

---

## 3. 训练结果与线上客观指标

### 3.1 各版本指标（dev/test）

| 版本 | 类型 | 特征数 | 验证准确率 | 测试准确率 | 备注 |
|---|---|---|---|---|---|
| v1 | 5类动作 | 58 | 0.8868 | 0.8584 | 首版，2080 棵树；部署过，后被 v6 替换 |
| v2 | 5类动作 | 58 | 0.8861 | 0.8578 | 强牌样本权重 4×；不部署 |
| v3 | 5类动作 | 63 | 0.8877 | 0.8570 | +近似 legal 特征；不部署 |
| v4 | 5类动作 | 63 | 0.8836 | 0.8515 | 强牌权重 20×；不部署 |
| v5 | 5类动作 | 64 | 0.8870 | 0.8586 | +真人 role（仅96条）20×；不部署 |
| **v6** | **3类+金额** | **68** | **0.8418** | **0.8105** | 2388 action 树 + 1000 amount 树；金额中位 AE valid 6.71 / test 6.783；MAE 41.337/41.898；test 实际均值 154.878 vs 预测 127.791 |
| **v7（线上）** | **3类+金额** | **67** | **0.8322** | **0.7092** | action logloss valid 0.3925 / test 0.8671；金额中位 AE valid 6.448 / **test 22.578**；MAE 41.258 / **103.949**；test 实际均值 **300.435** vs 预测 **209.476**；test 实际中位 160 vs 预测 96.566 |

v7 split：train 339,259 / valid 41,692 / test 19,025 行；下注样本 train 124,767 / valid 15,974 / test 9,195。v7 创建时间 `2026-12-08T15:56:52`。

v7 最重要结论：**测试集比验证集准确率掉 12.3 个百分点，金额中位误差放大 3.5 倍、且系统性低估**；v7 在测试集上明显不如 v6，但仍被部署到线上。

### 3.2 为什么上线后更不像人（线上抽样，2026-12-17）

从 `/www/.xuanmanager/logs/agent-srv-0{1,2,4}.out` 各取最新 1 万条左右含“金额模型”的决策行：

| 日志 | 决策数 | 命中 refineDecision（有规则 note）| 占比 |
|---|---|---|---|
| srv-01 | 7,778 | 7,694 | **98.9%** |
| srv-02 | 8,147 | 8,053 | **98.8%** |
| srv-04 | 8,795 | 8,617 | **98.0%** |

汇总动作分布（24,720 条） vs 训练时真人历史分布（11-22~12-05 的 `usr_paipu_log` 396,451 条）：

| 动作 | 线上机器人（12-17）| 真人历史（11月）|
|---|---|---|
| 丢 | 29.8% | 42.6% |
| 休 | 17.9% | 20.3% |
| 大 | **26.0%** | **15.2%** |
| 跟 | 19.9% | 12.6% |
| 敲 | 6.3% | 9.2% |

（日期/房间/注额范围不同，只作方向性参考；但机器人大注比例明显过高，和“对子吃皮发招/两张带主必买/必发招”等规则一致。）

srv-01 最近 10k 决策里规则 note 命中次数 Top：

| 规则 note | 次数 |
|---|---|
| 余额与芒果对不上，歪牌弃 | 1,276 |
| 跟过一手，被反六倍内，继续买 | 722 |
| 两张带主必买，跟 | 632 |
| 两张带主必买，加最小注 | 588 |
| 对子最后说话，大金额发招吃皮 | 466 |
| 三张没成型，不跟大注 | 426 |
| 最后一个说话，不白拿好牌 | 308 |
| 两张超烂（≤4点），不跟大注 | 217 |
| 散牌先休后丢 | 216 |
| 三张只有8点，不跟大注（不该压人）| 200 |
| 弱牌贵注不跟 | 188 |
| 已投六成以上，全下 | 157 |
| 两张没成型，带主也不发招 | 137 |
| 两张牌注小，加最小注看看 | 125 |
| 三张8点小注跟一手 | 123 |

### 3.3 Git 历史（规则膨胀的直接证据）

- `21631478`（2026-12-07 17:29）“机器人真人决策器 v6 与弱牌门槛”：`policy.js` **499 行**，**0 个 `refineDecision`**，**0 个 `Math.random`** —— 干净的“v6 金额模型 + 合法候选映射”。
- 截至 2026-12-17：`policy.js` **3,579 行**；12-08 之后**136 次提交**改过 policy.js、**57 次**改过 strategy.js。
- `refineDecision`（从 line 1599 起）：**1,981 行**，**369 个 `if (`**，**234 个 `return`**，**178 处 `note:`（164 种不同文案）**，**33 处 `Math.random()`**。
- `decideAmount` 在调用 refineDecision 之后还有 3040 行（含大量 `postChanges` 改写，如 `改写 大→休：弱牌不下注`）。

### 3.4 测试/验收工具现状（不能用于证明“像人”）

| 工具 | 检查内容 | 局限 |
|---|---|---|
| `regress-all.js` | 37 牌型 + 23 拆牌 + 117 历史案例×4情境一致性 + 104 个客服挑选 case + 3 防泄漏 | 全是人工挑的案例或“同局面不同上下文一致性”，不是分布准确率 |
| `audit-rules.js`（N=40000）| 随机生成局面，看是否违反**我们自己写的规则** | 自证循环；不是真人标注 |
| `simulate.js`（N=20000）| 随机合法/近似局面、随机的下注/人数/芒果，看动作分布与规则命中 | 生成分布不真实（如 `genScore: call`、`tableBet: myBet+call`、`foldsSoFar:0`），不能代表线上 |
| `kbe 登录票据` 等 | 与本任务无关（平台安全改造）| — |

---

## 4. 当前规则体系：后加的“一堆规则”

### 4.1 结构性问题

- **早 return 的规则阶梯**：`refineDecision` 从头到尾顺序 `if (...) return {chosen, target, note}`，谁先命中谁说了算；后加的规则只能“放最前面”才能生效，导致不断互相覆盖。
- **后置改写**：`decideAmount` 在模型+refineDecision 之后还有十几处强制改写（`postChanges`），例如“无注不许敲/跟→休/丢”“死牌不许敲→…”“带主不弃→跟/敲”“三张8点档不主动喊”“顶配牌偶尔休一手(5%)”。
- **概率手调**：33 处 `Math.random()`，如 `0.05`（顶配偶尔休）、`0.15/0.25`（可喊牌型不喊/慢打）、`0.30`（烂牌低芒发招）、`0.5/0.99`（歪牌弃 99%）。
- **双套牌力实现不一致（历史坑）**：
  - `handGrade`（等级表）与 `pairFen`（实际点数）两套手写实现；
  - 例：`丁皇` 最初只认红桃3，方块3+王被拆；`虎头对` 只登记黑桃+梅花J，J♠+J♥ 只算2点；`板五九` pairFen=9.68 但 grade=3（烂牌），导致“歪牌弃/弱牌不跟”误伤后被逐条豁免；`红10对`、`J+J` 分级错位等。**改牌型必须两边同步；规则里同时用 grade 与 floor(pairFen) 判定，条件不一致。**
- **规则依赖但模型没有的 ctx 字段**：`table`（对手可见牌）、`mangAmount/mangQuanCount/mangState/mangXiuCount/mangZouCount`、`raiserMoney/raiserRaises`、`minOppMoney`、`roundActs`、`role`（合法动作）、`beiShuMax`、`roomSetting`、`intent` 等。

### 4.2 规则分类（代表条目，全部 note 见 §7 附录）

| 类别 | 代表规则（note 文案）| 说明 |
|---|---|---|
| **带主/主牌** | 两张带主必买，跟/敲/加最小注；主牌贵注不跟；主牌便宜跟；主牌芒果上限内跟；带主芒果大于余额，跟到底抢/全下抢；带主不弃→跟/敲；主牌小反招/主牌无跟只能加；看得到的牌弱，主牌跟/主牌敲；带主跟一手；带地主牌多家人休 | 最早被加到 `refineDecision` 最前面（#232/#233），后面再逐条豁免（板五九/9点/歪牌/40%等）|
| **烂牌/弱牌纪律** | 烂牌小芒果跟；烂牌低芒发招；散牌先休后丢；散牌不许买→休/丢；弱牌不下注；弱牌贵注不跟；弱牌近全下不跟；两张超烂（≤4点），不跟大注；三张没成型，不跟大注；三张只有8点，不跟大注（不该压人）；三张只有8点，跟住不喊；四张两门都<8，不跟大注；两门都不大，不跟大注；一门必输（尾≤2），不跟大注；对外面大牌认亏…… | 与“8点档”/“带主”互相打架最多的一类 |
| **三张8点档/九点档** | 三张8点小注跟一手（≤25底皮）；三张8点但已投六成以上，跟到底/全下；三张只有8点，不跟大注；三张8点档不主动喊；九点以上推；九点以上敲；顶配牌偶尔休一手(5%)；低波带主必发；有主发招 | 8点档曾有 6底皮→25底皮等多个阈值版本，靠 case 追加 |
| **对手明牌/认亏** | 对面九王档压过我们，认亏；对面大牌远超我们（差N档），认亏；外面明牌已大过我们所有组合，认亏；对面已成牌且我们压不过，认亏；对面明牌压过我们最好组合，认亏；对面已成对，按能赢几家选；对面成型牌，我们没有，认亏；对子明牌对手还连加，认亏；对子审货后对方再反，直接敲/大金额发招；外面最大X点，保最大门；对面有配牌(≥9)，两门都厚的拆法；打鸡但对面头门更大，改扯尾；尾门卡不住，改扯头子 | 依赖 `ctx.table`（对手最后两张可见牌）；模型完全看不到这些牌 |
| **六倍/赔率/已投** | 跟过一手，被反六倍内，继续买/敲；已投六成以上，跟到底/全下；已投80%不弃；加注封顶；加注到位即全下；金额触顶改敲；翻倍跟（80%丢/20%跟）；未成型，倍率博一手跟(20%)；单门必输（尾≤2），不跟大注；一门必输（尾≤2/≤3），不跟大注 | 数学/仓位类，部分可保留为硬约束；但“六倍内都跟”等是客服口径，不是真人频率 |
| **芒果** | 余额贴近芒果且已有人跟，跟抢/全下抢；余额与芒果对不上，歪牌弃（99%）；带主芒果大于余额，跟到底抢/全下抢；芒果池覆盖余额，跟；主牌芒果上限内跟；烂牌小芒果跟；大芒果加注抢；超大芒果，有主全下抢；芒果大于余额，全下抢/加到全下；芒果 N；芒果过半烂牌偶尔跟；烂牌高芒高波，偶尔不去；两门都平庸，抢芒果没意义；两门都厚/抢芒果两门都赢… | 模型训练数据里**没有任何芒果字段**；规则却用其做大量判断 |
| **对子/强牌/大牌** | 强牌跟；强牌敲；强牌无跟加；强牌深码不硬敲；强牌小反招；天红杠以上反加；强牌慢打（先休）；强牌发招；对子是最后说话，大金额发招吃皮/直接敲吃皮/跟；对子全下，直接敲；九点以上推；天杠大注敲；天杠以上跟/敲；天杠以上反招；天杠以上不弃；强牌无跟只能加；九点以上敲 | 对子/强牌优先级高；但和“认亏/对子明牌连加认亏”等冲突靠顺序解决 |
| **额度/档位/动作映射** | 一般牌型必发；一般牌型便宜跟；一般牌型便宜跟；可喊牌型主动喊/可喊牌型这手不喊；小牌不跟；加注封顶；两张牌注小，加最小注看看；无注改发招；无注不许敲/跟→休/丢；死牌不许敲→跟/休/弃；最后说话不许休→发招；最后一个说话，不白拿好牌；两门都赢/两门都厚；三张8点档不主动喊 | 目标和意图在模型外再被重写 |

> 注：上表只是按主题聚合的代表；`policy.js` 实际 164 种不同 note，全部逐条列在 §7 附录。**任何重设计请以“这些规则都只是历史补丁”为前提**，不要试图沿用它们的结构。

### 4.3 硬约束/与牌理相关（建议保留，但不是“后加风格规则”）

1. 合法动作/候选（role）：不可用的按钮不能选；`adjustAction` 兜底。
2. 资金/下注上限：`call = max(0, tableMaxOf(ctx) - myBet)`；`tableMaxOf = max(genScore, tableBet)`；`tableBet` vs `genScore` 的 `call===0` 两种含义必须分开（无人下注 vs 我已跟满）。
3. 暗牌不可见：`clampVisibleTable(ctx)` 把对手每项只保留最后 2 张有效牌（第 3、4 张买牌）；`chooseSplit` 里 `clampOpponentTable` 同理。
4. 牌型/点数/拆牌引擎：`pairFen`/`pairName`/`handGrade` 及 `NAME_CONFIG`（虎头对 6 种花色、丁皇 红3+王、红10对/J对属红对子、黑对子列表等）；**这是牌理正确性，不能因为“删后加规则”一起删掉**。但必须统一为单一实现，消除 grade 与 point 分裂。
5. 拆牌原则（`strategy.chooseSplit`）：保成型对子/对子不拆、两门对两门（赢一门有价值）、能拆两门都成型不保对子、对面有配牌时两门都厚、打鸡分支、成型头门≥10 不改扯尾等——这些既含牌理也含风格；重设计时应保留牌理（有效两门最大/拆牌枚举最优）并把风格部分交给模型。
6. 协议/异常/超时兜底/日志/候选映射。

---

## 5. 已定位的数据与训练缺口（接手必须知道）

### 5.1 你要的“现场条件”对照

| 条件 | 当前数据/模型状态 | 缺口 |
|---|---|---|
| 几皮房间 | 只有 `unit`（由本局最小正注反推）+ 比值特征 | 没有真实房间底皮/盲注/roomType；反推可能不等于配置 |
| 带入多少 | 只有当前余额 `money_left`（重建）| 没有 `minBuyin`/初始带入/带入后净分（`usr_total_score` 未入模）|
| 桌面剩余/各家余额 | `money_left` 有；对手余额无 | 缺 `minOppMoney/raiserMoney`、对手余额分布 |
| 前面每家下注/动作 | 只有 `max_other_bet/last_bet/pot_total_before` 与整局累计计数 | **无逐座位、本圈动作序列**；`raises_so_far/calls_so_far/knocks_so_far/prev_action` 在 CSV 中算了但 `STATE_FEATURES` 未选入训练；且 counters 统计**整局累计**不是本圈 |
| 当前第几轮/几张牌 | `card_count`、`bet_round`、`is_last_round` 有 | 2/3 张的 `hand[:n]` 可能因扯牌重排不准，需用真实轮次快照 |
| 第 2 圈其他人的第 3 张牌 | **无** | `turn_pai`（arr[8]）样本恒为 "00"，未用；模型无任何对手明牌特征 |
| 第 3 圈其他人的第 3、4 张牌 | **无** | 同上；规则大量依赖 `ctx.table`，模型看不到 |
| 本圈全桌怎么决策 | **无** | 无 `roundActs`、逐座位本圈动作、加注次数；规则用 `roundActs/raiserRaises` |
| 当前局芒果/是否抢芒果 | **无** | `mangAmount/mangTimes/mangState/xiuMangCount/...` 训练数据未导出、模型特征无 |
| 自己合法动作（role）| **无** | 训练标签只有最终动作；运行时 `role` 只用于遮罩/回退 |
| 跟/大/敲的选择 | **合并为“下注”一类**，运行时按金额最近候选映射 | 丢/休/跟/敲/大 的动作语义区别丢失；加注与全下是不同心理决策 |

### 5.2 其它已知数据质量问题

- `target_total` 用原始金额训练（未用已算好的 `target_units`）→ 不同底皮混训，高注额被系统性低估。
- `money_before = money_score + paid`、`unit = min(...)`、`players_start/left`、`is_banker` 等均为重建/近似，未逐项对照线上真实角色/状态日志验证。
- 数据期仅 11-22~11-28；12-08 之后未重训；线上注额分布已变化；v7 test 扩大后表现更差。
- 所有 30 台机器人 `persona=1`；训练好的 4 簇人设未在线上分散使用。
- `raw logs` 里其实能采集到真人 `当前_玩家_消息`（role/注额/余额/芒果/休芒）；历史上只采到 96 条能对上 `usr_paipu_log` 的真人 role 样本（v5 用过），远不够；这是获取真实 role/状态的一条现成补充途径（机器人客户端所见均为公共信息）。

---

## 6. 建议的新训练方案（v8 方向；给接手模型）

### 6.1 第一步：先解耦规则

1. `policy.js` 先恢复/参考 `21631478`（499 行干净 v6 基线；无 refineDecision/无随机）；不要直接在当前 3579 行上继续加。
2. 保留硬约束（§4.3 的 1~6：合法动作/资金/暗牌/牌理引擎/协议）。
3. 其余 100+ 条“行为风格规则”：
   - 变成 **特征**（条件信号）与 **辅助弱监督**（在规则明确口径的样本上给轻微 loss 权重，不做硬 return）；
   - 变成 **评测分桶**（如“带主两张/成型9点/歪牌/芒果贴近”的单桶指标）；
   - 只作为模型缺失/OOD 时的 fallback，并记录。
4. `refineDecision` 不要拿 `chosen` 字符串做 early-return；让模型输出完整的 `P(action)` 与金额分布，规则只做 mask/软先验。

### 6.2 第二步：补数据（v8 数据集）

**新增“决策时状态快照”**（每条真人动作一条），字段组：

| 组 | 建议字段 |
|---|---|
| 房间/带入 | roomID、真实底皮/盲注（从房间配置，不要反推）、roomType/玩法、`minBuyin`、初始带入、当前带入后净分 |
| 自己 | 当前轮次**真实手牌**（2/3/4 张，来自轮次快照/发牌日志，不取最终 4 张前缀）、`grade`、`fen_hi/fen_lo`、最佳拆法（两门）、`hasMain`、`mainCount`、强弱档/牌名 id |
| 资金 | `money_before`、`my_bet_before`、`table_bet_before`、`pot_total_before`、`call_amount`、`pot_odds`、`bet_units`/`stack_units`（真实 unit）、加注档位 `betUnits` |
| **本圈逐家动作** | 对每个未弃对手（按相对座位）：本圈动作（丢/休/跟/大/敲/未动）、本圈下注增量/累计、余额、是否已全下/弃牌、行动顺序；全局：`roundActs`（本圈已动作人数）、本圈加注次数、上一加注者及其加注次数、自己本圈动作次数 |
| **对手公开明牌** | 对每个未弃对手：第二圈可见的第 3 张牌；第三圈可见的第 3、4 张牌（**只取最后两张有效牌，暗牌绝不入模**）。派生：点数 one-hot、最大明牌、是否含 8/Q/2/9/10、配牌威胁档、成对/成杠/九王可能性 |
| **芒果** | `mangAmount`、`mangTimes`、`mangState`、`xiuMangCount`、`mangQuanCount`、`mangZouCount`、芒果/余额、芒果/带入、是否抢芒果阶段 |
| 对手资金/风格 | `minOppMoney`、`raiserMoney`、`raiserRaises`；可选：对手历史标签统计（仅公共数据）|
| 合法动作 | 当时服务端 `role` 给出的合法按钮 mask（丢/休/跟/敲/大）；至少把 role 字符串存下来 |
| 人设 | 该玩家的人设簇（4 簇），线上按账号稳定分配，不再全 1 |

**数据来源建议**：

- 服务端在 `usr_paipu_log`（或新表）写入每个动作的完整快照（最准确）；或
- 利用机器人客户端收到的 `当前_玩家_消息`（公共消息，含 role/注额/余额/芒果等）做结构化日志，按 guuid+时间对齐 `usr_paipu_log` 标签，补齐真实 role/过程状态。
- 必须校验：
  - `hand[:n]` 是否等于真实发牌前 n 张（扯牌重排问题）——需与 `now_pai_count=2/3` 日志/服务端真序对照；
  - `unit` 是否等于房间配置底皮；
  - `money_before` 重建是否准确；
  - `turn_pai` 是否能提供“谁的第几张是公开牌”；若不能，必须新增采集公开牌快照。

### 6.3 第三步：目标与模型设计

1. **动作头**：改为至少 5 类 `{丢, 休, 跟, 大, 敲}`（或层次化：丢/休/下注 → 跟/加注到X/全下）；不要再用“下注”合并。
2. **金额头**：目标 `target_units = target_total / unit`（`paid/unit` 或 `target_units`），训练分位数/分桶分布而非单一均值；推理时预测金额 × unit 映射候选（跟/大档/敲）。
3. 训练数据按**时间滚动**：`train ≤ T-3d`，`valid T-2..T-1`，`test` 最近 2~3 天；玩家留出做冷启动；每 1~2 周重训。
4. 人设：4 簇分配到不同机器人；保留 persona 特征，不再全 1。
5. 评估（上线门禁）：
   - 真实留出牌局重放：动作分布 JS 散度（整体+分桶）、下注金额分桶/分位分布、全下率/弃牌率/加注率；
   - 校准：logloss/校准曲线（不要只看 accuracy）；
   - **规则覆盖率 <15%**（剩余全是硬约束），且没有 `refineDecision` 早 return 覆盖模型；
   - 盲测：50 手（机器人 vs 真人各半）让玩家/客服判断，准确率接近 50%；
   - 净分目标达成/异常兜底率不恶化。
6. 上线：影子日志（记录预测不执行）→ 2~3 台灰度 → 对比后放量。

### 6.4 评测分桶（把后加规则的场景转成评估集）

至少按这些桶分别统计模型 vs 真人动作分布：

`两张带主(2/8/Q)` / `两张不带主成型9点(板五九等)` / `三张8点档` / `四张两门都≤某阈值` / `对面明牌含8/Q/2/10/9` / `对面明牌成对/九王/杠` / `芒果贴近余额(≤1/3)` / `芒果 vs 余额差>1/3` / `已投入≥60%` / `本圈已有多人跟注/加注` / `短码` 等。

---

## 7. 附录

### 7.1 工具与命令速查

```
cd /Volumes/SSD/qing/XuanManager/agent-client
node regress-all.js                 # 当前：37 牌型 / 23 拆牌 / 468 一致性 / 104 决策 / 3 防泄漏
N=40000 node audit-rules.js
N=20000 node simulate.js
```

```
# 生产部署（xuanmanager）: 交叉编译 CGO_ENABLED=0 GOOS=linux GOARCH=amd64 go build -trimpath -ldflags="-s -w" -o bin/xuanmanager ./cmd/xuanmanager
# 模型/策略目录: /www/.xuanmanager/agent-client/（30 个 client 由 srv-01/02/04 的 xuanagent 拉起，-capacity 10）
# 决策日志: /www/.xuanmanager/logs/agent-srv-01.out / -02.out / -04.out
```

### 7.2 `policy.js` 中所有 note 文案（164 种，按行号；完整规则代码以源码为准）

| 行号 | note 文案 |
|---|---|
| 1555 | 芒果池覆盖余额，跟 |
| 1584 | 主牌芒果上限内跟 |
| 1589 | 烂牌小芒果跟 |
| 1631 | 两张带主必买，跟 |
| 1632 | 两张带主必买，敲 |
| 1634 | 两张带主必买，加最小注 |
| 1683 | 对面九王档压过我们，认亏 |
| 1688 | 对面大牌远超我们（差 |
| 1705 | 已投六成以上，跟到底 |
| 1707 | 已投六成以上，全下 |
| 1733 | 余额贴近芒果且已有人跟，全下抢 |
| 1734 | 余额贴近芒果且已有人跟，跟抢 |
| 1738 | 带主芒果大于余额，全下抢 |
| 1739 | 带主芒果大于余额，跟到底抢 |
| 1760 | 余额与芒果对不上，歪牌弃 |
| 1780 | 两张超烂（≤4点），不跟大注 |
| 1803 | 三张没成型，不跟大注 |
| 1841 | 对面成型牌，我们没有，认亏 |
| 1886 | 三张8点但已投六成以上，跟到底 |
| 1888 | 三张8点但已投六成以上，全下 |
| 1895 | 三张8点小注跟一手 |
| 1900 | 三张只有8点，跟住不喊（不该压人） |
| 1904 | 三张只有8点，不跟大注（不该压人） |
| 1942 | 手牌缺失先休 |
| 1943 | 手牌缺失先跟 |
| 1954 | 双刀跟（2+Q） |
| 1960 | 双刀只有敲，敲 |
| 1970 | 双刀三张够 8 点，敲 |
| 1978 | 两张牌注小，买一张看看 |
| 1981 | 两张牌注小，加最小注看看 |
| 1997 | 被反但便宜，带主跟看第三张 |
| 2028 | 对子全下，直接敲 |
| 2032 | 对子是最后说话，大金额发招吃皮 |
| 2035 | 对子是最后说话，直接敲吃皮 |
| 2038 | 对子是最后说话，跟 |
| 2082 | 一般牌型必发 |
| 2141 | 一门必输（尾≤2），不跟大注 |
| 2192 | 对面明牌压过我们最好组合，认亏 |
| 2199 | 跟过一手，被反六倍内，继续买 |
| 2202 | 跟过一手，被反六倍内，敲 |
| 2213 | 未成型，倍率博一手跟 |
| 2216 | 未成型，倍率高，放弃追加 |
| 2236 | 两门都平庸，抢芒果没意义 |
| 2249 | 烂牌高芒高波，偶尔不去 |
| 2267 | 烂牌低芒发招 |
| 2309 | 四张两门都<8，不跟大注 |
| 2320 | 烂牌翻倍，大概率丢 |
| 2323 | 烂牌翻倍，偶尔跟一手 |
| 2327 | 两门都不大，不跟大注 |
| 2351 | 外面明牌已大过我们所有组合，认亏 |
| 2362 | 对面已成牌且我们压不过，认亏 |
| 2392 | 整体太弱（最好≤4点），不跟大注 |
| 2398 | 烂牌跟一手 |
| 2441 | 低波带主必发 |
| 2442 | 低波带主必跟 |
| 2476 | 对子明牌对手还连加，认亏 |
| 2479 | 对子审货后对方再反，直接敲 |
| 2482 | 对子审货后对方再反，大金额发招 |
| 2490 | 外面两个主牌且自己牌差，不去 |
| 2537 | 被翻一倍，跟 |
| 2548 | 身家小又已发招，直接敲 |
| 2570 | 已投多，跟 |
| 2573 | 已投多跟不起，敲 |
| 2598 | 带主4点以上，敲进去看第三张 |
| 2602 | 带主跟一手 |
| 2609 | 已跟满且对手短，跟 |
| 2618 | 带主跟不起，敲全下看第三张 |
| 2641 | 芒果大于余额，全下抢 |
| 2642 | 芒果大于余额，加到全下 |
| 2643 | 芒果大于余额，跟 |
| 2654 | 跟不起但已投大半，全下 |
| 2690 | 小门能赢一门，跟 |
| 2702 | 对面明牌更大，不敲只跟 |
| 2720 | 对面明牌更大，不敲 |
| 2728 | 弱牌不敲 |
| 2739 | 识破打鸡，反招 |
| 2741 | 识破打鸡，跟 |
| 2748 | 发招人后手短，跟 |
| 2755 | 赔率够便宜，跟 |
| 2763 | 牌一般不反加，跟 |
| 2773 | 对手连加两手，我们不硬顶 |
| 2780 | 对手重注，弱牌不跟 |
| 2787 | 两张小牌不跟 |
| 2813 | 外面更大，不反招只跟 |
| 2815 | 外面更大，不反招 |
| 2831 | 四张一门失守，认亏 |
| 2848 | 多家外面都比我们大，不买尾子 |
| 2852 | 单挑买尾子，跟 |
| 2863 | 三张没好尾子，直接丢 |
| 2894 | 三张已定型且外面压过 3 档以上，不再跟大注 |
| 2906 | 三张定型差，不再买 |
| 2919 | 对面亮对子且注大，认亏 |
| 2926 | 三张凑不出大牌，不再买 |
| 2933 | 三张牌小且注大，早弃 |
| 2948 | 四张定型两门都小，认亏 |
| 2962 | 超大芒果，有主全下抢 |
| 2963 | 超大芒果，有主推全下抢 |
| 2976 | 大芒果加注抢 |
| 2981 | 已投80%不弃 |
| 2991 | 近全下敲 |
| 2993 | 近全下跟 |
| 2998 | 一般牌型便宜跟 |
| 3017 | 烂牌芒果相近跟进 |
| 3033 | 九点以上敲 |
| 3035 | 九点以上推 |
| 3069 | 已投入且跟得起，跟 |
| 3076 | 弱牌近全下不跟 |
| 3081 | 剩一家成牌必跟 |
| 3088 | 芒果过半烂牌偶尔跟 |
| 3098 | 人多弱牌不跟（ |
| 3103 | 天牌小注反招 |
| 3118 | 天杠大注敲 |
| 3124 | 天杠以上反招 |
| 3127 | 天杠以上跟 |
| 3129 | 天杠以上敲 |
| 3137 | 地杠以上跟 |
| 3140 | 地杠以上敲 |
| 3148 | 看得到的牌弱，中牌跟 |
| 3149 | 看得到的牌弱，中牌敲 |
| 3159 | 激进中牌跟一手 |
| 3162 | 中牌贵注不跟 |
| 3167 | 中牌小反招 |
| 3169 | 中牌便宜跟 |
| 3171 | 中牌无跟只能加 |
| 3179 | 短码主牌敲 |
| 3182 | 短码主牌跟 |
| 3191 | 带地主牌多家人休 |
| 3202 | 看得到的牌弱，主牌跟 |
| 3203 | 看得到的牌弱，主牌敲 |
| 3206 | 主牌贵注不跟 |
| 3217 | 主牌小反招 |
| 3219 | 主牌便宜跟 |
| 3227 | 主牌无跟只能加 |
| 3234 | 天红杠以上反加 |
| 3237 | 强牌小反招 |
| 3240 | 强牌跟 |
| 3241 | 强牌无跟加 |
| 3245 | 强牌敲 |
| 3248 | 强牌深码不硬敲 |
| 3268 | 弱牌贵注不跟 |
| 3291 | 面上没人买高牌，继续发招 |
| 3317 | 最后一个说话，不白拿好牌 |
| 3352 | 散牌先休后丢 |
| 3354 | 散牌直接丢 |
| 3356 | 散牌不跟 |
| 3365 | 强牌慢打，先休 |
| 3375 | 九点发招 |
| 3402 | 散牌芒果接近余额，偶尔抢 |
| 3407 | 有主抢芒果发招 |
| 3408 | 有主抢芒果敲 |
| 3428 | 大芒果发招 |
| 3439 | 天牌人少发招 |
| 3454 | 双刀发招（2+Q） |
| 3470 | 外面比我们大，有主也过和 |
| 3517 | 两张没成型，带主也不发招 |
| 3519 | 有主发招 |
| 3526 | 带主发招 |
| 3537 | 强牌发招 |
| 3547 | 可喊牌型这手不喊 |
| 3549 | 可喊牌型主动喊 |
| 3560 | 天杠主动发招 |
| 3562 | 天杠只能跟 |
| 3565 | 强牌主动发招 |
| 3568 | 主牌试探 |


### 7.3 v7 CSV 的全部列（`dataset_v7.csv`，供设计 v8 对照）

```
date room round action_id user_hash label label_name card_count fen_hi fen_lo fen_diff
first_pair_fen best3_fen max_single min_single is_pair hi_is_special has_2 has_8 has_9 has_q
first_has_2 first_has_8 first_has_9 first_has_q hand_is_big protect_big grade main_count
hi_name_id lo_name_id bet_round is_last_round bet_amount money_left bet_ratio unit bet_units
pot_amount pot_ratio players_start players_left position seat is_banker action_index
is_first_to_act raises_so_far folds_so_far calls_so_far rests_so_far knocks_so_far
prev_actor_is_me own_action_count hour weekday round_number prev_action own_last_action
action3 target_total target_units paid my_bet_before table_bet_before pot_total_before
call_amount max_other_bet last_bet money_before pot_odds my_bet_ratio stack_units
table_units pot_units
```

### 7.4 关键文件/引用

- 训练脚本：`tools/robot_policy/{build_dataset.py, train_amount_model.py, train_model.py, game_rules.py, evaluate_player_holdout.py, enrich_role_dataset.py, report_ab.py}`
- 方案/复盘文档：`docs/memory/topics/robot-human-policy.md`、`docs/memory/handoffs/2026-12-05-robot-human-policy-training.md`、`docs/memory/handoffs/2026-12-06-robot-human-policy-review.md`
- 后续每日规则改动记录：`docs/memory/handoffs/2026-12-08-robot-v7-rhythm.md`（#237 起一直到 #247，均为客服截图触发的逐条规则补丁，含每个案例与原因）
- 干净基线提交：`21631478`（2026-12-07 v6，policy.js 499 行）
- 模型文件：`XuanManager/agent-client/models/human_policy_v6.json`、`human_policy_v7.json`；生产 `/www/.xuanmanager/policy/models/`
