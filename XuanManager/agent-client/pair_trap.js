'use strict';

// 争输「陷阱牌」选择：服务端严格组模式 click=11+k 对应
// group k = next_order[i*N+k]（i=0..3）。
// 目标：前两张看起来能打，但整手排第 2/3，摊牌打不过第 1 组。
const strategy = require('./strategy');

function power(cards) {
  if (!Array.isArray(cards) || cards.length < 4) return null;
  const openFen = strategy.pairFen(cards[0], cards[1], {});
  const split = strategy.bestSplit(cards, {});
  if (!split || !split.maxmax || !split.maxmin) return null;
  const hiFen = split.maxmax.fen;
  const loFen = split.maxmin.fen;
  return {
    openFen,
    fullFen: Math.max(hiFen, loFen),
    lowFen: Math.min(hiFen, loFen),
    openName: strategy.pairName(cards[0], cards[1], {}),
    fullName: hiFen >= loFen ? split.maxmax.name : split.maxmin.name,
  };
}

function groups(nextOrder, playerCount) {
  const n = Number(playerCount) || 0;
  if (!Array.isArray(nextOrder) || n < 2 || nextOrder.length < 4 * n) return [];
  const out = [];
  for (let k = 0; k < n; k += 1) {
    const cards = [
      nextOrder[0 * n + k],
      nextOrder[1 * n + k],
      nextOrder[2 * n + k],
      nextOrder[3 * n + k],
    ];
    if (!cards.every((card) => Array.isArray(card) && card.length >= 2)) continue;
    const p = power(cards.map((card) => [Number(card[0]), Number(card[1])]));
    if (!p) continue;
    out.push(Object.assign({ k, cards }, p));
  }
  return out;
}

function choose(nextOrder, playerCount, options) {
  const opts = options || {};
  const all = groups(nextOrder, playerCount);
  if (all.length < 2) return null;
  all.sort((a, b) => (b.fullFen - a.fullFen) || (b.openFen - a.openFen) || (b.lowFen - a.lowFen));
  const best = all[0];
  const ranks = Array.isArray(opts.ranks) && opts.ranks.length ? opts.ranks : [1, 2];
  const minOpen = Number.isFinite(Number(opts.minOpen)) ? Number(opts.minOpen) : 8;
  const candidates = ranks
    .map((index) => all[index])
    .filter((group) => group && group.fullFen < best.fullFen && group.openFen >= minOpen);
  if (candidates.length === 0) return null;
  candidates.sort((a, b) => (b.openFen - a.openFen) || (b.fullFen - a.fullFen));
  return {
    target: candidates[0],
    best,
    groups: all,
    click: 11 + candidates[0].k,
    minOpen,
    ranks,
  };
}

function describe(group) {
  if (!group) return '无';
  return '组' + group.k + ' 开' + group.openFen + ' 整手' + group.fullFen
    + '（' + group.cards.map((card) => card[0] + ':' + card[1]).join(' ') + '）';
}

module.exports = {
  power,
  groups,
  choose,
  describe,
};
