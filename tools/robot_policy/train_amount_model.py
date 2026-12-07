#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""训练“丢/休/下注 + 下注金额”两段模型（v6）。

不依赖 role：跟/大/敲统一为“下注到 target_total”，target_total 来自
usr_paipu_log.xiazhu_score（本人动作后的累计下注总额）。
只在正式服务器上运行，输入 build_dataset.py 生成的 dataset_v6.csv。
"""
import argparse
import collections
import datetime as dt
import json
import os

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    log_loss,
    mean_absolute_error,
    median_absolute_error,
)

from train_model import (
    PERSONA_FEATURES,
    add_onehots,
    apply_persona,
    export_tree,
    fit_personas,
    persona_stats,
)

ACTION_LABELS = ['丢', '休', '下注']
HAND_FEATURES = [
    'card_count', 'fen_hi', 'fen_lo', 'fen_diff', 'first_pair_fen', 'best3_fen',
    'max_single', 'min_single', 'is_pair', 'hi_is_special',
    'has_2', 'has_8', 'has_9', 'has_q',
    'first_has_2', 'first_has_8', 'first_has_9', 'first_has_q',
    'hand_is_big', 'protect_big',
]
STATE_FEATURES = [
    'bet_round', 'is_last_round', 'bet_amount', 'call_amount',
    'money_left', 'bet_ratio', 'unit', 'bet_units',
    'table_bet_before', 'table_units',
    'pot_amount', 'pot_total_before', 'pot_units', 'pot_ratio', 'pot_odds',
    'my_bet_before', 'my_bet_ratio', 'max_other_bet', 'last_bet',
    'players_start', 'players_left', 'position', 'seat', 'is_banker',
    'folds_so_far', 'own_action_count', 'hour', 'weekday', 'round_number',
]
OWN_ACTION_COLUMNS = ['own_last_action']


def feature_columns(df):
    cols = list(HAND_FEATURES) + list(STATE_FEATURES)
    for cat in ['none', '丢', '休', '跟', '敲', '大']:
        cols.append('own_last_action_' + cat)
    cols.extend(PERSONA_FEATURES)
    cols.extend([c for c in df.columns if c.startswith('persona_') and c[8:].isdigit()])
    return [c for c in cols if c in df.columns]


def amount_sample_weights(df):
    counts = df.groupby('user_hash')['action3'].transform('size').astype(float)
    w = 1.0 / np.sqrt(np.maximum(counts.values, 1.0))
    return np.clip(w / w.mean(), 0.2, 5.0)


def predict_action_json(payload, X):
    n = len(X)
    k = len(payload['action_classes'])
    scores = [[0.0] * k for _ in range(n)]
    rows = X.values
    for tree in payload['action_trees']:
        c = tree['c']
        root = tree['n']
        for i in range(n):
            node = root
            while 'v' not in node:
                node = node['l'] if rows[i][node['f']] <= node['t'] else node['r']
            scores[i][c] += node['v']
    out = []
    for row in scores:
        m = max(row)
        exps = [np.exp(v - m) for v in row]
        s = sum(exps)
        out.append([v / s for v in exps])
    return np.asarray(out)


def predict_amount_json(payload, X):
    rows = X.values
    preds = np.zeros(len(X), dtype=float)
    for tree in payload['amount']['trees']:
        root = tree['n']
        for i in range(len(X)):
            node = root
            while 'v' not in node:
                node = node['l'] if rows[i][node['f']] <= node['t'] else node['r']
            preds[i] += node['v']
    return np.expm1(np.maximum(preds, -20.0))


def action_eval(name, y_true, proba):
    pred = np.argmax(proba, axis=1)
    out = {
        'rows': int(len(y_true)),
        'accuracy': round(float(accuracy_score(y_true, pred)), 4),
        'logloss': round(float(log_loss(y_true, proba, labels=list(range(3)))), 4),
        'actual_distribution': {ACTION_LABELS[i]: int((y_true == i).sum()) for i in range(3)},
        'pred_distribution': {ACTION_LABELS[i]: int((pred == i).sum()) for i in range(3)},
    }
    print('\n== %s action ==' % name)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    print(classification_report(y_true, pred, labels=list(range(3)), target_names=ACTION_LABELS, digits=3))
    print(confusion_matrix(y_true, pred, labels=list(range(3))))
    return out


def amount_eval(name, actual, pred_units):
    actual = np.asarray(actual, dtype=float)
    pred_units = np.asarray(pred_units, dtype=float)
    buckets = [0, 10, 30, 60, 100, 200, 500, 1000, 10 ** 9]
    out = {
        'rows': int(len(actual)),
        'mae': round(float(mean_absolute_error(actual, pred_units)), 3),
        'median_ae': round(float(median_absolute_error(actual, pred_units)), 3),
        'actual_mean': round(float(np.mean(actual)), 3),
        'pred_mean': round(float(np.mean(pred_units)), 3),
        'actual_median': round(float(np.median(actual)), 3),
        'pred_median': round(float(np.median(pred_units)), 3),
        'buckets': [],
    }
    for lo, hi in zip(buckets[:-1], buckets[1:]):
        mask = (actual >= lo) & (actual < hi)
        if mask.any():
            out['buckets'].append({
                'range': '%s-%s' % (lo, hi if hi < 10 ** 9 else 'inf'),
                'rows': int(mask.sum()),
                'actual_median': round(float(np.median(actual[mask])), 3),
                'pred_median': round(float(np.median(pred_units[mask])), 3),
            })
    print('\n== %s amount ==' % name)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return out


def export_model(action_model, amount_model, feature_names, centroids, metrics, out_path, version):
    action_dump = action_model.booster_.dump_model()
    per_iter = int(action_dump.get('num_tree_per_iteration') or 3)
    action_trees = []
    for idx, tree in enumerate(action_dump['tree_info']):
        action_trees.append({'c': idx % per_iter, 'n': export_tree(tree['tree_structure'])})

    amount_dump = amount_model.booster_.dump_model()
    amount_trees = [{'n': export_tree(tree['tree_structure'])} for tree in amount_dump['tree_info']]

    payload = {
        'version': version,
        'kind': 'amount',
        'created_at': dt.datetime.now().isoformat(timespec='seconds'),
        'action_classes': ACTION_LABELS,
        'feature_names': feature_names,
        'persona_features': PERSONA_FEATURES,
        'persona_centroids': [[round(float(v), 6) for v in row] for row in centroids.tolist()],
        'action_trees': action_trees,
        'amount': {
            'transform': 'log1p',
            'trees': amount_trees,
        },
        'metrics': metrics,
    }
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(payload, f, ensure_ascii=False, separators=(',', ':'))
    return payload


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--data', required=True)
    parser.add_argument('--model-out', required=True)
    parser.add_argument('--run-dir', default='/www/.xuanmanager/policy/runs/v6')
    parser.add_argument('--personas', type=int, default=4)
    parser.add_argument('--version', default='human_policy_v6')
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
    cols = feature_columns(df)
    print('features', len(cols))

    X = df[cols].fillna(0.0).astype(float)
    y_action = df['action3'].astype(int).values
    bet_mask = (df['action3'] == 2) & (df['target_total'] > 0)
    target = np.log1p(df['target_total'].astype(float).values)
    w = amount_sample_weights(df)

    X_train, X_valid, X_test = X[train_mask.values], X[valid_mask.values], X[test_mask.values]
    ya_train, ya_valid, ya_test = y_action[train_mask.values], y_action[valid_mask.values], y_action[test_mask.values]
    wt_train = w[train_mask.values]
    wa_train, wa_valid, wa_test = w[bet_mask & train_mask], w[bet_mask & valid_mask], w[bet_mask & test_mask]
    am_train, am_valid, am_test = bet_mask & train_mask, bet_mask & valid_mask, bet_mask & test_mask
    yt_train, yt_valid, yt_test = target[am_train], target[am_valid], target[am_test]

    action_model = lgb.LGBMClassifier(
        objective='multiclass',
        num_class=3,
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
            'eval_set': [(X_valid, ya_valid)],
            'eval_metric': 'multi_logloss',
            'early_stopping_rounds': 50,
            'verbose': 50,
        }
    action_model.fit(X_train, ya_train, sample_weight=wt_train, **fit_kwargs)

    amount_model = lgb.LGBMRegressor(
        objective='regression_l1',
        n_estimators=1000,
        learning_rate=0.05,
        num_leaves=31,
        min_child_samples=50,
        subsample=0.8,
        colsample_bytree=0.8,
        reg_lambda=1.0,
        random_state=42,
        n_jobs=8,
    )
    amount_fit_kwargs = {}
    if am_valid.sum() > 0:
        amount_fit_kwargs = {
            'eval_set': [(X[am_valid], yt_valid)],
            'eval_metric': 'l1',
            'early_stopping_rounds': 50,
            'verbose': 50,
        }
    amount_model.fit(X[am_train], yt_train, sample_weight=wa_train, **amount_fit_kwargs)

    metrics = {
        'kind': 'amount',
        'features': cols,
        'persona': persona_info,
        'split': {'train': int(train_mask.sum()), 'valid': int(valid_mask.sum()), 'test': int(test_mask.sum())},
        'bet_rows': {'train': int(am_train.sum()), 'valid': int(am_valid.sum()), 'test': int(am_test.sum())},
    }
    if len(X_valid) > 0:
        proba_valid = action_model.predict_proba(X_valid)
        metrics['valid_action'] = action_eval('valid', ya_valid, proba_valid)
        if am_valid.sum() > 0:
            pred_valid = amount_model.predict(X[am_valid])
            metrics['valid_amount'] = amount_eval('valid', df.loc[am_valid, 'target_total'].values, np.expm1(pred_valid))
    if len(X_test) > 0:
        proba_test = action_model.predict_proba(X_test)
        metrics['test_action'] = action_eval('test', ya_test, proba_test)
        if am_test.sum() > 0:
            pred_test = amount_model.predict(X[am_test])
            metrics['test_amount'] = amount_eval('test', df.loc[am_test, 'target_total'].values, np.expm1(pred_test))

    imp = sorted(zip(cols, action_model.feature_importances_), key=lambda x: -x[1])[:30]
    metrics['top_features'] = [[n, int(v)] for n, v in imp]
    print('\ntop features:', metrics['top_features'])

    with open(os.path.join(args.run_dir, 'metrics.json'), 'w', encoding='utf-8') as f:
        json.dump(metrics, f, ensure_ascii=False, indent=2)
    pd.DataFrame(imp, columns=['feature', 'importance']).to_csv(
        os.path.join(args.run_dir, 'feature_importance.csv'), index=False)

    payload = export_model(action_model, amount_model, cols, centroids, metrics, args.model_out, args.version)
    if len(X_valid) > 0:
        n = min(200, len(X_valid))
        ref = action_model.predict_proba(X_valid.iloc[:n])
        got = predict_action_json(payload, X_valid.iloc[:n])
        action_diff = float(np.max(np.abs(ref - got)))
        amount_diff = 0.0
        valid_bet_idx = np.where(am_valid)[0][:n]
        if len(valid_bet_idx) > 0:
            ref_amt = np.expm1(amount_model.predict(X.iloc[valid_bet_idx]))
            got_amt = predict_amount_json(payload, X.iloc[valid_bet_idx])
            amount_diff = float(np.max(np.abs(ref_amt - got_amt)))
        print('export check action_diff', action_diff, 'amount_diff', amount_diff)
        payload['metrics']['export_check'] = {
            'action_max_abs_diff': round(action_diff, 8),
            'amount_max_abs_diff': round(amount_diff, 4),
        }
        with open(args.model_out, 'w', encoding='utf-8') as f:
            json.dump(payload, f, ensure_ascii=False, separators=(',', ':'))
    print('model saved', args.model_out,
          'action_trees', len(payload['action_trees']),
          'amount_trees', len(payload['amount']['trees']))


if __name__ == '__main__':
    main()
