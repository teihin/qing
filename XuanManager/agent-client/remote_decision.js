'use strict';

// 外部出牌决策器客户端（locator.v1 -> decision.v1）。
// 文档：服务器文档整理/传销扯旋客户端出牌决策器-客户端接口文档.md
// 客户端只上报房间/玩家/预期状态 locator，不发送手牌、role、余额、候选等；
// 完整局面由决策服务向游戏服只读快照接口获取。
// 本模块只负责：组 locator、HTTP 请求、响应 schema 校验；不负责本地决策/兜底。

const http = require('http');
const https = require('https');
const crypto = require('crypto');

const DECISION_ACTIONS = ['fold', 'rest', 'call', 'knock', 'roll', 'raise', 'show'];
const MAX_RESPONSE_BYTES = 64 * 1024;

function normalizeBaseUrl(raw) {
  let value = String(raw == null ? '' : raw).trim() || 'http://127.0.0.1:18092';
  if (!/^https?:\/\//i.test(value)) value = 'http://' + value;
  return value.replace(/\/+$/, '');
}

function newRequestId(botId, roomId, roundId, state) {
  const clean = (value, max) => String(value == null ? '' : value).replace(/[^A-Za-z0-9_.-]/g, '_').slice(0, max);
  const suffix = crypto.randomBytes(4).toString('hex');
  return [
    clean(botId, 24) || 'bot',
    clean(roomId, 16) || '0',
    clean(roundId, 16) || '0',
    clean(state, 20) || 'state',
    String(Date.now()) + '-' + suffix,
  ].join(':').slice(0, 128);
}

function normalizePersonaId(value) {
  if (value === undefined || value === null || String(value).trim() === '') return 0;
  const number = Number(value);
  if (!Number.isInteger(number)) return 0;
  return number >= 0 && number <= 63 ? number : 0;
}

function buildLocator(opts) {
  const o = opts || {};
  const body = {
    schema_version: 'locator.v1',
    request_id: String(o.requestId || ''),
    bot_id: String(o.botId || ''),
    room_id: Number(o.roomId) || 0,
    player_id: String(o.playerId == null ? '' : o.playerId),
    // 玩家性格编号 0..63：客户端 bot 配置传入，服务端透传到游戏服 state.v1 persona_id。
    // 0=默认/未设置；本客户端映射见 client.js PERSONA_ID_BY_PERSONALITY。
    persona_id: normalizePersonaId(o.personaId),
  };
  const expectedVersion = String(o.policyVersionExpected == null ? '' : o.policyVersionExpected).trim();
  if (expectedVersion !== '') body.policy_version_expected = expectedVersion;
  const expectedState = String(o.expectedState == null ? '' : o.expectedState).trim();
  if (expectedState !== '') body.expected_state = expectedState;
  const expectedRound = Number(o.expectedRoundId);
  if (Number.isFinite(expectedRound) && expectedRound > 0) body.expected_round_id = expectedRound;
  const expectedTurn = String(o.expectedTurnId == null ? '' : o.expectedTurnId).trim();
  if (expectedTurn !== '') body.expected_turn_id = expectedTurn;
  return body;
}

function isCard(card) {
  return Array.isArray(card) && card.length >= 2 && Number.isFinite(Number(card[0])) && Number.isFinite(Number(card[1]))
    && Number(card[1]) > 0;
}

// 校验 decision.v1 响应，并核对它与本次请求/客户端当前 locator 的一致性。
// 返回 { ok:true, decision } 或 { ok:false, code, httpStatus?, message? }。
function validateDecisionResponse(resp, expected, httpStatus) {
  const fail = (code, message) => ({ ok: false, code: code, httpStatus: httpStatus || 0, message: message || '' });
  if (resp == null || typeof resp !== 'object' || Array.isArray(resp)) return fail('invalid_response', '响应不是 JSON 对象');
  if (resp.schema_version !== 'decision.v1') return fail('invalid_response', 'schema_version 不是 decision.v1');
  if (resp.error && typeof resp.error === 'object') {
    return fail(String(resp.error.code || 'service_error'), String(resp.error.message || ''));
  }
  const ex = expected || {};
  if (String(resp.request_id || '') !== String(ex.requestId || '')) return fail('request_id_mismatch', 'request_id 未回显');
  if (typeof resp.policy_version !== 'string' || resp.policy_version.trim() === '') return fail('invalid_response', '缺少 policy_version');
  if (String(ex.policyVersionExpected || '').trim() !== '' && resp.policy_version !== String(ex.policyVersionExpected).trim()) {
    return fail('policy_version_mismatch', 'policy_version 不在允许版本内');
  }
  if (Number(resp.room_id) !== Number(ex.roomId)) return fail('context_mismatch', 'room_id 不一致');
  if (ex.expectedRoundId !== undefined && Number(resp.round_id) !== Number(ex.expectedRoundId)) return fail('context_mismatch', 'round_id 不一致');
  if (String(resp.player_id) !== String(ex.playerId)) return fail('context_mismatch', 'player_id 不一致');
  if (ex.state && String(resp.state || '') !== String(ex.state)) return fail('context_mismatch', 'state 不一致');
  if (typeof resp.turn_id !== 'string' || resp.turn_id.trim() === ''
    || typeof resp.snapshot_version !== 'string' || resp.snapshot_version.trim() === '') {
    return fail('invalid_response', '缺少 turn_id/snapshot_version');
  }
  const action = String(resp.action || '');
  if (DECISION_ACTIONS.indexOf(action) < 0) return fail('invalid_action', '未知 action: ' + action);
  if (action === 'raise') {
    const amount = Number(resp.amount);
    if (!Number.isFinite(amount) || amount <= 0) return fail('invalid_amount', 'raise 缺少正数 amount');
  }
  if (action === 'show') {
    if (!Array.isArray(resp.showlist) || resp.showlist.length !== 4 || !resp.showlist.every(isCard)) {
      return fail('invalid_showlist', 'show 缺少合法四张牌 showlist');
    }
  }
  return { ok: true, decision: resp };
}

// 发起一次 locator.v1 请求（POST /v1/decide）。
// options: baseUrl, token, tokenFile, timeoutMs, requestId, botId, roomId, playerId,
//          expectedState, expectedRoundId, expectedTurnId, policyVersionExpected
// 返回 Promise<{ok:true,decision,httpStatus,latencyMs} | {ok:false,code,httpStatus?,message?}>
function decideRemote(options) {
  return new Promise((resolve) => {
    const opts = options || {};
    const timeoutMs = Math.max(50, Number(opts.timeoutMs) || 500);
    // 最新文档：服务只监听回环地址，不要求客户端令牌；请求头只带 Content-Type。
    const locatorOpts = Object.assign({}, opts, { requestId: opts.requestId || newRequestId(opts.botId, opts.roomId, opts.expectedRoundId, opts.expectedState) });
    const payload = buildLocator(locatorOpts);
    if (!payload.room_id || !payload.player_id) { resolve({ ok: false, code: 'locator_missing', message: '缺少 room_id/player_id' }); return; }
    let url;
    try { url = new URL(normalizeBaseUrl(opts.baseUrl) + '/v1/decide'); } catch (error) { resolve({ ok: false, code: 'bad_url', message: '决策服务地址不合法' }); return; }
    const body = JSON.stringify(payload);
    const headers = {
      'Content-Type': 'application/json',
      'Content-Length': Buffer.byteLength(body),
    };
    const startedAt = Date.now();
    let settled = false;
    let timedOut = false;
    let lateKillTimer = null;
    const done = (result) => {
      if (settled) return;
      settled = true;
      result.latencyMs = Date.now() - startedAt;
      resolve(result);
    };
    const finishPayload = (res, chunks) => {
      let parsed = null;
      try { parsed = JSON.parse(Buffer.concat(chunks).toString('utf8')); } catch (error) { parsed = null; }
      const status = Number(res.statusCode) || 0;
      if (status !== 200) {
        let code = 'http_' + status;
        let message = '';
        if (parsed && parsed.error) { code = String(parsed.error.code || code); message = String(parsed.error.message || ''); }
        return { ok: false, code: code, httpStatus: status, message: message };
      }
      const result = validateDecisionResponse(parsed, {
        requestId: payload.request_id,
        roomId: payload.room_id,
        expectedRoundId: payload.expected_round_id,
        playerId: payload.player_id,
        state: payload.expected_state,
        policyVersionExpected: payload.policy_version_expected,
      }, status);
      if (result.ok) { result.httpStatus = status; return result; }
      return result;
    };
    const lib = url.protocol === 'https:' ? https : http;
    let req;
    try {
      req = lib.request({
        protocol: url.protocol,
        hostname: url.hostname,
        port: url.port || (url.protocol === 'https:' ? 443 : 80),
        path: url.pathname + url.search,
        method: 'POST',
        headers: headers,
      }, (res) => {
        const chunks = [];
        let total = 0;
        res.on('data', (chunk) => {
          total += chunk.length;
          if (total > MAX_RESPONSE_BYTES) {
            res.destroy();
            done({ ok: false, code: 'payload_too_large', httpStatus: res.statusCode });
            return;
          }
          chunks.push(chunk);
        });
        res.on('error', (error) => done({ ok: false, code: 'network', message: String(error && error.message || error) }));
        res.on('end', () => {
          if (lateKillTimer) { clearTimeout(lateKillTimer); lateKillTimer = null; }
          const result = finishPayload(res, chunks);
          if (!settled) { done(result); return; }
          // 已超时后迟到到达的响应：只回传给调用方做 fallback/mismatch 审计，绝不再作为提交依据。
          if (timedOut && typeof opts.onLateResponse === 'function') {
            try { opts.onLateResponse(result, { receivedAt: Date.now(), latencyMs: Date.now() - startedAt }); } catch (error) { /* ignore */ }
          }
        });
      });
    } catch (error) {
      done({ ok: false, code: 'network', message: String(error && error.message || error) });
      return;
    }
    req.setTimeout(timeoutMs, () => {
      if (settled) return;
      timedOut = true;
      // 先判超时（客户端立即走本地保命兜底）；底下的连接留一个很短的迟到窗口用于审计迟到响应，
      // 迟到响应只会回调 onLateResponse，绝不会再触发游戏命令。
      done({ ok: false, code: 'timeout', message: '决策服务超时 ' + timeoutMs + 'ms' });
      const lateGraceMs = Math.max(1000, Math.min(4000, timeoutMs * 3));
      lateKillTimer = setTimeout(() => {
        lateKillTimer = null;
        try { req.destroy(new Error('late timeout')); } catch (error) { /* ignore */ }
      }, lateGraceMs);
      if (lateKillTimer && typeof lateKillTimer.unref === 'function') lateKillTimer.unref();
    });
    req.on('error', (error) => done({ ok: false, code: 'network', message: String(error && error.message || error) }));
    try { req.write(body); req.end(); } catch (error) {
      done({ ok: false, code: 'network', message: String(error && error.message || error) });
    }
  });
}

module.exports = {
  DECISION_ACTIONS: DECISION_ACTIONS,
  normalizeBaseUrl: normalizeBaseUrl,
  newRequestId: newRequestId,
  normalizePersonaId: normalizePersonaId,
  buildLocator: buildLocator,
  validateDecisionResponse: validateDecisionResponse,
  decideRemote: decideRemote,
};
