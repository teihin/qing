#!/usr/bin/env node
'use strict';

// 真实游戏客户端：一个进程只跑一个账号。
// 由 xuanagent 按指派拉起，通过 stdin/stdout 的 JSON 行通信：
//   输出：{"type":"event","eventType":"LoginSucceeded","payload":{…},"roomId":0,"roundId":""}
//         {"type":"log","level":"info","message":"…"}
//   输入：{"cmd":"stop"|"pause"|"resume"}
// 账号与密码只从环境变量取，绝不打印到 stdout/stderr。

const fs = require('fs');
const path = require('path');
const http = require('http');
const https = require('https');
const readline = require('readline');
const vm = require('vm');
const crypto = require('crypto');

// 每个机器人一份「原始游戏消息」日志：排查问题时直接看这个文件，不用再靠截图。
// 目录可用 XUAN_GAME_LOG_DIR 覆盖；按账号 + 日期分文件；自动清理 N 天前的按日日志，避免 /tmp 写满。
const GAME_LOG_DIR = process.env.XUAN_GAME_LOG_DIR || '/tmp/xuanagent-game';
const GAME_LOG_KEEP_DAYS = Math.max(1, Math.min(30, Number(process.env.XUAN_GAME_LOG_KEEP_DAYS || '3') || 3));
const DECISION_LOG_PATH = process.env.XUAN_DECISION_LOG_PATH
  || (fs.existsSync('/www/.xuanmanager/policy/data')
    ? '/www/.xuanmanager/policy/data/real_decisions.jsonl'
    : '/tmp/xuanmanager-real-decisions.jsonl');
const decisionLogSeen = new Map();
let gameLogStream = null;
let gameLogDay = '';

function logRealDecision(payload, seatNo) {
  if (process.env.XUAN_DECISION_LOG !== '1') return;
  if (state.seatNo >= 0 && seatNo === state.seatNo) return;
  const isAction = String(payload.is_action || '') === 'True' || payload.is_action === true;
  if (!isAction) return;
  const role = String(payload.role || '');
  if (!role || role.includes('等待') || role.includes('排队') || role === '玩家') return;
  const room = state.roomId;
  const round = state.roomRound;
  const guuid = String(payload.player_name || '');
  if (!room || !round || !guuid) return;
  const key = [room, round, seatNo, role, payload.state, payload.count_times,
    payload.gen_score, payload.money_score].join('|');
  const now = Date.now();
  const last = decisionLogSeen.get(key) || 0;
  if (now - last < 5000) return;
  decisionLogSeen.set(key, now);
  if (decisionLogSeen.size > 500) {
    for (const [k, at] of decisionLogSeen) {
      if (now - at > 30000) decisionLogSeen.delete(k);
    }
  }
  const record = {
    at: new Date().toISOString(),
    roomId: room,
    round,
    seat: seatNo,
    guuid,
    role,
    state: String(payload.state || ''),
    event: String(payload.event || ''),
    genScore: Number(payload.gen_score || 0),
    money: Number(payload.money_score || 0),
    tableTimes: Number(payload.table_times !== undefined ? payload.table_times : payload.all_bei_shu || 0),
    beiShu: Number(payload.bei_shu || 0),
    betUnits: String(payload.bei_shu_unit || ''),
    mangTimes: Number(payload.mang_pi_current || 0),
    mangAmount: Number(payload.mang_show_pool_amount || 0),
    xiuMangCount: Number(payload.xiu_mang_count || 0),
    countTimes: String(payload.count_times || ''),
  };
  try {
    fs.appendFileSync(DECISION_LOG_PATH, JSON.stringify(record) + '\n');
  } catch (error) {
    // 采集失败不能影响出牌
  }
}

function pruneOldGameLogs(today) {
  try {
    const cutoff = new Date(Date.now() - GAME_LOG_KEEP_DAYS * 24 * 60 * 60 * 1000).toISOString().slice(0, 10);
    const pattern = /^(.*)-(\d{4}-\d{2}-\d{2})\.log$/;
    for (const name of fs.readdirSync(GAME_LOG_DIR)) {
      if (name === '.' || name === '..') continue;
      const match = pattern.exec(name);
      if (!match) continue;
      // 文件名日期为 UTC 日；保留 cutoff 当天及之后（当天+最近 N 天），其余按日日志删除。
      if (match[2] < cutoff && match[2] !== today) {
        try { fs.unlinkSync(path.join(GAME_LOG_DIR, name)); } catch (error) { /* 下次轮转再删 */ }
      }
    }
  } catch (error) { /* 清理失败不能影响机器人运行 */ }
}

function gameLog(name, args) {
  try {
    const day = new Date().toISOString().slice(0, 10);
    if (!gameLogStream || day !== gameLogDay) {
      fs.mkdirSync(GAME_LOG_DIR, { recursive: true });
      if (day !== gameLogDay) pruneOldGameLogs(day);
      const account = String((cfg && cfg.account) || 'unknown').replace(/[^A-Za-z0-9_.-]/g, '_');
      gameLogStream = fs.createWriteStream(path.join(GAME_LOG_DIR, account + '-' + day + '.log'), { flags: 'a' });
      gameLogDay = day;
    }
    gameLogStream.write(JSON.stringify({ t: new Date().toISOString(), name, args }) + '\n');
  } catch (error) {
    // 写日志失败不能影响牌局
  }
}

// Node 自带的 WebSocket 是 undici 实现，对 KBEngine 的握手回包（未请求的
// Sec-WebSocket-Protocol: WebManagerSocket）判失败，浏览器和原生引擎都容忍。
// 这里换成自带的最小实现，其余接口与浏览器一致，SDK 无感。
global.WebSocket = require('./wsclient');

const SDK_DIR = process.env.XUAN_KBE_DIR || path.join(__dirname, 'sdk');
const strategy = require('./strategy');
const policy = require('./policy');
const pairTrap = require('./pair_trap');
const remoteDecision = require('./remote_decision');

function env(name, fallback) {
  const value = process.env[name];
  return value === undefined || value === '' ? fallback : value;
}

const cfg = {
  account: env('XUAN_ROBOT_ACCOUNT', ''),
  password: env('XUAN_ROBOT_PASSWORD', ''),
  terminalNo: env('XUAN_TERMINAL_NO', 'T0'),
  robotId: Number(env('XUAN_ROBOT_ID', '0')),
  clubId: String(env('XUAN_CLUB_ID', '')).trim(),
  // 上次所在的房间：登录后先回这个房（留座还在就直接继续打，不重新找房/预坐）。
  resumeRoomId: Number(env('XUAN_RESUME_ROOM', '0')) || 0,
  inviteCode: String(env('XUAN_INVITE_CODE', '')).trim(),
  joinStatus: env('XUAN_JOIN_STATUS', 'unassigned'),
  // 只登录激活：后台给还没登录过的账号分的临时终端，登录成功就退出，不进房。
  loginOnly: env('XUAN_LOGIN_ONLY', '0') === '1',
  buyinMultiple: Math.max(1, Math.min(10, Number(env('XUAN_BUYIN_MULTIPLE', '1')) || 1)),
  startPaused: env('XUAN_START_PAUSED', '0') === '1',
  // 与原生客户端一致：默认直连游戏服 IP:端口、明文 ws
  // （客户端 GameDef.IS_USE_WSS=false，WSS 代理只给浏览器页面用）。
  // 需要走 WSS 代理时才设 XUAN_GAME_WSS=1（可另给 XUAN_GAME_WSS_PROXY）。
  host: env('XUAN_GAME_HOST', '154.37.155.17'),
  port: Number(env('XUAN_GAME_PORT', '20013')),
  wss: env('XUAN_GAME_WSS', '0') === '1',
  // BaseApp 地址：原生客户端用 BASE_SERVER_IP 强制指定，登录服下发的域名/LB 地址不用。
  baseAppIP: String(env('XUAN_GAME_BASE_IP', '')).trim(),
  wssProxy: String(env('XUAN_GAME_WSS_PROXY', '')).trim(),
  // 登录身份：与真机一致地带上设备指纹（platform + device_id），后台防盗号按设备记。
  devicePlatform: env('XUAN_DEVICE_PLATFORM', 'web'),
  // 设备码：worker 集群统一一个值（不是按账号、也不是按机器算的），
  // 保证任何 worker 在任何机器上都能登录任何机器人；临时要用别的值可用 XUAN_DEVICE_ID 覆盖。
  deviceId: String(env('XUAN_DEVICE_ID', '')).trim(),
  clientVersion: Number(env('XUAN_CLIENT_VERSION', '1')) || 1,
  roomRetryMs: Number(env('XUAN_ROOM_RETRY_MS', '15000')),
  // 同一房间里已经坐下的机器人上限（策略中心可配，默认 5）：够了就不坐、直接换房
  maxRobotsPerRoom: Number(env('XUAN_MAX_ROBOTS_PER_ROOM', '5')) || 5,
  // 每桌给真人预留的空位（策略 humanSeatReserve，默认 2）
  humanSeatReserve: Math.max(0, Math.min(8, Number(env('XUAN_HUMAN_SEAT_RESERVE', '2')) || 0)),
  // 空桌（0 真人）单独上限；0=不单独限制，按“总座位 - 真人 - 每桌预留空位”公式补到目标
  emptySeedMaxRobots: Math.max(0, Math.min(20, Number(env('XUAN_EMPTY_SEED_MAX_ROBOTS', '0')) || 0)),
  // 给真人让座后的换房冷却（避免马上回流）
  yieldCooldownMs: Math.max(60000, Number(env('XUAN_YIELD_COOLDOWN_MS', '180000')) || 180000),
  // 所有自动化机器人的游戏 guuid（由后台指派/心跳下发；逗号分隔）。用于区分机器人与真人占座。
  robotGuuids: String(env('XUAN_ROBOT_GUUIDS', '')).trim(),
  sitTimeoutMs: Number(env('XUAN_SIT_TIMEOUT_MS', '12000')),
  autoAction: env('XUAN_AUTO_ACTION', '1') !== '0',
  // 出牌决策方式：remote=外部决策服务（默认，见 传销扯旋客户端出牌决策器-客户端接口文档）；
  // local=保留原来的本地 strategy/policy 决策流程，策略配置可一键切换。
  decisionMode: String(env('XUAN_DECISION_MODE', 'remote')).trim().toLowerCase() === 'local' ? 'local' : 'remote',
  decisionUrl: String(env('XUAN_DECISION_URL', 'http://127.0.0.1:18092')).trim() || 'http://127.0.0.1:18092',
  // RPC 超时：服务端整改建议临时提高到约 1500ms（仍在合法倒计时内；实际超时还受剩余窗口裁剪）。
  decisionTimeoutMs: Math.max(50, Number(env('XUAN_DECISION_TIMEOUT_MS', '1500')) || 1500),
  decisionPolicyVersion: String(env('XUAN_DECISION_POLICY_VERSION', '')).trim(),
  // 机器人性格（后台 mgr_automation_robot.personality / 策略配置下发）：本地保底与远程 locator.persona_id 共用。
  personality: String(env('XUAN_POLICY_PERSONALITY', env('XUAN_PERSONALITY', ''))).trim().toLowerCase(),
  botId: String(env('XUAN_BOT_ID', '')).trim(),
  // 配牌 click（多人代打接口 §2.3）：0 不申请；1~8 软模式、11~18 严格、98/99 最大。
  pairClick: Number(env('XUAN_PAIR_CLICK', '0')) || 0,
  // 只进的底皮档位（后台投放时设置），空数组表示不限。
  roomPi: String(env('XUAN_ROOM_PI', '')).split(',').map(normalizePi).filter(Boolean),
  // 是否允许进「等待中/准备中」的房间：默认 false，只进已经开局的房间。
  allowWaitingRoom: env('XUAN_ALLOW_WAITING_ROOM', '0') === '1',
  // 进房身份：默认观战（进房后找空座再坐下），个别房间需要别的身份时再覆盖。
  enterRule: env('XUAN_ENTER_RULE', '观战'),
  // 座位被收回后等这么久再抢座：刚丢座时座位表还在刷新，立刻抢容易撞失败。
  reinstateDelayMs: Math.max(1000, Number(env('XUAN_REINSTATE_DELAY_MS', '3000')) || 3000),
  // 打完一轮离开的房间在这段时间内不再进；期间没有别的房就等着，过期后允许回原房。
  roomAvoidMs: Math.max(60000, Number(env('XUAN_ROOM_AVOID_MS', '600000')) || 600000),
  // 结算时已超目标，允许在原房继续带入「输」的次数；用完才离房换桌。
  stayBuyinTimes: Math.max(0, Number(env('XUAN_STAY_BUYIN_TIMES', '2')) || 0),
  // 真机身份：GPS 登录后上报；输赢目标是「时间范围内累计净分」的目标，0 表示不控制。
  gps: String(env('XUAN_GPS', '')).trim(),
  // 俱乐部金币：带入从这里扣，账号自己的金币不作数（有俱乐部时）。
  clubGold: Number(env('XUAN_CLUB_GOLD', '0')) || 0,
  profitMode: String(env('XUAN_PROFIT_MODE', '')).trim(),
  profitTarget: Number(env('XUAN_PROFIT_TARGET', '0')) || 0,
  netToday: Number(env('XUAN_NET_TODAY', '0')) || 0,
  netPeriod: Number(env('XUAN_NET_PERIOD', '0')) || 0,
  periodStart: String(env('XUAN_PERIOD_START', '')).trim(),
  periodEnd: String(env('XUAN_PERIOD_END', '')).trim(),
  // 后台策略原文（整份 JSON）：业务参数与打牌阈值都在里面，没配的项走默认值。
  strategy: null,
};

// 客户端定义的 persona_id 映射（接口文档 0..63 由客户端 bot 配置定义）：
//   0 = 未设置/默认
//   1 = 冷静/保守型（conservative）
//   2 = 激进型（aggressive）
//   3 = 老练/老树子型（veteran）
//   4..63 保留给后续客户端性格，不随便使用。
// 决策服务只做 0..63 校验并透传到游戏服快照，不解释语义；模型侧尚未消费时传非 0 不改变动作。
const PERSONA_ID_BY_PERSONALITY = { conservative: 1, aggressive: 2, veteran: 3 };
function personaIdFromPersonality(value) {
  const key = String(value || '').trim().toLowerCase();
  return Object.prototype.hasOwnProperty.call(PERSONA_ID_BY_PERSONALITY, key) ? PERSONA_ID_BY_PERSONALITY[key] : 0;
}

// 机器人账号 guuid 清单：可来自启动环境 XUAN_ROBOT_GUUIDS，也可来自 xuanagent 的 config 热推送顶层字段。
function applyRobotGuuidsOverride(input) {
  if (!input || typeof input !== 'object') return;
  if (Array.isArray(input.robotGuuids)) {
    cfg.robotGuuids = input.robotGuuids.map((v) => String(v == null ? '' : v).trim()).filter(Boolean).join(',');
  } else if (typeof input.robotGuuids === 'string') {
    cfg.robotGuuids = input.robotGuuids.trim();
  }
}

// 后台策略优先于独立环境变量：给了值就覆盖，没给就保持原样。
// 策略只带「动作与智力」，进哪些房间、输赢目标由投放写进机器人配置，不从这里来。
function applyStrategyOverrides(input) {
  if (!input || typeof input !== 'object') return [];
  const changed = [];
  if (Number(input.buyinMultiple) > 0) {
    const value = Math.max(1, Math.min(10, Number(input.buyinMultiple)));
    if (value !== cfg.buyinMultiple) changed.push('带入倍数 ' + value);
    cfg.buyinMultiple = value;
  }
  if (Number(input.roomRetryMs) >= 1000) cfg.roomRetryMs = Number(input.roomRetryMs);
  if (typeof input.allowWaitingRoom === 'boolean') cfg.allowWaitingRoom = input.allowWaitingRoom;
  if (Number(input.sitTimeoutMs) >= 1000) cfg.sitTimeoutMs = Number(input.sitTimeoutMs);
  if (Number(input.reinstateDelayMs) >= 1000) cfg.reinstateDelayMs = Number(input.reinstateDelayMs);
  if (Number(input.roomAvoidMs) >= 60000) cfg.roomAvoidMs = Number(input.roomAvoidMs);
  if (Number.isFinite(Number(input.maxRobotsPerRoom)) && Number(input.maxRobotsPerRoom) > 0) {
    cfg.maxRobotsPerRoom = Math.max(1, Math.min(20, Number(input.maxRobotsPerRoom)));
  }
  if (input.humanSeatReserve !== undefined && Number.isFinite(Number(input.humanSeatReserve))) {
    cfg.humanSeatReserve = Math.max(0, Math.min(8, Math.trunc(Number(input.humanSeatReserve))));
  }
  if (input.emptySeedMaxRobots !== undefined && Number.isFinite(Number(input.emptySeedMaxRobots))) {
    cfg.emptySeedMaxRobots = Math.max(0, Math.min(20, Math.trunc(Number(input.emptySeedMaxRobots))));
  }
  applyRobotGuuidsOverride(input);
  if (Number.isFinite(Number(input.stayBuyinTimes)) && Number(input.stayBuyinTimes) >= 0) {
    cfg.stayBuyinTimes = Number(input.stayBuyinTimes);
  }
  if (typeof input.decisionMode === 'string') {
    const mode = input.decisionMode.trim().toLowerCase();
    if (mode === 'local' || mode === 'remote') {
      if (mode !== cfg.decisionMode) changed.push('出牌决策 ' + (mode === 'local' ? '本地' : '远程'));
      cfg.decisionMode = mode;
    }
  }
  // 打牌阈值整份留着，取值时由 strategy.mergeTuning 兜默认值。
  cfg.strategy = input;
  return changed;
}

if (!cfg.botId) cfg.botId = 'bot-' + String(cfg.robotId || cfg.account || '0');

// 设备码：整个 worker 集群共用同一个值，跟机器、节点、终端号、账号都无关。
// 这样任何一台 worker 都能接手任何机器人（后台绑定值见 robotDeviceFleetID，改一处要同步）。
if (!cfg.deviceId) {
  cfg.deviceId = 'xuanagent-worker-fleet-v1';
}

const strategyEnv = (() => {
  const raw = String(process.env.XUAN_STRATEGY || '').trim();
  if (!raw) return null;
  try {
    return JSON.parse(raw);
  } catch (error) {
    return null;
  }
})();
if (strategyEnv) applyStrategyOverrides(strategyEnv);

if (!cfg.account || !cfg.password) {
  process.stderr.write('缺少 XUAN_ROBOT_ACCOUNT / XUAN_ROBOT_PASSWORD，无法登录\n');
  process.exit(2);
}

function send(message) {
  process.stdout.write(JSON.stringify(message) + '\n');
}

function emit(eventType, payload, extra) {
  send({
    type: 'event',
    eventType,
    payload: payload || {},
    roomId: extra && extra.roomId ? Number(extra.roomId) : 0,
    roundId: (extra && extra.roundId) || '',
  });
}

function log(level, message) {
  send({ type: 'log', level, message: String(message) });
}

// SDK 里大量 console.log；stdout 是 JSON 行协议通道，必须改道，否则会污染解析。
console.log = (...args) => log('debug', args.map((item) => String(item)).join(' '));
console.info = console.log;

// 决策日志按「同一句 + 3 秒内」去重：牌桌消息会重复下发，不去重会把后台日志刷满。
const logSeen = new Map();
function terminalLog(level, message, extra) {
  const text = String(message || '').trim();
  if (!text) return;
  const now = Date.now();
  const seenAt = logSeen.get(text) || 0;
  if (now - seenAt < 3000) return;
  logSeen.set(text, now);
  if (logSeen.size > 200) {
    for (const [key, at] of logSeen) {
      if (now - at > 30000) logSeen.delete(key);
    }
  }
  log(level, text);
  send({
    type: 'event',
    eventType: 'TerminalLog',
    payload: Object.assign({ level, message: text }, extra || {}),
    roomId: state.roomId ? Number(state.roomId) : 0,
    roundId: state.lastRoundId || '',
  });
}

// ---- 加载游戏自带 SDK（kbengine.js 是裸脚本，必须直接执行） ----

global.window = global;
global.cc = {
  sys: {
    localStorage: {
      _d: {},
      getItem(key) { return this._d[key] === undefined ? null : this._d[key]; },
      setItem(key, value) { this._d[key] = String(value); },
      removeItem(key) { delete this._d[key]; },
    },
    isNative: false,
  },
};

const moduleCache = new Map();
function loadModule(file) {
  const abs = path.resolve(file);
  if (moduleCache.has(abs)) return moduleCache.get(abs).exports;
  const module = { exports: {} };
  moduleCache.set(abs, module);
  const wrapper = vm.runInThisContext(
    '(function (require, module, exports, __filename, __dirname) {' + fs.readFileSync(abs, 'utf8') + '\n})',
    { filename: abs },
  );
  const dir = path.dirname(abs);
  const req = (name) => {
    if (name === 'kbengine') return global.KBEngine;
    if (/GameDataManager/.test(name)) {
      return { default: { getInstance: () => ({ dtLastSend: 0, dtLastSuccess: 0 }) } };
    }
    return loadModule(path.resolve(dir, name));
  };
  wrapper(req, module, module.exports, abs, dir);
  return module.exports;
}

try {
  vm.runInThisContext(fs.readFileSync(path.join(SDK_DIR, 'kbengine.js'), 'utf8'), { filename: 'kbengine.js' });
  loadModule(path.join(SDK_DIR, 'Account.js'));
  loadModule(path.join(SDK_DIR, 'Item.js'));
} catch (error) {
  process.stderr.write('加载 KBEngine SDK 失败：' + error.message + '\n');
  process.exit(2);
}

const KBEngine = global.KBEngine;
KBEngine.INFO_MSG = (...args) => log('debug', args.join(' '));
// SDK 对未实现的协议会刷几十条 no implement，对登录和进房没有意义。
KBEngine.WARNING_MSG = (...args) => {
  const text = args.join(' ');
  if (text.includes('no implement')) return;
  log('warn', text);
};
KBEngine.ERROR_MSG = (...args) => log('error', args.join(' '));

// ---- 状态 ----

const state = {
  stage: 'boot', // boot -> logging -> hall -> room -> seated
  account: null,
  guuid: '',
  nickname: '',
  gold: 0,
  roomId: 0,
  seatNo: -1,
  minBuyin: 0,
  roomSetting: '',
  roomRound: 0,
  lastRoundId: '',
  settledRound: 0,
  pairAppliedRound: -1,
  // 最近一次配牌申请：click=1~8 软模式第 N 好 / 11~18 严格第 N 组 / 98、99 大牌或小牌最多。
  // appliedRound 是「发申请时正在进行的那一局」，所以它作用在下一局（round > appliedRound 即已生效）。
  pairPlan: null,
  trapDry: null,
  // 同桌「赢家名额」被别人拿走的那一局：这一局不再争赢。
  // 同一个房间每局只允许一个机器人争赢、申请第 1 好，其余人拿一般牌硬争只会送分。
  pairSlotDeniedRound: -1,
  roomInfoRound: -1,
  roomInfoDenied: false,
  presitSeat: -1,
  presitOk: false,
  sitSent: false,
  seated: false,
  paused: cfg.startPaused,
  stopping: false,
  // 排空：收到 drain 后打完手里这一局再退出，别在半局里离桌。
  draining: false,
  // 后台房间调整：{mode:'room',roomId} 完成本局后去指定房；{mode:'find',roomId:0} 完成本局后退出重找。
  pendingRoomChange: null,
  // 后台指派的目标房：仅用于目标房满座时立即回退原自动找房流程，不改变普通进房逻辑。
  adminTargetRoomId: 0,
  joinRequested: false,
  joinAttempts: 0,
  clubJoined: false,
  // 俱乐部模式：房间不结束，只有「倒计时到 → 全员结算 → 钱回身 → 重新带入」的循环。
  // 人仍在座位上（留座状态），所以这里不是「离座」。
  enterOk: false,
  roomWaitRounds: 0,
  reinstateAt: 0,
  reinstateCount: 0,
  siteCountdown: '0',
  // 自己在桌面上的带入分（PlayerList 的 init_money / begin_score）。
  selfBeginScore: 0,
  // 刚打完一轮的房间：roomId -> 避让到期时间。期内优先进别的房，过期才允许回去。
  avoidRooms: new Map(),
  // 结算时已超目标：留在原房继续带入来输，最多 cfg.stayBuyinTimes 次。
  needBuyin: false,
  buyinAt: 0,
  stayBuyinCount: 0,
  // 同一轮结算可能同时有 is_exit 和 PromptInfo 两个信号，按时间戳只处理一次。
  settleHandledAt: 0,
  lastTurnAt: 0,
  lastDecisionAt: 0,
  captureId: 100,
  lastActionCapture: 0,
  turnSeq: 0,
  lastTurnSeqAt: 0,
  actionTimer: null,
  actionTimerKey: '',
  timers: new Set(),
  // 牌局与策略状态：手牌/跟注/底池/余额都按服务端下发的字段维护。
  role: '',
  hand: [],
  handCount: 0,
  // 真人决策模型需要的本局公开历史：自己上一手、自己动作次数、已弃牌座位、开局人数。
  ownLastAction: 'none',
  ownActionCount: 0,
  foldedSeats: {},
  roundPlayersStart: 0,
  genScore: 0,
  mangAmount: 0,
  mangTimes: 0,
  mangState: 0,
  mangQuanCount: 0,
  mangXiuCount: 0,
  mangZouCount: 0,
  mangXiuAmount: 0,
  mangZouAmount: 0,
  mangPiHandAmount: 0,
  xiuMangCount: 0,
  buyInMin: 0,
  buyInMax: 0,
  buyInDefault: 0,
  buyInStep: 0,
  beicount: 0,
  potTotal: 0,
  beiShuMax: 0,
  tableBet: 0,
  myBet: 0,
  money: 0,
  betUnits: [],
  table: [],
  roundPlan: null,
  plannedRound: 0,
  addMore: false,
  // 输赢控制：服务端净分是权威基线，本地只累加「还没被服务端净值吸收」的结算增量。
  netPending: 0,
  winStreak: 0,
  loseStreak: 0,
  gpsReported: '',
  // 牌桌快照：座位信息来自 PlayerList，手牌来自 查询_房间_游戏_信息 的 take_pai。
  // 与策略用的 state.table 分开存，避免影响出牌拆分。
  players: [],
  // PlayerList 的原始行（含 id=init 的空座占位），找座位要用它。
  rawPlayers: [],
  sitRetry: 0,
  seatWaitAt: 0,
  presitAt: 0,
  tableSeats: [],
  // 本局服务端下发的自己四张牌（RoomGameInfo.take_pai）；只在 pai_number 说“发到第几张”时按序启用。
  selfTakePai: [],
  pendingHandCount: 0,
  handFillRetry: 0,
  tableSettleRound: 0,
  tableInfoRound: 0,
  // 房间快照：房号/状态/底皮来自选房结果，观战名单来自 获取_游戏内旁观_信息_命令。
  roomMeta: null,
  roomGameStatus: '',
  // 服务器已经提示「人数不足，房间关闭剩余 N 分钟」：先留座等补人，不要全员跟着离房。
  roomClosing: false,
  roomClosingAt: 0,
  spectators: [],
  spectatorCount: 0,
  spectatorSentAt: 0,
  spectatorDenied: false,
  lastTableSig: '',
  roomPollSeq: 0,
  // 余额不足：停下坐下动作并报警，等后台补分后自动恢复（不刷服务端错误码）。
  fundShortage: false,
  fundNeed: 0,
  fundGold: 0,
  fundRejects: 0,
  fundRetryAt: 0,
  fundTimer: null,
  fundAlertAt: 0,
  // 服务端嫌带入少时按候选档次逐级试：min、2×、4×、余额一半、全部余额。
  // 用完还不行说明不是「钱少」的问题（或房间要求超出余额），转报警等补分。
  buyinTry: 0,
  lastSitMoney: 0,
  sitAttempted: false,
  // 服务端最近一条提示（用来区分 770 到底是「缺钱」还是「座位被占」）。
  lastPromptText: '',
  lastPromptAt: 0,
  // 本房已经试过、坐不进去的座位（座位被占/预坐被拒），换房时清空。
  badSeats: new Set(),
  // 每个座位的只读视图（key=座位号）：跟真实客户端「每人一个 PlayerCtl 对象」对应。
  seatViews: {},
  guuidMissingAt: 0,
  // 等座位表的起点与防重入定时器（座位表没到时每秒求一次列表）。
  seatWaitSince: 0,
  // 正在等待回包的请求（保证串行：预坐 → 512 → 带入 → 512）
  pendingReq: null,
  // 当前房间的 club_id（来自 PlayerList），带入报文必须带这个。
  roomClubId: '',
  // 服务端已确认人就在座上（回过「玩家已经坐下/已有留座位置」）：不再发坐下请求。
  seatConfirmed: false,
  presitWaitAt: 0,
  // 769 之后是否已经试过「最低带入 + 申请」的回退组合
  sitFallbackTried: false,
  // 等待补芒回包的目标座位（-1 表示没有待发的预坐）
  presitSeatWant: -1,
  enterAt: 0,
  seatWaitTimer: null,
  lastPlayerListReqAt: 0,
  // 轮到我但还没出牌的时间戳（0 表示没有待处理的动作）。
  pendingActionAt: 0,
  handFillCheckedKey: '',
  turnHand: null,
  fillQueries: 0,
  dealtCount: 0,
  // 已经处理过「留座回座」（避免每张座位表都发一次回座事件）。
  resumedSeat: false,
  // 最近一次收到牌局动静的时间（房间散了但服务端不推事件时用来兜底离房）。
  lastTableAt: 0,
  // 当前决策窗口的标识与已经出过牌的窗口。
  // 服务端第二圈（摸第三张牌）不会再发「决策_信息_消息」，captureId 不变，
  // 所以按 captureId 去重会把第二圈挡掉；改用「状态 + 计次 + 座位」标识每个窗口。
  turnKey: '',
  actedTurnKey: '',
  // 服务端当前状态名（用来识别「决策_看牌_状态」这类特殊决策）。
  stateText: '',
  lastLoggedState: '',
};

function later(ms, fn) {
  const timer = setTimeout(() => { state.timers.delete(timer); fn(); }, ms);
  state.timers.add(timer);
  return timer;
}

function clearTimers() {
  for (const timer of state.timers) clearTimeout(timer);
  state.timers.clear();
}

function player() {
  try {
    return KBEngine.app ? KBEngine.app.player() : null;
  } catch (error) {
    return null;
  }
}

// 几个后台/运营需要一眼看懂的登录失败码，引擎没描述时补上中文。
const LOGIN_ERROR_TEXT = {
  2563: '设备校验未通过：该账号已绑定机器人设备，只能由 Worker 登录',
};

function errorText(code) {
  const number = Number(code) || 0;
  if (LOGIN_ERROR_TEXT[number]) return LOGIN_ERROR_TEXT[number];
  try {
    return KBEngine.app.serverErr(code) || ('错误码 ' + code);
  } catch (error) {
    return '错误码 ' + code;
  }
}

// ---- 连接与登录 ----

let engineCreated = false;
let loginPending = false;

// 自动化 worker 凭 xuanagent 租约向 XuanManager 申请一次性 KBE 登录票据。
// 返回：null=未配置（本地独立运行，无请求）；''=请求失败；非空=票据。
function fetchLoginTicket() {
  const base = String(env('XUAN_AGENT_SERVER', '')).trim();
  let token = String(env('XUAN_AGENT_TOKEN', '')).trim();
  const tokenFile = String(env('XUAN_AGENT_TOKEN_FILE', '')).trim();
  if (tokenFile) {
    try {
      const fromFile = fs.readFileSync(tokenFile, 'utf8').trim();
      if (fromFile) token = fromFile;
    } catch (error) { /* 文件还没写入时用环境变量里的令牌 */ }
  }
  if (!base || !token) return Promise.resolve(null);
  return new Promise((resolve) => {
    let target;
    try {
      target = new URL(base.replace(/\/+$/, '') + '/agent/v1/login-ticket');
    } catch (error) {
      resolve('');
      return;
    }
    const body = JSON.stringify({ account: cfg.account });
    const client = target.protocol === 'https:' ? https : http;
    const req = client.request({
      protocol: target.protocol,
      hostname: target.hostname,
      port: target.port || (target.protocol === 'https:' ? 443 : 80),
      path: target.pathname + target.search,
      method: 'POST',
      timeout: 5000,
      headers: {
        'Content-Type': 'application/json',
        'Content-Length': Buffer.byteLength(body),
        'X-Agent-Token': token,
      },
    }, (res) => {
      const chunks = [];
      let size = 0;
      res.on('data', (chunk) => {
        size += chunk.length;
        if (size > 65536) { req.destroy(); return; }
        chunks.push(chunk);
      });
      res.on('end', () => {
        if (res.statusCode < 200 || res.statusCode >= 300) { resolve(''); return; }
        try {
          const payload = JSON.parse(Buffer.concat(chunks).toString('utf8'));
          const ticket = payload && payload.ok && payload.data ? payload.data.ticket : '';
          resolve(typeof ticket === 'string' ? ticket : '');
        } catch (error) { resolve(''); }
      });
    });
    req.on('timeout', () => req.destroy());
    req.on('error', () => resolve(''));
    req.end(body);
  });
}

async function fireLogin(scene) {
  if (state.stopping || loginPending) return;
  loginPending = true;
  let ticket = null;
  try {
    ticket = await fetchLoginTicket();
  } catch (error) {
    ticket = '';
  } finally {
    loginPending = false;
  }
  if (state.stopping) return;
  if (ticket === '') {
    log('warn', '登录票据获取失败，稍后重试');
    scheduleRelogin('登录票据获取失败');
    return;
  }
  if (!engineCreated) {
    const args = new KBEngine.KBEngineArgs();
    args.ip = cfg.host;
    args.port = cfg.port;
    args.isWss = cfg.wss;
    if (cfg.wss) {
      // 只有浏览器版需要代理；直连模式不设，SDK 才会按 ip:port 直接连。
      args.wssProxyBaseURL = cfg.wssProxy || ('wss://' + cfg.host + '/ws/');
      args.wssProxyAllowedPorts = [20013, 20015, 20016, 20017, 20018, 20019];
    }
    // 与客户端一致：BaseApp 也钉在同一地址，避免登录服下发域名后跑到别的入口。
    args.defBaseAppIP = cfg.baseAppIP || cfg.host;
    KBEngine.create(args);
    engineCreated = true;
    terminalLog('info', '连接游戏服 ' + cfg.host + ':' + cfg.port + (cfg.wss ? '（wss 代理）' : '（ws 直连）'));
  }
  emit('LoginStarted', { account: cfg.account, scene });
  // 与客户端 DeviceIdentityManager.createLoginData 同结构：{version,platform,device_id,scene}。
  const loginPayload = {
    version: cfg.clientVersion,
    platform: cfg.devicePlatform,
    device_id: cfg.deviceId,
    scene: scene === 'reconnect' ? 'reconnect' : 'login',
  };
  if (ticket) loginPayload.login_ticket = ticket;
  const loginData = JSON.stringify(loginPayload);
  KBEngine.Event.fire('login', cfg.account, cfg.password, loginData);
}

function scheduleRelogin(reason) {
  if (state.stopping) return;
  // 指数退避：服务端挂了/网络断的时候不要每 3 秒猛连（4 台以上一起连会把恢复中的服务端打爆）。
  state.reloginCount = (state.reloginCount || 0) + 1;
  const delay = Math.min(3000 * Math.pow(2, Math.min(state.reloginCount - 1, 4)), 60000);
  emit('Waiting', { reason, retryInSeconds: Math.round(delay / 1000) });
  log('warn', '重连退避 ' + Math.round(delay / 1000) + ' 秒（第 ' + state.reloginCount + ' 次失败）');
  clearTimers();
  later(delay, () => fireLogin('reconnect'));
}

// ---- 真机身份：GPS ----

// 与老自动化同一取值区间（成都一带），格式与真机一致：纬度,经度。
function randomGps() {
  const lat = 30.385972 + Math.random() * (30.922928 - 30.385972);
  const lng = 104.047018 + Math.random() * (104.213168 - 104.047018);
  return lat.toFixed(6) + ',' + lng.toFixed(6);
}

function currentGps() {
  const value = String(cfg.gps || '').trim();
  if (/^-?\d+(\.\d+)?,-?\d+(\.\d+)?$/.test(value)) return value;
  if (value) log('warn', 'GPS 格式不合法（应为「纬度,经度」）：' + value + '，改用随机坐标');
  cfg.gps = randomGps();
  return cfg.gps;
}

// 登录后上报一次，之后每 60 秒续报，和真机客户端一致。
function reportGps(account, force) {
  if (!account || !state.guuid || state.stopping) return;
  const value = currentGps();
  try {
    account.reqSetProperty('gps', value);
  } catch (error) {
    log('warn', 'GPS 上报失败：' + (error && error.message));
    return;
  }
  if (force || state.gpsReported !== value) {
    state.gpsReported = value;
    terminalLog('info', 'GPS 已上报 ' + value);
  } else {
    log('debug', 'GPS 续报 ' + value);
  }
}

// ---- 输赢控制基线 ----

// 每日目标看 today_net，周期目标看 period_net；两者都只由服务端心跳下发。
function netBase() {
  return cfg.profitMode === 'period' ? cfg.netPeriod : cfg.netToday;
}

function currentNet() {
  return netBase() + state.netPending;
}

function todayText() {
  const now = new Date();
  const pad = (value) => String(value).padStart(2, '0');
  return now.getFullYear() + '-' + pad(now.getMonth() + 1) + '-' + pad(now.getDate());
}

function profitText() {
  if (!cfg.profitTarget || cfg.profitMode === 'none') return '不限输赢';
  const amount = (cfg.profitTarget > 0 ? '赢 ' : '输 ') + Math.abs(cfg.profitTarget);
  const pending = state.netPending ? '（本地未入账 ' + state.netPending + '）' : '';
  const label = cfg.profitMode === 'period' ? '周期' : (cfg.profitMode === 'schedule' ? '时段' : '每日');
  return label + '目标 ' + amount + '，当前净分 ' + netBase() + pending;
}

// 服务端心跳带来的净分/目标更新：净值是权威基线，本地待记增量清零（已含在净值里）。
// 策略下发的运行参数也走这条通道，但只在真的下发时才覆盖，没给就保持原值。
function applyConfig(input) {
  if (input && input.clubGold !== undefined && input.clubGold !== null) {
    const next = Number(input.clubGold) || 0;
    if (next !== cfg.clubGold) {
      cfg.clubGold = next;
      terminalLog('info', '俱乐部金币更新为 ' + next);
    }
  }
  const previous = {
    gps: cfg.gps, mode: cfg.profitMode, target: cfg.profitTarget,
    today: cfg.netToday, period: cfg.netPeriod,
    start: cfg.periodStart, end: cfg.periodEnd,
    buyinMultiple: cfg.buyinMultiple,
    roomRetryMs: cfg.roomRetryMs, sitTimeoutMs: cfg.sitTimeoutMs,
    reinstateDelayMs: cfg.reinstateDelayMs, roomAvoidMs: cfg.roomAvoidMs,
    stayBuyinTimes: cfg.stayBuyinTimes,
    allowWaitingRoom: cfg.allowWaitingRoom,
    decisionMode: cfg.decisionMode,
    robotGuuidsCount: robotGuuidSet().size,
    maxRobotsPerRoom: cfg.maxRobotsPerRoom,
    humanSeatReserve: cfg.humanSeatReserve,
    emptySeedMaxRobots: cfg.emptySeedMaxRobots,
  };
  if (typeof input.gps === 'string' && input.gps.trim()) cfg.gps = input.gps.trim();
  if (typeof input.profitMode === 'string') cfg.profitMode = input.profitMode.trim();
  if (Number.isFinite(Number(input.profitTarget))) cfg.profitTarget = Number(input.profitTarget) || 0;
  if (Number.isFinite(Number(input.todayNet))) cfg.netToday = Number(input.todayNet) || 0;
  if (Number.isFinite(Number(input.periodNet))) cfg.netPeriod = Number(input.periodNet) || 0;
  if (typeof input.periodStart === 'string') cfg.periodStart = input.periodStart.trim();
  if (typeof input.periodEnd === 'string') cfg.periodEnd = input.periodEnd.trim();

  // ---- 策略下发的运行参数与打牌阈值 ----
  // 新节点把整份策略放在 strategy 里；旧节点把参数平铺在 config 上，两种都兼容。
  if (input.strategy && typeof input.strategy === 'object') {
    applyStrategyOverrides(input.strategy);
    // xuanagent 的 config 顶层还带 robotGuuids（机器人账号清单）；input.strategy 存在时也必须应用它。
    applyRobotGuuidsOverride(input);
  } else {
    applyStrategyOverrides(input);
  }
  if (typeof input.personality === 'string' && input.personality.trim()) {
    const nextPersonality = input.personality.trim().toLowerCase();
    if (policy.setPersonality(nextPersonality)) {
      const previousPersona = personaIdFromPersonality(cfg.personality);
      cfg.personality = nextPersonality;
      terminalLog('info', '性格更新：' + nextPersonality + '，激进值 ' + policy.aggression()
        + '，远程 persona_id=' + personaIdFromPersonality(cfg.personality)
        + (previousPersona !== personaIdFromPersonality(cfg.personality) ? '（下一条远程决策生效）' : ''));
    }
  }

  // 净值是权威基线：只有净分本身变了才清本地待记增量，避免策略微调把未入账的分抹掉。
  if (previous.today !== cfg.netToday || previous.period !== cfg.netPeriod) {
    state.netPending = 0;
  }
  if (previous.target !== cfg.profitTarget || previous.mode !== cfg.profitMode) {
    state.roundPlan = null;
  }
  const account = player();
  if (account && (previous.gps !== cfg.gps || !state.gpsReported)) reportGps(account, true);

  const profitChanged = previous.gps !== cfg.gps || previous.mode !== cfg.profitMode || previous.target !== cfg.profitTarget
    || previous.today !== cfg.netToday || previous.period !== cfg.netPeriod
    || previous.start !== cfg.periodStart || previous.end !== cfg.periodEnd;
  if (profitChanged) terminalLog('info', '配置更新：' + profitText());

  const tuning = [];
  if (previous.buyinMultiple !== cfg.buyinMultiple) tuning.push('带入倍数 ' + cfg.buyinMultiple);
  if (previous.roomRetryMs !== cfg.roomRetryMs) tuning.push('找房间隔 ' + cfg.roomRetryMs + 'ms');
  if (previous.sitTimeoutMs !== cfg.sitTimeoutMs) tuning.push('带入确认超时 ' + cfg.sitTimeoutMs + 'ms');
  if (previous.reinstateDelayMs !== cfg.reinstateDelayMs) tuning.push('丢座重坐延迟 ' + cfg.reinstateDelayMs + 'ms');
  if (previous.roomAvoidMs !== cfg.roomAvoidMs) tuning.push('房间避让 ' + Math.round(cfg.roomAvoidMs / 60000) + ' 分钟');
  if (previous.stayBuyinTimes !== cfg.stayBuyinTimes) tuning.push('原房连输 ' + cfg.stayBuyinTimes + ' 次');
  if (previous.allowWaitingRoom !== cfg.allowWaitingRoom) tuning.push('进等待房 ' + (cfg.allowWaitingRoom ? '允许' : '禁止'));
  if (previous.robotGuuidsCount !== robotGuuidSet().size) tuning.push('机器人账号清单 ' + robotGuuidSet().size + ' 个');
  if (previous.maxRobotsPerRoom !== cfg.maxRobotsPerRoom) tuning.push('同桌机器人上限 ' + cfg.maxRobotsPerRoom);
  if (previous.humanSeatReserve !== cfg.humanSeatReserve) tuning.push('每桌预留空位 ' + cfg.humanSeatReserve);
  if (previous.emptySeedMaxRobots !== cfg.emptySeedMaxRobots) tuning.push('空桌机器人种子 ' + cfg.emptySeedMaxRobots);
  if (previous.decisionMode !== cfg.decisionMode) {
    tuning.push('出牌决策 ' + (cfg.decisionMode === 'local' ? '本地' : '远程'));
    // 切换后当前还在等的旧方式结果一律作废；若正处在自己的决策窗口，按新方式重新排一次。
    cancelAction();
    if (state.stage === 'room' && state.turnKey && state.actedTurnKey !== state.turnKey
      && isDecisionState(state.stateText)) {
      const roleForReschedule = String(state.role || '丢休敲大不不');
      later(200, () => scheduleAction(roleForReschedule));
    }
  }
  if (tuning.length > 0) terminalLog('info', '策略参数更新：' + tuning.join('，'));

  // 配置改成「不进等待房的房」之后，如果人正坐在一个还没开局的房间里，当场退出去重找，
  // 不能等下一轮（用户看到的就是"配置改了但还赖在等待房里"）。
  if (!cfg.allowWaitingRoom && state.stage === 'room' && state.roomId && state.roomGameStatus !== 'running') {
    terminalLog('info', '新配置不进等待中的房间，离开房间 ' + state.roomId + ' 重新找房');
    leaveRoom('配置改为不进等待房');
    emit('Waiting', { reason: '按新配置不进等待中的房间，重新找房', retryInSeconds: Math.round(cfg.roomRetryMs / 1000) });
    later(1500, () => requestRooms(player(), '按新配置重新找房'));
  }
}

// ---- 大厅与俱乐部 ----

function clubJoined(account) {
  const raw = String((account && account.club_join) || '');
  if (!cfg.clubId) return true;
  return raw.split(',').map((item) => item.trim()).includes(cfg.clubId);
}

// ---- 局号、结算与配牌 ----

// 状态名偶尔把「决策」拆成「决_策」，比对前先去掉下划线。
function isDecisionState(text) {
  return String(text || '').replace(/_/g, '').includes('决策');
}

function trackRound(roundNo, silent) {
  const value = Number(roundNo);
  if (!Number.isFinite(value) || value <= 0) return;
  state.roomRound = value;
  const roundId = state.roomId + '-' + value;
  if (roundId === state.lastRoundId) return;
  // 同一局重复收到手牌消息时不要清空手牌：会在决策窗口里把手牌清成 0 张，
  // 导致拿着地对/天杠也按“无牌”弃掉（2026-12-08 豆豆 第153局）。
  if (value === state.roomRound && state.hand.length >= 2 && (state.pendingActionAt || state.actionTimer)) return;
  state.lastRoundId = roundId;
  state.settledRound = 0;
  state.ownLastAction = 'none';
  state.ownActionCount = 0;
  state.foldedSeats = {};
  state.roundActSeats = {};
  state.splitRetries = 0;
  state.splitWaitMs = 0;
  state.hand = [];
  state.handCount = 0;
  state.selfTakePai = [];
  state.pendingHandCount = 0;
  state.handFillRetry = 0;
  state.roundPlayersStart = Math.max(state.players.length, state.tableSeats.length, 2);
  state.tableBet = 0;
  state.myBet = 0;
  state.potTotal = 0;
  state.table = [];
  state.dealtCount = 0;
  state.fillQueries = 0;
  for (const key of Object.keys(state.seatViews || {})) {
    if (state.seatViews[key]) state.seatViews[key].cards = null;
  }
  // 每局决策窗口重新开始：turnKey 不带局号时，连续两局同一行动位会撞 key。
  state.turnKey = '';
  state.actedTurnKey = '';
  state.pendingActionAt = 0;
  if (state.trapDry && state.trapDry.round !== value) state.trapDry = null;
  // 由结算消息补记局号时不要再补发 GameStarted，否则后台会看到「结算→开始」的倒序。
  if (state.seated && !silent) {
    emit('GameStarted', { roundId, roundCount: value }, { roomId: state.roomId, roundId });
  }
}

// RoundScore 与 结算_信息_消息 都可能汇报同一局，按局号去重。
function settleRound(delta) {
  const value = Number(delta) || 0;
  if (state.roomRound <= 0) return;
  if (state.settledRound === state.roomRound) return;
  state.settledRound = state.roomRound;
  state.lastRoundDelta = value;
  state.netPending += value;
  if (value > 0) {
    state.winStreak += 1;
    state.loseStreak = 0;
  } else if (value < 0) {
    state.loseStreak += 1;
    state.winStreak = 0;
  } else {
    state.winStreak = 0;
    state.loseStreak = 0;
  }
  const roundId = state.lastRoundId || (state.roomId + '-' + state.roomRound);
  const plan = state.roundPlan;
  emit('GameSettled', {
    roundId,
    delta: value,
    net: currentNet(),
    target: cfg.profitTarget,
    intent: plan ? plan.intent : '',
    reason: plan ? plan.reason : '',
    roomId: state.roomId,
  }, { roomId: state.roomId, roundId });
  terminalLog('info', '第 ' + state.roomRound + ' 局结算 ' + (value > 0 ? '+' : '') + value
    + '，累计净分 ' + currentNet() + ' / ' + profitText()
    + (plan ? '，本局计划 ' + plan.intent : ''));
  applyPairing(player());
  // 结算后再拉一次房间信息：牌桌快照要保留本局最终的四张手牌与得分。
  if (state.tableSettleRound !== state.roomRound) {
    state.tableSettleRound = state.roomRound;
    if (state.roomInfoDenied) {
      emitTableState(seatsCurrent(), 'settled', 'own-hand');
    } else {
      requestRoomGameInfo(player());
    }
  }
  // 后台改房/退出重找也要等这一局结算上报完：优先于排空和常规续入判断。
  if (state.pendingRoomChange && !state.draining) {
    applyPendingRoomChange('round-settled');
    return;
  }
  // 排空请求等本局结算并上报完再退出：后台要看到最后一局的分数。
  if (state.draining) later(300, () => shutdown('drain'));
}

const PAIR_CLICKS = new Set([1, 2, 3, 4, 5, 6, 7, 8, 11, 12, 13, 14, 15, 16, 17, 18, 98, 99]);

// 决定「下一局谁争赢、要不要配牌」：不是无脑配，而是先按 next_order 预测下一局原始手牌。
//   争赢 → 必须申请第 1 好：自然牌「前两张够大」不代表全桌最强，只拿一般牌硬争就会输。
//   争输 → 申请最差的一手（click=8）：服务端的「第 2 好」实际可能排到全场最好，
//          争输拿到好牌反而会赢，和投放目标相反；8 是软模式最差（4 人房等价 4）。
// 返回的 intent 决定「下一局谁占赢家名额」，和自动配牌开关无关：关了自动配牌也照样只让一个人争。
// 2026-12-04 修正：文档 §2.3 里 11~18 是「按发牌顺序的第 N 组」，不是「第 N 好」。
// 之前按牌力排名换算成 11/12 会申请到别人那一组牌，自动档改成只用软模式 1/8；
// 11~18 想用仍可在后台手填（按 next_order 的组号），但不再自动猜。
function activePlayerCount() {
  return (Array.isArray(state.players) ? state.players : [])
    .filter((item) => item && item.id && String(item.id) !== 'init' && String(item.status || '') !== 'leave')
    .length;
}

function trapLoseMode() {
  return String(process.env.XUAN_PAIR_LOSE_MODE || 'worst').toLowerCase();
}

function dryAccountMatches() {
  const account = String(process.env.XUAN_PAIR_DRY_ACCOUNT || '').trim();
  return !account || account === cfg.account;
}

function chooseTrapForNextRound() {
  if (state.nextOrderRound !== state.roomRound) return null;
  // 严格组的 N 是下一局实际在座人数；8 人房 next_order 有 32 张，
  // 但只坐 4 人时只有前 4 组有效（click=11~14）。按 8 组取会越界，只受理不配牌。
  const n = activePlayerCount();
  if (n < 2) return null;
  const minOpen = Number(process.env.XUAN_TRAP_MIN_OPEN || 7);
  const ranks = String(process.env.XUAN_TRAP_RANKS || '2,3')
    .split(',').map((value) => Number(value) - 1).filter((value) => Number.isInteger(value) && value >= 1);
  return pairTrap.choose(state.nextOrder, n, { minOpen, ranks });
}

function pairDecisionForNextRound() {
  const strategyCfg = cfg.strategy || {};
  const opts = strategyOptions();
  const base = strategy.profitIntent({
    target: cfg.profitTarget,
    net: currentNet(),
    minBuyin: currentMinBuyin(),
    mode: cfg.profitMode,
    periodStart: cfg.periodStart,
    periodEnd: cfg.periodEnd,
    today: todayText(),
    opts,
  });
  if (base.intent === 'win' && Number(state.winStreak || 0) >= opts.tuning.winStreakPause) {
    return { intent: 'neutral', click: 0, reason: '连赢缓冲，本局不争赢' };
  }
  if (strategyCfg.autoPair === false) {
    return { intent: base.intent, click: 0, reason: '自动配牌已关闭' };
  }

  const loseMode = trapLoseMode();
  const fixedTrapClick = Number(process.env.XUAN_TRAP_FIXED_CLICK || 0);
  if (fixedTrapClick >= 11 && fixedTrapClick <= 18 && base.intent === 'lose') {
    const n = activePlayerCount();
    const groups = (state.nextOrderRound === state.roomRound)
      ? pairTrap.groups(state.nextOrder, n) : [];
    const k = fixedTrapClick - 11;
    const target = groups.find((group) => group.k === k);
    const best = groups.slice().sort((a, b) => (b.fullFen - a.fullFen) || (b.openFen - a.openFen))[0];
    if (target) {
      state.trapDry = { round: state.roomRound + 1, target, best: best || target };
      terminalLog('info', '陷阱牌固定验证：click=' + fixedTrapClick + '，'
        + pairTrap.describe(target) + '；全场最强 ' + pairTrap.describe(best || target));
      return {
        intent: 'lose',
        click: fixedTrapClick,
        reason: '争输：固定 click=' + fixedTrapClick + ' 验证 ' + pairTrap.describe(target),
      };
    }
    terminalLog('warn', '陷阱牌固定验证：click=' + fixedTrapClick + ' 找不到组（next_order '
      + (Array.isArray(state.nextOrder) ? state.nextOrder.length : 0) + ' 张，' + n + ' 人），不配牌');
    return { intent: 'lose', click: 0, reason: '固定 click 验证找不到组，不配牌' };
  }
  const trap = (loseMode === 'trap' || loseMode === 'trap-dry') ? chooseTrapForNextRound() : null;
  if (loseMode === 'trap-dry' && dryAccountMatches()) {
    if (trap) {
      state.trapDry = { round: state.roomRound + 1, target: trap.target, best: trap.best };
      terminalLog('info', '陷阱牌 dry-run：下一局目标 click=' + trap.click + '，'
        + pairTrap.describe(trap.target) + '；全场最强 ' + pairTrap.describe(trap.best));
    } else {
      terminalLog('info', '陷阱牌 dry-run：下一局没有合适陷阱牌（不配牌）');
    }
  }

  const predicted = predictNextHand();
  const predText = predicted ? predicted.map((card) => card[0] + ':' + card[1]).join(' ') : '未预测到';

  if (base.intent === 'win') {
    const override = Number(strategyCfg.pairClickWin || 0);
    if (PAIR_CLICKS.has(override)) return { intent: 'win', click: override, reason: '争赢：后台指定 click=' + override };
    return { intent: 'win', click: 1, reason: '争赢：申请第 1 好（' + predText + '）' };
  }
  if (base.intent === 'lose') {
    const override = Number(strategyCfg.pairClickLose || 0);
    if (PAIR_CLICKS.has(override)) {
      return { intent: 'lose', click: override, reason: '争输：后台指定 click=' + override };
    }
    if (loseMode === 'trap') {
      if (trap) {
        state.trapDry = { round: state.roomRound + 1, target: trap.target, best: trap.best };
        return {
          intent: 'lose',
          click: trap.click,
          reason: '争输：陷阱牌 ' + pairTrap.describe(trap.target) + '，全场最强 ' + pairTrap.describe(trap.best),
        };
      }
      return { intent: 'lose', click: 0, reason: '争输：没有合适陷阱牌，不配牌' };
    }
    if (loseMode === 'trap-dry') {
      const targetText = trap ? '（dry-run 目标 ' + pairTrap.describe(trap.target) + '）' : '（dry-run 无合适目标）';
      return { intent: 'lose', click: 8, reason: '争输：trap-dry 暂按最差 click=8 ' + targetText };
    }
    return { intent: 'lose', click: 8, reason: '争输：申请最差的一手（click=8，避免拿好牌反而赢）' };
  }
  return { intent: 'neutral', click: 0, reason: '常规打，不需要配牌' };
}

// 同一个房间每局只允许一个机器人「争赢」：多个机器人同桌时都争赢，
// 服务端只会把第 1 好给其中一个人，其余就是拿一般牌硬争、白送分。
// 用抢文件（O_EXCL）做跨进程原子占位：抢到名额的才申请第 1 好，其他人这一局按常规打。
// 目录固定在部署根 runtime/pair，同一台机器上的 agent 进程共用；换到多台机器部署时要改成服务端统一分配。
const PAIR_SLOT_DIR = path.join(__dirname, '..', 'runtime', 'pair');
// 一局通常 1~2 分钟，5 分钟足够覆盖慢局；只用于崩溃/换房后回收死文件。
const PAIR_SLOT_TTL_MS = 5 * 60 * 1000;

function robotAccount() {
  return String((cfg && cfg.account) || 'unknown');
}

function winSlotFile(roomId, round) {
  return path.join(PAIR_SLOT_DIR, roomId + '-' + round + '.claim');
}

function claimWinSlot(roomId, targetRound) {
  const owner = robotAccount();
  try {
    fs.mkdirSync(PAIR_SLOT_DIR, { recursive: true });
  } catch (error) {
    return { ok: true, owner, reason: 'no-slot-dir' };
  }
  const file = winSlotFile(roomId, targetRound);
  const write = () => {
    const fd = fs.openSync(file, 'wx');
    try { fs.writeSync(fd, owner + ' ' + process.pid + ' ' + Date.now()); } finally { fs.closeSync(fd); }
  };
  try {
    write();
    return { ok: true, owner };
  } catch (error) {
    if (error.code !== 'EEXIST') return { ok: true, owner, reason: error.code || 'unknown' };
  }
  try {
    const info = fs.statSync(file);
    const holder = String(fs.readFileSync(file, 'utf8')).split(' ')[0] || '';
    // 同一账号重启/回房又抢自己占的位：算抢到，不然会被自己的旧文件挡住。
    if (holder === owner) return { ok: true, owner, reused: true };
    // 已经有人占了：超过 TTL 就当作过期（进程崩了/换房重来），删掉再抢一次。
    if (Date.now() - info.mtimeMs > PAIR_SLOT_TTL_MS) {
      fs.unlinkSync(file);
      write();
      return { ok: true, owner };
    }
    return { ok: false, holder: holder || '其他机器人' };
  } catch (error) {
    return { ok: true, owner, reason: error.code || 'unknown' };
  }
}

// 读本局赢家名额：谁在争赢。没有文件 / 已过期都算没人占。
function readWinSlot(roomId, round) {
  try {
    const file = winSlotFile(roomId, round);
    const info = fs.statSync(file);
    if (Date.now() - info.mtimeMs > PAIR_SLOT_TTL_MS) {
      try { fs.unlinkSync(file); } catch (error) { /* 删不掉就等 TTL 自然失效 */ }
      return null;
    }
    const holder = String(fs.readFileSync(file, 'utf8')).split(' ')[0] || '';
    return holder ? { holder, at: info.mtimeMs } : null;
  } catch (error) {
    return null;
  }
}

// 本局打完就删掉本局的名额文件，避免 runtime/pair 越积越多。
function dropWinSlot(roomId, round) {
  try { fs.unlinkSync(winSlotFile(roomId, round)); } catch (error) { /* 已经没了 */ }
}

// 启动时清一次过期占位，避免上一轮崩掉留下的文件把名额永久占死。
function cleanPairSlots() {
  try {
    for (const name of fs.readdirSync(PAIR_SLOT_DIR)) {
      const file = path.join(PAIR_SLOT_DIR, name);
      try {
        if (Date.now() - fs.statSync(file).mtimeMs > PAIR_SLOT_TTL_MS) fs.unlinkSync(file);
      } catch (error) { /* 单个文件读不到就跳过 */ }
    }
  } catch (error) { /* 目录还不存在，第一次配牌时再建 */ }
}

// 配牌必须在发牌前登记，所以在结算后为下一局申请（§1 / §4.1）。
// 顺序：先定「下一局谁争赢」，再决定要不要配牌；同桌只有一个人能占赢家名额。
function applyPairing(account) {
  if (!account || !state.roomId) return;
  if (state.roomRound <= 0 || state.pairAppliedRound === state.roomRound) return;
  state.pairAppliedRound = state.roomRound;
  // 本局已经结算完，名额文件不再有用。
  dropWinSlot(state.roomId, state.roomRound);

  const targetRound = state.roomRound + 1;
  const decision = pairDecisionForNextRound();

  if (decision.intent === 'win') {
    // 同桌多个机器人：只有抢到名额的那个才争赢、申请第 1 好，避免互相顶掉。
    const slot = claimWinSlot(state.roomId, targetRound);
    if (!slot.ok) {
      state.pairPlan = null;
      state.pairSlotDeniedRound = targetRound;
      terminalLog('info', '下一局不争赢也不配牌：同桌 ' + slot.holder + ' 已占赢家名额（同一桌每局只让一个人争赢）');
      return;
    }
    state.pairSlotDeniedRound = -1;
    terminalLog('info', '下一局赢家名额：' + robotAccount() + '（同桌每局只让一个人争赢）');
  } else {
    state.pairSlotDeniedRound = -1;
  }

  if (!decision.click) {
    // 这一局不配牌：清掉上一局的记录，否则后台会一直显示旧的「配牌 第 N 好」。
    state.pairPlan = null;
    terminalLog('info', '下一局不配牌：' + decision.reason);
    return;
  }
  // click 语义（接口文档 §2.3）：1~8 软模式第 N 好（被占往更差退）、98 大牌最多(maxmax)、
  // 99 小牌最多(maxmin)。登记成功不代表配到牌，结果仍以 now_pai 为准（§4.2）。
  // 11~18 是「严格组：按发牌顺序第 click-10 组」，与牌力名次无关；
  // 自动档只用软模式 1/2，不会猜组号（要严格组请在后台手填）。
  const click = decision.click;
  state.pairPlan = { click, appliedRound: state.roomRound, accepted: false, at: Date.now() };
  account.reqGameCommand(JSON.stringify({ header: '执行检查_命令', click_count: click }), 'P@执行检查_命令');
  const clickText = click >= 98 ? (click === 98 ? '大牌最多' : '小牌最多')
    : click >= 11 ? ('严格第 ' + (click - 10) + ' 组')
      : ('第 ' + click + ' 好（软）');
  terminalLog('info', '下一局配牌：' + decision.reason + ' → click=' + click + '（' + clickText + '）');
}

function requestRoomGameInfo(account) {
  if (!account || !state.roomId) return;
  account.reqHallCommand(JSON.stringify({
    header: '查询_房间_游戏_信息',
    room_id: state.roomId,
    context: 'xuanagent',
  }), 'P@查询_房间_游戏_信息');
}

// next_order 是类 Python 字面量字符串（§2.4.2），只能按结构切，不能当 JSON 解析。
function parseNextOrder(raw) {
  const text = String(raw || '').trim();
  if (!text) return [];
  return text.replace(/^\[|\]$/g, '')
    .split(/['"]\s*,\s*['"]/)
    .map((item) => item.replace(/['"\s]/g, '').split(',').slice(0, 2).map(Number))
    .filter((card) => card.length === 2 && card.every((value) => Number.isFinite(value)));
}

// 牌值统一成 [点数类型, 数字]：类型 0♦ 1♣ 2♥ 3♠ 4 王；[0,0] 是服务端遮牌占位。
function cardList(raw) {
  if (raw === undefined || raw === null || raw === '') return [];
  let value = raw;
  if (typeof value === 'string') {
    const text = value.trim();
    if (!text) return [];
    try { value = JSON.parse(text); } catch (error) { value = text; }
  }
  const cards = [];
  const push = (type, num) => {
    const t = Number(type);
    const n = Number(num);
    if (!Number.isFinite(t) || !Number.isFinite(n)) return;
    // [0,0] 不是垃圾数据：它是「还没翻开的暗牌」占位，真实客户端也照样塞进 handCardEx。
    // 过滤掉会让自己的 4 张变 2 张，扯牌时牌位全乱。
    cards.push([t, n]);
  };
  if (Array.isArray(value)) {
    for (const item of value) {
      if (Array.isArray(item)) {
        push(item[0], item[1]);
      } else if (typeof item === 'string') {
        const parts = item.split(/[^0-9-]+/).filter(Boolean);
        if (parts.length >= 2) push(parts[0], parts[1]);
      } else if (item && typeof item === 'object') {
        push(item.type !== undefined ? item.type : item[0], item.num !== undefined ? item.num : item[1]);
      }
    }
    return cards;
  }
  if (typeof value === 'string') {
    const nums = value.match(/-?\d+/g) || [];
    for (let i = 0; i + 1 < nums.length; i += 2) push(nums[i], nums[i + 1]);
  }
  return cards;
}

function boolish(value) {
  return value === true || value === 1 || String(value).toLowerCase() === 'true' || String(value) === '1';
}

// [0,0] 是服务端「还没翻开的暗牌」占位，算真实牌张数时不算。
// 本地手牌经常只有 2 张真牌 + 2 张暗牌，而 RoomGameInfo.take_pai 已经有完整 4 张。
function realCardCount(cards) {
  return (Array.isArray(cards) ? cards : []).filter((card) => Array.isArray(card) && Number(card[1]) > 0).length;
}

// 自己这一局是否真的参局：
//   - 不在 PlayerList / 状态是 leave（离座）→ 没在游戏中；
//   - 留座倒计时 site_countdown > 0 → 已结算、等重新带入，没在游戏中；
//   - 本局没有收到过发牌/手牌消息（plannedRound 不跟着局号走）→ 留座或观众。
// 参局的人一定有本局消息；没消息就不要把上一局/别人的牌当当前局展示。
function inRoundNow() {
  if (!state.roomId) return false;
  const self = (state.players || []).find((item) => String(item.id) === String(state.guuid));
  if (!self) return false;
  const status = String(self.status || '').toLowerCase();
  if (status === 'leave' || status === 'init') return false;
  if (Number(state.siteCountdown || 0) > 0) return false;
  return state.roomRound > 0 && state.plannedRound === state.roomRound;
}

function emitTableState(seats, phase, source, extra) {
  const round = state.roomRound;
  const plan = state.roundPlan || {};
  const payload = Object.assign({
    roomId: state.roomId,
    round,
    phase,
    source,
    // 本局意图：争赢 / 争输 / 常规，后台「当前牌局」直接显示，不用翻日志
    intent: plan.intent || 'neutral',
    intentReason: plan.reason || '',
    gap: Number(plan.gap || 0),
    ownSeat: state.seatNo,
    // 自己这一局是否真的参局；false 时前端不展示全桌牌。
    inRound: inRoundNow(),
    // 下一局整副发牌顺序（next_order）：后台按「庄家起、座位升序、每人每轮 1 张」还原每家的 4 张。
    banker: state.bankerGuuid || '',
    nextOrder: Array.isArray(state.nextOrder) ? state.nextOrder : [],
    // 本局（或下一局，看 appliedRound）申请的是第几档配牌，以及服务端有没有受理。
    pair: state.pairPlan,
    room: roomSnapshot(),
    seats: (seats || []).slice().sort((a, b) => a.seat - b.seat),
    updatedAt: Date.now(),
  }, extra || {});
  // 房间轮询/观战刷新会重复推送同样的内容，内容没变就不落库，避免事件表被刷屏。
  const sig = JSON.stringify({ phase: payload.phase, intent: payload.intent, inRound: payload.inRound, room: payload.room, seats: payload.seats, nextOrder: payload.nextOrder, banker: payload.banker, pair: payload.pair });
  if (sig === state.lastTableSig) return;
  state.lastTableSig = sig;
  emit('TableState', payload, { roomId: state.roomId, roundId: state.lastRoundId || '' });
}

// 离房、换房时清空快照，后台不会继续展示上一桌的牌。
function resetTable(phase, source) {
  state.players = [];
  // 换桌/离房：座位视图作废，避免把上一桌别人的状态带过来。
  state.seatViews = {};
  state.tableSeats = [];
  state.tableSettleRound = 0;
  state.tableInfoRound = 0;
  state.roomGameStatus = '';
  state.spectators = [];
  state.spectatorCount = 0;
  state.lastTableSig = '';
  if (state.roomId) emitTableState([], phase, source);
}

function roomMetaOf(room) {
  if (!room) return null;
  const raw = room.raw && typeof room.raw === 'object' ? room.raw : null;
  const rules = raw && Array.isArray(raw.special_rule) ? raw.special_rule
    : (raw && raw.special_rule ? [String(raw.special_rule)] : []);
  let minutes = 0;
  for (const rule of rules) {
    const match = /(\d+)\s*分钟/.exec(String(rule));
    if (match) { minutes = Number(match[1]); break; }
  }
  return {
    roomId: Number(room.id) || 0,
    name: raw ? String(raw.room_name || raw.name || '') : '',
    pi: room.pi || '',
    maxSeats: Number(room.maxPlays) || 0,
    status: String(room.status || ''),
    playMode: raw ? String(raw.play_mode || '') : '',
    minBuyin: roomMinBuyin(raw),
    minutes,
  };
}

function roomSnapshot() {
  const meta = state.roomMeta || {};
  return {
    roomId: state.roomId || 0,
    name: meta.name || '',
    status: state.roomGameStatus || meta.status || '',
    pi: meta.pi || '',
    playMode: meta.playMode || '',
    maxSeats: Number(meta.maxSeats) || 0,
    minBuyin: Number(meta.minBuyin) || 0,
    minutes: Number(meta.minutes) || 0,
    seatedCount: (state.players || []).length,
    spectatorCount: Number(state.spectatorCount) || 0,
    spectators: (state.spectators || []).slice(0, 50),
  };
}

function currentPhase() {
  if (state.roomRound > 0 && state.settledRound === state.roomRound) return 'settled';
  if (state.roomRound > 0 || state.roomGameStatus === 'running') return 'playing';
  return 'waiting';
}

function requestSpectators(force) {
  const account = player();
  if (!account || !state.roomId || state.spectatorDenied) return;
  const now = Date.now();
  if (!force && now - state.spectatorSentAt < 10000) return;
  state.spectatorSentAt = now;
  try {
    account.reqAccountCommand(JSON.stringify({ header: '获取_游戏内旁观_信息_命令' }), 'P@获取_游戏内旁观_信息_命令');
  } catch (error) {
    log('warn', '查询观战列表失败：' + (error && error.message));
  }
}

// 没有牌局事件时也要让后台看到房间变化（有人进出、观战增减），20 秒补发一次。
// 换房时 seq 自增，旧房间残留的轮询链在下一次触发时自行结束。
// ---- 请求闸门：同一时刻只允许一个房间请求在飞，等它的回包再走下一步 ----
// 真实客户端是「点一下 → 等回包 → 再点下一处」，我们之前是一进房把查询/补芒/预坐/带入一起发，服务端就乱拒。
function setPending(name) {
  state.pendingReq = { name, at: Date.now() };
}

function clearPending(name) {
  const pending = state.pendingReq;
  if (!pending) return;
  if (!name || pending.name === name) state.pendingReq = null;
}

function pendingBusy() {
  const pending = state.pendingReq;
  if (!pending) return false;
  if (Date.now() - pending.at > 3500) { // 超时视为丢包，放行下一步
    state.pendingReq = null;
    return false;
  }
  return true;
}

function scheduleRoomPoll() {
  const seq = ++state.roomPollSeq;
  later(20000, () => {
    if (state.stopping || seq !== state.roomPollSeq) return;
    if (!state.roomId || state.stage !== 'room') return;
    requestSpectators(false);
    emitTableState(state.players.length > 0 ? seatsCurrent() : state.tableSeats, currentPhase(), 'room-poll');
    scheduleRoomPoll();
  });
}

function seatsFromPlayerList() {
  const ownHand = cardList(state.hand);
  return (state.players || []).map((item) => {
    const guuid = String(item.id || '');
    const isSelf = guuid !== '' && guuid === state.guuid;
    return {
      seat: Number(item.num) || 0,
      guuid,
      name: String(item.name || ''),
      isSelf,
      isZhuang: false,
      isAction: false,
      overType: String(item.status || ''),
      status: String(item.status || ''),
      gold: Number(item.gold) || 0,
      beiShu: 0,
      xiaZhu: 0,
      roundScore: 0,
      totalScore: 0,
      roundCount: 0,
      hand: isSelf ? ownHand : [],
      chedPai: [],
      handVisible: isSelf && ownHand.length > 0,
    };
  });
}

function seatsFromRoomInfo(payload) {
  const list = Array.isArray(payload.RoomGameInfo) ? payload.RoomGameInfo : [];
  const ownHand = cardList(state.hand);
  const seats = [];
  for (const item of list) {
    if (!item) continue;
    const guuid = String(item.guuid || '');
    if (!guuid || guuid === 'init') continue;
    const isSelf = guuid === state.guuid;
    let hand = cardList(item.take_pai);
    // take_pai 是四张原始手牌；自己摸到活牌后本地手牌更长，以本地为准。
    // 不能比数组长度：本地可能是 2 张真牌 + 2 张 [0,0] 暗牌，按真牌张数比才不会把自己压回 2 张。
    if (isSelf && realCardCount(ownHand) > realCardCount(hand)) hand = ownHand;
    const known = (state.players || []).find((one) => String(one.id) === guuid);
    seats.push({
      seat: Number(item.number) || (known ? Number(known.num) || 0 : 0),
      guuid,
      name: String(item.name || (known && known.name) || ''),
      isSelf,
      isZhuang: boolish(item.is_zhuang),
      isAction: boolish(item.is_action),
      overType: String(item.player_over_type || ''),
      status: String((known && known.status) || ''),
      gold: Number((known && known.gold) || 0),
      beiShu: Number(item.bei_shu) || 0,
      xiaZhu: Number(item.xiazhu_score) || 0,
      roundScore: Number(item.round_score) || 0,
      totalScore: Number(item.total_score) || 0,
      roundCount: Number(item.round_count) || 0,
      hand,
      chedPai: cardList(item.ched_pai),
      handVisible: hand.length > 0,
    });
  }
  return seats;
}

// 在座名单以 PlayerList 为准（能反映有人进/出座），手牌和战绩沿用最近一次房间信息。
// 按文档 §2.4.3 用 next_order 预测「下一局我会拿到的 4 张原始牌」：
// 发牌顺序（已用连续对局实测）：从庄家本人开始、按座位号升序绕圈，每人每轮 1 张、共 4 轮
// → 我的第 i 张 = deck[i*N + idx]，idx 是在「庄家起」队列里的位置。
// 预测的是「没人配牌时」的原始发牌；有人 click/配牌、换人或换庄时，实际手牌会变。
function predictNextHand() {
  const deck = state.nextOrder;
  if (!Array.isArray(deck) || deck.length < 8) return null;
  // 只信「本局拉取」的那份：过期牌（上一局拉的）预测出来的不是下一局，宁可不预测。
  if (state.nextOrderRound !== state.roomRound) return null;
  const players = (Array.isArray(state.players) ? state.players : [])
    .filter((item) => item && item.id && String(item.id) !== 'init' && String(item.status || '') !== 'leave');
  const n = players.length;
  if (n < 2 || deck.length < 4 * n) return null;
  const sorted = players.slice().sort((a, b) => Number(a.num) - Number(b.num));
  const bankerID = String(state.bankerGuuid || '');
  const start = sorted.findIndex((item) => String(item.id) === bankerID);
  const order = start >= 0 ? sorted.slice(start).concat(sorted.slice(0, start)) : sorted;
  const myIndex = order.findIndex((item) => String(item.id) === String(state.guuid));
  if (myIndex < 0) return null;
  const hand = [0, 1, 2, 3].map((i) => deck[i * n + myIndex]).filter(Boolean);
  return hand.length === 4 ? hand : null;
}




// 用 next_order 预测「不配牌时应发的 4 张」，和实际 now_pai 比对：
// 换过的牌只能说明「牌被动了」，方向上变好才算自己中标（文档 §4.2，目前唯一的回执手段）。
function checkPairApplied() {
  if (!Array.isArray(state.nextOrder) || state.nextOrder.length < 8) return;
  if (state.pairCheckedRound === state.roomRound) return;
  if (!Array.isArray(state.hand) || state.hand.length < 4) return;
  const expect = predictNextHand();
  if (!expect) return;
  state.pairCheckedRound = state.roomRound;
  if (state.trapDry && state.trapDry.round === state.roomRound) {
    const actualPower = pairTrap.power(state.hand.slice(0, 4));
    if (actualPower) {
      const targetKeys = state.trapDry.target.cards.map((card) => card[0] + '-' + card[1]).sort().join(' ');
      const actualKeys = state.hand.slice(0, 4).map((card) => card[0] + '-' + card[1]).sort().join(' ');
      const matched = targetKeys === actualKeys;
      terminalLog('info', '陷阱牌结果：' + (matched ? '命中' : '未命中')
        + '；实际开' + actualPower.openFen + ' 整手' + actualPower.fullFen
        + '（' + state.hand.slice(0, 4).map((card) => card[0] + ':' + card[1]).join(' ') + '）'
        + '；目标 ' + pairTrap.describe(state.trapDry.target)
        + '；全场最强 ' + pairTrap.describe(state.trapDry.best));
    }
    state.trapDry = null;
  }
  const key = (card) => (card ? card[0] + '-' + card[1] : '');
  const expectText = expect.map(key).sort().join(' ');
  const actualText = state.hand.slice(0, 4).map(key).sort().join(' ');
  if (expectText === actualText) {
    terminalLog('info', '配牌校验：本局手牌＝原始发牌（没被配牌）');
    return;
  }
  terminalLog('info', '配牌校验：本局手牌 ≠ 原始发牌 → 发生过配牌/换牌（原始 ' + expectText + ' ⇒ 实得 ' + actualText + '）');
}

function seatsCurrent() {
  const base = seatsFromPlayerList();
  if (state.tableSeats.length === 0) return base;
  const known = new Map(state.tableSeats.map((seat) => [seat.guuid, seat]));
  return base.map((seat) => {
    const info = known.get(seat.guuid);
    if (!info) return seat;
    // 自己这一行不能固定用本地手牌：看牌阶段本地只有 2 张真牌，
  // 而 RoomGameInfo.take_pai 已经是完整 4 张。按真牌张数取更全的那份。
    const ownHand = seat.isSelf && realCardCount(info.hand) > realCardCount(seat.hand) ? info.hand : seat.hand;
    return Object.assign({}, info, {
      seat: seat.seat || info.seat,
      name: seat.name || info.name,
      isSelf: seat.isSelf,
      status: seat.status || info.status,
      overType: info.overType || seat.overType,
      gold: seat.gold || info.gold || 0,
      hand: seat.isSelf ? ownHand : info.hand,
      chedPai: info.chedPai,
      handVisible: seat.isSelf ? ownHand.length > 0 : info.handVisible,
    });
  });
}

// 发牌推进了但手牌值没到：先记下目标张数，向服务端要一次 RoomGameInfo，
// 拿到 take_pai 后按序补齐；最多重试 3 次，避免整局都停在 2 张。
function tryFillPendingHand() {
  const need = Number(state.pendingHandCount) || 0;
  if (need <= state.handCount) return true;
  let snapshot = Array.isArray(state.selfTakePai) ? state.selfTakePai : [];
  if (snapshot.length < need) {
    const selfSeat = (state.tableSeats || []).find((seat) => seat && seat.isSelf);
    if (selfSeat && Array.isArray(selfSeat.hand)) {
      snapshot = selfSeat.hand.filter((card) => Array.isArray(card) && Number(card[1]) > 0);
      if (snapshot.length > 0) state.selfTakePai = snapshot;
    }
  }
  if (snapshot.length >= need) {
    state.hand = snapshot.slice(0, Math.max(need, state.hand.length));
    state.handCount = need;
    state.pendingHandCount = 0;
    state.handFillRetry = 0;
    refreshPublicTable();
    terminalLog('info', '补齐手牌 ' + need + ' 张：'
      + state.hand.slice(0, need).map((card) => card[0] + ':' + card[1]).join(' '));
    return true;
  }
  // 每局最多查 2 次：权限开通后补拉成功率不高，查多了只会拖慢决策。
  const sinceQuery = Date.now() - (Number(state.lastFillQueryAt) || 0);
  if (state.handFillRetry < 1 && (Number(state.fillQueries) || 0) < 2 && sinceQuery > 5000) {
    state.handFillRetry += 1;
    state.fillQueries = (Number(state.fillQueries) || 0) + 1;
    state.lastFillQueryAt = Date.now();
    const account = player();
    if (account && !state.roomInfoDenied) requestRoomGameInfo(account);
    later(350, tryFillPendingHand);
  }
  return false;
}

function onRoomGameInfo(payload) {
  if (!state.roomId) return;
  const seats = seatsFromRoomInfo(payload);
  if (seats.length === 0) return;
  state.tableSeats = seats;
  state.tableInfoRound = state.roomRound;
  const selfSeatSnapshot = seats.find((seat) => seat && seat.isSelf);
  if (selfSeatSnapshot && Array.isArray(selfSeatSnapshot.hand) && selfSeatSnapshot.hand.length > 0) {
    state.selfTakePai = selfSeatSnapshot.hand.filter((card) => Array.isArray(card) && Number(card[1]) > 0);
    tryFillPendingHand();
  }
  // 可见牌统一由 refreshPublicTable 生成（座位视图 + 本快照兜底），
  // 这里不要直接覆盖 state.table，否则每次拉房间信息都会把“活牌消息攒到的牌”清空。
  refreshPublicTable();
  const selfSeat = seats.find((seat) => seat.isSelf);
  if (selfSeat) state.myBet = Number(selfSeat.xiaZhu) || 0;
  // 缓存整副「下一局牌」，用于预测原始发牌、判断配牌是否生效（接口文档 §2.4 / §4.2）
  const deck = parseNextOrder(payload.next_order);
  if (deck.length >= 8) {
    state.nextOrder = deck;
    state.nextOrderRound = state.roomRound; // 本局拉到的 next_order 才对应「下一局」
  }
  const phase = currentPhase();
  emitTableState(seats, phase, 'room-info', { nextOrderCount: parseNextOrder(payload.next_order).length });
  // next_order 比手牌晚到的情况：拿到牌面后再补一次配牌校验
  checkPairApplied();
  // 明确区分：seats 里的 hand 是服务端原始数据（含别人暗牌），
  // 策略真正能用的只有 state.table（别人第 3、4 张）。
  const raw = seats.filter((seat) => seat.hand.length > 0).length;
  terminalLog('info', '牌桌快照：第 ' + state.roomRound + ' 局，' + seats.length + ' 人，'
    + '服务端手牌 ' + raw + ' 家，策略可见 ' + (state.table ? state.table.length : 0) + ' 家'
    + '（' + (phase === 'settled' ? '已结算' : '对局中') + '）');
}

// 凭邀请码直接入会（服务器文档 §4.10）：不需要管理员审批，成功后 club_join 会同步到实体。
function requestJoinClub(account) {
  if (state.joinRequested) return;
  if (!cfg.inviteCode) {
    emit('Waiting', { reason: '账号还没有加入俱乐部，且没有邀请码', clubId: cfg.clubId, retryInSeconds: 30 });
    later(30000, () => requestJoinClub(player() || account));
    return;
  }
  state.joinRequested = true;
  state.joinAttempts += 1;
  account.reqHallCommand(
    JSON.stringify({ header: '直接_加入_俱乐部', invite_code: cfg.inviteCode }),
    'p@club:join',
  );
  log('info', '凭邀请码直接加入俱乐部 ' + cfg.clubId + '（第 ' + state.joinAttempts + ' 次）');
  emit('Waiting', { reason: '凭邀请码直接加入俱乐部', clubId: cfg.clubId, retryInSeconds: 5 });
  later(5000, () => {
    if (state.stopping) return;
    const current = player();
    if (current && clubJoined(current)) {
      state.joinRequested = false;
      state.joinAttempts = 0;
      log('info', '已加入俱乐部 ' + cfg.clubId);
      afterLogin(current);
      return;
    }
    if (state.joinAttempts >= 3) {
      // 俱乐部是进房硬前置：入会没生效就绝不进房（服务端会直接拒），三十秒后再来一轮。
      state.joinRequested = false;
      state.joinAttempts = 0;
      log('warn', '三次入会都没等到 club_join 变化，本轮不进房，30 秒后重试');
      emit('Waiting', { reason: '入会尚未生效，等待后重试', clubId: cfg.clubId, retryInSeconds: 30 });
      later(30000, () => requestJoinClub(player() || current || account));
      return;
    }
    state.joinRequested = false;
    requestJoinClub(current || account);
  });
}

function requestRooms(account, reason) {
  if (state.paused || state.stopping) return;
  if (!account) return;
  state.stage = 'hall';
  log('info', '查询房间' + (reason ? '（' + reason + '）' : ''));
  if (reason) emit('Waiting', { reason, clubId: cfg.clubId, retryInSeconds: Math.round(cfg.roomRetryMs / 1000) });
  account.reqHallCommand(JSON.stringify({
    header: '查询_俱乐部_房间_信息',
    club_id: cfg.clubId,
    is_zip_result: '0',
    page: '0',
    count: '20',
    fillter_01: '',
    is_have_site: 'false',
    fillter_02: '',
    is_no_running: '0',
  }), 'P@查询_俱乐部_房间_信息');
  later(cfg.roomRetryMs, () => {
    if (state.stopping || state.paused || state.stage !== 'hall') return;
    const current = player();
    if (current) requestRooms(current, '没有可用房间，稍后重试');
  });
}

function roomRank(status) {
  const text = String(status || '');
  if (text.includes('等待') || text.includes('准备')) return 0;
  if (text.includes('游戏') || text.includes('进行')) return 1;
  return 2;
}

// 底皮在列表里可能写成「底皮1/3」「1/3」「底皮1/3 45分钟」，统一成一种写法再比。
function normalizePi(value) {
  const match = /(\d+(?:\.\d+)?)\s*\/\s*(\d+(?:\.\d+)?)/.exec(String(value || ''));
  return match ? '底皮' + match[1] + '/' + match[2] : '';
}

// 房间列表有两种返回：is_zip_result=1 的 9 元数组
// [房号, 状态, 剩余时间, 在座人数, 人数上限, 底皮, 时长, 房间名, 是否地九王]，
// 以及 is_zip_result=0 的命名对象（旧客户端格式）。统一成同一种结构再筛。
function parseRoom(room) {
  if (Array.isArray(room)) {
    return {
      id: Number(room[0]),
      status: room[1] == null ? '' : String(room[1]),
      plays: Number(room[3]) || 0,
      maxPlays: Number(room[4]) || 0,
      pi: normalizePi(room[5]),
      robotCount: -1,
      humanCount: -1,
      raw: null,
    };
  }
  if (!room || typeof room !== 'object') return null;
  const rules = Array.isArray(room.special_rule)
    ? room.special_rule
    : (room.special_rule ? [String(room.special_rule)] : []);
  const piRule = rules.find((rule) => String(rule).includes('底皮'));
  // player_list 真实格式有两种：在座玩家 guuid 字符串数组 ["624298", ...]（后台查询实测），
  // 或旧格式对象数组 [{id, ...}] 带 id=init 的空位占位。统一取出有效在座 guuid，过滤空位占位。
  const playerIdOf = (item) => {
    if (item == null) return '';
    if (typeof item === 'string' || typeof item === 'number') return String(item).trim();
    if (typeof item === 'object') {
      if (item.id != null) return String(item.id).trim();
      if (item.guuid != null) return String(item.guuid).trim();
      if (item.player_id != null) return String(item.player_id).trim();
    }
    return '';
  };
  const hasPlayerList = Array.isArray(room.player_list);
  const seatedIds = hasPlayerList
    ? room.player_list.map(playerIdOf).filter((id) => id !== '' && id !== 'init')
    : [];
  const players = seatedIds.length;
  // 房间里在座的机器人数量（按后台下发的机器人 guuid 清单比对）；没带 player_list 时返回 -1（未知）。
  const knownRobots = robotGuuidSet();
  let robotCount = -1;
  if (hasPlayerList) {
    robotCount = 0;
    for (const id of seatedIds) {
      if (knownRobots.has(id)) robotCount += 1;
    }
  }
  // 有真实在座名单就用名单人数；名单为空/缺失才退回 player_and_watcher_count。
  const occupiedTotal = players > 0 ? players : (Number(room.player_and_watcher_count) || 0);
  const humanCount = robotCount >= 0 ? Math.max(0, occupiedTotal - robotCount) : -1;
  // 创建时间：房间列表的 create_datetime（客户端原拼写）；找不到时为空串排最后。
  const createText = String(room.create_datetime || room.create_time || room.created_at || '').trim();
  return {
    id: Number(room.room_id),
    status: room.room_status == null ? '' : String(room.room_status),
    plays: players || Number(room.player_and_watcher_count) || 0,
    maxPlays: Number(room.max_number) || 0,
    pi: normalizePi(piRule || room.game_pi || ''),
    robotCount,
    humanCount,
    createAt: createText,
    raw: room,
  };
}

// 每桌目标机器人：真人越多目标越少；始终给真人留 humanSeatReserve 个空位。
// 空桌（0 真人）再受 emptySeedMaxRobots 限制，避免整桌都是机器人。
function targetRobotsForRoom(maxSeats, humanCount, robotCount) {
  const M = Number(maxSeats) || 0;
  if (M <= 0 || humanCount < 0 || robotCount < 0) return -1; // 房态未知时退回旧上限判断
  const reserve = Math.max(0, Number(cfg.humanSeatReserve || 0));
  const cap = Math.max(1, Number(cfg.maxRobotsPerRoom) || 5);
  let target = Math.max(0, Math.min(cap, M - humanCount - reserve));
  const seedCap = Math.max(0, Number(cfg.emptySeedMaxRobots || 0));
  if (humanCount === 0 && seedCap > 0) {
    // 仅当策略显式填了 >0 的“空桌机器人种子数”才额外限制；0 = 不限制，按空位公式补到目标。
    target = Math.min(target, seedCap);
  }
  return target;
}

function pickRoom(rooms) {
  const usable = [];
  const cap = Math.max(1, Number(cfg.maxRobotsPerRoom) || 5);
  for (const item of rooms || []) {
    const room = parseRoom(item);
    if (!room || !(room.id > 0)) continue;
    if (room.status.includes('关闭')) continue;
    // 默认只进已经开局的房间：等待/准备中的房进去也是空等，等有人开局再进。
    if (!cfg.allowWaitingRoom && (room.status.includes('等待') || room.status.includes('准备'))) continue;
    if (room.maxPlays > 0 && room.plays >= room.maxPlays) continue;
    if (cfg.roomPi.length > 0 && !cfg.roomPi.includes(room.pi)) continue;
    // 余额不够这间房的最低带入就别进：宁可去低底皮房，也别进去干等补分。
    const needBuyin = roomMinBuyin(room.raw || room);
    if (needBuyin > 0 && availableFunds(player()).value < needBuyin) continue;
    // 刚打完一轮的房在避让期内不进：优先别的桌，避让过期后自然会回来。
    if (isRoomAvoided(room.id)) continue;
    let target = targetRobotsForRoom(room.maxPlays, room.humanCount, room.robotCount);
    let need = 0;
    if (target < 0) {
      // 房间列表没带 player_list（旧格式）：退回上限判断，不知道房内机器人时按可尝试处理。
      target = cap;
      need = 1;
    } else {
      need = target - room.robotCount;
      if (need <= 0) continue;
    }
    room.targetRobots = target;
    room.needRobots = need;
    // 权重：有真人的桌优先（陪真人凑桌）；缺口越大权重越大；空桌按种子目标低权重。
    const weight = Math.max(1, need) * (room.humanCount > 0 ? 3 : 1);
    usable.push({ room, weight });
  }
  if (usable.length === 0) return null;
  // 严格优先级：
  //   1) 有真人且还缺机器人的房间（已过滤满座、达到机器人进入目标的）；
  //   2) 兼容旧格式无法识别真人/机器人数的房间；
  //   3) 以上都没有，才去空房间放种子机器人。
  // 同一档内按房间创建时间从早到晚（create_datetime 升序，时间相同按房号），
  // 最早那间坐满/到机器人进入上限后自然轮到下一间；不再随机挑房。
  const hosted = usable.filter((item) => item.room.humanCount > 0);
  const unknown = usable.filter((item) => !(item.room.humanCount >= 0));
  const pool = hosted.length > 0 ? hosted : (unknown.length > 0 ? unknown : usable);
  pool.sort((left, right) => {
    const lt = String(left.room.createAt || '');
    const rt = String(right.room.createAt || '');
    if (lt !== rt) {
      if (lt === '') return 1;
      if (rt === '') return -1;
      return lt < rt ? -1 : 1;
    }
    return Number(left.room.id) - Number(right.room.id);
  });
  return pool[0].room;
}

function roomMinBuyin(room) {
  const rules = room && room.special_rule;
  const list = Array.isArray(rules) ? rules : (rules ? [String(rules)] : []);
  for (const rule of list) {
    const match = String(rule).match(/最小带入\s*([0-9]+)/);
    if (match) return Number(match[1]);
  }
  return 0;
}

function enterRoom(account, room) {
  if (state.paused || state.stopping) return;
  if (Number(room && room.id) !== Number(state.adminTargetRoomId || 0)) state.adminTargetRoomId = 0;
  // 不在俱乐部里房间一定进不去（服务端会拒），先回入会流程，绝不硬进。
  if (cfg.clubId && !clubJoined(account)) {
    state.stage = 'hall';
    state.clubJoined = false;
    log('warn', '当前账号不在俱乐部 ' + cfg.clubId + '，先入会再进房');
    requestJoinClub(account);
    return;
  }
  state.stage = 'room';
  state.enterOk = false;
  // 换到新房间：原房连续带入的计数和结算去重标记一起清零。
  state.stayBuyinCount = 0;
  state.needBuyin = false;
  state.buyinAt = 0;
  state.settleHandledAt = 0;
  state.roomId = Number(room.id);
  state.enterAt = Date.now();
  state.seatConfirmed = false;
  state.sitFallbackTried = false;
  state.seatNo = -1;
  state.resumedSeat = false;
  state.presitSeat = -1;
  state.presitOk = false;
  state.sitSent = false;
  state.seated = false;
  state.roomRound = 0;
  state.roomClosing = false;
  state.roomClosingAt = 0;
  state.seatWaitAt = 0;
  state.sitRetry = 0;
  state.lastRoundId = '';
  state.settledRound = 0;
  state.pairAppliedRound = -1;
  state.pairPlan = null;
  state.pairSlotDeniedRound = -1;
  state.roomInfoRound = -1;
  state.hand = [];
  state.handCount = 0;
  state.selfTakePai = [];
  state.pendingHandCount = 0;
  state.handFillRetry = 0;
  state.roundPlan = null;
  state.plannedRound = 0;
  state.addMore = false;
  state.role = '';
  state.roomMeta = roomMetaOf(room);
  state.potTotal = 0;
  state.beiShuMax = 0;
  state.table = [];
  state.betUnits = [];
  resetTable('waiting', 'enter-room');
  state.minBuyin = roomMinBuyin(room.raw);
  // 换房重新判定：新房间最低带入可能更低，缺钱标记不能沿用。
  state.fundShortage = false;
  state.fundNeed = 0;
  state.fundGold = 0;
  state.fundRejects = 0;
  state.fundRetryAt = 0;
  state.fundAlertAt = 0;
  emit('Waiting', { reason: '正在进入房间 ' + state.roomId + (room.pi ? '（' + room.pi + '）' : ''), roomId: state.roomId });
  account.reqEnterRoom('Custom', state.roomId, JSON.stringify({ special_rule: cfg.enterRule, club_id: cfg.clubId }));
  scheduleRoomPoll();
  state.roomWaitRounds = 0;
  // 已经进了房只是没座位：房间本身不结束，原地等空位，反复进出只会更抢不到座。
  // 但也不能无限等，等满约 3 分钟还是没座就换房。
  function scheduleSeatCheck() {
    later(12000, checkSeated);
  }
  function checkSeated() {
    if (state.stopping || state.paused || state.seated || state.stage !== 'room') return;
    // 余额不足：留在房间里等补分，不算「等座超时」（换房解决不了没钱的问题）。
    if (state.fundShortage) {
      later(12000, checkSeated);
      return;
    }
    if (state.enterOk) {
      state.roomWaitRounds += 1;
      if (state.roomWaitRounds <= 15) {
        if (state.roomWaitRounds === 1) log('info', '已进入房间 ' + state.roomId + '，等空座中');
        scheduleSeatCheck();
        return;
      }
      log('warn', '在房间 ' + state.roomId + ' 等了约 3 分钟仍无空座，换房');
    }
    leaveRoom('enter-timeout');
    later(2000, () => requestRooms(player(), '进入房间超时，重新找房'));
  }
  scheduleSeatCheck();
}

function leaveRoom(reason) {
  const account = player();
  state.adminTargetRoomId = 0;
  cancelAction();
  resetTable('waiting', 'leave-room');
  state.roomMeta = null;
  state.stage = 'hall';
  state.enterOk = false;
  state.reinstateAt = 0;
  state.seated = false;
  state.presitOk = false;
  state.sitSent = false;
  state.seatNo = -1;
  state.presitSeat = -1;
  if (state.roomId) {
    emit('RoomLeft', { reason, roomId: state.roomId });
    state.roomId = 0;
  }
  if (account) {
    try { account.reqLeaveRoom(); } catch (error) { log('warn', '离房请求失败：' + error.message); }
  }
}

// ---- 坐下与带入 ----

function currentMinBuyin() {
  const account = player();
  if (account && account.roomSetting) {
    state.roomSetting = String(account.roomSetting);
  }
  const match = state.roomSetting.match(/最小带入\s*([0-9]+)/);
  if (match) state.minBuyin = Number(match[1]);
  return state.minBuyin;
}

// 座位真的没了（留座到期被收座 / 被服务端清座 / 主动站起）才走这里。
// 一轮结算完是离房换桌，不走这条，见 leaveAfterSettle。
function resetSeat(reason) {
  state.seatConfirmed = false;
  state.seated = false;
  state.seatNo = -1;
  state.sitSent = false;
  state.presitOk = false;
  state.presitSeat = -1;
  state.presitAt = 0;
  state.reinstateAt = Date.now();
  state.reinstateCount += 1;
  // 座位都没了，本局的手牌和计划一并作废。
  state.hand = [];
  state.handCount = 0;
  state.selfTakePai = [];
  state.pendingHandCount = 0;
  state.handFillRetry = 0;
  state.roundPlan = null;
  state.plannedRound = 0;
  state.addMore = false;
  state.role = '';
  state.genScore = 0;
  state.beicount = 0;
  state.potTotal = 0;
  state.beiShuMax = 0;
  state.myBet = 0;
  state.table = [];
  state.betUnits = [];
  // 先告诉后台「已丢座」再报等待，后台的座位号不会停在旧值上。
  emit('PlayerUnseated', { reason, reinstateCount: state.reinstateCount }, { roomId: state.roomId });
  emit('Waiting', { reason: '座位已释放，重新占座中', roomId: state.roomId });
  terminalLog('info', '已丢座（' + reason + '），重新占座（第 ' + state.reinstateCount + ' 次）');
  // 不能只等下一次座位表广播：这里主动排一次重试。
  later(cfg.reinstateDelayMs + 500, tryTakeSeat);
}

// 返回这一桌上所有「空」的座号（按座号升序）。
// 服务端会在玩家列表里用 id=init 的占位行标记空座；没下发占位行时按房间上限兜底推算。
function freeSeats(players) {
  const seats = [];
  const used = new Set();
  for (const item of players || []) {
    const num = Number(item.num);
    if (!Number.isFinite(num) || num < 0) continue;
    if (String(item.id) === 'init') {
      if (!seats.includes(num)) seats.push(num);
      continue;
    }
    used.add(num);
  }
  // 座位数：优先用房间列表/房间信息的 maxSeats，取不到就从 roomSetting 的「8人」里读。
  let maxSeats = Number(state.roomMeta && state.roomMeta.maxSeats) || 0;
  if (maxSeats <= 0) {
    const match = String(state.roomSetting || '').match(/([0-9]+)\s*人/);
    if (match) maxSeats = Number(match[1]) || 0;
  }
  if (maxSeats <= 0) maxSeats = 8;
  // 不能只信 PlayerList 里的 init 空位占位：名单可能滞后/漏项（实测某房显示 5/8 时
  // 名单只给了一个 init 座 4，预坐 4 失败后就误判“没有可用空座”离房去坐空房）。
  // 始终补齐 0..maxSeats-1 中已占座号之外的所有候选，让 badSeats 拒绝后还能继续试下一个。
  for (let seat = 0; seat < maxSeats; seat += 1) {
    if (!used.has(seat) && seats.indexOf(seat) < 0) seats.push(seat);
  }
  return seats.sort((left, right) => left - right);
}

// 在房间里主动找一个空座并预坐。进房、下桌、预坐失败都靠它推进，不必等下一次座位表广播。
// 同桌机器人数量：只统计本房里“确实是机器人账号”的占座者（排除自己）；真人不算。
// 机器人 guuid 清单由后台按 mgr_automation_robot 账号映射下发（XUAN_ROBOT_GUUIDS / 心跳热更新）。
let robotGuuidSetCacheRaw = null;
let robotGuuidSetCache = new Set();
function robotGuuidSet() {
  const rawKey = Array.isArray(cfg.robotGuuids) ? cfg.robotGuuids.join(',') : String(cfg.robotGuuids || '');
  if (rawKey === robotGuuidSetCacheRaw) return robotGuuidSetCache;
  const set = new Set();
  const raw = Array.isArray(cfg.robotGuuids) ? cfg.robotGuuids : String(cfg.robotGuuids || '').split(',');
  for (const item of raw) {
    const id = String(item == null ? '' : item).trim();
    if (id !== '') set.add(id);
  }
  robotGuuidSetCacheRaw = rawKey;
  robotGuuidSetCache = set;
  return set;
}

let robotGuuidsWarned = false;

function seatedRobotsInRoom() {
  const list = Array.isArray(state.players) ? state.players : [];
  const known = robotGuuidSet();
  if (known.size === 0 && !robotGuuidsWarned) {
    robotGuuidsWarned = true;
    terminalLog('warn', '未收到机器人账号清单（XUAN_ROBOT_GUUIDS），同桌机器人计数暂时退回统计全部占座者，可能把真人也算进去');
  }
  const isSeatHolding = (status) => ['ready', 'running', 'sit', 'sited', 'play', 'playing', 'leave'].indexOf(status) >= 0;
  let n = 0;
  let totalSeated = 0;
  for (const item of list) {
    if (!item) continue;
    const id = String(item.id || '');
    if (id === String(state.guuid || '')) continue;
    if (!isSeatHolding(String(item.status || '').toLowerCase())) continue;
    totalSeated += 1;
    // 清单存在时只统计清单内账号（真人 guuid 不在清单内 → 不计入）；清单为空才退回旧口径。
    if (known.size === 0 || known.has(id)) n += 1;
  }
  // players 为空时退回座位表（只有 guuid 可用，同样按清单过滤）。
  if (totalSeated === 0) {
    for (const seat of (state.tableSeats || [])) {
      if (!seat || seat.isSelf) continue;
      if (Number(seat.seat) < 0) continue;
      totalSeated += 1;
      const id = String(seat.guuid || '');
      if (known.size === 0 || known.has(id)) n += 1;
    }
  }
  return n;
}

// 本房机器人已满：记避让并换房。
function leaveBecauseRoomFull(full, cap) {
  const room = Number(state.roomId) || 0;
  terminalLog('info', '同桌机器人 ' + full + '/' + (cap || cfg.maxRobotsPerRoom) + ' 已满（按每桌预留空位/仅计机器人账号），换房（房间 '
    + room + '）');
  if (room > 0) state.avoidRooms.set(room, Date.now() + cfg.roomAvoidMs);
  state.badSeats.clear();
  state.needBuyin = false;
  leaveRoom('room-full');
  emit('Waiting', { reason: '同桌机器人已满，换房', retryInSeconds: Math.round(cfg.roomRetryMs / 1000) });
  later(1500, () => requestRooms(player(), '同桌机器人已满'));
}

function tryTakeSeat() {
  if (pendingBusy()) {
    later(500, tryTakeSeat);
    return;
  }
  if (state.stopping || state.paused || state.seated) return;
  // 人数不足倒计时期间先不抢座/换位：这时候反复站起坐下最像机器人，等房间恢复或真正关闭。
  if (state.roomClosing) return;
  // 余额不足：不抢座、不预坐，等观察器发现补分后再来。
  if (state.fundShortage) { watchFunds(); return; }
  if (state.stage !== 'room' || !state.roomId) return;
  // 同桌目标机器人数：按“总座位 - 真人数 - 每桌预留空位”计算；空桌只放种子数。
  // 达到目标就不再抢座、直接换房，避免多台同时看到缺口后一起挤进同一桌。
  {
    const occ = roomReserveOccupancy(false);
    const seated = Math.max(seatedRobotsInRoom(), occ.robots);
    const cap = occ.maxSeats ? occ.target : Math.max(1, Number(cfg.maxRobotsPerRoom) || 5);
    if (seated >= cap) {
      leaveBecauseRoomFull(seated, cap);
      return;
    }
  }
  // 预坐阶段服务端也会按余额判；本地先按俱乐部金币挡一道，钱不够就不发请求。
  {
    const min = currentMinBuyin();
    const funds = availableFunds(player());
    if (min > 0 && funds.value < min) {
      // 进了不该进的房（列表里没带最低带入、或余额刚变）：退回大厅，按余额重新挑低底皮房；
      // 所有房都够不到时，找房那一步会在大厅等补分（markFundShortage）。
      log('warn', '房间 ' + state.roomId + ' 最低带入 ' + min + '，俱乐部金币只有 ' + funds.value + '，退回大厅换低底皮房');
      const leaving = Number(state.roomId) || 0;
      if (leaving > 0) state.avoidRooms.set(leaving, Date.now() + 90000); // 90 秒内不再回这间
      state.badSeats.clear();
      leaveRoom('funds-low-for-room');
      emit('Waiting', { reason: '余额不够本房，退回大厅找低底皮房间', retryInSeconds: Math.round(cfg.roomRetryMs / 1000) });
      later(1500, () => requestRooms(player(), '余额不足，换低底皮房'));
      return;
    }
  }
  if (Date.now() - state.reinstateAt < cfg.reinstateDelayMs) {
    // 刚丢座的几秒内座位表还在刷新，等过了再抢。
    later(cfg.reinstateDelayMs + 200, tryTakeSeat);
    return;
  }
  // 刚发过预坐请求，等回包：否则同一秒内会连着预坐 0、1、2、3 号位。
  if (state.presitAt && Date.now() - state.presitAt < 1500 && !state.seated) {
    later(600, tryTakeSeat);
    return;
  }
  if (state.seatNo < 0 && state.enterAt && Date.now() - state.enterAt < 3000) {
    // 刚进房：先等座位表把「我是几号位」确认下来。这段时间抢座必然撞到别人的/自己的座位。
    later(600, tryTakeSeat);
    return;
  }
  let players = state.rawPlayers.length > 0 ? state.rawPlayers : state.players;
  if (players.length === 0) {
    // 还没拿到座位表：先要一次并等（进房必有 PlayerList）。否则会在「其实已有留座」的情况下
    // 抢先预坐别人的座位，一路 770/769，钱也带不进去。
    const account0 = player();
    // 主动要座位表要节流：以前每 500ms 要一次，服务端会当成异常请求直接把连接踢掉（进房 3 秒必断）。
    if (account0 && (!state.lastPlayerListReqAt || Date.now() - state.lastPlayerListReqAt > 2500)) {
      state.lastPlayerListReqAt = Date.now();
      try { account0.reqPlayerList(); } catch (error) { /* 断线忽略 */ }
    }
    if (!state.seatWaitSince) state.seatWaitSince = Date.now();
    if (Date.now() - state.seatWaitSince < 2500) {
      later(800, tryTakeSeat);
      return;
    }
  }
  players = state.rawPlayers.length > 0 ? state.rawPlayers : state.players;
  const seats = freeSeats(players);
  const candidates = seats.filter((item) => !state.badSeats.has(item));
  if (candidates.length === 0) {
    // 刚进房时座位表可能还没下发：这种情况不能当成「这桌没空座」，等一等再抢。
    if (seats.length === 0 && state.sitRetry < 8) {
      state.sitRetry += 1;
      later(1000, tryTakeSeat);
      return;
    }
    // 满座但房里有人：先观战等空位，不要立刻离房。
    // 之前这里直接 leave，导致「人一走没人补位」；留一个观战机位，等人离桌就能补上。
    const waitElapsed = state.enterAt ? Date.now() - state.enterAt : 0;
    const assignedTargetFull = Number(state.adminTargetRoomId || 0) === Number(state.roomId);
    if (assignedTargetFull && state.players.length > 0) {
      terminalLog('info', '后台指派的目标房 ' + state.roomId + ' 当前没有空座位，结束目标房尝试，继续原自动找房流程');
    }
    if (!assignedTargetFull && state.players.length > 0 && waitElapsed < 180000) {
      if (!state.seatWaitAt || Date.now() - state.seatWaitAt > 4000) {
        state.seatWaitAt = Date.now();
        log('info', '房间 ' + state.roomId + ' 满座，先观战等空位（已等 ' + Math.round(waitElapsed / 1000) + ' 秒）');
      }
      later(5000 + Math.floor(Math.random() * 3000), tryTakeSeat);
      return;
    }
    // 房里没人或已经等满 3 分钟：换房，别在这张空桌上耗。
    log('warn', '房间 ' + state.roomId + ' 没有可用空座（本房试过 ' + state.badSeats.size + ' 个座位），换房');
    state.sitRetry = 0;
    state.badSeats.clear();
    // 短避让 30 秒：否则下一条找房结果还是这间，会 1 秒一圈来回进出。
    const leaving = Number(state.roomId) || 0;
    if (leaving > 0) state.avoidRooms.set(leaving, Date.now() + 30000);
    leaveRoom('no-free-seat');
    emit('Waiting', { reason: '本房没有空座位，换其他房间', retryInSeconds: Math.round(cfg.roomRetryMs / 1000) });
    later(1500, () => requestRooms(player(), '本房无空座，换房'));
    return;
  }
  // 真人不会所有号都抢同一个最低空座：按账号稳定散开，减少 770 撞座和反复换位。
  let seatHash = 0;
  for (const ch of String(cfg.account || '')) seatHash = ((seatHash * 31) + ch.charCodeAt(0)) | 0;
  const seat = candidates[Math.abs(seatHash) % candidates.length];
  if (state.presitSeat === seat) {
    if (state.presitOk) {
      // 预坐成功但还没坐进去（典型是当时余额不够）：借这次机会再试一次带入。
      const current = player();
      if (current && !state.seated) sendSit(current);
      return;
    }
    // 预坐请求还在路上，别因为座位表刷新就重复发。
    if (Date.now() - state.presitAt < 5000) return;
  }
  state.presitSeat = seat;
  // 真实时序：先发「玩家_补芒_查询」→ 等服务端回「不补芒」→ 才发「预坐_事件」。
  // 不再两个包同时发（之前补芒+预坐一起打出去，服务端会按未确认状态回 769）。
  const presitAccount = player();
  if (!presitAccount) return;
  state.presitOk = false;
  state.sitSent = false;
  state.presitAt = Date.now();
  state.presitSeatWant = seat;
  try {
    presitAccount.reqGameCommand(JSON.stringify({ header: '玩家_补芒_查询', context: '坐下' + seat }), '玩家_补芒_查询');
  } catch (error) { /* 断线忽略 */ }
  log('info', '补芒查询（坐下' + seat + '）');
  // 回包（PromptInfo2 不补芒）会触发 sendPresitNow；700ms 没回也兜底发一次，避免卡住。
  later(700, () => {
    if (state.presitSeatWant !== seat) return;
    if (state.pendingReq && state.pendingReq.name === '预坐') return;
    sendPresitNow(seat);
  });
}

// 真正发预坐（补芒回包到达或超时兜底时调用）
function sendPresitNow(seat) {
  if (state.presitSeatWant !== seat) return;
  state.presitSeatWant = -1;
  const account = player();
  if (!account) return;
  setPending('预坐');
  account.reqRoomCommand(JSON.stringify({ header: '预坐_事件', site: seat }), '预坐_事件');
  log('info', '预坐座位 ' + seat);
}

// 可用带入资金：有俱乐部时扣俱乐部金币，没有俱乐部（或没读到）才退回账号金币。
function availableFunds(account) {
  if (cfg.clubId) return { value: Number(cfg.clubGold || 0), source: 'club' };
  const gold = account && account.gold !== undefined && account.gold !== null ? Number(account.gold) : 0;
  return { value: gold, source: 'account' };
}

// 余额不足：停下所有坐下动作、报一次警，等后台补分后再自动继续。
// 关键点：**只有余额真的变了才立刻重试**，否则按 60s→300s 退避重探，
// 避免「坐下 → 770 → 立刻重试」把日志和服务端刷满（也会让告警反复开关）。
function markFundShortage(gold, need) {
  state.fundShortage = true;
  state.fundNeed = need > 0 ? need : state.minBuyin;
  state.fundGold = gold;
  state.fundRejects += 1;
  // 连续被拒时按指数退避重探，最长 5 分钟一次。
  const backoff = Math.min(60000 * Math.pow(2, Math.max(0, state.fundRejects - 1)), 300000);
  state.fundRetryAt = Date.now() + backoff;
  // 后台列表要靠这条事件把状态标成「额度不足」，所以节流放宽到 10 秒（原来 60 秒，重启后常常一次都不发）。
  if (!state.fundAlertAt || Date.now() - state.fundAlertAt > 10000) {
    state.fundAlertAt = Date.now();
    const rule = String(state.roomSetting || '').slice(0, 80);
    const attempt = state.sitAttempted && state.lastSitMoney > 0
      ? '已试到带入 ' + state.lastSitMoney
      : '本地判断不足，未发起坐下';
    const who = cfg.clubId ? '俱乐部金币 ' + gold : '账号可用 ' + gold;
    const message = '服务端判定带入失败（俱乐部额度/积分不足）：' + who + '，' + attempt
      + '，本地读到最低带入 ' + state.fundNeed
      + '，已暂停坐下等待补分' + (rule ? '；房间规则：' + rule : '');
    emit('FundShortage', { gold, need: state.fundNeed, rejects: state.fundRejects, roomId: state.roomId, message });
    terminalLog('warn', message);
  }
  // 已经坐在桌上/留座但筹码不足继续带入：不能一直“留座等倒计时”占着座位，
  // 立即离桌把位置让出来，回到大厅等补分（补分到位后由 watchFunds/找房重新入座）。
  if (state.stage === 'room' && state.roomId && (state.seated || state.seatLeft || state.needBuyin)) {
    leaveRoomForEmptyStack(gold, state.fundNeed);
    return;
  }
  watchFunds();
}

// 筹码不足（输完/不够带入）：离桌让座，绝不留在座位上等倒计时。
function leaveRoomForEmptyStack(gold, need) {
  if (state.stopping || state.paused || !state.roomId) return;
  const roomId = state.roomId;
  state.needBuyin = false;
  state.buyinAt = 0;
  terminalLog('warn', '筹码不足（可用 ' + gold + '，最低带入 ' + need + '）：不留在座位等倒计时，立即离桌让位');
  leaveRoom('fund-empty');
  state.stage = 'hall';
  emit('Waiting', { reason: '筹码不足离桌让位，等待补分后重新找房', retryInSeconds: Math.round(cfg.roomRetryMs / 1000) });
  later(1200, () => requestRooms(player(), '筹码不足离桌后重新找房'));
}

// 带入候选：从小到大试，最高到全部余额。本地最小带入可能被解析小（房间串里有多处数字），
// 逐级试既能坐到桌，又不会一上来就把全部钱推上桌。
function buyinLadder(min, gold) {
  const base = min > 0 ? min * cfg.buyinMultiple : 100 * cfg.buyinMultiple;
  const list = [base, base * 2, base * 4];
  if (gold > 0) {
    list.push(Math.floor(gold / 2), gold);
  }
  const unique = [...new Set(list.filter((value) => value > 0 && (!gold || value <= gold)))];
  return unique.length > 0 ? unique : [base];
}

// 770 不是「只有缺钱」才回的：座位被占、带入被拒都可能回 770。
// 以服务端最近 3 秒的提示文案为准，避免把「当前座位已有玩家」误报成余额不足。
function looksLikeFundShortage() {
  if (!state.lastPromptAt || Date.now() - state.lastPromptAt > 3000) return false;
  return String(state.lastPromptText || '').includes('带入金币不足');
}

// 服务端回 770（带入金币不足）时的判定：
// 先加码重试（本地算的带入可能低于这个房间的真实要求），加到余额上限还被拒才算真的没钱。
function handleSitRejected(gold, min) {
  const ladder = buyinLadder(min, gold);
  if (state.buyinTry < ladder.length - 1) {
    state.buyinTry += 1;
    state.sitSent = false;
    state.presitOk = false;
    terminalLog('warn', '带入 ' + state.lastSitMoney + ' 被服务端判金币不足，提高到 ' + ladder[state.buyinTry] + ' 再试');
    later(2000, tryTakeSeat);
    return;
  }
  markFundShortage(gold, min);
}

// 观察器：每 5 秒看一次。余额比报警时更高 → 立刻恢复；否则到退避时间再探一次。
function watchFunds() {
  if (state.fundTimer) return;
  const tick = () => {
    state.fundTimer = null;
    if (state.stopping || state.paused || !state.fundShortage) return;
    const account = player();
    const gold = availableFunds(account).value;
    const raised = gold > state.fundGold;
    const due = Date.now() >= state.fundRetryAt;
    if (!raised && !due) {
      state.fundTimer = later(5000, tick);
      return;
    }
    const reason = raised ? '余额已从 ' + state.fundGold + ' 补到 ' + gold : '到退避时间，重新试一次';
    state.fundShortage = false;
    if (raised) {
      state.fundRejects = 0;
      state.fundAlertAt = 0;
      emit('FundRestored', { gold, need: state.fundNeed, roomId: state.roomId });
      terminalLog('info', reason + '，恢复坐下');
    } else {
      terminalLog('info', reason);
    }
    if (state.stage === 'hall') {
      requestRooms(player(), '余额恢复，重新找房');
      return;
    }
    tryTakeSeat();
  };
  state.fundTimer = later(5000, tick);
}

// 真的坐上了：清掉缺钱计数，后台告警由底座按下一次事件关掉。
function clearFundShortage() {
  state.fundShortage = false;
  state.fundRejects = 0;
  state.fundAlertAt = 0;
  state.fundRetryAt = 0;
}

// 留座（服务端已确认「已有留座位置/已经坐下」）但桌面没钱时，
// sendSit 会被 seatConfirmed 守卫挡掉，导致永远补不上分。
// 这里直接发「坐下_事件 + 带钱 + 申请」，专门用于留座补分。
function sendApplyBuyin(account, why, force) {
  if (!account) return;
  if (pendingBusy()) { later(600, () => sendApplyBuyin(account, why, force)); return; }
  if (state.paused || state.stopping) return;
  const minNow = currentMinBuyin();
  // 桌面分够下一次带入就不用补；只剩零头（不够带入）也要补。
  // force=true：服务端要求重新选带入（如 770「请先选择带入分数」），即使桌面有钱也必须带 money。
  if (!force && Number(state.money) > 0 && (minNow <= 0 || Number(state.money) >= minNow)) {
    if (String(state.lastApplySkip || '') !== 'money:' + state.money) {
      state.lastApplySkip = 'money:' + state.money;
      terminalLog('info', '补分跳过：桌面还有 ' + state.money + ' 分（' + (why || '-') + '）');
    }
    return;
  }
  const min = minNow;
  const gold = availableFunds(account).value;
  if (min > 0 && gold < min) {
    terminalLog('warn', '补分跳过：俱乐部金币 ' + gold + ' < 最低带入 ' + min);
    markFundShortage(gold, min);
    return;
  }
  let money = min > 0 ? min * cfg.buyinMultiple : 100 * cfg.buyinMultiple;
  if (gold > 0) money = Math.min(money, gold);
  if (money <= 0) { markFundShortage(gold, min); return; }
  state.sitSent = true;
  setPending('坐下');
  account.reqRoomCommand(JSON.stringify({
    header: '坐下_事件',
    money,
    ready: 1,
    type: '申请',
    club_id: state.roomClubId || cfg.clubId,
  }), '坐下_事件1');
  terminalLog('info', '留座补分 ' + money + '（type=申请）');
}

function sendSit(account, mode) {
  if (pendingBusy()) {
    later(600, () => sendSit(account, mode));
    return;
  }
  // 这里只管「预坐成功后的一次带入」。seated 可能已经为真（预坐占座成功但还没带入），
  // 所以不能拿 seated 当守卫，只认 sitSent 和座位号。
  if (state.sitSent || state.seatNo < 0) return;
  // 服务端已经回过「玩家已经坐下 / 已有留座位置」：人就在座上，再发坐下必被拒（769）。
  if (state.seatConfirmed) return;
  // 已被服务端判额度/积分不足：停手等补分，别再发（发了也是 769）。
  if (state.fundShortage) return;
  // 「回座」模式（已坐过 / 留座恢复）：
  //  - 桌面还有分 → 只发 {site} 回座，不带 money；
  //  - 桌面没分 → 带 money，但 type 必须是「申请」（预坐后的首次带入才是「直接」）。
  if (mode === 'apply' && state.money > 0) {
    state.sitSent = true;
    setPending('坐下');
    account.reqRoomCommand(JSON.stringify({ header: '坐下_事件', site: state.seatNo }), '坐下_事件');
    terminalLog('info', '已发给服务器：回座（坐下_事件 site=' + state.seatNo + '，不带带入）');
    return;
  }
  if (mode === 'apply') mode = 'apply-money';
  if (mode === 'fallback') {
    // 769 之后的回退组合：最低带入 + 「申请」（历史实测能过的报文）
    mode = 'apply-money';
    const fallbackMin = currentMinBuyin();
    state.lastSitMoney = fallbackMin > 0 ? fallbackMin : 50;
    state.sitSent = true;
    setPending('坐下');
    terminalLog('info', '已发给服务器：带入 ' + state.lastSitMoney + '（type=申请，回退组合）');
    account.reqRoomCommand(JSON.stringify({
      header: '坐下_事件',
      money: state.lastSitMoney,
      ready: 1,
      type: '申请',
      club_id: state.roomClubId || cfg.clubId,
    }), '坐下_事件1');
    return;
  }
  const min = currentMinBuyin();
  const funds = availableFunds(account);
  const gold = funds.value;
  // 连最小带入都不够（含 0）就不要再发坐下：服务端必回 770，只会刷错误码。
  if (min > 0 && gold < min) {
    markFundShortage(gold, min);
    return;
  }
  const ladder = buyinLadder(min, gold);
  let money = ladder[Math.min(state.buyinTry, ladder.length - 1)];
  if (gold > 0) money = Math.min(money, gold);
  if (money <= 0) {
    markFundShortage(gold, min);
    return;
  }
  // 服务端给了「默认带入分数」就用它：大多数房间的合法带入就是这个值，
  // 自己按最低带入算出来的 50/100 经常不在允许档位里（会被回 769「请先选择带入分数」）。
  if (state.buyInDefault > 0) money = state.buyInDefault;
  // 真实客户端带入常见就是 100（房间最小带入）；低于 100 会被服务端当非法分数回 769。
  if (money < 100) money = 100;
  // 夹进服务端允许的带入区间（超上限会被回 769）。
  if (state.buyInMax > 0 && money > state.buyInMax) money = state.buyInMax;
  if (state.buyInMin > 0 && money < state.buyInMin) money = state.buyInMin;
  if (state.buyInStep > 1) money = Math.max(state.buyInStep, Math.floor(money / state.buyInStep) * state.buyInStep);
  if (money <= 0 && state.buyInDefault > 0) money = state.buyInDefault;
  state.lastSitMoney = money;
  state.sitAttempted = true;
  state.sitSent = true;
  setPending('坐下');
  terminalLog('info', '已发给服务器：带入 ' + money + '（type=' + (mode === 'apply-money' ? '申请' : '直接')
    + '，服务端区间 ' + state.buyInMin + '~' + state.buyInMax + '，桌面 ' + state.money + '）');
  account.reqRoomCommand(JSON.stringify({
    header: '坐下_事件',
    money,
    ready: 1,
    // 真实客户端：预坐后传「直接」；已经坐过、局间补分传「申请」。
    type: mode === 'apply-money' ? '申请' : '直接',
    // 真实客户端用的是「当前房间所属俱乐部」，不是配置里的俱乐部。
    club_id: state.roomClubId || cfg.clubId,
  }), '坐下_事件1');
  later(cfg.sitTimeoutMs, () => {
    if (state.stopping || state.seated) return;
    log('warn', '带入确认超时，重新占座');
    state.presitOk = false;
    state.sitSent = false;
    state.seatNo = -1;
    state.presitSeat = -1;
  });
}

// 打完一轮的房间在这个窗口内不再进：留时间给别的房，也让这张桌换换人。
function avoidRoom(roomId) {
  const id = Number(roomId) || 0;
  if (id <= 0) return;
  state.avoidRooms.set(id, Date.now() + cfg.roomAvoidMs);
}

function isRoomAvoided(roomId) {
  const id = Number(roomId) || 0;
  const until = state.avoidRooms.get(id);
  if (!until) return false;
  if (Date.now() >= until) {
    state.avoidRooms.delete(id);
    return false;
  }
  return true;
}

// 一轮结算完就离开这间房，去别的房开下一轮（房间本身不结束，人走就行）。
// 刚离开的房间在 cfg.roomAvoidMs 内不再进；找不到别的房就一直等，
// requestRooms 15 秒一轮，避让过期后自然会回到这间。
function leaveAfterSettle(reason, avoidOverrideMs) {
  if (state.stopping || !state.roomId) return;
  const roomId = state.roomId;
  const avoidMs = Number(avoidOverrideMs) > 0 ? Number(avoidOverrideMs) : cfg.roomAvoidMs;
  if (avoidMs > 0) state.avoidRooms.set(roomId, Date.now() + avoidMs);
  leaveRoom(reason);
  state.stage = 'hall';
  terminalLog('info', '本轮结束，离开房间 ' + roomId + '（' + Math.round(avoidMs / 60000) + ' 分钟内不再进）');
  emit('Waiting', { reason: '本轮结束，换房', retryInSeconds: Math.round(cfg.roomRetryMs / 1000) });
  later(1500, () => requestRooms(player(), '本轮已结束，找其他房间'));
}

// 后台改房指令：有进行中的牌局必须等本局结算；结算后才会调用这里真正离房。
function applyPendingRoomChange(reason) {
  const pending = state.pendingRoomChange;
  if (!pending) return false;
  state.pendingRoomChange = null;
  if (state.stopping) return false;
  const account = player();
  if (!account) return false;
  if (pending.mode === 'room') {
    const target = Number(pending.roomId) || 0;
    if (target <= 0) return false;
    if (Number(state.roomId) === target) {
      terminalLog('info', '后台指派：已经在目标房间 ' + target + '，无需切换');
      return true;
    }
    const fromRoom = Number(state.roomId) || 0;
    if (fromRoom > 0) leaveRoom('admin-assign');
    else state.stage = 'hall';
    emit('Waiting', { reason: '后台指派：前往房间 ' + target, roomId: target });
    terminalLog('info', '后台指派：' + (fromRoom > 0 ? '离开房间 ' + fromRoom + '，' : '') + '前往房间 ' + target + '（' + reason + '）');
    later(1500, () => {
      if (state.stopping || state.paused) return;
      const current = player();
      if (!current) return;
      state.adminTargetRoomId = target;
      enterRoom(current, { id: target, maxPlays: 0, pi: '', status: '', raw: null });
    });
    return true;
  }
  if (state.roomId) {
    leaveAfterSettle('admin-rematch');
  } else {
    state.stage = 'hall';
    emit('Waiting', { reason: '后台指令：重新寻找房间' });
    terminalLog('info', '后台指令：当前不在房间，重新找房（' + reason + '）');
    later(1500, () => {
      if (state.stopping || state.paused) return;
      requestRooms(player(), '后台指令重新找房');
    });
  }
  return true;
}

function queueRoomRedirect(input) {
  if (state.stopping) return;
  const mode = String((input && input.mode) || '').trim().toLowerCase();
  const roomId = Number(input && input.roomId) || 0;
  if (mode !== 'room' && mode !== 'find') {
    terminalLog('warn', '忽略未知的后台改房指令');
    return;
  }
  if (mode === 'room' && roomId <= 0) {
    terminalLog('warn', '后台指派缺少目标房间');
    return;
  }
  if (mode === 'room' && Number(state.roomId) === roomId) {
    terminalLog('info', '后台指派：已经在目标房间 ' + roomId + '，无需切换');
    return;
  }
  state.pendingRoomChange = { mode, roomId, requestedAt: Date.now() };
  const label = mode === 'room' ? '指派到房间 ' + roomId : '退出房间重新找房';
  const inRound = state.seated && state.roomRound > 0 && state.settledRound !== state.roomRound;
  if (inRound) {
    terminalLog('info', '收到后台指令：' + label + '，需要先完成当前第 ' + state.roomRound + ' 局');
    return;
  }
  if (state.paused) {
    terminalLog('info', '收到后台指令：' + label + '，机器人已暂停，恢复运行后执行');
    return;
  }
  terminalLog('info', '收到后台指令：' + label + '，当前没有进行中的牌局，立即执行');
  applyPendingRoomChange('admin-command');
}

// 当前房间“真人 / 机器人 / 目标机器人 / 超出目标需让座人数”。
// 只把占座状态的人算在内；机器人按后台下发的 guuid 清单识别，不在清单的算真人。
function roomReserveOccupancy(includeSelf = true) {
  const players = Array.isArray(state.players) ? state.players : [];
  const known = robotGuuidSet();
  const selfId = String(state.guuid || '');
  let humans = 0;
  let robots = 0;
  let occupied = 0;
  // state.players 已经把空位占位（id=init）过滤掉了，这里每一项都是真实玩家。
  // 注意：真实玩家在结算/重新带入期间 status 也可能是 "init"（实测 PlayerList 如此），
  // 不能再按 status 过滤，否则结算后让座检查会把全桌算成 0 人、永远不触发让座。
  // includeSelf=false 用于尚未入座的机器人检查本房名额：PlayerList 可能已包含自己的 init/leave 行，
  // 不能把自己算成“已有一位机器人”导致 5/6 的房间误判 6/6 已满而放弃入座。
  for (const item of players) {
    if (!item) continue;
    const id = String(item.id || '');
    if (id === '' || id === 'init') continue;
    if (!includeSelf && selfId && id === selfId) continue;
    occupied += 1;
    if (known.has(id)) robots += 1; else humans += 1;
  }
  // 房间总座位数：房间列表/断线恢复后的 roomMeta.maxSeats；缺失时不要用 occupied+2 反推
  // （7 台机器人会被推成 9 座，目标变成 7，导致 7 台永远不触发让座）。默认按 8 座房。
  let maxSeats = Number(state.roomMeta && state.roomMeta.maxSeats) || 0;
  if (maxSeats <= 0) {
    const seatMatch = String(state.roomSetting || '').match(/([0-9]+)\s*人/);
    if (seatMatch) maxSeats = Number(seatMatch[1]) || 0;
  }
  if (maxSeats <= 0) maxSeats = 8;
  const reserve = Math.max(0, Number(cfg.humanSeatReserve || 0));
  const cap = Math.max(1, Number(cfg.maxRobotsPerRoom) || 5);
  let target = Math.max(0, Math.min(cap, maxSeats - humans - reserve));
  const seedCap = Math.max(0, Number(cfg.emptySeedMaxRobots || 0));
  if (humans === 0 && seedCap > 0) target = Math.min(target, seedCap);
  return { humans, robots, occupied, maxSeats, reserve, target, surplus: Math.max(0, robots - target) };
}

// 给真人让座的轻量令牌：向 XuanManager 申请，同一房间同一轮只批一台机器人。
// 服务端/令牌不可用时退回确定性兜底：房内机器人按 hash(房号|局号|guuid) 排序，仅排第一的机器人本轮可让座，
// 保证“各自调度”也不会一堆机器人同时离桌。
function localYieldFallbackGrant(roomId, roundId) {
  try {
    const crypto = require('crypto');
    const known = robotGuuidSet();
    const ids = [];
    const everyone = [];
    const self = String(state.guuid || '');
    for (const item of (Array.isArray(state.players) ? state.players : [])) {
      const id = String(item && item.id != null ? item.id : '').trim();
      if (id === '' || id === 'init') continue;
      everyone.push(id);
      if (known.has(id)) ids.push(id);
    }
    // 机器人清单为空/未下发时不能直接 false 把所有机器人锁死在“续入再打一轮”循环里：
    // 退回按房内所有占座者（含自己）做同一套哈希，仍保证同一房间同一轮只选中一台。
    let candidates = ids;
    if (candidates.length === 0) {
      if (self && everyone.indexOf(self) < 0) everyone.push(self);
      candidates = everyone;
    }
    if (candidates.length === 0) return true;
    const score = (id) => crypto.createHash('sha1').update(String(roomId) + '|' + String(roundId) + '|' + id).digest('hex');
    candidates.sort((left, right) => {
      const a = score(left); const b = score(right);
      return a < b ? -1 : (a > b ? 1 : 0);
    });
    return String(candidates[0]) === self;
  } catch (error) {
    // 兜底再异常也不能让轮换永久卡死：允许本次离房（下一轮自然重新排队）。
    return true;
  }
}

function claimRoomYieldToken(roomId, roundId, callback) {
  const base = String(env('XUAN_AGENT_SERVER', '')).trim();
  let token = String(env('XUAN_AGENT_TOKEN', '')).trim();
  const tokenFile = String(env('XUAN_AGENT_TOKEN_FILE', '')).trim();
  if (tokenFile) {
    try {
      const fromFile = fs.readFileSync(tokenFile, 'utf8').trim();
      if (fromFile) token = fromFile;
    } catch (error) { /* 用 env token */ }
  }
  if (!base || !token) { callback(localYieldFallbackGrant(roomId, roundId), 'local'); return; }
  let done = false;
  const finish = (grant, source) => {
    if (done) return;
    done = true;
    callback(!!grant, source);
  };
  let target;
  try { target = new URL(base.replace(/\/+$/, '') + '/agent/v1/room/yield-claim'); }
  catch (error) { finish(localYieldFallbackGrant(roomId, roundId), 'local'); return; }
  const body = JSON.stringify({ room_id: roomId, round_id: roundId, robot_id: Number(cfg.robotId) || 0 });
  const client = target.protocol === 'https:' ? https : http;
  const req = client.request({
    protocol: target.protocol,
    hostname: target.hostname,
    port: target.port || (target.protocol === 'https:' ? 443 : 80),
    path: target.pathname + target.search,
    method: 'POST',
    timeout: 1200,
    headers: {
      'Content-Type': 'application/json',
      'Content-Length': Buffer.byteLength(body),
      'X-Agent-Token': token,
    },
  }, (res) => {
    let text = '';
    res.on('data', (chunk) => { if (text.length < 8192) text += chunk; });
    res.on('end', () => {
      try {
        const parsed = JSON.parse(text);
        const data = parsed && parsed.data ? parsed.data : parsed;
        finish(!!(data && data.grant === true), 'server');
      } catch (error) { finish(localYieldFallbackGrant(roomId, roundId), 'local'); }
    });
    res.on('error', () => finish(localYieldFallbackGrant(roomId, roundId), 'local'));
  });
  req.on('timeout', () => {
    try { req.destroy(new Error('yield token timeout')); } catch (error) { /* ignore */ }
    finish(localYieldFallbackGrant(roomId, roundId), 'local');
  });
  req.on('error', () => finish(localYieldFallbackGrant(roomId, roundId), 'local'));
  try { req.write(body); req.end(); } catch (error) {
    finish(localYieldFallbackGrant(roomId, roundId), 'local');
  }
}

// 留在原房继续带入：人还在座位上（留座状态），桌面分已回身，
// 发一次官方客户端「确认带入」用的坐下_事件（带 money、不带 site）。
function tryBuyin(reason) {
  if (state.stopping || state.paused || !state.needBuyin) return;
  if (!state.seated || state.stage !== 'room' || !state.roomId) {
    // 补分卡住的常见原因就是这里：人已不在座位/不在房间，于是永远不发起带入，
    // 只能等房间倒计时结束后换桌（表现为“一直留座不补分”）。
    const key = 'buyin-skip-' + !state.seated + '-' + state.stage;
    if (state.lastBuyinSkipKey !== key) {
      state.lastBuyinSkipKey = key;
      terminalLog('warn', '补分未发起：seated=' + state.seated + ' stage=' + state.stage
        + ' roomId=' + state.roomId + ' seatLeft=' + state.seatLeft + '（' + reason + '）');
    }
    // 关键修复：结算时人已经被服务端下桌（seated=false），以前这里直接 return，
    // 于是一直不补分、只能等房间倒计时结束换人。现在主动重新占座 →
    // 占座成功后 sendSit 会带钱坐下（补分）。
    if (state.stage === 'room' && state.roomId && !state.seated) {
      // 服务端已经说过「已有留座位置」：座位是我们的，直接申请补分，
      // 不要再反复撞预坐（会一直 769 循环）。
      if (state.seatConfirmed) {
        if (Date.now() >= (Number(state.pumpSeatAt) || 0)) {
          state.pumpSeatAt = Date.now() + 5000;
          // 桌面还有钱：说明只是「不在座位上」，发回座把座位占回来；
          // 桌面没钱：直接申请补分。（否则会一直循环，只能等房间倒计时换人）
          // 桌面分够下一次带入才只回座；只剩零头（不够带入）就直接补分。
          const minSeat = currentMinBuyin();
          const enoughForSeat = Number(state.money) > 0
            && (minSeat <= 0 || Number(state.money) >= minSeat);
          if (enoughForSeat) {
            // 不能只发 site：实测服务端回 770「请先选择带入分数」，随后预坐全被判失败导致离房。
            // 统一走带 money 的「坐下_事件 type=申请」重新落座（桌面分的本地值不直接作为带入）。
            const acc = player();
            if (acc && !pendingBusy()) {
              terminalLog('info', '留座但不在座（桌面 ' + state.money + '），按服务端要求带 money 重新申请坐下');
              sendApplyBuyin(acc, 'resit-force', true);
            }
          } else {
            terminalLog('info', '补分受阻（留座中），直接申请补分：桌面 ' + state.money
              + '，金币 ' + availableFunds(player()).value + '，最低带入 ' + currentMinBuyin());
            sendApplyBuyin(player(), 'reserved');
          }
        }
      } else if (Date.now() >= (Number(state.pumpSeatAt) || 0)) {
        state.pumpSeatAt = Date.now() + 4000;
        terminalLog('info', '补分受阻（不在座位），重新占座');
        tryTakeSeat();
      }
    }
    return;
  }
  const now = Date.now();
  if (now < state.buyinAt) return;
  const account = player();
  if (!account) return;
  const min = currentMinBuyin();
  // 俱乐部模式下带入扣的是俱乐部金币，不看账号自己的金币。
  const funds = availableFunds(account);
  const gold = funds.value;
  if (min > 0 && gold < min) {
    markFundShortage(gold, min);
    state.buyinAt = now + 30000;
    return;
  }
  let money = min > 0 ? min * cfg.buyinMultiple : 100 * cfg.buyinMultiple;
  if (gold > 0) money = Math.min(money, gold);
  if (money <= 0) {
    markFundShortage(gold, min);
    return;
  }
  state.buyinAt = now + 8000;
  account.reqRoomCommand(JSON.stringify({
    header: '坐下_事件',
    money,
    ready: 1,
    type: '申请',
    club_id: state.roomClubId || cfg.clubId,
  }), '坐下_事件1');
  terminalLog('info', '原房继续带入 ' + money + '（' + reason + '，type=申请）');
}

// 一轮结算后的去留判断：
//   已超目标（该输）→ 留在原房继续带入来输，最多 stayBuyinTimes 次；
//   否则（还没到目标 / 连续带入次数用完）→ 离房换桌。
// 房间里是否只剩自己（PlayerList 里有效玩家只有我）
function onlyMeInRoom() {
  const list = Array.isArray(state.players) ? state.players : [];
  const valid = list.filter((item) => item && item.id && String(item.id) !== 'init');
  if (valid.length !== 1) return false;
  return String(valid[0].id) === String(state.guuid || '');
}

function afterSettle(reason) {
  if (state.stopping || !state.roomId) return;
  // 刚进房时服务端会推一堆历史提示（含「已结算」字样），不能当成本轮结束去补带入，
  // 否则一进房就抢着发 坐下_事件，跟预坐流程打架（表现为 769 反复）。
  if (state.enterAt && Date.now() - state.enterAt < 10000) {
    log('debug', '进房初期忽略结算信号（' + reason + '）');
    return;
  }
  if (state.pendingRoomChange && !state.draining) {
    applyPendingRoomChange('round-settled');
    return;
  }
  if (state.draining) { shutdown('drain'); return; }
  const now = Date.now();
  if (now - state.settleHandledAt < 5000) return;
  state.settleHandledAt = now;

  // 每桌给真人留空位：真人多了导致机器人超过目标时，只让“本轮输钱”的机器人申请让座令牌；
  // 同一房间同一轮只有一台能拿到（服务端令牌；不可用时本地按 hash 选唯一一台），
  // 其余机器人本轮继续续入，下一轮再判断，避免一桌机器人同时离场。
  const occ = roomReserveOccupancy();
  const roundLost = Number(state.lastRoundDelta || 0) < 0;
  if (occ.surplus > 0 && roundLost) {
    const claimKey = String(state.roomId) + ':' + String(state.roomRound);
    if (state.roomYieldClaimKey !== claimKey) {
      state.roomYieldClaimKey = claimKey;
      const claimRoom = Number(state.roomId) || 0;
      const claimRound = Number(state.roomRound) || 0;
      terminalLog('info', '真人优先让座：真人 ' + occ.humans + ' / 机器人 ' + occ.robots + ' / 目标 '
        + occ.target + '（预留空位 ' + occ.reserve + '），本轮输钱，申请让座令牌');
      claimRoomYieldToken(claimRoom, claimRound, (granted, source) => {
        if (state.stopping || state.paused || state.stage !== 'room') return;
        if (Number(state.roomId) !== claimRoom || Number(state.roomRound) !== claimRound) return;
        if (granted) {
          state.needBuyin = false;
          terminalLog('info', '让座令牌批准（' + source + '）：不续入、离桌让出座位给真人');
          leaveAfterSettle('human-reserve-yield', cfg.yieldCooldownMs);
          return;
        }
        terminalLog('info', '让座令牌未批（' + source + '）：本轮已有机器人让座，继续留在原房');
        afterSettleContinue(reason);
      });
      return;
    }
  }
  afterSettleContinue(reason);
}

// 检查完真人预留/让座令牌后的原续入/换桌逻辑。
function afterSettleContinue(reason) {
  const intent = strategy.profitIntent({
    target: cfg.profitTarget,
    net: currentNet(),
    minBuyin: currentMinBuyin(),
    mode: cfg.profitMode,
    periodStart: cfg.periodStart,
    periodEnd: cfg.periodEnd,
    today: todayText(),
    opts: strategyOptions(),
  });
  const overTarget = intent.intent === 'lose';
  // 俱乐部模式的房间不会结束：默认留在原房重新带入继续打，
  // 否则几台机器人一结算就集体走人，房间直接空掉（服务端会「人数不足，房间关闭」）。
  // 只有这两种情况才换桌：分不够下一次带入、或者同房续入次数用满（避免长期占同一桌）。
  // 本局赢 + 房里只剩自己：不续入也不换桌，留座等房间超时解散（真人赢家也这么干）。
  const stayTuning = strategy.mergeTuning(cfg.strategy);
  if (stayTuning.stayWhenLastWinner && Number(state.lastRoundDelta || 0) > 0 && onlyMeInRoom()) {
    const stayMin = currentMinBuyin();
    if (stayMin > 0 && availableFunds(player()).value < stayMin) {
      terminalLog('warn', '本局赢但房里只剩我且筹码不足最低带入 ' + stayMin + '：不占桌，离房等补分');
      leaveAfterSettle(reason);
      return;
    }
    terminalLog('info', '本局赢 +' + state.lastRoundDelta + ' 且房里只剩我：留座等房间解散（不续入不换桌）');
    state.needBuyin = false;
    return;
  }
  const funds = availableFunds(player()).value;
  const min = currentMinBuyin();
  if (min > 0 && funds < min) {
    terminalLog('warn', '本轮结束：俱乐部金币 ' + funds + ' 不够下一次带入（最低 ' + min + '），换桌等分');
    leaveAfterSettle(reason);
    return;
  }
  if (state.stayBuyinCount < cfg.stayBuyinTimes) {
    state.stayBuyinCount += 1;
    state.needBuyin = true;
    state.buyinAt = 0;
    terminalLog('info', (overTarget ? '已超目标（净分 ' + currentNet() + ' / 目标 ' + cfg.profitTarget + '）' : '本轮结束')
      + '，原房继续带入（' + state.stayBuyinCount + '/' + cfg.stayBuyinTimes + '）');
    emit('Waiting', { reason: '原房继续带入', roomId: state.roomId });
    tryBuyin('continue');
    return;
  }
  terminalLog('info', '原房续入次数已用完（' + state.stayBuyinCount + '/' + cfg.stayBuyinTimes + '），申请换桌令牌（每房每轮最多离桌一台）');
  requestRotationLeave(reason);
}

// 原房续入次数用完后的自然轮换离桌：必须和“给真人让座”共用同一房间同一轮的离桌令牌，
// 否则同批入房/同时打满次数的机器人会在同一秒集体离桌，把整桌打空。
// 没拿到令牌的机器人继续续入再打一轮，下一轮再申请。
function requestRotationLeave(reason) {
  if (state.stopping || !state.roomId) return;
  const roomId = Number(state.roomId) || 0;
  const roundId = Number(state.roomRound) || 0;
  const claimKey = String(roomId) + ':' + String(roundId);
  if (state.roomRotationClaimKey === claimKey) {
    // 同一轮已申请过（正常不会重复走到）：本轮先续入，避免死循环请求。
    state.needBuyin = true;
    state.buyinAt = 0;
    tryBuyin('rotation-repeat');
    return;
  }
  state.roomRotationClaimKey = claimKey;
  claimRoomYieldToken(roomId, roundId, (granted, source) => {
    if (state.stopping || state.paused || state.stage !== 'room') return;
    if (Number(state.roomId) !== roomId || Number(state.roomRound) !== roundId) return;
    if (granted) {
      terminalLog('info', '换桌令牌批准（' + source + '）：离房换桌（房间 ' + roomId + '，第 ' + roundId + ' 局）');
      leaveAfterSettle(reason);
      return;
    }
    terminalLog('info', '换桌令牌未批（' + source + '）：本轮已有机器人离桌/让座，继续续入再打一轮');
    state.needBuyin = true;
    state.buyinAt = 0;
    emit('Waiting', { reason: '同桌已有机器人离桌，本轮继续', roomId: state.roomId });
    tryBuyin('rotation-wait');
  });
}

// 服务端提示（PromptInfo / PromptInfo2，JSON {word, context}）。
// 游戏内「已结算」是权威的整轮结束信号（onPromptInfo2 收到它才会去补分）；
// 这里不补分——主人规则是结算完就走人换桌。
function onPrompt(source, raw) {
  const text = String(raw || '');
  if (!text) return;
  let json = null;
  try {
    json = JSON.parse(text.replace(/,\s*([}\]])/g, '$1'));
  } catch (error) {
    json = null;
  }
  if (!json) {
    terminalLog('warn', source + ' 解析失败：' + text.slice(0, 120));
    return;
  }
  // 记下最近一条提示：770 在不同场景复用，判定要看同一条提示的文案。
  state.lastPromptText = String(json.word || '');
  state.lastPromptAt = Date.now();
  const word = String(json.word == null ? '' : json.word).trim();
  const context = String(json.context == null ? '' : json.context).trim();
  if (!word) return;
  // 服务端提示一律进后台日志，运营能看到到底提示了什么。
  terminalLog('info', '服务器提示：' + word + (context ? '（' + context + '）' : ''));

  // 人数不足只是关闭倒计时，不是立刻解散：先留座等补人/等人，不能全员跟着走。
  // 真正关闭/解散才离房；否则 5 人走 2 人，机器人会集体退出把桌子打空。
  if (word.includes('人数不足') && !word.includes('已关闭') && !word.includes('已解散')) {
    state.roomClosing = true;
    state.roomClosingAt = Date.now();
    terminalLog('warn', '人数不足提示，先留座等补人（不离房）：' + word);
    return;
  }
  // 房间确实关闭/解散了：别在里面干等，直接换房。
  if (word.includes('房间关闭') || word.includes('房间已解散') || word.includes('房间已关闭')) {
    if (state.stage === 'room') {
      terminalLog('info', '房间要解散了（' + word + '），离房换桌');
      state.badSeats.clear();
      state.stayBuyinCount = 0;
      leaveRoom('room-closing');
      emit('Waiting', { reason: '原房间已关闭，换其他房间', retryInSeconds: Math.round(cfg.roomRetryMs / 1000) });
      later(1500, () => requestRooms(player(), '原房间已关闭'));
    }
    return;
  }
  // 「不补芒（坐下N）」是补芒查询的应答：用它驱动下一步「预坐_事件」。
  // 注意不能和「已结算」混在一起处理 —— 之前混着，进房第一秒就被当成结算去补带入。
  if (word.includes('不补芒')) {
    const matched = /坐下\s*(\d+)/.exec(word) || /坐下\s*(\d+)/.exec(String(context || ''));
    const seat = matched ? Number(matched[1]) : -1;
    if (seat >= 0 && state.presitSeatWant === seat) sendPresitNow(seat);
    return;
  }
  if (word.includes('已结算')) {
    if (context === '回坐') {
      const account = player();
      if (account) account.reqRoomCommand(JSON.stringify({ header: '回座_事件' }), '回座_事件');
      return;
    }
    // 结算后按输赢阀值决定：已超目标就在原房继续带入来输，否则离房换桌。
    afterSettle('prompt-settled');
    return;
  }
  if (word.includes('弹窗,留座')) {
    terminalLog('info', '留座提示，按当前轮次状态处理');
    return;
  }
  if (word.includes('带入金币不足')) {
    terminalLog('warn', '服务端判定带入金币不足，等待后台补充');
    emit('Waiting', { reason: '带入金币不足，等待补充', roomId: state.roomId });
  }
}

function onPlayerList(payload) {
  // 与真实客户端 DrhLogicMgr.OnUpdatePlayerList 一致：先校验 room_id，
  // 迟到的上一间房的座位表直接丢弃，否则座位号会被旧房数据覆盖，消息归属全乱。
  const listRoom = String(payload.room_id === undefined || payload.room_id === null ? '' : payload.room_id);
  if (listRoom && state.roomId > 0 && listRoom !== String(state.roomId)) {
    log('debug', '丢弃非本房座位表：' + listRoom + '（当前房 ' + state.roomId + '）');
    return;
  }
  state.lastTableAt = Date.now();
  if (payload.club_id !== undefined && payload.club_id !== null && String(payload.club_id) !== '') {
    state.roomClubId = String(payload.club_id);
  }
  const players = payload.Players || [];
  const account = player();
  if (!account) return;
  state.rawPlayers = players;
  // 座位表是「每座位一个对象」的权威来源（对应真实客户端 arrayInfo[num]）：
  // 后续每条消息都只更新它自己那个座位对象，别人的状态从各自对象里读。
  const views = {};
  const prevViews = state.seatViews || {};
  for (const item of players) {
    const num = Number(item && item.num) || 0;
    if (num < 0) continue;
    // PlayerList 会周期性重发：重建时要把已经攒到的牌/下注带上，
    // 否则刚收到的第 3、4 张会被清空（时序问题，客服 2026-12-09 提醒）。
    const prev = prevViews[num] || {};
    views[num] = {
      seatNo: num,
      id: String(item.id || ''),
      status: String(item.status || ''),
      money: Number(item.money_score ?? item.init_money ?? 0) || 0,
      banker: String(item.banker || '') === 'True',
      cards: Array.isArray(prev.cards) ? prev.cards.slice() : null,
      bought: Number(prev.bought) || 0,
      bet: Number(prev.bet) || 0,
      raises: Number(prev.raises) || 0,
    };
  }
  state.seatViews = views;
  state.guuid = String(account.guuid || '');
  state.gold = Number(account.gold || 0);
  state.players = players
    .filter((item) => item && String(item.id || '') !== 'init')
    .map((item) => ({
      num: Number(item.num) || 0,
      id: String(item.id || ''),
      name: String(item.name || ''),
      status: String(item.status || ''),
      gold: Number(item.gold) || 0,
    }));

  const self = players.find((item) => String(item.id) === state.guuid);
  if (self) {
    const seat = Number(self.num);
    if (seat !== state.seatNo) {
      terminalLog('info', '座位表确认：我在 ' + seat + ' 号位（status ' + String(self.status || '-') + '，桌面分 '
        + String(self.money_score ?? self.init_money ?? '-') + '）');
    }
    const firstTime = !state.seated;
    state.seatNo = seat;
    state.presitSeat = seat;
    // status 才是「有没有真的坐下」：ready/running 才是坐在位上；
    // leave（已离座）/init（空位）都不算，否则会被当成「回座」直接发带入，被服务端 769 拒掉。
    const seatStatus = String(self.status || '').toLowerCase();
    // leave（留座未坐）也是「座位是我的」，只是要找服务端申请上座/补分，不能再去抢座。
    state.seated = ['ready', 'running', 'sit', 'sited', 'play', 'playing', 'leave'].includes(seatStatus);
    state.seatLeft = seatStatus === 'leave';
    // 留座倒计时：非 0 说明人还占着座位、但这一轮已经结算完，正在等重新带入。
    if (self.site_countdown !== undefined) state.siteCountdown = String(self.site_countdown);
    // 桌上还剩多少带入分：新版本字段 init_money，老字段 begin_score，再退到 table_times。
    const beginRaw = self.init_money !== undefined ? self.init_money
      : (self.begin_score !== undefined ? self.begin_score : self.table_times);
    if (beginRaw !== undefined && beginRaw !== null && beginRaw !== '') {
      state.selfBeginScore = Number(beginRaw) || 0;
    }
    if (firstTime) {
      emit('RoomJoined', { roomId: state.roomId, seatNo: seat, clubId: cfg.clubId }, { roomId: state.roomId });
      emit('PlayerSeated', { roomId: state.roomId, seatNo: seat }, { roomId: state.roomId });
      emit('GameReady', { roomId: state.roomId, seatNo: seat }, { roomId: state.roomId });
    }
    // 留座且桌面还有带入分（切换 Worker / 重连回原房）：直接回座继续打，不要重新带钱。
    const stayMoney = Number(self.money_score ?? self.init_money ?? self.total_score ?? 0) || 0;
    if (state.seated && stayMoney > 0 && !state.resumedSeat) {
      state.resumedSeat = true;
      // 座位本来就留着（自己已在座位表里），不需要再发「回座_事件」：
      // 发它反而会让服务端重走入座流程、把我们挪出房间（表现为进房 1 秒后又被踢、重新找房）。
      state.presitOk = true;
      state.sitSent = true;
      log('info', '留座且桌面还有 ' + stayMoney + ' 分，直接回座继续打（不重新带入）');
    }
    // 回座（切换 Worker / 重连回原房）：座位还在但桌面没有带入分，直接补带入继续打，
    // 这一步不该再走「预坐」——座位本来就是我们的。
    if (!state.sitSent && !state.presitOk && state.seated && state.money <= 0 && !state.needBuyin) {
      state.presitOk = true;
      // 必须先收到预坐 512（presitOk）再带入：预坐还没被服务端确认就发 坐下_事件，必回 769。
      if (!state.presitOk) {
        // 等预坐回包，但别无限等：2.5 秒还没确认就重新预坐。
        if (!state.presitWaitAt) state.presitWaitAt = Date.now();
        if (Date.now() - state.presitWaitAt > 2500) {
          state.presitWaitAt = 0;
          log('warn', '预坐 2.5 秒未确认，重新锁座');
          state.presitSeat = -1;
          resetSeat('presit-timeout');
          tryTakeSeat();
          return;
        }
        later(800, tryTakeSeat);
        return;
      }
      state.presitWaitAt = 0;
      log('info', '回到原座位（' + state.seatNo + ' 号），补带入（直接）');
      later(600, () => { if (!state.sitSent) sendSit(account); });
      return;
    }
    if (!state.sitSent && state.presitOk) sendSit(account);
    // 原房继续带入：靠座位表刷新继续推动（tryBuyin 内部有 8 秒节流）。
    if (state.needBuyin) tryBuyin('player-list');
  } else if (state.stage === 'room' && !state.stopping && !state.paused) {
    // 自己不在座位上：时间到结算被下桌，或进房后还没坐上。
    // 人数不足倒计时期间先不重新抢座，避免反复换位/待入座。
    if (state.roomClosing) {
      log('info', '房间人数不足倒计时中，先不重新抢座');
    } else {
      // 俱乐部房间不结束，正确动作是留在本房重新带入，而不是离房重找。
      if (state.seated) resetSeat('seat-lost');
      // 座位表连续刷新时不要每一条都抢；给服务端/座位表一个稳定窗口。
      later(1200 + Math.floor(Math.random() * 1200), tryTakeSeat);
    }
  }

  state.roomGameStatus = String(payload.GameStatus || '');
  if (state.roomClosing && state.roomGameStatus === 'running') {
    state.roomClosing = false;
    terminalLog('info', '房间人数恢复/已开局，解除人数不足等待');
  }
  const roundCount = Number(payload.round_count || 0);
  if (state.roomGameStatus === 'running' && state.seated) trackRound(roundCount);
  requestSpectators(false);
  emitTableState(state.players.length > 0 ? seatsCurrent() : state.tableSeats, currentPhase(), 'player-list');
}

function onRoundScore(payload) {
  const rounds = payload.RoundScore || [];
  const round = rounds[0];
  if (!round) return;
  const self = (round.players || []).find((item) => String(item.user_guuid) === state.guuid);
  if (!self) return;
  settleRound(Number(self.score || 0));
}

// 手牌按「新到的牌合并」更新：服务端可能分多次只补 3/4 张里的新增牌，
// 也可能一次给全套。按 type:num 去重、保留顺序，避免把 3 张覆盖回 2 张。
function applyOwnHand(rawCards, rawCount) {
  const incoming = cardList(rawCards);
  if (incoming.length === 0) return 0;
  const key = (card) => String(card[0]) + ':' + String(card[1]);
  const seen = new Set();
  const merged = [];
  for (const card of (Array.isArray(state.hand) ? state.hand : [])) {
    if (!Array.isArray(card) || Number(card[1]) <= 0) continue;
    seen.add(key(card));
    merged.push(card);
  }
  for (const card of incoming) {
    if (!Array.isArray(card) || Number(card[1]) <= 0) continue;
    if (seen.has(key(card))) continue;
    seen.add(key(card));
    merged.push(card);
  }
  if (merged.length < state.hand.length) {
    // 服务端给的是完整手牌且比本地少：以服务端为准（重连/补发场景）。
    state.hand = incoming.filter((card) => Number(card[1]) > 0);
  } else {
    // 一手最多 4 张：跨局/重连时旧牌残留会被合并成 5~7 张，
    // 之后所有牌力计算（含拆牌）都会失真。这里硬裁到 4 张。
    state.hand = merged.slice(0, 4);
  }
  const count = Number(rawCount);
  if (Number.isFinite(count) && count > 0) {
    state.handCount = Math.max(state.handCount, Math.min(count, state.hand.length));
  } else if (state.handCount === 0) {
    state.handCount = Math.min(2, state.hand.length);
  }
  // 自己买到新牌后，可见牌的张数口径也变了：立刻重建一次，
  // 否则要等下一个座位消息才刷新，扯牌时就可能拿着“旧的空表”去拆。
  refreshPublicTable();
  // 服务端不会推送别人的第 3、4 张（一张_活牌 里 pai 为空），
  // 只有 查询_房间_游戏_信息.take_pai 带全桌四张，所以买到 3/4 张时主动拉一次。
  if (state.handCount >= 3) {
    const now = Date.now();
    if (now - (Number(state.lastVisibleQueryAt) || 0) > 1500) {
      state.lastVisibleQueryAt = now;
      const account = player();
      if (account && !state.roomInfoDenied) requestRoomGameInfo(account);
    }
  }
  return state.hand.length;
}

// 从各座位的公开消息拼桌面明牌（只取最后两张真实牌），供没有 RoomGameInfo 权限的账号使用。
// 一张_活牌_消息 里的 pai 是单张牌 [花色,点数]（不是数组套数组）。
function singleCardOf(raw) {
  if (!Array.isArray(raw)) return null;
  if (raw.length === 2 && Number.isFinite(Number(raw[0])) && Number.isFinite(Number(raw[1]))) {
    return [Number(raw[0]), Number(raw[1])];
  }
  if (Array.isArray(raw[0]) && raw[0].length >= 2) {
    return [Number(raw[0][0]), Number(raw[0][1])];
  }
  return null;
}

function refreshPublicTable() {
  const out = [];
  // 可见张数按「每个座位自己买到第几张」算，不再用我方进度做上限：
  // 我们没买牌，也照样看得见别人买出来的第 3、4 张（客服 2026-12-10 指出这一点）。
  const views = state.seatViews || {};
  for (const key of Object.keys(views)) {
    const view = views[key];
    if (!view || Number(view.seatNo) === Number(state.seatNo)) continue;
    // 别人前两张是暗牌：即使服务端把完整手牌发过来也不能拿来判断。
    // 注意：这里必须保留数组位置（不能用 filter 把占位 0 去掉），
    // 否则只收到第 3 张时会被压缩到下标 0，slice(2) 就取不到牌了。
    const raw = Array.isArray(view.cards) ? view.cards.slice(0, 4) : [];
    const seatBought = Number(view.bought) > 0 ? Math.min(4, Number(view.bought)) : 0;
    const bought = Math.max(0, Math.min(2, seatBought - 2));
    const cards = bought > 0
      ? raw.slice(2, 2 + bought).filter((card) => Array.isArray(card) && Number(card[1]) > 0)
      : [];
    if (cards.length > 0) {
      out.push({
        seat: Number(view.seatNo), guuid: view.id, cards,
        bet: Number(view.bet) || 0, money: Number(view.money) || 0,
      });
    }
  }
  // 再用房间信息快照补（服务端 take_pai 带全桌手牌）：同样只取第 3、4 张，
  // 张数按该座位自己的手牌长度判断，不受我方进度限制。
  const seenSeats = {};
  for (const item of out) seenSeats[item.seat] = true;
  // 快照兜底：只在“我方已经到 3 张以上”时启用（那时别人也该买了），
  // 两牌阶段不看快照，避免把还没买出来的牌算进来（等于透视）。
  for (const seat of (Number(state.handCount) >= 3 ? (state.tableSeats || []) : [])) {
    if (!seat || seat.isSelf) continue;
    const seatNo = Number(seat.seat) || 0;
    if (!seatNo || seenSeats[seatNo]) continue;
    const rawSeat = Array.isArray(seat.hand) ? seat.hand.slice(0, 4) : [];
    const bought = Math.max(0, Math.min(2, rawSeat.length - 2));
    const cards = bought > 0
      ? rawSeat.slice(2, 2 + bought).filter((card) => Array.isArray(card) && Number(card[1]) > 0)
      : [];
    if (cards.length > 0) {
      out.push({ seat: seatNo, guuid: seat.guuid, cards, bet: Number(seat.xiaZhu) || 0, money: 0 });
    }
  }
  state.table = out;
}


// 从游戏消息里取真实决策剩余时间（毫秒）：优先 remaining_ms，其次 countdown 秒数。
// 这是服务端实际下发的窗口，不能用固定策略值 decideTimeoutMs 代替。
function extractDecisionRemainingMs(payload) {
  if (!payload || typeof payload !== 'object') return 0;
  for (const key of ['remaining_ms', 'remainingMs', 'remain_ms']) {
    const value = Number(payload[key]);
    if (Number.isFinite(value) && value > 0) return Math.round(value);
  }
  if (payload.countdown !== undefined && payload.countdown !== null) {
    const seconds = parseFloat(String(payload.countdown));
    if (Number.isFinite(seconds) && seconds > 0) return Math.round(seconds * 1000);
  }
  return 0;
}

function rememberDecisionRemaining(payload) {
  const ms = extractDecisionRemainingMs(payload);
  if (ms > 0) {
    state.decisionRemainingMs = ms;
    state.decisionRemainingAt = monoMs();
  }
  return ms;
}

function onServerPlay(payload) {
  // 不能因为本地 seated=false 就把消息全丢掉：预坐留座、带入确认期间 seated 可能还是 false，
  // 但服务端已经在给我们发「轮到你」。是否需要动作由下面的 mine 判断决定。
  const msg = String(payload.msg || '');
  const text = String(payload.state || '');
  // 牌局流程日志：状态名一变就记一条（谁在行动、action 与否），排查时不至于两眼一抹黑。
  // 与真实客户端一致：桌上每个座位是独立对象，各自只更新自己的数据。
  // 这里把所有座位的「只读视图」记在 state.seatViews 里（别人的牌/动作以后从各自视图查），
  // 但只有 mine 的那条才会驱动本机的决策与出牌。
  const seatNo = Number(payload.player_number) || 0;
  if (seatNo >= 0 && String(payload.player_name || '') !== '') {
    const view = state.seatViews[seatNo] || (state.seatViews[seatNo] = { seatNo });
    if (payload.player_name !== undefined) view.id = String(payload.player_name);
    if (payload.role !== undefined) view.role = String(payload.role);
    if (payload.state !== undefined) view.state = String(payload.state);
    // 记“本轮谁已经动作过”（含别人），用于判断自己是不是最后一个说话的
    if (String(payload.state || '').indexOf('已经') >= 0) {
      state.roundActSeats = state.roundActSeats || {};
      state.roundActSeats[seatNo] = 1;
    }
    if (payload.money_score !== undefined) view.money = Number(payload.money_score) || 0;
    if (payload.is_action !== undefined) view.acting = String(payload.is_action) === 'True';
    // 记录每个座位本轮的累计下注，用来判断“现在发招的人后手还有多少”；
    // 同时统计他本轮加注了几次（连续加注通常代表真有大牌）。
    const betNow = payload.xiazhu_score !== undefined ? Number(payload.xiazhu_score) || 0
      : (payload.bei_shu !== undefined ? Number(payload.bei_shu) || 0 : null);
    if (betNow !== null) {
      const betPrev = Number(view.bet) || 0;
      if (betNow > betPrev) view.raises = (Number(view.raises) || 0) + 1;
      view.bet = betNow;
    }
    const viewCards = cardList(payload.now_pai).filter((card) => Number(card[1]) > 0);
    if (viewCards.length >= 2) {
      // 4 张 = 第四张已经买到，直接整手覆盖；只有 2 张时是开局暗牌，只补前两个位置，
      // 不能把「一张_活牌」攒到的第 3、4 张冲掉（时序问题，客服 2026-12-09 提醒）。
      if (viewCards.length >= 4) {
        view.cards = viewCards.slice(0, 4);
      } else {
        const merged2 = Array.isArray(view.cards) ? view.cards.slice() : [];
        for (let i = 0; i < viewCards.length && i < 4; i += 1) {
          if (Number(viewCards[i][1]) > 0) merged2[i] = viewCards[i];
        }
        view.cards = merged2.slice(0, 4);
      }
      if (seatNo !== state.seatNo) refreshPublicTable();
    }
    view.at = Date.now();
    if (seatNo >= 0) logRealDecision(payload, seatNo);
    if (seatNo >= 0 && String(payload.state || '').indexOf('弃牌') >= 0) {
      state.foldedSeats[seatNo] = 1;
    }
  }
  if (state.guuid === '' && state.seatNo < 0 && seatNo >= 0) {
    // 座位号还没定下来时无法判断消息归属，记一条，避免「消息乱处理」却查不出原因。
    state.guuidMissingAt = state.guuidMissingAt || Date.now();
    if (Date.now() - state.guuidMissingAt > 5000) {
      state.guuidMissingAt = Date.now();
      log('warn', '本地还没有 guuid/座位号，暂时无法判断消息是否属于自己');
    }
  }
  // 归属判定顺序（与真实客户端一致）：先看 PlayerList 定下来的座位号，座位号未知时才用 guuid 兜底。
  // 座位号只在 `onPlayerList` 里写（找到自己那条），预坐/换座都不再改它，
  // 否则座位号一错就会把别人的消息当成自己的（进而看到别人的暗牌、替别人出牌）。
  const owner = String(payload.player_name || '');
  const mine = state.seatNo >= 0
    ? seatNo === state.seatNo
    : (state.guuid !== '' && owner === state.guuid);
  // 只在「这条消息说的是我」时记流程日志：全桌广播每个人都记会把日志刷爆。
  if (mine) {
    const flowKey = String(payload.state || '') + '|' + String(payload.role || '') + '|' + String(payload.is_action || '');
    if (flowKey !== state.lastLoggedState) {
      state.lastLoggedState = flowKey;
      terminalLog('info', '牌局状态：' + String(payload.state || '-') + '（role ' + String(payload.role || '-')
        + (String(payload.is_action || '') === 'True' ? '，该我行动' : '') + '）');
    }
  }

  // 别人的消息不能驱动我出牌，但他们的「持有_手牌_消息」里带着牌面，
  // 必须先把第 3、4 张记进座位视图，否则拆牌时永远看不到对面买了什么
  // （客服 2026-12-09：每个客户端都能收到全桌手牌）。
  if (!mine) {
    const otherSeat = Number(payload.player_number) || 0;
    // 别人买到新牌：活牌消息里带着那张牌，追加进他的座位视图
    if (msg === '一张_活牌_消息' && otherSeat > 0 && otherSeat !== Number(state.seatNo)) {
      const one = singleCardOf(payload.pai);
      const idx = Number(payload.index);
      if (one && Number(one[1]) > 0 && Number.isFinite(idx) && idx >= 0 && idx < 4) {
        const alive = state.seatViews[otherSeat] || (state.seatViews[otherSeat] = { seatNo: otherSeat });
        const cur = Array.isArray(alive.cards) ? alive.cards.slice() : [];
        while (cur.length < idx) cur.push([0, 0]);
        cur[idx] = one;
        alive.cards = cur.slice(0, 4);
        alive.bought = Math.max(Number(alive.bought) || 0, idx + 1);
        alive.at = Date.now();
        refreshPublicTable();
      }
    }
    const cards = cardList(payload.now_pai).filter((card) => Number(card[1]) > 0);
    if (otherSeat > 0 && cards.length >= 2 && otherSeat !== Number(state.seatNo)) {
      const view = state.seatViews[otherSeat] || (state.seatViews[otherSeat] = { seatNo: otherSeat });
      // 时序：一局里 TA 会先收到 2 张的「持有_手牌」，后面才是「一张_活牌」(index 2/3)。
      // 所以这里必须**合并**而不是覆盖：前两张填空位，已经攒到的第 3、4 张要保留。
      const cur = Array.isArray(view.cards) ? view.cards.slice() : [];
      for (let i = 0; i < cards.length && i < 4; i += 1) {
        if (Number(cards[i][1]) > 0) cur[i] = cards[i];
      }
      view.cards = cur.slice(0, 4);
      view.id = String(payload.player_name || view.id || '');
      view.at = Date.now();
      refreshPublicTable();
    }
    return;
  }

  // 诊断：看自己手牌/台面字段什么时候带第三、第四张。
  if (mine && (msg === '持有_手牌_消息' || msg === '当前_玩家_消息' || msg === '发牌_结束_消息')) {
    const brief = JSON.stringify({
      now_pai: payload.now_pai,
      now_pai_count: payload.now_pai_count,
      pai_number: payload.pai_number,
      take: payload.take,
      fapai_info: payload.fapai_info,
      turn_pai: payload.turn_pai,
    });
    const key = msg + '|' + brief;
    if (state.lastHandDiag !== key) {
      state.lastHandDiag = key;
      terminalLog('info', '手牌诊断 ' + msg + '：' + brief.slice(0, 300));
    }
  }
  // 诊断：把没见过的游戏消息类型记一次（含字段名），用来定位第三/第四张牌到底走哪条消息。
  if (!state.seenGameMsgs) state.seenGameMsgs = {};
  if (!state.seenGameMsgs[msg]) {
    state.seenGameMsgs[msg] = true;
    terminalLog('info', '游戏消息类型：' + msg + ' 字段=' + Object.keys(payload).join(','));
  }
  // 自己的「决策_倒计时_消息」= 轮到我操作（真实客户端收到它就会亮起操作区并开始倒计时）。
  // is_action 那条万一丢了/晚了，靠这条也能把动作排上。
  if (msg === '决策_倒计时_消息') {
    state.lastDecisionAt = Date.now(); state.stateReceivedMono = monoMs();
    rememberDecisionRemaining(payload);
    state.pendingActionAt = Date.now();
    terminalLog('info', '收到我的决策倒计时（' + String(payload.countdown || '') + 's）：' + String(payload.state || '')
      + '，实际剩余窗口 ' + String(state.decisionRemainingMs || 0) + 'ms');
    // 不覆盖 turnKey（is_action 那条已经设好），只负责把这一手的动作排上。
    if (state.actedTurnKey !== state.turnKey) scheduleAction(String(payload.role || state.role || ''));
    return;
  }

  // 与游戏内 DrhPlayerLogic 一致：每次「决策_信息_消息」给本人策略编号 +1，
  // 牌桌动作必须带这个编号，否则服务端会当成过期操作。
  if (msg === '决策_信息_消息') state.captureId += 1;
  if (msg === '持有_手牌_消息' || msg === '发牌_结束_消息') {
    trackRound(payload.room_round);
  }
  // 服务端「已发到第几张」：fapai_info="False,3" 的第二段，或 pai_number 的最大下标+1。
  if (msg === '当前_玩家_消息' && payload.fapai_info !== undefined) {
    const parts = String(payload.fapai_info).split(',');
    const dealt = Number(parts[1]);
    if (Number.isFinite(dealt) && dealt > 0) state.dealtCount = Math.max(Number(state.dealtCount) || 0, dealt);
  }
  if (msg === '发牌_结束_消息' && Array.isArray(payload.pai_number)) {
    const idx = payload.pai_number.map((v) => Number(v)).filter((v) => Number.isFinite(v));
    if (idx.length) state.dealtCount = Math.max(Number(state.dealtCount) || 0, Math.max.apply(null, idx) + 1);
  }
  // 结算结束才补到局号的不补发 GameStarted，否则后台会看到「结算→开始」的倒序。
  if (msg === '结算_结束_消息') {
    trackRound(payload.room_round, true);
  }

  // 策略要用的服务端数据都随「当前_玩家_消息」下发，字段缺失时保留上一次的值。
  if (payload.role !== undefined) state.role = String(payload.role);
  if (payload.gen_score !== undefined) state.genScore = Number(payload.gen_score) || 0;
  if (payload.money_score !== undefined) state.money = Number(payload.money_score) || 0;
  // 底池以 all_bei_shu 为准；原客户端也是 all_bei_shu 覆盖 table_times（后者在单座位上下文是本人累计注）。
  const potValue = payload.all_bei_shu !== undefined ? payload.all_bei_shu : payload.table_times;
  if (potValue !== undefined) {
    state.beicount = Number(potValue) || 0;
    state.potTotal = state.beicount;
  }
  if (payload.bei_shu !== undefined) state.tableBet = Number(payload.bei_shu) || 0;
  if (payload.xiazhu_score !== undefined) state.myBet = Number(payload.xiazhu_score) || 0;
  if (payload.bei_shu_max !== undefined) state.beiShuMax = Number(payload.bei_shu_max) || 0;
  // 芒（界面上「揲芒 x5 47」）：xN 是倍数，后面的数字是金额。
  // 带入区间：服务端会随「当前_玩家_消息」下发允许带入的最小/最大/步长，
  // 超范围的金额会被拒（表现为 769「请先选择带入分数」）。
  if (payload.buy_in_min !== undefined) state.buyInMin = Number(payload.buy_in_min) || 0;
  if (payload.buy_in_max !== undefined) state.buyInMax = Number(payload.buy_in_max) || 0;
  if (payload.buy_in_default !== undefined) state.buyInDefault = Number(payload.buy_in_default) || 0;
  if (payload.buy_in_step !== undefined) state.buyInStep = Number(payload.buy_in_step) || 0;
  if (payload.xiu_mang_count !== undefined) state.xiuMangCount = Number(payload.xiu_mang_count) || 0;
  if (payload.mang_pi_current !== undefined) state.mangTimes = Number(payload.mang_pi_current) || 0;
  // 牌桌中间「圈芒/休芒/揍芒 x几 数字」的新协议字段：
  //   mang_show_state 0圈/1休/2揍；mang_show_pool_amount 是 x几 后面的数字；
  //   mang_show_xiu_count / mang_show_zou_count 是 x几；旧 xiu_mang_count 不再代表新显示。
  if (payload.mang_show_state !== undefined) state.mangState = Number(payload.mang_show_state) || 0;
  if (payload.mang_show_pool_amount !== undefined) state.mangAmount = Number(payload.mang_show_pool_amount) || 0;
  if (payload.mang_show_quan_count !== undefined) state.mangQuanCount = Number(payload.mang_show_quan_count) || 0;
  if (payload.mang_show_xiu_count !== undefined) state.mangXiuCount = Number(payload.mang_show_xiu_count) || 0;
  if (payload.mang_show_zou_count !== undefined) state.mangZouCount = Number(payload.mang_show_zou_count) || 0;
  if (payload.mang_show_xiu_amount !== undefined) state.mangXiuAmount = Number(payload.mang_show_xiu_amount) || 0;
  if (payload.mang_show_zou_amount !== undefined) state.mangZouAmount = Number(payload.mang_show_zou_amount) || 0;
  if (payload.mang_pi_hand_amount !== undefined) state.mangPiHandAmount = Number(payload.mang_pi_hand_amount) || 0;
  if (payload.bei_shu_unit !== undefined) {
    state.betUnits = String(payload.bei_shu_unit).split(',')
      .map((item) => Number(String(item).trim()))
      .filter((item) => Number.isFinite(item) && item > 0);
  }
  if (msg === '持有_手牌_消息' || msg === '发牌_结束_消息') {
    if (msg === '持有_手牌_消息' && payload.first_deal_name) state.bankerGuuid = String(payload.first_deal_name);
    // 发牌结束消息只带「发到第几张」（pai_number），手牌值在 now_pai 里已经全部下发；
    // 按最大下标推进已看张数，否则第二圈仍只按前两张决策，会漏掉第三张才成的对子（地对等）。
    if (msg === '发牌_结束_消息' && Array.isArray(payload.pai_number)) {
      const indexes = payload.pai_number.map((value) => Number(value)).filter((value) => Number.isFinite(value) && value >= 0);
      const visible = indexes.length ? Math.max.apply(null, indexes) + 1 : 0;
      if (visible > state.handCount) {
        // 手牌值可能只在 RoomGameInfo.take_pai 里齐全：按发牌顺序从服务端快照补齐，
        // 不提前多看（只有 pai_number 说发到第几张才启用）。
        if (state.hand.length < visible && state.selfTakePai.length >= visible) {
          state.hand = state.selfTakePai.slice(0, Math.max(visible, state.hand.length));
        }
        if (state.hand.length >= visible) {
          state.handCount = visible;
          refreshPublicTable();
          terminalLog('info', '发牌推进到手牌 ' + visible + ' 张：'
            + state.hand.slice(0, visible).map((card) => card[0] + ':' + card[1]).join(' '));
        } else {
          terminalLog('warn', '发到第 ' + visible + ' 张但手牌值不全（本地 '
            + state.hand.length + ' 张，快照 ' + state.selfTakePai.length + ' 张），向服务端补拉');
          state.pendingHandCount = Math.max(state.pendingHandCount, visible);
          state.handFillRetry = 0;
          tryFillPendingHand();
        }
      }
    }
    // now_pai 可能是数组也可能是字符串；有的服务端只在发牌结束消息里补第 3/4 张。
    const before = state.hand.length;
    const after = applyOwnHand(payload.now_pai, payload.now_pai_count);
    if (after > 0 && after !== before) {
      terminalLog('info', '手牌更新 ' + after + ' 张：' + state.hand.map((card) => card[0] + ':' + card[1]).join(' '));
    }
    if (after > 0) {
      // 新一局的牌都发下来了，说明原房继续带入已经生效。
      state.needBuyin = false;
    }
  }
  // 摸到的活牌直接补进手牌，扯牌时才能按四张一起拆。
  if (msg === '一张_活牌_消息') {
    const one = singleCardOf(payload.pai);
    const idx = Number(payload.index);
    if (one && Number(one[1]) > 0) {
      if (Number.isFinite(idx) && idx >= 0 && idx < 4) {
        while (state.hand.length < idx) state.hand.push([0, 0]);
        state.hand[idx] = one;
        state.handCount = Math.max(state.handCount, idx + 1, state.hand.length);
      } else {
        state.hand.push(one);
        state.handCount = state.hand.length;
      }
      refreshPublicTable();
    }
  }
  if (msg === '持有_手牌_消息') checkPairApplied();
  // 每局只做一次计划：拿到手牌时按当时的净分决定这一局争赢、争输还是常规打。
  if (msg === '持有_手牌_消息' && state.roomRound > 0 && state.plannedRound !== state.roomRound) {
    state.plannedRound = state.roomRound;
    planCurrentRound();
  }
  if (msg === '结算_信息_消息') {
    // 结算可能比手牌消息更早到：先把局号补上，否则这一局的分会被上局的去重挡掉。
    if (payload.room_round !== undefined) trackRound(payload.room_round, true);
    // round_score 是「本局分,芒分,喜分,合计」，只有自己那条带明细（§3.4）。
    settleRound(String(payload.round_score || '').split(',')[0]);
  }
  if (msg === '结算_结束_消息') {
    cancelAction();
    if (String(payload.is_exit || '') === 'True') {
      // 整轮结束：等 PromptInfo「已结算」触发去留判断；3 秒内没等到就自己走一遍。
      log('info', '本轮结算完成（桌面带入分 ' + state.selfBeginScore + '），准备换房');
      const settledRoom = state.roomId;
      later(3000, () => {
        if (state.roomId > 0 && state.roomId === settledRoom) afterSettle('settled-exit');
      });
    }
  }
  if (msg === '持有_手牌_消息' && state.roomRound > 0 && state.roomInfoRound !== state.roomRound) {
    // 每局发牌后拉一次房间信息：take_pai 里带全桌四张手牌（含已弃牌者），用于后台「当前牌局」。
    state.roomInfoRound = state.roomRound;
    const round = state.roomRound;
    // 新一局其他人手牌还没下发，先丢掉上一局的快照，避免后台把旧牌当本局展示。
    state.tableSeats = [];
    emitTableState(seatsCurrent(), 'playing', 'own-hand');
    if (!state.roomInfoDenied) {
      requestRoomGameInfo(player());
      // 服务端没回 RoomGameInfo 时退回只看自己的手牌，避免后台一直停在旧快照。
      later(4000, () => {
        if (state.stopping || !state.roomId || state.roomRound !== round) return;
        if (state.tableInfoRound === round) return;
        emitTableState(seatsFromPlayerList(), 'playing', 'own-hand');
      });
    }
  }

  if (!isDecisionState(text)) {
    // 别人的「排队/已经押牌」等消息也会走到这里。以前无条件 cancelAction()，
    // 结果刚排好的出牌定时器被别人的消息一秒内取消 —— 这是「轮到我却不出牌」的主因。
    // 只在自己不再是决策方时才取消。
    if (mine) {
      log('debug', '自己已不在决策状态（' + text + '），取消待出牌');
      cancelAction();
    }
    return;
  }
  const now = Date.now();
  state.lastDecisionAt = now; state.stateReceivedMono = monoMs();
  rememberDecisionRemaining(payload);
  if (now - state.lastTurnAt >= 2000) {
    state.lastTurnAt = now;
    emit('TurnStarted', {
      roomId: state.roomId,
      seatNo: state.seatNo,
      state: text,
      event: String(payload.event || ''),
    }, { roomId: state.roomId, roundId: state.lastRoundId });
  }
  const isAction = String(payload.is_action || '') === 'True' || payload.is_action === true;
  if (isAction) state.stateText = String(payload.state || state.stateText || '');
  // 扯牌（分牌）阶段：服务端用 is_chepai=True 或状态名带「扯牌/分牌」标记，
  // 这时该发 reqShow 把牌拆成小大/大大，不是看牌、也不是下注。
  const needsSplit = String(payload.is_chepai || '') === 'True'
    || String(payload.state || '').includes('扯牌')
    || String(payload.state || '').includes('分牌');
  if (isAction && needsSplit) {
    state.lastDecisionAt = Date.now(); state.stateReceivedMono = monoMs();
    rememberDecisionRemaining(payload);
    state.pendingActionAt = Date.now();
    nextTurnSeq();
    state.turnKey = [String(state.roomRound), String(state.turnSeq), String(state.captureId), String(payload.state || ''), String(payload.counter ?? payload.count_times ?? ''), String(payload.player_number || ''), String(state.genScore), String(state.beicount), 'split'].join('|');
    if (state.actedTurnKey !== state.turnKey) {
      const account = player();
      // 有 4 张就提交：真实客户端也是把 handCardEx 里 4 张原样发（暗牌位置就是 [0,0]），
      // 不能因为「还没翻牌」就拒发，否则分牌阶段会一直空转。
      if (account && state.hand.length >= 4) {
        if (isRemoteDecisionMode()) {
          scheduleRemoteDecision('扯牌', false);
        } else {
          state.actedTurnKey = state.turnKey;
          const ctx = strategyContext('扯牌');
          submitAction(account, safeDecide(ctx), state.captureId, ctx.role);
        }
      } else {
        // 四张里有两张可能还是 [0,0] 暗牌占位：先补一次看牌把牌翻开，再分。
        terminalLog('warn', '扯牌阶段手牌只有 ' + state.hand.length + ' 张（' + JSON.stringify(state.hand) + '），先补看牌');
        if (account) account.reqGameCommand('{"header":"玩家_搓牌_事件"}', '');
        later(900, () => {
          if (state.stopping || state.paused) return;
          if (state.hand.length < 4) {
            terminalLog('warn', '补看牌后手牌仍不足 4 张（' + JSON.stringify(state.hand) + '），本手不扯');
            return;
          }
          const acc = player();
          if (!acc) return;
          if (isRemoteDecisionMode()) {
            scheduleRemoteDecision('扯牌', false);
            return;
          }
          const ctx2 = strategyContext('扯牌');
          submitAction(acc, safeDecide(ctx2), state.captureId, ctx2.role);
        });
      }
    }
    return;
  }
  // 本局已经有人动过（别人先下注）→ 取消「首个动作」的额外延迟。
  if (String(payload.state || '').includes('已经') && String(payload.state || '').includes('押牌')) {
    state.roundFirstActionDone = true;
  }
  // 只有正式决策态「…_决策_看牌_状态」才发看牌确认；
  // 「搓牌_决策_…」「搓牌_等待_…」只是搓牌动画的中间态，在那里发事件服务端不认，
  // 而且会把 actedTurnKey 提前占掉，导致真正的「决策_看牌」窗口被跳过（之前就卡在这）。
  const isKanPaiDecision = String(payload.state || '').includes('决策_看牌');
  if (isAction && isKanPaiDecision) {
    // 「决策_看牌_状态」= 搓牌窗口。真实客户端点「看牌」发的是
    // reqGameCommand({"header":"玩家_搓牌_事件"})，不是 reqPass —— 照抄这一条。
    state.lastDecisionAt = Date.now(); state.stateReceivedMono = monoMs();
    rememberDecisionRemaining(payload);
    state.pendingActionAt = Date.now();
    nextTurnSeq();
    state.turnKey = [String(state.roomRound), String(state.turnSeq), String(state.captureId), String(payload.state || ''), String(payload.count_times ?? ''), String(payload.player_number || ''), String(payload.role || ''), String(state.genScore), String(state.beicount)].join('|');
    // 「决策_看牌_状态」在 4 张牌阶段其实就是**分牌（选组合）**：真实客户端点「确定扯牌」发的是 reqShow。
    // 手牌还不齐时才需要发搓牌事件翻牌。
    const handSize = Array.isArray(state.hand) ? state.hand.length : 0;
    if (handSize >= 4) {
      if (state.actedTurnKey !== state.turnKey) {
        if (isRemoteDecisionMode()) {
          scheduleRemoteDecision('扯牌', false);
          return;
        }
        state.actedTurnKey = state.turnKey;
        const splitKey = state.turnKey;
        // 真人要看牌、拖组合再点确认：分牌至少等 2 秒（2.0~3.5 秒随机），瞬间分太假。
        const splitDelay = 2000 + Math.floor(Math.random() * 1500);
        terminalLog('info', '看牌阶段手牌已齐（' + JSON.stringify(state.hand) + '），' + splitDelay + 'ms 后分牌');
        later(splitDelay, () => {
          if (state.stopping || state.paused) return;
          if (state.turnKey !== splitKey) return;
          const splitAccount = player();
          if (!splitAccount) return;
          const splitCtx = strategyContext('扯牌');
          submitAction(splitAccount, safeDecide(splitCtx), state.captureId, splitCtx.role);
        });
      }
      return;
    }
    terminalLog('info', '看牌阶段手牌 ' + handSize + ' 张（' + JSON.stringify(state.hand) + '），先搓牌翻牌');
    if (state.actedTurnKey !== state.turnKey) {
      const account = player();
      const kanpaiKey = state.turnKey;
      if (account) account.reqGameCommand('{"header":"玩家_搓牌_事件"}', '');
      terminalLog('info', '已发给服务器：看牌确认（reqGameCommand 玩家_搓牌_事件）');
      if (isRemoteDecisionMode()) {
        // 搓牌事件只是把牌翻开（界面操作，不是出牌决策）；随后按同一窗口请求远程决策。
        later(400, () => {
          if (state.stopping || state.paused) return;
          if (state.turnKey !== kanpaiKey) return;
          if (!player()) return;
          scheduleRemoteDecision('丢休敲大不不', false);
        });
        return;
      }
      state.actedTurnKey = kanpaiKey;
      // 真实客户端搓完牌立刻弹出下注按钮，玩家马上就能点 —— 机器人不等新消息，
      // 直接按策略下一次注（看牌后可用的是 丢/跟/敲/大 这一组）。
      later(400, () => {
        if (state.stopping || state.paused) return;
        if (state.turnKey !== kanpaiKey) return; // 服务端已经推进到下一个窗口
        const current = player();
        if (!current) return;
        const ctx = strategyContext('丢休敲大不不');
        submitAction(current, safeDecide(ctx), state.captureId, ctx.role);
      });
      // 再兜一层：1.5 秒后状态还停在原地，补一次过牌把这一手走掉。
      later(1500, () => {
        if (state.stopping || state.paused) return;
        if (state.turnKey !== kanpaiKey) return;
        const current = player();
        state.pendingActionAt = 0;
        if (current) current.reqPass(String(state.captureId));
        terminalLog('warn', '看牌后服务端没推进，补发过牌把这一手走掉');
      });
    }
    return;
  }
  // 搓牌动画中间态不是下注窗口；在这里排定时器会挡住真正的下注决策，
  // 导致 3 秒兜底把强牌过掉。真正的「东家_决策_第N次」会紧接着到。
  if (isAction && (String(payload.state || '').includes('搓牌_决策')
    || String(payload.state || '').includes('搓牌_等待'))) {
    state.lastDecisionAt = Date.now(); state.stateReceivedMono = monoMs();
    rememberDecisionRemaining(payload);
    return;
  }
  if (isAction) {
    // 轮到我 = 决策窗口从现在开始算；之前只在「决策_信息_消息」里记时间，
    // 第二圈（摸第三张牌后）服务端不一定再发那条消息，会把窗口判成已超时而不再出牌。
    state.lastDecisionAt = Date.now(); state.stateReceivedMono = monoMs();
    rememberDecisionRemaining(payload);
    state.stateText = String(payload.state || state.stateText || '');
    // 兜底用：轮到我之后 3 秒还没出牌就强制过牌（见下面的定时器）。
    state.pendingActionAt = Date.now();
    // 每个决策窗口一个标识：状态名 + 计次 + 我的座位。
    nextTurnSeq();
    state.turnKey = [String(state.roomRound), String(state.turnSeq), String(state.captureId), String(payload.state || ''), String(payload.count_times ?? ''), String(payload.player_number || ''), String(payload.role || ''), String(state.genScore), String(state.beicount)].join('|');
    // 窗口刚打开时把当时的牌快照下来：后面即使被新一局的发牌消息清空，这次决策仍用快照。
    state.turnHand = Array.isArray(state.hand) ? state.hand.slice() : [];
    terminalLog('info', '轮到我（' + (payload.state || '') + '）：手牌 ' + state.hand.length + ' 张，角色 '
      + (payload.role || state.role || '') + '，跟注 ' + state.genScore + '，底池 ' + state.beicount
      + '，加注上限 ' + (payload.bei_shu_max || '-'));
    scheduleAction(String(payload.role || state.role || ''));
  }
}

function cancelAction() {
  if (state.actionTimer) {
    clearTimeout(state.actionTimer);
    state.actionTimer = null;
  }
  state.actionTimerKey = '';
  cancelRemotePending();
}

// ---- 策略与出牌 ----

const ACTION_NAMES = { gen: '跟', da: '大', xiu: '休', qiao: '敲', diu: '丢', show: '扯牌', roll: '滚', pass: '过' };

function strategyOptions() {
  return { roomSetting: state.roomSetting, tuning: strategy.mergeTuning(cfg.strategy) };
}

function currentRoomType() {
  return strategy.roomTypeOf(state.roomSetting, cfg.roomPi.join(','));
}

function buildPlan() {
  // 先同步房间设置（最小带入/底皮），策略的底皮档位判断依赖它。
  const minBuyin = currentMinBuyin();
  const plan = strategy.planRound({
    target: cfg.profitTarget,
    net: currentNet(),
    minBuyin,
    mode: cfg.profitMode,
    periodStart: cfg.periodStart,
    periodEnd: cfg.periodEnd,
    today: todayText(),
    hand: state.hand,
    opts: strategyOptions(),
    winStreak: state.winStreak,
  });
  // 同一个房间每局只让一个机器人争赢：名额被别人占了的这一局按常规打，
  // 否则就是拿一般牌硬争、白送分（服务端只会给占名额的那个人第 1 好）。
  if (plan && plan.intent === 'win') {
    if (state.pairSlotDeniedRound === state.roomRound) {
      return Object.assign({}, plan, {
        intent: 'neutral',
        reason: (plan.reason ? plan.reason + '；' : '') + '同桌已有别人争赢，本局不争',
      });
    }
    const slot = readWinSlot(state.roomId, state.roomRound);
    if (slot && slot.holder !== robotAccount()) {
      state.pairSlotDeniedRound = state.roomRound;
      return Object.assign({}, plan, {
        intent: 'neutral',
        reason: (plan.reason ? plan.reason + '；' : '') + '本局赢家名额是 ' + slot.holder + '，本局不争赢',
      });
    }
  }
  return plan;
}

function intentLabel(intent) {
  if (intent === 'win') return '争取赢';
  if (intent === 'lose') return '争取输';
  return '常规打';
}

// 每局开始算一次：控制意图 + 这一局要不要主动加注（加注只在这一局内复用）。
function planCurrentRound() {
  const plan = buildPlan();
  state.roundPlan = plan;
  // 已经拿到本局手牌，留座倒计时必然已结束；避免旧的 site_countdown 把这一局误判成未参局。
  state.siteCountdown = '0';
  state.addMore = strategy.shouldAddMore({
    intent: plan.intent,
    net: currentNet(),
    target: cfg.profitTarget,
    hand: state.hand,
    opts: strategyOptions(),
  });
  const handText = state.hand.length
    ? state.hand.map((card) => card[0] + ':' + card[1]).join(' ')
    : '—';
  // 新一局：发牌后第一个行动的玩家要多等一会儿（动画刚播完就出牌太假）。
  state.roundFirstActionDone = false;
  terminalLog(plan.intent === 'lose' ? 'warn' : 'info', '第 ' + state.roomRound + ' 局开局：手牌 ' + handText
    + '，净分 ' + currentNet() + '（' + profitText() + '）→ ' + intentLabel(plan.intent)
    + '，' + plan.reason + (state.addMore ? '，允许加注' : ''));
}

// 每次决策都按最新净分重算意图，手牌和加注沿用本局计划。
function strategyContext(role) {
  // 可见性监控：每次决策都记一行（手牌张数 + 能看到几家买牌）。
  // 两张牌阶段必须是 0 家——只要出现 >0，就说明拿到了别人前两张暗牌（透视）。
  const visCount = (state.table || []).length;
  if (String(role || '').indexOf('扯') >= 0 || visCount > 0
    || (Number(state.handCount) === 2 && visCount > 0)) {
    terminalLog('info', '可见性：手牌 ' + (state.handCount || 0) + ' 张，可见 '
      + visCount + ' 家' + (Number(state.handCount) === 2 && visCount > 0 ? '（异常：两牌阶段不应可见）' : ''));
  }
  const plan = buildPlan();
  state.roundPlan = plan;
  const options = strategyOptions();
  const roomType = currentRoomType();
  const snapshot = Array.isArray(state.turnHand) && state.turnHand.length > state.hand.length
    ? state.turnHand : null;
  const hand = snapshot || state.hand;
  const handCount = snapshot ? snapshot.length : (state.handCount || state.hand.length || 2);
  const playersStart = Math.max(state.roundPlayersStart || 0, state.players.length, state.tableSeats.length, 2);
  // 对手里最少的那家余额（用来判断“对面都很短，可以抢芒果”）。
  // 当前发招的人（本轮下注最大）的余额：判断他还敢不敢继续加。
  let raiserMoney = 0;
  let raiserBet = 0;
  let raiserRaises = 0;
  for (const key of Object.keys(state.seatViews || {})) {
    const view = state.seatViews[key];
    if (!view || Number(view.seatNo) === Number(state.seatNo)) continue;
    const bet = Number(view.bet) || 0;
    if (bet > raiserBet) {
      raiserBet = bet;
      raiserMoney = Number(view.money) || 0;
      raiserRaises = Number(view.raises) || 0;
    }
  }
  const oppMoneys = (state.players || [])
    .filter((p) => p && String(p.id) !== String(state.guuid) && Number(p.money) > 0)
    .map((p) => Number(p.money));
  const minOppMoney = oppMoneys.length ? Math.min.apply(null, oppMoneys) : 0;
  const foldsSoFar = Object.keys(state.foldedSeats || {}).length;
  // 本轮已经动作过的人数（含自己）：用来判断“我是不是这一圈最后一个说话的”。
  const roundActs = Object.keys(state.roundActSeats || {}).length;
  const isBanker = state.bankerGuuid && (String(state.bankerGuuid) === String(state.guuid)
    || String(state.bankerGuuid) === String(state.nickname)) ? 1 : 0;
  return {
    role,
    hand,
    handCount,
    playersStart,
    playersLeft: Math.max(playersStart - foldsSoFar, 1),
    roundActs,
    minOppMoney,
    raiserMoney,
    raiserRaises,
    foldsSoFar,
    ownLastAction: state.ownLastAction || 'none',
    ownActionCount: state.ownActionCount || 0,
    isBanker,
    seat: state.seatNo,
    roundNumber: state.roomRound,
    betRound: Math.max(1, Math.min(3, handCount - 1)),
    hour: new Date().getHours(),
    weekday: (new Date().getDay() + 6) % 7,
    roomSetting: state.roomSetting,
    weakBetMinFen: options.tuning.weakBetMinFen,
    intent: plan.intent,
    opts: options,
    roomType,
    genScore: state.genScore,
    beicount: state.beicount,
    potTotal: state.potTotal || state.beicount,
    beiShuMax: state.beiShuMax,
    tableBet: state.tableBet,
    myBet: state.myBet,
    mangAmount: state.mangAmount,
    mangTimes: state.mangTimes,
    mangState: state.mangState,
    mangQuanCount: state.mangQuanCount,
    mangXiuCount: state.mangXiuCount,
    mangZouCount: state.mangZouCount,
    mangXiuAmount: state.mangXiuAmount,
    mangZouAmount: state.mangZouAmount,
    mangPiHandAmount: state.mangPiHandAmount,
    xiuMangCount: state.xiuMangCount,
    money: state.money,
    minBuyin: currentMinBuyin(),
    betUnits: state.betUnits,
    addMore: resolveAddMore(plan.intent, roomType, options),
    table: state.table,
  };
}

// 老客户端在牌局里还会用余额和手牌否掉加注：钱不够安全线、或前两张太小且已有人加注。
function resolveAddMore(intent, roomType, options) {
  if (!state.addMore) return false;
  const thresholds = strategy.thresholdsOf(roomType, options);
  if (state.money > 0 && state.money < thresholds.safeGen) return false;
  if (state.hand.length === 2 && state.genScore - state.beicount > 15) {
    const hasQ = state.hand.some((card) => card[1] === 12);
    if (!hasQ && !strategy.handIsBig(state.hand, options)) return false;
  }
  return true;
}

function availableFallback(flags) {
  if (flags.gen) return 'gen';
  if (flags.qiao) return 'qiao';
  if (flags.diu) return 'diu';
  return 'pass';
}

// 策略给的动作再按角色校验一次：当前不可用的按钮直接降级，避免服务端当废操作丢弃。
function adjustAction(decision, role) {
  const flags = strategy.parseRole(role);
  let action = String(decision.action || 'pass');
  const amount = Number(decision.amount);
  if (action === 'da' && (!flags.da || !(amount > 0))) action = availableFallback(flags);
  if (action === 'gen' && !flags.gen) action = availableFallback(flags);
  if (action === 'xiu' && !flags.xiu) action = availableFallback(flags);
  if (action === 'qiao' && !flags.qiao) action = flags.diu ? 'diu' : availableFallback(flags);
  if (action === 'diu' && !flags.diu) action = availableFallback(flags);
  if (action === 'show' && (!Array.isArray(decision.cards) || decision.cards.length < 4)) action = 'skip';
  return { action, amount, reason: decision.reason || '' };
}

function submitAction(account, decision, capture, role, skipAdjust) {
  state.pendingActionAt = 0;
  state.roundFirstActionDone = true;
  // 远程决策器返回的动作已经由服务端权威快照校验过（action/amount/showlist 均来自合法候选），
  // 不再用本地 role 做二次改写；本地模式与兜底仍走 adjustAction。
  const chosen = skipAdjust ? {
    action: String(decision.action || 'pass'),
    amount: Number(decision.amount) || 0,
    cards: decision.cards,
    reason: decision.reason || '',
  } : adjustAction(decision, role);
  if (['diu', 'xiu', 'gen', 'qiao', 'da'].indexOf(chosen.action) >= 0) {
    if (chosen.action === 'da' && Number(chosen.amount) > 0) {
      state.myBet = Math.max(state.myBet || 0, Math.trunc(Number(chosen.amount)));
    } else if (chosen.action === 'gen') {
      state.myBet = Math.max(state.myBet || 0, state.genScore || 0, state.tableBet || 0);
    } else if (chosen.action === 'qiao') {
      state.myBet = Math.max(state.myBet || 0, (state.myBet || 0) + Math.max(0, state.money));
    }
    state.ownLastAction = ACTION_NAMES[chosen.action] || 'none';
    state.ownActionCount = (state.ownActionCount || 0) + 1;
  }
  // 四张牌不全时不发扯牌：老客户端也只记异常、不动作，乱发会被服务端判废操作。
  if (chosen.action === 'skip') {
    // 只有真在扯牌阶段（手牌不足四张）才允许不发；其它阶段降级成过牌，别让倒计时空转。
    const roleText = String(role || '');
    if (roleText.includes('扯') || String(state.stateText || '').includes('扯')) {
      // 扯牌阶段服务端只认 reqShow，不发就等于放弃这一手（会被超时自动处理）。
      // 手牌不全时先尝试补齐并重排一次，确实凑不齐才记日志。
      if ((Number(state.splitRetries) || 0) < 2) {
        state.splitRetries = (Number(state.splitRetries) || 0) + 1;
        state.pendingHandCount = Math.max(Number(state.pendingHandCount) || 0, 4);
        state.handFillRetry = 0;
        if (tryFillPendingHand()) {
          terminalLog('warn', '扯牌手牌不足（' + state.hand.length + ' 张），已补齐后重排');
          scheduleAction(role, true);
          return;
        }
        terminalLog('warn', '扯牌手牌不足（' + state.hand.length + ' 张），补拉一次后重排');
        setTimeout(() => scheduleAction(role, true), 600);
        return;
      }
      terminalLog('warn', '扯牌条件不足（手牌 ' + state.hand.length + ' 张），本轮不操作');
      return;
    }
    terminalLog('warn', '策略没有给出可用动作（阶段 ' + state.stateText + '），降级为过牌');
    account.reqPass(capture.toString());
    emit('ActionSubmitted', { action: 'pass', label: '过', amount: null, reason: '策略无动作，降级过牌', captureId: capture, roomId: state.roomId }, { roomId: state.roomId, roundId: state.lastRoundId });
    return;
  }
  const cap = capture.toString();
  // 记录实际发给服务端的方法与参数，排查「到底发了什么」时不用再猜。
  let sentMethod = '';
  let sentArg = '';
  try {
    switch (chosen.action) {
      case 'qiao':
        sentMethod = 'reqRaise'; sentArg = '-3';
        account.reqRaise('-3', cap);
        break;
      case 'xiu':
        sentMethod = 'reqRaise'; sentArg = '-5';
        account.reqRaise('-5', cap);
        break;
      case 'gen':
        sentMethod = 'reqRaise'; sentArg = '-1';
        account.reqRaise('-1', cap);
        break;
      case 'roll':
        // 文档 5.4：roll -> reqRaise param=-6
        sentMethod = 'reqRaise'; sentArg = '-6';
        account.reqRaise('-6', cap);
        break;
      case 'da': {
        // 小额房（0.1/0.3、0.2/0.5）真实客户端会把「注」×10 再发，
        // 见 DrhPlayerLogic.CheckReturn2Big；不换算会被服务端当成过小的加注直接丢掉。
        // 远程决策的 amount 来自服务端快照 raise_candidates，已是命令单位，不再换算。
        let amount = Math.trunc(chosen.amount);
        const setting = String(state.roomSetting || '');
        if (!skipAdjust && (setting.includes('0.1/0.3') || setting.includes('0.2/0.5'))) amount *= 10;
        sentMethod = 'reqRaise'; sentArg = String(amount);
        account.reqRaise(String(amount), cap);
        break;
      }
      case 'show': {
        const showBody = JSON.stringify({ showlist: decision.cards.map((card) => [card[0], card[1]]) });
        sentMethod = 'reqShow'; sentArg = showBody;
        account.reqShow(showBody, '');
        break;
      }
      case 'diu':
      default:
        sentMethod = 'reqPass'; sentArg = cap;
        account.reqPass(cap);
        break;
    }
  } catch (error) {
    terminalLog('error', '提交动作失败：' + (error && error.message));
    return;
  }
  const label = ACTION_NAMES[chosen.action] || chosen.action;
  terminalLog('info', '已发给服务器：' + label + '（' + sentMethod + ' ' + sentArg + '，决策号 ' + cap + '）');
  const amountText = chosen.action === 'da' ? ' ' + Math.trunc(chosen.amount) : '';
  emit('ActionSubmitted', {
    action: chosen.action,
    label,
    amount: chosen.action === 'da' ? Math.trunc(chosen.amount) : null,
    reason: chosen.reason,
    captureId: capture,
    roomId: state.roomId,
    policy: decision.policy || null,
  }, { roomId: state.roomId, roundId: state.lastRoundId });
  terminalLog('info', '第 ' + state.roomRound + ' 局出牌：' + label + amountText
    + '（' + chosen.reason + '；角色 ' + role + '，跟注 ' + state.genScore + '，底池 ' + state.beicount + '）');
  if (decision.policy) {
    const p = decision.policy;
    if (p.kind === 'amount') {
      const probText = ['丢', '休', '下注'].map((key) => key + Number(p.probs[key] || 0).toFixed(2)).join(' ');
      const candidateText = (p.candidates || []).map((c) => (ACTION_NAMES[c.action] || c.action) + Math.round(c.target)).join('/') || '无';
      terminalLog('info', '金额模型：' + probText + '；预测 ' + Math.round(p.predicted || 0)
        + '，候选 ' + candidateText + '，最终 ' + label + '（人设 ' + p.persona + '）');
    } else {
      const probText = Object.keys(p.probs).map((key) => (ACTION_NAMES[key] || key) + Number(p.probs[key]).toFixed(2)).join(' ');
      terminalLog('info', '真人模型：' + probText + ' → ' + (ACTION_NAMES[p.modelAction] || p.modelAction || '-')
        + '；规则 ' + (ACTION_NAMES[p.ruleAction] || p.ruleAction || '-')
        + '；最终 ' + label + '（人设 ' + p.persona + '，权重 ' + p.weight + '）');
    }
  }
}

// 轮到自己时按策略出牌；决策编号只提交一次，编号变了就重新排。
// 策略抛异常不能把整个客户端进程带崩（之前一次 ReferenceError 直接 exit，机器人反复重启）。
// 出错时退化为过牌，并留一条 error 日志。
function safeDecide(ctx) {
  let ruleDecision;
  try {
    ruleDecision = strategy.decide(ctx);
  } catch (error) {
    terminalLog('error', '策略计算异常，本手退化为过牌：' + (error && error.message));
    return { action: 'pass', amount: null, reason: '策略异常兜底过牌' };
  }
  try {
    return policy.decide(ctx, ruleDecision);
  } catch (error) {
    terminalLog('error', '真人模型异常，本手走规则：' + (error && error.message));
    return ruleDecision;
  }
}

// 每个新的决策窗口递增；同一窗口的多条 is_action 消息在 800ms 内复用，避免被去重。
function nextTurnSeq() {
  const now = Date.now();
  if (!state.lastTurnSeqAt || now - state.lastTurnSeqAt > 800) {
    state.turnSeq = (Number(state.turnSeq) || 0) + 1;
  }
  state.lastTurnSeqAt = now;
  return state.turnSeq;
}

// 真人出手节奏：小注快、大注慢、偶尔长考，性格快慢不同；上限压在兜底阈值以内。
// 房间底皮：从「底皮20/40」解析，解析不到时按 20 兜底（保持旧节奏）。
function roomUnitOf() {
  const match = /底皮\s*([0-9]+(?:\.[0-9]+)?)/.exec(String(state.roomSetting || ''));
  if (match) {
    const value = Number(match[1]);
    if (value > 0) return value < 1 ? value * 10 : value;
  }
  return 20;
}

// 压测模式：场上全是机器人时不需要“像真人”的思考时间。
// 开关优先级：环境变量 XUAN_FAST=1，或客户端目录下存在 `.fast` 文件
// （用文件是为了让后端自动拉起的 agent 也能生效，不用改启动命令）。
// 真人入场测试前删掉 `.fast` 即可恢复拟人节奏。
// 读取 `.model` 里的模型文件名（例如 human_policy_v7.json），没有就返回空串。
function readModelHint() {
  try {
    const name = fs.readFileSync(require('path').join(__dirname, '.model'), 'utf8').trim();
    if (!name) return '';
    return require('path').isAbsolute(name) ? name : require('path').join(__dirname, 'models', name);
  } catch (error) {
    return '';
  }
}

function fastModeOn() {
  if (String(process.env.XUAN_FAST || '') === '1') return true;
  if (fastModeOn.cached !== undefined) return fastModeOn.cached;
  let on = false;
  try { on = fs.existsSync(require('path').join(__dirname, '.fast')); } catch (error) { on = false; }
  fastModeOn.cached = on;
  return on;
}

function humanTurnDelay(tuning, role) {
  if (fastModeOn()) {
    return 150 + Math.floor(Math.random() * 300);
  }
  const call = Math.max(0, Number(state.genScore) || 0);
  const money = Math.max(0, Number(state.money) || 0);
  const ratio = money > 0 ? call / money : 0;
  // “大注”按底皮折算：底皮 20 时 200（10 个底皮），1/2/5 皮房间同步缩小。
  const bigDecision = call > 0 && (ratio >= 0.3 || call >= 10 * roomUnitOf());
  let min = Math.max(400, tuning.actionDelayMinMs);
  let max = Math.max(min + 200, tuning.actionDelayMaxMs);
  if (bigDecision) {
    min = Math.max(min, 2200);
    max = Math.max(max, 4600);
  } else if (call > 0 && ratio >= 0.1) {
    min = Math.max(min, 1200);
    max = Math.max(max, 2900);
  } else if (call <= 0) {
    // 没人下注时开口/休：真人往往先想一下再点。
    min = Math.max(min, 900);
    max = Math.max(max, 2100);
  }
  const aggression = Number(policy.aggression ? policy.aggression() : 0.5) || 0.5;
  const pace = aggression >= 0.75 ? 0.85 : (aggression <= 0.45 ? 1.15 : 1);
  let delay = Math.round((min + Math.random() * Math.max(1, max - min)) * pace);
  // 6% 长考：真人遇到难局会多停 1.5–3.5 秒。
  if (Math.random() < 0.06) delay += 1500 + Math.floor(Math.random() * 2000);
  // 上限压到 4.2s：再加“首个动作补 1.2s”最多 5.4s，仍在 6s 决策窗口内，
  // 避免出现「决策窗口已过→不动作→9.5 秒兜底」这种被动丢牌。
  return Math.max(400, Math.min(delay, 4200));
}

// ---- 外部决策器（locator.v1）接入 ----
// 文档：服务器文档整理/传销扯旋客户端出牌决策器-客户端接口文档.md（最新版 §5.5 回退纪律）
// 远程模式只上报 locator；完整局面由决策服务从游戏服只读快照取。本地模式仍走原 strategy+policy；
// 远程失败时只走“本地保命兜底”，并在日志里与 server_final 严格区分（fallback_reason / submitted_matches_service_final）。
const remoteRttSamples = [];
let remotePending = null;
let lastRemoteAudit = null;

function monoMs() {
  try {
    if (process && process.hrtime && typeof process.hrtime.bigint === 'function') {
      return Number(process.hrtime.bigint()) / 1e6;
    }
  } catch (error) { /* fallthrough */ }
  return Date.now();
}

function isRemoteDecisionMode() {
  return cfg.decisionMode !== 'local';
}

function remoteP99RttMs() {
  if (!remoteRttSamples.length) return 60;
  const arr = remoteRttSamples.slice().sort((a, b) => a - b);
  const idx = Math.min(arr.length - 1, Math.max(0, Math.ceil(arr.length * 0.99) - 1));
  return arr[idx];
}

function cancelRemotePending() {
  if (!remotePending) return;
  remotePending.cancelled = true;
  if (remotePending.timer) clearTimeout(remotePending.timer);
  remotePending = null;
}

function stateHashOf(turnKey) {
  try { return crypto.createHash('sha1').update(String(turnKey || '')).digest('hex').slice(0, 16); }
  catch (error) { return ''; }
}

function remoteDecisionToLocal(decision) {
  const action = String(decision && decision.action || '');
  if (action === 'fold') return { action: 'diu', amount: null, reason: '远程决策 fold' };
  if (action === 'rest') return { action: 'xiu', amount: null, reason: '远程决策 rest' };
  if (action === 'call') return { action: 'gen', amount: null, reason: '远程决策 call' };
  if (action === 'knock') return { action: 'qiao', amount: null, reason: '远程决策 knock' };
  if (action === 'roll') return { action: 'roll', amount: null, reason: '远程决策 roll' };
  if (action === 'raise') return { action: 'da', amount: Number(decision.amount), reason: '远程决策 raise ' + Number(decision.amount) };
  if (action === 'show') return { action: 'show', cards: decision.showlist, reason: '远程决策 show' };
  return null;
}

function newRemoteAudit(turnKey, requestId, receivedMono, startedMono) {
  return {
    request_id: requestId || null,
    state_hash: stateHashOf(turnKey),
    policy_version: null,
    turn_id: null,
    snapshot_version: null,
    state_started_monotonic: Math.round(receivedMono * 1000) / 1000,
    service_request_started: Math.round(startedMono * 1000) / 1000,
    response_received: null,
    service_latency_ms: null,
    final_candidate: null,
    action_source: null,
    submitted_at: null,
    submitted_showlist: null,
    submitted_matches_service_final: false,
    fallback_used: false,
    fallback_reason: null,
    // 额外诊断字段
    state: String(state.stateText || ''),
    timeout_ms: null,
    service_action: null,
    service_amount: null,
    service_showlist: null,
    submitted_action: null,
    submitted_amount: null,
  };
}

function logRemoteAudit(audit) {
  if (!audit) return;
  try { log('info', '远程决策审计 ' + JSON.stringify(audit)); } catch (error) { /* 审计失败不能影响出牌 */ }
}

function cloneAudit(audit) {
  return Object.assign({}, audit || {});
}

function normalizeSubmittedShowlist(cards) {
  if (!Array.isArray(cards) || cards.length !== 4) return null;
  try { return cards.map((card) => [Number(card[0]), Number(card[1])]); } catch (error) { return null; }
}

// Show 紧急本地兜底：只按自己手里 4 张的合法分组，选“保命优先”（两门较小值最大，其次较大值最大）。
// 不调用本地模型、不按 model_top_candidate、不冒充服务 final。
function emergencyShowFallback() {
  let cards = Array.isArray(state.hand) ? state.hand.filter((c) => Array.isArray(c) && Number(c[1]) > 0) : [];
  if (cards.length < 4 && Array.isArray(state.turnHand)) {
    cards = state.turnHand.filter((c) => Array.isArray(c) && Number(c[1]) > 0);
  }
  if (cards.length < 4) return null;
  cards = cards.slice(0, 4);
  const shapes = [[[0, 1], [2, 3]], [[0, 2], [1, 3]], [[0, 3], [1, 2]]];
  let best = null;
  for (const shape of shapes) {
    const a = [cards[shape[0][0]], cards[shape[0][1]]];
    const b = [cards[shape[1][0]], cards[shape[1][1]]];
    const fa = strategy.pairFen(a[0], a[1], {});
    const fb = strategy.pairFen(b[0], b[1], {});
    const lo = Math.min(fa, fb);
    const hi = Math.max(fa, fb);
    if (!best || lo > best.lo || (lo === best.lo && hi > best.hi)) {
      best = { lo: lo, hi: hi, cards: [a[0], a[1], b[0], b[1]] };
    }
  }
  return best ? normalizeSubmittedShowlist(best.cards) : null;
}

// 非 Show 的本地保命兜底顺序（文档 §5.5）：丢 → 休 → 跟 → 敲 → 最小合法大。
// 只按当前本地已确认的 role/金额档位；无法确定合法集合时返回 null（不猜动作）。
function emergencySimpleFallback(role) {
  let usable = String(role || '');
  if (!usable || usable.includes('等待') || usable.includes('排队') || usable.includes('扯') || usable.includes('分牌')) {
    usable = String(state.role || '');
  }
  if (!usable || usable.includes('等待') || usable.includes('排队') || usable.includes('扯') || usable.includes('分牌')) return null;
  let diu = false, xiu = false, qiao = false, da = false, gen = false;
  if (usable === '敲牌') {
    diu = true; qiao = true;
  } else if (usable.length >= 6) {
    diu = usable[0] !== '不';
    xiu = usable[1] !== '不';
    qiao = usable[2] !== '不';
    da = usable[3] !== '不';
    gen = usable[4] !== '不';
  } else {
    return null;
  }
  if (diu) return { action: 'diu', amount: null, reason: '本地保命兜底(丢)' };
  if (xiu) return { action: 'xiu', amount: null, reason: '本地保命兜底(休)' };
  if (gen) return { action: 'gen', amount: null, reason: '本地保命兜底(跟)' };
  if (qiao) return { action: 'qiao', amount: null, reason: '本地保命兜底(敲)' };
  if (da) {
    const myBet = Number(state.myBet) || 0;
    const money = Math.max(0, Number(state.money) || 0);
    const units = (Array.isArray(state.betUnits) ? state.betUnits : []).map(Number)
      .filter((v) => Number.isFinite(v) && v > 0).sort((a, b) => a - b);
    for (const target of units) {
      if (target > myBet && target - myBet <= money + 1e-9) {
        return { action: 'da', amount: Math.trunc(target), reason: '本地保命兜底(最小大)' };
      }
    }
  }
  return null;
}

function requestFullStateSync() {
  try { requestRoomGameInfo(player()); } catch (error) { /* 请求失败就等下一次状态推送 */ }
}

// 远程失败/超时/倒计时不足/看牌 Show 回包非法时只允许走本地保命兜底；必须带审计四元组并明确标记 fallback。
function emergencyFallbackDecision(account, role, capture, turnKey, reason, audit, wantsShow) {
  const a = audit || newRemoteAudit(turnKey, null, monoMs(), monoMs());
  a.fallback_used = true;
  a.fallback_reason = String(reason || 'unknown');
  a.submitted_matches_service_final = false;
  if (state.actedTurnKey === turnKey) return;
  cancelRemotePending();
  state.actedTurnKey = turnKey;
  state.pendingActionAt = 0;
  const isShow = !!wantsShow || String(role || '').includes('扯') || String(role || '').includes('分牌')
    || String(state.stateText || '').includes('扯牌') || String(state.stateText || '').includes('分牌');
  let chosen = null;
  if (isShow) {
    const cards = emergencyShowFallback();
    if (cards) chosen = { action: 'show', cards: cards, amount: null, reason: '本地保命兜底(Show)' };
  } else {
    chosen = emergencySimpleFallback(role);
  }
  if (!chosen) {
    a.submitted_at = null;
    a.submitted_showlist = null;
    a.submitted_action = null;
    a.submitted_amount = null;
    a.legal_set_unknown = true;
    terminalLog('warn', '远程决策本地保命兜底失败(' + a.fallback_reason + ')：无法确定本地合法集合，不猜动作，只请求状态同步');
    logRemoteAudit(a);
    requestFullStateSync();
    return;
  }
  a.submitted_at = Math.round(monoMs() * 1000) / 1000;
  a.submitted_action = chosen.action;
  a.submitted_amount = chosen.action === 'da' ? chosen.amount : null;
  a.submitted_showlist = chosen.action === 'show' ? normalizeSubmittedShowlist(chosen.cards) : null;
  terminalLog('warn', '远程决策本地保命兜底(' + a.fallback_reason + ')：' + (ACTION_NAMES[chosen.action] || chosen.action)
    + (chosen.action === 'da' ? ' ' + chosen.amount : '') + '，提交结果非服务final');
  logRemoteAudit(a);
  submitAction(account, chosen, capture, role, true);
}

function scheduleRemoteDecision(role, retry) {
  if (!cfg.autoAction || state.paused || state.stopping) return;
  const turnKey = state.turnKey;
  if (!turnKey) return;
  if (state.actedTurnKey === turnKey) {
    log('debug', '这个决策窗口已经出过牌（' + turnKey + '），跳过');
    return;
  }
  if (state.remoteNoActionKey === turnKey) return; // 409 not_your_turn / stale 等待下一可行动状态
  if (remotePending && remotePending.turnKey === turnKey) return; // 同一状态最多一个在途请求
  const account = player();
  if (!account) return;
  const roomId = Number(state.roomId) || 0;
  const playerId = String(state.guuid || '');
  const roundId = Number(state.roomRound) || 0;
  const expectedState = String(state.stateText || '');
  const wantsShow = String(role || '').includes('扯') || String(role || '').includes('分牌');
  if (!roomId || !playerId || !roundId || !expectedState) {
    // locator 缺字段时无法请求权威快照：不猜动作、不发命令，只记审计并请求状态同步/等下一次状态。
    const a0 = newRemoteAudit(turnKey, null, monoMs(), monoMs());
    a0.fallback_used = true;
    a0.fallback_reason = 'locator_missing';
    a0.submitted_matches_service_final = false;
    state.remoteNoActionKey = turnKey;
    state.pendingActionAt = 0;
    logRemoteAudit(a0);
    terminalLog('warn', '远程决策缺少 locator 字段(room/player/round/state)，不发命令，等待状态同步');
    requestFullStateSync();
    return;
  }
  // 新回合/新窗口：作废旧的远程等待或响应
  cancelRemotePending();
  const receivedMono = Number(state.stateReceivedMono) || monoMs();
  const startedMono = monoMs();
  const tuning = strategyOptions().tuning;
  const configWindowMs = Math.max(1000, Number(tuning.decideTimeoutMs) || 6000);
  // 优先用游戏消息实际下发的 remaining_ms / countdown 秒数；只有拿不到真实剩余时间才退回策略固定窗口。
  const hasActualRemaining = Number(state.decisionRemainingMs) > 0 && Number(state.decisionRemainingAt) > 0
    && (monoMs() - Number(state.decisionRemainingAt) < 2500);
  if (!hasActualRemaining) {
    // 「轮到我」的状态消息可能先于「决策_倒计时_消息」到达；远程请求不要马上用固定窗口发出，
    // 最多等约 480ms 让真实 remaining_ms/countdown 到达后再算窗口，避免实际 15s/30s 被当成 6s。
    const waitKey = String(turnKey);
    if (state.remoteRemainingWaitKey !== waitKey) {
      state.remoteRemainingWaitKey = waitKey;
      state.remoteRemainingWaitTries = 0;
    }
    if ((Number(state.remoteRemainingWaitTries) || 0) < 8) {
      state.remoteRemainingWaitTries = (Number(state.remoteRemainingWaitTries) || 0) + 1;
      later(60, () => {
        if (state.stopping || state.paused) return;
        if (String(state.turnKey || '') !== String(turnKey)) return;
        scheduleRemoteDecision(role, retry);
      });
      return;
    }
  }
  const windowMs = hasActualRemaining ? Number(state.decisionRemainingMs) : configWindowMs;
  const reserveStart = Math.max(800, 2 * remoteP99RttMs()) + 100;
  const availableStart = windowMs - (startedMono - receivedMono) - reserveStart;
  const requestId = remoteDecision.newRequestId(cfg.botId, roomId, roundId, expectedState);
  const audit = newRemoteAudit(turnKey, requestId, receivedMono, startedMono);
  const personaId = personaIdFromPersonality(cfg.personality);
  audit.persona_id = personaId;
  if (availableStart <= 0) {
    // 只剩不足以完成一次请求的合法倒计时：不发起请求，直接本地保命兜底。
    audit.timeout_ms = 0;
    emergencyFallbackDecision(account, role, state.captureId, turnKey, 'countdown_low', audit, wantsShow);
    return;
  }
  const baseTimeout = Math.max(50, Number(cfg.decisionTimeoutMs) || 1500);
  const timeoutMs = Math.max(50, Math.min(baseTimeout, availableStart));
  audit.timeout_ms = Math.round(timeoutMs);
  audit.window_ms = Math.round(windowMs);
  audit.window_source = hasActualRemaining ? 'game_remaining_ms' : 'config_fallback';
  audit.remaining_ms_actual = hasActualRemaining ? Math.round(Number(state.decisionRemainingMs)) : null;
  const pending = {
    turnKey, requestId, role: String(role || ''), cancelled: false, timer: null,
    capture: state.captureId, roomId, roundId, playerId, expectedState, receivedMono, startedMono,
    wantsShow: wantsShow, audit: audit,
  };
  remotePending = pending;
  lastRemoteAudit = { turnKey: turnKey, audit: audit };
  terminalLog('debug', '远程决策请求 ' + requestId + ' room=' + roomId + ' round=' + roundId
    + ' player=' + playerId + ' state=' + expectedState + ' timeout=' + Math.round(timeoutMs) + 'ms');
  remoteDecision.decideRemote({
    baseUrl: cfg.decisionUrl,
    timeoutMs: timeoutMs,
    requestId,
    botId: cfg.botId,
    roomId,
    playerId,
    expectedState,
    expectedRoundId: roundId,
    policyVersionExpected: cfg.decisionPolicyVersion,
    personaId: personaId,
    onLateResponse: (lateResult, lateMeta) => {
      // 超时后底层连接短暂保留，只为记录迟到的服务 final；绝不据此再次提交游戏命令。
      const late = cloneAudit(pending.audit);
      late.late_service_response = true;
      late.response_received = Math.round(monoMs() * 1000) / 1000;
      if (lateResult && lateResult.ok && lateResult.decision) {
        const ld = lateResult.decision;
        late.policy_version = String(ld.policy_version || '');
        late.turn_id = String(ld.turn_id || '');
        late.snapshot_version = String(ld.snapshot_version || '');
        late.service_latency_ms = ld.service_latency_ms != null ? Number(ld.service_latency_ms) : null;
        late.final_candidate = ld.final_candidate != null ? String(ld.final_candidate) : null;
        late.action_source = ld.action_source != null ? String(ld.action_source) : null;
        late.service_action = String(ld.action || '');
        late.service_amount = ld.amount != null ? Number(ld.amount) : null;
        late.service_showlist = ld.showlist != null ? normalizeSubmittedShowlist(ld.showlist) : null;
      } else {
        late.late_response_error = lateResult ? String(lateResult.code || 'invalid') : 'invalid';
      }
      late.submitted_matches_service_final = false;
      logRemoteAudit(late);
      terminalLog('warn', '远程决策服务响应迟到，已走本地保命兜底，忽略迟到结果 request=' + requestId);
    },
  }).then((result) => {
    const receivedAt = monoMs();
    // 只把真正拿到 HTTP 响应的样本计入 p99_rtt；超时/网络异常不污染 reserve。
    if (result && (result.ok || result.httpStatus)) {
      remoteRttSamples.push(Math.max(0, receivedAt - startedMono));
      if (remoteRttSamples.length > 50) remoteRttSamples.shift();
    }
    // 迟到响应（已超时走本地保命兜底后到达）：不得覆盖/再次提交，只审计标记 mismatch。
    if (pending.cancelled || remotePending !== pending) {
      if (result && result.ok && pending.audit && pending.audit.fallback_used) {
        const late = cloneAudit(pending.audit);
        late.late_service_response = true;
        late.response_received = Math.round(receivedAt * 1000) / 1000;
        late.policy_version = String(result.decision.policy_version || '');
        late.turn_id = String(result.decision.turn_id || '');
        late.snapshot_version = String(result.decision.snapshot_version || '');
        late.service_latency_ms = result.decision.service_latency_ms != null ? Number(result.decision.service_latency_ms) : null;
        late.final_candidate = result.decision.final_candidate != null ? String(result.decision.final_candidate) : null;
        late.action_source = result.decision.action_source != null ? String(result.decision.action_source) : null;
        late.service_action = String(result.decision.action || '');
        late.service_amount = result.decision.amount != null ? Number(result.decision.amount) : null;
        late.service_showlist = result.decision.showlist != null ? normalizeSubmittedShowlist(result.decision.showlist) : null;
        late.submitted_matches_service_final = false;
        logRemoteAudit(late);
        terminalLog('warn', '远程决策服务响应迟到，已走本地保命兜底，忽略迟到结果 request=' + requestId);
      }
      return;
    }
    if (result && result.httpStatus) pending.audit.response_received = Math.round(receivedAt * 1000) / 1000;
    if (!result.ok) {
      pending.cancelled = true;
      remotePending = null;
      const code = String(result.code || 'failed');
      // 409 not_your_turn：仅表示尚未到可行动时点（如搓牌/等待转换），不得发游戏命令、不得启动兜底计时。
      if (code === 'not_your_turn') {
        state.remoteNoActionKey = turnKey;
        state.pendingActionAt = 0;
        pending.audit.fallback_used = false;
        pending.audit.fallback_reason = 'not_your_turn';
        logRemoteAudit(pending.audit);
        terminalLog('info', '远程决策 not_your_turn（尚未到行动点），不发命令，等待下一真实可行动状态 request=' + requestId);
        return;
      }
      // snapshot_stale/context_mismatch：状态已推进/上下文不匹配，丢弃结果等待新状态，不补发。
      if (code === 'snapshot_stale' || code === 'context_mismatch') {
        state.remoteNoActionKey = turnKey;
        state.pendingActionAt = 0;
        pending.audit.fallback_used = false;
        pending.audit.fallback_reason = code;
        logRemoteAudit(pending.audit);
        terminalLog('info', '远程决策丢弃(' + code + ')，等待新状态 request=' + requestId);
        return;
      }
      const why = code + (result.httpStatus ? '/' + result.httpStatus : '');
      terminalLog('warn', '远程决策失败(' + why + ') request=' + requestId + (result.message ? ' ' + result.message : ''));
      emergencyFallbackDecision(account, role, pending.capture, turnKey, why, pending.audit, wantsShow);
      return;
    }
    const decision = result.decision;
    pending.audit.policy_version = String(decision.policy_version || '');
    pending.audit.turn_id = String(decision.turn_id || '');
    pending.audit.snapshot_version = String(decision.snapshot_version || '');
    pending.audit.response_received = Math.round(receivedAt * 1000) / 1000;
    pending.audit.service_latency_ms = decision.service_latency_ms != null ? Number(decision.service_latency_ms) : null;
    pending.audit.final_candidate = decision.final_candidate != null ? String(decision.final_candidate) : null;
    pending.audit.action_source = decision.action_source != null ? String(decision.action_source) : null;
    pending.audit.service_action = String(decision.action || '');
    pending.audit.service_amount = decision.amount != null ? Number(decision.amount) : null;
    pending.audit.service_showlist = decision.showlist != null ? normalizeSubmittedShowlist(decision.showlist) : null;
    const stillCurrent = () => !pending.cancelled && remotePending === pending
      && state.turnKey === turnKey && state.stage === 'room' && !state.paused && !state.stopping
      && Number(state.roomId) === roomId && Number(state.roomRound) === roundId
      && String(state.guuid || '') === playerId && String(state.stateText || '') === expectedState
      && state.actedTurnKey !== turnKey;
    if (!stillCurrent()) {
      pending.cancelled = true;
      remotePending = null;
      pending.audit.fallback_used = false;
      pending.audit.fallback_reason = 'stale_after_response';
      logRemoteAudit(pending.audit);
      terminalLog('info', '远程决策结果已过期，丢弃 request=' + requestId);
      return;
    }
    // Show 态成功响应必须是 action=show + 合法 showlist（validateDecisionResponse 已校验四项格式），否则按非法响应走保命兜底。
    if (wantsShow && decision.action !== 'show') {
      pending.cancelled = true;
      remotePending = null;
      terminalLog('warn', '远程决策 Show 态返回非 show(' + decision.action + ')，不采用 request=' + requestId);
      emergencyFallbackDecision(account, role, pending.capture, turnKey, 'invalid_show_final', pending.audit, wantsShow);
      return;
    }
    const target = Math.max(0, Number(decision.target_delay_ms) || 0);
    const elapsed = receivedAt - receivedMono;
    const reserveMs = Math.max(800, 2 * remoteP99RttMs()) + 100;
    // 已拿到正确的 200 service final：target_delay 放得下就按服务节奏等；
    // 放不下（剩余窗口扣掉安全余量后不够等满 target）就直接立即提交该 service final，
    // 不能先等到窗口耗尽再丢 final 走本地兜底。
    const remaining = windowMs - elapsed;
    const maxSafeWait = Math.max(0, remaining - reserveMs);
    const desiredWait = Math.max(0, target - elapsed);
    const shortenDelay = desiredWait > maxSafeWait;
    const wait = shortenDelay ? 0 : desiredWait;
    pending.audit.target_delay_ms = Math.round(target);
    pending.audit.schedule_wait_ms = Math.round(wait);
    pending.audit.target_delay_shortened = shortenDelay;
    if (shortenDelay) {
      terminalLog('info', '远程决策返回有效 final，target_delay=' + Math.round(target)
        + 'ms 放不下（剩余 ' + Math.round(Math.max(0, remaining)) + 'ms，保留 ' + Math.round(reserveMs)
        + 'ms），立即提交服务 final request=' + requestId);
    }
    terminalLog('debug', '远程决策返回 request=' + requestId + ' action=' + decision.action
      + (decision.action === 'raise' ? ' amount=' + decision.amount : '')
      + ' policy=' + decision.policy_version + ' turn=' + decision.turn_id
      + ' snapshot=' + decision.snapshot_version + ' service_latency=' + decision.service_latency_ms
      + ' target_delay=' + target + ' wait=' + Math.round(wait));
    const doSend = () => {
      pending.timer = null;
      if (pending.cancelled || remotePending !== pending) return;
      if (!stillCurrent()) {
        pending.cancelled = true;
        remotePending = null;
        pending.audit.fallback_used = false;
        pending.audit.fallback_reason = 'stale_before_submit';
        logRemoteAudit(pending.audit);
        terminalLog('info', '远程决策等待期间状态已变化，丢弃 request=' + requestId);
        return;
      }
      const elapsedNow = monoMs() - receivedMono;
      // 这里不再因倒计时窗口余量不足丢弃已经拿到的有效 service final：
      // 状态仍一致（stillCurrent 通过）就直接提交；等待时长在收到响应时已按安全余量决定（放不下则立即发）。
      const dedupeKey = String(decision.turn_id) + '|' + String(decision.snapshot_version);
      if (state.remoteLastActedKey === dedupeKey) {
        pending.cancelled = true;
        remotePending = null;
        log('debug', '远程决策同一 turn/snapshot 已处理过，跳过');
        return;
      }
      const converted = remoteDecisionToLocal(decision);
      if (!converted) {
        pending.cancelled = true;
        remotePending = null;
        emergencyFallbackDecision(account, role, pending.capture, turnKey, 'invalid_action', pending.audit, wantsShow);
        return;
      }
      state.remoteLastActedKey = dedupeKey;
      pending.cancelled = true;
      remotePending = null;
      state.actedTurnKey = turnKey;
      pending.audit.submitted_at = Math.round(monoMs() * 1000) / 1000;
      pending.audit.submitted_action = converted.action;
      pending.audit.submitted_amount = converted.action === 'da' ? converted.amount : null;
      pending.audit.submitted_showlist = converted.action === 'show' ? normalizeSubmittedShowlist(converted.cards) : null;
      // 只有服务 final 原样提交才允许 true；Show 必须是同一 showlist（原样 reqShow，不重排/不重算）。
      pending.audit.submitted_matches_service_final = converted.action === 'show'
        ? JSON.stringify(pending.audit.submitted_showlist) === JSON.stringify(pending.audit.service_showlist)
        : true;
      pending.audit.fallback_used = false;
      pending.audit.fallback_reason = null;
      logRemoteAudit(pending.audit);
      terminalLog('info', '远程决策：' + decision.action + (decision.action === 'raise' ? ' ' + decision.amount : '')
        + '（policy ' + decision.policy_version + '，latency ' + decision.service_latency_ms
        + 'ms，target ' + target + 'ms，wait ' + Math.round(elapsedNow) + '/' + Math.round(wait) + 'ms，request=' + requestId + '）');
      submitAction(account, converted, pending.capture, role, true);
    };
    if (wait <= 0) {
      doSend();
      return;
    }
    pending.timer = setTimeout(doSend, Math.max(1, Math.round(wait)));
  }).catch((error) => {
    if (pending.cancelled || remotePending !== pending) return;
    pending.cancelled = true;
    remotePending = null;
    terminalLog('warn', '远程决策异常(' + (error && error.message) + ')，改本地保命兜底');
    emergencyFallbackDecision(account, role, pending.capture, turnKey, 'exception', pending.audit, wantsShow);
  });
}

function scheduleAction(role, retry) {
  if (!cfg.autoAction || state.paused || state.stopping) return;
  if (!retry) state.handWaitTries = 0;
  const turnKey = state.turnKey;
  // 新的决策窗口直接顶掉旧的延迟定时器；否则中间态排的定时器会挡住真正下注，
  // 3 秒兜底就会把强牌过掉（2026-12-05 奋斗膏药对+9 的例子）。
  if (state.actionTimer) {
    if (state.actionTimerKey === turnKey) return;
    cancelAction();
  }
  if (state.actedTurnKey === turnKey) {
    log('debug', '这个决策窗口已经出过牌（' + turnKey + '），跳过');
    return;
  }
  // 第二圈（摸第三张之后）如果本地还只有两张，先补一次手牌再决策，
  // 否则会把“第三张才成的天杠/地对”按两点评，出现该跟不跟（客服 2026-12-08 截图）。
  // 手牌张数不足（含服务端还没声明发牌）也要补一次，避免拿 0/2 张去决策。
  if ((state.hand.length < 2 || (Number(state.dealtCount) || 0) > state.hand.length)
    && state.handFillCheckedKey !== turnKey) {
    state.handFillCheckedKey = turnKey;
    state.pendingHandCount = Math.max(Number(state.pendingHandCount) || 0,
      Number(state.dealtCount) || 0, state.hand.length < 2 ? 2 : 0);
    state.handFillRetry = 0;
    if (!tryFillPendingHand()) {
      setTimeout(() => {
        if (state.turnKey === turnKey && !state.paused && !state.stopping) scheduleAction(role);
      }, 800);
      return;
    }
  }
  // 远程决策模式：locator 立即请求外部决策器，由服务端 target_delay_ms 控节奏；
  // 本地模式继续走下面原有的延迟+本地策略流程（可一键切回）。
  if (isRemoteDecisionMode()) {
    scheduleRemoteDecision(role, retry);
    return;
  }
  const capture = state.captureId;
  // 出牌延迟与决策超时都来自策略，默认 1200–2500ms、6 秒不决策放弃本轮。
  const tuning = strategyOptions().tuning;
  let delay = retry ? 350 : humanTurnDelay(tuning, role);
  // 发牌后第一个行动的人：动画刚播完就出牌不像真人，补 1.5 秒。
  if (!retry && !state.roundFirstActionDone && !fastModeOn()) {
    delay += 1200;
    delay = Math.min(delay, 5400);
    state.roundFirstActionDone = true; // 只给真正的第一个动作补；后续由别人先动也会置位
    log('debug', '本局首个动作，补 1.5 秒延迟');
  }
  state.actionTimerKey = turnKey;
  state.actionTimer = setTimeout(() => {
    state.actionTimer = null;
    state.actionTimerKey = '';
    if (state.paused || state.stopping) {
      log('debug', '出牌跳过：' + (state.paused ? '已暂停' : '正在停止'));
      return;
    }
    if (state.stage !== 'room') {
      log('debug', '出牌跳过：已不在房间（' + state.stage + '）');
      return;
    }
    if (turnKey !== state.turnKey) {
      // 等计时期间换成了新的决策窗口，重新排一次。
      scheduleAction(role);
      return;
    }
    // 时序问题：服务端可能先发「轮到我」，后推「持有_手牌」。手牌还差张时先等，
    // 最多重排 4 次（约 1.4 秒），避免拿 2 张去算天杠/地对。
    if ((state.hand.length < 2 || (Number(state.dealtCount) || 0) > state.hand.length)
      && (Number(state.handWaitTries) || 0) < 4) {
      state.handWaitTries = (Number(state.handWaitTries) || 0) + 1;
      scheduleAction(role, true);
      return;
    }
    state.handWaitTries = 0;
    if (Date.now() - state.lastDecisionAt > tuning.decideTimeoutMs) {
      // 以前这里是 return —— 结果这一手根本不动作，只能等 9.5 秒兜底强推，
      // 表现出来就是「机器人没操作、被系统自动丢牌」。
      // turnKey 上面已经校验过还是当前这一手，所以直接照常出牌即可。
      log('warn', '决策窗口已过（距轮到我 ' + (Date.now() - state.lastDecisionAt) + 'ms > '
        + tuning.decideTimeoutMs + 'ms），改为立即出牌');
    }
    const account = player();
    if (!account) return;
    // 服务端说 is_action=True 就该我们动；role 可能还是「等待/排队」这种动画中间态，
    // 这时回退到 state.role，再不行用通用下注组（真实客户端此时按钮就是丢/跟/敲/大）。
    // 分牌（扯牌）前先等对手的第 3、4 张到齐：别人买出来的牌是这一手的关键依据，
    // 先拆再等就白拆了（客服 2026-12-10：要 100% 看到还在参与的人的第 3、4 张）。
    if (String(role || '').includes('扯') || String(role || '').includes('分牌')) {
      const waited = Number(state.splitWaitMs) || 0;
      const others = (state.players || []).filter((p0) => p0 && String(p0.id || '') !== String(state.guuid || ''));
      const active = others.filter((p0) => ['ready', 'running', 'leave'].indexOf(String(p0.status || '').toLowerCase()) >= 0).length;
      const have = Array.isArray(state.table) ? state.table.length : 0;
      const want = Math.min(2, Math.max(1, active));
      if (have < want && waited < 1600) {
        state.splitWaitMs = waited + 400;
        later(400, () => scheduleAction(role, true));
        return;
      }
      state.splitWaitMs = 0;
    }
    let usableRole = String(role || state.role || '');
    if (!usableRole || usableRole.includes('等待') || usableRole.includes('排队')) {
      usableRole = String(state.role || '');
    }
    if (!usableRole || usableRole.includes('等待') || usableRole.includes('排队')) {
      usableRole = '丢休敲大不不';
      log('debug', '角色是中间态，按通用下注组出牌（' + usableRole + '）');
    }
    state.actedTurnKey = turnKey;
    const ctx = strategyContext(usableRole);
    submitAction(account, safeDecide(ctx), capture, ctx.role);
    state.turnHand = null;
  }, delay);
}

// ---- 事件分发 ----

// ---- 线路日志：把「发给服务端」和「服务端发来」的报文按真实客户端格式写进本地日志 ----
// 只在本地 stdout（/tmp/xuanagent-<节点>.log），不推到后台，避免刷后台事件。
let wireAccount = null;

function wrapAccountWire(account) {
  if (!account || wireAccount === account) return;
  wireAccount = account;
  // req* 方法在实体原型链上，逐层收集
  const keys = new Set();
  for (let obj = account; obj && obj !== Object.prototype; obj = Object.getPrototypeOf(obj)) {
    for (const k of Object.keys(obj)) keys.add(k);
  }
  for (const key of keys) {
    if (!key.startsWith('req') || typeof account[key] !== 'function') continue;
    const origin = account[key].bind(account);
    const wrapper = (...args) => {
      try {
        const text = args.map((arg) => (typeof arg === 'string' ? arg : JSON.stringify(arg))).join(' ');
        log('info', 'C->S:' + key + ' ' + text.slice(0, 400));
      } catch (error) { /* 日志不能影响发送 */ }
      return origin(...args);
    };
    try { account[key] = wrapper; } catch (error) { /* 只读时跳过 */ }
  }
}

// 打印一条上行消息（聊天/牌局等热路径，量大但排查必需）
const WIRE_S2C_KEYS = new Set([
  'onMessage', 'PlayerList', 'onRoomCommand', 'onGameCommand', 'onHallCommand',
  'onEnterRoom', 'PromptInfo', 'PromptInfo2', 'RoundScore', 'OtherInfo',
]);

function wireLogIncoming(name, args) {
  if (!WIRE_S2C_KEYS.has(name)) return;
  try {
    const first = args && args.length ? args[0] : '';
    const text = typeof first === 'string' ? first : JSON.stringify(first);
    log('info', 'S->C:' + name + ' ' + String(text).slice(0, 400));
  } catch (error) { /* 忽略 */ }
}

function onEvent(name, args) {
  wireLogIncoming(name, args);
  gameLog(name, args);
  switch (name) {
    case 'onLoginSuccessfully': {
      const account = args[0];
      if (!account) return;
      state.stage = 'hall';
      state.account = account;
      state.guuid = String(account.guuid || '');
      state.nickname = String(account.name || '');
      state.gold = Number(account.gold || 0);
      state.reloginCount = 0;
      wrapAccountWire(account);
      emit('LoginSucceeded', {
        account: cfg.account,
        entityId: account.id,
        guuid: state.guuid,
        nickname: state.nickname,
        gold: state.gold,
      });
      if (cfg.loginOnly) {
        // 玩家行由游戏服在首次登录时写入，多留几秒等它落库再退出。
        clearTimers();
        log('info', '只登录激活：登录成功，准备退出');
        later(3000, () => shutdown('login-only'));
        return;
      }
      // 真机登录后会设置一次 gps 属性，后台据此判断账号位置。
      clearTimers();
      later(1500, () => reportGps(player() || account, true));
      later(1200, () => afterLogin(player() || account));
      return;
    }
    case 'onLoginFailed': {
      const code = Number(args[0]);
      emit('LoginFailed', { account: cfg.account, code, message: errorText(code) });
      shutdown('login-failed');
      return;
    }
    case 'onLoginBaseappFailed':
    case 'onReloginBaseappFailed':
      scheduleRelogin('连接服务器失败：' + errorText(Number(args[0])));
      return;
    case 'onDisconnected':
      scheduleRelogin('连接已断开，准备重连');
      return;
    case 'onConnectionState':
      if (args[0] === false) scheduleRelogin('网络连接失败，准备重连');
      return;
    case 'onKicked':
      emit('LoginFailed', { account: cfg.account, code: Number(args[0]), message: '连接被服务端终止（可能账号在别处登录）' });
      shutdown('kicked');
      return;
    case 'AllRoomInfo': {
      let payload = args[0];
      try { payload = typeof payload === 'string' ? JSON.parse(payload) : payload; } catch (error) { return; }
      if (!payload || !Array.isArray(payload.result)) return;
      const account = player();
      if (!account || state.stage !== 'hall' || state.paused || state.stopping) return;
      const room = pickRoom(payload.result);
      if (!room) {
        // 名单里有没有「底皮合适但余额不够」的房？有的话就是缺钱，按缺钱报，别只报没空房。
        const funds = availableFunds(account).value;
        const tooPoor = (payload.result || []).some((item) => {
          const parsed = parseRoom(item);
          if (!parsed || !(parsed.id > 0)) return false;
          if (cfg.roomPi.length > 0 && !cfg.roomPi.includes(parsed.pi)) return false;
          const need = roomMinBuyin(item);
          return need > 0 && funds < need;
        });
        if (tooPoor) {
          // 传入 0 让 markFundShortage 用当前房间的最低带入兜底，避免拿第一间房的规则误导文案。
          markFundShortage(funds, 0);
          return;
        }
        const reason = cfg.roomPi.length > 0
          ? '没有 ' + cfg.roomPi.join('、') + ' 的空房，稍后重试'
          : '俱乐部暂时没有空房，稍后重试';
        emit('Waiting', { reason, clubId: cfg.clubId, retryInSeconds: Math.round(cfg.roomRetryMs / 1000) });
        return;
      }
      terminalLog('info', '选定房间 ' + room.id + '（底皮 ' + (room.pi || '-') + '，状态 ' + room.status
        + '，创建 ' + (room.createAt || '未知') + '，在座 ' + room.plays + '/' + (room.maxPlays || '?')
        + '，真人 ' + (room.humanCount >= 0 ? room.humanCount : '未知')
        + '，机器人 ' + (room.robotCount >= 0 ? room.robotCount : '未知')
        + '，目标 ' + (room.targetRobots != null ? room.targetRobots : '?') + '/' + cfg.maxRobotsPerRoom + '）');
      enterRoom(account, room);
      return;
    }
    case 'PromptInfo':
    case 'PromptInfo2': {
      onPrompt(name, args[0]);
      return;
    }
    case 'onHallCommand': {
      const code = Number(args[0]);
      const param = String(args[1] || '');
      const ok = code === 0x200 || code === 512;
      if (param.includes('club:join')) {
        if (ok) log('info', '直接加入俱乐部已受理');
        else log('warn', '直接加入俱乐部失败：' + errorText(code) + ' ' + param.slice(0, 100));
        return;
      }
      if (param.includes('查询_房间_游戏_信息') && !ok && !state.roomInfoDenied) {
        // 未开通该权限时服务端只回失败、不下发 RoomGameInfo（§2.2）。
        state.roomInfoDenied = true;
        log('warn', '查询房间信息失败：' + errorText(code) + '（账号可能未开通）');
        if (state.seated) emitTableState(seatsCurrent(), currentPhase(), 'own-hand');
      }
      return;
    }
    case 'onEnterRoom': {
      const code = Number(args[0]);
      const roomId = Number(args[1]);
      if (code === 0x200 || code === 512) {
        state.roomId = roomId || state.roomId;
        state.stage = 'room';
        state.enterOk = true;
        // 换了新房间：之前那张桌上试过的坏座作废，等座位表的计数也清零。
        state.badSeats.clear();
        state.sitRetry = 0;
        // 新房间重新开始等座位表，别把上一间的等待计时带过来。
        state.seatWaitSince = 0;
        if (state.seatWaitTimer) {
          clearTimeout(state.seatWaitTimer);
          state.seatWaitTimer = null;
        }
        state.lastTableAt = Date.now();
        log('info', '进入房间 ' + state.roomId + '，等待座位信息');
        // 座位表不一定主动下发，主动找一次空座。
        later(1500, tryTakeSeat);
      } else {
        if (Number(state.adminTargetRoomId || 0) > 0) {
          terminalLog('warn', '后台指派的目标房 ' + state.adminTargetRoomId + ' 进入失败（' + code + '），继续原自动找房流程');
          state.adminTargetRoomId = 0;
        }
        log('warn', '进入房间被拒：' + code + ' ' + errorText(code));
        state.stage = 'hall';
        state.enterOk = false;
        // 0x311：当前账号不属于这个俱乐部。俱乐部是进房硬前置，回入会流程而不是换房重试。
        if (cfg.clubId && code === 0x311) {
          state.clubJoined = false;
          emit('Waiting', { reason: '账号还没加入俱乐部，正在重新入会', clubId: cfg.clubId, retryInSeconds: 5 });
          requestJoinClub(player());
          return;
        }
        emit('Waiting', { reason: '进入房间被拒（' + code + '），稍后重新找房', retryInSeconds: Math.round(cfg.roomRetryMs / 1000) });
        later(3000, () => requestRooms(player(), '重新查询房间'));
      }
      return;
    }
    case 'onRoomCommand': {
      const code = Number(args[0]);
      const param = String(args[1] || '');
      if (param.includes('预坐_事件')) {
        clearPending();
        if (code === 0x200 || code === 512) {
          state.presitOk = true;
          state.sitRetry = 0;
          clearFundShortage();
          state.buyinTry = 0;
          // 座位号只由 PlayerList 决定，这里不再写入（预坐号可能被别人抢走/不是最终座位）。
          // 官方客户端是「预坐锁座 → 等服务端 PlayerList 确认 → 再选带入分数」。
          // 这里给服务端几百毫秒落座时间，太急会被回「请先选择带入分数」。
          later(600, () => {
            // 预坐成功只是「锁到座位」，PlayerList 里已经能看到自己（status=ready/留座），
            // 但那不代表带入了分；必须发一次带入，否则留座 15 秒到期又回到原点。
            if (!state.sitSent) sendSit(player());
          });
        } else if (code === 769 && !state.seated && String(state.lastPromptText || '').includes('选择带入')) {
          // 还没真坐下就要求选带入：说明预坐没锁住，别硬发带入，按抢座失败换座重来。
          log('warn', '未入座却被要求选带入，按预坐失败重试');
          state.presitOk = false;
          if (state.presitSeat >= 0) state.badSeats.add(state.presitSeat);
          state.presitSeat = -1;
          later(800, tryTakeSeat);
        } else if (code === 769 && (String(state.lastPromptText || '').includes('已有留座')
          || String(state.lastPromptText || '').includes('已经坐下'))) {
          // 服务端说「已有留座位置 / 玩家已经坐下」：说明这个号本来就是我们的，
          // 不该再去撞别的座位（以前会从 2 号一路撞到 8 号，把日志刷满）。
          log('info', '服务端提示已留座/已坐下（' + state.lastPromptText + '），停止预坐，按已在座处理');
          state.seatConfirmed = true;
          state.seated = true;
          state.presitOk = true;
          state.sitSent = true;
          state.badSeats.clear();

          const account = player();
          if (account) {
            // 既要真实座位号，也要确认桌面上是否有带入分（没钱就补带入）。
            account.reqPlayerList();
            later(800, () => {
              if (!state.seated) return;
              if (state.money <= 0) sendApplyBuyin(account);
            });
          }
        } else if (code === 769 && String(state.lastPromptText || '').includes('选择带入')) {
          // 座位已经预坐上了，服务端在等我们选带入分数：补一次带入，别当成抢座失败。
          log('info', '预坐已锁座，服务端要求选带入，补发带入');
          state.presitOk = true;
          state.sitRetry = 0;
          state.sitSent = false;
          const account = player();
          if (account) later(400, () => sendSit(account));
        } else if (code === 770 && looksLikeFundShortage()) {
          // 预坐就被判「带入金币不足」：服务端在这一步只看俱乐部金币，下发多少带入都没用，
          // 所以直接停手报警，等补金币（不再加码重试）。
          state.presitSeat = -1;
          state.presitOk = false;
          state.sitSent = false;
          markFundShortage(availableFunds(player()).value, currentMinBuyin());
        } else if (code === 770) {
          // 同样是 770，但服务端提示不是缺钱（例如「当前座位已有玩家」）：换下一个空座。
          log('warn', '预坐失败：770（' + (state.lastPromptText || '无提示') + '），换下一个空座');
          if (state.presitSeat >= 0) state.badSeats.add(state.presitSeat);
          state.presitSeat = -1;
          state.presitOk = false;
          later(700 + Math.round(Math.random() * 600), tryTakeSeat);
        } else {
          log('warn', '预坐失败：' + code);
          if (state.presitSeat >= 0) state.badSeats.add(state.presitSeat);
          state.presitSeat = -1;
          state.presitOk = false;
          later(700 + Math.round(Math.random() * 600), tryTakeSeat);
        }
      } else if (param.includes('坐下_事件')) {
        if (code === 0x200 || code === 512) {
          // 原房继续带入被受理；真正生效还要等新一局手牌，这里先不重复发。
          state.needBuyin = false;
          state.buyinTry = 0;
          return;
        }
        if (code === 770) {
          state.sitSent = false;
          state.presitOk = false;
          state.seatNo = -1;
          state.presitSeat = -1;
          if (!looksLikeFundShortage()) {
            // 非缺钱的 770（座位被占等）：按普通失败重来，不要报成余额不足。
            log('warn', '坐下被拒：770（' + (state.lastPromptText || '无提示') + '）');
            later(1500 + Math.round(Math.random() * 1500), tryTakeSeat);
            return;
          }
          handleSitRejected(availableFunds(player()).value, currentMinBuyin());
          return;
        }
        log('warn', '坐下被拒：' + code);
        // 769 / 301 = 服务端判「带入失败」（客户端弹「请检查俱乐部额度或积分」）：
        // 这就是额度/积分不足，直接报警停手，不再换座重试。
        if (code === 769 || code === 301) {
          state.sitSent = false;
          state.presitOk = false;
          markFundShortage(availableFunds(player()).value, state.lastSitMoney || currentMinBuyin());
          return;
        }
        state.sitSent = false;
        state.presitOk = false;
        state.seatNo = -1;
        state.presitSeat = -1;
        later(2000, tryTakeSeat);
      }
      return;
    }
    case 'PlayerList': {
      let payload = args[0];
      try { payload = typeof payload === 'string' ? JSON.parse(payload) : payload; } catch (error) { return; }
      if (payload) onPlayerList(payload);
      return;
    }
    case 'RoundScore': {
      let payload = args[0];
      try { payload = typeof payload === 'string' ? JSON.parse(payload) : payload; } catch (error) { return; }
      if (payload) onRoundScore(payload);
      return;
    }
    case '状态鸡': {
      let payload = args[0];
      try { payload = typeof payload === 'string' ? JSON.parse(payload) : payload; } catch (error) { return; }
      if (payload) onServerPlay(payload);
      return;
    }
    case 'GameWatcherListInfo': {
      // 获取_游戏内旁观_信息_命令 的回包，经 Account.onMessage 以事件名透传。
      let payload = args[0];
      try { payload = typeof payload === 'string' ? JSON.parse(payload) : payload; } catch (error) { return; }
      const list = payload && Array.isArray(payload.GameWatcherListInfo) ? payload.GameWatcherListInfo : [];
      state.spectators = list
        .filter((item) => item && (item.id !== undefined || item.name !== undefined))
        .map((item) => ({
          id: String(item.id == null ? '' : item.id),
          name: String(item.name == null ? '' : item.name),
          photo: item.photo == null ? '' : String(item.photo),
        }))
        .slice(0, 50);
      state.spectatorCount = Number(payload && payload.count) || state.spectators.length;
      if (state.roomId) {
        emitTableState(state.players.length > 0 ? seatsCurrent() : state.tableSeats, currentPhase(), 'watcher-list');
      }
      return;
    }
    case 'onAccountCommand': {
      const code = Number(args[0]);
      const param = String(args[1] || '');
      if (!param.includes('获取_游戏内旁观_信息_命令')) return;
      if (code === 0x200 || code === 512) return;
      state.spectatorDenied = true;
      log('warn', '查询观战列表失败：' + errorText(code) + '（账号可能未开通）');
      return;
    }
    case 'RoomGameInfo': {
      let payload = args[0];
      try { payload = typeof payload === 'string' ? JSON.parse(payload) : payload; } catch (error) { return; }
      if (payload) onRoomGameInfo(payload);
      return;
    }
    case 'onGameCommand': {
      clearPending();
      const code = Number(args[0]);
      const param = String(args[1] || '');
      // 预坐/坐下的回包走的是 onGameCommand（真实客户端 onRoomCommand 收 0x200 才算成功），
      // 这里也按成功码判定，否则状态机会一直以为「预坐没确认」。
      if (param.includes('预坐')) {
        if (code === 0x200 || code === 200 || code === 512) {
          state.presitOk = true;
          state.badSeats.clear();
          log('info', '预坐成功（' + code + '）');
        } else {
          log('warn', '预坐失败（' + code + '，' + (state.lastPromptText || '无提示') + '）');
          state.presitOk = false;
        }
        return;
      }
      if (param.includes('执行检查_命令')) {
        if (code === 0x200 || code === 512) {
          log('info', '配牌申请已受理');
          if (state.pairPlan) state.pairPlan.accepted = true;
          // 受理状态要马上同步到后台，否则「全桌牌」里一直显示未受理。
          emitTableState(state.players.length > 0 ? seatsCurrent() : state.tableSeats, currentPhase(), 'pair-ack');
        } else {
          log('warn', '配牌申请失败：' + errorText(code) + ' ' + param.slice(0, 100));
          if (state.pairPlan) state.pairPlan.accepted = false;
        }
        return;
      }
      log('debug', '游戏命令返回 ' + code + ' ' + param.slice(0, 120));
      return;
    }
    case 'DismissInfo':
      cancelAction();
      if (state.roomId) {
        emit('RoomClosed', { roomId: state.roomId, reason: 'dismiss' }, { roomId: state.roomId });
        resetTable('waiting', 'dismiss');
        state.roomMeta = null;
        state.roomId = 0;
        state.seated = false;
        state.seatNo = -1;
        state.presitOk = false;
        state.sitSent = false;
        state.enterOk = false;
        state.reinstateAt = 0;
        state.stage = 'hall';
        later(3000, () => requestRooms(player(), '房间已解散，重新找房'));
      }
      return;
    case 'onLeaveRoom':
      cancelAction();
      if (state.roomId) {
        emit('RoomLeft', { roomId: state.roomId, reason: 'server' }, { roomId: state.roomId });
        resetTable('waiting', 'room-left');
        state.roomMeta = null;
        state.roomId = 0;
      }
      state.seated = false;
      state.seatNo = -1;
      state.presitOk = false;
      state.sitSent = false;
      state.enterOk = false;
      state.reinstateAt = 0;
      state.stage = 'hall';
      if (!state.paused && !state.stopping) later(3000, () => requestRooms(player(), '已离开房间，重新找房'));
      return;
    default:
      return;
  }
}

const rawFire = KBEngine.Event.fire.bind(KBEngine.Event);
KBEngine.Event.fire = function (name, ...rest) {
  try {
    onEvent(name, rest);
  } catch (error) {
    log('error', '事件处理异常 ' + name + '：' + (error && error.message));
  }
  return rawFire(name, ...rest);
};

function afterLogin(account) {
  if (!account || state.stopping || state.paused) return;
  state.guuid = String(account.guuid || '');
  state.gold = Number(account.gold || 0);
  state.stage = 'hall';
  // 俱乐部是进房硬前置：不在俱乐部就先入会，进房请求前面还会再校验一次。
  if (cfg.clubId && !clubJoined(account)) {
    state.clubJoined = false;
    requestJoinClub(account);
    return;
  }
  state.clubJoined = true;
  if (state.pendingRoomChange) {
    const inRound = state.seated && state.roomRound > 0 && state.settledRound !== state.roomRound;
    if (!inRound) {
      applyPendingRoomChange('resumed');
      return;
    }
  }
  if (cfg.resumeRoomId > 0) {
    // 切换 Worker / 重启终端后优先回原房：服务端如果还留着座位，进房就能直接继续打。
    log('info', '尝试回到上次所在的房间 ' + cfg.resumeRoomId);
    enterRoom(account, { id: cfg.resumeRoomId, maxPlays: 0, pi: '', status: '', raw: null });
    return;
  }
  requestRooms(account, '正在查询俱乐部房间');
}

// ---- 控制 ----

// 排空：后台按周计划让出 Worker 时下发。手里有没结算的牌局就打完再走，
// 否则立刻退出；后台要等客户端真正离房（RoomLeft）才收回节点上的位置。
function drainNow(reason) {
  if (state.stopping) return;
  state.draining = true;
  const inRound = state.seated && state.roomRound > 0 && state.settledRound !== state.roomRound;
  if (inRound) {
    terminalLog('info', '收到排空指令，第 ' + state.roomRound + ' 局打完后退出');
    return;
  }
  shutdown(reason);
}

function shutdown(reason) {
  if (state.stopping) return;
  state.stopping = true;
  cancelAction();
  clearTimers();
  const account = player();
  try {
    if (account && state.seated) {
      account.reqRoomCommand(JSON.stringify({ header: '起立_事件' }), '起立_事件');
    }
    if (account && state.roomId) account.reqLeaveRoom();
    if (state.roomId) emit('RoomLeft', { reason, roomId: state.roomId });
    state.roomId = 0;
  } catch (error) {
    log('warn', '退出前清理失败：' + error.message);
  }
  later(800, () => {
    try { KBEngine.Event.fire('logout'); } catch (error) { /* 已断开时忽略 */ }
    emit('LogoutSucceeded', { account: cfg.account, reason });
    later(300, () => process.exit(0));
  });
}

// 启动先清掉上一轮留下的配牌占位（3 分钟前的），避免名额被死文件占住。
cleanPairSlots();

readline.createInterface({ input: process.stdin }).on('line', (line) => {
  const text = line.trim();
  if (!text) return;
  let command;
  try { command = JSON.parse(text); } catch (error) { return; }
  switch (command.cmd) {
    case 'stop':
      shutdown('stop');
      return;
    case 'drain':
      drainNow('drain');
      return;
    case 'redirect':
      queueRoomRedirect(command);
      return;
    case 'pause':
      state.paused = true;
      cancelAction();
      clearTimers();
      if (state.seated) leaveRoom('pause');
      else if (state.roomId) leaveRoom('pause');
      return;
    case 'resume':
      if (!state.paused) return;
      state.paused = false;
      later(1000, () => afterLogin(player()));
      return;
    case 'config':
      applyConfig(command);
      return;
    default:
      return;
  }
});

process.on('SIGTERM', () => shutdown('sigterm'));
process.on('SIGINT', () => shutdown('sigint'));

// 激进程度：默认按账号稳定散开，避免 18 台全是同一档；需要统一时在 policy.env 写数字。
function policyAggression() {
  const raw = String(env('XUAN_POLICY_AGGRESSION', 'auto')).trim().toLowerCase();
  if (raw && raw !== 'auto') return Number(raw);
  let hash = 0;
  for (const ch of String(cfg.account || '')) hash = ((hash * 31) + ch.charCodeAt(0)) | 0;
  return Math.round((0.35 + (Math.abs(hash) % 55) / 100) * 100) / 100;
}

policy.loadEnvFile(path.join(__dirname, 'policy.env'));
policy.init({
  mode: env('XUAN_POLICY_MODE', 'off'),
  persona: Number(env('XUAN_POLICY_PERSONA', '1')),
  personality: env('XUAN_POLICY_PERSONALITY', ''),
  weakBetMinFen: Number(env('XUAN_POLICY_WEAK_BET_MIN_FEN', '7')),
  counterRaise: env('XUAN_POLICY_COUNTER_RAISE', '1') !== '0',
  counterSmallUnits: Number(env('XUAN_POLICY_COUNTER_SMALL_UNITS', '1.5')),
  counterMinTier: Number(env('XUAN_POLICY_COUNTER_MIN_TIER', '11')),
  mainShoveChance: Number(env('XUAN_POLICY_MAIN_SHOVE_CHANCE', '0.10')),
  callGate: env('XUAN_POLICY_CALL_GATE', '1') !== '0',
  callGateUnits: Number(env('XUAN_POLICY_CALL_GATE_UNITS', '1.5')),
  callGateStackRatio: Number(env('XUAN_POLICY_CALL_GATE_STACK_RATIO', '0.5')),
  gambleMinUnits: Number(env('XUAN_POLICY_GAMBLE_MIN_UNITS', '3')),
  gambleMaxStackRatio: Number(env('XUAN_POLICY_GAMBLE_MAX_STACK_RATIO', '0.35')),
  gambleChance: Number(env('XUAN_POLICY_GAMBLE_CHANCE', '0.20')),
  mangoEnabled: env('XUAN_POLICY_MANGO_ENABLED', '1') !== '0',
  mangoBase: Number(env('XUAN_POLICY_MANGO_BASE', '1000')),
  mangoMainMultiplier: Number(env('XUAN_POLICY_MANGO_MAIN_MULTIPLIER', '1.5')),
  mangoXiuBase: Number(env('XUAN_POLICY_MANGO_XIU_BASE', '320')),
  mangoCouBase: Number(env('XUAN_POLICY_MANGO_COU_BASE', '240')),
  mangoTrashLimit: Number(env('XUAN_POLICY_MANGO_TRASH_LIMIT', '320')),
  mangoTrashStackMax: Number(env('XUAN_POLICY_MANGO_TRASH_STACK_MAX', '600')),
  aggression: policyAggression(),
  // 模型路径：环境变量优先；否则读客户端目录下的 `.model` 文件（写文件名即可）。
  // 用文件是为了后端自己拉起的 agent 也能用 v7，不用改启动命令。
  modelPath: env('XUAN_POLICY_MODEL_PATH', '') || readModelHint(),
  modelUrl: env('XUAN_POLICY_MODEL_URL', ''),
  modelSha256: env('XUAN_POLICY_MODEL_SHA256', ''),
  logger: (level, message) => terminalLog(level, message),
});

log('info', '同桌机器人上限 ' + cfg.maxRobotsPerRoom + '（只计机器人账号、不计真人；每桌预留空位 ' + cfg.humanSeatReserve
  + '，空桌种子 ' + cfg.emptySeedMaxRobots + '；超出按公式换房），机器人账号清单 ' + robotGuuidSet().size + ' 个');
log('info', '客户端启动 ' + cfg.account + ' @ ' + cfg.host + ':' + cfg.port + (cfg.wss ? ' (wss 代理)' : ' (ws 直连)')
  + (PAIR_CLICKS.has(cfg.pairClick) ? '，配牌 click=' + cfg.pairClick : '，未申请配牌')
  + (cfg.roomPi.length > 0 ? '，只进 ' + cfg.roomPi.join('、') : '，不限底皮')
  + '，' + profitText() + '，GPS ' + currentGps());
fireLogin('login');

// 心跳：游戏客户端本身每 2 秒发一次，长期不发会被服务端踢下线。
setInterval(() => {
  if (state.stopping) return;
  const account = player();
  if (account && state.guuid) {
    try { account.reqHeart('heart'); } catch (error) { /* 断线时忽略 */ }
  }
}, 2000);

// 补分泵：留座/桌面没钱时每 3 秒推一次补分，避免“一直留座不补分、等倒计时换人”。
setInterval(() => {
  if (state.stopping || state.paused) return;
  if (!state.needBuyin) return;
  if (state.stage !== 'room' || !state.roomId) return;
  // 不只看“输到 0”：桌面分不够下一次带入（例如只剩 2 分、底皮 1/3）也要补，
  // 否则会一直留座等房间倒计时（客服 2026-12-10）。
  const minPump = currentMinBuyin();
  const needPump = Number(state.money) <= 0
    || (minPump > 0 && Number(state.money) < minPump);
  if (!needPump) return;
  tryBuyin('pump');
}, 3000);

// 兜底：轮到我 3 秒还没发动作（卡在某个守卫/异常里），强制过牌，
// 宁可这一手过掉，也不要让整桌陪着等 15 秒倒计时。
setInterval(() => {
  if (!state.pendingActionAt) return;
  if (state.stopping || state.paused) return;
  // 已经排了出牌定时器就等它，别在延迟期间抢先过牌。
  if (state.actionTimer) return;
  if (Date.now() - state.pendingActionAt < 9500) return;
  state.pendingActionAt = 0;
  const account = player();
  if (!account) return;
  const phaseText = String(state.stateText || '');
  const watchdogTurnKey = state.turnKey || ('watchdog:' + state.roomId + ':' + state.roomRound + ':' + state.captureId);
  if (isRemoteDecisionMode()) {
    // 远程模式最后一道兜底也必须走“本地保命兜底”，并取消在途请求、记录 fallback 审计（不可当作服务final）。
    if (state.actedTurnKey === watchdogTurnKey) return;
    const showPhase = (phaseText.includes('看牌') || phaseText.includes('扯牌') || phaseText.includes('分牌')) && state.hand.length >= 4;
    const roleForWatchdog = showPhase ? '扯牌' : String(state.role || '丢休敲大跟不');
    const pendingAudit = (remotePending && remotePending.turnKey === watchdogTurnKey) ? remotePending.audit
      : ((lastRemoteAudit && lastRemoteAudit.turnKey === watchdogTurnKey) ? lastRemoteAudit.audit : null);
    const auditForWatchdog = pendingAudit || newRemoteAudit(watchdogTurnKey, null, monoMs(), monoMs());
    terminalLog('warn', showPhase ? '分牌 9.5 秒没推进，改本地保命兜底' : '轮到我 9.5 秒还没出牌，改本地保命兜底');
    emergencyFallbackDecision(account, roleForWatchdog, state.captureId, watchdogTurnKey, 'watchdog_9_5s', auditForWatchdog, showPhase);
    return;
  }
  // 本地模式保持原逻辑：分牌（看牌/扯牌）阶段服务端不接受过牌，重发 reqShow。
  if ((phaseText.includes('看牌') || phaseText.includes('扯牌')) && state.hand.length >= 4) {
    terminalLog('warn', '分牌 9.5 秒没推进，重发 reqShow（手牌 ' + JSON.stringify(state.hand) + '）');
    try { submitAction(account, safeDecide(strategyContext('扯牌')), state.captureId, '扯牌'); } catch (error) { /* 忽略 */ }
    return;
  }
  terminalLog('warn', '轮到我 9.5 秒还没出牌，兜底决策');
  state.pendingActionAt = 0;
  try {
    const ctx = strategyContext(String(state.role || '丢休敲大跟不'));
    submitAction(account, safeDecide(ctx), state.captureId, ctx.role);
  } catch (error) {
    try { account.reqPass(String(state.captureId)); } catch (passError) { /* 断线忽略 */ }
  }
}, 1000);

// 查某个座位的最新状态（对应真实客户端里别人的 PlayerCtl 对象）。
function seatView(seatNo) {
  return state.seatViews[Number(seatNo) || 0] || null;
}

// 房间兜底：在房里但很久没有任何牌局动静（房间已经散了、服务端没推关闭），主动离房重进。
setInterval(() => {
  if (state.stopping || state.paused) return;
  if (state.stage !== 'room' || !state.roomId || state.seated === false) {
    // 不在房里就不需要兜底
    if (state.stage !== 'room') return;
  }
  if (!state.lastTableAt) return; // 刚进房还没收到座位表，先不算
  const idle = Date.now() - state.lastTableAt;
  if (idle < 300000) return; // 5 分钟
  terminalLog('warn', '房间 ' + state.roomId + ' 已经 ' + Math.round(idle / 60000) + ' 分钟没有任何牌局动静，主动离房重进');
  state.badSeats.clear();
  state.stayBuyinCount = 0;
  leaveRoom('room-idle');
  emit('Waiting', { reason: '房间长时间无动静，重新找房', retryInSeconds: Math.round(cfg.roomRetryMs / 1000) });
  later(1500, () => requestRooms(player(), '房间无动静重进'));
}, 30000);

// GPS 续报：真机客户端也是登录后每分钟重发一次。
setInterval(() => {
  if (state.stopping) return;
  const account = player();
  if (account && state.guuid) reportGps(account, false);
}, 60000);
