#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""冷启动评估：留出一批玩家，训练集里完全没有他们的数据。

用来回答「换一批没见过的玩家/机器人，模型还能不能像人」。
只读 dataset_v1.csv，不访问数据库。
"""
import argparse
import json
import os

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, classification_report, log_loss

from train_model import (
    LABELS, PERSONA_FEATURES, add_onehots, add_approx_legal, apply_persona, eval_block,
    feature_columns, fit_personas, fold_by_fen_report, persona_stats,
    sample_weights, strong_fold_report, strong_action_report,
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--data', required=True)
    parser.add_argument('--run-dir', default='/www/.xuanmanager/policy/runs/v1')
    parser.add_argument('--personas', type=int, default=4)
    parser.add_argument('--holdout', type=float, default=0.2)
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--strong-weight', type=float, default=1.0)
    parser.add_argument('--approx-mask', type=int, default=0)
    parser.add_argument('--legal-strong-weight', type=float, default=1.0)
    args = parser.parse_args()

    df = pd.read_csv(args.data)
    df['date'] = df['date'].astype(str)
    users = np.array(sorted(df['user_hash'].unique()))
    rng = np.random.RandomState(args.seed)
    rng.shuffle(users)
    n_test = max(1, int(len(users) * args.holdout))
    test_users = set(users[:n_test])
    train_users = set(users[n_test:])
    print('players train/test', len(train_users), len(test_users))

    # 严格一点：训练玩家 + 11-27 之前；测试玩家 + 11-28 之后
    train_mask = df['user_hash'].isin(train_users) & (df['date'] <= '2026-11-27')
    test_mask = df['user_hash'].isin(test_users) & (df['date'] >= '2026-11-28')
    if test_mask.sum() < 500:
        train_mask = df['user_hash'].isin(train_users)
        test_mask = df['user_hash'].isin(test_users)
    print('rows train/test', int(train_mask.sum()), int(test_mask.sum()))

    train_stats = persona_stats(df[train_mask])
    apply_persona._labels = {}
    scaler, kmeans, labels, centroids = fit_personas(train_stats, args.personas)
    apply_persona._labels = dict(zip(train_stats.index, labels))
    df = apply_persona(df, train_stats, scaler, kmeans, centroids)
    df = add_onehots(df)
    if args.approx_mask:
        df = add_approx_legal(df)
    cols = feature_columns(df, runtime_safe=True, approx_mask=bool(args.approx_mask))

    X = df[cols].fillna(0.0).astype(float)
    y = df['label'].astype(int).values
    w = sample_weights(df, args.strong_weight, args.legal_strong_weight)
    X_train, y_train, w_train = X[train_mask.values], y[train_mask.values], w[train_mask.values]
    X_test, y_test = X[test_mask.values], y[test_mask.values]

    model = lgb.LGBMClassifier(
        objective='multiclass', num_class=5, n_estimators=500,
        learning_rate=0.05, num_leaves=31, min_child_samples=100,
        subsample=0.8, colsample_bytree=0.8, reg_lambda=1.0,
        random_state=args.seed, n_jobs=8, class_weight='balanced',
    )
    model.fit(X_train, y_train, sample_weight=w_train)
    proba = model.predict_proba(X_test)
    metrics = {
        'players_train': len(train_users),
        'players_test': len(test_users),
        'rows_train': int(train_mask.sum()),
        'rows_test': int(test_mask.sum()),
        'test': eval_block('player_holdout', y_test, proba),
        'test_strong_fold': strong_fold_report(df[test_mask], proba, 'player_holdout'),
        'test_fold_by_fen': fold_by_fen_report(df[test_mask], proba, 'player_holdout'),
        'test_strong_action': strong_action_report(df[test_mask], proba, 'player_holdout'),
    }
    os.makedirs(args.run_dir, exist_ok=True)
    with open(os.path.join(args.run_dir, 'player_holdout.json'), 'w', encoding='utf-8') as f:
        json.dump(metrics, f, ensure_ascii=False, indent=2)
    print('saved', os.path.join(args.run_dir, 'player_holdout.json'))


if __name__ == '__main__':
    main()
