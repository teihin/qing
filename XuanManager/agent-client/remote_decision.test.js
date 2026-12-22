'use strict';
// 本地自测：node remote_decision.test.js
// 用本机 mock HTTP 覆盖 locator.v1 请求、decision.v1 校验、超时与 409 错误。
const http = require('http');
const assert = require('assert');
const rd = require('./remote_decision');

(async () => {
  let lastReq = null;
  let mode = 'ok';
  const srv = http.createServer((req, res) => {
    let body = '';
    req.on('data', (c) => { body += c; });
    req.on('end', () => {
      lastReq = { url: req.url, auth: req.headers.authorization, body: JSON.parse(body) };
      if (mode === 'slow') {
        setTimeout(() => { res.writeHead(200, { 'Content-Type': 'application/json' }); res.end('{}'); }, 600);
        return;
      }
      if (mode === 'late_ok') {
        const b = lastReq.body;
        setTimeout(() => {
          res.writeHead(200, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ schema_version: 'decision.v1', request_id: b.request_id, policy_version: 'candidate_linear_v3', action: 'show', showlist: [[1, 2], [3, 4], [1, 9], [3, 8]], target_delay_ms: 100, room_id: b.room_id, round_id: b.expected_round_id, player_id: b.player_id, state: b.expected_state, turn_id: 't-late', snapshot_version: 's-late' }));
        }, 450);
        return;
      }
      const b = lastReq.body;
      const resp = {
        schema_version: 'decision.v1', request_id: b.request_id, policy_version: 'candidate_linear_v3',
        action: 'raise', amount: 80, showlist: null, target_delay_ms: 1200, action_probs: null,
        reason_code: 'model_sample', service_latency_ms: 2, room_id: b.room_id,
        round_id: b.expected_round_id, player_id: b.player_id, state: b.expected_state,
        turn_id: 't1', snapshot_version: 's1',
      };
      if (mode === 'bad_id') resp.request_id = 'wrong';
      if (mode === 'bad_show') { resp.action = 'show'; resp.showlist = [[1, 2]]; }
      if (mode === 'bad_amount') { resp.action = 'raise'; resp.amount = 0; }
      if (mode === 'err') {
        res.writeHead(409, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ schema_version: 'decision.v1', error: { code: 'snapshot_stale', message: 'stale' } }));
        return;
      }
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify(resp));
    });
  });
  await new Promise((resolve) => srv.listen(0, '127.0.0.1', resolve));
  const base = {
    baseUrl: 'http://127.0.0.1:' + srv.address().port, timeoutMs: 300,
    botId: 'bot-1', roomId: 100, playerId: '205040',
    expectedState: '东家_决策_第一次_下注_状态', expectedRoundId: 7, policyVersionExpected: 'candidate_linear_v3',
  };
  let r = await rd.decideRemote(base);
  assert(r.ok, JSON.stringify(r));
  assert.strictEqual(r.decision.action, 'raise');
  assert.strictEqual(lastReq.url, '/v1/decide');
  assert.strictEqual(lastReq.auth, undefined);
  assert.strictEqual(lastReq.body.schema_version, 'locator.v1');
  assert.strictEqual(lastReq.body.room_id, 100);
  assert.strictEqual(lastReq.body.expected_round_id, 7);
  assert.strictEqual(lastReq.body.own_cards, undefined);
  assert.strictEqual(lastReq.body.persona_id, 0);
  assert.strictEqual(rd.buildLocator({ personaId: 64 }).persona_id, 0);
  assert.strictEqual(rd.buildLocator({ personaId: 1.5 }).persona_id, 0);
  assert.strictEqual(rd.buildLocator({ personaId: 63 }).persona_id, 63);
  r = await rd.decideRemote(Object.assign({}, base, { personaId: 1 }));
  assert(r.ok);
  assert.strictEqual(lastReq.body.persona_id, 1);
  mode = 'bad_id'; r = await rd.decideRemote(base); assert.strictEqual(r.code, 'request_id_mismatch');
  mode = 'bad_show'; r = await rd.decideRemote(base); assert.strictEqual(r.code, 'invalid_showlist');
  mode = 'bad_amount'; r = await rd.decideRemote(base); assert.strictEqual(r.code, 'invalid_amount');
  mode = 'err'; r = await rd.decideRemote(base); assert.strictEqual(r.code, 'snapshot_stale'); assert.strictEqual(r.httpStatus, 409);
  mode = 'slow'; const t = Date.now(); r = await rd.decideRemote(base);
  assert.strictEqual(r.code, 'timeout'); assert(Date.now() - t < 550);
  // 超时后迟到响应只回调 onLateResponse，不改变主结果
  mode = 'late_ok';
  let lateGot = null;
  r = await rd.decideRemote(Object.assign({}, base, { timeoutMs: 200, onLateResponse: (res) => { lateGot = res; } }));
  assert.strictEqual(r.code, 'timeout');
  await new Promise((resolve) => setTimeout(resolve, 500));
  assert(lateGot && lateGot.ok && lateGot.decision && lateGot.decision.action === 'show');
  srv.close();
  console.log('remote_decision.test.js: OK');
})().catch((error) => { console.error(error); process.exit(1); });
