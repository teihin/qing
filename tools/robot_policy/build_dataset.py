#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从正式库导出牌局动作并生成训练特征。

只在正式服务器上运行：原始数据、用户映射、训练中间文件都不离开服务器。
数据库连接使用 XuanManager 的 runtime.env（XUAN_DB_HOST/PORT/USER/PASSWORD）。

用法（服务器上）：
  set -a; . /www/.xuanmanager/runtime.env; set +a
  /www/.xuanmanager/policy/venv/bin/python build_dataset.py \
      --start-date 2026-11-22 --end-date 2026-12-05 \
      --out-prefix dataset_v1

先用一天数据做审计：
  ... build_dataset.py --start-date 2026-11-26 --end-date 2026-11-26 \
      --limit 20000 --out-prefix audit_1126
"""
import argparse
import csv
import datetime as dt
import hashlib
import json
import os
import random
import sys
import time

import pymysql

from game_rules import hand_stats

ROBOT_FALLBACK = {
    '洛子霜', '陆野竹', '陆青雪', '沈子川', '月色黯然',
    '安稳日子', '德高望重', '深沉', '欲望失宠',
}
ACTION_SET = ('丢', '休', '跟', '敲', '大')
ACTION_TO_ID = {'丢': 0, '休': 1, '跟': 2, '敲': 3, '大': 4}

FEATURE_COLUMNS = [
    # 手牌
    'card_count', 'fen_hi', 'fen_lo', 'fen_diff', 'first_pair_fen', 'best3_fen',
    'max_single', 'min_single', 'is_pair', 'hi_is_special',
    'has_2', 'has_8', 'has_9', 'has_q',
    'first_has_2', 'first_has_8', 'first_has_9', 'first_has_q',
    'hand_is_big', 'protect_big', 'grade', 'main_count', 'hi_name_id', 'lo_name_id',
    # 局面
    'bet_round', 'is_last_round', 'bet_amount', 'money_left', 'bet_ratio',
    'unit', 'bet_units', 'pot_amount', 'pot_ratio',
    'players_start', 'players_left', 'position', 'seat', 'is_banker',
    'action_index', 'is_first_to_act',
    'raises_so_far', 'folds_so_far', 'calls_so_far', 'rests_so_far', 'knocks_so_far',
    'prev_actor_is_me', 'own_action_count', 'hour', 'weekday', 'round_number',
    # 上一动作 / 自己上一动作（训练时展开为 one-hot）
    'prev_action', 'own_last_action',
    # v6：金额模型。跟/大/敲统一为“下注到 target_total”，不再按按钮训练。
    'action3', 'target_total', 'target_units', 'paid',
    'my_bet_before', 'table_bet_before', 'pot_total_before', 'call_amount',
    'max_other_bet', 'last_bet', 'money_before', 'pot_odds',
    'my_bet_ratio', 'stack_units', 'table_units', 'pot_units',
]


def env(name, default=''):
    return os.environ.get(name, default)


def connect_db():
    return pymysql.connect(
        host=env('XUAN_DB_HOST'),
        port=int(env('XUAN_DB_PORT') or 3306),
        user=env('XUAN_DB_USER'),
        password=env('XUAN_DB_PASSWORD'),
        connect_timeout=10,
        read_timeout=90,
        charset='utf8mb4',
        autocommit=True,
    )


class DB(object):
    """可重连的连接包装；正式库偶发 read timeout，不能复用已经断开的连接。"""

    def __init__(self):
        self.conn = connect_db()

    def reconnect(self):
        try:
            self.conn.close()
        except Exception:
            pass
        self.conn = connect_db()

    def cursor(self):
        return self.conn.cursor()


def load_salt(path):
    if os.path.exists(path):
        with open(path, 'r', encoding='utf-8') as f:
            return f.read().strip()
    salt = os.urandom(16).hex()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(salt)
    os.chmod(path, 0o600)
    return salt


def hash_value(salt, value):
    return hashlib.sha256((salt + '|' + str(value)).encode('utf-8')).hexdigest()[:16]


def fetch_robot_names(db):
    try:
        with db.cursor() as cur:
            cur.execute('SELECT nickname FROM webcm.mgr_automation_robot')
            names = {str(row[0]).strip() for row in cur.fetchall() if str(row[0]).strip()}
            return names or set(ROBOT_FALLBACK)
    except Exception as exc:
        sys.stderr.write('读取机器人名单失败，使用内置名单：%s\n' % exc)
        return set(ROBOT_FALLBACK)


def fetch_batches(db, sql, params, batch, label):
    """按主键 id 分页；超时重连后重试同一页。"""
    last_id = 0
    total = 0
    while True:
        rows = None
        for attempt in range(4):
            try:
                with db.cursor() as cur:
                    cur.execute(sql, tuple(params) + (last_id, batch))
                    rows = cur.fetchall()
                break
            except Exception as exc:
                sys.stderr.write('%s 拉取失败（第 %d 次，id>%d）：%s\n' % (label, attempt + 1, last_id, exc))
                time.sleep(3 + attempt * 3)
                db.reconnect()
        if rows is None:
            raise RuntimeError('%s 连续失败，已停止' % label)
        if not rows:
            break
        for row in rows:
            yield row
        total += len(rows)
        last_id = int(rows[-1][0])
        if len(rows) < batch:
            break
        time.sleep(0.02)
    sys.stderr.write('%s 完成：%d 行\n' % (label, total))


def parse_remark(remark):
    if not remark:
        return None
    try:
        arr = str(remark).split('@')
        if len(arr) < 8:
            return None
        hand = json.loads(arr[7])
        if not isinstance(hand, list) or len(hand) < 2:
            hand = json.loads(arr[1])
        if not isinstance(hand, list) or len(hand) < 2:
            return None
        hand = [[int(c[0]), int(c[1])] for c in hand if isinstance(c, (list, tuple)) and len(c) >= 2]
        if len(hand) < 2:
            return None
        return {
            'final_state': arr[0],
            'hand': hand,
            'role': arr[6] if len(arr) > 6 else '',
            'turn_pai': arr[8] if len(arr) > 8 else '',
        }
    except Exception:
        return None


def load_rounds(db, start_date, end_date, batch):
    sql = """
        SELECT id, roomID, rounds, user_guuid, remark
        FROM kbedm.usr_round_score
        WHERE date BETWEEN %s AND %s AND id > %s
        ORDER BY id LIMIT %s
    """
    rows = {}
    round_players = {}
    parsed_ok = 0
    parsed_bad = 0
    for rid, room, rnd, uid, remark in fetch_batches(db, sql, [start_date, end_date], batch, 'round_score'):
        key = (int(room), int(rnd), str(uid))
        info = parse_remark(remark)
        if info is None:
            parsed_bad += 1
            continue
        parsed_ok += 1
        rows[key] = info
        round_players.setdefault((int(room), int(rnd)), set()).add(str(uid))
    return rows, round_players, parsed_ok, parsed_bad


def load_actions(db, start_date, end_date, batch, limit):
    sql = """
        SELECT id, roomID, date, time, user_name, user_guuid, round_count,
               xiazhu_count, xiazhu_type, xiazhu_score, money_score, player_number
        FROM kbedm.usr_paipu_log
        WHERE date BETWEEN %s AND %s AND id > %s
        ORDER BY id LIMIT %s
    """
    actions = []
    for row in fetch_batches(db, sql, [start_date, end_date], batch, 'paipu_log'):
        (aid, room, date, tm, name, uid, rnd, bet_round, atype, bet_score,
         money_score, seat) = row
        actions.append({
            'id': int(aid),
            'room': int(room),
            'date': str(date),
            'time': str(tm),
            'name': str(name),
            'uid': str(uid),
            'round': int(rnd),
            'bet_round': int(bet_round or 0),
            'action': str(atype),
            'bet_score': int(bet_score or 0),
            'money_score': int(money_score or 0),
            'seat': int(seat or 0),
        })
        if limit and len(actions) >= limit:
            break
    actions.sort(key=lambda x: (x['room'], x['round'], x['id']))
    return actions


def is_test_account(name):
    low = name.lower()
    return ('测试' in name) or ('test' in low) or ('worker' in low)


def weekday_of(date_text):
    try:
        return dt.datetime.strptime(date_text, '%Y-%m-%d').weekday()
    except Exception:
        return 0


def build_rows(actions, rounds, round_players, robots, salt, exclude_test=True):
    rows = []
    skipped = {
        'robot': 0, 'test': 0, 'bad_action': 0, 'bad_bet_round': 0,
        'missing_round': 0, 'bad_hand': 0,
    }
    groups = {}
    for a in actions:
        groups.setdefault((a['room'], a['round']), []).append(a)

    for (room, rnd), group in groups.items():
        group.sort(key=lambda x: x['id'])
        start_players = set(round_players.get((room, rnd), set()))
        if not start_players:
            start_players = {a['uid'] for a in group}
        active = set(start_players)
        unit_candidates = [a['bet_score'] for a in group
                           if a['action'] in ('丢', '休', '跟') and a['bet_score'] > 0]
        unit = min(unit_candidates) if unit_candidates else 1
        if unit <= 0:
            unit = 1
        pot = 0
        counters = {'丢': 0, '休': 0, '跟': 0, '敲': 0, '大': 0}
        own_last = {}
        own_count = {}
        player_bets = {}
        last_bet = 0
        last_action = 'none'
        last_actor = None
        seq_index = 0

        for a in group:
            actor = a['uid']
            action = a['action']
            if action not in ACTION_TO_ID:
                skipped['bad_action'] += 1
                continue
            if a['bet_round'] not in (1, 2, 3):
                skipped['bad_bet_round'] += 1
                if a['bet_score'] > 0:
                    player_bets[actor] = max(player_bets.get(actor, 0), a['bet_score'])
                if action in ('跟', '敲', '大'):
                    last_bet = a['bet_score']
                continue
            if a['name'] in robots:
                skipped['robot'] += 1
                continue
            if exclude_test and is_test_account(a['name']):
                skipped['test'] += 1
                continue

            info = rounds.get((room, rnd, actor))
            if info is None:
                skipped['missing_round'] += 1
                # 仍然推进序列，保证后续动作的历史正确
                counters[action] += 1
                if action == '丢':
                    active.discard(actor)
                if a['bet_score'] > 0:
                    player_bets[actor] = max(player_bets.get(actor, 0), a['bet_score'])
                if action in ('跟', '敲', '大'):
                    last_bet = a['bet_score']
                last_action, last_actor = action, actor
                own_last[actor] = action
                own_count[actor] = own_count.get(actor, 0) + 1
                seq_index += 1
                continue

            hand = info['hand']
            n = min(2 + (a['bet_round'] - 1), len(hand))
            if n < 2:
                skipped['bad_hand'] += 1
                counters[action] += 1
                if action == '丢':
                    active.discard(actor)
                if a['bet_score'] > 0:
                    player_bets[actor] = max(player_bets.get(actor, 0), a['bet_score'])
                if action in ('跟', '敲', '大'):
                    last_bet = a['bet_score']
                last_action, last_actor = action, actor
                own_last[actor] = action
                own_count[actor] = own_count.get(actor, 0) + 1
                seq_index += 1
                continue

            stats = hand_stats(hand[:n])
            if stats is None:
                skipped['bad_hand'] += 1
                counters[action] += 1
                if action == '丢':
                    active.discard(actor)
                if a['bet_score'] > 0:
                    player_bets[actor] = max(player_bets.get(actor, 0), a['bet_score'])
                if action in ('跟', '敲', '大'):
                    last_bet = a['bet_score']
                last_action, last_actor = action, actor
                own_last[actor] = action
                own_count[actor] = own_count.get(actor, 0) + 1
                seq_index += 1
                continue

            players_start = max(len(start_players), 1)
            players_left = max(len(active), 1)
            seat = a['seat']
            my_bet_before = player_bets.get(actor, 0)
            table_bet_before = max(player_bets.values()) if player_bets else 0
            pot_total_before = sum(player_bets.values())
            others = [v for k, v in player_bets.items() if k != actor]
            max_other_bet = max(others) if others else 0
            is_bet_action = action in ('跟', '大', '敲')
            target_total = a['bet_score'] if is_bet_action and a['bet_score'] > 0 else 0
            paid = max(0, target_total - my_bet_before) if is_bet_action else 0
            money_before = max(a['money_score'], 0) + paid
            call_amount = max(0, table_bet_before - my_bet_before)
            pot_odds = call_amount / float(pot_total_before + call_amount) if (pot_total_before + call_amount) > 0 else 0.0
            action3 = 0 if action == '丢' else (1 if action == '休' else 2)
            pot_before = pot
            row = {
                'date': a['date'],
                'room': room,
                'round': rnd,
                'action_id': a['id'],
                'user_hash': hash_value(salt, actor),
                'label': ACTION_TO_ID[action],
                'label_name': action,
                # 手牌
                'card_count': stats['card_count'],
                'fen_hi': stats['fen_hi'],
                'fen_lo': stats['fen_lo'],
                'fen_diff': stats['fen_diff'],
                'first_pair_fen': stats['first_pair_fen'],
                'best3_fen': stats['best3_fen'],
                'max_single': stats['max_single'],
                'min_single': stats['min_single'],
                'is_pair': stats['is_pair'],
                'hi_is_special': stats['hi_is_special'],
                'has_2': stats['has_2'],
                'has_8': stats['has_8'],
                'has_9': stats['has_9'],
                'has_q': stats['has_q'],
                'first_has_2': stats['first_has_2'],
                'first_has_8': stats['first_has_8'],
                'first_has_9': stats['first_has_9'],
                'first_has_q': stats['first_has_q'],
                'hand_is_big': stats['hand_is_big'],
                'protect_big': stats['protect_big'],
                'grade': stats['grade'],
                'main_count': stats['main_count'],
                'hi_name_id': stats['hi_name_id'],
                'lo_name_id': stats['lo_name_id'],
                # 局面（全部为决策时可得）
                'bet_round': a['bet_round'],
                'is_last_round': 1 if a['bet_round'] >= 3 else 0,
                'bet_amount': call_amount,
                'money_left': money_before,
                'bet_ratio': round(call_amount / float(max(money_before, 1)), 4),
                'unit': unit,
                'bet_units': round(call_amount / float(unit), 4),
                'pot_amount': table_bet_before,
                'pot_ratio': round(pot_total_before / float(max(money_before, 1)), 4),
                'players_start': players_start,
                'players_left': players_left,
                'position': round(seat / float(max(players_start - 1, 1)), 4),
                'seat': seat,
                'is_banker': 1 if '庄' in str(info['role']) else 0,
                'action_index': seq_index,
                'is_first_to_act': 1 if seq_index == 0 else 0,
                'raises_so_far': counters['大'],
                'folds_so_far': counters['丢'],
                'calls_so_far': counters['跟'],
                'rests_so_far': counters['休'],
                'knocks_so_far': counters['敲'],
                'prev_actor_is_me': 1 if last_actor == actor else 0,
                'own_action_count': own_count.get(actor, 0),
                'hour': int(a['time'][:2]) if len(a['time']) >= 2 and a['time'][:2].isdigit() else 0,
                'weekday': weekday_of(a['date']),
                'round_number': rnd,
                'prev_action': last_action,
                'own_last_action': own_last.get(actor, 'none'),
                # v6 金额标签/特征
                'action3': action3,
                'target_total': target_total,
                'target_units': round(target_total / float(unit), 4),
                'paid': paid,
                'my_bet_before': my_bet_before,
                'table_bet_before': table_bet_before,
                'pot_total_before': pot_total_before,
                'call_amount': call_amount,
                'max_other_bet': max_other_bet,
                'last_bet': last_bet,
                'money_before': money_before,
                'pot_odds': round(pot_odds, 4),
                'my_bet_ratio': round(my_bet_before / float(max(money_before, 1)), 4),
                'stack_units': round(money_before / float(unit), 4),
                'table_units': round(table_bet_before / float(unit), 4),
                'pot_units': round(pot_total_before / float(unit), 4),
            }
            rows.append(row)

            counters[action] += 1
            if action == '丢':
                active.discard(actor)
            if is_bet_action and target_total > 0:
                player_bets[actor] = target_total
                last_bet = target_total
            elif a['bet_score'] > 0:
                player_bets[actor] = max(player_bets.get(actor, 0), a['bet_score'])
            pot = max(pot, a['bet_score'])
            last_action, last_actor = action, actor
            own_last[actor] = action
            own_count[actor] = own_count.get(actor, 0) + 1
            seq_index += 1

    return rows, skipped


def audit(rows, actions_total, rounds_ok, rounds_bad, skipped, out_path):
    stats = {
        'generated_at': dt.datetime.now().isoformat(timespec='seconds'),
        'actions_total': actions_total,
        'rounds_parsed_ok': rounds_ok,
        'rounds_parse_failed': rounds_bad,
        'rows': len(rows),
        'skipped': skipped,
        'action_distribution': {},
        'bet_round_distribution': {},
        'date_distribution': {},
        'strong_2card_fold': {},
        'fold_rate_by_fen': {},
    }
    for row in rows:
        stats['action_distribution'][row['label_name']] = stats['action_distribution'].get(row['label_name'], 0) + 1
        stats['bet_round_distribution'][str(row['bet_round'])] = stats['bet_round_distribution'].get(str(row['bet_round']), 0) + 1
        stats['date_distribution'][row['date']] = stats['date_distribution'].get(row['date'], 0) + 1

    def _fold_block(block):
        total = sum(block.values())
        folds = block.get('丢', 0)
        return {'total': total, 'fold': folds, 'fold_rate': round(folds / float(total), 4) if total else None}

    for row in rows:
        if row['bet_round'] != 1:
            continue
        f = row['fen_hi']
        bucket = 'fen>=10' if f >= 10 else ('fen=9' if f == 9 else ('fen=8' if f == 8 else ('fen=7' if f == 7 else 'fen<=6')))
        stats['fold_rate_by_fen'].setdefault(bucket, {})
        stats['fold_rate_by_fen'][bucket][row['label_name']] = stats['fold_rate_by_fen'][bucket].get(row['label_name'], 0) + 1
        if f >= 9 or row['first_has_2'] or row['first_has_8'] or row['first_has_9'] or row['first_has_q']:
            stats['strong_2card_fold'][row['label_name']] = stats['strong_2card_fold'].get(row['label_name'], 0) + 1

    for bucket in stats['fold_rate_by_fen']:
        stats['fold_rate_by_fen'][bucket] = _fold_block(stats['fold_rate_by_fen'][bucket])
    stats['strong_2card_fold'] = _fold_block(stats['strong_2card_fold'])

    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)
    return stats


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--start-date', default='2026-11-22')
    parser.add_argument('--end-date', default='2026-12-05')
    parser.add_argument('--out-dir', default='/www/.xuanmanager/policy/data')
    parser.add_argument('--out-prefix', default='dataset_v1')
    parser.add_argument('--batch', type=int, default=20000)
    parser.add_argument('--limit', type=int, default=0, help='只处理前 N 条动作，用于审计')
    parser.add_argument('--exclude-test', type=int, default=1)
    args = parser.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    salt = load_salt(os.path.join(args.out_dir, 'policy_salt.txt'))
    db = DB()
    robots = fetch_robot_names(db)
    sys.stderr.write('排除机器人 %d 个\n' % len(robots))

    actions = load_actions(db, args.start_date, args.end_date, args.batch, args.limit)
    actions_total = len(actions)
    sys.stderr.write('动作 %d 条，开始读取局记录\n' % actions_total)

    rounds, round_players, rounds_ok, rounds_bad = load_rounds(
        db, args.start_date, args.end_date, args.batch)
    sys.stderr.write('局记录 %d 条（解析失败 %d）\n' % (rounds_ok, rounds_bad))

    rows, skipped = build_rows(actions, rounds, round_players, robots, salt,
                               exclude_test=bool(args.exclude_test))
    csv_path = os.path.join(args.out_dir, args.out_prefix + '.csv')
    fieldnames = ['date', 'room', 'round', 'action_id', 'user_hash',
                  'label', 'label_name'] + FEATURE_COLUMNS
    with open(csv_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, '') for k in fieldnames})

    audit_path = os.path.join(args.out_dir, args.out_prefix + '_audit.json')
    stats = audit(rows, actions_total, rounds_ok, rounds_bad, skipped, audit_path)
    stats['csv'] = csv_path
    sys.stderr.write(json.dumps(stats, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'csv': csv_path, 'audit': audit_path, 'rows': len(rows)}, ensure_ascii=False))


if __name__ == '__main__':
    main()
