#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""训练真人动作先验模型，并导出 worker 可用的 JSON。

只在正式服务器上运行。输入是 build_dataset.py 生成的 CSV；
输出模型 JSON（不含玩家明细）、指标和特征重要性。

用法：
  /www/.xuanmanager/policy/venv/bin/python train_model.py \
      --data /www/.xuanmanager/policy/data/dataset_v1.csv \
      --model-out /www/.xuanmanager/policy/models/human_policy_v1.json \
      --run-dir /www/.xuanmanager/policy/runs/v1
"""
import argparse
import collections
import datetime as dt
import json
import os

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, log_loss
from sklearn.preprocessing import StandardScaler

LABELS = ['丢', '休', '跟', '敲', '大']
ACTION_COLUMNS = ['prev_action', 'own_last_action']
ACTION_CATEGORIES = ['none', '丢', '休', '跟', '敲', '大']
PERSONA_FEATURES = [
    'p_fold_rate', 'p_rest_rate', 'p_call_rate', 'p_knock_rate', 'p_raise_rate',
    'p_early_fold_rate', 'p_avg_bet_ratio', 'p_avg_action_index', 'p_avg_players_left',
]
APPROX_LEGAL_FEATURES = ['legal_diu', 'legal_xiu', 'legal_gen', 'legal_qiao', 'legal_da']


def add_approx_legal(df):
    """近似合法动作：真实数据没有 role 串，用动作序列/注额近似。

    关键场景：自己已经「大」过、上一手又是别人「跟/大」，再行动时游戏里常常不给「跟」，
    只用丢/休/敲/大。这个近似能在训练里提供 legal_gen=0 的样本。
    """
    prev = df.get('prev_action')
    own = df.get('own_last_action')
    prev = prev.astype(str) if prev is not None else pd.Series(['none'] * len(df), index=df.index)
    own = own.astype(str) if own is not None else pd.Series(['none'] * len(df), index=df.index)
    bet = pd.to_numeric(df.get('bet_amount'), errors='coerce').fillna(0)
    df['legal_diu'] = 1
    df['legal_xiu'] = 1
    df['legal_gen'] = ((prev.isin(['跟', '大'])) & (own != '大') & (bet > 0)).astype(int)
    df['legal_da'] = 1
    df['legal_qiao'] = 0
    return df


def add_binary(df):
    for label in LABELS:
        df['is_' + label] = (df['label_name'] == label).astype(float)
    return df


def persona_stats(df):
    """按玩家聚合风格；只用训练集统计，验证/测试玩家按最近簇分配。"""
    d = add_binary(df.copy())
    g = d.groupby('user_hash')
    out = pd.DataFrame({
        'p_fold_rate': g['is_丢'].mean(),
        'p_rest_rate': g['is_休'].mean(),
        'p_call_rate': g['is_跟'].mean(),
        'p_knock_rate': g['is_敲'].mean(),
        'p_raise_rate': g['is_大'].mean(),
        'p_avg_bet_ratio': g['bet_ratio'].mean(),
        'p_avg_action_index': g['action_index'].mean(),
        'p_avg_players_left': g['players_left'].mean(),
        'p_action_count': g.size(),
    })
    early = d[d['bet_round'] == 1].groupby('user_hash')['is_丢'].mean()
    out['p_early_fold_rate'] = early.reindex(out.index).fillna(out['p_fold_rate'])
    return out


def fit_personas(train_stats, k):
    scaler = StandardScaler()
    x = scaler.fit_transform(train_stats[PERSONA_FEATURES].values)
    model = KMeans(n_clusters=k, random_state=42, n_init=10)
    labels = model.fit_predict(x)
    centroids = scaler.inverse_transform(model.cluster_centers_)
    return scaler, model, labels, centroids


def apply_persona(df, train_stats, scaler, kmeans, centroids):
    """训练玩家用其统计分簇；未见玩家用最近簇，连续特征统一用簇中心，贴近运行时。"""
    out = df.copy()
    out['persona_cluster'] = 0
    for feat_idx, feat in enumerate(PERSONA_FEATURES):
        out[feat] = 0.0

    known = set(train_stats.index)
    known_mask = out['user_hash'].isin(known)
    if known_mask.any():
        rows = out.loc[known_mask, 'user_hash']
        label_map = getattr(apply_persona, '_labels', {})
        out.loc[known_mask, 'persona_cluster'] = rows.map(label_map).fillna(0).astype(int).values
        for feat_idx, feat in enumerate(PERSONA_FEATURES):
            out.loc[known_mask, feat] = out.loc[known_mask, 'persona_cluster'].map(
                {i: centroids[i][feat_idx] for i in range(len(centroids))}).values

    unknown_mask = ~known_mask
    if unknown_mask.any():
        split_stats = persona_stats(out.loc[unknown_mask])
        if len(split_stats) > 0:
            x = scaler.transform(split_stats[PERSONA_FEATURES].values)
            clusters = kmeans.predict(x)
            cluster_map = dict(zip(split_stats.index, clusters))
            out.loc[unknown_mask, 'persona_cluster'] = out.loc[unknown_mask, 'user_hash'].map(cluster_map).fillna(0).astype(int).values
            for feat_idx, feat in enumerate(PERSONA_FEATURES):
                out.loc[unknown_mask, feat] = out.loc[unknown_mask, 'persona_cluster'].map(
                    {i: centroids[i][feat_idx] for i in range(len(centroids))}).values

    for c in range(len(centroids)):
        out['persona_%d' % c] = (out['persona_cluster'] == c).astype(float)
    return out


def add_onehots(df):
    for col in ACTION_COLUMNS:
        for cat in ACTION_CATEGORIES:
            df['%s_%s' % (col, cat)] = (df[col].astype(str) == cat).astype(float)
    return df


def feature_columns(df, runtime_safe=False, approx_mask=False, real_role=False):
    base = [
        'card_count', 'fen_hi', 'fen_lo', 'fen_diff', 'first_pair_fen', 'best3_fen',
        'max_single', 'min_single', 'is_pair', 'hi_is_special',
        'has_2', 'has_8', 'has_9', 'has_q',
        'first_has_2', 'first_has_8', 'first_has_9', 'first_has_q',
        'hand_is_big', 'protect_big',
        'bet_round', 'is_last_round', 'bet_amount', 'money_left', 'bet_ratio',
        'unit', 'bet_units', 'pot_amount', 'pot_ratio',
        'players_start', 'players_left', 'position', 'seat', 'is_banker',
        'action_index', 'is_first_to_act',
        'raises_so_far', 'folds_so_far', 'calls_so_far', 'rests_so_far', 'knocks_so_far',
        'prev_actor_is_me', 'own_action_count', 'hour', 'weekday', 'round_number',
    ]
    cols = list(base)
    for col in ACTION_COLUMNS:
        for cat in ACTION_CATEGORIES:
            cols.append('%s_%s' % (col, cat))
    cols.extend(PERSONA_FEATURES)
    cols.extend([c for c in df.columns if c.startswith('persona_') and c[8:].isdigit()])
    if approx_mask:
        cols.extend(APPROX_LEGAL_FEATURES)
    if real_role and 'role_known' in df.columns:
        cols.append('role_known')
    cols = [c for c in cols if c in df.columns]
    if runtime_safe:
        # worker 只能可靠拿到自己的动作、弃牌人数和余额/注额；其他玩家的动作类型拿不到。
        drop = {'action_index', 'is_first_to_act', 'raises_so_far', 'calls_so_far',
                'rests_so_far', 'knocks_so_far', 'prev_actor_is_me'}
        cols = [c for c in cols if c not in drop and not c.startswith('prev_action_')]
    return cols


def sample_weights(df, strong_weight=1.0, legal_strong_weight=1.0, role_weight=1.0):
    counts = df.groupby('user_hash')['label'].transform('size').astype(float)
    w = 1.0 / np.sqrt(np.maximum(counts.values, 1.0))
    w = np.clip(w / w.mean(), 0.2, 5.0)
    if strong_weight and strong_weight > 1:
        strong = ((df['protect_big'] == 1) | (df['fen_hi'] >= 13)).values
        w = np.where(strong, w * strong_weight, w)
        w = w / w.mean()
    if legal_strong_weight and legal_strong_weight > 1 and 'legal_gen' in df.columns:
        mask = ((df['legal_gen'] == 0).values
                & ((df['protect_big'] == 1).values | (df['fen_hi'] >= 13).values))
        w = np.where(mask, w * legal_strong_weight, w)
        w = w / w.mean()
    if role_weight and role_weight > 1 and 'role_known' in df.columns:
        mask = (df['role_known'] == 1).values
        w = np.where(mask, w * role_weight, w)
        w = w / w.mean()
    return w


def export_tree(node):
    if 'leaf_value' in node:
        return {'v': round(float(node['leaf_value']), 6)}
    return {
        'f': int(node['split_feature']),
        't': round(float(node['threshold']), 6),
        'l': export_tree(node['left_child']),
        'r': export_tree(node['right_child']),
    }


def json_tree_value(node, row):
    while 'v' not in node:
        node = node['l'] if row[node['f']] <= node['t'] else node['r']
    return node['v']


def predict_json(payload, X):
    import math
    n = len(X)
    k = len(payload['classes'])
    scores = [[0.0] * k for _ in range(n)]
    rows = X.values
    for tree in payload['trees']:
        c = tree['c']
        root = tree['n']
        for i in range(n):
            scores[i][c] += json_tree_value(root, rows[i])
    out = []
    for row in scores:
        m = max(row)
        exps = [math.exp(v - m) for v in row]
        s = sum(exps)
        out.append([v / s for v in exps])
    return np.asarray(out)


def export_model(model, feature_names, centroids, metrics, out_path, version):
    dump = model.booster_.dump_model()
    per_iter = int(dump.get('num_tree_per_iteration') or 5)
    trees = []
    for idx, tree in enumerate(dump['tree_info']):
        class_id = idx % per_iter
        trees.append({'c': class_id, 'n': export_tree(tree['tree_structure'])})

    payload = {
        'version': version,
        'created_at': dt.datetime.now().isoformat(timespec='seconds'),
        'classes': LABELS,
        'feature_names': feature_names,
        'persona_features': PERSONA_FEATURES,
        'persona_centroids': [[round(float(v), 6) for v in row] for row in centroids.tolist()],
        'trees': trees,
        'metrics': metrics,
    }
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(payload, f, ensure_ascii=False, separators=(',', ':'))
    return payload


def eval_block(name, y_true, proba):
    pred = np.argmax(proba, axis=1)
    out = {
        'rows': int(len(y_true)),
        'accuracy': round(float(accuracy_score(y_true, pred)), 4),
        'logloss': round(float(log_loss(y_true, proba, labels=list(range(5)))), 4),
        'actual_distribution': {LABELS[i]: int((y_true == i).sum()) for i in range(5)},
        'pred_distribution': {LABELS[i]: int((pred == i).sum()) for i in range(5)},
    }
    print('\n== %s ==' % name)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    print(classification_report(y_true, pred, labels=list(range(5)), target_names=LABELS, digits=3))
    print('confusion matrix (row=true, col=pred):')
    print(confusion_matrix(y_true, pred, labels=list(range(5))))
    return out


def strong_fold_report(df, proba, name):
    mask = (df['bet_round'] == 1) & (
        (df['fen_hi'] >= 9) | (df['first_has_2'] == 1) | (df['first_has_8'] == 1)
        | (df['first_has_9'] == 1) | (df['first_has_q'] == 1)
    )
    sub = df[mask]
    if len(sub) == 0:
        return {}
    pred = np.argmax(proba[mask.values], axis=1)
    actual_fold = float((sub['label'] == 0).mean())
    pred_fold = float((pred == 0).mean())
    out = {
        'rows': int(len(sub)),
        'actual_fold_rate': round(actual_fold, 4),
        'pred_fold_rate': round(pred_fold, 4),
    }
    print('\n%s 强牌前两圈弃牌率：%s' % (name, json.dumps(out, ensure_ascii=False)))
    return out


def fold_by_fen_report(df, proba, name):
    mask = (df['bet_round'] == 1)
    sub = df[mask]
    if len(sub) == 0:
        return {}
    pred = np.argmax(proba[mask.values], axis=1)
    out = {}
    for bucket, lo, hi in [('fen>=10', 10, 99), ('fen=9', 9, 9), ('fen=8', 8, 8), ('fen=7', 7, 7), ('fen<=6', 0, 6)]:
        m = (sub['fen_hi'] >= lo) & (sub['fen_hi'] <= hi)
        if not m.any():
            continue
        n = int(m.sum())
        out[bucket] = {
            'rows': n,
            'actual_fold_rate': round(float((sub.loc[m, 'label'] == 0).mean()), 4),
            'pred_fold_rate': round(float((pred[m.values] == 0).mean()), 4),
        }
    print('\n%s 前两圈弃牌率（按牌型分）：%s' % (name, json.dumps(out, ensure_ascii=False)))
    return out


def strong_action_report(df, proba, name):
    mask = (df['bet_round'] == 3).values & (
        (df['protect_big'] == 1).values | (df['fen_hi'] >= 13).values
    )
    sub = df[mask]
    if len(sub) == 0:
        return {}
    pred = np.argmax(proba[mask], axis=1)
    actual = {LABELS[i]: int((sub['label'].values == i).sum()) for i in range(5)}
    pred_dist = {LABELS[i]: int((pred == i).sum()) for i in range(5)}
    out = {
        'rows': int(len(sub)),
        'actual_distribution': actual,
        'pred_distribution': pred_dist,
        'actual_fold_rate': round(float((sub['label'].values == 0).mean()), 4),
        'pred_fold_rate': round(float((pred == 0).mean()), 4),
    }
    print('\n%s 四张强牌动作分布：%s' % (name, json.dumps(out, ensure_ascii=False)))
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--data', required=True)
    parser.add_argument('--model-out', required=True)
    parser.add_argument('--run-dir', default='/www/.xuanmanager/policy/runs/v1')
    parser.add_argument('--personas', type=int, default=4)
    parser.add_argument('--version', default='human_policy_v1')
    parser.add_argument('--runtime-safe', type=int, default=1,
                        help='只保留 worker 运行时可得的特征（默认 1）')
    parser.add_argument('--strong-weight', type=float, default=1.0,
                        help='四张强牌样本权重倍数，v2 建议 4')
    parser.add_argument('--approx-mask', type=int, default=0,
                        help='加入近似合法动作特征（v3）')
    parser.add_argument('--legal-strong-weight', type=float, default=1.0,
                        help='legal_gen=0 且四张强牌的样本额外权重（v4 建议 20）')
    parser.add_argument('--real-role', type=int, default=0,
                        help='使用 dataset_v5 的真实 role 列（role_known + legal_*）')
    parser.add_argument('--role-weight', type=float, default=1.0,
                        help='真实 role 样本的权重（v5 建议 20）')
    args = parser.parse_args()

    os.makedirs(args.run_dir, exist_ok=True)
    df = pd.read_csv(args.data)
    print('loaded', df.shape)
    df['date'] = df['date'].astype(str)

    dates = sorted(df['date'].unique())
    print('dates', dates[0], '..', dates[-1], 'n=', len(dates))
    train_mask = df['date'] <= '2026-11-26'
    valid_mask = df['date'] == '2026-11-27'
    test_mask = df['date'] >= '2026-11-28'
    if valid_mask.sum() < 1000:
        # 数据不足时退化为按日期比例切分
        cutoff = dates[max(0, int(len(dates) * 0.7) - 1)]
        train_mask = df['date'] <= cutoff
        valid_mask = df['date'] > cutoff
        test_mask = df['date'] > dates[-1]
    print('split', int(train_mask.sum()), int(valid_mask.sum()), int(test_mask.sum()))

    train_stats = persona_stats(df[train_mask])
    apply_persona._labels = {}
    scaler, kmeans, labels, centroids = fit_personas(train_stats, args.personas)
    apply_persona._labels = dict(zip(train_stats.index, labels))
    persona_sizes = collections.Counter(labels.tolist())
    persona_info = {
        'k': args.personas,
        'sizes': {str(i): int(persona_sizes.get(i, 0)) for i in range(args.personas)},
        'features': PERSONA_FEATURES,
        'centroids': [[round(float(v), 4) for v in row] for row in centroids.tolist()],
    }
    print('\npersona sizes:', persona_info['sizes'])
    print('persona centroids:', json.dumps(persona_info['centroids'], ensure_ascii=False))

    df = apply_persona(df, train_stats, scaler, kmeans, centroids)
    df = add_onehots(df)
    if args.approx_mask and not (args.real_role and 'role_known' in df.columns):
        df = add_approx_legal(df)
    cols = feature_columns(df, runtime_safe=bool(args.runtime_safe),
                           approx_mask=bool(args.approx_mask),
                           real_role=bool(args.real_role))
    print('features', len(cols), 'runtime_safe', bool(args.runtime_safe),
          'approx_mask', bool(args.approx_mask), 'real_role', bool(args.real_role))

    X = df[cols].fillna(0.0).astype(float)
    y = df['label'].astype(int).values
    w = sample_weights(df, args.strong_weight, args.legal_strong_weight, args.role_weight)
    X_train, y_train, w_train = X[train_mask.values], y[train_mask.values], w[train_mask.values]
    X_valid, y_valid = X[valid_mask.values], y[valid_mask.values]
    X_test, y_test = X[test_mask.values], y[test_mask.values]

    model = lgb.LGBMClassifier(
        objective='multiclass',
        num_class=5,
        n_estimators=800,
        learning_rate=0.05,
        num_leaves=31,
        min_child_samples=100,
        subsample=0.8,
        colsample_bytree=0.8,
        reg_lambda=1.0,
        random_state=42,
        n_jobs=8,
        class_weight='balanced',
    )
    fit_kwargs = {}
    if len(X_valid) > 0:
        fit_kwargs = {
            'eval_set': [(X_valid, y_valid)],
            'eval_metric': 'multi_logloss',
            'early_stopping_rounds': 50,
            'verbose': 50,
        }
    model.fit(X_train, y_train, sample_weight=w_train, **fit_kwargs)

    metrics = {'runtime_safe': bool(args.runtime_safe), 'approx_mask': bool(args.approx_mask), 'real_role': bool(args.real_role), 'strong_weight': args.strong_weight, 'features': cols, 'persona': persona_info, 'split': {'train': int(train_mask.sum()), 'valid': int(valid_mask.sum()), 'test': int(test_mask.sum())}}
    if len(X_valid) > 0:
        proba_valid = model.predict_proba(X_valid)
        metrics['valid'] = eval_block('valid', y_valid, proba_valid)
        metrics['valid_strong_fold'] = strong_fold_report(df[valid_mask], proba_valid, 'valid')
        metrics['valid_fold_by_fen'] = fold_by_fen_report(df[valid_mask], proba_valid, 'valid')
        metrics['valid_strong_action'] = strong_action_report(df[valid_mask], proba_valid, 'valid')
    if len(X_test) > 0:
        proba_test = model.predict_proba(X_test)
        metrics['test'] = eval_block('test', y_test, proba_test)
        metrics['test_strong_fold'] = strong_fold_report(df[test_mask], proba_test, 'test')
        metrics['test_fold_by_fen'] = fold_by_fen_report(df[test_mask], proba_test, 'test')
        metrics['test_strong_action'] = strong_action_report(df[test_mask], proba_test, 'test')

    imp = sorted(zip(cols, model.feature_importances_), key=lambda x: -x[1])[:30]
    metrics['top_features'] = [[n, int(v)] for n, v in imp]
    print('\ntop features:', metrics['top_features'])

    with open(os.path.join(args.run_dir, 'metrics.json'), 'w', encoding='utf-8') as f:
        json.dump(metrics, f, ensure_ascii=False, indent=2)
    pd.DataFrame(imp, columns=['feature', 'importance']).to_csv(
        os.path.join(args.run_dir, 'feature_importance.csv'), index=False)

    payload = export_model(model, cols, centroids, metrics, args.model_out, args.version)
    if len(X_valid) > 0:
        n = min(200, len(X_valid))
        ref = model.predict_proba(X_valid.iloc[:n])
        got = predict_json(payload, X_valid.iloc[:n])
        diff = float(np.max(np.abs(ref - got)))
        print('export check max_abs_diff', diff)
        payload['metrics']['export_check'] = {'rows': n, 'max_abs_diff': round(diff, 8)}
        with open(args.model_out, 'w', encoding='utf-8') as f:
            json.dump(payload, f, ensure_ascii=False, separators=(',', ':'))
    print('model saved', args.model_out, 'trees', len(payload['trees']))


if __name__ == '__main__':
    main()
