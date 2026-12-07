#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""用历史 raw log 的真实 role 给 dataset_v1 补充 role 特征。

只在正式服务器上运行。raw log 里 当前_玩家_消息 带真实 role；
按 guuid + 时间对齐 usr_paipu_log 的 action_id，再用 dataset_v1.csv 的特征。
"""
import glob
import json
import os
import re
import sys
from datetime import datetime, timedelta

import pandas as pd
import pymysql

from train_model import add_approx_legal


def db_env(name, default=''):
    return os.environ.get(name, default)


def connect():
    return pymysql.connect(
        host=db_env('XUAN_DB_HOST'), port=int(db_env('XUAN_DB_PORT') or 3306),
        user=db_env('XUAN_DB_USER'), password=db_env('XUAN_DB_PASSWORD'),
        connect_timeout=5, read_timeout=30, charset='utf8mb4')


def parse_role_flags(role):
    role = str(role or '')
    if role == '敲牌':
        return {'legal_diu': 1, 'legal_xiu': 0, 'legal_gen': 0, 'legal_qiao': 1, 'legal_da': 0}
    if len(role) < 6:
        return None
    return {
        'legal_diu': 0 if role[0] == '不' else 1,
        'legal_xiu': 0 if role[1] == '不' else 1,
        'legal_qiao': 1 if (role[2] != '不' and role[3] == '不') else 0,
        'legal_da': 0 if role[3] == '不' else 1,
        'legal_gen': 0 if role[4] == '不' else 1,
    }


def load_robot_guids(conn):
    cur = conn.cursor()
    cur.execute('SELECT nickname FROM webcm.mgr_automation_robot')
    names = [r[0] for r in cur.fetchall()]
    if not names:
        return set()
    cur.execute('SELECT sm_guuid FROM kbedm.tbl_Account WHERE sm_name IN (' + ','.join(['%s'] * len(names)) + ')', names)
    return {str(r[0]) for r in cur.fetchall()}


def load_role_samples(robot_guids):
    samples = {}
    for path in glob.glob('/tmp/xuanagent-game/*.log'):
        for line in open(path, encoding='utf-8', errors='ignore'):
            if '当前_玩家_消息' not in line:
                continue
            try:
                rec = json.loads(line)
            except Exception:
                continue
            if rec.get('name') != '状态鸡':
                continue
            try:
                data = json.loads(rec['args'][0])
            except Exception:
                continue
            if str(data.get('msg')) != '当前_玩家_消息':
                continue
            if str(data.get('is_action')) not in ('True', 'true'):
                continue
            uid = str(data.get('player_name') or '')
            role = str(data.get('role') or '')
            if not uid or uid in robot_guids or not role or role in ('等待', '玩家', '排队', '看牌', '搓牌'):
                continue
            at = str(rec.get('t') or '')
            if len(at) < 19:
                continue
            try:
                utc = datetime.strptime(at[:19], '%Y-%m-%dT%H:%M:%S')
            except Exception:
                continue
            cst = utc + timedelta(hours=8)
            key = (uid, cst.strftime('%Y-%m-%d'), cst.strftime('%H:%M:%S'), role,
                   str(data.get('state') or ''), str(data.get('gen_score') or ''),
                   str(data.get('money_score') or ''))
            samples[key] = {
                'uid': uid, 'role': role, 'date': cst.strftime('%Y-%m-%d'),
                'time': cst.strftime('%H:%M:%S'), 'state': data.get('state'),
                'event': data.get('event'), 'gen_score': data.get('gen_score'),
                'money': data.get('money_score'), 'seat': data.get('player_number'),
                'count_times': data.get('count_times'),
            }
    return list(samples.values())


def time_seconds(text):
    try:
        h, m, s = text.split(':')
        return int(h) * 3600 + int(m) * 60 + int(s)
    except Exception:
        return None


def main():
    data_path = sys.argv[1] if len(sys.argv) > 1 else '/www/.xuanmanager/policy/data/dataset_v1.csv'
    out_path = sys.argv[2] if len(sys.argv) > 2 else '/www/.xuanmanager/policy/data/dataset_v5.csv'
    conn = connect()
    robots = load_robot_guids(conn)
    samples = load_role_samples(robots)
    print('role_samples', len(samples), 'users', len({s['uid'] for s in samples}))
    if not samples:
        raise SystemExit('no role samples')

    users = sorted({s['uid'] for s in samples})
    dates = sorted({s['date'] for s in samples})
    cur = conn.cursor()
    sql = ('SELECT id,user_guuid,date,time FROM kbedm.usr_paipu_log WHERE user_guuid IN ('
           + ','.join(['%s'] * len(users)) + ') AND date IN (' + ','.join(['%s'] * len(dates)) + ')')
    cur.execute(sql, users + dates)
    actions = cur.fetchall()
    print('candidate_actions', len(actions))
    by_user_date = {}
    for aid, uid, date, tm in actions:
        sec = time_seconds(str(tm))
        if sec is None:
            continue
        by_user_date.setdefault((str(uid), str(date)), []).append((sec, int(aid)))

    matched = {}
    for sample in samples:
        sec = time_seconds(sample['time'])
        if sec is None:
            continue
        candidates = by_user_date.get((sample['uid'], sample['date']), [])
        best = None
        best_diff = 4
        for asec, aid in candidates:
            diff = abs(asec - sec)
            if diff < best_diff or (diff == best_diff and best is None):
                best_diff = diff
                best = aid
        if best is not None:
            matched[best] = sample
    print('matched_actions', len(matched))

    df = pd.read_csv(data_path)
    df = add_approx_legal(df)
    df['role_known'] = 0
    for col in ('legal_diu', 'legal_xiu', 'legal_gen', 'legal_qiao', 'legal_da'):
        df.loc[df['role_known'] == 0, col] = df.loc[df['role_known'] == 0, col].fillna(0)
    hit = 0
    for action_id, sample in matched.items():
        idx = df.index[df['action_id'] == action_id]
        if len(idx) == 0:
            continue
        flags = parse_role_flags(sample['role'])
        if not flags:
            continue
        i = idx[0]
        df.at[i, 'role_known'] = 1
        for k, v in flags.items():
            df.at[i, k] = v
        hit += 1
    print('role_rows_enriched', hit)
    df.to_csv(out_path, index=False)
    print('saved', out_path, 'rows', len(df), 'role_known', int(df['role_known'].sum()))


if __name__ == '__main__':
    main()
