'use strict';

// 出牌策略：移植自老自动化客户端（AutoPlayer.ts / DrhNameManager.ts / AutoTool.ts）。
// 两件事：
//   1) 输赢控制：按「时间范围内的累计净分 vs 目标」决定这一局该赢、该输还是按常规打；
//   2) 出牌决策：按角色可用动作（跟/大/休/敲/丢/扯）和底皮档位选出具体操作。
// 所有判断都返回带 reason 的结构，方便客户端把「为什么这么打」写进日志。

// 牌型表与 assets/resources/other/nameconfig.txt 完全一致（按牌对映射牌型名）。
const NAME_CONFIG = [
  // 丁皇 = 大王 + 红3。红3 包含方块3(03)与红桃3(23)两种（客服 2026-12-13 确认：方块3+大王 也是丁皇）。
  '丁皇|41:23 41:03 42:23 42:03',
  '天对|212:012',
  '地对|22:02',
  '人对|28:08',
  '和对|24:04',
  '梅十对|310:110',
  '板凳对|34:14',
  '长三对|36:16',
  // 虎头对 = J + J（客服分级表「六、好牌（红对子）④J+J」**不分颜色**）。
  // 之前只登记了黑桃J+梅花J，导致 J♠+J♥、J♥+J♦ 这些跨色组合只算 2 点，
  // 拆牌时认不出对子就把成型的 15 拆掉了（客服 2026-12-13：陆野竹 8J6J 该扯对子）。
  '虎头对|311:111 311:211 311:011 111:211 111:011 211:011',
  '苕十对|210:010',
  '猫猫对|26:06',
  '膏药对|27:07',
  '黑九对|39:19 29:39',
  '黑八对|38:18',
  '黑七对|37:17',
  '黑五对|35:15 25:35',
  // 天九王（天王）= Q + 9点（文档第 19 行「Q + 9点」）
  //  Q 不限颜色，9 也不限花色：3/1/2/0 都是 9
  '天九王|212:39 212:19 212:29 212:09 012:39 012:19 012:29 012:09 312:39 312:19 312:29 312:09 112:39 112:19 112:29 112:09',
  // 地九王（地王）= 2 + 9点（文档第 20 行「红桃2 + 9点」），2 不限颜色
  '地九王|22:39 22:19 22:29 22:09 02:39 02:19 02:29 02:09 32:39 32:19 32:29 32:09 12:39 12:19 12:29 12:09',
  // 天杠 = Q + 8 点牌（文档第 25 行：Q + 8点，Q 不限颜色）
  '天杠|212:38 212:28 212:18 212:08 012:38 012:28 012:18 012:08 312:38 312:28 312:18 312:08 112:38 112:28 112:18 112:08',
  // 地杠 = 方块2 + 8 点牌（文档第 26 行），但实战里任意 2 都可配 8
  '地杠|22:38 22:28 22:18 22:08 02:38 02:28 02:18 02:08 32:38 32:28 32:18 32:08 12:38 12:28 12:18 12:08',
  // 天关九 = Q + 7 点（文档第 13 行），成 9 点但牌型独立
  '天关九|212:37 212:17 212:27 212:07 012:37 012:17 012:27 012:07 312:37 312:17 312:27 312:07 112:37 112:17 112:27 112:07',
  // 地关九 = 红桃2 + 黑桃7（文档第 14 行），成 9 点
  '地关九|22:37 22:17 02:37 02:17 32:37 32:17 12:37 12:17',
];

const NAME_FEN = {
  丁皇: 21, 天对: 20, 地对: 19, 人对: 18, 和对: 17,
  梅十对: 16, 板凳对: 16, 长三对: 16, 虎头对: 15, 苕十对: 15, 猫猫对: 15, 膏药对: 15,
  黑九对: 14, 黑八对: 14, 黑七对: 14, 黑五对: 14,
  天九王: 13, 地九王: 12, 天杠: 11, 地杠: 10,
  // 天关九/地关九 是 9 点档（靠 SPECIAL_NINE_RANK 在 9 点内排最前）
  天关九: 9, 地关九: 9,
  灯笼九: 9, 和五九: 9, 梅十九: 9, 板五九: 9, 丁长九: 9, 乌龙九: 9, 茄十九: 9, 丁猫九: 9,
  '9点': 9, '8点': 8, '7点': 7, '6点': 6, '5点': 5, '4点': 4, '3点': 3, '2点': 2, '1点': 1, '0点': 0,
};

// 单牌分：键是「花色+点数」拼接（如 2 花色 12 点 → "212"），与游戏内映射一致。
const SINGLE_FEN = {
  '41': 1, '46': 1,
  '212': 8, '012': 8,
  '22': 7, '02': 7,
  '28': 6, '08': 6,
  '24': 5, '04': 5,
  '34': 4, '14': 4, '310': 4, '110': 4, '36': 4, '16': 4,
  '27': 3, '07': 3, '210': 3, '010': 3, '311': 3, '111': 3, '26': 3, '06': 3,
  '39': 2, '19': 2, '29': 2, '38': 2, '18': 2, '37': 2, '17': 2, '35': 2, '15': 2, '25': 2,
  '23': 0,
};


// 特殊九点（文档「特殊九点系列」）：同为 9 点，但按牌型名有先后。
// 分值只在小数位上加，保证仍在 9 点档内（9.x < 天杠 10）。
// 取值区间 0.5~0.9：普通 9 点最高只有 9.20，所以特殊九点一定排在普通 9 点前面，
// 又都低于天杠（10），不破坏大档位。
const SPECIAL_NINE_RANK = {
  // 天关九/地关九 是「王杠关系列」（文档第 13/14 条），排在特殊九点之前，
  // 所以给它们 0.95/0.93，高于所有特殊九点（灯笼九 0.90 起）。
  天关九: 0.95, // Q + 7点
  地关九: 0.93, // 红2 + 黑7
  灯笼九: 0.90, // 红8 + J
  和五九: 0.80, // 红4 + 5
  梅十九: 0.70, // 黑10 + 9
  板五九: 0.68,
  丁长九: 0.66,
  乌龙九: 0.60, // J + 黑8
  茄十九: 0.58,
  丁猫九: 0.56,
};

// 特殊九点的牌对（与文档一致）：用于 pairName 里补充命名。
const SPECIAL_NINE_PAIRS = [
  '灯笼九|28:311 08:311',
  '和五九|24:35 04:35 24:15 04:15',
  '梅十九|310:39 110:39 310:19 110:19',
  '板五九|34:35 14:35 34:15 14:15',
  '丁长九|36:23 16:23',
  '乌龙九|311:38 111:38',
  '茄十九|210:39 010:39',
  '丁猫九|26:23 06:23',
];

for (const line of SPECIAL_NINE_PAIRS) NAME_CONFIG.push(line);
const NAME_MAP = new Map();
for (const line of NAME_CONFIG) {
  const [name, pairs] = line.split('|');
  for (const pair of pairs.split(' ')) {
    const key = pair.trim();
    if (key && !NAME_MAP.has(key)) NAME_MAP.set(key, name);
  }
}

// 策略默认值：后台「策略中心」没配的项一律走这里。所有可调数值都以这里为准，
// 业务代码里不再出现魔法数字。
const DEFAULT_TUNING = {
  // 三档底皮的安全线（老客户端口径：1P / 2P / 5P）
  tiers: {
    1: { minG: 8, safeGen: 50, noAddGenMin: 3 },
    2: { minG: 15, safeGen: 100, noAddGenMin: 5 },
    5: { minG: 22, safeGen: 150, noAddGenMin: 10 },
  },
  // 牌力判断
  bigPairFen: 9,       // 牌型分 ≥ 该值算「够大」
  weakLowFen: 7,       // 小门 ≤ 该值改扯大大
  protectPairFen: 10,  // 最后一圈：任一门 ≥ 该值不硬丢
  protectBothFen: 8,   // 最后一圈：两门都 ≥ 该值不硬丢
  weakBetMinFen: 7,    // 牌型分 ≤ 该值且无对子/2/8/Q 时不主动下注
  // 输赢控制
  deadbandRatio: 0.2,  // 目标死区 = |目标| × 该比例（不小于最低带入）
  winStreakPause: 3,   // 连赢该局数后本局不主动争赢
  addMoreChance: 0.34, // 已超目标时主动加注的概率
  // 休芒保护：本局已经休过很多次，手上又有强牌时别再休
  xiuMangProtectEnabled: true,
  xiuMangCountMin: 5,        // 命中条件：当局休芒次数 >= 该值（默认 > 4）
  xiuMangPairFenMin: 9,      // 两张牌牌型分 >= 该值也算强牌
  stayWhenLastWinner: true,  // 本局赢且房里只剩自己：不续入不换桌，等房间解散
  // 出牌节奏
  actionDelayMinMs: 1200,
  actionDelayMaxMs: 2500,
  decideTimeoutMs: 8500,
};

function mergeTuning(input) {
  const base = DEFAULT_TUNING;
  const source = input || {};
  const tiers = source.tiers || {};
  const pick = (value, fallback) => (typeof value === 'number' && Number.isFinite(value) ? value : fallback);
  const tier = (key) => ({
    minG: pick(tiers[key] && tiers[key].minG, base.tiers[key].minG),
    safeGen: pick(tiers[key] && tiers[key].safeGen, base.tiers[key].safeGen),
    noAddGenMin: pick(tiers[key] && tiers[key].noAddGenMin, base.tiers[key].noAddGenMin),
  });
  return {
    tiers: { 1: tier(1), 2: tier(2), 5: tier(5) },
    xiuMangProtectEnabled: source.xiuMangProtectEnabled === undefined ? base.xiuMangProtectEnabled : Boolean(source.xiuMangProtectEnabled),
    xiuMangCountMin: pick(source.xiuMangCountMin, base.xiuMangCountMin),
    xiuMangPairFenMin: pick(source.xiuMangPairFenMin, base.xiuMangPairFenMin),
    stayWhenLastWinner: source.stayWhenLastWinner === undefined ? base.stayWhenLastWinner : Boolean(source.stayWhenLastWinner),
    bigPairFen: pick(source.bigPairFen, base.bigPairFen),
    weakLowFen: pick(source.weakLowFen, base.weakLowFen),
    protectPairFen: pick(source.protectPairFen, base.protectPairFen),
    protectBothFen: pick(source.protectBothFen, base.protectBothFen),
    weakBetMinFen: pick(source.weakBetMinFen, base.weakBetMinFen),
    deadbandRatio: pick(source.deadbandRatio, base.deadbandRatio),
    winStreakPause: pick(source.winStreakPause, base.winStreakPause),
    addMoreChance: pick(source.addMoreChance, base.addMoreChance),
    actionDelayMinMs: pick(source.actionDelayMinMs, base.actionDelayMinMs),
    actionDelayMaxMs: pick(source.actionDelayMaxMs, base.actionDelayMaxMs),
    decideTimeoutMs: pick(source.decideTimeoutMs, base.decideTimeoutMs),
  };
}

// opts 里可能带 tuning（后台策略），没有就用默认值。
function tuningOf(opts) {
  const tunable = opts && opts.tuning;
  return tunable && tunable.tiers ? tunable : mergeTuning(tunable);
}

const TIER_BASE_UNIT = { 1: 1, 2: 2, 5: 5 };

// 阈值都是“底皮 1/2/5 房间”的绝对数；其他底皮按比例缩放，1/2/5/10/20 皮口径才对得上。
function thresholdsOf(roomType, opts, ctx) {
  const tuning = tuningOf(opts);
  const type = Number(roomType) || 1;
  const base = tuning.tiers[type] || tuning.tiers[1];
  const unit = baseUnitIn(String((ctx && ctx.roomSetting) || ''), '');
  const tierUnit = TIER_BASE_UNIT[type] || 1;
  const scale = unit > 0 ? unit / tierUnit : 1;
  if (Math.abs(scale - 1) < 1e-9) return base;
  return {
    minG: Math.round(base.minG * scale),
    safeGen: Math.round(base.safeGen * scale),
    noAddGenMin: Math.round(base.noAddGenMin * scale),
  };
}

function cardKey(card) {
  if (!Array.isArray(card) || card.length < 2) return '';
  return String(card[0]) + String(card[1]);
}

function singleFen(card) {
  const value = SINGLE_FEN[cardKey(card)];
  return value === undefined ? 0 : value;
}

// 花色 4 有两种牌，点数不同（客服 2026-12-11 明确）：
//   [4,1] 大王   = 6 点（文档「Q + 大王 = 天高八」= 2+6=8 就是 6 点）
//   [4,6] 花牌   = 9 点（归鹤鸣 9♠+花牌 截图显示 8 点 → 9+9=18→8）
// 之前统一按 6 点算，花牌少算了 3 点。
function normalizedNum(card) {
  if (card[0] !== 4) return card[1];
  return card[1] === 1 ? 6 : 9; // 大王 6 点；花牌（听用）9 点
}

function fallbackName(left, right) {
  return ((normalizedNum(left) + normalizedNum(right)) % 10) + '点';
}

function pairName(left, right, opts) {
  const direct = NAME_MAP.get(cardKey(left) + ':' + cardKey(right));
  const name = direct || NAME_MAP.get(cardKey(right) + ':' + cardKey(left));
  if (!name) return fallbackName(left, right);
  // 地九王只在开了该玩法的房间里算牌型，否则按点数。
  if (name === '地九王' && opts && opts.roomSetting && !String(opts.roomSetting).includes('地九王')) {
    return fallbackName(left, right);
  }
  return name;
}


// 客服 2026-12-08 给出的两牌牌级（含颜色）：
// 顶级大牌 / 中豹对子 / 红对子 / 黑对子 / 一般好牌 / 一般牌型 / 烂牌 / 散牌。
const GRADE_NAMES = {
  9: '顶级大牌', 8: '中豹对子', 7: '红对子', 6: '黑对子',
  5: '一般好牌', 4: '一般牌型', 3: '烂牌', 2: '散牌', 1: '其他',
};
// 客服 2026-12-08 第二版（含颜色）：8 分红黑，6+红8 / 7+红8 是烂牌，6+黑8 / 7+黑8 只是散牌。
const BAD_SET = new Set([
  '3+6', '3+9', '4+5', '4+9', '5+9', '9+10', '9+11',
]);
const SCATTER_SET = new Set([
  '3+10', '3+11', '3+4', '3+5', '3+7',
  '4+10', '4+11', '4+6', '4+7',
  '5+10', '5+11', '5+3', '5+6', '5+7',
  '6+10', '6+11', '6+7', '6+9',
  '7+10', '7+11', '7+4', '7+5', '7+6', '7+9',
  '9+4', '9+5', '9+6', '9+7',
  '10+3', '10+4', '10+5', '10+6', '10+7', '10+11',
  '11+3', '11+4', '11+5', '11+6', '11+7',
]);
function cardNum(card) { return Number(card && card[1]) || 0; }
function cardSuit(card) { return Number(card && card[0]) || 0; }
function isRedSuit(card) { const s = cardSuit(card); return s === 0 || s === 2; }
function isBlackSuit(card) { const s = cardSuit(card); return s === 1 || s === 3; }
function isBigJoker(card) { return cardSuit(card) === 4 && cardNum(card) === 1; }
function comboKey(a, b) {
  const x = cardNum(a); const y = cardNum(b);
  return String(Math.min(x, y)) + '+' + String(Math.max(x, y));
}
// 8 有红黑两色：3/4/5/9/10/J 与 8 组合不论颜色都是烂牌；
// 6、7 只有红 8 是烂牌，黑 8 只是散牌；异色双 8 是烂牌。
function eightGrade(eightCard, otherNum) {
  if (otherNum === 8) return 3;
  if ([3, 4, 5, 9, 10, 11].includes(otherNum)) return 3;
  if (otherNum === 6 || otherNum === 7) return isRedSuit(eightCard) ? 3 : 2;
  return 0;
}
function handGrade(cards) {
  const list = (Array.isArray(cards) ? cards : []).filter((c) => Array.isArray(c) && cardNum(c) > 0);
  if (list.length < 2) return { grade: 1, name: GRADE_NAMES[1] };
  // 判级要按「最佳组合」：4 张用 bestSplit 的头门，3 张用所有两两组合里最高的那对。
  // （客服 2026-12-11：暮烟 4♠8♦Q♥ 有天杠 11，却因为只看前两张被判成 3 级烂牌）
  let a = list[0]; let b = list[1];
  if (list.length >= 4) {
    const split = bestSplit(list, {});
    if (split && split.maxmax && Array.isArray(split.maxmax.cards) && split.maxmax.cards.length >= 2) {
      a = split.maxmax.cards[0]; b = split.maxmax.cards[1];
    }
  } else if (list.length === 3) {
    let bestFen = -1;
    for (let i = 0; i < 3; i += 1) {
      for (let j = i + 1; j < 3; j += 1) {
        const fen = pairFen(list[i], list[j], {});
        if (fen > bestFen) { bestFen = fen; a = list[i]; b = list[j]; }
      }
    }
  }
  const na = cardNum(a); const nb = cardNum(b);
  // 丁皇：红 3（方块/红桃）+ 大王
  if ((isBigJoker(a) && isRedSuit(b) && nb === 3) || (isBigJoker(b) && isRedSuit(a) && na === 3)) {
    return { grade: 9, name: GRADE_NAMES[9] };
  }
  if (na === nb) {
    const red = isRedSuit(a) && isRedSuit(b);
    const black = isBlackSuit(a) && isBlackSuit(b);
    if (red && [2, 4, 8, 12].includes(na)) return { grade: 9, name: GRADE_NAMES[9] };
    // 中豹对子（8 级）：黑4、黑6、黑10（客服 2026-12-13 分级表）
    if (black && [4, 6, 10].includes(na)) return { grade: 8, name: GRADE_NAMES[8] };
    // 红对子（7 级）：红6、红7、**红10**、J+J（客服 2026-12-13 分级表：苕十对属红对子，不是中豹）
    if (red && na === 10) return { grade: 7, name: GRADE_NAMES[7] };
    if (na === 11) return { grade: 7, name: GRADE_NAMES[7] };
    // 只有牌型表里真实存在的对子才算红对/黑对：
    // 红 J 对、红 10 对、红 5 对等都不在表里（表里红对只有 Q/2/8/4，黑对只有 10/4/6/J/7/5/8/9）。
    // 红对：Q/2/8/4 是顶级；红 6（猫猫）、红 7（膏药）算红对子。
    if (red && [12, 2, 8, 4, 6, 7].includes(na)) return { grade: 7, name: GRADE_NAMES[7] };
    // 黑对子（6 级）：黑5、黑7、黑8、黑9（黑10/黑4/黑6 已在上面判成中豹）
    if (black && [7, 5, 8, 9].includes(na)) return { grade: 6, name: GRADE_NAMES[6] };
    // 表里没有的同色对子：按散牌处理，避免“红 J 对”被当成红对子大牌。
    return na === 8
      ? { grade: 3, name: GRADE_NAMES[3] }
      : { grade: 2, name: GRADE_NAMES[2] };
    // 同数字不同颜色：不是同色对子；8+8 是烂牌，其余双数按散牌。
    return na === 8
      ? { grade: 3, name: GRADE_NAMES[3] }
      : { grade: 2, name: GRADE_NAMES[2] };
  }
  const key = comboKey(a, b);
  const hasQ = na === 12 || nb === 12;
  const has2 = na === 2 || nb === 2;
  const other = hasQ || has2 ? (na === 12 || na === 2 ? nb : na) : 0;
  // 天九王（Q+9）/ 地九王（2+9）是成型九王，必须算强牌，不能当「一般好牌」。
  // （客服 2026-12-11：归鹤鸣 Q♥9♠10♠6♠ 有天九王 13，却被判成 5 级中牌，
  //  对手下注时直接休了）
  const pairLabel = pairName(a, b, {});
  // 天九王13 / 地九王12 / 天杠11 / 地杠10 都是成型大牌，判 7 级（强牌）
  if (pairLabel === '天九王' || pairLabel === '地九王'
    || pairLabel === '天杠' || pairLabel === '地杠') {
    return { grade: 7, name: GRADE_NAMES[7] };
  }
  // 一般好牌：Q+2、2+8（不是杠的）
  if ((hasQ || has2) && [2, 8, 12].includes(other)) {
    return { grade: 5, name: GRADE_NAMES[5] };
  }
  // 一般牌型：Q/2 带 3、4、5、6、7、10、J
  if ((hasQ || has2) && [3, 4, 5, 6, 7, 10, 11].includes(other)) {
    return { grade: 4, name: GRADE_NAMES[4] };
  }
  // 8 的颜色差异
  if (na === 8 || nb === 8) {
    const g = eightGrade(na === 8 ? a : b, na === 8 ? nb : na);
    if (g === 3) return { grade: 3, name: GRADE_NAMES[3] };
    if (g === 2) return { grade: 2, name: GRADE_NAMES[2] };
  }
  if (BAD_SET.has(key)) return { grade: 3, name: GRADE_NAMES[3] };
  if (SCATTER_SET.has(key)) return { grade: 2, name: GRADE_NAMES[2] };
  return { grade: 1, name: GRADE_NAMES[1] };
}


// 同点数时的“头牌强弱”权重：参考 服务器文档整理/牌型.txt 的「各点数组合大小排行榜」。
// 天 > 地 > 人 > 和 > 梅 > 板 > 三 > 斧 > 十 > 猫 > 膏，其余按烂牌最低。
const SUIT_RANK = { 0: 2, 2: 2, 1: 1, 3: 1 }; // 红(0/2) 略高于黑(1/3)，同点时用
function headCardWeight(card) {
  if (!Array.isArray(card)) return 0;
  const num = cardNum(card);
  const red = isRedSuit(card);
  // 权重从高到低：Q(天) 20 > 红2(地) 18 > 红8(人) 16 > 红4(和) 14
  // > 黑10(梅) 12 > 黑4(板) 11 > 黑6(三) 10 > J(斧) 9 > 红10(十) 8
  // > 红6(猫) 7 > 红7(膏) 6 > 其他 1~5
  if (num === 12) return 20;                      // 天（Q）
  if (num === 2 && red) return 18;                // 地（红2）
  if (num === 8 && red) return 16;                // 人（红8）
  if (num === 4 && red) return 14;                // 和（红4）
  if (num === 10 && !red) return 12;              // 梅十（黑10）
  if (num === 4 && !red) return 11;               // 板凳（黑4）
  if (num === 6 && !red) return 10;               // 长三（黑6）
  if (num === 11) return 9;                       // 斧头（J）
  if (num === 10 && red) return 8;                // 苕十（红10）
  if (num === 6 && red) return 7;                 // 猫猫（红6）
  if (num === 7 && red) return 6;                 // 膏药（红7）
  if (num === 2) return 5;                        // 黑2（文档注明“无黑2”，按最低）
  if (num === 8) return 4;                        // 黑8
  if (num === 7) return 3;                        // 黑7
  if (num === 5) return 2;                        // 5 点
  return 1;                                        // 3 点及其他
}

// 一对牌按「主头牌」算强弱：取两张里权重更高的那张。
function pairHeadWeight(left, right) {
  return Math.max(headCardWeight(left), headCardWeight(right));
}


// 日志/说明里显示的牌力：牌型分本身是整数（对子14/杠10/九王13），
// 同点数细分才带小数（8.20）。对外显示一律取整，避免出现 8.16/0.14 这种看不懂的数字。
function fmtFen(v) {
  const n = Number(v);
  if (!Number.isFinite(n)) return String(v);
  return String(Math.floor(n + 1e-9));
}

function pairFen(left, right, opts) {
  const name = pairName(left, right, opts);
  const fen = NAME_FEN[name];
  if (fen === undefined) return 0;
  // 牌型分（杠、对子、九王）本身已经区分大小，直接返回；
  // 只有“同点数的普通牌”才用头牌权重细分，避免破坏原有档位
  // （例如 天杠 11 必须永远大于 8 点的天高八）。
  if (fen > 9) return fen;
  // 特殊九点（灯笼九/和五九/…）在 9 点档内再细分
  const special = SPECIAL_NINE_RANK[name];
  if (fen === 9 && special) return 9 + special;
  return fen + pairHeadWeight(left, right) / 100;
}

function pairScore(pair, opts) {
  return pairFen(pair[0], pair[1], opts) * 10 + Math.max(singleFen(pair[0]), singleFen(pair[1]));
}

// 4 张牌三种拆法里分别取「最大的一门」和「最小的一门」，与老客户端 getMaxMaxScore / getMaxMinScore 同口径。
function bestSplit(cards, opts) {
  if (!Array.isArray(cards) || cards.length < 4) return null;
  const arrangements = [
    [[cards[0], cards[1]], [cards[2], cards[3]]],
    [[cards[0], cards[2]], [cards[1], cards[3]]],
    [[cards[0], cards[3]], [cards[1], cards[2]]],
  ];
  let maxmax = null; // 大大方案：high 门最大（四张取自同一个排列）
  let maxmin = null; // 小大方案：low 门最大（四张同样取自同一个排列）
  for (const [first, second] of arrangements) {
    const s1 = pairScore(first, opts);
    const s2 = pairScore(second, opts);
    const high = s1 >= s2 ? first : second;
    const low = s1 >= s2 ? second : first;
    const highFen = pairFen(high[0], high[1], opts);
    const lowFen = pairFen(low[0], low[1], opts);
    // 关键：四张牌必须来自同一个排列。以前 maxmax 取全局最大 high、maxmin 取全局最大 low，
    // 两者可能来自不同排列 → 拼出来会有牌重复（服务端直接 769 拒掉分牌）。
    const four = [high[0], high[1], low[0], low[1]];
    if (!maxmax || highFen > maxmax.fen) {
      maxmax = { cards: four, fen: highFen, otherFen: lowFen, name: pairName(high[0], high[1], opts) };
    }
    if (!maxmin || lowFen > maxmin.fen) {
      maxmin = { cards: four, fen: lowFen, otherFen: highFen, name: pairName(low[0], low[1], opts) };
    }
  }
  return { maxmax, maxmin };
}

// 前两张手牌是否「够大」：牌型 ≥ 策略里的大牌线，或者单牌里有 8/9/Q/2。
// 手上有没有 2 / 8 / 9 / Q（Q 在牌面里是 12）——芒果规则的前提。
function hasMangCard(cards) {
  const target = [2, 8, 9, 12];
  return (cards || []).some((card) => Array.isArray(card) && target.includes(Number(card[1])));
}

// 休芒保护：休芒次数已经很多，手上又有强牌（含 2/8/Q 或两张牌牌型分够高）→ 不该继续休。
function shouldSkipXiu(cards, opts, xiuMangCount) {
  const tuning = tuningOf(opts);
  if (!tuning.xiuMangProtectEnabled) return false;
  if (Number(xiuMangCount || 0) < tuning.xiuMangCountMin) return false;
  const list = Array.isArray(cards) ? cards : [];
  if (list.length < 2) return false;
  const strongSingles = [2, 8, 12]; // 2 / 8 / Q
  const hasStrong = list.some((card) => Array.isArray(card) && strongSingles.includes(Number(card[1])));
  if (hasStrong) return true;
  return pairFen(list[0], list[1], opts) >= tuning.xiuMangPairFenMin;
}

function handIsBig(cards, opts) {
  if (!Array.isArray(cards) || cards.length < 2) return false;
  // 还有 [0,0] 暗牌（未翻牌）：牌力未知，不能按「大」处理。
  if (cards.some((card) => Number(card && card[1]) === 0)) return false;
  if (pairFen(cards[0], cards[1], opts) >= tuningOf(opts).bigPairFen) return true;
  const big = [8, 9, 12, 2];
  return big.includes(cards[0][1]) || big.includes(cards[1][1]);
}

// 扯牌选择：默认小大；手里有丁皇、小大太小、或别人明牌更大时改扯大大。
// 同点数的拆法，用单张牌强弱做平局判定：红牌优先，其次点数。
function pairStrength(pair) {
  return pair.reduce((sum, card) => {
    const suit = Number(card[0]);
    return sum + ((suit === 0 || suit === 2) ? 100 : 0) + Number(card[1]);
  }, 0);
}

function splitCandidates(cards, opts) {
  const shapes = [
    [[0, 1], [2, 3]],
    [[0, 2], [1, 3]],
    [[0, 3], [1, 2]],
  ];
  return shapes.map((shape) => {
    const a = [cards[shape[0][0]], cards[shape[0][1]]];
    const b = [cards[shape[1][0]], cards[shape[1][1]]];
    const fa = pairFen(a[0], a[1], opts);
    const fb = pairFen(b[0], b[1], opts);
    const hi = Math.max(fa, fb);
    const lo = Math.min(fa, fb);
    const head = fa >= fb ? a : b;
    const tail = fa >= fb ? b : a;
    const headName = pairName(head[0], head[1], opts) || '';
    return {
      hi,
      lo,
      cards: [head[0], head[1], tail[0], tail[1]],
      tailScore: pairStrength(tail),
      headScore: pairStrength(head),
      pairFen: headName.indexOf('对') >= 0 ? hi : 0,
      pairName: headName,
    };
  })
    // 尾门 0 点等于白送一门：只要还有尾门有点数的拆法，就把 0 尾的剔掉
    // （客服 2026-12-09：深沉别扯 9/0，尾门也得有数）。
    // 尾门 0 只在“大门够大（≥10，杠/九王档）”时才允许：
    // Q+9 = 13/0 这种牺牲尾门换天王是合理的（客服 2026-12-09：不羁该扯 Q9）；
    // 而 9/0 这种大门不大又白送一门的，仍然剔掉。
    .filter((item, _, list) => item.lo > 0 || item.hi >= 10
      || list.every((one) => one.lo === 0));
}

// 底皮：优先 ctx.unit，其次房间名里的「底皮20/40」，再退到最小加注档。
function unitOfCtx(ctx) {
  const u = Number(ctx && ctx.unit);
  if (Number.isFinite(u) && u > 0) return u;
  const m = /底皮\s*([0-9]+(?:\.[0-9]+)?)/.exec(String((ctx && ctx.roomSetting) || ''));
  if (m) { const v = Number(m[1]); if (v > 0) return v < 1 ? v * 10 : v; }
  const units = (Array.isArray(ctx && ctx.betUnits) ? ctx.betUnits : []).map(Number).filter((v) => v > 0);
  if (units.length) return Math.min.apply(null, units);
  return 1;
}

// 对手买出来的牌里有 8 / Q / 2 时，他很可能凑成杠/九王（8+天牌=天杠11、8+2=地杠10），
// 这时不能把他"面上那一对"当成他的真实强度。
// （客服 2026-12-12 第10局：不羁的风 面上买 4、8，洛子霜以为他才 2 点就把大门做大成 9/0，
//   实际 8+天牌 = 天杠 11，9 点白搭，应该扯 6/3 让小门也活着）
function opponentBigHint(table) {
  if (!Array.isArray(table)) return 0;
  let hint = 0;
  for (const item of table) {
    const csRaw = item && item.cards;
    if (!Array.isArray(csRaw)) continue;
    const cs = csRaw.filter((c) => Array.isArray(c) && Number(c[1]) > 0).slice(-2);
    for (const card of cs) {
      if (!Array.isArray(card)) continue;
      const n = Number(card[1]);
      if (n === 8) hint = Math.max(hint, 10);       // 8 + 任意主牌 = 杠
      else if (n === 12) hint = Math.max(hint, 11); // Q + 8 = 天杠
      else if (n === 2) hint = Math.max(hint, 10);  // 2 + 8 = 地杠
      else if (n === 10) hint = Math.max(hint, 9);  // 10 + 暗牌 = 最高 9 点（双花十不能当 0 点）
      else if (n === 9) hint = Math.max(hint, 9);   // 9 + 暗牌 = 最高 9 点（单张 9 也不能当没有）
    }
  }
  return hint;
}

// 【硬约束】对手可见牌只有买出来的两张；多于两张一律只取最后两张。
function clampOpponentTable(table) {
  if (!Array.isArray(table)) return [];
  return table.map((item) => {
    if (!item || !Array.isArray(item.cards)) return item;
    const valid = item.cards.filter((c) => Array.isArray(c) && Number(c[1]) > 0);
    if (valid.length <= 2) return item;
    return Object.assign({}, item, { cards: valid.slice(-2) });
  });
}

function chooseSplit(cards, opts, table, threat, bluff, wantBoth) {
  const split = bestSplit(cards, opts);
  if (!split) return { cards: Array.isArray(cards) ? cards.slice(0, 4) : [], reason: '手牌不足 4 张，按原顺序扯' };
  // 抢芒果（两家比牌、芒果大）：目标两门都赢。
  // 但如果手上**根本不存在**两门都压过对面的拆法，就不能盲目“把小门堆大”——
  // 那会把成型的大牌（天九王 13）拆成 6/8 这种平庸牌。
  // （客服 2026-12-10：清欢 9♣7♣Q♥6♥ 该扯 天九王13 + 3，不是 8/6）
  if (wantBoth && Array.isArray(cards) && cards.length >= 4) {
    const cand = splitCandidates(cards, opts);
    if (cand.length > 0) {
      const oppMax = highestOtherPair(table, opts);
      // 没人亮牌时看不到对面，先保证别把成型大牌（≥10 点，天杠以上）拆散，
      // 在这个前提下再尽量把小门做厚。
      const pool = oppMax > 0
        ? cand
        : (cand.some((item) => item.hi >= 10) ? cand.filter((item) => item.hi >= 10) : cand);
      const bothWin = pool.filter((item) => oppMax <= 0 || item.lo > oppMax)
        .sort((a, b) => (b.lo - a.lo) || (b.hi - a.hi) || (b.tailScore - a.tailScore))[0];
      if (bothWin) {
        return { cards: bothWin.cards.slice(0, 4), reason: '抢芒果，两门都赢（' + fmtFen(bothWin.hi) + '/' + fmtFen(bothWin.lo) + '）' };
      }
      // 不存在“两门都赢”的拆法：退回保最大门，别把成型大牌拆散。
      // 但如果没有成型牌（最大门 <10），保最大门只会选到一门强一门弱的 9/6，
      // 应该选「两门都厚」的拆法（客服 2026-12-17 第63局：沈子川 7♠9♣J♣8♣
      // 对洛子霜买出的地关九 9.93，抢芒果时该扯 8/7（7+J 8点 / 8+9 7点），不是 9/6）。
      const hasFormedBoth = cand.some((item) => Math.max(item.hi, item.lo) >= 10);
      if (!hasFormedBoth) {
        const thickBoth = cand.slice().sort((a, b) => (b.lo - a.lo) || (b.hi - a.hi) || (b.tailScore - a.tailScore))[0];
        if (thickBoth) {
          return {
            cards: thickBoth.cards.slice(0, 4),
            reason: '抢芒果两门赢不了，选两门都厚（' + fmtFen(thickBoth.hi) + '/' + fmtFen(thickBoth.lo) + '）',
          };
        }
      }
      const byHead = cand.slice().sort((a, b) => (b.hi - a.hi) || (b.lo - a.lo) || (b.tailScore - a.tailScore))[0];
      if (byHead) {
        return {
          cards: byHead.cards.slice(0, 4),
          reason: '抢芒果但两门赢不了，保最大门（' + fmtFen(byHead.hi) + '/' + fmtFen(byHead.lo) + '）',
        };
      }
    }
  }
  // 【总闸】四张里含成型对子（≥14）时，一律保住这个对子，把剩下两张当尾门。
  // 拆对子只会得到两门平庸牌（7/5 这种），等于白丢一个成型牌；
  // 唯一例外是对面亮出的牌已经 ≥ 对子本身（压不过），那才去拼两门。
  // （客服 2026-12-11：陆青雪 10♠5♠10♣7♣ 梅十对 16 被拆成 7/5）
  if (Array.isArray(cards) && cards.length >= 4) {
    const allP = splitCandidates(cards, opts);
    const pairBest = allP.filter((item) => item.pairFen >= 14)
      .sort((a, b) => (b.pairFen - a.pairFen) || (b.lo - a.lo))[0];
    if (pairBest) {
      const oppNow = highestOtherPair(table, opts);
      // 例外：拆开后**两门都是成型牌（≥10）**时不该保对子——
      // 那种拆法两门都硬，比"对子 + 一门软牌"更能拿皮。
      // （客服 2026-12-13：暮烟 9♠2♥2♦8♠ 拆成 地九王12 / 地杠10，
      //   比保地对19 得到 7/19 更好——7 点那门太软，压不住清欢的 8 点）
      const twoHard = allP.filter((item) => item.pairFen < 14)
        .filter((item) => Math.min(item.hi, item.lo) >= 10)
        .sort((a, b) => (Math.min(b.hi, b.lo) - Math.min(a.hi, a.lo)) || (b.hi - a.hi))[0];
      if (twoHard) {
        return {
          cards: twoHard.cards.slice(0, 4),
          reason: '拆对子换两门成型（' + fmtFen(twoHard.hi) + '/' + fmtFen(twoHard.lo) + '）',
        };
      }
      if (oppNow < pairBest.hi) {
        return {
          cards: pairBest.cards.slice(0, 4),
          reason: '保住对子不拆（' + pairBest.pairName + ' ' + fmtFen(pairBest.hi) + '/' + fmtFen(pairBest.lo) + '）',
        };
      }
    }
  }
  const { maxmax, maxmin } = split;
  // 【成型门兜底】bestSplit 的最大门落在 [10,15)（天杠11/地九王12/天九王13/地杠10）
  // 时，前面的分支都不覆盖，会漏到「默认小大」把成型门拆散。
  // 只有无明牌（other === 0）且两门差距 ≥2 时才兜——有明牌时上面已经处理过。
  // （客服 2026-12-11 第 98 局：陆青雪 6♥Q♥8♥2♥ 该扯 天杠11+8，被拆成 地杠10+8）
  const hasOppVisible = (function () {
    if (!Array.isArray(table)) return false;
    for (const item of table) {
      const cs = item && item.cards;
      if (Array.isArray(cs) && cs.length >= 2) return true;
    }
    return false;
  })();
  if (!hasOppVisible && cards.length >= 4
    && Number(maxmax.fen) >= 10 && Number(maxmax.fen) < 15
    && Number(maxmax.fen) - Number(maxmin.fen) >= 2
    && Array.isArray(maxmax.cards) && maxmax.cards.length >= 4) {
    return {
      cards: maxmax.cards.slice(0, 4),
      reason: '保住成型门（' + fmtFen(maxmax.fen) + '/' + fmtFen(maxmax.otherFen) + '）',
    };
  }
  let useMax = false;
  let reason = '默认小大';
  // 打鸡（自己上一手是大/敲，靠气势装大牌）：必须保最大门，尾门小一点无所谓
  // （客服 2026-12-09：红8+J 这种，8/4 也比 6/7 好）。
  if (bluff && cards.length >= 4) {
    const candsBluff = splitCandidates(cards, opts).sort((a, b) => (b.hi - a.hi) || (b.lo - a.lo)
      || (b.headScore - a.headScore) || (b.tailScore - a.tailScore));
    const headBluff = candsBluff[0];
    // 但「保最大门」只在大门压得住对面时才有意义——
    // 对面亮出的门已经大过我们能做的最大门时，保大门是白保，应该改扯尾：让小门尽量大。
    // （客服 2026-12-12 第3局：豆豆 5♣J♠6♥Q♥ 对深沉 7♥Q♥（天关九9.95），
    //   打成 8/6 两门都不够厚，该扯 7/7 —— 小门 7 > 6，还能卡住他对面 6 点的头门）
    const oppMaxBluff = Math.max(maxVisibleOpponentDoor(table, opts), opponentBigHint(table));
    // 但如果我们的头门本身就是**成型大牌（≥10：地杠/天杠/九王/对子）**，不能改扯尾——
    // 拆成 8/3 这种两门都不够厚，可能双输；保地杠 10/1 至少稳赢一门。
    // （客服 2026-12-17 第36局：陆青雪 2♦8♥J♠10♠ 对归鹤鸣 2♥6♣Q♣6♥（可见 Q♣6♥=8.20，配牌Q提示天杠11），
    //   她上一手 大 2580（打鸡），被这条加「配牌提示 11 ≥ 10」误改成 8/3 双输；
    //   应扯 10+J / 2+8 → 地杠10 / 1点）
    if (headBluff && Number(headBluff.hi) < 10 && oppMaxBluff > 0 && oppMaxBluff >= Number(headBluff.hi)) {
      const tailBluff = candsBluff
        .slice()
        .sort((a, b) => (b.lo - a.lo) || (b.hi - a.hi))[0];
      if (tailBluff && Number(tailBluff.lo) > Number(headBluff.lo)) {
        return {
          cards: tailBluff.cards.slice(0, 4),
          reason: '打鸡但对面头门更大，改扯尾（' + fmtFen(tailBluff.hi) + '/' + fmtFen(tailBluff.lo) + '）',
        };
      }
    }
    if (headBluff) {
      return {
        cards: headBluff.cards.slice(0, 4),
        reason: '打鸡保大（' + fmtFen(headBluff.hi) + '/' + fmtFen(headBluff.lo) + '）',
      };
    }
  }
  let other = highestOtherPair(table, opts);
  // 对手买出来的牌可能只是"配牌"（8/Q/2/10），他的真实门比表面那一对大得多。
  // 算"能赢几门"时按威胁值来，不能按可见对。
  // （客服 2026-12-12：瑞幸面上买双花十=0 点，实际门 8/9；不羁的风按 0 点算出 6/8，
  //   两门全输，应该扯 9/5 卡住他的 8）
  const oppThreat = Math.max(other, opponentBigHint(table));
  // 对手买出来的是"配牌"（8/Q/2/10）时，他的真实门比可见对高得多，后面所有
  // "能赢几门 / 两门都压过" 的判断都按威胁值走，不再按可见对。
  if (oppThreat > other) other = oppThreat;
  // 包牌（卡对面）：对面亮出的点不大、而我们存在“两门都压过它”的拆法时，
  // 就取两门都赢的拆法，不要只保大头（客服 2026-12-10：深沉对摸鱼 J5，
  // 该 6/7 —— 两门都比他的 5 点大，稳赢两门；给 9/4 就白丢一门）。
  // 【正着 / 倒着 主动选择】（客服 2026-12-11）
  // 手里同时有 Q/2 和两张 4/5/6 时，存在两种思路：
  //   正着：Q/2 各带一张 → 两门都 6~7 点，平庸但都不低；
  //   倒着：4/5/6 自成大门（板五九/和五九 9 点）→ 一门硬、一门送掉。
  // 怎么选**按实际能赢几门算**，不靠感觉：
  //   对面强（压过我们两门）→ 倒着，至少保住一门；
  //   对面弱（我们两门都能赢）→ 正着，两门通吃。
  if (cards.length >= 4 && other > 0) {
    const bigOnes = cards.filter((c) => [12, 2].includes(cardNum(c)));
    const smallOnes = cards.filter((c) => [4, 5, 6].includes(cardNum(c)));
    if (bigOnes.length >= 1 && smallOnes.length >= 2) {
      const cands = splitCandidates(cards, opts);
      const isReverse = (item) => {
        const pairA = [item.cards[0], item.cards[1]];
        const pairB = [item.cards[2], item.cards[3]];
        return [pairA, pairB].some((pair) => pair.filter((c) => smallOnes.includes(c)).length === 2)
          && Math.max(item.hi, item.lo) >= 8;
      };
      const wins = (item) => (item.hi > other ? 1 : 0) + (item.lo > other ? 1 : 0);
      const rev = cands.filter(isReverse).sort((a, b) => (wins(b) - wins(a)) || (b.hi - a.hi))[0];
      const fwd = cands.filter((item) => !isReverse(item))
        .sort((a, b) => (wins(b) - wins(a)) || (b.lo - a.lo) || (b.hi - a.hi))[0];
      if (rev && fwd && wins(rev) > wins(fwd)) {
        return {
          cards: rev.cards.slice(0, 4),
          reason: '倒着扯更划算（小点位自成大门 ' + fmtFen(rev.hi) + '/' + fmtFen(rev.lo)
            + '，赢 ' + wins(rev) + ' 门 vs 正着 ' + wins(fwd) + ' 门）',
        };
      }
    }
  }
  // 对面亮出来的那一门非常小（≤5 点）：能读到的信息太少，他的另一门完全可能是 0，
  // 这时把最大的一门做大（保大头），只要另一门不是 0 也能拼一手
  // （客服 2026-12-10：沈子川 对 深沉亮出的 6/4，该扯 9/2，而不是 6/5）。
  // 是否真的看到了对面的牌（有座位且至少 2 张可见）
  let hasVis = false;
  if (Array.isArray(table)) {
    for (const item of table) {
      const cs = item && item.cards;
      if (Array.isArray(cs) && cs.length >= 2) { hasVis = true; break; }
    }
  }
  const bigHint = opponentBigHint(table);
  // 但对手买出来的牌里有 8/Q/2 时，他面上那对不代表真实强度（可能是杠），
  // 这时不再"把大门做大"，改走后面的小门最大逻辑。
  if (hasVis && other <= 5 && cards.length >= 4 && bigHint < 9) {
    // 先看能不能「两门都赢」（包牌）——那是最优，别为了堆大门只赢一门。
    // （客服 2026-12-12：清欢 对 洛子霜可见 7+王=3 点，
    //   5/5 两门都赢，却被「把大门做大」改成 8/2 只赢一门）
    const bothSmall = splitCandidates(cards, opts)
      .filter((item) => item.lo >= other)
      .sort((a, b) => (b.lo - a.lo) || (b.hi - a.hi) || (b.tailScore - a.tailScore))[0];
    if (bothSmall) {
      return {
        cards: bothSmall.cards.slice(0, 4),
        reason: '两门都压得过（' + fmtFen(bothSmall.hi) + '/' + fmtFen(bothSmall.lo) + '），卡住对面 ' + fmtFen(other) + ' 点',
      };
    }
    const headBig = splitCandidates(cards, opts)
      .sort((a, b) => (b.hi - a.hi) || (b.lo - a.lo) || (b.tailScore - a.tailScore))[0];
    if (headBig) {
      return {
        cards: headBig.cards.slice(0, 4),
        reason: '对面亮的小（' + fmtFen(other) + ' 点），把大门做大（' + fmtFen(headBig.hi) + '/' + fmtFen(headBig.lo) + '）',
      };
    }
  }
  if (other > 0 && cards.length >= 4) {
    const bothWin = splitCandidates(cards, opts)
      .filter((item) => item.lo >= other)
      .sort((a, b) => (b.lo - a.lo) || (b.hi - a.hi) || (b.tailScore - a.tailScore))[0];
    if (bothWin) {
      return {
        cards: bothWin.cards.slice(0, 4),
        reason: '两门都压得过（' + fmtFen(bothWin.hi) + '/' + fmtFen(bothWin.lo) + '），卡住对面 ' + fmtFen(other) + ' 点',
      };
    }
  }
  // 对手下注很重（≥2 倍“20 个底皮”的参考量）时，按“他手里能到 9 点”处理：
  // 披露的牌只是冰山一角（客服 2026-12-08：要看别人怎么发招的）。
  if (Number(threat) >= 2 && other > 0 && other < 9) other = 9;
  // 牌力不足（没有对子/杠/王，最大一门 <10）：外面没有明牌时才“扯最平”；
  // 有明牌就交给下面的规则，别把能压过对面的 9 点拆成 8/6
  // （客服 2026-12-08：清欢 9,7,Q,6 对面上 14 点，该 6+9 / 7+Q）。
  // 没人亮牌、但对手已经下到很大的注：按“他有强牌”处理，先把头子做大，
  // 不要一味追求尾大（客服 2026-12-08：尾大要看外面买牌，不是所有牌型都追尾大）。
  if (other === 0 && Number(threat) >= 1.5 && cards.length >= 4) {
    const headFirst = splitCandidates(cards, opts)
      .sort((a, b) => (b.hi - a.hi) || (b.lo - a.lo)
        || (b.headScore - a.headScore) || (b.tailScore - a.tailScore))[0];
    if (headFirst) {
      return {
        cards: headFirst.cards.slice(0, 4),
        reason: '外面下注很猛，保头子（' + fmtFen(headFirst.hi) + '/' + fmtFen(headFirst.lo) + '）',
      };
    }
  }
  // 有对子：如果拆开对子去组别的牌，但尾门还是不大（<7），就别拆，整对留着
  // （客服 2026-12-08：不羁的风 黑九对 拆成 7/5，不如留 14/9）。
  if (cards.length >= 4) {
    const all = splitCandidates(cards, opts);
    const pairOpts = all.filter((item) => item.pairFen >= 14)
      .sort((a, b) => (b.pairFen - a.pairFen) || (b.lo - a.lo));
    if (pairOpts.length) {
      const noPair = all.filter((item) => item.pairFen < 14)
        .sort((a, b) => (b.hi - a.hi) || (b.lo - a.lo))[0];
      // 对子（≥14）原则上不拆：拆了就是两门平庸牌，等于白丢一个成型牌。
      // 只有两种情况例外：
      //   ① 对面亮出的牌明显压不过对子（other ≥ 14），拆开去拼两门；
      //   ② 拆开后大门能到 10 点以上（天杠级别），且对子门本身也不大（≤15）。
      // （客服 2026-12-11：陆青雪 10♠5♠10♣7♣ 梅十对 16 被拆成 7/5，白丢对子）
      const pairHi = pairOpts[0].hi;
      const oppTooBig = other >= 14;
      const canUpgrade = noPair && noPair.hi >= 10 && pairHi <= 15;
      if (oppTooBig || (canUpgrade && noPair.lo >= 7)) {
        return {
          cards: noPair.cards.slice(0, 4),
          reason: '拆对子拼两门（' + fmtFen(noPair.hi) + '/' + fmtFen(noPair.lo) + '）',
        };
      }
      if (noPair && noPair.lo < 7 && pairOpts[0].lo >= noPair.lo) {
        return {
          cards: pairOpts[0].cards.slice(0, 4),
          reason: '尾门不大，保留整对（' + pairOpts[0].pairName + ' '
            + pairOpts[0].hi + '/' + pairOpts[0].lo + '）',
        };
      }
    }
  }
  // 【成型门优先】没有任何明牌时，先在所有拆法里找「最大门最高」的；
  // 如果那个拆法的最大门 ≥8（丁长九/板五九/地杠/对子这类成型牌），就直接用它，
  // 不要为了“两门都平”把成型门拆散。
  // （客服 2026-12-11：沈子川 7♠4♠3♥6♣ 有丁长九 9.66，却被扯成 7.11/3.10。）
  if (cards.length >= 4 && other === 0) {
    const headTop = splitCandidates(cards, opts)
      .sort((a, b) => (b.hi - a.hi) || (b.lo - a.lo) || (b.tailScore - a.tailScore))[0];
    if (headTop && headTop.hi >= 8 && headTop.lo < 6) {
      // 客服 2026-12-11：同样是「成型门 + 小尾门」的牌，真人不会 100% 都扯成杠，
      // 大约 90% 保成型门（如 天杠11 + 1点），10% 走均衡拆法（如 6/5），
      // 这样对买时更像真人。
      // 但只有「成型门 ≥10（地杠以上、有压制力）」时才允许这种随机——
      // 9 点那种成型门（板五九/丁长九）本身不够硬，拆成 6/5 反而更差，不该随机。
      // 客服 2026-12-11 第 6 局：深沉 3♥2♥8♠8♥ 该扯 1 杠（地杠10+1点），
      // 就是 6/5 那种均衡拆法不该出现。
      const balanced = splitCandidates(cards, opts)
        .sort((a, b) => (b.lo - a.lo) || (b.hi - a.hi))[0];
      // 只有「天杠 11 ~ 地九王 12」这一档才偶尔走均衡（客服案例就是天杠牌型）。
      // 地杠 10 及以下：拆成 6/5 反而丢了一门压制牌；
      // 天九王 13 及以上：本身够硬，更不该拆。
      const canVary = balanced && balanced.lo >= 5 && balanced.hi < 10
        && headTop.hi >= 11 && headTop.hi < 13;
      if (canVary && Math.random() < 0.1) {
        return {
          cards: balanced.cards.slice(0, 4),
          reason: '偶尔走均衡拆法（' + fmtFen(balanced.hi) + '/' + fmtFen(balanced.lo) + '）',
        };
      }
      return {
        cards: headTop.cards.slice(0, 4),
        reason: '保住成型门（' + fmtFen(headTop.hi) + '/' + fmtFen(headTop.lo) + '）',
      };
    }
  }
  if (maxmax.fen < 10 && cards.length >= 4 && other === 0) {
    // 同点数优先用“门里更大的牌”组成头（Q+7 比 2+7 更强，客服 2026-12-09）。
    // 客服 2026-12-11 细化：点数相同（比如都是 9点/7点）时，要挑**大门头牌最大**的那种拆法——
    // 德高望重 Q♥5♠7♣2♥ 应该扯 (Q+7)=9点 + (5+2)=7点，而不是 (Q+5)=7点 + (7+2)=9点，
    // 因为 Q 是「天牌」头，同样 9 点也压得过别人。
    const pointOf = (v) => Math.floor(Number(v) || 0);
    const balanced = splitCandidates(cards, opts).sort((a, b) =>
      (pointOf(b.lo) - pointOf(a.lo))          // 先比小门点数（不能把尾门压小）
      || (b.hi - a.hi)                         // 同点数时比大门「头牌强弱」（Q=天 20 > J 9 > 7 3）
      || (b.tailScore - a.tailScore))[0];
    if (balanced) {
      return {
        cards: balanced.cards.slice(0, 4),
        reason: '牌力不足，扯最平（' + fmtFen(balanced.hi) + '/' + fmtFen(balanced.lo) + '）',
      };
    }
  }
  if (maxmax.fen === 21) {
    useMax = true;
    reason = '大大含丁皇不拆';
  } else if (maxmax.fen >= 17
    || (maxmax.fen >= 15 && other > 0 && maxmax.fen > other)) {
    // 天对/地对/人对/和対这种大对子不拆；外面明牌对子更小时也保留大对子。
    useMax = true;
    reason = '保留大对子（' + maxmax.name + (other > 0 ? '，外面最大 ' + fmtFen(other) + ' 点' : '') + '）';
  } else if (other > 0) {
    // 客服 2026-12-08：扯牌要看其他玩家外面两张。
    //   小门打得过 → 两门都要（两门都不输最稳）；
    //   小门打不过 → 争取把最大的一门做到最大，小门小一点无所谓，至少不白输。
    //   一门都打不过 → 退回最均衡，别为了面子把尾门拆成 0/1。
    const candidates = splitCandidates(cards, opts);
    // 对子优先：手里有真对子（黑九对/黑八对等，≥14）且能压过外面时保留整对。
    const pairKeep = candidates
      .filter((item) => item.pairFen >= 14 && item.hi >= other)
      .sort((a, b) => (b.pairFen - a.pairFen) || (b.lo - a.lo))[0];
    if (pairKeep) {
      return {
        cards: pairKeep.cards.slice(0, 4),
        reason: '保留对子（' + pairKeep.pairName + '，外面最大 ' + fmtFen(other) + ' 点）',
      };
    }
    // 但**对面已经亮出成对**（≥14）时，比的是尾门大小——把尾门做厚，
    // 因为对子那门我们大概率赢不了，尾门才是胜负点。
    // （客服 2026-12-11 第 88 局：不羁的风 对 黑五对14，应该扯 9/7 尾子大，
    //  而不是 12/5 那种尾门只有 5 点的拆法）
    const pairVisible = candidates && table && Array.isArray(table)
      && table.some((item) => {
        const cs = item && item.cards;
        if (!Array.isArray(cs) || cs.length < 2) return false;
        return pairFen(cs[cs.length - 2], cs[cs.length - 1], opts) >= 14;
      });
    if (pairVisible) {
      // 不再单纯比尾门大小，而是按「两门分别能赢对面几家明牌」算总分：
      // 对子那门谁都赢不了，胜负点主要在另一门，但尾门太薄也会白白送掉一门。
      // （客服 2026-12-11：既要比尾子大，也不能忽视大门能不能赢）
      const oppDoors = [];
      for (const item of (Array.isArray(table) ? table : [])) {
        const cs = item && item.cards;
        if (!Array.isArray(cs) || cs.length < 2) continue;
        const f = pairFen(cs[cs.length - 2], cs[cs.length - 1], opts);
        if (f > 0) oppDoors.push(f);
      }
      const scoreOf = (item) => oppDoors.reduce(
        (sum, o) => sum + (item.hi > o ? 1 : 0) + (item.lo > o ? 1 : 0), 0,
      );
      // 平手时按尾门大小，再比大门。
      const bestByScore = candidates.slice().sort((a, b) => {
        const sa = scoreOf(a);
        const sb = scoreOf(b);
        return (sb - sa) || (b.lo - a.lo) || (b.hi - a.hi);
      })[0];
      if (bestByScore) {
        return {
          cards: bestByScore.cards.slice(0, 4),
          reason: '对面已成对，按能赢几家选（' + fmtFen(bestByScore.hi) + '/'
            + fmtFen(bestByScore.lo) + '，赢 ' + scoreOf(bestByScore) + ' 门次）',
        };
      }
    }
    // 客服 2026-12-08：不要一味追尾大。有能压过对面的大门时，先把大门做到最大，
    // 尾门小一点无所谓（9Q/85 比 98/Q5 安全：7/7 两头都不大，容易被吃掉）。
    // 但对面买出来的牌有明显配牌迹象（8/9/Q/2/10，能凑九王或杠）时，
    // 他那门大概率 ≥9，我们"保最大门"保出来的小门（如 9/6 的 6）就是白送。
    // 这时改选「最小门最大」的拆法——两门都厚才撑得住。
    // （客服 2026-12-13 第35局：陆野竹 2♥4♠4♥5♣ 对洛子霜可见 3♥9♠（可成地九王），
    //   该扯 8/7 而不是 9/6）
    const seenHint = opponentBigHint(table);
    // 只有拆不出成型牌（≥10 的杠/九王/对子）时才走这条路；
    // 能拆出地九王 12 这种当然保它（#223 不羁的风案例）。
    const hasFormed = candidates.some((item) => Math.max(item.hi, item.lo) >= 10);
    if (seenHint >= 9 && !hasFormed) {
      const thick = candidates
        .slice()
        .sort((a, b) => (b.lo - a.lo) || (b.hi - a.hi))[0];
      if (thick && Math.min(thick.hi, thick.lo) >= 7) {
        return {
          cards: thick.cards.slice(0, 4),
          reason: '对面有配牌(≥9)，两门都厚的拆法（' + fmtFen(thick.hi) + '/' + fmtFen(thick.lo) + '）',
        };
      }
    }
    const winHead = candidates
      .filter((item) => item.hi > other)
      .sort((a, b) => (b.hi - a.hi) || (b.lo - a.lo)
        || (b.headScore - a.headScore) || (b.tailScore - a.tailScore))[0];
    if (winHead) {
      return {
        cards: winHead.cards.slice(0, 4),
        reason: '外面最大 ' + fmtFen(other) + ' 点，保最大门（' + fmtFen(winHead.hi) + '/' + fmtFen(winHead.lo) + '）',
      };
    }
    // 对面成牌我们压不过时，别双输：优先选“能赢他一门”的拆法，
    // 并且在能赢的前提下把那一门做到最大（客服 2026-12-10：沈子川该扯 9/2，
    // 而不是 6/5 —— 要把强的门放在能压过对面的那一侧）。
    const smallDoor = lowestOtherDoor(table, opts);
    if (smallDoor > 0) {
      // 大门反正赢不过对面的大成牌，这时比的是「尾门谁更稳」：
      // 先保证能赢对面小门（hi > smallDoor），再选**尾门最大**的拆法，
      // 不要为了把大门堆高而把尾门压成 3 点。
      // （客服 2026-12-11：沈子川 9♠4♣J♠8♣ 对 地九王 12，
      //  应该扯 7.04/5.11（尾 5 点），而不是 9.09/3.11（尾 3 点））
      const bothBigWin = candidates.filter((item) => item.hi > 13);
      if (bothBigWin.length === 0) {
        // 但「对面明牌已经 ≥ 我们能做的最大头门」时，扯头子没意义——
        // 头门反正压不过对面，就该把资源放在尾门，至少赢他那门。
        // （客服 2026-12-12：豆豆 7♥4♠2♦8♥ 对 瑞幸 天九王13，
        //  扯成 地杠10/1 当头也压不住，应该扯尾）
        const maxPossibleHead = Math.max(...candidates.map((it) => Number(it.hi) || 0));
        const oppMaxDoor = maxVisibleOpponentDoor(table, opts);
        if (oppMaxDoor >= maxPossibleHead) {
          const tailPriority = candidates
            .slice()
            .sort((a, b) => (b.lo - a.lo) || (b.hi - a.hi))[0];
          if (tailPriority) {
            return {
              cards: tailPriority.cards.slice(0, 4),
              reason: '对面头门已大过我们能做的，改扯尾（' + fmtFen(tailPriority.hi) + '/' + fmtFen(tailPriority.lo) + '）',
            };
          }
        }
        // 客服 2026-12-11（归鹤鸣那手）：**尾门卡不住对面时，去扯头子（杠）**——
        // 尾门反正赢不了，就把资源集中到大门做成杠/九王，至少稳赢一门。
        // 优先序：① 能成型的大门（≥10，地杠/天杠/九王）→ 取最高的；
        //        ② 否则才比尾门大小。
        const formedHead = candidates
          .filter((item) => item.hi >= 10)
          .sort((a, b) => (b.hi - a.hi) || (b.lo - a.lo))[0];
        if (formedHead) {
          return {
            cards: formedHead.cards.slice(0, 4),
            reason: '尾门卡不住，改扯头子（' + fmtFen(formedHead.hi) + '/' + fmtFen(formedHead.lo) + '）',
          };
        }
        const tailBest = candidates
          .filter((item) => item.hi > smallDoor)
          .sort((a, b) => (b.lo - a.lo) || (b.hi - a.hi))[0];
        if (tailBest) {
          return {
            cards: tailBest.cards.slice(0, 4),
            reason: '大门压不过，比尾门更稳（' + fmtFen(tailBest.hi) + '/' + fmtFen(tailBest.lo) + '）',
          };
        }
      }
      const winOne = candidates
        .filter((item) => item.hi > smallDoor)
        .sort((a, b) => (b.hi - a.hi) || (b.lo - a.lo) || (b.tailScore - a.tailScore))[0];
      if (winOne) {
        return {
          cards: winOne.cards.slice(0, 4),
          reason: '外面压不过，但大门能赢他一门，把大门做大（' + fmtFen(winOne.hi) + '/' + fmtFen(winOne.lo) + '）',
        };
      }
    }
    // 连「大门赢一门」的空都没有时，也要先看有没有成型门（地杠/九王/对子）：
    // 有就保住它，别为了“两门都均衡”把 10 点拆成 6/4。
    // （客服 2026-12-11：地杠对天杠，拆成 6.18/4.16 而不是地杠 10。）
    const formed = candidates
      .filter((item) => item.hi >= 8)
      .sort((a, b) => (b.hi - a.hi) || (b.lo - a.lo))[0];
    if (formed && formed.hi >= 10) {
      return {
        cards: formed.cards.slice(0, 4),
        reason: '外面压不过但保成型门（' + fmtFen(formed.hi) + '/' + fmtFen(formed.lo) + '）',
      };
    }
    const fallback = candidates
      .sort((a, b) => (b.lo - a.lo) || (b.hi - a.hi)
        || (b.headScore - a.headScore) || (b.tailScore - a.tailScore))[0];
    if (fallback) {
      return {
        cards: fallback.cards.slice(0, 4),
        reason: '外面最大 ' + fmtFen(other) + ' 点压不过，改扯最均衡的 ' + fmtFen(fallback.hi) + '/' + fmtFen(fallback.lo),
      };
    }
  } else if (maxmax.fen >= 10 && maxmax.otherFen <= 2
    && maxmin.otherFen >= 6 && maxmin.fen >= 4) {
    // 大牌带 2 点太薄通常改小大；但外面明牌比小门大时，小门必输，
    // 只有大牌那门能赢，必须保住天杠/地杠（客服 2026-12-08 陆野竹 6♦8♦Q♦王）。
    if (maxmax.fen >= 12) {
      // 天九王（13）这种顶级头子，哪怕尾门是 0 也值得留（客服 2026-12-09：不羁该扯 Q9）。
      useMax = true;
      reason = '留天王（' + fmtFen(maxmax.fen) + '/' + fmtFen(maxmax.otherFen) + '）';
    } else if (other > 0 && maxmin.fen <= other && maxmax.fen > other) {
      useMax = true;
      reason = '外面最大 ' + fmtFen(other) + ' 点，保天杠压过（' + fmtFen(maxmax.fen) + '/' + fmtFen(maxmax.otherFen) + '）';
    } else {
      useMax = false;
      reason = '大牌带 2 点太薄，改小大（' + fmtFen(maxmin.fen) + '/' + fmtFen(maxmin.otherFen) + '）';
    }
  } else if (maxmin.fen >= 6 && maxmax.otherFen <= 4) {
    // 大大的尾门只有 4 点以下，宁可保留小大的 6 点尾，别为了大门把尾门打穿。
    useMax = false;
    reason = '小大尾 ' + fmtFen(maxmin.fen) + ' 点，比大大的 ' + fmtFen(maxmax.otherFen) + ' 点尾更稳';
  } else if (maxmin.fen <= tuningOf(opts).weakLowFen) {
    useMax = true;
    reason = '小大最小 ' + fmtFen(maxmin.fen) + ' 点，改扯大大（' + maxmax.name + '）';
  } else if (other > Math.max(maxmax.fen, maxmin.fen)) {
    reason = '别人明牌 ' + fmtFen(other) + ' 点更大，按小大扯';
  }
  const chosen = useMax ? maxmax : maxmin;
  // 同点数的拆法：优先让尾门（小门）拿到红牌，平局时更有利。
  const chosenHi = Math.max(Number(chosen.fen) || 0, Number(chosen.otherFen) || 0);
  const chosenLo = Math.min(Number(chosen.fen) || 0, Number(chosen.otherFen) || 0);
  let best = null;
  for (const item of splitCandidates(cards, opts)) {
    if (item.hi !== chosenHi || item.lo !== chosenLo) continue;
    if (!best || item.tailScore > best.tailScore
      || (item.tailScore === best.tailScore && item.headScore > best.headScore)) {
      best = item;
    }
  }
  if (best && best.tailScore > pairStrength(chosen.cards.slice(2, 4))) {
    return {
      cards: best.cards.slice(0, 4),
      reason: reason + '（' + chosen.name + '，红牌尾更大）',
    };
  }
  // 直接给同排列的 4 张（chosen.cards 已是 high+low），不要再和另一组拼接。
  return {
    cards: chosen.cards.slice(0, 4),
    reason: reason + '（' + chosen.name + '）',
  };
}

// 桌面上其他人最后两张明牌的最大牌型分（拿不到全桌信息时为 0）。
// 对面亮出的两个门里较小那个（用来判断“我们至少能赢他一门”）。
// 对面所有可见门里最大的那一门（用于判断我们做的头门能不能压住）。
function maxVisibleOpponentDoor(table, opts) {
  if (!Array.isArray(table)) return 0;
  let best = 0;
  for (const item of table) {
    const cards = item && item.cards;
    if (!Array.isArray(cards) || cards.length < 2) continue;
    const fen = pairFen(cards[cards.length - 2], cards[cards.length - 1], opts);
    if (fen > best) best = fen;
  }
  return best;
}

function lowestOtherDoor(table, opts) {
  if (!Array.isArray(table)) return 0;
  let best = 0;
  for (const item of table) {
    const cards = item && item.cards;
    if (!Array.isArray(cards) || cards.length < 2) continue;
    const fen = pairFen(cards[cards.length - 2], cards[cards.length - 1], opts);
    if (fen > 0) return fen; // 已知的“可见门”就这一门，直接当小门
  }
  return best;
}

function highestOtherPair(table, opts) {
  if (!Array.isArray(table)) return 0;
  let best = 0;
  for (const item of table) {
    const cards = item && item.cards;
    if (!Array.isArray(cards) || cards.length < 2) continue;
    const fen = pairFen(cards[cards.length - 2], cards[cards.length - 1], opts);
    if (fen > best) best = fen;
  }
  return best;
}

function parseRole(role) {
  const text = String(role || '');
  if (text === '敲牌') {
    return { raw: text, qiaoOnly: true, diu: true, xiu: false, qiao: true, da: false, gen: false };
  }
  if (text.length >= 6) {
    return {
      raw: text,
      qiaoOnly: false,
      diu: text[0] !== '不',
      xiu: text[1] !== '不',
      // 老客户端：只有「大」不可用且「敲」可用时才算有敲。
      qiao: text[2] !== '不' && text[3] === '不',
      da: text[3] !== '不',
      gen: text[4] !== '不',
    };
  }
  // 角色串不完整时给保守能力：能丢、能跟，其余按不可用处理。
  return { raw: text, qiaoOnly: false, diu: true, xiu: false, qiao: false, da: false, gen: true };
}

function baseUnitIn(roomSetting, roomPi) {
  const text = String(roomSetting || '') + ' ' + String(roomPi || '');
  const m = /底皮\s*([0-9]+(?:\.[0-9]+)?)/.exec(text);
  if (m) {
    const v = Number(m[1]);
    if (v > 0) return v < 1 ? v * 10 : v;
  }
  return 0;
}

function roomTypeOf(roomSetting, roomPi) {
  const unit = baseUnitIn(roomSetting, roomPi);
  if (unit > 0) {
    if (unit <= 1.5) return 1;
    if (unit <= 3) return 2;
    return 5;
  }
  const text = String(roomSetting || '') + ' ' + String(roomPi || '');
  if (text.includes('底皮5/10')) return 5;
  if (text.includes('底皮2/5')) return 2;
  return 1;
}

// 输赢控制：净分离目标超过死区就往回拉，范围内按常规打。
// net 由服务端净分 + 本进程累计的结算增量得到，target 为用户设置的目标（可正可负）。
function profitIntent(input) {
  const target = Number(input.target || 0);
  const net = Number(input.net || 0);
  const minBuyin = Math.max(1, Number(input.minBuyin || 1));
  const mode = String(input.mode || '');
  if (!target) {
    return { intent: 'neutral', reason: '未设置输赢目标', gap: 0, deadband: 0 };
  }
  const today = String(input.today || '');
  const start = String(input.periodStart || '').slice(0, 10);
  const end = String(input.periodEnd || '').slice(0, 10);
  if (mode === 'period' && today && start && end && (today < start || today > end)) {
    return { intent: 'neutral', reason: '今天不在周期 ' + start + '~' + end + ' 内', gap: 0, deadband: 0 };
  }
  const deadband = Math.max(
    Math.round(Math.abs(target) * tuningOf(input.opts).deadbandRatio),
    minBuyin,
  );
  const gap = target - net;
  if (gap > deadband) {
    return { intent: 'win', reason: '距目标还差 ' + gap + '，本局争取赢', gap, deadband };
  }
  if (gap < -deadband) {
    return { intent: 'lose', reason: '已超目标 ' + -gap + '，本局争取输', gap, deadband };
  }
  return { intent: 'neutral', reason: '净分在目标死区 ' + deadband + ' 内，常规打', gap, deadband };
}

// 一局开始时的计划：控制目标 + 手牌强度 + 连胜保护。
function planRound(input) {
  const base = profitIntent(input);
  let intent = base.intent;
  let reason = base.reason;
  const hand = Array.isArray(input.hand) ? input.hand : [];
  const opts = input.opts || {};
  if (intent === 'win') {
    if (hand.length >= 2 && !handIsBig(hand, opts)) {
      intent = 'neutral';
      reason = '要赢但前两张手牌不够大，改为常规打';
    } else if (Number(input.winStreak || 0) >= tuningOf(opts).winStreakPause) {
      intent = 'neutral';
      reason = '已经连赢 ' + input.winStreak + ' 局，缓一局避免连赢太多';
    }
  }
  return {
    intent,
    reason: base.reason + (intent !== base.intent ? ' → ' + reason : ''),
    gap: base.gap,
    deadband: base.deadband,
    wantWin: intent === 'win',
  };
}

function act(action, amount, reason) {
  return { action, amount: amount === undefined ? null : amount, reason };
}

// 具体出牌：ctx 里是这一轮服务端下发的决策信息。
function decide(ctx) {
  const role = String(ctx.role || '');
  const flags = parseRole(role);
  const hand = Array.isArray(ctx.hand) ? ctx.hand : [];
  const handCount = Number(ctx.handCount || hand.length || 0);
  const intent = String(ctx.intent || 'neutral');
  const opts = ctx.opts || {};
  const thresholds = thresholdsOf(ctx.roomType, opts, ctx);
  const genScore = Number(ctx.genScore || 0);
  const beicount = Number(ctx.beicount || 0);
  const money = Number(ctx.money || 0);
  const minBuyin = Number(ctx.minBuyin || 0);
  const betUnits = Array.isArray(ctx.betUnits) ? ctx.betUnits.map(Number).filter((value) => Number.isFinite(value) && value > 0) : [];
  const bigHand = handIsBig(hand, opts);
  // 手牌没读到（0~1 张）：先休/跟，不要按“无牌”弃掉（2026-12-08 豆豆 地对被清成 0 张）。
  const realCards = hand.filter((c) => Array.isArray(c) && Number(c[1]) > 0).length;
  if (realCards < 2 && !role.includes('扯') && !role.includes('分牌')) {
    if (flags.xiu) return { action: 'xiu', amount: null, reason: '手牌缺失先休' };
    if (flags.gen) return { action: 'gen', amount: null, reason: '手牌缺失先跟' };
  }

  // 扯牌 / 看牌轮：按牌型选小大或大大。
  // 只有真正的扯牌（分牌）阶段才拆牌；「看牌」是翻牌确认，不是分牌。
  if (role.includes('扯') || role.includes('分牌')) {
    const splitUnit = Math.max(1, unitOfCtx(ctx));
    const splitThreat = Math.max(0, Number(ctx.genScore || 0), Number(ctx.tableBet || 0)) / (20 * splitUnit);
    const lastAct = String(ctx.ownLastAction || '');
    // ownLastAction 在客户端是中文标签（大/敲），也兼容英文枚举。
    const splitBluff = ['da', 'qiao', '大', '敲'].indexOf(lastAct) >= 0;
    // 芒果大 + 只剩两家比牌：目标是「两门都赢」（包牌），此时一律取小门最大的拆法，
    // 不再保大头（客服 2026-12-10：欲望失宠该扯 5/9、6/8；陆野竹该扯 4/5 抢芒果）。
    const mangoBig = Number(ctx.mangAmount || 0) >= 5 * splitUnit;
    const twoHanded = Number(ctx.playersLeft || 0) <= 2;
    const split = chooseSplit(hand, opts, ctx.table, splitThreat, splitBluff, mangoBig && twoHanded);
    return { action: 'show', cards: split.cards, amount: null, reason: split.reason };
  }

  // 芒果规则（用户 2026-11-26）：手上含 2/8/9/Q 时，
  // 只要「芒果金额 > 桌面剩余分」或「芒果倍数 ≥ 3」就直接下注芒果金额；钱不够芒果就敲。
  const mangAmount = Number(ctx.mangAmount || 0);
  const mangTimes = Number(ctx.mangTimes || 0);
  // 只有一般牌型以上才直接下注芒果金额；8 点这种烂牌（8+10）别一次喊 1440
  // （客服 2026-12-08：月色 18 点不该主动喊钱）。
  const mangGradeOk = handGrade(hand).grade >= 4;
  if (mangAmount > 0 && mangGradeOk && hasMangCard(hand) && (mangAmount > money || mangTimes >= 3)) {
    if (money < mangAmount) return act('qiao', null, '芒果 ' + mangAmount + ' 高于余额 ' + money + '：敲');
    if (flags.da) return act('da', mangAmount, '芒果 x' + mangTimes + ' ' + mangAmount + '（≥ 剩余分 或 3 倍）：直接下注芒果金额');
  }

  // 休芒保护：休芒次数已经很多、手上还有强牌时，别跟着休（改最低注 / 跟）。
  if (flags.xiu && shouldSkipXiu(hand, opts, ctx.xiuMangCount)) {
    const count = Number(ctx.xiuMangCount || 0);
    if (flags.da && betUnits.length > 0) return act('da', betUnits[0], '休芒已 ' + count + ' 次但手上有强牌：下最低注');
    if (flags.gen) return act('gen', null, '休芒已 ' + count + ' 次但手上有强牌：跟');
  }

  if (intent === 'win') {
    if (flags.qiaoOnly) return act('qiao', null, '敲牌轮：要赢就敲');
    // 老客户端：没有可加注档位（arParam 为空）时不能大，直接敲。
    if (betUnits.length === 0 && flags.qiao) return act('qiao', null, '要赢但没有可加注档位：敲');
    // type=1：有休说明上家没下注，可以直接大；否则只能跟。
    if (flags.da && flags.xiu && betUnits.length > 0) return act('da', betUnits[0], '要赢且可加注：大');
    if (flags.gen) return act('gen', null, '要赢但没有加注条件：跟');
    if (flags.qiao) return act('qiao', null, '要赢但没有跟：敲');
    return act(flags.diu ? 'diu' : 'pass', null, '要赢但没有可用动作');
  }

  if (intent === 'lose') {
    if (flags.qiaoOnly) return act('diu', null, '敲牌轮：要输就丢');
    if (money > 0 && money < thresholds.minG) return act('qiao', null, '余额低于 ' + thresholds.minG + '，敲了出局');
    // 牌型确实够大时不要一上来就弃：像真有好牌一样跟/最小加注，最后被打败，
    // 比「逢输必丢/休」自然得多（用户 2026-12-04：输也要像在打牌，不能一看就弃）。
    // 小注为主，不做大额加注，控制这局的损失规模。
    if (bigHand && handCount < 4) {
      if (flags.gen && genScore > 0 && genScore <= thresholds.safeGen) {
        return act('gen', null, '要输但牌够大：跟（打得像好牌）');
      }
      if (flags.da && betUnits.length > 0) {
        return act('da', betUnits[0], '要输但牌够大：最小加注（打得像好牌）');
      }
    }

    if (ctx.addMore) {
      // 有休且没人下注：最后一圈休，其余加注。
      if (flags.xiu && betUnits.length > 0) {
        if (handCount >= 4) return act('xiu', null, '最后一圈有休：休');
        return act('da', betUnits[0], '要输且可加注：大');
      }
      // 已经有人下过注：先判断跟不跟得起。
      if (beicount > 0 && money > 0 && money <= beicount / 4) {
        return act('qiao', null, '桌面已下 ' + beicount + '，余额 ' + money + ' 太少：敲');
      }
      const spread = genScore - beicount;
      if (spread > thresholds.safeGen && handCount < 4) {
        return act('diu', null, '下注差 ' + spread + ' 超过安全线 ' + thresholds.safeGen + '：丢');
      }
      if (money > 0 && spread > money / 2 && money > minBuyin && handCount < 4) {
        return act('diu', null, '下注差 ' + spread + ' 超过余额一半：丢');
      }
      if (handCount >= 4) {
        if (flags.xiu) return act('xiu', null, '最后一圈有休：休');
        if (protectBigHand(hand, opts) && spread < thresholds.safeGen) {
          // 手里确实有大牌时不要硬丢，避免被判定异常；跟一手也算输得起。
          return act(flags.gen ? 'gen' : 'qiao', null, '最后一圈手里有大牌：跟/敲');
        }
        return act(flags.diu ? 'diu' : flags.qiao ? 'qiao' : 'gen', null, '最后一圈不加注：丢');
      }
      return act(flags.gen ? 'gen' : flags.qiao ? 'qiao' : 'diu', null, '不加注：跟/敲');
    }

    // 不加注：跟注便宜就跟/休，贵了直接丢（老客户端口径）。
    if (genScore <= thresholds.noAddGenMin) {
      if (flags.xiu) return act('xiu', null, '跟注 ' + genScore + ' 很便宜：休');
      if (flags.gen) return act('gen', null, '跟注 ' + genScore + ' 很便宜：跟');
      return act(flags.qiao ? 'qiao' : 'diu', null, '没有休/跟：敲/丢');
    }
    if (flags.diu) return act('diu', null, '要输且跟注 ' + genScore + ' 不便宜：丢');
    return act(flags.qiao ? 'qiao' : 'gen', null, '要输但没有丢：敲/跟');
  }

  // 常规：手牌够大就跟，太小就按输局的安全线走。
  if (flags.qiaoOnly) return act(bigHand ? 'qiao' : 'diu', null, bigHand ? '常规：敲牌轮手牌大，敲' : '常规：敲牌轮手牌弱，丢');
  if (!handsBigEnough(hand, ctx, opts)) {
    return decide({ ...ctx, intent: 'lose', addMore: false });
  }
  if (flags.gen) return act('gen', null, '常规：手牌够大，跟');
  if (flags.qiao) return act('qiao', null, '常规：没有跟，敲');
  if (flags.diu) return act('diu', null, '常规：只剩丢');
  return act('pass', null, '常规：没有可用动作');
}

// 手里是否至少有一门够大（前两张或四张拆开后的任一组 ≥ 大牌线）。
function handsBigEnough(hand, ctx, opts) {
  if (handIsBig(hand, opts)) return true;
  if (Array.isArray(hand) && hand.length >= 4) {
    const split = bestSplit(hand, opts);
    if (split && Math.max(split.maxmax.fen, split.maxmin.fen) >= tuningOf(opts).bigPairFen) return true;
  }
  return false;
}

// 最后一圈的大牌保护（老客户端「封号保护」）：任一门到保护线，或两门都到双门线。
function protectBigHand(hand, opts) {
  if (!Array.isArray(hand) || hand.length < 4) return false;
  const split = bestSplit(hand, opts);
  if (!split) return false;
  const tuning = tuningOf(opts);
  const fens = [split.maxmax.fen, split.maxmin.fen];
  if (fens.some((fen) => fen >= tuning.protectPairFen)) return true;
  return fens.every((fen) => fen >= tuning.protectBothFen);
}

// 判断这一局要不要主动加注（对应老客户端的 checkManAddMore）。
function shouldAddMore(input) {
  const intent = String(input.intent || 'neutral');
  const net = Number(input.net || 0);
  const target = Number(input.target || 0);
  const hand = Array.isArray(input.hand) ? input.hand : [];
  const opts = input.opts || {};
  if (intent === 'win') {
    return handIsBig(hand, opts);
  }
  if (intent === 'lose') {
    // 水位已经超过目标：按策略里的概率偶尔主动加注加快回落，不要每局都加。
    const chance = tuningOf(opts).addMoreChance;
    if (target > 0 && net > target && Math.random() < chance) return true;
    if (target < 0 && net < target && Math.random() < chance) return true;
  }
  return false;
}

module.exports = {
  NAME_CONFIG,
  handGrade,
  GRADE_NAMES,
  DEFAULT_TUNING,
  mergeTuning,
  thresholdsOf,
  pairName,
  pairFen,
  singleFen,
  bestSplit,
  handIsBig,
  chooseSplit,
  opponentBigHint,
  parseRole,
  roomTypeOf,
  profitIntent,
  planRound,
  decide,
  shouldAddMore,
  protectBigHand,
};
