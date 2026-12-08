# -*- coding: utf-8 -*-
'''A/B: srv-01(v6) vs srv-02(v7) 出牌分布 / 弃牌率 / 注额 / 结算。从最近一次模型加载开始统计。'''
import re, json, argparse
from collections import Counter, defaultdict

DECIDE_RE = re.compile(r'^worker\d+ \d\d:\d\d:\d\d: 第 \d+ 局出牌：(.+)$')
SETTLE_RE = re.compile(r'^worker\d+ \d\d:\d\d:\d\d: 第 \d+ 局结算 (-?\d+)')
TIER_RE = re.compile(r'牌力 (\d+)')
PRED_RE = re.compile(r'预测下注 (\d+)')
CALL_RE = re.compile(r'跟注 (\d+)')
MONEY_RE = re.compile(r'余额 (\d+)')
FALLBACK_RE = re.compile(r'WARN 轮到我 9\.5 秒还没出牌')
ERR_RE = re.compile(r'ERROR')

def action_of(rest):
    rest = rest.split(' ')[0]
    for sep in ('（', '；'):
        i = rest.find(sep)
        if i > 0:
            rest = rest[:i]
    return rest.strip()

def _secs(ts):
    import datetime
    return datetime.datetime.strptime(ts, '%Y-%m-%dT%H:%M:%S').timestamp()

def parse(path):
    lines = open(path, encoding='utf-8', errors='replace').read().splitlines()
    # 从最近一次全量重启（real client started 批次）之后开始统计
    TS_RE = re.compile(r'time=(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)')
    marks = []
    for i, ln in enumerate(lines):
        if 'real client started' in ln:
            m = TS_RE.search(ln)
            if m: marks.append((i, m.group(1)))
    start = 0
    if marks:
        last_ts = marks[-1][1]
        batch = [i for i, ts in marks if ts[:16] == last_ts[:16] or abs(_secs(ts) - _secs(last_ts)) <= 300]
        start = min(batch) if batch else marks[-1][0]
    s = {'actions': Counter(), 'tiers': defaultdict(Counter), 'reasons': Counter(),
         'settle': 0, 'rounds': 0, 'fallback': 0, 'errors': 0,
         'pred': [], 'calls': [], 'money': []}
    for ln in lines[start:]:
        if FALLBACK_RE.search(ln):
            s['fallback'] += 1; continue
        if ERR_RE.search(ln):
            s['errors'] += 1; continue
        m = SETTLE_RE.match(ln)
        if m:
            s['settle'] += int(m.group(1)); s['rounds'] += 1; continue
        m = DECIDE_RE.match(ln)
        if not m: continue
        act = action_of(m.group(1))
        if act.startswith('扯牌'):
            act = '扯牌'
        s['actions'][act] += 1
        tm = TIER_RE.search(ln)
        if tm: s['tiers'][int(tm.group(1))][act] += 1
        pm = PRED_RE.search(ln)
        if pm: s['pred'].append(int(pm.group(1)))
        cm = CALL_RE.search(ln)
        if cm: s['calls'].append(int(cm.group(1)))
        mm = MONEY_RE.search(ln)
        if mm: s['money'].append(int(mm.group(1)))
        for part in ln.split('；'):
            p = part.strip()
            if p.startswith(('弱牌', '主牌', '中牌', '强牌', '人多', '芒果', '天', '剩一家', '带地', '可喊', '九点', '烂牌', '牌力不足', '保留大对子', '外面最大', '大牌带', '已投', '近全下', '一般牌型', '看得到')):
                s['reasons'][p[:22]] += 1
                break
    return s

def ssum(a, b):
    c = Counter(a); c.update(b); return c

def summarize(name, s):
    total = sum(s['actions'].values())
    dist = {k: round(v / total * 100, 1) for k, v in s['actions'].most_common()} if total else {}
    hi = Counter()
    for t in range(10, 22): hi = ssum(hi, s['tiers'].get(t, Counter()))
    lo = Counter()
    for t in range(0, 8): lo = ssum(lo, s['tiers'].get(t, Counter()))
    def rate(c, k): 
        n = sum(c.values()); return round(c.get(k, 0) / n * 100, 1) if n else None
    d = s['actions']
    bets = [v for v in s['pred'] if v > 0]
    return {
        'node': name, 'decisions': total, 'distribution_pct': dist,
        'fold_high_tier_pct': rate(hi, '丢'), 'fold_low_tier_pct': rate(lo, '丢'),
        'raise_share_of_bets_pct': round(d.get('大', 0) / max(d.get('大', 0) + d.get('跟', 0) + d.get('敲', 0), 1) * 100, 1),
        'avg_pred_bet': round(sum(bets) / len(bets), 1) if bets else None,
        'median_pred_bet': sorted(bets)[len(bets) // 2] if bets else None,
        'settle_net': s['settle'], 'rounds_settled': s['rounds'],
        'fallback_9_5s': s['fallback'], 'errors': s['errors'],
        'top_reasons': s['reasons'].most_common(10),
    }

if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--out', default=''); a = ap.parse_args()
    base = '/www/.xuanmanager/logs/'
    res = [summarize('srv-01 (v6)', parse(base + 'agent-srv-01.out')),
           summarize('srv-02 (v7)', parse(base + 'agent-srv-02.out'))]
    text = json.dumps(res, ensure_ascii=False, indent=2)
    print(text)
    if a.out:
        open(a.out, 'w', encoding='utf-8').write(text)
