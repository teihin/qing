// 离线批量模拟：随机生成合法局面，跑 strategy + policy，统计动作分布与规则命中。
// 用途：改规则后秒级回归，不用等线上样本。
const strategy = require('./strategy');
const policy = require('./policy');

const MODEL = process.env.XUAN_POLICY_MODEL_PATH
  || require('path').join(__dirname, 'models', 'human_policy_v7.json');

policy.init({
  mode: 'amount', persona: 1, weakBetMinFen: 7, modelPath: MODEL,
  logger: () => {}, counterRaise: true, counterSmallUnits: 1.5, counterMinTier: 11,
  mainShoveChance: 0.1, callGate: true, callGateUnits: 1.5, callGateStackRatio: 0.5,
  gambleMinUnits: 3, gambleMaxStackRatio: 0.35, gambleChance: 0.2, mangoEnabled: true,
  mangoBase: 1000, mangoMainMultiplier: 1.5, mangoXiuBase: 320, mangoCouBase: 240,
  mangoTrashLimit: 320, mangoTrashStackMax: 600, aggression: 0.5,
});

let seed = Number(process.env.SEED || 20261210);
function rnd() { seed = (seed * 1103515245 + 12345) & 0x7fffffff; return seed / 0x7fffffff; }
function pick(arr) { return arr[Math.floor(rnd() * arr.length)]; }

const SUITS = [0, 1, 2, 3];
const ROLE_BETS = ['丢休敲大不不', '丢休敲大跟滚', '丢不敲大跟滚', '丢不敲不不不', '丢休敲不不不', '丢不敲不跟不'];

function randomHand(n) {
  const used = {};
  const out = [];
  while (out.length < n) {
    const suit = pick(SUITS);
    const num = 1 + Math.floor(rnd() * 13);
    const key = suit + ':' + num;
    if (used[key]) continue;
    used[key] = 1;
    out.push([suit, num]);
  }
  return out;
}

function runCase() {
  const handCount = pick([2, 2, 2, 3, 3, 4]);
  const hand = randomHand(handCount);
  const unit = pick([1, 1, 20, 20, 20, 50]);
  const players = pick([2, 2, 3, 4, 5, 6]);
  const money = Math.max(unit * 2, Math.round(rnd() * 60) * unit);
  const myBet = Math.round(rnd() * 12) * unit;
  const call = pick([0, 0, unit, unit, unit * 2, unit * 5, unit * 10, unit * 20]);
  const tableBet = myBet + call;
  const table = [];
  const others = Math.min(players - 1, 3);
  for (let i = 0; i < others; i += 1) {
    if (rnd() < 0.5) continue;
    table.push({ seat: i + 1, cards: randomHand(Math.min(handCount, 2)), bet: Math.round(rnd() * 8) * unit, money });
  }
  const ctx = {
    hand, handCount, role: pick(ROLE_BETS), weakBetMinFen: 7,
    roomSetting: '底皮' + unit + '/' + unit * 2, money, minBuyin: unit * 10,
    playersStart: players, playersLeft: players, foldsSoFar: 0,
    ownActionCount: Math.round(rnd() * 2), ownLastAction: pick(['none', '大', '敲', '跟']),
    seat: 1, roundNumber: 10, hour: 12, weekday: 4, isBanker: 0, intent: 'neutral',
    genScore: call, tableBet, myBet, beicount: tableBet,
    mangAmount: Math.round(rnd() * 20) * unit, mangTimes: Math.round(rnd() * 2),
    minOppMoney: money, raiserMoney: money, raiserRaises: Math.round(rnd() * 3),
    betUnits: [call || unit, (call || unit) * 2], beiShuMax: call, table,
  };
  let decision;
  try {
    decision = policy.decide(ctx, strategy.decide(ctx));
  } catch (error) {
    return { action: 'ERROR', note: error.message, ctx };
  }
  return { action: decision.action, amount: decision.amount, note: decision.reason, ctx };
}

const N = Number(process.env.N || 3000);
const actions = {};
const notes = {};
const problems = [];
for (let i = 0; i < N; i += 1) {
  const r = runCase();
  actions[r.action] = (actions[r.action] || 0) + 1;
  const tag = String(r.note || '').split('；').filter(Boolean).pop() || '-';
  notes[tag] = (notes[tag] || 0) + 1;
  if (r.action === 'ERROR') problems.push(r);
  // 违规检测：有能力跟却在没人下注时弃牌、跟 0 却敲、金额超过余额等
  const c = r.ctx;
  if (r.action === 'da' && Number(r.amount) > c.money + c.myBet) problems.push(r);
  if (r.action === 'gen' && c.call === 0) problems.push(r);
}
console.log('样本', N, '动作分布', actions);
const top = Object.entries(notes).sort((a, b) => b[1] - a[1]).slice(0, 12);
console.log('规则命中 Top12:');
top.forEach(([k, v]) => console.log('  ' + String(v).padStart(5) + '  ' + k.slice(0, 40)));
console.log('可疑样本', problems.length);
problems.slice(0, 5).forEach((r) => console.log('  !', r.action, r.amount, String(r.note).slice(-40)));
