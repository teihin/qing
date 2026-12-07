'use strict';

// v6 金额策略：跟/敲/大统一为“下注到 target_total”，当前可用按钮只决定候选。
// 环境变量：
//   XUAN_POLICY_MODE=off|amount
//   XUAN_POLICY_PERSONA=1
//   XUAN_POLICY_WEAK_BET_MIN_FEN=7
//   XUAN_POLICY_MODEL_PATH / URL / SHA256

const fs = require('fs');
const path = require('path');
const http = require('http');
const https = require('https');
const crypto = require('crypto');
const strategy = require('./strategy');

const ACTION_TO_LABEL = { diu: '丢', xiu: '休', gen: '跟', qiao: '敲', da: '大', pass: '过', show: '扯牌' };
const LABEL_CATEGORIES = ['none', '丢', '休', '跟', '敲', '大'];

let model = null;
let logger = null;
let config = {
  mode: 'off',
  persona: 1,
  weakBetMinFen: 7,
  modelPath: '',
  modelUrl: '',
  modelSha256: '',
};
let loadLogged = false;
let downloadStarted = false;

function log(level, message) {
  if (typeof logger === 'function') logger(level, message);
}

function loadEnvFile(file) {
  try {
    if (!file || !fs.existsSync(file)) return;
    const lines = fs.readFileSync(file, 'utf8').split(/\r?\n/);
    for (let i = 0; i < lines.length; i += 1) {
      const text = lines[i].trim();
      if (!text || text.charAt(0) === '#') continue;
      const idx = text.indexOf('=');
      if (idx <= 0) continue;
      const key = text.slice(0, idx).trim();
      let value = text.slice(idx + 1).trim();
      if ((value.charAt(0) === '"' && value.charAt(value.length - 1) === '"')
        || (value.charAt(0) === "'" && value.charAt(value.length - 1) === "'")) {
        value = value.slice(1, -1);
      }
      if (process.env[key] === undefined) process.env[key] = value;
    }
  } catch (error) {
    // 配置文件读不到不影响出牌，按默认 off 走规则
  }
}

function num(value, fallback) {
  const n = Number(value);
  return Number.isFinite(n) ? n : fallback;
}

function validateModel(data) {
  if (!data || data.kind !== 'amount') throw new Error('不是 v6 金额模型');
  if (!Array.isArray(data.feature_names) || data.feature_names.length === 0) throw new Error('模型缺少特征');
  if (!Array.isArray(data.action_classes) || data.action_classes.length !== 3) throw new Error('金额模型缺少 action_classes');
  if (!Array.isArray(data.action_trees) || data.action_trees.length === 0) throw new Error('金额模型缺少 action_trees');
  if (!data.amount || !Array.isArray(data.amount.trees) || data.amount.trees.length === 0) throw new Error('金额模型缺少 amount.trees');
  if (!Array.isArray(data.persona_centroids) || data.persona_centroids.length === 0) throw new Error('模型缺少人设');
  return data;
}

function modelFilePath() {
  return config.modelPath || path.join(__dirname, 'models', 'human_policy_v6.json');
}

function loadLocal() {
  const file = modelFilePath();
  if (!fs.existsSync(file)) return false;
  try {
    const raw = fs.readFileSync(file, 'utf8');
    model = validateModel(JSON.parse(raw));
  } catch (error) {
    log('warn', '决策模型加载失败：' + (error && error.message) + '，走现有规则');
    model = null;
    return false;
  }
  log('info', '真人决策模型已加载：' + file + '（' + model.action_trees.length + ' 棵动作树/' + model.amount.trees.length + ' 棵金额树，' + model.feature_names.length + ' 个特征）');
  return true;
}

function downloadModel(url, target) {
  if (downloadStarted || !url) return;
  downloadStarted = true;
  log('info', '本地没有决策模型，开始下载：' + url);
  const client = /^https:/.test(url) ? https : http;
  const req = client.get(url, (res) => {
    if (res.statusCode !== 200) {
      log('warn', '决策模型下载失败：HTTP ' + res.statusCode);
      res.resume();
      return;
    }
    const chunks = [];
    res.on('data', (chunk) => chunks.push(chunk));
    res.on('end', () => {
      try {
        const buf = Buffer.concat(chunks);
        const expected = String(config.modelSha256 || '').trim().toLowerCase();
        if (expected) {
          const actual = crypto.createHash('sha256').update(buf).digest('hex');
          if (actual !== expected) throw new Error('sha256 不一致：' + actual);
        }
        const data = validateModel(JSON.parse(buf.toString('utf8')));
        fs.mkdirSync(path.dirname(target), { recursive: true });
        fs.writeFileSync(target, buf);
        model = data;
        log('info', '决策模型下载完成：' + target + '（' + model.action_trees.length + '/' + model.amount.trees.length + ' 棵树）');
      } catch (error) {
        log('warn', '决策模型解析/校验失败：' + (error && error.message));
      }
    });
  });
  req.on('error', (error) => log('warn', '决策模型下载失败：' + (error && error.message)));
  req.setTimeout(15000, () => {
    req.abort();
    log('warn', '决策模型下载超时');
  });
}

function init(options) {
  const input = options || {};
  config = {
    mode: String(input.mode || 'off').toLowerCase(),
    persona: Math.max(0, Math.floor(num(input.persona, 1))),
    weakBetMinFen: Math.max(0, Math.min(99, Math.floor(num(input.weakBetMinFen, 7)))),
    modelPath: String(input.modelPath || '').trim(),
    modelUrl: String(input.modelUrl || '').trim(),
    modelSha256: String(input.modelSha256 || '').trim(),
  };
  logger = input.logger;
  if (config.mode === 'off') {
    if (!loadLogged) log('info', '真人决策模型：off（走现有规则）');
    loadLogged = true;
    return { available: false, mode: config.mode };
  }
  const loaded = loadLocal();
  if (!loaded && config.modelUrl) downloadModel(config.modelUrl, modelFilePath());
  if (!loaded && !config.modelUrl) log('warn', '真人决策模型未配置本地文件或下载地址，先走现有规则');
  if (!loadLogged) log('info', '真人决策模型：' + config.mode + '，弱牌下注门槛 ' + config.weakBetMinFen + '，人设 ' + config.persona);
  loadLogged = true;
  return { available: !!model, mode: config.mode };
}

function singleFen(card) {
  return strategy.singleFen(card);
}

function bestPairIn(cards) {
  let bestFen = 0;
  let bestName = '';
  for (let i = 0; i < cards.length; i += 1) {
    for (let j = i + 1; j < cards.length; j += 1) {
      const fen = strategy.pairFen(cards[i], cards[j], {});
      if (fen > bestFen) {
        bestFen = fen;
        bestName = strategy.pairName(cards[i], cards[j], {});
      }
    }
  }
  return { fen: bestFen, name: bestName };
}

// 与训练脚本 game_rules.py 同一口径；只用手牌本身，不依赖房间设置。
function handStats(cards) {
  const list = (Array.isArray(cards) ? cards : []).filter((c) => Array.isArray(c) && c.length >= 2);
  if (list.length < 2) return null;
  const n = list.length;
  let fenHi = 0;
  let fenLo = 0;
  if (n >= 4) {
    const split = strategy.bestSplit(list, {});
    if (split && split.maxmax && split.maxmin) {
      fenHi = split.maxmax.fen;
      fenLo = split.maxmin.fen;
    }
  } else if (n === 3) {
    const fens = [];
    for (let i = 0; i < 3; i += 1) {
      for (let j = i + 1; j < 3; j += 1) fens.push(strategy.pairFen(list[i], list[j], {}));
    }
    fens.sort((a, b) => b - a);
    fenHi = fens[0] || 0;
    fenLo = fens[fens.length - 1] || 0;
  } else {
    fenHi = strategy.pairFen(list[0], list[1], {});
    fenLo = fenHi;
  }
  const firstPairFen = strategy.pairFen(list[0], list[1], {});
  const best3 = bestPairIn(list);
  const singles = list.map(singleFen);
  const nums = list.map((c) => Number(c[1]));
  const firstNums = [Number(list[0][1]), Number(list[1][1])];
  const firstHas = (value) => (firstNums.indexOf(value) >= 0 ? 1 : 0);
  const has = (value) => (nums.indexOf(value) >= 0 ? 1 : 0);
  const firstName = strategy.pairName(list[0], list[1], {});
  return {
    card_count: n,
    fen_hi: fenHi,
    fen_lo: fenLo,
    fen_diff: fenHi - fenLo,
    first_pair_fen: firstPairFen,
    best3_fen: best3.fen,
    max_single: singles.length ? Math.max.apply(null, singles) : 0,
    min_single: singles.length ? Math.min.apply(null, singles) : 0,
    is_pair: firstName.indexOf('对') >= 0 ? 1 : 0,
    hi_is_special: fenHi >= 10 ? 1 : 0,
    has_2: has(2),
    has_8: has(8),
    has_9: has(9),
    has_q: has(12),
    first_has_2: firstHas(2),
    first_has_8: firstHas(8),
    first_has_9: firstHas(9),
    first_has_q: firstHas(12),
    hand_is_big: (firstPairFen >= 9 || firstNums.some((x) => [8, 9, 12, 2].indexOf(x) >= 0)) ? 1 : 0,
    protect_big: (n >= 4 && (fenHi >= 10 || (fenHi >= 8 && fenLo >= 8))) ? 1 : 0,
  };
}

function potTotalOf(ctx) {
  const total = num(ctx.beicount, 0);
  if (total > 0) return total;
  return Math.max(0, num(ctx.tableBet, 0));
}

function myBetOf(ctx) {
  return Math.max(0, num(ctx.myBet, 0));
}

// gen_score 是当前桌面跟注总额；tableBet 是本人当前注额。
function tableMaxOf(ctx) {
  return Math.max(0, num(ctx.genScore, 0), num(ctx.tableBet, 0));
}

function unitOf(ctx) {
  if (num(ctx.unit, 0) > 0) return num(ctx.unit, 1);
  const match = /底皮\s*([0-9]+(?:\.[0-9]+)?)/.exec(String(ctx.roomSetting || ''));
  if (match) {
    const value = Number(match[1]);
    if (value > 0) return value < 1 ? value * 10 : value;
  }
  const units = (Array.isArray(ctx.betUnits) ? ctx.betUnits : []).map(Number).filter((v) => v > 0);
  if (units.length > 0) return Math.min.apply(null, units);
  return 1;
}

function amountFeatures(ctx, stats) {
  const values = {};
  Object.keys(stats).forEach((key) => { values[key] = stats[key]; });
  const handCount = Math.max(2, Math.min(4, Number(ctx.handCount || (ctx.hand && ctx.hand.length) || 2)));
  const betRound = Math.max(1, Math.min(3, num(ctx.betRound, handCount - 1)));
  const unit = unitOf(ctx);
  const tableBet = tableMaxOf(ctx);
  const potTotal = potTotalOf(ctx);
  const money = Math.max(1, num(ctx.money, 1));
  const myBet = myBetOf(ctx);
  const call = Math.max(0, tableBet - myBet);
  const playersStart = Math.max(2, num(ctx.playersStart, 4));
  const folds = Math.max(0, num(ctx.foldsSoFar, 0));
  const playersLeft = Math.max(1, num(ctx.playersLeft, playersStart - folds));
  const seat = Math.max(0, num(ctx.seat, 0));
  const other = tableBet > myBet ? tableBet : 0;

  values.bet_round = betRound;
  values.is_last_round = betRound >= 3 ? 1 : 0;
  values.bet_amount = call;
  values.call_amount = call;
  values.money_left = money;
  values.bet_ratio = call / money;
  values.unit = unit;
  values.bet_units = call / Math.max(unit, 1);
  values.table_bet_before = tableBet;
  values.table_units = tableBet / Math.max(unit, 1);
  values.pot_amount = tableBet;
  values.pot_total_before = potTotal;
  values.pot_units = potTotal / Math.max(unit, 1);
  values.pot_ratio = potTotal / money;
  values.pot_odds = call / Math.max(potTotal + call, 1);
  values.my_bet_before = myBet;
  values.my_bet_ratio = myBet / money;
  values.max_other_bet = Math.max(0, other);
  values.last_bet = tableBet;
  values.stack_units = money / Math.max(unit, 1);
  values.players_start = playersStart;
  values.players_left = playersLeft;
  values.position = seat / Math.max(playersStart - 1, 1);
  values.seat = seat;
  values.is_banker = num(ctx.isBanker, 0) ? 1 : 0;
  values.folds_so_far = folds;
  values.own_action_count = Math.max(0, num(ctx.ownActionCount, 0));
  values.hour = num(ctx.hour, new Date().getHours());
  values.weekday = num(ctx.weekday, (new Date().getDay() + 6) % 7);
  values.round_number = Math.max(0, num(ctx.roundNumber, 0));

  const ownLast = String(ctx.ownLastAction || 'none');
  LABEL_CATEGORIES.forEach((label) => {
    values['own_last_action_' + label] = ownLast === label ? 1 : 0;
  });

  const persona = Math.max(0, Math.min(model.persona_centroids.length - 1, config.persona));
  const centroid = model.persona_centroids[persona] || [];
  (model.persona_features || []).forEach((name, i) => {
    values[name] = num(centroid[i], 0);
  });
  for (let i = 0; i < model.persona_centroids.length; i += 1) values['persona_' + i] = i === persona ? 1 : 0;

  return model.feature_names.map((name) => num(values[name], 0));
}

function inferAction(features) {
  const scores = new Array(model.action_classes.length).fill(0);
  for (let t = 0; t < model.action_trees.length; t += 1) {
    const tree = model.action_trees[t];
    let node = tree.n;
    while (node.v === undefined) {
      node = features[node.f] <= node.t ? node.l : node.r;
    }
    const idx = Number(tree.c) || 0;
    if (idx >= 0 && idx < scores.length) scores[idx] += Number(node.v) || 0;
  }
  let max = -Infinity;
  for (let i = 0; i < scores.length; i += 1) if (scores[i] > max) max = scores[i];
  let sum = 0;
  const out = scores.map((v) => {
    const e = Math.exp(v - max);
    sum += e;
    return e;
  });
  for (let i = 0; i < out.length; i += 1) out[i] = sum > 0 ? out[i] / sum : 1 / out.length;
  return out;
}

function inferAmount(features) {
  let value = 0;
  for (let t = 0; t < model.amount.trees.length; t += 1) {
    let node = model.amount.trees[t].n;
    while (node.v === undefined) {
      node = features[node.f] <= node.t ? node.l : node.r;
    }
    value += Number(node.v) || 0;
  }
  return Math.max(0, Math.expm1(Math.max(value, -20)));
}

function legalActions(ctx) {
  const flags = strategy.parseRole(ctx.role);
  const betUnits = (Array.isArray(ctx.betUnits) ? ctx.betUnits : []).map(Number).filter((v) => v > 0);
  return {
    diu: !!flags.diu,
    xiu: !!flags.xiu,
    gen: !!flags.gen,
    qiao: !!flags.qiao,
    da: !!(flags.da && betUnits.length > 0),
  };
}

function candidateBets(ctx) {
  const flags = strategy.parseRole(ctx.role);
  const units = (Array.isArray(ctx.betUnits) ? ctx.betUnits : []).map(Number).filter((v) => v > 0);
  const myBet = myBetOf(ctx);
  const money = Math.max(0, num(ctx.money, 0));
  const tableBet = tableMaxOf(ctx);
  const out = [];
  if (flags.gen) {
    if (tableBet > myBet) out.push({ action: 'gen', target: tableBet });
  }
  if (flags.qiao) {
    const target = myBet + money;
    if (target > myBet) out.push({ action: 'qiao', target });
  }
  if (flags.da) {
    units.forEach((target) => {
      if (target > myBet && target - myBet <= money + 1e-9) out.push({ action: 'da', target, amount: Math.trunc(target) });
    });
  }
  return out;
}

function nearestBet(candidates, target) {
  if (!candidates.length) return null;
  let best = candidates[0];
  let diff = Math.abs(best.target - target);
  for (let i = 1; i < candidates.length; i += 1) {
    const d = Math.abs(candidates[i].target - target);
    if (d < diff) { best = candidates[i]; diff = d; }
  }
  return best;
}

function decideAmount(ctx, ruleDecision) {
  if (!ruleDecision || ruleDecision.action === 'show' || String(ctx.role || '').indexOf('扯') >= 0) return ruleDecision;
  const handCount = Math.max(2, Math.min(4, Number(ctx.handCount || (ctx.hand && ctx.hand.length) || 2)));
  const stats = handStats((ctx.hand || []).slice(0, handCount));
  if (!stats) return ruleDecision;
  const features = amountFeatures(ctx, stats);
  if (features.length !== model.feature_names.length) {
    log('warn', '金额模型特征长度不一致：' + features.length + '/' + model.feature_names.length + '，走规则');
    return ruleDecision;
  }
  const probs = inferAction(features);
  const predicted = inferAmount(features);
  const legal = legalActions(ctx);
  const candidates = candidateBets(ctx);
  const pFold = probs[0] || 0;
  const pRest = probs[1] || 0;
  const pBet = probs[2] || 0;

  let chosen = null;
  let amount = null;
  let target = null;
  if (pBet >= pFold && pBet >= pRest && candidates.length > 0) {
    const pick = nearestBet(candidates, predicted);
    chosen = pick.action;
    target = pick.target;
    amount = pick.action === 'da' ? Math.trunc(pick.target) : null;
  } else if (pRest >= pFold && legal.xiu) {
    chosen = 'xiu';
  } else if (legal.diu) {
    chosen = 'diu';
  } else if (candidates.length > 0) {
    const pick = nearestBet(candidates, predicted);
    chosen = pick.action;
    target = pick.target;
    amount = pick.action === 'da' ? Math.trunc(pick.target) : null;
  } else if (legal.xiu) {
    chosen = 'xiu';
  }
  if (!chosen) return ruleDecision;

  const strong = !!(stats.first_pair_fen >= 9 || stats.is_pair || stats.protect_big);
  let guardNote = '';
  if (strong && (chosen === 'xiu' || chosen === 'diu') && candidates.length > 0) {
    const pick = nearestBet(candidates, predicted);
    chosen = pick.action;
    target = pick.target;
    amount = pick.action === 'da' ? Math.trunc(pick.target) : null;
    guardNote = '；强牌保护';
  }

  // 小牌不主动开注：2/8/Q 是特殊牌，保留模型判断；其余牌型分 <= 门槛时改为休/丢。
  const weakBetMinFen = num(ctx.weakBetMinFen, config.weakBetMinFen);
  const weak = !strong
    && stats.fen_hi <= weakBetMinFen
    && !stats.has_2
    && !stats.has_8
    && !stats.has_q;
  if (weak && (chosen === 'gen' || chosen === 'qiao' || chosen === 'da')) {
    if (legal.xiu) chosen = 'xiu';
    else if (legal.diu) chosen = 'diu';
    if (chosen === 'xiu' || chosen === 'diu') {
      amount = null;
      target = null;
      guardNote = '；弱牌不下注';
    }
  }
  if (chosen === 'da' && (!(amount > 0) || !legal.da)) return ruleDecision;

  const probText = '丢' + pFold.toFixed(2) + ' 休' + pRest.toFixed(2) + ' 下注' + pBet.toFixed(2);
  const candidateText = candidates.map((c) => ACTION_TO_LABEL[c.action] + c.target).join('/') || '无';
  const reason = '金额模型 ' + probText + '；预测下注 ' + Math.round(predicted)
    + '，候选 ' + candidateText + '，选择 ' + (target == null ? ACTION_TO_LABEL[chosen] : ACTION_TO_LABEL[chosen] + Math.round(target))
    + '；意图 ' + String(ctx.intent || 'neutral') + '；人设 ' + config.persona + guardNote;
  return {
    action: chosen,
    amount,
    reason,
    policy: {
      kind: 'amount',
      mode: config.mode,
      persona: config.persona,
      probs: { 丢: pFold, 休: pRest, 下注: pBet },
      predicted,
      target,
      candidates,
    },
  };
}

function decide(ctx, ruleDecision) {
  if (config.mode === 'off' || !model) return ruleDecision;
  return decideAmount(ctx, ruleDecision);
}

module.exports = {
  init,
  loadEnvFile,
  decide,
};
