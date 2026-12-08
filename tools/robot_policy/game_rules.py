"""牌型计算：与 XuanManager/agent-client/strategy.js 保持同一口径。

数据训练和 worker 运行时都按这里的牌型分/拆牌规则，避免训练与上线不一致。
"""
from itertools import combinations

NAME_CONFIG = [
    '丁皇|41:23',
    '天对|212:012',
    '地对|22:02',
    '人对|28:08',
    '和对|24:04',
    '梅十对|310:110',
    '板凳对|34:14',
    '长三对|36:16',
    '虎头对|311:111',
    '苕十对|210:010',
    '猫猫对|26:06',
    '膏药对|27:07',
    '黑九对|39:19 29:39',
    '黑八对|38:18',
    '黑七对|37:17',
    '黑五对|35:15 25:35',
    '天九王|212:39 212:19 012:39 012:19 212:29 012:29',
    '地九王|22:39 22:19 02:39 02:19 22:29 02:29',
    '天杠|212:38 212:28 212:18 212:08 012:38 012:28 012:18 012:08',
    '地杠|22:38 22:28 22:18 22:08 02:38 02:28 02:18 02:08',
]

NAME_FEN = {
    '丁皇': 21, '天对': 20, '地对': 19, '人对': 18, '和对': 17,
    '梅十对': 16, '板凳对': 16, '长三对': 16, '虎头对': 15, '苕十对': 15,
    '猫猫对': 15, '膏药对': 15, '黑九对': 14, '黑八对': 14, '黑七对': 14,
    '黑五对': 14, '天九王': 13, '地九王': 12, '天杠': 11, '地杠': 10,
}
for _i in range(10):
    NAME_FEN['%d点' % _i] = _i

SINGLE_FEN = {
    '41': 1, '46': 1,
    '212': 8, '012': 8,
    '22': 7, '02': 7,
    '28': 6, '08': 6,
    '24': 5, '04': 5,
    '34': 4, '14': 4, '310': 4, '110': 4, '36': 4, '16': 4,
    '27': 3, '07': 3, '210': 3, '010': 3, '311': 3, '111': 3, '26': 3, '06': 3,
    '39': 2, '19': 2, '29': 2, '38': 2, '18': 2, '37': 2, '17': 2,
    '35': 2, '15': 2, '25': 2,
    '23': 0,
}

NAME_MAP = {}
for _line in NAME_CONFIG:
    _name, _pairs = _line.split('|')
    for _pair in _pairs.split():
        NAME_MAP.setdefault(_pair.strip(), _name)


def card_key(card):
    if not card or len(card) < 2:
        return ''
    return '%s%s' % (card[0], card[1])


def single_fen(card):
    return SINGLE_FEN.get(card_key(card), 0)


def _normalized_num(card):
    return 6 if int(card[0]) == 4 else int(card[1])


def fallback_name(left, right):
    return '%d点' % ((_normalized_num(left) + _normalized_num(right)) % 10)



# 客服 2026-12-08 牌级表（含颜色），与客户端 strategy.handGrade 保持一致。
RED_SUITS = (0, 2)
BLACK_SUITS = (1, 3)
BAD_SET = {'3+6', '3+9', '4+5', '4+9', '5+9', '9+10', '9+11'}
SCATTER_SET = {
    '3+10', '3+11', '3+4', '3+5', '3+7',
    '4+10', '4+11', '4+6', '4+7',
    '5+10', '5+11', '5+3', '5+6', '5+7',
    '6+10', '6+11', '6+7', '6+9',
    '7+10', '7+11', '7+4', '7+5', '7+6', '7+9',
    '9+4', '9+5', '9+6', '9+7',
    '10+3', '10+4', '10+5', '10+6', '10+7', '10+11',
    '11+3', '11+4', '11+5', '11+6', '11+7',
}


def hand_grade(cards):
    """两张牌牌级：9 顶级大牌 / 8 中豹对子 / 7 红对子 / 6 黑对子 /
    5 一般好牌 / 4 一般牌型 / 3 烂牌 / 2 散牌 / 1 其他。"""
    items = [c for c in (cards or []) if isinstance(c, (list, tuple)) and len(c) >= 2][:2]
    if len(items) < 2:
        return 1
    (sa, na), (sb, nb) = (int(items[0][0]), int(items[0][1])), (int(items[1][0]), int(items[1][1]))
    # 丁皇：红 3 + 大王
    if (sa == 4 and na == 1 and sb in RED_SUITS and nb == 3) or \
       (sb == 4 and nb == 1 and sa in RED_SUITS and na == 3):
        return 9
    if na == nb:
        red = sa in RED_SUITS and sb in RED_SUITS
        black = sa in BLACK_SUITS and sb in BLACK_SUITS
        if red and na in (2, 4, 8, 12):
            return 9
        if black and na in (4, 6, 10):
            return 8
        if red:
            return 7
        if black:
            return 6
        return 3 if na == 8 else 2
    key = '%d+%d' % (min(na, nb), max(na, nb))
    has_q = 12 in (na, nb)
    has_2 = 2 in (na, nb)
    other = (na if nb in (2, 12) else nb) if (has_q or has_2) else 0
    if (has_q or has_2) and other in (2, 8, 9, 12):
        return 5
    if (has_q or has_2) and other in (3, 4, 5, 6, 7, 10, 11):
        return 4
    if 8 in (na, nb):
        eight_red = (sa in RED_SUITS) if na == 8 else (sb in RED_SUITS)
        o = nb if na == 8 else na
        if o == 8:
            return 3
        if o in (3, 4, 5, 9, 10, 11):
            return 3
        if o in (6, 7):
            return 3 if eight_red else 2
    if key in BAD_SET:
        return 3
    if key in SCATTER_SET:
        return 2
    return 1

def pair_name(left, right):
    direct = NAME_MAP.get(card_key(left) + ':' + card_key(right))
    if not direct:
        direct = NAME_MAP.get(card_key(right) + ':' + card_key(left))
    return direct or fallback_name(left, right)


def pair_fen(left, right):
    return NAME_FEN.get(pair_name(left, right), 0)


def pair_score(left, right):
    return pair_fen(left, right) * 10 + max(single_fen(left), single_fen(right))


def is_pair(left, right):
    return '对' in pair_name(left, right)


def best_split(cards):
    """4 张牌的三种拆法，返回 (大大方案, 小大方案)。

    每门牌型分和四张牌必须来自同一个排列，和 strategy.js bestSplit 一致。
    """
    if not cards or len(cards) < 4:
        return None, None
    arrangements = [
        ((cards[0], cards[1]), (cards[2], cards[3])),
        ((cards[0], cards[2]), (cards[1], cards[3])),
        ((cards[0], cards[3]), (cards[1], cards[2])),
    ]
    maxmax = None
    maxmin = None
    for first, second in arrangements:
        s1 = pair_score(first[0], first[1])
        s2 = pair_score(second[0], second[1])
        high, low = (first, second) if s1 >= s2 else (second, first)
        high_fen = pair_fen(high[0], high[1])
        low_fen = pair_fen(low[0], low[1])
        if maxmax is None or high_fen > maxmax['fen']:
            maxmax = {
                'cards': [high[0], high[1], low[0], low[1]],
                'fen': high_fen,
                'other_fen': low_fen,
                'name': pair_name(high[0], high[1]),
            }
        if maxmin is None or low_fen > maxmin['fen']:
            maxmin = {
                'cards': [high[0], high[1], low[0], low[1]],
                'fen': low_fen,
                'other_fen': high_fen,
                'name': pair_name(low[0], low[1]),
            }
    return maxmax, maxmin


def best_pair_in(cards):
    """任意张数里两两组合的最高牌型分。用于 3 张牌或 4 张牌的参考分。"""
    best_fen = 0
    best_name = ''
    for left, right in combinations(cards, 2):
        fen = pair_fen(left, right)
        if fen > best_fen:
            best_fen = fen
            best_name = pair_name(left, right)
    return best_fen, best_name


def hand_stats(cards):
    """返回训练/推理共用的手牌特征（全部为可解释的数值）。"""
    cards = [c for c in (cards or []) if isinstance(c, (list, tuple)) and len(c) >= 2]
    n = len(cards)
    first_two = cards[:2]
    if len(first_two) < 2:
        return None

    fen_hi = 0
    fen_lo = 0
    hi_name = ''
    lo_name = ''
    if n >= 4:
        maxmax, maxmin = best_split(cards)
        fen_hi = maxmax['fen'] if maxmax else 0
        fen_lo = maxmin['fen'] if maxmin else 0
        hi_name = maxmax['name'] if maxmax else ''
        lo_name = maxmin['name'] if maxmin else ''
    elif n == 3:
        fens = sorted((pair_fen(a, b) for a, b in combinations(cards, 2)), reverse=True)
        fen_hi = fens[0]
        fen_lo = fens[-1]
        hi_name, _ = best_pair_in(cards)
    else:
        fen_hi = fen_lo = pair_fen(cards[0], cards[1])
        hi_name = lo_name = pair_name(cards[0], cards[1])

    best3_fen, _ = best_pair_in(cards)
    first_pair_fen = pair_fen(cards[0], cards[1])
    singles = [single_fen(c) for c in cards]
    nums = [int(c[1]) for c in cards]
    first_nums = [int(c[1]) for c in first_two]

    return {
        'card_count': n,
        'fen_hi': fen_hi,
        'fen_lo': fen_lo,
        'fen_diff': fen_hi - fen_lo,
        'first_pair_fen': first_pair_fen,
        'best3_fen': best3_fen,
        'max_single': max(singles) if singles else 0,
        'min_single': min(singles) if singles else 0,
        'is_pair': 1 if is_pair(cards[0], cards[1]) else 0,
        'hi_is_special': 1 if fen_hi >= 10 else 0,
        'has_2': 1 if 2 in nums else 0,
        'has_8': 1 if 8 in nums else 0,
        'has_9': 1 if 9 in nums else 0,
        'has_q': 1 if 12 in nums else 0,
        'first_has_2': 1 if 2 in first_nums else 0,
        'first_has_8': 1 if 8 in first_nums else 0,
        'first_has_9': 1 if 9 in first_nums else 0,
        'first_has_q': 1 if 12 in first_nums else 0,
        'hand_is_big': 1 if (first_pair_fen >= 9 or any(x in (8, 9, 12, 2) for x in first_nums)) else 0,
        'protect_big': 1 if (n >= 4 and (fen_hi >= 10 or (fen_hi >= 8 and fen_lo >= 8))) else 0,
        'grade': hand_grade(cards),
        'main_count': sum(1 for x in nums if x in (2, 8, 12)),
        'hi_name_id': NAME_FEN.get(hi_name, 0),
        'lo_name_id': NAME_FEN.get(lo_name, 0),
    }
