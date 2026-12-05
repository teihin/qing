import type { AutomationTableCard } from "./AutomationRobotTable";

// 牌型与单牌分：与客户端 agent-client/strategy.js（同 assets/resources/other/nameconfig.txt）完全一致的移植。
// 只用于后台展示「这手牌在全桌排第几」，不参与任何决策。
const NAME_CONFIG: [string, string[]][] = [
  ["丁皇", ["41:23"]],
  ["天对", ["212:012"]],
  ["地对", ["22:02"]],
  ["人对", ["28:08"]],
  ["和对", ["24:04"]],
  ["梅十对", ["310:110"]],
  ["板凳对", ["34:14"]],
  ["长三对", ["36:16"]],
  ["虎头对", ["311:111"]],
  ["苕十对", ["210:010"]],
  ["猫猫对", ["26:06"]],
  ["膏药对", ["27:07"]],
  ["黑九对", ["39:19", "29:39"]],
  ["黑八对", ["38:18"]],
  ["黑七对", ["37:17"]],
  ["黑五对", ["35:15", "25:35"]],
  ["天九王", ["212:39", "212:19", "012:39", "012:19", "212:29", "012:29"]],
  ["地九王", ["22:39", "22:19", "02:39", "02:19", "22:29", "02:29"]],
  ["天杠", ["212:38", "212:28", "212:18", "212:08", "012:38", "012:28", "012:18", "012:08"]],
  ["地杠", ["22:38", "22:28", "22:18", "22:08", "02:38", "02:28", "02:18", "02:08"]],
];

const NAME_FEN: Record<string, number> = {
  丁皇: 21, 天对: 20, 地对: 19, 人对: 18, 和对: 17,
  梅十对: 16, 板凳对: 16, 长三对: 16, 虎头对: 15, 苕十对: 15, 猫猫对: 15, 膏药对: 15,
  黑九对: 14, 黑八对: 14, 黑七对: 14, 黑五对: 14,
  天九王: 13, 地九王: 12, 天杠: 11, 地杠: 10,
  "9点": 9, "8点": 8, "7点": 7, "6点": 6, "5点": 5, "4点": 4, "3点": 3, "2点": 2, "1点": 1, "0点": 0,
};

const SINGLE_FEN: Record<string, number> = {
  "41": 1, "46": 1,
  "212": 8, "012": 8,
  "22": 7, "02": 7,
  "28": 6, "08": 6,
  "24": 5, "04": 5,
  "34": 4, "14": 4, "310": 4, "110": 4, "36": 4, "16": 4,
  "27": 3, "07": 3, "210": 3, "010": 3, "311": 3, "111": 3, "26": 3, "06": 3,
  "39": 2, "19": 2, "29": 2, "38": 2, "18": 2, "37": 2, "17": 2, "35": 2, "15": 2, "25": 2,
  "23": 0,
};

const NAME_MAP = new Map<string, string>();
for (const [name, pairs] of NAME_CONFIG) {
  for (const pair of pairs) if (!NAME_MAP.has(pair)) NAME_MAP.set(pair, name);
}

const key = (card: AutomationTableCard) => `${card[0]}${card[1]}`;
const singleFen = (card: AutomationTableCard) => SINGLE_FEN[key(card)] ?? 0;
const normalizedNum = (card: AutomationTableCard) => (card[0] === 4 ? 6 : card[1]);

function pairName(left: AutomationTableCard, right: AutomationTableCard): string {
  return NAME_MAP.get(`${key(left)}:${key(right)}`)
    ?? NAME_MAP.get(`${key(right)}:${key(left)}`)
    ?? `${((normalizedNum(left) + normalizedNum(right)) % 10)}点`;
}

const pairFen = (left: AutomationTableCard, right: AutomationTableCard) => NAME_FEN[pairName(left, right)] ?? 0;

export type HandStrength = { name: string; fen: number; lowFen: number; score: number };

// 4 张牌按三种拆法各取「大门 / 小门」，大门最大的一门决定这手牌的强度（与客户端 bestSplit 同口径）。
export function handStrength(cards: AutomationTableCard[]): HandStrength | null {
  if (!Array.isArray(cards) || cards.length < 4) return null;
  const arrangements: [AutomationTableCard, AutomationTableCard, AutomationTableCard, AutomationTableCard][] = [
    [cards[0], cards[1], cards[2], cards[3]],
    [cards[0], cards[2], cards[1], cards[3]],
    [cards[0], cards[3], cards[1], cards[2]],
  ];
  let best: HandStrength | null = null;
  for (const [a, b, c, d] of arrangements) {
    const first = pairFen(a, b);
    const second = pairFen(c, d);
    const high = first >= second ? [a, b] : [c, d];
    const low = first >= second ? [c, d] : [a, b];
    const fen = Math.max(first, second);
    const lowFen = Math.min(first, second);
    const score = fen * 100 + lowFen * 10 + Math.max(singleFen(high[0]), singleFen(high[1]));
    if (!best || score > best.score) {
      best = { name: pairName(high[0], high[1]), fen, lowFen, score };
    }
  }
  return best;
}

export type RankedHand = { seatKey: string; rank: number; total: number; strength: HandStrength };

// 按手牌强度排全桌名次：只排手牌齐全（4 张）的座位，缺牌的返回 null 不参与。
export function rankHands(entries: { seatKey: string; cards: AutomationTableCard[] }[]): Map<string, RankedHand> {
  const ranked = entries
    .map((entry) => ({ entry, strength: handStrength(entry.cards) }))
    .filter((item): item is { entry: { seatKey: string; cards: AutomationTableCard[] }; strength: HandStrength } => item.strength !== null)
    .sort((left, right) => right.strength.score - left.strength.score);
  const total = ranked.length;
  const result = new Map<string, RankedHand>();
  ranked.forEach((item, index) => {
    // 同分并列：名次取靠前的那一个。
    const prev = index > 0 ? ranked[index - 1] : null;
    const rank = prev && prev.strength.score === item.strength.score
      ? (result.get(prev.entry.seatKey)?.rank ?? index + 1)
      : index + 1;
    result.set(item.entry.seatKey, { seatKey: item.entry.seatKey, rank, total, strength: item.strength });
  });
  return result;
}
