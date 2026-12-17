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
  personality: '',
  weakBetMinFen: 7,
  modelPath: '',
  modelUrl: '',
  modelSha256: '',
  counterRaise: true,
  counterSmallUnits: 1.5,
  counterMinTier: 11,
  mainShoveChance: 0.1,
  callGate: true,
  callGateUnits: 1.5,
  callGateStackRatio: 0.5,
  gambleMinUnits: 3,
  gambleMaxStackRatio: 0.35,
  gambleChance: 0.2,
  mangoEnabled: true,
  mangoBase: 1000,
  mangoMainMultiplier: 1.5,
  mangoXiuBase: 320,
  mangoCouBase: 240,
  mangoTrashLimit: 320,
  mangoTrashStackMax: 600,
  aggression: 0.8,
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

const PERSONALITY_AGGRESSION = {
  aggressive: 0.9,
  conservative: 0.5,
  veteran: 0.3,
};

function normalizePersonality(value) {
  const text = String(value || '').trim().toLowerCase();
  return Object.prototype.hasOwnProperty.call(PERSONALITY_AGGRESSION, text) ? text : '';
}

function setPersonality(value) {
  const personality = normalizePersonality(value);
  if (!personality) return false;
  config.personality = personality;
  config.aggression = PERSONALITY_AGGRESSION[personality];
  return true;
}

function init(options) {
  const input = options || {};
  config = {
    mode: String(input.mode || 'off').toLowerCase(),
    persona: Math.max(0, Math.floor(num(input.persona, 1))),
    personality: normalizePersonality(input.personality),
    weakBetMinFen: Math.max(0, Math.min(99, Math.floor(num(input.weakBetMinFen, 7)))),
    modelPath: String(input.modelPath || '').trim(),
    modelUrl: String(input.modelUrl || '').trim(),
    modelSha256: String(input.modelSha256 || '').trim(),
    counterRaise: input.counterRaise !== false && String(input.counterRaise || '1') !== '0',
    counterSmallUnits: Math.max(0.5, num(input.counterSmallUnits, 1.5)),
    counterMinTier: Math.max(0, Math.min(21, Math.floor(num(input.counterMinTier, 11)))),
    mainShoveChance: Math.max(0, Math.min(1, num(input.mainShoveChance, 0.1))),
    callGate: input.callGate !== false && String(input.callGate || '1') !== '0',
    callGateUnits: Math.max(0.5, num(input.callGateUnits, 1.5)),
    callGateStackRatio: Math.max(0, Math.min(1, num(input.callGateStackRatio, 0.5))),
    gambleMinUnits: Math.max(1, num(input.gambleMinUnits, 3)),
    gambleMaxStackRatio: Math.max(0.05, Math.min(1, num(input.gambleMaxStackRatio, 0.35))),
    gambleChance: Math.max(0, Math.min(1, num(input.gambleChance, 0.2))),
    mangoEnabled: input.mangoEnabled !== false && String(input.mangoEnabled || '1') !== '0',
    mangoBase: Math.max(1, num(input.mangoBase, 1000)),
    mangoMainMultiplier: Math.max(1, num(input.mangoMainMultiplier, 1.5)),
    mangoXiuBase: Math.max(1, num(input.mangoXiuBase, 320)),
    mangoCouBase: Math.max(1, num(input.mangoCouBase, 240)),
    mangoTrashLimit: Math.max(1, num(input.mangoTrashLimit, 320)),
    mangoTrashStackMax: Math.max(1, num(input.mangoTrashStackMax, 600)),
    aggression: Math.max(0, Math.min(1, num(input.aggression, 0.8))),
  };
  if (config.personality) {
    config.aggression = PERSONALITY_AGGRESSION[config.personality];
  }
  logger = input.logger;
  if (config.mode === 'off') {
    if (!loadLogged) log('info', '真人决策模型：off（走现有规则）');
    loadLogged = true;
    return { available: false, mode: config.mode };
  }
  const loaded = loadLocal();
  if (!loaded && config.modelUrl) downloadModel(config.modelUrl, modelFilePath());
  if (!loaded && !config.modelUrl) log('warn', '真人决策模型未配置本地文件或下载地址，先走现有规则');
  if (!loadLogged) log('info', '真人决策模型：' + config.mode + '，弱牌下注门槛 ' + config.weakBetMinFen + '，人设 ' + config.persona + '，激进 ' + config.aggression);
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
  // 文档「核心规则：无黑2」——黑桃2 / 梅花2 不参与成牌（地牌、地杠、地九王都要红2），
  // 所以“带主”判定里要把黑 2 排除，否则会把它当主牌去发招/必买。
  const isRed = (card) => { const suit = Number(card[0]) || 0; return suit === 0 || suit === 2; };
  const nums = list.map((c) => Number(c[1]));
  const mainNums = list
    .filter((c) => !(Number(c[1]) === 2 && !isRed(c)))
    .map((c) => Number(c[1]));
  const firstNums = [Number(list[0][1]), Number(list[1][1])];
  const firstHas = (value) => (firstNums.indexOf(value) >= 0 ? 1 : 0);
  const has = (value) => (mainNums.indexOf(value) >= 0 ? 1 : 0);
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
  const total = num(ctx.potTotal, 0) || num(ctx.beicount, 0);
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
  // v7 起模型直接用牌级（客服 2026-12-08 表）和主牌张数。
  const graded = typeof strategy.handGrade === 'function'
    ? strategy.handGrade(ctx.hand)
    : { grade: 0 };
  values.grade = Number(graded.grade) || 0;
  values.main_count = (stats.has_2 ? 1 : 0) + (stats.has_8 ? 1 : 0) + (stats.has_q ? 1 : 0);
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
  return {
    diu: !!flags.diu,
    xiu: !!flags.xiu,
    gen: !!flags.gen,
    qiao: !!flags.qiao,
    da: !!flags.da,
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

  const weakBetMinFen = num(ctx.weakBetMinFen, config.weakBetMinFen);
  const unit = unitOf(ctx);
  const tableBet = tableMaxOf(ctx);
  const call = Math.max(0, tableBet - myBetOf(ctx));
  const money = Math.max(0, num(ctx.money, 0));
  const pot = Math.max(potTotalOf(ctx), tableBet, unit);
  const allIn = myBetOf(ctx) + money;
  const hand = handClass(stats, ctx.hand);
  const shoutHand = isShoutHand(ctx.hand, hand);
  const dynamicTargets = legal.da ? dynamicRaiseTargets(ctx, hand) : [];
  // 够不够格「反加别人」：只有九王档（≥12）或对子（grade≥6）才反，
  // 天杠 11 / 地杠 10 这种只跟不反——不是特别大的牌，反别人就是白送。
  // （客服 2026-12-12 第97局：不羁的风 天杠11，瑞幸主动喊 480 后他反到 960，最后 -3660）
  const canReraiseByStature = Number(hand.tier) >= 12 || Number(hand.grade) >= 6;
  const aggression = Math.max(0, Math.min(1, num(config.aggression, 0.8)));
  let guardNote = '';
  let refinedByRule = false;
  let mangoRule = false;
  // 规则算完之后，下面还有几处“后置改写”（天杠不弃 / 弱牌不下注 / 全下改敲）。
  // 这些地方以前会悄悄覆盖前面的判断，导致“规则改了但日志看不出为什么”。
  // 现在每次改写都记一笔，最终写进 reason：改写 丢→大：天杠以上反招。
  const postChanges = [];
  const LABEL = { da: '大', gen: '跟', xiu: '休', diu: '丢', qiao: '敲', pass: '过' };
  const trackChange = (from, to, note) => {
    if (!from || !to || from === to) return;
    postChanges.push((LABEL[from] || from) + '→' + (LABEL[to] || to) + '：' + note);
  };
  if (config.counterRaise || config.callGate) {
    const refined = refineDecision({
      ctx, hand, legal, stats, chosen, target, call, money, unit, pot, allIn, aggression, dynamicTargets,
    });
    if (refined && refined.chosen) {
      chosen = refined.chosen;
      target = refined.target;
      guardNote = '；' + (refined.note || '规则');
      refinedByRule = true;
      mangoRule = String(refined.note || '').indexOf('芒果') >= 0;
    }
  }

  // 加注幅度兜底：一次加注不超过“当前跟注的 2.5 倍”（没注时不超过 5 个底皮），
  // 避免 3 张牌阶段拿着「对子 + 小尾」直接把 6400 推上去
  // （客服 2026-12-09：清欢 J J 8 5、第一张买 5，凭什么发招 6400）。
  // 芒果相关的全下/抢注不动（那是明确要抢的场面）。
  if (chosen === 'da' && !/芒果/.test(guardNote || '')) {
    // 对子及以上（grade ≥6）不封顶：拿到对子就该把价推上去
    // （客服 2026-12-10：对子审货之后要能大金额发招）。
    if (Number(hand.grade) >= 6) {
      // 跳过封顶
    } else {
    const unitCap = 5 * unit;
    const capRaise = call > 0 ? Math.max(unitCap, 2.5 * call) : unitCap;
    if (target > capRaise) {
      const lower = dynamicTargets.filter((v) => v > 0 && v <= capRaise).sort((a, b) => b - a)[0];
      if (lower) {
        target = lower;
        guardNote += '；加注封顶';
      } else if (legal.gen) {
        chosen = 'gen';
        target = tableBet;
        guardNote += '；加注过大改跟';
      }
    }
    }
  }
  // 三张牌阶段：对面第 3 张是 Q/J/K/王 这种大牌（单张看不清点数，但明显能组大牌），
  // 我们最好的一门又不到 9 点 → 不许主动加注，改休/跟
  // （客服 2026-12-10：瑞幸 第三张买出 红桃Q，陆青雪 6♦6♣ 已经不行了，就该休给他）。
  // 三张阶段：面上已经有人买到高牌（7/8/9/Q/2），我们最好一门又不到 8 点
  // → 不许发招（芒果也不能强推），改休/跟。
  // 客服 2026-12-10：面上没人买 7/8/9/Q/2 时才该继续发招。
  if (chosen === 'da' && Number(ctx.handCount) === 3 && !hand.strong) {
    const ranks3 = [];
    for (const item of (Array.isArray(ctx.table) ? ctx.table : [])) {
      const cs = (item && Array.isArray(item.cards) ? item.cards : []);
      for (const c of cs) ranks3.push(cardRankOf(c));
    }
    const hiOnTable = ranks3.some((r) => r >= 7 || r === 2);
    if (hiOnTable && bestHeadFen(ctx.hand, ctx.opts || {}) < 8) {
      // 低波（≤3000）且带主：客服要求“基本必发、必跟”，这里不降到休。
      const lowStackMain = hand.hasMain && money > 0 && money <= 3000;
      if (call > 0 && legal.gen) {
        chosen = 'gen';
        target = tableBet;
        guardNote += '；面上有人买高牌，改跟';
      } else if (legal.xiu && !(lowStackMain && legal.da)) {
        chosen = 'xiu';
        target = null;
        guardNote += '；面上有人买高牌，改休';
      }
    }
  }
  if (chosen === 'da' && Number(ctx.handCount) === 3) {
    // 只有「主牌」才可能组合出大牌（参考牌型展示：天/地/人/和 与各种九王、杠都要 2、8、Q、红4）。
    // J/K/10 这些凑不出大牌，不算威慑。
    const main3 = visibleHasMainCard(ctx);
    if (main3 && bestHeadFen(ctx.hand, ctx.opts || {}) < 9) {
      const lowStackMain3 = hand.hasMain && money > 0 && money <= 3000;
      if (call > 0 && legal.gen) {
        chosen = 'gen';
        target = tableBet;
        guardNote += '；对面亮主牌，改跟';
      } else if (legal.xiu && !(lowStackMain3 && legal.da)) {
        chosen = 'xiu';
        target = null;
        guardNote += '；对面亮主牌，改休';
      }
    }
  }
  // 四张牌已定型而且明显不行（最小门 ≤1，或最大门 ≤7）→ 一律不许发招，
  // 改休（没人下注）或跟（下注很小），别在第三轮还大注送钱
  // （客服 2026-12-10：洛子霜 4 张 1点/9点，已经知道不行了还 大 2560）。
  if ((chosen === 'da' || chosen === 'qiao') && Number(ctx.handCount) >= 4 && !hand.strong) {
    const splitNow = strategy.chooseSplit(ctx.hand, ctx.opts || {}, ctx.table || []);
    const cs = (splitNow && splitNow.cards) || [];
    if (cs.length >= 4) {
      const f1 = strategy.pairFen(cs[0], cs[1], ctx.opts || {});
      const f2 = strategy.pairFen(cs[2], cs[3], ctx.opts || {});
      const lo4 = Math.min(f1, f2);
      const hi4 = Math.max(f1, f2);
      // 有一门够强（≥10，天杠以上）就不是“定型不行”——13/1 这种是「大门稳赢、小门送掉」，
      // 不能因为尾门小就把天九王判成死牌（客服反复反馈大牌被休/弃）。
      // 「定型不行」= 有一门废掉（≤1）或最好一门很小（≤6）；
      // 两门都 7 点属于“平庸但不死”，不该被一律休掉。
      if (hi4 < 10 && (lo4 <= 1 || hi4 <= 6)) {
        if (call > 0 && legal.gen && call <= 2 * unit) {
          chosen = 'gen';
          target = tableBet;
          guardNote += '；四张定型不行，改跟';
        } else if (legal.xiu) {
          chosen = 'xiu';
          target = null;
          guardNote += '；四张定型不行，改休';
        } else if (legal.gen) {
          chosen = 'gen';
          target = tableBet;
          guardNote += '；四张定型不行，改跟';
        } else {
          // 只剩「敲」也不能敲：牌已经定型不行，敲就是送钱。
          chosen = 'diu';
          target = null;
          guardNote += '；四张定型不行，改弃';
        }
      }
    }
  }
  // 筹码不多时发招直接「敲」（全下），不要固定翻倍加注再被反一手：
  // 自己（或对手）只剩两三千、已经去了一两千的时候，翻倍加注太傻
  // （客服 2026-12-10：洛子霜 剩 220 还要 大 2560）。
  if (chosen === 'da' && legal.qiao && money > 0 && !potCommittedIn({ ctx })) {
    const stack = money + myBet;
    if (target >= 0.5 * stack) {
      chosen = 'qiao';
      target = allIn;
      guardNote += '；筹码不多，直接敲';
    }
  }
  // 对面已经亮出 9 点以上的成牌，我们头门压不过 → 不许主动加注，改成休/跟
  // （客服 2026-12-10：瑞幸 亮了天牌还喊钱，陆青雪 双花6 在面上，应该休给他，不该继续加）。
  if (chosen === 'da') {
    const visBig = maxVisibleOpponentFen(ctx);
    // 两门都 ≥8（头尾都厚）时不降到休：我们有一门稳赢，正常扯牌/跟就行。
    const thickDoors = (function () {
      if (Number(ctx.handCount) < 4) return false;
      const sp = strategy.chooseSplit(ctx.hand, ctx.opts || {}, ctx.table || []);
      const cs = (sp && sp.cards) || [];
      if (cs.length < 4) return false;
      const d1 = strategy.pairFen(cs[0], cs[1], ctx.opts || {});
      const d2 = strategy.pairFen(cs[2], cs[3], ctx.opts || {});
      return Math.min(d1, d2) >= 8;
    })();
    // 三张阶段：我们这一门已成型（板五九/和五九 9.x），而对面只比我们大一点点
    // （差 2 点以内）→ 照常发招，别退。
    // （客服 2026-12-11：德高望重 5♠2♥4♣ 板五九 9.68，外面才 9 点，不该休）
    const headF = bestHeadFen(ctx.hand, ctx.opts || {});
    // 对面比我们明显大就不算“只大一点点”，仍按原规则收手。
    // 但 9 点档（天关九 9.95 / 地关九 9.93）是成型牌里最强的一档，
    // 对面地九王 12 只差 2.05 档，值得博一手——放宽到差 3 档以内。
    // （客服 2026-12-12 18:52 第15局：洛子霜 2♦7♥Q♥ 天关九，对面12点，被这条判休）
    const formedHeadBeats = Number(ctx.handCount) <= 3 && headF >= 9
      && visBig > 0 && visBig < headF + 2.5;
    if (visBig >= 9 && visBig >= headF && !thickDoors && !formedHeadBeats) {
      if (call > 0 && legal.gen) {
        chosen = 'gen';
        target = tableBet;
        guardNote += '；对面已成牌，改跟';
      } else if (legal.xiu) {
        chosen = 'xiu';
        target = null;
        guardNote += '；对面已成牌，改休';
      }
    }
  }
  // 三张牌阶段：组合不出大牌（最好的一门 ≤7 点）而且手里没有主牌
  // → 一律不发招（芒果也不行），只能跟/休/丢
  // （客服 2026-12-10：洛子霜 J♣6♦10♣ 啥都没有还下 840，明显送钱；
  //  至少要“有可能组合出大牌”才许发招）。
  // 注意：这里不排除“带主”——bestHeadFen ≤7 已经说明三张里任何两两组合都到不了 8 点，
  // 带 8/8 这种同数不同色（6 点）也组合不出大牌，照样不该发招
  // （客服 2026-12-10：雾漫版 4♦8♠8♥ 已看到第四张，还下 358）。
  if (chosen === 'da' && Number(ctx.handCount) >= 3 && !hand.strong
    && bestHeadFen(ctx.hand, ctx.opts || {}) <= 7) {
    const small3 = dynamicTargets.filter((v) => v > 0 && v <= 2 * unit).sort((a, b) => a - b)[0];
    if (call <= 0) {
      if (legal.xiu) {
        chosen = 'xiu';
        target = null;
        guardNote += '；三张组合不出大牌，改休';
      } else if (legal.gen) {
        chosen = 'gen';
        target = tableBet;
        guardNote += '；三张组合不出大牌，改跟';
      }
    } else if (small3) {
      target = small3;
      guardNote += '；三张组合不出大牌，只小注';
    } else if (legal.gen) {
      chosen = 'gen';
      target = tableBet;
      guardNote += '；三张组合不出大牌，改跟';
    }
  }
  // 烂牌/散牌（点力 <9）就算带主，也只允许小注（≤3 个底皮）：
  // 带主可以“喊钱”，但不能拿 3 点、6 点的牌推大注甚至全下
  // （客服 2026-12-09：欲望失宠 7+6 / 8+8 第三轮大 2280，不应该买）。
  if (chosen === 'da' && Number(hand.grade) <= 3 && Number(hand.tier) < 9 && !hand.strong) {
    const cap = 3 * unit;
    if (!(target > 0) || target > cap) {
      const small = dynamicTargets.filter((v) => v > 0 && v <= cap).sort((a, b) => a - b)[0];
      if (small) {
        target = small;
        guardNote += '；烂牌只小注';
      } else if (legal.gen) {
        chosen = 'gen';
        target = tableBet;
        guardNote += '；烂牌不加大，跟';
      }
    }
  }
  // 天杠以上：面对下注不弃；但对面已经亮出更大的成牌时不再强行反招
  // （客服 2026-12-09：归鹤鸣 天官八买差、对面天官九，800 都要丢）。
  if (hand.tianGang && call > 0 && (chosen === 'xiu' || chosen === 'diu')
    && maxVisibleOpponentFen(ctx) < Number(hand.tier)) {
    const before = chosen;
    let note = '';
    if (legal.gen) { chosen = 'gen'; target = tableBet; note = '天杠以上不弃'; }
    else if (legal.qiao) { chosen = 'qiao'; target = allIn; note = '天杠以上敲'; }
    else if (legal.da && dynamicTargets.length) {
      chosen = 'da'; target = pickRaiseTarget(dynamicTargets, hand, aggression, allIn); note = '天杠以上反招';
    }
    if (note) { trackChange(before, chosen, note); guardNote += '；' + note; }
  }

  // 无主弱牌：便宜跟注放行；贵注/主动加注仍然拦。
  const weak = !hand.strong && !hand.medium && !hand.mainOnly && stats.fen_hi <= weakBetMinFen;
  const expensiveCall = call > 0 && (
    call > config.callGateUnits * unit
    || (money > 0 && call > config.callGateStackRatio * money)
    || (pot > 0 && call / (pot + call) > 0.3)
  );
  if (weak && !shoutHand && !refinedByRule && (chosen === 'da' || chosen === 'qiao' || (config.callGate && chosen === 'gen' && expensiveCall))) {
    const before = chosen;
    if (legal.xiu) chosen = 'xiu';
    else if (legal.diu) chosen = 'diu';
    if (chosen === 'xiu' || chosen === 'diu') {
      amount = null;
      target = null;
      trackChange(before, chosen, '弱牌不下注');
      guardNote += '；弱牌不下注';
    }
  }

  if (chosen === 'da') {
    if (!legal.da) return ruleDecision;
    // 客服反馈③：不要永远落回 320/640/1280，按底池/对手注生成动态档位。
    if (!refinedByRule || !(target > 0)) {
      target = pickRaiseTarget(dynamicTargets, hand, aggression, allIn);
    }
    if (!(target > 0)) return ruleDecision;
    if (target >= allIn - 1e-9 && legal.qiao) {
      trackChange('da', 'qiao', '加注到位即全下');
      chosen = 'qiao';
      target = allIn;
      guardNote += '；全下';
    }
    amount = chosen === 'da' ? Math.trunc(target) : null;
  } else if (chosen === 'gen') {
    target = tableBet > 0 ? tableBet : target;
    amount = null;
  } else if (chosen === 'qiao') {
    if (!(allIn > 0)) return ruleDecision;
    target = allIn;
    amount = null;
  } else {
    target = null;
    amount = null;
  }
  if (chosen === 'da' && !(amount > 0)) return ruleDecision;
  if (chosen === 'da' && amount >= allIn && legal.qiao) {
    trackChange('da', 'qiao', '金额触顶改敲');
    chosen = 'qiao';
    target = allIn;
    amount = null;
    guardNote += '；改敲';
  }

  // 最终兜底④：本轮没人下注（call=0）时，「敲」和「跟」都没有意义
  // （敲=全下梭哈、跟=跟 0）。有加注档就改成最小档发招，否则退回休/丢。
  // 强牌（对子/杠/九王）无注时该「敲」吃皮，不能被这条改掉（客服反复反馈对子休牌）。
  // 但三张/四张没成型（最好 <8）时也不能靠这条发招——牌不行就是不行。
  // （客服 2026-12-11：天哥 2♦Q♦J♠ 三张只有 4 点、+10♥ 后 4/1，还在发招下注）
  const flatNoBet = (function () {
    const hc0 = Number(ctx.handCount);
    if (hc0 <= 2) return false;
    if (hc0 === 3) return Math.floor(bestHeadFen(ctx.hand, ctx.opts || {})) < 8;
    const sp0 = strategy.chooseSplit(ctx.hand, ctx.opts || {}, ctx.table || []);
    const cs0 = (sp0 && sp0.cards) || [];
    if (cs0.length < 4) return false;
    const d10 = strategy.pairFen(cs0[0], cs0[1], ctx.opts || {});
    const d20 = strategy.pairFen(cs0[2], cs0[3], ctx.opts || {});
    return Math.max(d10, d20) < 8;
  })();
  if ((chosen === 'qiao' || chosen === 'gen') && call <= 0
    && !hand.strong && Number(hand.grade) < 6 && Number(hand.tier) < 8
    && !flatNoBet) {
    const smallT = dynamicTargets.filter((v) => v > 0).sort((a, b) => a - b)[0];
    if (smallT) {
      chosen = 'da';
      target = smallT;
      amount = null;
      postChanges.push('无注改发招');
    } else if (legal.xiu) {
      chosen = 'xiu';
      target = null;
      amount = null;
      postChanges.push('无注不许敲/跟→休');
    } else if (legal.diu) {
      chosen = 'diu';
      target = null;
      amount = null;
      postChanges.push('无注不许敲/跟→丢');
    }
  }
  // 最终兜底②：四张已定型且明显不行（最小门 ≤1 或 最大门 ≤7）时，敲/大一律不允许。
  // 客服 2026-12-10：洛子霜 4 张全看完、牌差，别人都休下来了，他却主动敲。
  if ((chosen === 'qiao' || chosen === 'da') && Number(ctx.handCount) >= 4 && !hand.strong) {
    const spDead = strategy.chooseSplit(ctx.hand, ctx.opts || {}, ctx.table || []);
    const csDead = (spDead && spDead.cards) || [];
    if (csDead.length >= 4) {
      const d1 = strategy.pairFen(csDead[0], csDead[1], ctx.opts || {});
      const d2 = strategy.pairFen(csDead[2], csDead[3], ctx.opts || {});
      if (Math.max(d1, d2) < 10 && (Math.min(d1, d2) <= 1 || Math.max(d1, d2) <= 6)) {
        if (call > 0 && legal.gen && call <= 2 * unit) {
          chosen = 'gen';
          target = tableBet;
          amount = null;
          postChanges.push('死牌不许敲→跟');
        } else if (legal.xiu) {
          chosen = 'xiu';
          target = null;
          amount = null;
          postChanges.push('死牌不许敲→休');
        } else {
          chosen = 'diu';
          target = null;
          amount = null;
          postChanges.push('死牌不许敲→弃');
        }
      }
    }
  }
  // 最终兜底③：散牌（grade ≤2）且无主，不允许发招或跟牌，
  // 只允许 休 / 丢（高芒果例外）。这条把「九点以上推」「已投入跟」「识破打鸡跟」
  // 这些零散规则一次性兜住。
  // 豁免：拆牌后两门都不薄（都 ≥7）就不当散牌处理——
  // handGrade 只看头门，像「2♥花牌Q♠8♦」（10点/8点）可能被判成散牌，
  // 一拦就全丢了（客服 2026-12-11：陆青雪 10点/8点 的牌被当成散牌丢掉）。
  const doorsThickForScatter = (function () {
    if (Number(ctx.handCount) < 4) return false;
    const sp = strategy.chooseSplit(ctx.hand, ctx.opts || {}, ctx.table || []);
    const cs = (sp && sp.cards) || [];
    if (cs.length < 4) return false;
    const d1 = strategy.pairFen(cs[0], cs[1], ctx.opts || {});
    const d2 = strategy.pairFen(cs[2], cs[3], ctx.opts || {});
    return Math.min(d1, d2) >= 7;
  })();
  // 同样按实际点数兜一道：7 点、8 点的牌不算真散牌。
  // （客服 2026-12-11：陆青雪 6♦J♠ 7 点被判散牌，一路休）
  const scatterPt = (function () {
    const l = (Array.isArray(ctx.hand) ? ctx.hand : []);
    let b = 0;
    if (l.length === 2) return Math.floor(strategy.pairFen(l[0], l[1], ctx.opts || {}));
    for (let i = 0; i < l.length; i += 1) {
      for (let j = i + 1; j < l.length; j += 1) {
        b = Math.max(b, strategy.pairFen(l[i], l[j], ctx.opts || {}));
      }
    }
    return Math.floor(b);
  })();
  // 无主要成型（≥8），带主 4 点就够（能裂变）
  const scatterFloor2 = hand.hasMain ? 4 : 8;
  const trueScatter = Number(hand.grade) <= 2 && scatterPt < scatterFloor2;
  if ((chosen === 'da' || chosen === 'gen') && trueScatter && !hand.hasMain
    && !doorsThickForScatter) {
    const mangX = num(ctx.mangAmount, 0);
    const mangoOk = mangX > 0 && money > 0 && mangX >= 0.5 * money;
    if (!mangoOk) {
      if (legal.xiu) {
        chosen = 'xiu';
        target = null;
        amount = null;
        postChanges.push('散牌不许买→休');
      } else if (legal.diu) {
        chosen = 'diu';
        target = null;
        amount = null;
        postChanges.push('散牌不许买→丢');
      }
    }
  }
  // 最终兜底⑤：我是这一圈最后一个说话、没人下注、牌级 ≥4（一般牌型以上）：
  // 绝不能休（一休这一圈就结束，好牌白拿）。有加注档就发最小档。
  // 但三张阶段如果最好一门 <8（完全没成型），不该靠这条强推：
  // 前 3 张就能看出牌不行，第 4 张凑成天杠/九王是运气，不该拿它当发招理由。
  // （客服 2026-12-11：德高 J♠5♠2♥ 三张 7 点靠这条在发招）
  // 两张阶段同样：组合 <6 点（10♦2♥=2 这种）时也不该强推发招。
  // （客服 2026-12-11：陆青雪 10♦2♥ 2 点靠这条在发招下注 2000）
  const flatTwoLast = Number(ctx.handCount) <= 2
    && Math.floor(bestHeadFen(ctx.hand, ctx.opts || {})) < 6;
  // 三张 <9（含 8 点档）都不强推发招：8 点在第 4 张凑对子全靠运气，
  // 前面牌不大还主动喊钱就是白送（客服 2026-12-12 第22局 洛子霜 8.18 被这条改成喊 780）。
  const flatThreeLast = Number(ctx.handCount) === 3
    && Math.floor(bestHeadFen(ctx.hand, ctx.opts || {})) < 9;
  // 四张：拆出来两门都 <8（完全没成型）也不强推。
  // （客服 2026-12-11：天哥 2♦Q♦J♠10♥ 四张 4/1，靠这条在发招）
  const flatFourLast = (function () {
    if (Number(ctx.handCount) < 4) return false;
    const sp = strategy.chooseSplit(ctx.hand, ctx.opts || {}, ctx.table || []);
    const cs = (sp && sp.cards) || [];
    if (cs.length < 4) return false;
    const d1 = strategy.pairFen(cs[0], cs[1], ctx.opts || {});
    const d2 = strategy.pairFen(cs[2], cs[3], ctx.opts || {});
    return Math.max(d1, d2) < 8;
  })();
  // 注意：call = tableBet - myBet，所以 call===0 有两种含义——
  //   ① 桌上没人下注（tableBet===0）
  //   ② 我已经跟满这一轮（tableBet===myBet）
  // 只有 ① 才该「最后一个说话就发招」；② 时对手已经成牌，改成发招就是白送。
  // （客服 2026-12-12 18:52 第15局：洛子霜 天关九 vs 对面13点，
  //   本来改成休，又被这条 call<=0 误判改成发招）
  if (chosen === 'xiu' && call <= 0 && Number(tableMaxOf(ctx)) <= 0 && Number(hand.grade) >= 4
    && !flatThreeLast && !flatTwoLast && !flatFourLast) {
    const lastNow = Number(ctx.roundActs || 0) >= Math.max(1, Number(ctx.playersLeft || 1) - 1);
    const lowT = dynamicTargets.filter((v) => v > 0).sort((a, b) => a - b)[0];
    if (lastNow && lowT) {
      chosen = 'da';
      target = lowT;
      amount = null;
      postChanges.push('最后说话不许休→发招');
    }
  }
  // 最终兜底：带主牌不许弃（客服 2026-12-10 连续多次反馈）。
  // 前面二十多条弃牌规则各管一段，难免还有漏的；这里在返回前统一拦一次：
  // 有主 + 有人下注 + 还能动作（跟或敲）→ 一律跟/敲，不再弃。
  // 只有两种例外保留弃牌：四张牌拆出来两门都打不动、以及对手亮出的成牌我们已经压不过。
  if (chosen === 'diu' && hand.hasMain && call > 0 && money > 0 && !potCommittedIn({ ctx })) {
    let keepFold = false;
    // 两张阶段：组合 ≤4 点（8♦4♦=2 这种）时保留弃牌——主牌救不回来。
    // （客服 2026-12-11：德高 8♦4♦ 2 点，被反 720/1440 还在跟）
    if (Number(ctx.handCount) <= 2) {
      const lf2 = (Array.isArray(ctx.hand) ? ctx.hand : []);
      let bf2 = 0;
      for (let i = 0; i < lf2.length; i += 1) {
        for (let j = i + 1; j < lf2.length; j += 1) {
          bf2 = Math.max(bf2, strategy.pairFen(lf2[i], lf2[j], ctx.opts || {}));
        }
      }
      const dbl = lf2.some((c) => Number(c[1]) === 2) && lf2.some((c) => Number(c[1]) === 12);
      if (Math.floor(bf2) <= 4 && !dbl) keepFold = true;
    }
    // 三张阶段 8 点档（<9）：带主也不该被这条兜底改成「敲」——
    // 前 3 张只有 8 点，第 4 张凑成对子是运气，敲全下就是拿运气赌。
    // （客服 2026-12-12 第 94 局：陆野竹 10♥6♥8♥ 三张 8.16，被「带主不弃→敲」改成敲）
    if (Number(ctx.handCount) === 3
      && Math.floor(bestHeadFen(ctx.hand, ctx.opts || {})) < 9) {
      keepFold = true;
    }
    // 三张阶段：组合确实定型很差（最好一门 ≤7）时保留弃牌（客服认可清欢 2♦Q♣J♥ 该丢）
    if (Number(ctx.handCount) === 3 && bestHeadFen(ctx.hand, ctx.opts || {}) <= 7) {
      keepFold = true;
    }
    if (Number(ctx.handCount) >= 4) {
      const sp = strategy.chooseSplit(ctx.hand, ctx.opts || {}, ctx.table || []);
      const cs = (sp && sp.cards) || [];
      if (cs.length >= 4) {
        const g1 = strategy.pairFen(cs[0], cs[1], ctx.opts || {});
        const g2 = strategy.pairFen(cs[2], cs[3], ctx.opts || {});
        // 两门都小（最大门 ≤7）才算真死牌，才允许带主弃；
        // 有一门 8 点以上就还有赢面，不该白丢。
        if (Math.max(g1, g2) <= 7) keepFold = true;
        // 或者「有死门」（最小门 ≤2）且大门不是九王/对子（<13）——
        // 一门必输、另一门也不硬，跟着喊钱就是送。
        // （客服 2026-12-12 第45局：不羁的风 8♣5♠4♣3♥ 拆 9/1，被这条改成敲）
        if (Math.min(g1, g2) <= 2 && Math.max(g1, g2) < 13) keepFold = true;
      }
    }
    const visFinal = maxVisibleOpponentFen(ctx);
    if (visFinal >= 10 && visFinal > Number(hand.tier)) keepFold = true;
    // 对面买出的 9 点档强牌（地关九 9.93 等）压过我们最好组合，且我们两门都薄：
    // 认亏后不要再被「带主不弃」改成跟/敲（客服 2026-12-17 第63局 沈子川）。
    if (!keepFold && Number(ctx.handCount) >= 4 && visFinal >= 9) {
      let mKeep = 0;
      const lK = (Array.isArray(ctx.hand) ? ctx.hand : []);
      for (let a = 0; a < lK.length; a += 1) {
        for (let b = a + 1; b < lK.length; b += 1) {
          mKeep = Math.max(mKeep, strategy.pairFen(lK[a], lK[b], ctx.opts || {}));
        }
      }
      if (mKeep > 0 && mKeep < 10 && mKeep < visFinal) {
        const spK = strategy.chooseSplit(ctx.hand, ctx.opts || {}, ctx.table || []);
        const csK = (spK && spK.cards) || [];
        if (csK.length >= 4) {
          const k1 = strategy.pairFen(csK[0], csK[1], ctx.opts || {});
          const k2 = strategy.pairFen(csK[2], csK[3], ctx.opts || {});
          if (Math.floor(Math.min(k1, k2)) < 8) keepFold = true;
        }
      }
    }
    if (!keepFold) {
      if (money >= call && legal.gen) {
        chosen = 'gen';
        target = tableBet;
        amount = null;
        postChanges.push('带主不弃→跟');
      } else if (legal.qiao) {
        chosen = 'qiao';
        target = allIn;
        amount = null;
        postChanges.push('带主不弃→敲');
      }
    }
  }
  // 【三张 8 点档（<9）不主动喊钱】——收口闸，管住所有把 chosen 改成 da 的规则。
  // 前 3 张只有 8 点，第 4 张能不能凑出来全看运气；余额还厚的时候主动喊就是白送。
  // 只有短码（余额 ≤3 个底皮，靠喊一把搏）才允许，双刀（2+Q）除外。
  // （客服 2026-12-12 第53局：清欢 4♥2♦6♣ 三张 8.18、余额 6240，第二轮还主动喊 960）
  if (chosen === 'da' && Number(ctx.handCount) === 3) {
    const lG = (Array.isArray(ctx.hand) ? ctx.hand : []);
    let bG = 0;
    let h2G = false;
    let hqG = false;
    for (let i = 0; i < lG.length; i += 1) {
      const v = Number(lG[i] && lG[i][1]);
      if (v === 2) h2G = true;
      if (v === 12) hqG = true;
      for (let j = i + 1; j < lG.length; j += 1) {
        bG = Math.max(bG, strategy.pairFen(lG[i], lG[j], ctx.opts || {}));
      }
    }
    const shortStackG = money > 0 && money <= 3 * unit;
    if (Math.floor(bG) < 9 && !(h2G && hqG) && !shortStackG) {
      const before = chosen;
      const tableG = tableMaxOf(ctx);
      if (tableG > 0 && legal.gen) { chosen = 'gen'; target = tableG; amount = null; }
      else if (legal.xiu) { chosen = 'xiu'; target = null; amount = null; }
      else if (legal.diu) { chosen = 'diu'; target = null; amount = null; }
      if (chosen !== before) {
        trackChange(before, chosen, '三张8点档不主动喊');
        postChanges.push('三张8点档不主动喊');
      }
    }
  }
  // 【顶配牌 95% 发招 / 5% 休】三张已经是 9 点档（梅十九/板五九/和五九…）这种顶配时，
  // 默认就该发招硬顶；只有同时满足「人多（≥4家）+ 头家发招 + 对方买出 8/9/Q/2 高牌」
  // 才有小概率（5%）休一手做节奏，其余一律发招/跟。
  // 两个人对买时几乎不会休。
  // （客服 2026-12-13 第2局：陆野竹 8♠10♠9♣ 梅十九 9.7，这种牌不该休）
  if (Number(ctx.handCount) === 3 && (chosen === 'gen' || chosen === 'da')
    && !potCommittedIn({ ctx })) {
    const bestTop = bestHeadFen(ctx.hand, ctx.opts || {});
    const people = Number(ctx.playersStart || 0);
    const raiserN = Number(ctx.raiserRaises || 0);
    const visCards = (Array.isArray(ctx.table) ? ctx.table : []).reduce((acc, it) => {
      const cs = (it && Array.isArray(it.cards) ? it.cards : [])
        .filter((c) => Array.isArray(c) && Number(c[1]) > 0).slice(-2);
      return acc.concat(cs);
    }, []);
    const hasHigh = visCards.some((c) => [2, 8, 9, 12].includes(Number(c[1])));
    const canRest = people >= 4 && raiserN >= 1 && hasHigh;
    if (Math.floor(bestTop) >= 9 && canRest && legal.xiu && Math.random() < 0.05) {
      trackChange(chosen, 'xiu', '顶配牌偶尔休一手(5%)');
      chosen = 'xiu';
      target = null;
      amount = null;
      postChanges.push('顶配牌偶尔休一手(5%)');
    }
  }
  const probText = '丢' + pFold.toFixed(2) + ' 休' + pRest.toFixed(2) + ' 下注' + pBet.toFixed(2);
  const candidateText = [
    (legal.gen && tableBet > myBetOf(ctx)) ? '跟' + tableBet : '',
    legal.qiao ? '敲' + allIn : '',
  ].concat(dynamicTargets.map((value) => '大' + value)).filter(Boolean).join('/') || '无';
  const reason = '金额模型 ' + probText + '；预测下注 ' + Math.round(predicted)
    + '，候选 ' + candidateText + '，选择 ' + (target == null ? ACTION_TO_LABEL[chosen] : ACTION_TO_LABEL[chosen] + Math.round(target))
    + '；底皮 ' + unit + '，跟注 ' + call + '，余额 ' + money + '（' + (money > 0 && money <= config.counterSmallUnits * unit ? '短码' : '深码') + '）'
    + '；牌力 ' + Math.floor(Number(hand.tier) || 0) + (hand.hasMain ? ' 含主' : '') + '；意图 ' + String(ctx.intent || 'neutral')
    + '；人设 ' + config.persona + '；激进 ' + aggression.toFixed(2)
    + (num(ctx.mangAmount, 0) > 0 ? '；芒果 ' + Math.round(num(ctx.mangAmount, 0)) : '')
    + guardNote
    + (postChanges.length ? '；改写 ' + postChanges.join(' | ') : '');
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
      rule: guardNote,
      handTier: hand.tier,
      hasMain: hand.hasMain,
      call,
      money,
      shortStack: money > 0 && money <= config.counterSmallUnits * unit,
      aggression,
    },
  };
}

// 【硬约束】桌面可见牌永远只有对手买出来的第 3、4 张（两张）。
// 客户端 refreshPublicTable 已经只放这两张；这里再兜一道：
// 任何来源送了 >2 张，一律截成"最后两张"，让暗牌在结构上无法参与计算。
// （客服多次强调：不许拿看不见的第 1、2 张做计算）
function clampVisibleTable(ctx) {
  if (!ctx || !Array.isArray(ctx.table)) return ctx;
  ctx.table = ctx.table.map((item) => {
    if (!item || !Array.isArray(item.cards)) return item;
    const valid = item.cards.filter((c) => Array.isArray(c) && Number(c[1]) > 0);
    if (valid.length <= 2) return item;
    return Object.assign({}, item, { cards: valid.slice(-2) });
  });
  return ctx;
}

function decide(ctx, ruleDecision) {
  clampVisibleTable(ctx);
  if (config.mode === 'off' || !model) return ruleDecision;
  return decideAmount(ctx, ruleDecision);
}


function clampNum(value, min, max) {
  const n = Number(value);
  if (!Number.isFinite(n)) return min;
  return Math.max(min, Math.min(max, n));
}

// 2/8/Q 是主牌；天杠以上（默认 >=11）才算真正的大牌。
// mainOnly = 只有主牌、没有对子/保护牌，用于“带主牌不能无脑跟”的跟注纪律。
function handClass(stats, handCards) {
  let tier = Math.max(Number(stats.first_pair_fen) || 0, Number(stats.fen_hi) || 0);
  // 2~3 张牌时用“最佳两两组合”补足点数：三张牌凑出的 9 点也要能发招
  // （客服 2026-12-08：暮烟 6,J,8 与月色 9,6,10 都该发招，而不是休）。
  if (Array.isArray(handCards) && handCards.length >= 2 && handCards.length <= 3) {
    const cards = handCards.filter((c) => Array.isArray(c) && Number(c[1]) > 0);
    let best = 0;
    for (let i = 0; i < cards.length; i += 1) {
      for (let j = i + 1; j < cards.length; j += 1) {
        const fen = strategy.pairFen(cards[i], cards[j], {});
        if (fen > best) best = fen;
      }
    }
    if (best > tier) tier = best;
  }
  const hasMain = !!(stats.has_2 || stats.has_8 || stats.has_q);
  const premium = tier >= config.counterMinTier;
  // 客服 2026-12-08 牌级表（含颜色）：9 顶级大牌 / 8 中豹对子 / 7 红对子 /
  // 6 黑对子 / 5 一般好牌 / 4 一般牌型 / 3 烂牌 / 2 散牌。
  // 对子必须同数字同颜色；同数字不同颜色不是对子（4♦+4♣ 只是 8 点散牌）。
  const graded = typeof strategy.handGrade === 'function'
    ? strategy.handGrade(handCards)
    : { grade: 0, name: '' };
  const grade = Number(graded.grade) || 0;
  const gradeKnown = grade >= 2;
  const pair = gradeKnown ? grade >= 6 : !!stats.is_pair;
  // 红对子及以上（含顶级大牌/中豹对子）是真强牌，永不弃、可反招；
  // 黑对子算好牌（可以跟、可以小加），但不当成顶级牌硬敲。
  const strongHand = gradeKnown ? grade >= 7 : (pair || premium || Number(stats.fen_hi) >= 10);
  const medium = !strongHand && (gradeKnown
    ? grade === 6 || grade === 5
    : !!(stats.protect_big || tier >= 9));
  // 烂牌 = 客服名单里的烂牌；散牌比烂牌还差。
  const trashGrade = gradeKnown ? grade <= 3 : false;
  return {
    tier,
    hasMain,
    mainCount: (stats.has_2 ? 1 : 0) + (stats.has_8 ? 1 : 0) + (stats.has_q ? 1 : 0),
    hasDi: !!stats.has_2,
    pair,
    premium,
    medium,
    strong: strongHand,
    mainOnly: hasMain && !strongHand && !medium,
    tianGang: premium,
    grade,
    gradeName: graded.name || '',
    gradeKnown,
    trashGrade,
  };
}

// “大”不再只取 betUnits 三档：按底皮取整，围绕底池/对手注生成动态档位。
// 只用其他玩家最后两张公开牌：前两张是暗牌，机器人看不到，也不能拿来决策。
// 客服口径的“两张牌”烂牌组合（不分颜色）：
// 13=1+3、18=1+8、19=1+9、24=2+4、26=2+6、27=2+7、36=3+6、
// 38=3+8、39=3+9、45=4+5、48=4+8、58=5+8、J8=11+8、J9=11+9、双花8（非真对子的两张 8）。
const TRASH_COMBOS = [
  '1+3', '1+8', '1+9', '2+4', '2+6', '2+7',
  '3+6', '3+8', '3+9', '4+5', '4+8', '5+8',
  '3+11', '4+11', '5+11', '6+11', '7+11',
  '8+11', '9+11', '8+8',
];

// 客服 2026-12-07 21:52（后一条，覆盖“别用烂牌喊钱”）：这些前两张组合可以主动喊。
// 49=4+9、59=5+9、48=4+8、58=5+8、18=1+8、19=1+9、J8=11+8，以及任何带主牌（2/8/Q）的牌型。
const SHOUT_COMBOS = ['4+9', '5+9', '4+8', '5+8', '1+8', '1+9', '8+11'];

function isShoutHand(hand, handClassValue) {
  // 【总闸·烂牌不许主动喊】客服 2026-12-13：'很多烂牌喊钱，主丢了的牌型，为啥还有，很多次了'。
  // 分级表里烂牌(3)/散牌(2)/其他(1) 且点数 <8 的一律不许主动喊——
  // 烂牌策略原文是「芒果与余额相差不大时可以跟进」，是**跟进**，不是喊钱。
  const shoutList = (Array.isArray(hand) ? hand : [])
    .filter((c) => Array.isArray(c) && Number(c[1]) > 0).slice(0, 2);
  if (shoutList.length === 2) {
    const shoutBest = Math.floor(strategy.pairFen(shoutList[0], shoutList[1], {}));
    const shoutGrade = strategy.handGrade(shoutList).grade;
    if (shoutBest < 8 && shoutGrade <= 3) return false;
  }
  // 散牌（2 级）不再算“可主动喊”：6+8、4+8 这类虽然带主/在名单里，
  // 但本质是烂牌，主动下注只会送钱（客服 2026-12-09：散牌要少买牌）。
  if (handClassValue && handClassValue.hasMain) return true;
  return SHOUT_COMBOS.indexOf(firstTwoPattern(hand)) >= 0;
}

function firstTwoPattern(hand) {
  const cards = (Array.isArray(hand) ? hand : [])
    .filter((card) => Array.isArray(card) && Number(card[1]) > 0)
    .slice(0, 2);
  if (cards.length < 2) return '';
  const nums = cards.map((card) => Number(card[1])).sort((a, b) => a - b);
  return String(nums[0]) + '+' + String(nums[1]);
}

// 双花 8 只有“不是真对子”时才算烂牌：红8+黑8 是人対，不能当烂牌丢。
// 多家人弃牌名单：J8/J9 是 9 点，能和别人抢芒果，不按“人多必弃”处理。
const MULTIWAY_FOLD_COMBOS = TRASH_COMBOS.filter((item) => item !== '8+11' && item !== '9+11');

function isMultiwayFoldCombo(hand, stats) {
  const pattern = firstTwoPattern(hand);
  if (!pattern) return false;
  if (pattern === '8+8' && stats && stats.is_pair) return false;
  return MULTIWAY_FOLD_COMBOS.indexOf(pattern) >= 0;
}

// 烂牌里最差的几张：芒果再接近也不要无脑跟（0/1 点、双 8 异色等）。
function potCommittedIn(input) {
  const myBet = myBetOf(input.ctx || {});
  const money = Math.max(0, num((input.ctx || {}).money, 0));
  const total = myBet + money;
  return total > 0 && myBet / total >= 0.8;
}

function isTrashHardFold(ctx, hand) {
  const tier = Number(hand && hand.tier) || 0;
  const cards = (Array.isArray(ctx.hand) ? ctx.hand : []).filter((c) => Array.isArray(c) && Number(c[1]) > 0);
  const nums = cards.slice(0, 2).map((c) => Number(c[1]));
  // 同数字不同颜色（双花 4/6/7/8/10）：不是对子，牌力也差，硬弃。
  if (nums.length === 2 && nums[0] === nums[1]) return true;
  return tier <= 1;
}

function isTrashCombo(hand, stats) {
  const pattern = firstTwoPattern(hand);
  if (!pattern) return false;
  if (pattern === '8+8' && stats && stats.is_pair) return false;
  return TRASH_COMBOS.indexOf(pattern) >= 0;
}

// 手里所有两两组合里最大的点数（不管拆法是否均衡），用于“压不压得过外面”的比较。
function bestHeadFen(cards, opts) {
  const list = (Array.isArray(cards) ? cards : [])
    .filter((c) => Array.isArray(c) && Number(c[1]) > 0).slice(0, 4);
  let best = 0;
  for (let i = 0; i < list.length; i += 1) {
    for (let j = i + 1; j < list.length; j += 1) {
      const fen = strategy.pairFen(list[i], list[j], opts || {});
      if (fen > best) best = fen;
    }
  }
  return best;
}

// 判断对手是不是在“打鸡”（诈唬）：外面买出来的牌很小，却一直在下重注。
// 返回 { suspect, maxVis }，maxVis 是对手可见牌的最大成牌点数。
function bluffSuspect(ctx, call, unit) {
  const table = Array.isArray(ctx.table) ? ctx.table : [];
  const fens = [];
  for (const item of table) {
    const cards = (item && Array.isArray(item.cards) ? item.cards : [])
      .filter((c) => Array.isArray(c) && Number(c[1]) > 0).slice(-2);
    if (cards.length < 2) continue;
    fens.push(strategy.pairFen(cards[0], cards[1], ctx.opts || {}));
  }
  if (!fens.length) return { suspect: false, maxVis: 0 };
  const maxVis = Math.max.apply(null, fens);
  const bigBet = call >= 5 * Math.max(1, unit);
  return { suspect: bigBet && maxVis <= 7, maxVis };
}

// 单张牌的“观感大小”：Q/K 会让人觉得大，10 记 10（牌九里记 0，但看牌时是大的）。
function cardRankOf(card) {
  if (!Array.isArray(card)) return 0;
  const suit = Number(card[0]) || 0;
  const num = Number(card[1]) || 0;
  if (suit === 4) return 6;      // 花牌/听用按 6 点
  if (num >= 1 && num <= 13) return num;
  return 0;
}

// 外面看得见的牌里，最大的那张有多“吓人”（三张阶段用单张比）。
function maxVisibleRank(ctx) {
  let best = 0;
  const table = Array.isArray(ctx.table) ? ctx.table : [];
  for (const item of table) {
    const cards = (item && Array.isArray(item.cards) ? item.cards : []);
    for (const card of cards) {
      const r = cardRankOf(card);
      if (r > best) best = r;
    }
  }
  return best;
}

// 外面可见的牌里有没有「主牌」（2 / 8 / Q，以及红 4 —— 能凑和牌、板凳）。
// 外面可见牌里主牌（2/8/Q/红4）的个数：两个以上说明多家都在做大牌。
function countVisibleMainCards(ctx) {
  let n = 0;
  const table = Array.isArray(ctx.table) ? ctx.table : [];
  for (const item of table) {
    const cards = (item && Array.isArray(item.cards) ? item.cards : []);
    for (const card of cards) {
      if (!Array.isArray(card)) continue;
      const suit = Number(card[0]) || 0;
      const num = Number(card[1]) || 0;
      if (num === 2 || num === 8 || num === 12) n += 1;
      else if (num === 4 && (suit === 0 || suit === 2)) n += 1;
    }
  }
  return n;
}

// 外面可见的成型牌里，是否有跟我们这一门对子相当或更大的（对方还敢加注就是有更大的牌）。
function visibleHasPairAbove(ctx, myTier) {
  const table = Array.isArray(ctx.table) ? ctx.table : [];
  const need = Number(myTier) - 1.5; // 保留同档位（比如都是对子）也算威胁
  for (const item of table) {
    const cards = (item && Array.isArray(item.cards) ? item.cards : []);
    if (cards.length < 2) continue;
    const fen = strategy.pairFen(cards[cards.length - 2], cards[cards.length - 1], ctx.opts || {});
    if (fen >= need && fen >= 14) return true;
  }
  return false;
}

function visibleHasMainCard(ctx) {
  const table = Array.isArray(ctx.table) ? ctx.table : [];
  for (const item of table) {
    const cards = (item && Array.isArray(item.cards) ? item.cards : []);
    for (const card of cards) {
      if (!Array.isArray(card)) continue;
      const suit = Number(card[0]) || 0;
      const num = Number(card[1]) || 0;
      if (num === 2 || num === 8 || num === 12) return true;
      if (num === 4 && (suit === 0 || suit === 2)) return true; // 红 4：和牌 / 板凳
    }
  }
  return false;
}

// 别人买出来的牌里最大的单张点数（人类看牌就是看这个），10 记 0。
function maxVisibleSingleNum(ctx) {
  let best = 0;
  const table = Array.isArray(ctx.table) ? ctx.table : [];
  for (const item of table) {
    const cards = (item && Array.isArray(item.cards) ? item.cards : []);
    for (const card of cards) {
      if (!Array.isArray(card) || Number(card[1]) <= 0) continue;
      const fen = strategy.pairFen(card, card, ctx.opts || {});
      const num = fen > 0 ? Math.min(13, fen) : Number(card[1]) || 0;
      if (num > best) best = num;
    }
  }
  return best;
}

function maxVisibleOpponentFen(ctx) {
  let best = 0;
  const table = Array.isArray(ctx.table) ? ctx.table : [];
  for (const item of table) {
    const cards = (item && Array.isArray(item.cards) ? item.cards : [])
      .filter((card) => Array.isArray(card) && Number(card[1]) > 0)
      .slice(-2);
    if (cards.length < 2) continue;
    const fen = strategy.pairFen(cards[0], cards[1], ctx.opts || {});
    if (fen > best) best = fen;
  }
  return best;
}

function dynamicRaiseTargets(ctx, hand) {
  const unit = Math.max(1, unitOf(ctx));
  const myBet = myBetOf(ctx);
  const tableBet = tableMaxOf(ctx);
  const money = Math.max(0, num(ctx.money, 0));
  const allIn = myBet + money;
  const cap = num(ctx.beiShuMax, 0);
  // bei_shu_max 是“本次加注上限/增量”，不是全桌总额：例如桌上下到 40、上限 20，合法加注到 60。
  const capTarget = cap > 0 ? tableBet + cap : allIn;
  const maxTarget = Math.min(allIn, capTarget);
  const pot = Math.max(potTotalOf(ctx), tableBet, unit);
  const units = (Array.isArray(ctx.betUnits) ? ctx.betUnits : []).map(Number).filter((v) => v > 0);
  const minUnit = units.length ? Math.min.apply(null, units) : unit;
  const minTarget = tableBet > 0 ? tableBet + unit : Math.max(unit, minUnit);
  if (!(maxTarget > myBet) || maxTarget < minTarget) return [];
  const fractions = hand.tianGang ? [0.25, 0.33, 0.5, 0.75, 1.0]
    : (hand.strong ? [0.2, 0.33, 0.5, 0.75] : [0.5]);
  const raw = fractions.map((f) => tableBet + pot * f);
  raw.push(tableBet + Math.max(unit, (tableBet - myBet) * 1.5));
  raw.push(tableBet + Math.max(unit, (tableBet - myBet) * 2));
  raw.push(maxTarget);
  const out = [];
  raw.forEach((value) => {
    let target = Math.round(value / unit) * unit;
    if (target <= tableBet) target = tableBet + unit;
    if (target < minTarget) target = minTarget;
    if (target > maxTarget) target = maxTarget;
    if (target > myBet && target <= maxTarget && !out.some((x) => Math.abs(x - target) < 1e-9)) {
      out.push(Math.trunc(target));
    }
  });
  return out.sort((a, b) => a - b);
}

function pickRaiseTarget(targets, hand, aggression, allIn) {
  if (!targets.length) return null;
  let list = targets;
  // 深码反招默认不把"大"直接顶到全下；要全下走 qiao，短码才允许从"大"转全下。
  if (list.length > 1 && allIn > 0 && list[list.length - 1] >= allIn - 1e-9) {
    list = list.slice(0, -1);
  }
  // 【不把自己喊到见底】喊完后剩余 < 3 个底皮级别的筹码时，退一档——
  // 「大 3200、余 220」这种用加注名义把自己逼到全下太机械，
  // 真人要么直接敲，要么留点后手。
  // （客服 2026-12-12 第 69 局：陆野竹 800 → 1600 → 3200，余 220）
  // 阈值按比例：剩余不足总筹码的 12%（且不到 5 个底皮）时退一档。
  // 「大 3200、余 220」= 剩 6.4%，太机械。
  const floorKeep = Math.max(allIn * 0.12, 100);
  const filtered = list.filter((v) => Number(v) > 0 && (allIn - Number(v)) >= floorKeep);
  if (filtered.length) list = filtered;
  const base = hand.tianGang ? 0.6 : (hand.strong ? 0.45 : 0.35);
  const factor = clampNum(base + (aggression - 0.5) * 0.25 + (Math.random() - 0.5) * 0.35, 0, 0.999);
  return list[Math.min(list.length - 1, Math.floor(factor * list.length))];
}

// 芒果池跟注：不是固定金额无脑跟，而是按芒果池、底皮和手牌档位给一个上限。
// 8人/底皮20的口径来自客服：基础簸簸 1000，主牌上限 1.5×=1500，烂牌 320/600。
function mangoCallAction(ctx, hand, legal, call, money, unit, stats) {
  if (!config.mangoEnabled || call <= 0 || money <= 0) return null;
  const pool = Math.max(0, num(ctx.mangAmount, 0));
  if (pool <= 0) return null;
  const scale = Math.max(0.05, unit / 20);
  const base = config.mangoBase * scale;
  const mainLimit = base * config.mangoMainMultiplier;
  const state = Math.max(0, Math.min(2, num(ctx.mangState, 0)));
  const count = state === 1 ? Math.max(1, num(ctx.mangXiuCount, 1))
    : state === 2 ? Math.max(1, num(ctx.mangZouCount, 1))
      : Math.max(1, num(ctx.mangQuanCount, 1));
  const stateBase = state === 1 ? config.mangoXiuBase : state === 2 ? config.mangoCouBase : config.mangoBase;
  // 圈芒没有“烂牌 320”的口径；休/揍按基础 320/240 × x几。
  const trashLimit = (state === 1 || state === 2 ? stateBase * count : config.mangoTrashLimit) * scale;
  const trashStackMax = config.mangoTrashStackMax * scale;
  // 烂牌按客服明确的两张组合名单，不再把所有 ≤7 点的牌都算烂牌（4+6=0 点不在此列）。
  const trash = hand.gradeKnown
    ? (hand.trashGrade && !hand.strong)
    : (!!isTrashCombo(ctx.hand, stats) && !hand.hasMain && !hand.strong && hand.tier <= 7);

  const toCall = () => {
    if (legal.gen) return { chosen: 'gen', target: tableMaxOf(ctx) };
    if (legal.qiao) return { chosen: 'qiao', target: myBetOf(ctx) + Math.max(0, num(ctx.money, 0)) };
    return null;
  };
  // 1) 芒果池 >= 自己剩余可下注的钱：正常玩家会跟（客服原话）。
  //    但四张已成型、最小一门只有 0/1 点的死牌（如 8/0）不能因为芒果覆盖就全下。
  const cardCount = Number(stats && stats.card_count) || 0;
  let lowFen = Math.min(Number(stats && stats.fen_hi) || 0, Number(stats && stats.fen_lo) || 0);
  if (cardCount >= 4) {
    // 用实际会提交的拆法算最小一门：8/0 这种“大牌带 0 点”不能因为统计里的最佳小大而漏判。
    const chosenSplit = strategy.chooseSplit(ctx.hand, ctx.opts || {});
    const cards = (chosenSplit && chosenSplit.cards) || [];
    if (cards.length >= 4) {
      lowFen = Math.min(
        strategy.pairFen(cards[0], cards[1], ctx.opts || {}),
        strategy.pairFen(cards[2], cards[3], ctx.opts || {}),
      );
    }
  }
  const deadBottom = lowFen <= 1;
  const poolGrade = (typeof strategy.handGrade === 'function'
    ? Number(strategy.handGrade(ctx.hand).grade) || 0 : 0);
  // 烂牌/散牌（≤3 级）不因为“芒果池盖住余额”就全下：牌本身不值这个价。
  // 两张牌组合不出成型牌时，芒果覆盖余额也不全下。
  const formed2m = (function () {
    if (Number(stats && stats.card_count) > 2) return true;
    const l = (Array.isArray(ctx.hand) ? ctx.hand : []);
    let b = 0;
    let h2 = false;
    let hq = false;
    for (let i = 0; i < l.length; i += 1) {
      const n = Number(l[i] && l[i][1]);
      if (n === 2) h2 = true;
      if (n === 12) hq = true;
      for (let j = i + 1; j < l.length; j += 1) {
        b = Math.max(b, strategy.pairFen(l[i], l[j], ctx.opts || {}));
      }
    }
    return b >= 8 || (h2 && hq);
  })();
  if (pool >= money && !deadBottom && poolGrade >= 4 && formed2m) {
    const action = toCall();
    if (action) return Object.assign(action, { note: '芒果池覆盖余额，跟' });
  }
  // 2) 带主牌：按基础簸簸 1.5 倍以内跟，超过再看牌力/赔率。
  const tianMain = !!(stats && stats.has_q);
  // 两张牌不成型（如 天牌Q+5 只有 7 点）时，只有小注（≤5 个底皮）才跟；
  // 400 这种（20 个底皮）就不跟了。
  // （客服 2026-12-11：沈子川 天牌+5，被喊 400 不该跟/敲）
  const formed2Limit = (function () {
    if (Number(stats && stats.card_count) > 2) return true;
    const l = (Array.isArray(ctx.hand) ? ctx.hand : []);
    let b = 0;
    let h2 = false;
    let hq = false;
    for (let i = 0; i < l.length; i += 1) {
      const n = Number(l[i] && l[i][1]);
      if (n === 2) h2 = true;
      if (n === 12) hq = true;
      for (let j = i + 1; j < l.length; j += 1) {
        b = Math.max(b, strategy.pairFen(l[i], l[j], ctx.opts || {}));
      }
    }
    // 三张阶段门槛提到 9：8 点档凑第 4 张成对子纯属运气，不该拿它当跟注理由。
    // （客服 2026-12-12：沈子川 7♦8♦10♦ 三张 8.16，靠这条跟到 1960）
    const floorM = Number(ctx.handCount) >= 3 ? 9 : 8;
    return b >= floorM || (h2 && hq);
  })();
  const limitCap = formed2Limit ? mainLimit : Math.min(mainLimit, 5 * (unit || 20));
  if (hand.hasMain && (hand.tier >= 5 || tianMain) && call <= limitCap && pool >= call && !deadBottom) {
    const action = toCall();
    if (action) return Object.assign(action, { note: '主牌芒果上限内跟' });
  }
  // 3) 普通烂牌：余额不高时，最多跟 320（按底皮缩放）。
  if (trash && money <= trashStackMax && call <= trashLimit) {
    const action = toCall();
    if (action) return Object.assign(action, { note: '烂牌小芒果跟' });
  }
  return null;
}

// 客服反馈对应的运行时规则层：
//   - 天杠以上：面对下注不弃；小注高概率反招，大注也保留反招。
//   - 只有主牌：短码（余额 <= 1.5×底皮）且激进人设才允许小概率“见主就敲”；
//     深码只在小注时跟/小反，贵注不再无脑跟。
//   - 是否反招不按 intent 关闭：争输局也按真人打法，由配牌层决定最终输赢。
function refineDecision(input) {
  const {
    ctx, hand, legal, stats, chosen: baseAction, call, money, unit, pot, allIn, aggression, dynamicTargets,
  } = input;
  const aggressive = aggression >= 0.55;
  // 够不够格反加别人：九王档（≥12）或真对子（tier≥14）才反，
  // 天杠 11 / 地杠 10 只跟不反（客服 2026-12-12 第97局 不羁的风）。
  const canReraiseByStature = Number(hand.tier) >= 12;
  // 【两门是否真的都输】牌九是头比头、尾比尾：赢一门就有价值（能吃皮吃芒果）。
  // 对面只亮出一门大牌时，另一门是暗牌；我们只要还有一门 ≥8，那门大概率赢，
  // 就不该一刀切认亏。四张按实际拆法看两门；三张及以下没有两门可比，返回 true（保持原逻辑）。
  // （客服 2026-12-13：欲望失宠 7♥2♦9♠Q♥ 拆 13/9，13 输梅十对16，但 9 点能赢他暗门）
  const twoDoorHopeless = () => {
    const l = (Array.isArray(ctx.hand) ? ctx.hand : []).filter((c) => Array.isArray(c));
    if (l.length < 4) return true;
    const sp = strategy.chooseSplit(ctx.hand, ctx.opts || {}, ctx.table || []);
    const cs = (sp && sp.cards) || [];
    if (cs.length < 4) return true;
    const d1 = strategy.pairFen(cs[0], cs[1], ctx.opts || {});
    const d2 = strategy.pairFen(cs[2], cs[3], ctx.opts || {});
    return Math.floor(Math.min(d1, d2)) < 8;
  };
  // 【最前置·两张带主必买】客服反复强调「带主不要去休弃牌」。
  // 两张阶段只要有人下注、手里有主牌（2/8/Q），就必须买第三张：
  // 跟得起跟、跟不起敲，绝不弃；已投入八成以上的另算。
  // 放在函数最前面，确保不会被后面任何「贵注/弱牌/超烂/人多」规则抢先拦掉。
  // （客服 2026-12-13：月色黯然 Q♥+10♥ 2 点带主，面对 160 被「主牌贵注不跟」判弃）
  // 但只到「小注」为止：跟注超过 15 个底皮（大注）时，两张牌再带主也不该硬跟，
  // 那种局面留给后面的认亏规则。
  // （客服 2026-12-11：德高 8♦+4♦ 2点，被反 720 = 36 个底皮，该停手）
  if (Number(ctx.handCount) <= 2 && Number(call) > 0 && hand.hasMain
    && Number(call) <= 15 * unit && !potCommittedIn(input)) {
    if (legal.gen) return { chosen: 'gen', target: tableMaxOf(ctx), note: '两张带主必买，跟' };
    if (legal.qiao) return { chosen: 'qiao', target: allIn, note: '两张带主必买，敲' };
    if (legal.da && Array.isArray(dynamicTargets) && dynamicTargets.length) {
      return { chosen: 'da', target: dynamicTargets[0], note: '两张带主必买，加最小注' };
    }
  }
  const shoutHand = isShoutHand(ctx.hand, hand);
  const shortStack = money > 0 && money <= config.counterSmallUnits * unit;
  const smallBet = call > 0 && call <= config.callGateUnits * unit;
  // 中牌/弱牌的“贵注”仍按严格口径：超过 1.5 个底皮、超过一半余额、赔率 >30%。
  const expensive = call > 0 && (
    call > config.callGateUnits * unit
    || (money > 0 && call > config.callGateStackRatio * money)
    || (pot > 0 && call / (pot + call) > 0.3)
  );
  // 带主牌的“贵注”按实际购买力判断：余额占比 >50% 或赔率 >42% 才算贵；
  // 低牌力（≤4 点）仍用 1.5 个底皮卡住。不能再用“1.5×底皮=30”把所有主牌都判贵。
  const mainExpensive = call > 0 && (
    (money > 0 && call > config.callGateStackRatio * money)
    || (pot > 0 && call / (pot + call) > 0.5)
    || (Number(hand.tier) <= 7
      && (hand.gradeKnown ? hand.grade <= 4 : true)
      && (hand.mainCount || 0) <= 1
      && call > 5 * unit && (money <= 0 || call > 0.05 * money))
  );
  // 客服牌级 5（一般好牌：Q/2 + 8/9）按主牌的购买力口径，不吃 1.5 个底皮的死线。
  const mediumExpensive = call > 0 && (hand.grade >= 5
    ? mainExpensive
    : (call > config.callGateUnits * unit
      || (money > 0 && call > config.callGateStackRatio * money)
      || (pot > 0 && call / (pot + call) > 0.3)));
  const canRaise = !!(legal.da && dynamicTargets.length > 0);
  const visNow = maxVisibleOpponentFen(ctx);
  // 【对面成型牌远大于我们】对面明牌 ≥10（地杠/对子/九王）且比我们 tier 大一档以上，
  // 我们手里也是成型牌但明显打不过 → 直接放弃，不再走「中牌便宜跟」等路径。
  // （客服 2026-12-11：德高 虎头对 15 对 天对 20，差 5 档还在跟）
  if (call > 0) {
    const visBig = maxVisibleOpponentFen(ctx);
    // 对面已是九王档（≥12）而我们最好门压不过 → 认亏，不看我们是不是"强牌"。
    // 天杠 11 被 grade 判成"红对子/强牌"，会跳过后面所有认亏规则，
    // 结果跟到全下送钱。
    // （客服 2026-12-12 第97局：不羁的风 天杠11 对瑞幸 天九王13，
    //   反加 960、再敲 3660，-3660）
    // 门槛取 13（天九王及以上）：地九王 12 时只差一两档，博一手是合理的
    // （#194 天杠11 对地九王12 该敲、#203a 天关九9.95 对地九王12 该跟，都保留）。
    // 【单门压制豁免】牌九两门对两门：对面只亮一门大牌时，另一门是暗牌，
    // 我们只要还有一门 ≥8（如 9 点），那一门大概率赢 —— 1 胜 1 负照样吃皮吃芒果。
    // 只有对面**两门**都压过我们才真认亏。
    // （客服 2026-12-13：欲望失宠 7♥2♦9♠Q♥ 拆 13/9，13 输梅十对16，但 9 点能赢他暗门）
    if (visBig >= 13 && visBig > Number(hand.tier) && twoDoorHopeless() && !potCommittedIn(input)) {
      const pNine = legal.xiu ? { chosen: 'xiu', target: null }
        : (legal.diu ? { chosen: 'diu', target: null } : null);
      if (pNine) return Object.assign(pNine, { note: '对面九王档压过我们，认亏' });
    }
    if (visBig >= 10 && visBig - Number(hand.tier) >= 3 && twoDoorHopeless()) {
      const pBig = legal.xiu ? { chosen: 'xiu', target: null }
        : (legal.diu ? { chosen: 'diu', target: null } : null);
      if (pBig) return Object.assign(pBig, { note: '对面大牌远超我们（差' + (visBig - Number(hand.tier)) + '档），认亏' });
    }
  }
  // 【三张没成型不跟大注】三张阶段「任意两两组合」最大 <8 点，
  // 而对手追加注 ≥6 个底皮时，直接不跟——
  // 前 3 张就该看出这手不行，第 4 张凑成天杠/地九王纯属运气，不能拿它当跟注理由。
  // （客服 2026-12-11：陆青雪 6♠7♠8♥ 三张只有 5 点，被反 720（36 个底皮）还在跟；
  //  德高 J♠5♠2♥ 7 点、天哥 J♠4♣2♦ 6 点都在发招下注）
  // 【已投入六成以上 → 不许弃】三张及以上，钱已经压进去大半，
  // 跟得起就跟、跟不起就敲（服务端全下），不能白扔。
  // （客服 2026-12-12 第13局：清欢 Q3♥10♠ 三张 5.20，已投 400 只剩 120（77%），
  //   "就算定了也要买" —— 弃牌等于把已投的 400 白送）
  if (Number(ctx.handCount) >= 3 && (call > 0 || tableMaxOf(ctx) > 0)) {
    const myB0 = myBetOf(ctx);
    const tot0 = myB0 + Math.max(0, num(ctx.money, 0));
    if (tot0 > 0 && myB0 / tot0 >= 0.6) {
      if (legal.gen && money >= call) {
        return { chosen: 'gen', target: tableMaxOf(ctx), note: '已投六成以上，跟到底' };
      }
      if (legal.qiao) return { chosen: 'qiao', target: allIn, note: '已投六成以上，全下' };
      if (legal.gen) return { chosen: 'gen', target: tableMaxOf(ctx), note: '已投六成以上，跟到底' };
    }
  }
  // 【带主 + 芒果压过余额 → 必须抢】这是客服反复强调的硬口径：
  // 只要手里有主牌（2/8/Q），芒果金额比自己余额还大，就该全下把芒果吃下来，
  // 不能被"两张超烂/弱牌贵注"之类的规则拦成弃牌。
  // （客服 2026-12-12 第4局：沈子川 Q+10♦ 2 点，余额 540、芒果 560，被"两张超烂"判弃）
  if (Number(ctx.handCount) <= 2 && call > 0 && money > 0) {
    const mangNow = num(ctx.mangAmount, 0);
    if (mangNow > 0) {
      // 「相差不超过 1/3」按两者中较大的做分母，避免小额时判定过严。
      const gapRatio = Math.abs(money - mangNow) / Math.max(1, Math.max(money, mangNow));
      // 前面已经有人跟注（发招 + 至少一人跟）= 至少两个动作落在这个池子上
      const calledAlready = Number(ctx.roundActs || 0) >= 2;
      // ① 余额与芒果差 ≤1/3，且已经有人跟注 → 跟抢芒果（带不带主都抢）
      // 但「烂牌两张」（6♦+10♥=6 点这种散牌、grade<=3）不抢：抢芒果要能赢牌，
      // 烂牌拿 980 去抢只是把钱送掉（客服 2026-12-17 第41局：陆野竹红6+红10 不该去 980）。
      const lowTrash2 = (function () {
        const l = (Array.isArray(ctx.hand) ? ctx.hand : []).filter((c) => Array.isArray(c));
        if (l.length !== 2) return false;
        const f = Math.floor(strategy.pairFen(l[0], l[1], ctx.opts || {}));
        const g = strategy.handGrade(l).grade;
        return f <= 7 && g <= 3;
      })();
      if (calledAlready && gapRatio <= 1 / 3 && !lowTrash2) {
        if (legal.qiao) return { chosen: 'qiao', target: allIn, note: '余额贴近芒果且已有人跟，全下抢' };
        if (legal.gen) return { chosen: 'gen', target: tableMaxOf(ctx), note: '余额贴近芒果且已有人跟，跟抢' };
      }
      // ② 带主 + 芒果大于余额（保留原口径）
      if (hand.hasMain && mangNow > money) {
        if (legal.qiao) return { chosen: 'qiao', target: allIn, note: '带主芒果大于余额，全下抢' };
        if (legal.gen) return { chosen: 'gen', target: tableMaxOf(ctx), note: '带主芒果大于余额，跟到底抢' };
      }
      // ③ 余额与芒果差 >1/3（对不上），且前面已经有人去过 → 歪牌，99% 弃
      // （客服 2026-12-13：歪牌跟注/发招率过高，这种局面几乎必输）
      // 但「两张已经是 9 点档成型牌」（板五九 9.68 / 和五九 / 特殊九点）不算歪牌——
      // 它本身就有压制力，不该被这条按"没主"弃掉。
      // （客服 2026-12-17 第20局：归鹤鸣 5♣+4♠ 板五九 9.68，余额 1380、芒果 480，
      //   面对 720 的敲，被「余额与芒果对不上，歪牌弃」判死，该继续跟注）
      const formed9Two = (function () {
        const l = (Array.isArray(ctx.hand) ? ctx.hand : []).filter((c) => Array.isArray(c));
        if (l.length < 2) return false;
        let b = 0;
        for (let i = 0; i < l.length; i += 1) {
          for (let j = i + 1; j < l.length; j += 1) {
            b = Math.max(b, strategy.pairFen(l[i], l[j], ctx.opts || {}));
          }
        }
        return Math.floor(b) >= 9;
      })();
      if (!hand.hasMain && !formed9Two && calledAlready && gapRatio > 1 / 3
        && legal.diu && Math.random() < 0.99) {
        return { chosen: 'diu', target: null, note: '余额与芒果对不上，歪牌弃' };
      }
    }
  }
  // 【两张超烂不跟】两张组合 ≤4 点（8♦4♦=2 这种），对手追加注 ≥6 个底皮时直接丢。
  // 主牌（8 算主）救不回来，跟下去就是白送。
  // （客服 2026-12-11：德高 8♦4♦ 2 点，被反 720/1440 还在跟）
  // 带主牌不适用这条：主牌还有裂变空间（2/8/Q 配第 3 张能成杠/九王），
  // 弃了就白扔；带主交给后面的「带主不弃」闸处理（跟或敲）。
  // （客服 2026-12-13 第6局：洛子霜 6♦+8♠ 4 点带主，被这条判弃）
  if (call >= 6 * unit && Number(ctx.handCount) <= 2 && !hand.strong && !hand.hasMain) {
    const l2u = (Array.isArray(ctx.hand) ? ctx.hand : []);
    let b2u = 0;
    for (let i = 0; i < l2u.length; i += 1) {
      for (let j = i + 1; j < l2u.length; j += 1) {
        b2u = Math.max(b2u, strategy.pairFen(l2u[i], l2u[j], ctx.opts || {}));
      }
    }
    const isDoubleBlade2 = l2u.some((c) => Number(c[1]) === 2) && l2u.some((c) => Number(c[1]) === 12);
    if (Math.floor(b2u) <= 4 && !isDoubleBlade2) {
      if (legal.diu) return { chosen: 'diu', target: null, note: '两张超烂（≤4点），不跟大注' };
      if (legal.xiu) return { chosen: 'xiu', target: null, note: '两张超烂（≤4点），不跟大注' };
    }
  }
  // call>=0 都要拦：不止「跟大注」，三张只有 8 点时「主动加注」同样不该有
  // （客服 2026-12-12 第22局：洛子霜 2♦6♥4♣ 三张 8.18，先手/已跟满都还主动喊 780，
  //   豆豆是天九王，喊多少输多少，该休给他喊）
  if (call >= 0 && Number(ctx.handCount) === 3 && !hand.strong) {
    const l3f = (Array.isArray(ctx.hand) ? ctx.hand : []);
    let b3f = 0;
    let h2f = false;
    let hqf = false;
    for (let i = 0; i < l3f.length; i += 1) {
      const v = Number(l3f[i] && l3f[i][1]);
      if (v === 2) h2f = true;
      if (v === 12) hqf = true;
      for (let j = i + 1; j < l3f.length; j += 1) {
        b3f = Math.max(b3f, strategy.pairFen(l3f[i], l3f[j], ctx.opts || {}));
      }
    }
    // 注意：三张阶段双刀（2+Q）只有 4 点，同样算没成型——
    // 前 3 张就该看出牌不行，不能指望第 4 张裂变成杠。
    if (Math.floor(b3f) < 8) {
      if (legal.xiu) return { chosen: 'xiu', target: null, note: '三张没成型，不跟大注' };
      if (legal.diu) return { chosen: 'diu', target: null, note: '三张没成型，不跟大注' };
    }
  }
  // 【硬规则】对面已经亮出成型牌（≥14 对子/杠/九王），而我们自己没有任何成型组合（<14）
  //          → 直接放弃，不跟不敲。这条排在所有「主牌/已投/便宜」规则之前。
  // （客服 2026-12-11：德高望重 2♥5♣7♣J♠ 最佳 9/6，对面天哥 天对20，
  //  靠「主牌便宜跟」跟了 2240 —— 主牌救不回来）
  const oppFormedHard = (function () {
    const tb = Array.isArray(ctx.table) ? ctx.table : [];
    for (const item of tb) {
      const cs = item && item.cards;
      if (!Array.isArray(cs) || cs.length < 2) continue;
      const f = strategy.pairFen(cs[cs.length - 2], cs[cs.length - 1], ctx.opts || {});
      if (f >= 10) return true; // ≥10 = 地杠/天杠/九王/对子，都算成型
    }
    return false;
  })();
  // 注意：这条不看 potCommittedIn / 余额，因为「对面成型牌而我们没有」是必输结构，
  // 哪怕已经投了很多也不该再送（余额 0 时 potCommittedIn 会算异常，不能依赖它）。
  // （客服 2026-12-11 第 1 局：归鹤鸣 4♦6♦8♥10♦ 拆 8/0，对面天杠11+地九王12，
  //  被反 2880 还在跟 —— 8 点对 12 全下就是白送）
  if (oppFormedHard && call > 0) {
    const myBestHard = (function () {
      const l = (Array.isArray(ctx.hand) ? ctx.hand : []);
      let b = 0;
      for (let i = 0; i < l.length; i += 1) {
        for (let j = i + 1; j < l.length; j += 1) {
          b = Math.max(b, strategy.pairFen(l[i], l[j], ctx.opts || {}));
        }
      }
      return b;
    })();
    // 门槛必须 <8，不是 <10：天关九 9.95 / 地关九 9.93 是成型牌（9 点档最前），
    // 用 <10 会把它们误判成「没成型」。
    // （客服 2026-12-12 00:33：豆豆 7♠Q♠4♠ 天关九 9.95，对面亮天杠 11 就被这条判死）
    if (myBestHard < 8) { // 我们连 8 点成型门都没到 = 完全没成型
      // passive() 还没定义，这里直接按 legal 判断
      if (legal.xiu) return { chosen: 'xiu', target: null, note: '对面成型牌，我们没有，认亏' };
      if (legal.diu) return { chosen: 'diu', target: null, note: '对面成型牌，我们没有，认亏' };
    }
  }
  // 两张牌阶段：这两张能不能组成成型牌（≥8）。不成型就不许为芒果全下。
  // （客服 2026-12-11：沈子川 天牌Q+5 只有 7 点，被喊 400 却敲了 4160）
  // 【三张 8 点档不跟大注·总闸】三张阶段最佳只有 8 点（8.0~8.9，未到 9 点档）时，
  // 对手追加注 ≥6 个底皮就不再跟——
  // 前 3 张牌不大还一路压别人，第 4 张凑成对子「吃了人家的对子」太假。
  // （客服 2026-12-12：沈子川 7♦8♦10♦ 三张 8.16，跟到 1960，第 4 张 8♥ 成人对 18）
  // 例外：双刀（2+Q）容易裂变；对面明牌很小（<7）时我们 8 点也算大。
  // call>=0 都要拦：不止「跟大注」，三张只有 8 点时「主动加注」同样不该有
  // （客服 2026-12-12 第22局：洛子霜 2♦6♥4♣ 三张 8.18，先手/已跟满都还主动喊 780，
  //   豆豆是天九王，喊多少输多少，该休给他喊）
  if (call >= 0 && Number(ctx.handCount) === 3 && !hand.strong) {
    const l8 = (Array.isArray(ctx.hand) ? ctx.hand : []);
    let b8 = 0;
    let h28 = false;
    let hq8 = false;
    for (let i = 0; i < l8.length; i += 1) {
      const v = Number(l8[i] && l8[i][1]);
      if (v === 2) h28 = true;
      if (v === 12) hq8 = true;
      for (let j = i + 1; j < l8.length; j += 1) {
        b8 = Math.max(b8, strategy.pairFen(l8[i], l8[j], ctx.opts || {}));
      }
    }
    const oppVis8 = maxVisibleOpponentFen(ctx);
    // 对面"亮的小"要看是不是配牌：他买出 8/Q/2/10/9 时，真实门可能到 9~11，
    // 这时不能再按可见那两点豁免我们发招。
    // （客服 2026-12-12 第32局：不羁的风 可见 8♠+7♣=5 点，但 8 能配地杠 10，
    //   洛子霜三张 8.16 还主动喊钱）
    const oppHint8 = typeof strategy.opponentBigHint === 'function'
      ? strategy.opponentBigHint(ctx.table) : 0;
    const oppSmall8 = oppVis8 > 0 && oppVis8 < 7 && oppHint8 < 9;
    if (Math.floor(b8) < 9 && !(h28 && hq8) && !oppSmall8) {
      const tableNow = tableMaxOf(ctx);
      // ① 已经投入六成以上：跟不起也去（敲），能跟就跟——不能白扔已投入的钱。
      // （客服 2026-12-12：洛子霜 4♠2♦王 8.18，已投 280 只剩 100，还握着地牌 2，
      //   该全下跟到底，不该弃）
      const myB8 = myBetOf(ctx);
      const tot8 = myB8 + Math.max(0, num(ctx.money, 0));
      const commit8 = tot8 > 0 ? myB8 / tot8 : 0;
      if (commit8 >= 0.6) {
        if (legal.gen && money >= call) {
          return { chosen: 'gen', target: tableNow, note: '三张8点但已投六成以上，跟到底' };
        }
        if (legal.qiao) return { chosen: 'qiao', target: allIn, note: '三张8点但已投六成以上，全下' };
        if (legal.gen) return { chosen: 'gen', target: tableNow, note: '三张8点但已投六成以上，跟到底' };
      }
      // ② 小额跟注（≤25 个底皮，如 200/400）还是可以跟一手——8 点尾门本身能卡小门，
      // 真要弃的是被人加到很贵的时候。
      // （客服 2026-12-13 第15局：月色黯然 2♥5♠3♥ 尾门 8 点，去了 200、对方翻倍到 400，该跟）
      if (call > 0 && call <= 25 * unit && legal.gen && money >= call) {
        return { chosen: 'gen', target: tableNow, note: '三张8点小注跟一手' };
      }
      // ③ 已经跟满（call===0 且桌上有注）时给「跟住」就够，不必休；
      // 其余情况（跟不起 / 先手）一律休，不要主动加注。
      if (call <= 0 && tableNow > 0 && legal.gen) {
        return { chosen: 'gen', target: tableNow, note: '三张只有8点，跟住不喊（不该压人）' };
      }
      const p8 = legal.xiu ? { chosen: 'xiu', target: null }
        : (legal.diu ? { chosen: 'diu', target: null } : null);
      if (p8) return Object.assign(p8, { note: '三张只有8点，不跟大注（不该压人）' });
    }
  }
  const twoCardFormed = (function () {
    if (Number(ctx.handCount) > 2) return true;
    const l = (Array.isArray(ctx.hand) ? ctx.hand : []);
    let b = 0;
    for (let i = 0; i < l.length; i += 1) {
      for (let j = i + 1; j < l.length; j += 1) {
        b = Math.max(b, strategy.pairFen(l[i], l[j], ctx.opts || {}));
      }
    }
    return b >= 8;
  })();
  const tableBet = tableMaxOf(ctx);
  const myBet = myBetOf(ctx);
  const totalStack = myBet + money;
  const potCommitted = totalStack > 0 && myBet / totalStack >= 0.8;
  const playersStart = Math.max(2, num(ctx.playersStart, 2));
  const playersLeft = Math.max(1, num(ctx.playersLeft, playersStart));
  const headsUp = playersLeft <= 2;
  const multiway = playersLeft >= 4;
  const noHand = !hand.hasMain && !hand.strong && !hand.mainOnly && hand.tier <= 7;
  const callOrShove = () => {
    if (legal.gen) return { chosen: 'gen', target: tableBet };
    if (legal.qiao) return { chosen: 'qiao', target: allIn };
    return null;
  };
  const raise = () => ({
    chosen: 'da',
    target: pickRaiseTarget(dynamicTargets, hand, aggression, allIn),
  });
  const callAction = () => (legal.gen ? { chosen: 'gen', target: tableBet } : null);
  const passive = () => (legal.xiu ? { chosen: 'xiu', target: null } : (legal.diu ? { chosen: 'diu', target: null } : null));
  const shove = () => (legal.qiao ? { chosen: 'qiao', target: allIn } : null);

  // 手牌没读到（0~1 张）时不要直接弃：先休/跟，等下一手补齐，避免拿着地对也白丢。
  if ((Array.isArray(ctx.hand) ? ctx.hand.filter((c) => Array.isArray(c) && Number(c[1]) > 0).length : 0) < 2) {
    if (legal.xiu) return { chosen: 'xiu', target: null, note: '手牌缺失先休' };
    if (legal.gen) return { chosen: 'gen', target: tableMaxOf(ctx), note: '手牌缺失先跟' };
  }
  // 双刀（手里同时有 2 和 Q）：容易裂变成天杠/地杠，别被“弱牌/连加”规则轻易弃掉
  const hasTwo0 = (ctx.hand || []).some((c) => Array.isArray(c) && Number(c[1]) === 2);
  const hasQueen0 = (ctx.hand || []).some((c) => Array.isArray(c) && Number(c[1]) === 12);
  const doubleKnife = hasTwo0 && hasQueen0;
  // 双刀保护只到“买第三张”这一步：两张牌时 2+Q 值得花钱看牌；
  // 三张、四张之后如果组合已经定型很差，就按普通规则弃，不能一律保
  // （客服 2026-12-09：清欢 2+Q 买了第一张牌就该丢）。
  if (doubleKnife && Number(ctx.handCount) <= 2 && call > 0 && money > 0
    && call <= 0.5 * money && legal.gen && !potCommittedIn(input)) {
    return { chosen: 'gen', target: tableBet, note: '双刀跟（2+Q）' };
  }
  // 双刀只有两张、又没有「跟」可用时（跟不起）：直接敲，别休
  // （客服 2026-12-09：双刀 2 张牌只有敲也敲，不要休）。
  if (doubleKnife && Number(ctx.handCount) <= 2 && !legal.gen && legal.qiao
    && money > 0 && !potCommittedIn(input)) {
    return { chosen: 'qiao', target: allIn, note: '双刀只有敲，敲' };
  }
  // 双刀三张：先看买到的第三张能不能凑出 8 点以上，再看钱
  // （客服 2026-12-09：三张只有敲时不是无脑敲，要评估第三张、自己和对手的牌和钱）。
  if (doubleKnife && Number(ctx.handCount) === 3 && !legal.gen && legal.qiao && money > 0
    && !potCommittedIn(input)) {
    const best3 = bestHeadFen(ctx.hand, ctx.opts || {});
    const vis3 = maxVisibleOpponentFen(ctx);
    const afford = vis3 === 0 || vis3 < best3;
    if (best3 >= 8 && afford) {
      return { chosen: 'qiao', target: allIn, note: '双刀三张够 8 点，敲' };
    }
  }
  // 两张牌阶段只要“便宜的注”就该买一张看看：跟注 ≤2 个底皮时不要弃
  // （客服 2026-12-10：陆野竹 9♠J♣ 在 20 的注上直接丢，应该买一张）。
  // 散牌（2 级）不享受「注小就买一张」：客服 2026-12-10 —— 散牌直接休、再丢。
  if (Number(ctx.handCount) <= 2 && Number(hand.grade) >= 3 && call > 0 && call <= 2 * unit
    && money >= call && !potCommittedIn(input)) {
    if (legal.gen) return { chosen: 'gen', target: tableBet, note: '两张牌注小，买一张看看' };
    if (legal.da) {
      const small = dynamicTargets.filter((v) => v > 0 && v <= 4 * unit).sort((a, b) => a - b)[0];
      if (small) return { chosen: 'da', target: small, note: '两张牌注小，加最小注看看' };
    }
  }
  // 两张牌、自己这一轮已经下过注、只是被反（追加跟注 ≤ 自己已投的 2 倍）：
  // 带主就跟，别因为“两张小牌不跟”把刚下的注扔掉
  // （客服 2026-12-10：沈子川 2♥10♥ 去了 240，被反到 480，应该去）。
  // 但两张组合只有 2~3 点（8♦4♦ 这种）时，主牌救不回来，别拿它当理由跟。
  // （客服 2026-12-11：德高 8♦4♦ = 2 点，被反 720 还在跟）
  const twoPt = (function () {
    const l = (Array.isArray(ctx.hand) ? ctx.hand : []);
    if (l.length < 2) return 0;
    return Math.floor(strategy.pairFen(l[0], l[1], ctx.opts || {}));
  })();
  if (Number(ctx.handCount) <= 2 && hand.hasMain && call > 0 && myBet >= 3 * unit
    && call <= 2 * myBet && money >= call && legal.gen && !potCommittedIn(input)
    && twoPt >= 5) {
    return { chosen: 'gen', target: tableBet, note: '被反但便宜，带主跟看第三张' };
  }
  // 已经投了不少、这轮跟不起（跟注 > 余额）：能敲就敲，别直接把已投的钱扔掉
  // （客服 2026-12-10：不羁的风 地牌那一手已经喊到 280、剩 400 多，该去）。
  // 对子及以上 + 我是这一圈最后一个说话的：不管当前有没有注，都要大金额发招/敲，
  // 别人一直“受招/休”就是弱势，拿对子吃皮（客服 2026-12-10：德高望重 和对 17，
  // 对面全程休，他也跟着休，白拿）。
  // 门槛用 tier>=12（九王）而不是 grade>=6：天杠 11 被 grade 判成「红对子」，
  // 会在这里被当成对子去「吃皮」反加别人。
  // （客服 2026-12-12 第97局：不羁的风 天杠11 反到 960，最后 -3660）
  if (canRaise && Number(hand.tier) >= 12) {
    const lastActPair = Number(ctx.roundActs || 0) >= Math.max(1, Number(ctx.playersLeft || 1) - 1);
    if (lastActPair) {
      const visPair = maxVisibleOpponentFen(ctx);
      if (visPair < 10) {
        // 有合法加注档就取最大档；没有合法档（被加注上限挡住）就敲，别退化成休。
        // 但「取最大档」会喊完只剩几个底皮（等于变相全下）——太机械。
        // 真人是：要么直接敲，要么喊一个留 15% 以上筹码的数。
        // （客服 2026-12-12 第 69 局：陆野竹 800→1600→3200，余 220）
        const allInPair = myBetOf(ctx) + Math.max(0, num(ctx.money, 0));
        const keepPair = Math.max(allInPair * 0.15, 100);
        let bigTarget = dynamicTargets.length ? dynamicTargets[dynamicTargets.length - 1] : null;
        if (bigTarget && (allInPair - Number(bigTarget)) < keepPair) {
          const safer = dynamicTargets
            .filter((v) => Number(v) > 0 && (allInPair - Number(v)) >= keepPair)
            .sort((a, b) => b - a)[0];
          if (safer) {
            bigTarget = safer;
          } else if (legal.qiao) {
            // 没有更小的档可选 = 只能全下，那就用「敲」的名义，别用「大」。
            // （客服 2026-12-12：陆野竹 大 3200 余 220，过于机械）
            return { chosen: 'qiao', target: allIn, note: '对子全下，直接敲' };
          }
        }
        if (bigTarget) {
          return { chosen: 'da', target: bigTarget, note: '对子是最后说话，大金额发招吃皮' };
        }
        if (legal.qiao) {
          return { chosen: 'qiao', target: allIn, note: '对子是最后说话，直接敲吃皮' };
        }
        if (legal.gen && call > 0) {
          return { chosen: 'gen', target: tableBet, note: '对子是最后说话，跟' };
        }
      }
    }
  }
  // 一般牌型（grade 4~5）接近必发招：没人下注且能加注就先发一手
  // （客服 2026-12-10：一般牌型要提高主动发招概率，接近必发）。
  // 「一般牌型必发」也要看实际组合：两张牌组合不出成型牌（最好一门 <8）时不发。
  // （客服 2026-12-11：2♦J♠ 只有 3 点，靠 grade=4 就必发了）
  // 三张阶段同理：最好一门 <8（没成型）时不主动发招——
  // 前 3 张发出来就能看出这手不行，第 4 张凑成天杠/地九王纯属运气。
  // （客服 2026-12-11：德高 J♠5♠2♥ 三张只有 7 点、天哥 J♠4♣2♦ 只有 6 点，
  //  靠 grade=4「一般牌型必发」在发招下注，第四张凑成地九王全靠运气）
  let twoFlatGeneral = false;
  if (Number(ctx.handCount) >= 1) {
    const l2v = (Array.isArray(ctx.hand) ? ctx.hand : []);
    let b2v = 0;
    for (let a = 0; a < l2v.length; a += 1) {
      for (let b = a + 1; b < l2v.length; b += 1) {
        b2v = Math.max(b2v, strategy.pairFen(l2v[a], l2v[b], ctx.opts || {}));
      }
    }
    // 两张阶段：双刀（2+Q）豁免（第 3 张容易裂变成杠）
    // 三张阶段：不豁免——2♦Q♦J♠ 只有 4 点，第 4 张也救不回来。
    // （客服 2026-12-11：天哥 2♦Q♦J♠ 三张 4 点，靠双刀豁免在发招）
    const dblExempt = Number(ctx.handCount) <= 2
      && l2v.some((c) => Number(c[1]) === 2) && l2v.some((c) => Number(c[1]) === 12);
    // 四张：用拆牌后的最大门判断（不是任意两两）
    if (Number(ctx.handCount) >= 4) {
      const spG = strategy.chooseSplit(ctx.hand, ctx.opts || {}, ctx.table || []);
      const csG = (spG && spG.cards) || [];
      if (csG.length >= 4) {
        const g1 = strategy.pairFen(csG[0], csG[1], ctx.opts || {});
        const g2 = strategy.pairFen(csG[2], csG[3], ctx.opts || {});
        twoFlatGeneral = Math.max(g1, g2) < 8;
      } else {
        twoFlatGeneral = b2v < 8;
      }
    } else {
      twoFlatGeneral = b2v < 8 && !dblExempt;
    }
  }
  if (call <= 0 && canRaise && Number(hand.grade) >= 4 && Number(hand.grade) <= 5
    && !hand.strong && !twoFlatGeneral && Math.random() < 0.85) {
    return { chosen: 'da', target: dynamicTargets[0], note: '一般牌型必发' };
  }
  const sixDead = (Number(ctx.handCount) === 3 && bestHeadFen(ctx.hand, ctx.opts || {}) <= 7)
    || (Number(ctx.handCount) >= 4 && bestHeadFen(ctx.hand, ctx.opts || {}) <= 7);
  // 反招上限按「自身余额 + 已跟金额」的 6 倍算，决策才前后连贯
  // （客服 2026-12-10：前面投了 1000、又跟了 800/600/700，不能突然直接丢）。
  // 上限只按「余额+已跟」的 6 倍判断（客服口径），不再额外卡半个身家，
  // 否则「投 1000、跟 700、反 3000」这种就没法连贯。钱不够时走敲。
  // 真正的散牌（grade ≤2 且无主）不享受六倍连贯：散牌基本不跟（客服口径）。
  const pureScatter = Number(hand.grade) <= 2 && !hand.hasMain;
  // 两张牌组合 ≤4 点（8♦4♦=2 这种）也不享受六倍连贯——
  // 主牌救不回来，被反就是该丢。
  // （客服 2026-12-11：德高 8♦4♦ 2 点，被反 720/1440 还在跟）
  const flat2six = (function () {
    if (Number(ctx.handCount) > 2) return false;
    const l = (Array.isArray(ctx.hand) ? ctx.hand : []);
    let b = 0;
    for (let i = 0; i < l.length; i += 1) {
      for (let j = i + 1; j < l.length; j += 1) {
        b = Math.max(b, strategy.pairFen(l[i], l[j], ctx.opts || {}));
      }
    }
    return Math.floor(b) <= 4;
  })();
  // 同理：四张牌两门都很小（最大门 <8，完全没成型）也不享受六倍连贯——
  // 否则会「第一轮休 → 第二轮开始一路跟」，输得更多。
  // （客服 2026-12-11 第 5 局：陆野竹 7♠7♦8♣9♣ 最好 7/4，一路跟到 -560）
  const weak4six = (function () {
    if (Number(ctx.handCount) < 4) return false;
    const sp = strategy.chooseSplit(ctx.hand, ctx.opts || {}, ctx.table || []);
    const cs = (sp && sp.cards) || [];
    if (cs.length < 4) return false;
    const d1 = strategy.pairFen(cs[0], cs[1], ctx.opts || {});
    const d2 = strategy.pairFen(cs[2], cs[3], ctx.opts || {});
    return Math.max(d1, d2) < 8;
  })();
  // 【尾门必输】四张拆出来「最小门 ≤2」且「最大门 <10」→ 有一门必输，
  // 对方追加注 ≥6 个底皮时不再跟。
  // （客服 2026-12-11：深沉 8♣4♣4♥5♣ 拆 9/2，第三轮还大 640，一路输）
  // 门槛 16 个底皮（底皮20 → 320 起）：160 那种首轮跟注可以接受，
  // 到 640、1280 这种就不该追了——客服原话「输 320 就该走」。
  if (call > 0 && Number(ctx.handCount) >= 4 && !hand.strong && !potCommittedIn(input)
    && call >= 12 * unit) {
    const spN = strategy.chooseSplit(ctx.hand, ctx.opts || {}, ctx.table || []);
    const csN = (spN && spN.cards) || [];
    if (csN.length >= 4) {
      const n1 = strategy.pairFen(csN[0], csN[1], ctx.opts || {});
      const n2 = strategy.pairFen(csN[2], csN[3], ctx.opts || {});
      // 用「点数」比较（2.11 属于 2 点档），不是原始小数。
      // 尾门 ≤3 算必输，但要分档：
      //   大门 <10（板五九/丁长九 这种 9 点档）→ 尾门 ≤3 就放弃
      //     （客服 2026-12-11：陆野竹 6♠7♣4♠5♠ 拆 板五九9/3，跟到 640 该走）
      //   大门 ≥10（天杠11 / 地杠10 / 天九王13 / 对子）→ 只拦尾门 ≤2
      //     （这类大门本身够硬，尾门略微薄一点还是值得博）
      const hiPt = Math.floor(Math.max(n1, n2));
      const loPt = Math.floor(Math.min(n1, n2));
      const tailLimit = hiPt >= 10 ? 2 : 3;
      if (loPt <= tailLimit && hiPt < 13) {
        const pN = passive();
        if (pN) return Object.assign(pN, { note: '一门必输（尾≤2），不跟大注' });
      }
    }
  }
  // 三张阶段「最佳 <9」（8 点档）也不享受六倍连贯——
  // 前 3 张只有 8 点，第 4 张凑成对子纯属运气，不该一路跟到全下。
  // （客服 2026-12-12：沈子川 7♦8♦10♦ 三张 8.16，被反 1960 还在跟）
  const weak3six = (function () {
    if (Number(ctx.handCount) !== 3) return false;
    const l = (Array.isArray(ctx.hand) ? ctx.hand : []);
    let b = 0;
    let h2 = false;
    let hq = false;
    for (let i = 0; i < l.length; i += 1) {
      const v = Number(l[i] && l[i][1]);
      if (v === 2) h2 = true;
      if (v === 12) hq = true;
      for (let j = i + 1; j < l.length; j += 1) {
        b = Math.max(b, strategy.pairFen(l[i], l[j], ctx.opts || {}));
      }
    }
    return Math.floor(b) < 9 && !(h2 && hq);
  })();
  // 【有死门不享受六倍连贯】四张拆出来的小门 ≤2（必输一门）且大门 <13 时，
  // 不管"跟注只占身家多少"都不该一路买——组合不出大牌还跟着喊钱就是送。
  // （客服 2026-12-12 第45局：不羁的风 8♣5♠4♣3♥ 拆 9/1，第三轮还在跟 1280）
  const dead4six = (function () {
    if (Number(ctx.handCount) < 4) return false;
    const spD = strategy.chooseSplit(ctx.hand, ctx.opts || {}, ctx.table || []);
    const csD = (spD && spD.cards) || [];
    if (csD.length < 4) return false;
    const aD = strategy.pairFen(csD[0], csD[1], ctx.opts || {});
    const bD = strategy.pairFen(csD[2], csD[3], ctx.opts || {});
    return Math.min(aD, bD) <= 2 && Math.max(aD, bD) < 13;
  })();
  // 【对面明牌压过我们最好组合，且我们两门都不厚】四张牌阶段直接认亏。
  // 客服 2026-12-17 第63局：沈子川 7♠9♣J♣8♣ 最好 9.09，对面买出 地关九 9.93，
  // 第三轮还要多跟 800（余额 1020，跟完剩 220）—— 不该去。
  // 只在「我们自己也没有成型大牌（最好 <10）」时启用：天杠 11 对地九王 12
  // 这种差 1 档的成型牌仍按原规则可以博（#212b）。
  const visBeatHard = maxVisibleOpponentFen(ctx);
  if (call > 0 && Number(ctx.handCount) >= 4 && visBeatHard >= 9 && !potCommittedIn(input)) {
    let myMaxBeat = 0;
    const lB = (Array.isArray(ctx.hand) ? ctx.hand : []);
    for (let a = 0; a < lB.length; a += 1) {
      for (let b = a + 1; b < lB.length; b += 1) {
        myMaxBeat = Math.max(myMaxBeat, strategy.pairFen(lB[a], lB[b], ctx.opts || {}));
      }
    }
    if (myMaxBeat > 0 && myMaxBeat < 10 && myMaxBeat < visBeatHard && twoDoorHopeless()) {
      const pBeat = passive();
      if (pBeat) return Object.assign(pBeat, { note: '对面明牌压过我们最好组合，认亏' });
    }
  }
  if (call > 0 && money > 0 && myBet > 0 && call <= 6 * (money + myBet) && !sixDead
    && !pureScatter && !weak4six && !flat2six && !weak3six && !dead4six && !potCommittedIn({ ctx })) {
    const visSix = maxVisibleOpponentFen(ctx);
    if ((visSix === 0 || visSix < 10) && money >= call && legal.gen) {
      return { chosen: 'gen', target: tableBet, note: '跟过一手，被反六倍内，继续买' };
    }
    if ((visSix === 0 || visSix < 10) && legal.qiao && money < call) {
      return { chosen: 'qiao', target: allIn, note: '跟过一手，被反六倍内，敲' };
    }
  }
  // ② 还没成型的一般牌型 + 对方反招很猛 + 自己只投了最初的发招钱：
  // 按倍率博一手（20% 跟 / 80% 弃），避免盲目追加
  // （客服 2026-12-10：双向倍率，同时考虑继续跟注后被下皮的风险）。
  if (call > 0 && money > 0 && myBet > 0 && call >= 3 * myBet
    && Number(hand.grade) >= 3 && Number(hand.grade) <= 5 && Number(hand.tier) < 9
    && !hand.hasMain
    && !potCommittedIn({ ctx })) {
    if (legal.gen && money >= call && Math.random() < 0.2) {
      return { chosen: 'gen', target: tableBet, note: '未成型，倍率博一手跟' };
    }
    const pFoldRate = passive();
    if (pFoldRate) return Object.assign(pFoldRate, { note: '未成型，倍率高，放弃追加' });
  }
  // 【四张两门都平庸（最大门 <8 且最小门 ≤4）】→ 抢芒果没意义，直接放弃。
  // 客服 2026-12-11：陆青雪 6♠7♣8♠9♣ 拆出来最好 7点/3点，两门都废，
  // 却跟着抢芒果 2760；而沈子川 7♠4♠3♥6♣ 有丁长九 9.66，反而该抢。
  if (call > 0 && Number(ctx.handCount) >= 4 && !hand.strong && !potCommittedIn(input)) {
    const spM = strategy.chooseSplit(ctx.hand, ctx.opts || {}, ctx.table || []);
    const csM = (spM && spM.cards) || [];
    if (csM.length >= 4) {
      const m1 = strategy.pairFen(csM[0], csM[1], ctx.opts || {});
      const m2 = strategy.pairFen(csM[2], csM[3], ctx.opts || {});
      const hiM = Math.max(m1, m2);
      // 「平庸」= 没有任何一门成型（最高门 <8）。只要有一门 8 点以上（含丁长九/
      // 板五九这种 9 点、地杠 10），就值得抢芒果——哪怕另一门很薄。
      // 客服 2026-12-11：沈子川 7♠4♠3♥6♣ 有丁长九 9.66 该抢；
      // 陆青雪 6♠7♣8♠9♣ 最好只有 7 点、另一门 3 点，两门都废才不该抢。
      // 带主牌（Q/2/8）时不算「两门都平庸」——主牌还有组大牌的余地，
      // 别因为当下拆出来小就一律判死。
      if (hiM < 8 && !hand.hasMain) {
        const pFlat = passive();
        if (pFlat) return Object.assign(pFlat, { note: '两门都平庸，抢芒果没意义' });
      }
    }
  }
  // 烂牌（歪招牌型，grade 3）：30% 机率低芒发招或跟；高芒果+高波波时留 10~20% 概率不去
  // （客服 2026-12-10）。
  if (Number(hand.grade) === 3 && !hand.strong) {
    const mangNow3 = num(ctx.mangAmount, 0);
    const highMango3 = mangNow3 >= 0.5 * money && money > 0;
    const highStack3 = Number(ctx.playersLeft || 0) >= 2 && money >= 3000;
    if (highMango3 && highStack3) {
      if (Math.random() < 0.15) {
        const p3 = passive();
        if (p3) return Object.assign(p3, { note: '烂牌高芒高波，偶尔不去' });
      }
    }
    // 两张牌阶段：如果这两张**组合不出成型牌**（最好一门 <8），就别主动发招。
    // 8♥8♠ 这种颜色不同的 8 只有 6 点，不是对子，发招就是送钱。
    // （客服 2026-12-11：欲望失宠 8♥8♠ 牌力 6.16 还在发招 40）
    let twoCardFlat = false;
    if (Number(ctx.handCount) <= 2) {
      const l2 = (Array.isArray(ctx.hand) ? ctx.hand : []);
      let b2 = 0;
      for (let a = 0; a < l2.length; a += 1) {
        for (let b = a + 1; b < l2.length; b += 1) {
          b2 = Math.max(b2, strategy.pairFen(l2[a], l2[b], ctx.opts || {}));
        }
      }
      twoCardFlat = b2 < 8;
    }
    if (call <= 0 && canRaise && Math.random() < 0.3 && !twoCardFlat) {
      return { chosen: 'da', target: dynamicTargets[0], note: '烂牌低芒发招' };
    }
  // 【头张买到 4 点这种，后面救不回来】——客服 2026-12-11：
  // 陆青雪 4♦J♠+7♥8♥，头张只到 4 点，四张最好也就 9/1、5/5、8/2，
  // 尾门全是 1~5 点，跟大注就是送钱。
  // 判据：四张拆出来「最小门 ≤2」且「最大门 <10」→ 一门必输，不跟大注。
  if (call > 0 && Number(ctx.handCount) >= 4 && !hand.strong && !potCommittedIn(input)) {
    const spN = strategy.chooseSplit(ctx.hand, ctx.opts || {}, ctx.table || []);
    const csN = (spN && spN.cards) || [];
    if (csN.length >= 4) {
      const n1 = strategy.pairFen(csN[0], csN[1], ctx.opts || {});
      const n2 = strategy.pairFen(csN[2], csN[3], ctx.opts || {});
      const hiN = Math.max(n1, n2);
      const loN = Math.min(n1, n2);
      // 门槛 6 个底皮：小注（≤5 个底皮）还是可以跟一手看看。
      if (loN <= 2 && hiN < 10 && call >= 6 * unit) {
        const pN = passive();
        if (pN) return Object.assign(pN, { note: '一门必输（尾≤2），不跟大注' });
      }
    }
  }
  // 【两门都不大】四张牌拆出来最大门 <9（8 点及以下）→ 没有压制力，
  // 别人在发招时不要一路跟（跟过去就是输钱）。
  // 客服 2026-12-11：月色黯然 10♥9♥8♠8♦ 拆 8.16/7.04，两头都不大，
  // 外面还买了 9点/10 6 的牌，跟过去必输。
  // 判据只看自己牌的两门，不依赖外面是否亮牌（亮不亮都是这手牌本身不行）。
  if (call > 0 && Number(ctx.handCount) >= 4 && !hand.strong && !potCommittedIn(input)) {
    const spW = strategy.chooseSplit(ctx.hand, ctx.opts || {}, ctx.table || []);
    const csW = (spW && spW.cards) || [];
    if (csW.length >= 4) {
      const w1 = strategy.pairFen(csW[0], csW[1], ctx.opts || {});
      const w2 = strategy.pairFen(csW[2], csW[3], ctx.opts || {});
      const hiW = Math.max(w1, w2);
      // 最大门 <9 且 对方追加注 ≥6 个底皮：不硬跟。
      // 小注（≤5 个底皮，底皮20 就是 ≤100）还是跟一手看看，别把正常小注也挡掉。
      // （客服第 74 局 月色黯然 10♥8♠6♥8♦ 最好 8.16/4.07，跟 800 是白输）
      // 四张阶段两门都 <8（完全没成型）时，连 20% 的机会都不给——
      // 这种牌第 5 张也救不回来（牌九只有 4 张）。
      // （客服 2026-12-11：德高 7♥7♣8♠8♥ 四张最好 6/4，被反 2000 还有 14% 在跟）
      const reallyFlat = hiW < 8;
      if (hiW < 9 && call >= 6 * unit && reallyFlat) {
        const pW0 = passive();
        if (pW0) return Object.assign(pW0, { note: '四张两门都<8，不跟大注' });
      }
      if (hiW < 9 && call >= 6 * unit) {
        // 但如果是「被别人翻倍」（call ≤ 1.2×已投），走 80/20 概率，
        // 给真人留一点「我买的牌被翻了一倍，跟一手看看」的余地。
        // （客服 2026-12-11：沈子川 5♣6♥10♠8♣ 最佳 8/1，对面人对 18，
        //  翻倍跟 640 —— 要 80% 丢 / 20% 买）
        const isDoubled = myBet > 0 && call <= 1.2 * myBet && legal.gen;
        if (isDoubled) {
          if (Math.random() < 0.8) {
            const pW = passive();
            if (pW) return Object.assign(pW, { note: '烂牌翻倍，大概率丢' });
          }
          if (money >= call) {
            return { chosen: 'gen', target: tableBet, note: '烂牌翻倍，偶尔跟一手' };
          }
        }
        const pWeak4 = passive();
        if (pWeak4) return Object.assign(pWeak4, { note: '两门都不大，不跟大注' });
      }
    }
  }
  // 【硬规则】对面外面 2 张已经比我们「任意两两组合」都大 → 直接放弃，不再跟/加。
  // 客服 2026-12-11：沈子川 10♠7♦10♥8♣ 对陆青雪 地九王 12，
  // 我们最好只有 8 点，明显打不过，还在跟 640。这种情况出现很多次。
  const visBest = maxVisibleOpponentFen(ctx);
  if (call > 0 && visBest >= 10 && !potCommittedIn(input)) {
    let myMax = 0;
    const hList = (Array.isArray(ctx.hand) ? ctx.hand : []).filter((c) => Array.isArray(c));
    for (let a = 0; a < hList.length; a += 1) {
      for (let b = a + 1; b < hList.length; b += 1) {
        myMax = Math.max(myMax, strategy.pairFen(hList[a], hList[b], ctx.opts || {}));
      }
    }
    // 【单门压制豁免】牌九是两门对两门：尾比尾、头比头。
    // 对面只亮出**一门**大牌（比如买出一对 10 = 16）时，另一门是暗牌，
    // 我们只要还有一门够厚，就能赢下那一门 —— **1 胜 1 负照样吃皮吃芒果**，
    // 不是必须两门都赢才赢钱，所以不该一刀切认亏。
    // （客服 2026-12-13 第X局：欲望失宠 7♥2♦9♠Q♥ 拆 13/9，
    //   13 打不过清欢梅十对16，但 9 点大概率赢他暗门，却被这条判弃）
    if (myMax > 0 && myMax < visBest && twoDoorHopeless()) {
      const pHard = passive();
      if (pHard) return Object.assign(pHard, { note: '外面明牌已大过我们所有组合，认亏' });
    }
  }
  if (call > 0 && visNow >= 10 && !potCommittedIn(input)
    && !(Number(hand.tier) >= 10 && visNow < Number(hand.tier))) {
    // 用手牌能达到的最大头门比较：连最好的一门都压不过对面成牌，就别跟也别加。
    const best0 = strategy.bestSplit(ctx.hand, ctx.opts || {});
    let maxFen0 = Number(hand.tier) || 0;
    if (best0 && best0.maxmax) maxFen0 = Number(best0.maxmax.fen) || maxFen0;
    if (maxFen0 < visNow) {
      const pw = passive();
      if (pw) return Object.assign(pw, { note: '对面已成牌且我们压不过，认亏' });
    }
  }
    // 三张阶段且最好一门 <8（没成型）时，不再随机跟一手——
    // 这种牌第四张也补不回来，跟就是送。
    // （客服 2026-12-11：欲望失宠 4♦8♣6♦ 最好 5 点还在跟）
    let formed3LowB = false;
    if (Number(ctx.handCount) === 3) {
      let b3b = 0;
      const lb = (Array.isArray(ctx.hand) ? ctx.hand : []);
      for (let a = 0; a < lb.length; a += 1) {
        for (let b = a + 1; b < lb.length; b += 1) {
          b3b = Math.max(b3b, strategy.pairFen(lb[a], lb[b], ctx.opts || {}));
        }
      }
      formed3LowB = b3b < 8;
    }
    // 【整体太弱】四张牌「任意两两组合」的最大值 ≤4 点（没有天地牌、没有成型门）：
  // 对手加到 5 个底皮以上就别再跟了——这种牌第四张也救不回来。
  // （客服 2026-12-11 第 86 局：沈子川 6♠8♦5♠ 最佳 4 点，被反 800 还在跟）
  if (call >= 5 * unit && Number(ctx.handCount) >= 3 && !hand.strong && !potCommittedIn(input)) {
    const lA = (Array.isArray(ctx.hand) ? ctx.hand : []);
    let bestA = 0;
    for (let a = 0; a < lA.length; a += 1) {
      for (let b = a + 1; b < lA.length; b += 1) {
        bestA = Math.max(bestA, strategy.pairFen(lA[a], lA[b], ctx.opts || {}));
      }
    }
    if (Math.floor(bestA) <= 4) {
      const pA = passive();
      if (pA) return Object.assign(pA, { note: '整体太弱（最好≤4点），不跟大注' });
    }
  }
  // 只对三张以上生效：两张阶段的随机跟会让「带主小注必买」飘忽不定，
  // 也会让 2 点的大注局面出现 30% 的送钱跟。
  if (Number(ctx.handCount) >= 3 && call > 0 && legal.gen && Math.random() < 0.3 && !formed3LowB) {
      return { chosen: 'gen', target: tableBet, note: '烂牌跟一手' };
    }
    // 低波波（≤3000）且带主：基本必发、必跟。
    // 但如果三张牌**已经定型且最好一门 <8（根本没成型）**，带主也不该跟——
    // 那点主牌救不回来。
    // （客服 2026-12-11：欲望失宠 4♦8♣6♦ 最好 5 点，靠「低波带主必跟」跟了 800）
    // 两张阶段同样适用：8♥8♠ 只有 6 点（异色不算对子），带主也不该必跟。
    const formed3Low = (function () {
      const n3 = Number(ctx.handCount);
      if (n3 !== 2 && n3 !== 3) return false;
      let b3 = 0;
      let h2 = false;
      let hq = false;
      const list = (Array.isArray(ctx.hand) ? ctx.hand : []);
      for (let i = 0; i < list.length; i += 1) {
        const v = Number(list[i] && list[i][1]);
        if (v === 2) h2 = true;
        if (v === 12) hq = true;
        for (let b = i + 1; b < list.length; b += 1) {
          b3 = Math.max(b3, strategy.pairFen(list[i], list[b], ctx.opts || {}));
        }
      }
      if (h2 && hq) return false; // 双刀豁免
      // 三张阶段门槛提到 9：8 点档（8.16 这种）在第 4 张凑成对子纯属运气，
      // 前面牌不大还主动压别人太假，不该无条件跟。
      // （客服 2026-12-12：沈子川 7♦8♦10♦ 三张 8.16，跟到 1960，
      //  第 4 张 8♥ 凑成人对 18 —— 「买出来把人家的对子吃了会太假」）
      const floor3 = n3 === 3 ? 9 : 8;
      return b3 < floor3;
    })();
    // 四张「有死门」（最小门 ≤2 且大门 <13）不享受低波带主必发/必跟——
    // 一门必输、另一门也不硬，带主也救不回来。
    // （客服 2026-12-12 第45局：不羁的风 8♣5♠4♣3♥ 拆 9/1，第三轮还跟 1280）
    const deadDoor4Low = (function () {
      if (Number(ctx.handCount) < 4) return false;
      const spL = strategy.chooseSplit(ctx.hand, ctx.opts || {}, ctx.table || []);
      const csL = (spL && spL.cards) || [];
      if (csL.length < 4) return false;
      const aL = strategy.pairFen(csL[0], csL[1], ctx.opts || {});
      const bL = strategy.pairFen(csL[2], csL[3], ctx.opts || {});
      return Math.min(aL, bL) <= 2 && Math.max(aL, bL) < 13;
    })();
    if (money <= 3000 && hand.hasMain && !formed3Low && !deadDoor4Low) {
      if (call <= 0 && canRaise) return { chosen: 'da', target: dynamicTargets[0], note: '低波带主必发' };
      if (call > 0 && legal.gen) return { chosen: 'gen', target: tableBet, note: '低波带主必跟' };
    }
  }
  // 审货（客服 2026-12-10）：对子及以上牌型，别人发招→我们跟（审货）→对方再反，
  // 这时对方已经不可能更便宜，直接大金额发招或敲。
  // 但（客服 2026-12-11 修正）：**我们的对子是明牌、外面都看得到，对手还敢一路加注，
  // 说明他有更大的牌**——这时对子也该止损，不能陪着一直加到全下。
  // 判据：对子已经亮出来 + 对方连加 ≥3 手 + 追加注超过自己余额一半 → 认亏。
  // 前提必须是「我们自己手里有对子」——天九王/地杠这类 grade 也是 6~7，
  // 但不是对子，不该被这条判死。
  // （客服 2026-12-11：沈子川 对面人对18 明牌，天九王被误判成「对子认亏」）
  const myPairFen = (function () {
    const l = (Array.isArray(ctx.hand) ? ctx.hand : []);
    let best = 0;
    for (let i = 0; i < l.length; i += 1) {
      for (let j = i + 1; j < l.length; j += 1) {
        const f = strategy.pairFen(l[i], l[j], ctx.opts || {});
        if (f >= 14) best = Math.max(best, f);
      }
    }
    return best;
  })();
  if (call > 0 && money > 0 && myBet > 0 && myPairFen >= 14
    && num(ctx.raiserRaises, 0) >= 2 && !potCommittedIn(input)) {
    const pairVisible = visibleHasPairAbove(ctx, Number(hand.tier));
    // 主牌与否不影响这条：对手看得到我们的对子还敢反复加，说明他有更大的成型牌，
    // 再跟下去就是送钱（客服 2026-12-11：欲望失宠 虎头对 J 一路跟到 6400，输 6360）。
    // 「对方还敢加」的判据：连加 ≥3 手，或这轮追加注 ≥4 个底皮（底皮20 → 80 以上）
    // 客服 2026-12-11：欲望失宠 对子明牌，对方 800→1600→3200→6400 一路加，
    // 在 800 那一档就该走人，不该等到全下。
    const oppVeryHot = num(ctx.raiserRaises, 0) >= 3
      || (call >= 4 * unit && num(ctx.raiserRaises, 0) >= 2);
    if (pairVisible && oppVeryHot) {
      const pPair = passive();
      if (pPair) return Object.assign(pPair, { note: '对子明牌对手还连加，认亏' });
    }
    if (legal.qiao) {
      return { chosen: 'qiao', target: allIn, note: '对子审货后对方再反，直接敲' };
    }
    if (canRaise) {
      return { chosen: 'da', target: dynamicTargets[dynamicTargets.length - 1], note: '对子审货后对方再反，大金额发招' };
    }
  }
  // 外面已经出现两个以上主牌、自己又是烂牌/散牌：多一块钱都不去
  // （客服 2026-12-10：德高望重买完后外面出现两个主牌、自身牌也差，应该休了然后丢）。
  if (call > 0 && countVisibleMainCards(ctx) >= 2 && !hand.hasMain
    && (Number(hand.grade) <= 3 || Number(hand.tier) < 6) && !potCommittedIn(input)) {
    const pMain2 = passive();
    if (pMain2) return Object.assign(pMain2, { note: '外面两个主牌且自己牌差，不去' });
  }
  // ① 已经跟过别人的发招，后面被反手：反招金额 ≤ 自己当前已投的 6 倍，就继续买
  // （客服 2026-12-10：只要跟过一手，被反 6 倍以内都不该白扔）。
  // 另外加一道仓位保护：跟注不超过余额的一半，避免为了“守 6 倍”把身家全推出去
  // （客服提到“要综合考虑继续跟注后被下皮的风险”）。
  // 自己已经下过注、这轮只是被「翻倍」（追加跟注 ≤ 自己已投的 1.2 倍）：
  // 不管牌多小（最多 6 点尾）都买一手，别把刚下的注白扔；
  // 但超过翻倍太多（>1.2 倍）就按原规则能丢就丢（客服 2026-12-10：归鹤鸣 去 200 被翻到 400 该买）。
  // 但「散牌/完全没成型」（三张最佳门 <6，如 4♦9♠6♠ 最好 5 点）不在此列——
  // 那种牌翻倍也不该追，第一张买定就该走。
  // （客服 2026-12-11 第 16 局：归鹤鸣 4♦9♠6♠7♠ 散牌，被反 320 还在跟）
  const flatTriple = (function () {
    if (Number(ctx.handCount) > 3) return false;
    const l = (Array.isArray(ctx.hand) ? ctx.hand : []);
    let b = 0;
    for (let i = 0; i < l.length; i += 1) {
      for (let j = i + 1; j < l.length; j += 1) {
        b = Math.max(b, strategy.pairFen(l[i], l[j], ctx.opts || {}));
      }
    }
    return Math.floor(b) < 6;
  })();
  if (Number(ctx.handCount) <= 3 && call > 0 && money >= call && legal.gen
    && myBet >= 3 * unit && call <= 1.2 * myBet && !potCommittedIn(input)
    && !flatTriple) {
    // 翻倍时的跟牌改成概率：烂牌 80% 丢 / 20% 跟。
    // （客服 2026-12-11：沈子川 5♣6♥10♠8♣ 最佳 8/1，对面人对 18，
    //  还翻倍跟 640 —— 烂牌买牌率太高，全是傻瓜输钱）
    // 有成型牌（最好门 ≥8）时仍然跟，不打折。
    const bestNow = (function () {
      const l = (Array.isArray(ctx.hand) ? ctx.hand : []);
      let b = 0;
      for (let i = 0; i < l.length; i += 1) {
        for (let j = i + 1; j < l.length; j += 1) {
          b = Math.max(b, strategy.pairFen(l[i], l[j], ctx.opts || {}));
        }
      }
      return Math.floor(b);
    })();
    if (bestNow < 8) {
      if (Math.random() < 0.8) {
        const pD = passive();
        if (pD) return Object.assign(pD, { note: '烂牌翻倍，大概率丢' });
      }
      return { chosen: 'gen', target: tableBet, note: '烂牌翻倍，偶尔跟一手' };
    }
    return { chosen: 'gen', target: tableBet, note: '被翻一倍，跟' };
  }
  // 已经投了很多（≥5 个底皮）、手里有点力（点力 ≥5）：这一轮别白扔，
  // 跟得起就跟、跟不起就敲（客服 2026-12-10：沈子川去了 520、剩 1000，被敲 1040 也得去）。
  // 身家不大（总筹码 ≤150 个底皮，底皮20 就是 3000）且已经发招不少：
  // 直接敲，跟牌型无关——否则已经投进去的注白扔
  // （客服 2026-12-10：德高望重 啵啵只有 2000、发招 1000，只要在 3000 内就得去）。
  if (call > 0 && money > 0 && legal.qiao && !potCommittedIn(input)) {
    const stackTotal = myBet + money;
    if (stackTotal <= 150 * unit && myBet >= 0.3 * stackTotal) {
      // 这条按客服口径“和牌型无关”，只要对面没亮出压不住的成牌就敲。
      return { chosen: 'qiao', target: allIn, note: '身家小又已发招，直接敲' };
    }
  }
  // 烂牌（3 级）也算：三张最佳门 <6 的烂牌没成型，不享受「已投多」保护。
  // （客服 2026-12-11：归鹤鸣 4♦9♠6♠ 烂牌最好 5 点，被反 320 还在跟）
  const flatTriple2 = (function () {
    if (Number(ctx.handCount) > 3) return false;
    const l = (Array.isArray(ctx.hand) ? ctx.hand : []);
    let b = 0;
    for (let i = 0; i < l.length; i += 1) {
      for (let j = i + 1; j < l.length; j += 1) {
        b = Math.max(b, strategy.pairFen(l[i], l[j], ctx.opts || {}));
      }
    }
    return Math.floor(b) < 6;
  })();
  const pureScatter2 = Number(hand.grade) <= 2 && !hand.hasMain;
  if (call > 0 && money > 0 && myBet >= 5 * unit && Number(hand.tier) >= 5
    && !pureScatter2 && !flatTriple2 && !potCommittedIn(input)) {
    const visDeep = maxVisibleOpponentFen(ctx);
    if (visDeep === 0 || visDeep < Number(hand.tier)) {
      if (money >= call && legal.gen) {
        return { chosen: 'gen', target: tableBet, note: '已投多，跟' };
      }
      if (legal.qiao && call > money) {
        return { chosen: 'qiao', target: allIn, note: '已投多跟不起，敲' };
      }
    }
  }
  // 带主牌兜底（放在所有「弱牌不跟」之前）：跟注 ≤30% 余额、对面没亮出压过我们的牌，
  // 就先跟一手看第三张，不再被「人多弱牌不跟 / 两张小牌不跟 / 对手连加」这些规则弃掉。
  // （客服 2026-12-10：有主弃牌不应该，截图里 7♥8♠、8♥5♠、8♣6♣、Q♠6♣ 全被弃）
  // 去掉 grade>=3 的门槛：两张阶段凡带主牌就该买第三张（客服反复强调带主不许休/弃）。
  // （客服 2026-12-13 第6局：洛子霜 6♦+8♠ 4点带主，grade=2 被「人多弱牌不跟」判休）
  // 判据用「实际点数 ≥4」而不是 handGrade：handGrade 把 6♦8♠（4点）判成散牌 grade2、
  // 把 8♦4♦（2点）判成烂牌 grade3，正好反了。带主 + 4 点以上就该买第三张。
  const best2Main = (function () {
    if (Number(ctx.handCount) > 2) return 0;
    const lM = (Array.isArray(ctx.hand) ? ctx.hand : []);
    let bM = 0;
    for (let i = 0; i < lM.length; i += 1) {
      for (let j = i + 1; j < lM.length; j += 1) {
        bM = Math.max(bM, strategy.pairFen(lM[i], lM[j], ctx.opts || {}));
      }
    }
    return bM;
  })();
  if (Number(ctx.handCount) <= 2 && call > 0 && hand.hasMain && money > 0
    && call <= 0.3 * money && Math.floor(best2Main) >= 4 && !potCommittedIn(input)) {
    if (!legal.gen && legal.qiao) {
      return { chosen: 'qiao', target: allIn, note: '带主4点以上，敲进去看第三张' };
    }
    // 两张牌阶段对面亮什么都还没定型，不再拿“外面比我们大”挡这里（客服 2026-12-10：
    // 洛子霜 Q♦+4♥ 有主还有红4，钱也不多，就该买）。
    return { chosen: 'gen', target: tableBet, note: '带主跟一手' };
  }
  // 已经跟满这一轮（已投 ≥ 跟注）、对面又是短码或注很小：直接跟，不要扔
  // （客服 2026-12-09：豆豆 已投 280、对面只有 420 敲了，不能丢）。
  if (call > 0 && money > 0 && myBet >= call * 0.9 && !pureScatter2 && !potCommittedIn(input)) {
    const raiserShort = num(ctx.raiserMoney, 0) > 0 && num(ctx.raiserMoney, 0) <= 2 * call;
    if ((raiserShort || call <= 5 * unit) && legal.gen) {
      return { chosen: 'gen', target: tableBet, note: '已跟满且对手短，跟' };
    }
  }
  // 两张牌阶段带主牌、已经投了不少、余额又不够跟满：直接敲（全下）看第 3 张，
  // 不要因为“跟不起”就白丢（客服 2026-12-09：清欢 2+4 带主、已投 320、剩 640，要去）。
  // 两张牌带主：跟不起就敲（不再要求“已投过 30%”，钱不多也该上去看第三张）
  // （客服 2026-12-10：沈子川 只剩 980、手里有天牌，该去）。
  if (Number(ctx.handCount) <= 2 && hand.hasMain && call > 0 && money > 0
    && money < call && legal.qiao && !potCommittedIn(input)) {
    return { chosen: 'qiao', target: allIn, note: '带主跟不起，敲全下看第三张' };
  }
  // 芒果比自己余额大 + 手里有主牌：优先抢芒果，放在所有“弃/休”规则之前
  // （客服 2026-12-09 反复强调：有主、芒果大，不许休）。
  const visForMango = maxVisibleOpponentFen(ctx);
  const mangoHead = bestHeadFen(ctx.hand, ctx.opts || {});
  // 但两张牌阶段如果「组合不出成型牌」（最好一门 <8，如 天牌Q+5 只有 7 点）
  // 就不能全下抢芒果——那不是成型牌，全下就是拿 7 点梭哈。
  // （客服 2026-12-11：沈子川 天牌+5 被喊 400，他直接敲了 4160，该丢）
  let twoFlatMango2 = false;
  if (Number(ctx.handCount) <= 2) {
    const l2q = (Array.isArray(ctx.hand) ? ctx.hand : []);
    let b2q = 0;
    for (let a = 0; a < l2q.length; a += 1) {
      for (let b = a + 1; b < l2q.length; b += 1) {
        b2q = Math.max(b2q, strategy.pairFen(l2q[a], l2q[b], ctx.opts || {}));
      }
    }
    twoFlatMango2 = b2q < 8 && !(l2q.some((c) => Number(c[1]) === 2) && l2q.some((c) => Number(c[1]) === 12));
  }
  if (money > 0 && num(ctx.mangAmount, 0) > money && hand.hasMain && !potCommittedIn(input)
    && !twoFlatMango2
    && (visForMango === 0 || visForMango < mangoHead)) {
    if (legal.qiao) return { chosen: 'qiao', target: allIn, note: '芒果大于余额，全下抢' };
    if (canRaise) return { chosen: 'da', target: allIn, note: '芒果大于余额，加到全下' };
    if (legal.gen) return { chosen: 'gen', target: tableBet, note: '芒果大于余额，跟' };
  }
  // 对面明牌已经比我们大（对子/杠）时，不要主动敲全下：想继续就只跟，赌扯牌，
  // 不要多输一把（客服 2026-12-08：洛子霜天杠对和対 17，发招 800 还敲 1300）。
  const minOppMoney = num(ctx.minOppMoney, 0);
  // 跟不起（余额 < 跟注）但已经投过一半、牌力又够：直接全下，不要因为“烂牌不敲”白丢
  // （客服 2026-12-09：陆野竹 已投 640、剩 520、买了张 8，对面 1280 要去）。
  const visAtStart = maxVisibleOpponentFen(ctx);
  if (call > 0 && money >= 0 && money < call && myBet > 0 && myBet >= 0.5 * call
    && Number(hand.tier) >= 7 && legal.qiao && !potCommittedIn(input)
    && (visAtStart === 0 || visAtStart < Number(hand.tier))) {
    return { chosen: 'qiao', target: allIn, note: '跟不起但已投大半，全下' };
  }
  
  // 对面已经把牌亮到 10 点以上（天杠/九王/对子），我们的拆法压不过、牌级又不高：
  // 既不要加注也不要去跟，直接认亏（客服 2026-12-09：归鹤鸣 天官八买差、对面天官九，800 都要丢）。
  // 只在“对面已经下注”时才按这个认亏；没人下注时不该因为看到别人牌大就不发招
  // （客服 2026-12-09：有主却一直休，实际是被这条拦住）。
  // 对面亮出大尾（≥10）时不要直接认亏：牌九是「大对大、小对小」，
  // 我们的小门只要比他的小门大，就能赢一门、只输一门，等于半输。
  // 所以小门 ≥7 且跟注 ≤50% 余额时，跟一手争这一门
  // （客服 2026-12-09：陆青雪 7/5 对天九王，不该放弃）。
  if (call > 0 && visNow >= 10 && money > 0 && !potCommittedIn(input)) {
    const splitD = strategy.chooseSplit(ctx.hand, ctx.opts || {}, ctx.table || []);
    const cardsD = (splitD && splitD.cards) || [];
    if (cardsD.length >= 4) {
      const d1 = strategy.pairFen(cardsD[0], cardsD[1], ctx.opts || {});
      const d2 = strategy.pairFen(cardsD[2], cardsD[3], ctx.opts || {});
      const myLo = Math.min(d1, d2);
      // 对面能亮出 10 点以上，说明他把大牌堆在尾门，头门通常很小（4~6）；
      // 我们的小门 ≥5 就大概率能赢他那一门（客服 2026-12-09：7/5 对天九王 4/12 是 1 胜 1 负）。
      // 但**对面两门都大**（如天对 20 那种，头尾都是成型牌）时不适用——
      // 我们一门都赢不了，跟下去就是全输。
      // （客服 2026-12-11：德高望重 2♥5♣7♣J♠ 对天哥 天对20，还在跟 2240）
      // 判据：只要有**任何一家**已经亮出成型牌（≥14，对子/杠/九王），
      // 就说明这轮有人在梭哈成型牌，我们 9/6 这种两边都不够硬，跟下去是白送。
      const oppAllBig = (function () {
        const tb = Array.isArray(ctx.table) ? ctx.table : [];
        for (const item of tb) {
          const cs = item && item.cards;
          if (!Array.isArray(cs) || cs.length < 2) continue;
          const f = strategy.pairFen(cs[cs.length - 2], cs[cs.length - 1], ctx.opts || {});
          if (f >= 14) return true;
        }
        return false;
      })();
      if (myLo >= 5 && call <= 0.5 * money && legal.gen && !oppAllBig) {
        return { chosen: 'gen', target: tableBet, note: '小门能赢一门，跟' };
      }
    }
  }
  // 例外：手里是地杠以上，或者已经投了大头、对面又很短（≤2 个跟注），
  // 就算对面明牌更大也要去（客服 2026-12-09：归鹤鸣 地杠 10、已投 640、对面只剩 960，得去）。
  const oppShort = minOppMoney > 0 && minOppMoney <= 2 * call;
  const mustFollow = Number(hand.tier) >= 10
    || (Number(hand.tier) >= 7 && myBet > 0 && myBet >= 0.5 * call);
  if (baseAction === 'qiao' && visNow > 0 && visNow >= Number(hand.tier) && !potCommittedIn(input)) {
    // 跟得起就跟（不全下）；跟不起时，只有“地杠以上 / 已投大头且对手很短”才全下。
    const c = callAction();
    if (c) return Object.assign(c, { note: '对面明牌更大，不敲只跟' });
    // 跟不起时也只有“对面可见的牌没我们大（或看不到）”才全下；
    // 对面已经亮出更大的成牌（如天九王 13 压地九王 11），就跟不起别硬推
    // （客服 2026-12-09：多 2000 多要扯，要慎重）。
    // 但要区分「差多少」：
    //   对面只是小赢我们一点（如地九王 12 vs 天杠 11，差 1 档），
    //   而我们已经买了成型牌、又已投大头 → 该去（对方也可能只是普通大牌）。
    //   只有当对面明显大我们一档以上（如天对 20 / 人对 18 / 丁皇 21）才真退。
    // （客服 2026-12-11：归鹤鸣 8♠10♠6♠Q♠ 买 Q 成天杠 11，
    //  对德高 地九王 12，只有敲档时直接弃牌了，不对）
    const closeCall = mustFollow && visNow > 0 && Number(hand.tier) >= 10
      && (visNow - Number(hand.tier)) <= 2;
    if ((mustFollow && (visNow === 0 || visNow < Number(hand.tier))) || closeCall) {
      const q = shove();
      if (q) return Object.assign(q, { note: closeCall && visNow >= Number(hand.tier)
        ? '对面略大但我们够强，全下' : '跟不起但赔率够，全下' });
    }
    const p2 = passive();
    if (p2) return Object.assign(p2, { note: '对面明牌更大，不敲' });
  }
  // 烂牌/散牌不允许主动全下（敲）：三点的牌拿全部筹码去换一个底皮不值。
  // 手里有主、芒果又比自己余额大：就算牌级低也允许敲（抢芒果），不算“弱牌乱敲”
  const mangGrab = num(ctx.mangAmount, 0) > money && money > 0 && hand.hasMain;
  if (hand.gradeKnown && hand.grade <= 3 && !hand.strong && Number(hand.tier) < 9
    && baseAction === 'qiao' && !mangGrab && !potCommittedIn(input)) {
    const p = passive();
    if (p) return Object.assign(p, { note: '弱牌不敲' });
  }
  if (call > 0) {
    // 识破打鸡：对手可见牌很小却下重注 → 我们的成牌别被“贵注”吓退，跟着跟；
    // 手上有 9 点以上还可以小概率反招，用气势压回去。
    const bluff = bluffSuspect(ctx, call, unit);
    if (bluff.suspect && Number(hand.tier) >= 8
      && call <= 0.5 * Math.max(money, 1) && !potCommittedIn(input)) {
      // 识破打鸡也只跟不反加，除非自己已经是地杠/九王这种（客服 2026-12-09：
      // 牌一般的时候别在别人下注后再去大）。
      if (legal.da && Number(hand.tier) >= 10 && Math.random() < 0.3) {
        return { chosen: 'da', target: pickRaiseTarget(dynamicTargets, hand, aggression, allIn), note: '识破打鸡，反招' };
      }
      if (legal.gen) return { chosen: 'gen', target: tableBet, note: '识破打鸡，跟' };
    }
    // 发招的人后手很短（余额 ≤2 倍跟注）：他加不动了，我们中牌就跟，不用怕被反推
    // （客服 2026-12-09：豆豆总共只有 360、发招 160，这种跟得起就该跟）。
    const raiserMoney0 = num(ctx.raiserMoney, 0) > 0 ? num(ctx.raiserMoney, 0) : minOppMoney;
    if (raiserMoney0 > 0 && raiserMoney0 <= 2 * call && Number(hand.tier) >= 7
      && call <= 0.5 * Math.max(money, 1) && legal.gen && !potCommittedIn(input)) {
      return { chosen: 'gen', target: tableBet, note: '发招人后手短，跟' };
    }
    // 赔率足够便宜：跟注 ≤15% 余额、≤底池 30%，且自己已经投了半个跟注以上
    // → 中牌就该跟（客服 2026-12-09：月色 已投 240、底子 240，对面敲 600 才跟 360，得去）。
    if (call > 0 && money > 0 && call <= 0.15 * money && pot > 0
      && call <= 0.3 * (pot + call) && myBet > 0 && myBet >= 0.5 * call
      && Number(hand.tier) >= 5 && legal.gen && !potCommittedIn(input)) {
      return { chosen: 'gen', target: tableBet, note: '赔率够便宜，跟' };
    }
    // 已经有人下注、我们只是普通牌（非强牌、点力 ≤9）：不要反加，跟就好
    // （客服 2026-12-09：欲望失宠 9 点，对面 1760，他又大 5020，很危险，虽然赢了）。
    // 门槛用 <8：天关九 9.95 / 地关九 9.93 / 特殊九点 9.5x 都是成型牌，不是「一般牌」。
    // （客服 2026-12-12：天关九 9.95 被判成一般牌）
    if (baseAction === 'da' && !hand.strong && Number(hand.tier) < 8
      && !hand.tianGang && legal.gen && !potCommittedIn(input)) {
      return { chosen: 'gen', target: tableBet, note: '牌一般不反加，跟' };
    }
    // 对手本轮连续加注 ≥2 手：他在发力，我们不够 9 点就别硬顶
    // （客服 2026-12-09：连加两手通常代表真有大牌）。
    const raiserRaises0 = num(ctx.raiserRaises, 0);
    // 带主牌不因为「对手连加」就弃（客服 2026-12-10：有主弃牌不应该，前面已经改过一轮，
    // 这条是漏网的：底皮 1 的小房里 call≥5×底皮 很容易满足，带主也照样被弃）。
    if (raiserRaises0 >= 2 && Number(hand.tier) < 9 && call >= 5 * unit && !doubleKnife
      && Number(hand.tier) < 10 && !hand.hasMain && !potCommittedIn(input)) {
      const p2r = passive();
      if (p2r) return Object.assign(p2r, { note: '对手连加两手，我们不硬顶' });
    }
    // 对手下注很重（≥3 个“20 底皮参考量”）且我们牌力不足：直接弃，别硬跟
    // （客服 2026-12-08：要看别人怎么发招来判断去不去）。
    const press = Math.max(num(ctx.genScore, 0), num(ctx.tableBet, 0)) / (20 * Math.max(1, unitOf(ctx)));
    if (press >= 3 && Number(hand.tier) < 8 && !hand.strong && !potCommittedIn(input)) {
      const p = passive();
      if (p) return Object.assign(p, { note: '对手重注，弱牌不跟' });
    }
    // 两张牌点力 ≤4（4+8 这种 2 点、哪怕带主）：对面下注超过 2 个底皮就别再买，
    // 早弃止损（客服 2026-12-08：欲望失宠 4♣8♠ 第二张就该丢，只输 360）。
    if (Number(ctx.handCount) <= 2 && Number(hand.tier) <= 4 && !hand.strong && !hand.hasMain
      && call > 2 * unit && !potCommittedIn(input)) {
      const p2 = passive();
      if (p2) return Object.assign(p2, { note: '两张小牌不跟' });
    }
    // 想加注，但别人买出来的牌已经比我们最大门大：不反招，改成跟（跟不起再弃）。
    // 【重要豁免】如果我们的**两门都不小**（都 ≥8 点，比如 地杠10 + 丁长九9.66），
    // 就该正常扯牌/跟，不能因为对面一门更大就退——头尾都厚，输一门还能赢一门。
    // （客服 2026-12-11：德高望重 8♦2♥3♥6♠ 拆 地杠10/9.66，对面天九王13，
    //  被这条判成「外面更大」直接丢，太假；正常人都要扯。）
    if (baseAction === 'da' && !hand.strong && !hand.tianGang) {
      const visBet = maxVisibleOpponentFen(ctx);
      const headBet = bestHeadFen(ctx.hand, ctx.opts || {});
      const bothDoorsThick = Number(hand.tier) >= 8 && bestHeadFen(ctx.hand, ctx.opts || {}) >= 8
        && (Number(ctx.handCount) || 0) >= 4
        && (function twoDoors() {
          const sp = strategy.chooseSplit(ctx.hand, ctx.opts || {}, ctx.table || []);
          const cs = (sp && sp.cards) || [];
          if (cs.length < 4) return false;
          const d1 = strategy.pairFen(cs[0], cs[1], ctx.opts || {});
          const d2 = strategy.pairFen(cs[2], cs[3], ctx.opts || {});
          return Math.min(d1, d2) >= 8;
        })();
      // 我们自己这一门已经成型（≥8，板五九/和五九/天高八 这类）时，
      // 对面只大一点点不构成威胁，照常反招——不要因为「对面 9 点」就收手。
      // （客服 2026-12-11：德高望重 5♠2♥4♣ 有板五九 9.68，外面才 9 点，却停手了）
      const myHeadFormed = headBet >= 8;
      if (visBet > 0 && visBet >= headBet && !bothDoorsThick && !myHeadFormed) {
        const c0 = callAction();
        if (c0) return Object.assign(c0, { note: '外面更大，不反招只跟' });
        const p0 = passive();
        if (p0) return Object.assign(p0, { note: '外面更大，不反招' });
      }
    }
    // 四张牌已经成型、有一门基本失守（≤1 点）、另一门也不到 10 点：
    // 这种牌再跟就是白送，跟注 ≥5 个底皮就弃（客服 2026-12-09：深沉 0/9 还在跟）。
    if (Number(ctx.handCount) >= 4 && !hand.strong && call >= 5 * unit
      && !potCommittedIn(input)) {
      const split4 = strategy.chooseSplit(ctx.hand, ctx.opts || {}, ctx.table || []);
      const c4 = (split4 && split4.cards) || [];
      if (c4.length >= 4) {
        const f1 = strategy.pairFen(c4[0], c4[1], ctx.opts || {});
        const f2 = strategy.pairFen(c4[2], c4[3], ctx.opts || {});
        const hi4 = Math.max(f1, f2);
        const lo4 = Math.min(f1, f2);
        if (lo4 <= 1 && hi4 <= 9) {
          const p4 = passive();
          if (p4) return Object.assign(p4, { note: '四张一门失守，认亏' });
        }
      }
    }
    // 三张牌阶段：要不要花这笔钱买第 4 张（下尾子）。按客服 2026-12-09 的口径：
    //  · 多人且有两家外面的牌明显比我们大 → 不买，认亏；
    //  · 单挑且跟注便宜 → 买，赌第 4 张。
    if (Number(ctx.handCount) === 3 && !hand.strong && call > 0) {
      const myBest3 = bestHeadFen(ctx.hand, ctx.opts || {});
      const oppRank = maxVisibleRank(ctx);
      const biggerCount = (Array.isArray(ctx.table) ? ctx.table : []).filter((item) => {
        const cs = (item && Array.isArray(item.cards) ? item.cards : []);
        return cs.some((c) => cardRankOf(c) > myBest3);
      }).length;
      const headsUp3 = Number(ctx.playersLeft || 0) <= 2;
      if (!headsUp3 && biggerCount >= 2 && call >= 5 * unit) {
        const p3m = passive();
        if (p3m) return Object.assign(p3m, { note: '多家外面都比我们大，不买尾子' });
      }
      if (headsUp3 && biggerCount >= 1 && call <= 0.3 * Math.max(money, 1)) {
        const c3 = callAction();
        if (c3) return Object.assign(c3, { note: '单挑买尾子，跟' });
      }
      if (oppRank === 0) { /* 看不到外面，交给后面的规则 */ }
    }
    // 「买完第一张就定型，该丢」的独立口径（客服 2026-12-11）：
  // 三张牌 + 尾子 ≤6 点（含没头）→ 不定型，别等对面加价才反应。
  // 只要求有人下注即可（call>0），不必到 2 个底皮。
  if (Number(ctx.handCount) === 3 && !hand.strong && call > 0
    && (myBet <= 0 || myBet < call)
    && bestHeadFen(ctx.hand, ctx.opts || {}) < 6 && !potCommittedIn(input)) {
    const pTiny = passive();
    if (pTiny) return Object.assign(pTiny, { note: '三张没好尾子，直接丢' });
  }
  // 【三张已经定型、第四张不会有提升】→ 值不值得再跟？
  // 判据：把当前三张最优拆法记下来，假设第四张是任意牌，最好也只能把这个大门
  // 维持在同一档（因为三张里已经有一门成型，第四张只能去补尾门）。
  // 这种情况下尾门 ≤3 点就等于「一门硬、一门必输」，跟大注不划算。
  // （客服 2026-12-11：欲望失宠 4♦6♦5♣ 已定型（和五九9.8），
  //  第四张 7♦ 加上去还是 9.8/3.07，再跟就是白送。）
  if (Number(ctx.handCount) === 3 && !hand.strong && call >= 4 * unit
    && (myBet <= 0 || myBet < call) && !potCommittedIn(input)) {
    let best3 = 0;
    const h3 = (Array.isArray(ctx.hand) ? ctx.hand : []);
    for (let a = 0; a < h3.length; a += 1) {
      for (let b = a + 1; b < h3.length; b += 1) {
        best3 = Math.max(best3, strategy.pairFen(h3[a], h3[b], ctx.opts || {}));
      }
    }
    // 三张里最好一门 ≥8（已成型），但达不到 10（不够天杠那种压制力），
    // 并且**外面确实有压过我们的成牌**——这种情况下第四张救不回来，才放弃。
    // 如果外面没比我们大（比如只亮 9 点），9.x 这一门就够了，照常打。
    // （客服 2026-12-11：欲望失宠 和五九9.8 对 天杠11/天九王13 → 该丢；
    //  德高望重 板五九9.68 对 外面9点 → 该跟）
    const vis3 = maxVisibleOpponentFen(ctx);
    // 但 9 点档（天关九 9.95 / 地关九 9.93）本身是成型牌里最强的一档，
    // 对天杠 11 只差 1 档，不该一刀切。
    // （客服 2026-12-12：豆豆 7♠Q♦4♠ 天关九 9.95 被这条判死）
    // 但差距要足够大才拦：天关九 9.95 对地九王 12 只差 2 档，值得博一手；
    // 对天九王 13（差 3 档）或更高才真退。
    // （客服 2026-12-12：豆豆 7♠Q♦4♠ 天关九 9.95 被这条判死）
    if (best3 >= 8 && best3 < 10 && vis3 >= 10 && (vis3 - best3) >= 3) {
      const pFormed = passive();
      if (pFormed) return Object.assign(pFormed, { note: '三张已定型且外面压过 3 档以上，不再跟大注' });
    }
  }
  // 三张牌定型、最大门 ≤7、对面下注 ≥2 个底皮：不再买第四张
    // （客服 2026-12-09：暮烟 8♠9♣ 买 4 点就定型了，第二张买牌就该丢）。
    // 客服 2026-12-11 补充口径：**三张加起来尾子 ≤6 点，或者干脆没头（没有 8 点以上），
    // 买完第一张就该丢**，不必等到 5 个底皮那么贵。
    // 注意 7♥7♠ 这种“颜色不对的 7”不算对子，尾子只有 4 点，属于该丢的范畴。
    if (Number(ctx.handCount) === 3 && !hand.strong && call >= 2 * unit
      && (myBet <= 0 || myBet < call)
      && bestHeadFen(ctx.hand, ctx.opts || {}) <= 7 && !potCommittedIn(input)) {
      const p3b = passive();
      if (p3b) return Object.assign(p3b, { note: '三张定型差，不再买' });
    }
    // 对面外面牌不小（≥7）、还一直在加，我们点力又压不过、跟注超过一半余额：认亏弃。
    // 不只看对子（客服 2026-12-08：关键是对手牌不小还在加，我们牌不大就别送钱）。
    // 但成型牌（≥8，含天关九 9.95）只要差距 ≤2 档就值得博，不该一刀切。
    // （客服 2026-12-12：豆豆 7♠Q♦4♠ 天关九 9.95 对地九王 12，只差 2 档被判死）
    // 用 bestHeadFen 的原始小数（天关九 9.95），不用取整后的 hand.tier（9）。
    const realHeadNow = bestHeadFen(ctx.hand, ctx.opts || {});
    const formedNearNow = Math.floor(realHeadNow) >= 8
      && (visNow - realHeadNow) <= 3;
    if (visNow > 0 && visNow >= 7 && Number(hand.tier) < visNow && !formedNearNow
      && money > 0 && call >= 0.5 * money && !potCommittedIn(input)) {
      const pv = passive();
      if (pv) return Object.assign(pv, { note: '对面亮对子且注大，认亏' });
    }
    // 三张牌最佳组合只有 5 点以下（比如 4,8,7 凑不出大牌）：直接弃，不再买
    // （客服 2026-12-08：都第三张了，明显组合不了大牌就不该再买）。
    if (Number(ctx.handCount) === 3 && Number(hand.tier) <= 5 && !hand.strong
      && call >= 3 * unit && !potCommittedIn(input)) {
      const p5 = passive();
      if (p5) return Object.assign(p5, { note: '三张凑不出大牌，不再买' });
    }
    // 三张牌时点数 ≤6、跟注又超过一半余额：牌小等不到第四张，直接弃
    // （客服 2026-12-08：陆青雪 5,9,6 第三张就该丢，第四张出 6 是运气）。
    if (Number(ctx.handCount) <= 3 && Number(hand.tier) <= 6 && !hand.strong
      && money > 0 && call >= 0.5 * money && !potCommittedIn(input)) {
      const p3 = passive();
      if (p3) return Object.assign(p3, { note: '三张牌小且注大，早弃' });
    }
    // 第三圈（四张已定）牌力不够、对面又加到 10 个底皮以上：认亏走人，
    // 不再多输（客服 2026-12-08：陆青雪买定红十后还跟 780，多输一把）。
    // 门槛 <8：四张拆出的最大门 ≥8 就算成型，不该被判成「牌力不够」。
    if (Number(ctx.handCount) >= 4 && !hand.strong && Number(hand.tier) < 8
      && call >= 10 * unit && !potCommittedIn(input)) {
      // 用“实际要提交的拆法”判断：两门都不超过 7 点就是定型差牌，认亏走人。
      const splitNow = strategy.chooseSplit(ctx.hand, ctx.opts || {}, ctx.table || []);
      const splitCards = (splitNow && splitNow.cards) || [];
      if (splitCards.length >= 4) {
        const f1 = strategy.pairFen(splitCards[0], splitCards[1], ctx.opts || {});
        const f2 = strategy.pairFen(splitCards[2], splitCards[3], ctx.opts || {});
        if (Math.max(f1, f2) <= 7) {
          const p = passive();
          if (p) return Object.assign(p, { note: '四张定型两门都小，认亏' });
        }
      }
    }
    // 对面只是小注、芒果池很大：一般牌型以上可以直接加注抢芒果，
    // 不用慢慢跟（客服 2026-12-08：归鹤鸣 J+2 带主、对面都很短，芒果 380 该发招）。
    // 大芒果阈值按底皮换算：底皮 20 时 300（15 个底皮），1/2/5/10 的房间同步缩小。
    const mangLarge = num(ctx.mangAmount, 0) >= 15 * unit;
    // 芒果比余额还大：直接全下抢，不要发一个超出余额的注
    // （客服 2026-12-09：芒果 720、安稳日子只剩 580，带主也该敲）。
    // 超大芒果（≥50 个底皮）：只要手里有主牌就抢，哪怕是 2+3 这种小点
    // （客服 2026-12-09：打芒果的人就是等这种大芒果，拿到主牌、筹码合适就去抢）。
    const hugeMango = num(ctx.mangAmount, 0) >= 50 * unit;
    if (hugeMango && hand.hasMain && canRaise && money > 0 && twoCardFormed) {
      if (legal.qiao) return { chosen: 'qiao', target: allIn, note: '超大芒果，有主全下抢' };
      return { chosen: 'da', target: allIn, note: '超大芒果，有主推全下抢' };
    }
    // 芒果比余额大 + 手里有主牌（2/8/Q）：直接推到全下抢。
    // 含 8 后面可能变地杠/天杠，含 2、Q 同理（客服 2026-12-09：洛子霜 8+10、剩 220、芒果 640 要去）。
    // 只要芒果比自己余额大 + 有主牌就推全下，不再要求芒果达到 15 个底皮
    // （客服 2026-12-09：陆野竹 天牌 Q、只剩 160，芒果 240 也要去）。
    if (money > 0 && num(ctx.mangAmount, 0) > money && hand.hasMain && canRaise && twoCardFormed) {
      // 芒果比余额大：把注加到全下（有敲就走敲，没有就用大推到底）。
      if (legal.qiao) return { chosen: 'qiao', target: allIn, note: '芒果大于余额，全下抢' };
      return { chosen: 'da', target: allIn, note: '芒果大于余额，加到全下' };
    }
    if (mangLarge && call <= 3 * unit && hand.grade >= 4 && !hand.trashGrade
      && canRaise && !potCommitted && Math.random() < 0.7) {
      return { chosen: 'da', target: dynamicTargets[0], note: '大芒果加注抢' };
    }
    // 已经投进自身总筹码 80% 以上：不能弃，必须跟/买完。
    if (potCommitted) {
      const action = callOrShove();
      if (action) return Object.assign(action, { note: '已投80%不弃' });
    }
    // 跟注吃掉剩余筹码 80% 以上：有主牌/成型牌（≥9 点）就别弃，直接敲或跟。
    const nearAllIn = money > 0 && call >= 0.4 * money;
    const nearVisible = maxVisibleOpponentFen(ctx);
    // 外面明牌已经比我们大时不做“近全下敲”（客服 2026-12-08：天杠对地九王还敲 6000）。
    const nearSafe = nearVisible === 0 || nearVisible < hand.tier;
    if (nearAllIn && nearSafe && (hand.strong
      || (((hand.medium || hand.tier >= 9)) && (hand.mainCount || 0) >= 1))) {
      const q = shove();
      if (q) return Object.assign(q, { note: '近全下敲' });
      const c = callAction();
      if (c) return Object.assign(c, { note: '近全下跟' });
    }
    // 一般牌型（客服牌级 4：Q/2 带 3~7、10、J）在便宜注下要能跟，不能直接丢。
    if (hand.gradeKnown && hand.grade >= 4 && call <= 3 * unit && !hand.strong) {
      const c = callAction();
      if (c) return Object.assign(c, { note: '一般牌型便宜跟' });
    }
    // 烂牌（客服名单里的 3 级）：芒果金额和跟注额相差不大时别一键全弃。
    // 散牌（2 级）和异色对子不在此列，直接弃（客服 2026-12-08：双花 7 在 160 就该丢）。
    // 三张阶段还要求有成型门（≥8）：5 点这种等着凑第 4 张的，别拿芒果当理由跟。
    // （客服 2026-12-11：陆青雪 6♠7♠8♥ 三张 5 点，被反 720 还在跟）
    // 三张阶段门槛 9：8 点档不该靠芒果相近就跟。
    const flatThreeMango = Number(ctx.handCount) === 3
      && Math.floor(bestHeadFen(ctx.hand, ctx.opts || {})) < 9;
    if (hand.gradeKnown && hand.grade === 3 && !hand.strong && !flatThreeMango) {
      const mang = num(ctx.mangAmount, 0);
      const closeMango = mang > 0 && call > 0
        && mang >= 0.6 * call && mang <= 2.2 * call;
      if (closeMango && !isTrashHardFold(ctx, hand)) {
        const chance = 0.25 + aggression * 0.3;
        if (Math.random() < chance) {
          const action = callOrShove();
          if (action) {
            return Object.assign(action, {
              note: '烂牌芒果相近跟进' + (hand.gradeName ? '（' + hand.gradeName + '）' : ''),
            });
          }
        }
      }
    }
    // 9 点以上的双九/大牌，跟得起时可以直接敲，不要只跟（客服 2026-12-08：暮烟 9/9 该敲）。
    // 但如果对面已经亮出「明显比我们大」的成牌（≥我们 +2 点），就别推全下——
    // 那是把 9 点往 11 点上撞。
    // （客服 2026-12-11：德高望重 板五九 9.68 对 天杠 11，不该推）
    const visPush = maxVisibleOpponentFen(ctx);
    // 对面只要「比我们大且够 10 点以上（天杠级）」就算压制，不再推全下。
    const outTooBig = visPush >= 10 && visPush > Number(hand.tier);
    if (Number(hand.tier) >= 9 && money > 0 && call <= 0.5 * money && !outTooBig) {
      // 有「敲」就直接敲；只有「大」时把注推到全下。
      const q = shove();
      if (q && Math.random() < 0.5) return Object.assign(q, { note: '九点以上敲' });
      if (!q && legal.da && Math.random() < 0.4) {
        return { chosen: 'da', target: allIn, note: '九点以上推' };
      }
    }
    // 已经投入、而且跟得起：不能白丢。客服 2026-12-08：归鹤鸣 下了 240、剩 720，
    // 对面加到 480 就弃了；只要余额够跟，就要跟（不是全下）。
    // 跟注占余额 70% 以上时不再算“跟得起就别丢”：2+3 这种小牌剩 460 跟 400 就该丢。
    // 一般牌（点力 ≥7）可以放宽到 85% 余额：客服 2026-12-08 月色 160→320，9/8 的牌该跟。
    const ratioLimit = Number(hand.tier) >= 7 ? 0.85 : 0.7;
    const affordable = money >= call && call > 0 && call <= ratioLimit * money;
    const alreadyIn = myBet > 0 && myBet >= 0.5 * call;
    // 但 6+7 这种 3 点散牌不能“花 360 看一张牌”（客服 2026-12-08）：
    // 牌级 ≤2 且点力 ≤3 时不享受这条，直接走后面的弃牌逻辑。
    const tooWeakToBuy = hand.grade <= 2 && Number(hand.tier) <= 3;
    // 对面已经亮出成型牌（≥14）时，这条也不该放行——
    // 我们 9/6 这种两边都不够硬，跟下去是白送。
    // （客服 2026-12-11：德高望重 对 天哥 天对20，还在跟 2240）
    const oppHasFormed = (function () {
      const tb = Array.isArray(ctx.table) ? ctx.table : [];
      for (const item of tb) {
        const cs = item && item.cards;
        if (!Array.isArray(cs) || cs.length < 2) continue;
        const f = strategy.pairFen(cs[cs.length - 2], cs[cs.length - 1], ctx.opts || {});
        if (f >= 14) return true;
      }
      return false;
    })();
    // 三张阶段最佳 <9（8 点档）不享受「已投入就跟得起」——
    // 前面牌不大还一路跟，第 4 张凑成对子纯属运气。
    // （客服 2026-12-12：沈子川 7♦8♦10♦ 三张 8.16，被反 560 靠这条继续跟）
    const flat3Invested = Number(ctx.handCount) === 3
      && Math.floor(bestHeadFen(ctx.hand, ctx.opts || {})) < 9;
    if (affordable && alreadyIn && !hand.strong && hand.grade >= 2 && !tooWeakToBuy
      && !oppHasFormed && !flat3Invested) {
      const c = callAction();
      if (c) return Object.assign(c, { note: '已投入且跟得起，跟' });
    }
    // 烂牌/散牌遇到接近全下的大注（跟注 ≥ 80% 余额）：不值得买，直接弃，
    // 不能拿 6 点去敲（客服 2026-12-08：洛子霜 6♦10♣ 跟 880 不该去）。
    if (hand.gradeKnown && hand.grade <= 3 && !hand.strong && Number(hand.tier) < 9
      && money > 0 && call >= 0.8 * money) {
      const p = passive();
      if (p) return Object.assign(p, { note: '弱牌近全下不跟' });
    }
    // 只剩一家还在喊：成形的牌（含带主牌）必须跟，不给机械弃牌。
    if (headsUp && (hand.strong || hand.medium || hand.tier >= 9)) {
      const action = callOrShove();
      if (action) return Object.assign(action, { note: '剩一家成牌必跟' });
    }
    // 芒果达到自身剩余一半以上：烂牌也可能偶尔跟，概率随性格。
    if (isTrashCombo(ctx.hand, hand) && money > 0 && num(ctx.mangAmount, 0) >= 0.5 * money) {
      const chance = 0.10 + aggression * 0.35;
      if (Math.random() < chance) {
        const action = callOrShove();
        if (action) return Object.assign(action, { note: '芒果过半烂牌偶尔跟' });
      }
    }
    // 多家人买牌：烂牌组合默认不跟；2+7 只在很便宜时跟一下。
    const multiwayFold = hand.gradeKnown ? hand.trashGrade : isMultiwayFoldCombo(ctx.hand, hand);
    if (multiway && multiwayFold && !hand.strong && Number(hand.tier) < 8) {
      const pattern = firstTwoPattern(ctx.hand) || hand.gradeName;
      const patternLoose = !hand.gradeKnown && pattern === '2+7' && call < 2 * unit;
      if (!patternLoose) {
        const p = passive();
        if (p) return Object.assign(p, { note: '人多弱牌不跟（' + pattern + '）' });
      }
    }
    // 带天牌 Q、对面只发小注（≤4 个底皮）时，可以继续发招反加，而不是只跟。
    if (stats && stats.has_q && call <= 4 * unit && canRaise && Math.random() < 0.5) {
      return { chosen: 'da', target: pickRaiseTarget(dynamicTargets, hand, aggression, allIn), note: '天牌小注反招' };
    }
    const mangoAction = mangoCallAction(ctx, hand, legal, call, money, unit, stats);
    if (mangoAction) return mangoAction;
    // 对面明牌已经是更大的成牌（≥10 且 > 我们 tier）时，这条「天杠以上跟/敲」不适用——
    // 我们 15 打不过天对 20，跟下去就是白送。
    // （客服 2026-12-11：德高 虎头对 15 对 天对 20，走「天杠以上跟」一路跟）
    const tianVisible0 = maxVisibleOpponentFen(ctx);
    const oppBiggerFormed = tianVisible0 >= 10 && tianVisible0 > Number(hand.tier);
    if (hand.tianGang && !oppBiggerFormed) {
      // 被反超到大注（跟注 ≥ 剩余一半）时，天杠直接敲；但外面明牌已经比天杠大
      // （9 点以上能成地九王/对子）就别送，跟一手或小加（客服 2026-12-08 瑞幸 地九王 12）。
      const tianVisible = maxVisibleOpponentFen(ctx);
      if (money > 0 && call >= 0.5 * money && (tianVisible === 0 || tianVisible < hand.tier)) {
        const q = shove();
        if (q) return Object.assign(q, { note: '天杠大注敲' });
      }
      const chance = canReraiseByStature
        ? (smallBet ? (aggressive ? 0.65 : 0.4) : (aggressive ? 0.4 : 0.25))
        : 0;
      if (canRaise && chance > 0 && Math.random() < chance) {
        return Object.assign(raise(), { note: '天杠以上反招' });
      }
      const c = callAction();
      if (c) return Object.assign(c, { note: '天杠以上跟' });
      const q = shove();
      if (q) return Object.assign(q, { note: '天杠以上敲' });
    }

    // 地杠 / 地九王 / 天九王（tier ≥10）：跟得起就跟，跟不起就全下，别当“中牌”弃掉
    // （客服 2026-12-08：陆青雪只剩 220，手里是地杠 10，还要继续买，不能丢）。
    if (Number(hand.tier) >= 10 && !hand.tianGang) {
      if (money > 0 && call > 0 && money >= call) {
        const c = callAction();
        if (c) return Object.assign(c, { note: '地杠以上跟' });
      }
      const q = shove();
      if (q) return Object.assign(q, { note: '地杠以上敲' });
    }
    if (hand.medium) {
      const mainExpensive2 = mediumExpensive;
      const visibleFen = maxVisibleOpponentFen(ctx);
      if (mainExpensive2 && config.callGate) {
        // 对手最后两张公开牌比自己小：不能因为“贵”就直接弃，真人会按看得到的牌跟/加。
        if (visibleFen > 0 && visibleFen < hand.tier && money > 0) {
          if (legal.gen) return { chosen: 'gen', target: tableBet, note: '看得到的牌弱，中牌跟' };
          if (legal.qiao) return { chosen: 'qiao', target: allIn, note: '看得到的牌弱，中牌敲' };
        }
        // 8/9、9/10 中牌面对强势对手大注：默认弃；只有激进人设才小概率跟一手（不反招、不全下）。
        if (aggression >= 0.7
          && hand.tier >= 8
          && call >= config.gambleMinUnits * unit
          && money > 0
          && call <= config.gambleMaxStackRatio * money
          && legal.gen
          && Math.random() < config.gambleChance) {
          return { chosen: 'gen', target: tableBet, note: '激进中牌跟一手' };
        }
        const p = passive();
        if (p) return Object.assign(p, { note: '中牌贵注不跟' });
      }
      const c = callAction();
      if (c) {
        if (smallBet && aggressive && canRaise && Math.random() < 0.15) {
          return Object.assign(raise(), { note: '中牌小反招' });
        }
        return Object.assign(c, { note: '中牌便宜跟' });
      }
      if (canRaise) return Object.assign(raise(), { note: '中牌无跟只能加' });
    }

    if (hand.mainOnly) {
      // 短码主牌：激进人设先随机敲；没有敲就按跟/弃，不能因为“贵”直接弃光。
      if (shortStack && aggressive) {
        if (Math.random() < config.mainShoveChance) {
          const q = shove();
          if (q) return Object.assign(q, { note: '短码主牌敲' });
        }
        if (callAction() && Math.random() < 0.55) {
          return Object.assign(callAction(), { note: '短码主牌跟' });
        }
      }
      // 但我们这一门已经成型（≥8，板五九/和五九/天高八 这类）时不休：
      // 9 点在小门里已经够硬，人多也不该白扔。
      // （客服 2026-12-11：德高望重 5♠2♥4♣ 板五九 9.68 人多就休了）
      const formedHeadMulti = bestHeadFen(ctx.hand, ctx.opts || {}) >= 8;
      if (hand.hasDi && (hand.mainCount || 0) <= 1 && multiway && !formedHeadMulti) {
        const p = passive();
        if (p) return Object.assign(p, { note: '带地主牌多家人休' });
      }
      // 但成型牌（≥8，含天关九 9.95 / 地关九 9.93 / 特殊九点）不适用「主牌贵注不跟」——
      // 这种牌跟不起就该等全下，不该直接休。
      // （客服 2026-12-12：豆豆 7♠Q♦4♠ 天关九 9.95，余额 40 跟 360 跟不起，被这条判休）
      // 三张阶段门槛 9（8 点档凑第 4 张成对子纯属运气）。
      const floorExp = Number(ctx.handCount) >= 3 ? 9 : 8;
      const formedHeadExp = Math.floor(bestHeadFen(ctx.hand, ctx.opts || {})) >= floorExp;
      if (mainExpensive && config.callGate && !formedHeadExp) {
        const visibleFen = maxVisibleOpponentFen(ctx);
        if (visibleFen > 0 && visibleFen < hand.tier && money > 0) {
          if (legal.gen) return { chosen: 'gen', target: tableBet, note: '看得到的牌弱，主牌跟' };
          if (legal.qiao) return { chosen: 'qiao', target: allIn, note: '看得到的牌弱，主牌敲' };
        }
        const p = passive();
        if (p) return Object.assign(p, { note: '主牌贵注不跟' });
      }
      // 三张阶段最佳 <9（8 点档）时不给「便宜跟」通道——
      // 前 3 张只有 8 点就不该跟大注，交给后面的贵注/止损逻辑处理。
      // （客服 2026-12-12：沈子川 7♦8♦10♦ 三张 8.16 靠「主牌便宜跟」跟到 1960）
      const flat3Cheap = Number(ctx.handCount) === 3
        && Math.floor(bestHeadFen(ctx.hand, ctx.opts || {})) < 9;
      if (!flat3Cheap) {
        const c = callAction();
        if (c) {
          if (smallBet && aggressive && canRaise && Math.random() < 0.12) {
            return Object.assign(raise(), { note: '主牌小反招' });
          }
          return Object.assign(c, { note: '主牌便宜跟' });
        }
      }
      // 没有「跟」档时才只能加；但如果对面已经亮出比我们大的成牌（≥10），
      // 加注就是送钱，宁可休/丢。
      // （客服 2026-12-11：德高望重 板五九 9.68 对天杠 11，被这条硬加）
      const visMain = maxVisibleOpponentFen(ctx);
      if (canRaise && !(visMain >= 10 && visMain > Number(hand.tier))) {
        return Object.assign(raise(), { note: '主牌无跟只能加' });
      }
    }

    if (hand.strong) {
      // 8 人桌一家喊钱，天红杠以上（对子/天杠以上）允许反加。
      if (playersStart >= 8 && canRaise && canReraiseByStature && Math.random() < 0.5) {
        return Object.assign(raise(), { note: '天红杠以上反加' });
      }
      if (smallBet && aggressive && canRaise && canReraiseByStature && Math.random() < 0.3) {
        return Object.assign(raise(), { note: '强牌小反招' });
      }
      const c = callAction();
      if (c) return Object.assign(c, { note: '强牌跟' });
      if (canRaise) return Object.assign(raise(), { note: '强牌无跟加' });
      // 角色只给“敲”时：短码或天杠以上才允许全下；深码 9/10 点不为了反招直接送全下。
      const q = shove();
      if (q && (shortStack || hand.tianGang)) {
        return Object.assign(q, { note: '强牌敲' });
      }
      const p2 = passive();
      if (p2) return Object.assign(p2, { note: '强牌深码不硬敲' });
    }

    // 无主弱牌：贵注不跟；便宜跟注交还模型。
    // 但两张已经是 9 点档成型牌（板五九/和五九/特殊九点，级表里 grade 仍=3 烂牌）时不适用——
    // 它本身有压制力，不该被当"弱牌"。
    // （客服 2026-12-17 第20局：归鹤鸣 5♣+4♠ 板五九 9.68 面对 720 被这条判休）
    const formed9Exp = (function () {
      if (Number(ctx.handCount) > 2) return false;
      const lE = (Array.isArray(ctx.hand) ? ctx.hand : []).filter((c) => Array.isArray(c));
      let bE = 0;
      for (let i = 0; i < lE.length; i += 1) {
        for (let j = i + 1; j < lE.length; j += 1) {
          bE = Math.max(bE, strategy.pairFen(lE[i], lE[j], ctx.opts || {}));
        }
      }
      return Math.floor(bE) >= 9;
    })();
    if (config.callGate && expensive && !formed9Exp && (baseAction === 'gen' || baseAction === 'da' || baseAction === 'qiao')) {
      const p = passive();
      if (p) return Object.assign(p, { note: '弱牌贵注不跟' });
    }
    return null;
  }

  // 没人下注 + 散牌（2 级）+ 模型想大：改休/丢，别主动送钱
  // （客服 2026-12-09：散牌要少买牌，除非芒果接近余额）。
  // 自己是发招人、已经买了牌，面上没人买到比我们大的牌 → 继续发招。
  // 三张阶段对面只露 1 张，只要那张不比我们大，就按“没人买高牌”处理
  // （客服 2026-12-10：洛子霜买 7 点，面上没人买 7/8/9/Q/2，就该继续发招）。
  if (Number(ctx.handCount) === 3 && canRaise && !hand.strong && Number(hand.grade) >= 3) {
    const rawRanks = [];
    for (const item of (Array.isArray(ctx.table) ? ctx.table : [])) {
      const cs = (item && Array.isArray(item.cards) ? item.cards : []);
      for (const c of cs) rawRanks.push(cardRankOf(c));
    }
    const bigOnTable = rawRanks.some((r) => r >= 7 || r === 2); // 7/8/9/Q/2 都算“高牌”
    const myBest3 = bestHeadFen(ctx.hand, ctx.opts || {});
    // 门槛必须 ≥8（成型门）才继续发招。
    // 5~7 点这种「三张还没成型」的牌，第 4 张凑成天杠/地九王纯属运气，
    // 不该拿它当理由继续下注。
    // （客服 2026-12-11：德高 J♠5♠2♥ 三张 7 点、天哥 J♠4♣2♦ 三张 6 点，都在发招）
    if (!bigOnTable && myBest3 >= 8) {
      return { chosen: 'da', target: dynamicTargets[0], note: '面上没人买高牌，继续发招' };
    }
  }
  // 我是这一圈最后一个说话的：只要牌还行（点力 ≥5）就绝不能休——
  // 我一休这圈就结束，好牌白拿（客服 2026-12-10）。
  const isLastToAct = Number(ctx.roundActs || 0) >= Math.max(1, Number(ctx.playersLeft || 1) - 1)
    && call <= 0;
  // 散牌不享受「最后一个说话必发招」（客服口径：散牌基本不发招/不跟）。
  // 但「两张牌阶段且组合不出成型牌（<8点）」时也不发：8♥8♠ 只有 6 点，
  // 最后说话也不该拿它去发招。
  // 三张阶段同样要检查成型：7 点、6 点这种「等着第 4 张凑牌」的，最后说话也别发招。
  // （客服 2026-12-11：德高 J♠5♠2♥ / 天哥 J♠4♣2♦ 靠这条在发招）
  let twoFlatLast = false;
  if (Number(ctx.handCount) <= 3) {
    const l2l = (Array.isArray(ctx.hand) ? ctx.hand : []);
    let b2l = 0;
    for (let a = 0; a < l2l.length; a += 1) {
      for (let b = a + 1; b < l2l.length; b += 1) {
        b2l = Math.max(b2l, strategy.pairFen(l2l[a], l2l[b], ctx.opts || {}));
      }
    }
    twoFlatLast = b2l < 8 && !(l2l.some((c) => Number(c[1]) === 2) && l2l.some((c) => Number(c[1]) === 12));
  }
  if (isLastToAct && Number(hand.tier) >= 5 && Number(hand.grade) >= 3 && !twoFlatLast) {
    // 有加注档才发招；没有档位时不能退化成敲（敲是全下，等于拿小牌梭哈）。
    if (canRaise && dynamicTargets.length > 0) {
      return { chosen: 'da', target: dynamicTargets[0], note: '最后一个说话，不白拿好牌' };
    }
  }
  // 散牌（2 级）一律不主动买牌，带主也一样——只有芒果够大时才去抢
  // （客服 2026-12-10：散牌都可以直接休、再丢；歪招牌型（烂牌 3 级）才可以偶尔买）。
  // 散牌（grade ≤2）：基本不允许发招和跟牌。识别后优先 休/丢：
  // 70% 先休再丢、30% 直接丢；只有高芒果（≥ 一半余额）才允许尝试。
  // （客服 2026-12-10 口径，不再看模型想干什么，直接拦。）
  // 但 grade 只是「头牌权重」判出来的粗档，容易和实际点数脱节：
  //   6♦J♠ = 7 点却被判 2 级散牌、大王+Q♠ = 8 点被判 1 级「其他」、
  //   J♠8♦ = 灯笼九 9 点被判 3 级烂牌。
  // 所以这里再按**实际点数**兜一道：两张组合 ≥6 点就不当散牌处理。
  // （客服 2026-12-11 反复反馈：带主带Q带8、J8=9点的人全在休）
  const twoCardPt = (function () {
    const l = (Array.isArray(ctx.hand) ? ctx.hand : []);
    if (l.length < 2) return 0;
    if (l.length === 2) return Math.floor(strategy.pairFen(l[0], l[1], ctx.opts || {}));
    let b = 0;
    for (let i = 0; i < l.length; i += 1) {
      for (let j = i + 1; j < l.length; j += 1) {
        b = Math.max(b, strategy.pairFen(l[i], l[j], ctx.opts || {}));
      }
    }
    return Math.floor(b);
  })();
  // 带主牌时门槛 4：8♣6♥ 这种 4 点，第四张配 2/8/Q 就能变地杠/天杠。
  // 无主必须成型（≥8）才算有牌力——6♦J♠ 7 点没主，第四张救不回来。
  // （客服 2026-12-11：归鹤鸣 6♥8♣ 4 点带主不该休；陆青雪 6♦J♠ 7 点无主不该发招）
  const scatterFloor = hand.hasMain ? 4 : 8;
  const realScatter = Number(hand.grade) <= 2 && twoCardPt < scatterFloor;
  if (realScatter && !hand.strong) {
    const mangNow = num(ctx.mangAmount, 0);
    if (!(mangNow > 0 && money > 0 && mangNow >= 0.5 * money)) {
      // 70% 先休（下一圈再丢），30% 直接丢。
      if (Math.random() < 0.7 && legal.xiu) {
        return { chosen: 'xiu', target: null, note: '散牌先休后丢' };
      }
      if (legal.diu) return { chosen: 'diu', target: null, note: '散牌直接丢' };
      const ps = passive();
      if (ps) return Object.assign(ps, { note: '散牌不跟' });
    }
  }
  // 没人下注时的“慢打”：强牌偶尔先过，让对手以为我们牌小
  // （客服 2026-12-09：一加注对手就丢，赢不到钱；真人有时会先休）。
  // 对子（牌级 ≥6）不慢打：别人都休过来了就该发招，不能自己也跟着休
  // （客服 2026-12-10：对子尾家休了，该发招）。
  const isPairHand = Number(hand.grade) >= 6;
  if (canRaise && hand.strong && legal.xiu && !isPairHand && Math.random() < 0.25) {
    return { chosen: 'xiu', target: null, note: '强牌慢打，先休' };
  }
  // 没人下注：九点以上（含天官九）对面都休过来时，继续发招压底皮。
  // 但 medium 只按 grade 判，会和实际点数脱节（2♦Q♦J♠ grade 5 但只有 4 点）。
  // 这里要求实际点数 ≥8（成型）才发。
  // （客服 2026-12-11：天哥 2♦Q♦J♠ 三张只有 4 点，靠 medium 在发招）
  const nineRaiseOk = Number(hand.tier) >= 8;
  if ((hand.medium || hand.tier >= 9) && canRaise && nineRaiseOk
    && (baseAction === 'xiu' || baseAction === 'diu')) {
    if (Math.random() < 0.75) {
      return { chosen: 'da', target: dynamicTargets[0], note: '九点发招' };
    }
  }
  // 没人下注，但只有两张小牌且无主牌：不主动发招（客服 2026-12-08：4+8 还在大）。
  // 没人下注、芒果池很大（≥300）：一般牌型以上要主动发招抢芒果，
  // 不能因为“可喊牌型这手不喊”的随机收着打把大芒果让掉。
  const mangPool = num(ctx.mangAmount, 0);
  // 大芒果：常规看“≥15 个底皮”；如果对手余额都很短（≤15 倍芒果），
  // 8 个底皮以上就可以抢（客服 2026-12-08：芒果 280、对面只剩 1000，Q+6 该抢）。
  const minOpp = num(ctx.minOppMoney, 0);
  const shortOpp = minOpp > 0 && mangPool > 0 && minOpp <= 15 * mangPool;
  const bigMango = mangPool >= 15 * unit || (shortOpp && mangPool >= 8 * unit);
  // 只有一般牌型以上才抢芒果；8 点这种烂牌（8+10）不要主动喊 1440
  // （客服 2026-12-08：月色 18 点不该喊钱）。
  const hugeMango2 = mangPool >= 50 * unit;
  if (hugeMango2 && hand.hasMain && (canRaise || legal.qiao) && money > 0 && twoCardFormed) {
    if (legal.qiao) return { chosen: 'qiao', target: allIn, note: '超大芒果，有主全下抢' };
    return { chosen: 'da', target: allIn, note: '超大芒果，有主推全下抢' };
  }
  if (money > 0 && mangPool > money && hand.hasMain && (canRaise || legal.qiao) && twoCardFormed) {
    if (legal.qiao) return { chosen: 'qiao', target: allIn, note: '芒果大于余额，全下抢' };
    return { chosen: 'da', target: allIn, note: '芒果大于余额，加到全下' };
  }
  // 散牌 + 带主：只有芒果接近自己余额（≥50%）时才小概率去抢
  // （客服 2026-12-09：散牌除非芒果与啵啵差不多，才触发概率去抢）。
  if (canRaise && Number(hand.grade) <= 2 && mangPool > 0
    && money > 0 && mangPool >= 0.5 * money && Math.random() < 0.3) {
    return { chosen: 'da', target: dynamicTargets[0], note: '散牌芒果接近余额，偶尔抢' };
  }
  // 有主牌且芒果占自己余额一半以上：必须去抢，不许休（哪怕只能敲）
  const mangHalfStack = mangPool > 0 && money > 0 && mangPool >= 0.5 * money && mangPool >= 15 * unit;
  if (mangHalfStack && hand.hasMain) {
    if (canRaise) return { chosen: 'da', target: dynamicTargets[0], note: '有主抢芒果发招' };
    if (legal.qiao) return { chosen: 'qiao', target: allIn, note: '有主抢芒果敲' };
  }
  // 两张牌阶段：组合不出成型牌（最好一门 <8）时，「大芒果发招」也要收手——
  // 芒果只有 200（1 个底皮级别）时更没必要拿 3 点的牌去发。
  // （客服 2026-12-11：欲望失宠 8♥8♠、2♦J♠ 这类都在发招）
  (function () {}());
  // 三张阶段同样：7 点、6 点这种没成型的，大芒果也别拿去发招。
  // （客服 2026-12-11：德高 J♠5♠2♥、天哥 J♠4♣2♦ 靠「大芒果发招」在下注）
  let twoFlatMango = false;
  if (Number(ctx.handCount) <= 3) {
    const l2g = (Array.isArray(ctx.hand) ? ctx.hand : []);
    let b2g = 0;
    for (let a = 0; a < l2g.length; a += 1) {
      for (let b = a + 1; b < l2g.length; b += 1) {
        b2g = Math.max(b2g, strategy.pairFen(l2g[a], l2g[b], ctx.opts || {}));
      }
    }
    twoFlatMango = b2g < 8 && !(l2g.some((c) => Number(c[1]) === 2) && l2g.some((c) => Number(c[1]) === 12));
  }
  if (bigMango && canRaise && hand.grade >= 4 && !hand.trashGrade && !twoFlatMango) {
    return { chosen: 'da', target: dynamicTargets[0], note: '大芒果发招' };
  }
  // 没人下注：带主牌且牌力 ≥5，可以主动发招吃底皮芒果（客服：2+4 带主要发招）。
  // 带天牌 Q、桌上人少（≤3）：天牌就主动发招，别跟着休
  // （客服 2026-12-09：深沉 买天牌要发招，人少更要主动）。
  // 但三张/四张没成型（<8）时不适用——Q 只是主牌，凑不出组合照样是烂牌。
  // （客服 2026-12-11：天哥 2♦Q♦J♠ 三张只有 4 点，靠「天牌人少发招」在下注）
  const fewPlayers = Math.max(0, num(ctx.playersLeft, 0)) > 0 && num(ctx.playersLeft, 0) <= 3;
  const qRaiseOk = Number(ctx.handCount) <= 2
    || Math.floor(bestHeadFen(ctx.hand, ctx.opts || {})) >= 8;
  if (hand.hasMain && canRaise && stats && stats.has_q && fewPlayers && qRaiseOk) {
    return { chosen: 'da', target: dynamicTargets[0], note: '天牌人少发招' };
  }
  // 桌上有芒果、手里有主牌：直接发招吃芒果，不再被“可喊牌型这手不喊”的随机收回
  // （客服多次反馈：有主不发招吃芒果）。
  // 有主牌（2/8/Q）就发招吃芒果/吃底皮：不再看点数和芒果金额，
  // 客服 2026-12-09 反复反馈「有主不发招」。
  // 双刀：手里同时有 2 和 Q，很容易裂变成天杠/地杠这种大牌，一律按好牌发招
  // （客服 2026-12-09：陆青雪 2♦+Q，这种牌得发招）。
  // 但三张阶段双刀如果只有 4 点（2♦Q♦J♠），第 4 张也常救不回来，不该无条件发。
  // （客服 2026-12-11：天哥 2♦Q♦J♠ 三张 4 点靠这条在下注）
  const hasTwo = (ctx.hand || []).some((c) => Array.isArray(c) && Number(c[1]) === 2);
  const hasQueen = (ctx.hand || []).some((c) => Array.isArray(c) && Number(c[1]) === 12);
  const dblRaiseOk = Number(ctx.handCount) <= 2
    || Math.floor(bestHeadFen(ctx.hand, ctx.opts || {})) >= 8;
  if (canRaise && hasTwo && hasQueen && dblRaiseOk) {
    return { chosen: 'da', target: dynamicTargets[0], note: '双刀发招（2+Q）' };
  }
  // 有主牌也先看外面：别人买出来的牌比我们最大门还大，就过和，别白送
  // （客服 2026-12-09：面上有 8、有 7，九和杠都吃不过，不该发招）。
  // 散牌（2 级）就算带主也不主动发招：6+8 这种“带个 8 的烂牌”不该和真带主牌一样待遇
  // （客服 2026-12-09：散牌要少买牌，带主的才多去）。
  if (canRaise && hand.hasMain) {
    const visMain = maxVisibleOpponentFen(ctx);
    const headMain = bestHeadFen(ctx.hand, ctx.opts || {});
    const visSingle = maxVisibleSingleNum(ctx);
    // 自己已经是地杠/九王/天杠档（≥10 点）时不受“外面更大就过和”限制
    // （客服 2026-12-09：深沉 地九王 也休了，这种必须发招）。
    // 门槛 <8：9 点档（天关九 9.95）算成型，不该被判「外面更大就过和」。
    if (headMain < 8
      && ((visMain > 0 && visMain >= headMain) || (visSingle >= 8 && headMain <= visSingle))) {
      const pw = passive();
      if (pw) return Object.assign(pw, { note: '外面比我们大，有主也过和' });
    }
    // 两张牌阶段：组合不出成型牌时带主要不要发招？
    //   门槛分两档（客服 2026-12-11 反复强调「有主、不用花钱、休」不能出现无数次）：
    //     最好门 ≥6 点：直接发招（主牌还有很大变化空间，不花钱不试白不试）
    //     最好门 <6 点：才拦（8♥8♠ 这种 6 点但异色不算对子的除外，见下）
    //   8♥8♠ 颜色不同只有 6 点不是对子，靠「带 8」发招是送钱 —— 那种仍要拦。
    // 两张：门槛 6 点（主牌变化空间大，不花钱就试）
    // 三张：门槛 8 点（前 3 张就该定型，7 点以下凑第 4 张是运气）
    let twoFlatMain = false;
    if (Number(ctx.handCount) >= 1) {
      const l2m = (Array.isArray(ctx.hand) ? ctx.hand : []);
      let b2m = 0;
      for (let a = 0; a < l2m.length; a += 1) {
        for (let b = a + 1; b < l2m.length; b += 1) {
          b2m = Math.max(b2m, strategy.pairFen(l2m[a], l2m[b], ctx.opts || {}));
        }
      }
      // 双刀豁免只对两张：两张 2+Q 第 3 张容易裂变；
      // 三张 2♦Q♦J♠ 只有 4 点，第 4 张也常救不回来，不豁免。
      const isShuangDao = Number(ctx.handCount) <= 2
        && l2m.some((c) => Number(c[1]) === 2) && l2m.some((c) => Number(c[1]) === 12);
      // 异色同点（如 8♥8♠）：6 点但不算对子，不当成型牌
      const sameNumDiffColor = l2m.length === 2
        && Number(l2m[0][1]) === Number(l2m[1][1])
        && l2m[0][0] !== l2m[1][0];
      // 两张阶段：带主 4 点就够（8→地杠/天杠 有裂变空间）；
      // 无主必须 8（成型）。三张一律 8。
      // （客服 2026-12-11：归鹤鸣 6♥8♣ 4点带主该发；陆青雪 6♦J♠ 7点无主不该发）
      // 两张：带主 4 / 无主 8；三张、四张一律 8（必须成型）
      const hcM = Number(ctx.handCount);
      // 含天牌 Q 时（两张阶段）0 点也发：Q 是主牌里变化空间最大的
      // （配 8=天杠、配 9=天九王、配任意=7~2 点牌），不花钱就该喊一手。
      // （客服 2026-12-12：陆野竹 10♠Q♥ 两张 2 点含天牌，却因「没成型」被判休）
      const hasQ2 = (Array.isArray(ctx.hand) ? ctx.hand : []).some((c) => Number(c && c[1]) === 12);
      let baseThreshold = hcM <= 2 ? (hand.hasMain ? 4 : 8) : 8;
      if (hcM <= 2 && hasQ2) baseThreshold = 0;
      // 但「带主就 4 点可喊」不适用于烂牌/散牌：6+8(4点)、7+8(5点)、8+9(7点)
      // 在分级表里都是散牌/烂牌，主动喊只会送钱。
      // （客服 2026-12-13：'很多烂牌喊钱，主丢了的牌型，为啥还有，很多次了'）
      // Q/2 开头的（一般牌型/一般好牌 grade>=4）不受影响，照常喊。
      if (hcM <= 2 && Number(hand.grade) <= 3 && Math.floor(b2m) < 8) baseThreshold = 8;
      const flatThreshold = sameNumDiffColor ? 8 : baseThreshold;
      twoFlatMain = Math.floor(b2m) < flatThreshold && !isShuangDao;
    }
    if (twoFlatMain) {
      const pf2 = passive();
      if (pf2) return Object.assign(pf2, { note: '两张没成型，带主也不发招' });
    }
    return { chosen: 'da', target: dynamicTargets[0], note: '有主发招' };
  }
  if (hand.hasMain && hand.tier >= 5 && canRaise && (baseAction === 'xiu' || baseAction === 'diu')) {
    // 带主牌且 8 点以上（Q+6、2+8 这类）：发招概率提高，别老是休
    // 带主牌且 8 点以上（地杠/9 点那种）：没人下注就直接发招，不再随机
    const chance = hand.tier >= 8 ? 1 : (0.35 + aggression * 0.35);
    if (Math.random() < chance) {
      return { chosen: 'da', target: dynamicTargets[0], note: '带主发招' };
    }
  }
  // 没人下注：强牌（对子/杠以上）直接发招，别跟着休
  // （客服 2026-12-09：欲望失宠 对 10，全桌休，对子不该休）。
  if (canRaise && hand.strong) {
    // 慢打：强牌偶尔先休，让对手以为我们牌小，把他留在底池里
    // （客服 2026-12-09：一加注对手就丢，赢不到钱；真人有时先过）。
    if (legal.xiu && Number(hand.grade) < 6 && Math.random() < 0.25) {
      return { chosen: 'xiu', target: null, note: '强牌慢打，先休' };
    }
    return { chosen: 'da', target: dynamicTargets[0], note: '强牌发招' };
  }
  // 没人下注：客服允许的“可喊”牌型（49/59/48/58/18/19/J8/带主）可以主动小注。
  // 但不是每手都喊：按性格给概率，模型想喊时也允许一定比例收着打，避免机械。
  if (shoutHand && !hand.strong && !hand.tianGang && canRaise) {
    if (baseAction === 'da') {
      // 8 点以上（Q+6、2+8 这类）模型想喊就别再随机收着打
      const keep = hand.tier >= 8 ? 1 : (0.45 + aggression * 0.35);
      if (Math.random() >= keep) {
        const p = passive();
        if (p) return Object.assign(p, { note: '可喊牌型这手不喊' });
      }
      return { chosen: 'da', target: dynamicTargets[0], note: '可喊牌型主动喊' };
    }
    if (baseAction === 'xiu' || baseAction === 'diu') {
      const chance = 0.15 + aggression * 0.25;
      if (Math.random() < chance) {
        return { chosen: 'da', target: dynamicTargets[0], note: '可喊牌型主动喊' };
      }
    }
  }
  // 没人下注：天杠以上主动发招；强牌/主牌只做低概率试探，不强行。
  if (hand.tianGang && (baseAction === 'xiu' || baseAction === 'diu')) {
    if (canRaise) return Object.assign(raise(), { note: '天杠主动发招' });
    const c = callAction();
    if (c) return Object.assign(c, { note: '天杠只能跟' });
  }
  if (hand.strong && (baseAction === 'xiu' || baseAction === 'diu') && canRaise && Math.random() < 0.5) {
    return Object.assign(raise(), { note: '强牌主动发招' });
  }
  if (hand.mainOnly && aggressive && (baseAction === 'xiu' || baseAction === 'diu') && canRaise && Math.random() < 0.2) {
    return Object.assign(raise(), { note: '主牌试探' });
  }
  return null;
}

module.exports = {
  init,
  loadEnvFile,
  setPersonality,
  aggression: () => config.aggression,
  decide,
};
