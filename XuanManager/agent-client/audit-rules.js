// 规则冲突审计：检查同一局面下，规则是否互相矛盾、是否出现明显不合理动作
const strategy = require('./strategy');
const policy = require('./policy');
const path = require('path');
policy.init({mode:'amount',persona:1,weakBetMinFen:7,modelPath:require('path').join(__dirname,'models','human_policy_v7.json'),
  logger:()=>{},counterRaise:true,counterSmallUnits:1.5,counterMinTier:11,mainShoveChance:0.1,callGate:true,
  callGateUnits:1.5,callGateStackRatio:0.5,gambleMinUnits:3,gambleMaxStackRatio:0.35,gambleChance:0.2,
  mangoEnabled:true,mangoBase:1000,mangoMainMultiplier:1.5,mangoXiuBase:320,mangoCouBase:240,
  mangoTrashLimit:320,mangoTrashStackMax:600,aggression:0.5});

const issues = {};
function flag(kind, detail, ctx, r) {
  issues[kind] = issues[kind] || [];
  if (issues[kind].length < 5) {
    issues[kind].push({detail, action:r&&r.action, amount:r&&r.amount,
      hand: (ctx.hand||[]).map(c=>c.join(':')).join(' '), call: ctx.genScore, money: ctx.money,
      grade: strategy.handGrade(ctx.hand).name, note: (r&&r.reason||'').slice(-40)});
  }
}

let seed = 777;
const rnd = () => { seed = (seed * 1103515245 + 12345) & 0x7fffffff; return seed / 0x7fffffff; };
const pick = (a) => a[Math.floor(rnd()*a.length)];
function randHand(n){ const used={}, out=[]; while(out.length<n){ const s=Math.floor(rnd()*4), v=1+Math.floor(rnd()*13); const k=s+':'+v; if(used[k])continue; used[k]=1; out.push([s,v]); } return out; }

const N = Number(process.env.N || 30000);
for (let i=0;i<N;i++){
  const hc = pick([2,2,2,3,3,4,4]);
  const hand = randHand(hc);
  const unit = pick([1,20,20,50]);
  const players = pick([2,2,3,4,5]);
  const money = Math.max(unit*2, Math.round(rnd()*80)*unit);
  const myBet = Math.round(rnd()*15)*unit;
  const call = pick([0,0,unit,unit*2,unit*5,unit*10,unit*30]);
  const table = [];
  const others = Math.min(players-1, 3);
  for (let j=0;j<others;j++){ if(rnd()<0.45) continue; table.push({seat:j+1, cards:randHand(Math.min(hc,2)), bet:Math.round(rnd()*8)*unit, money}); }
  const ctx = {hand, handCount:hc, role:pick(['丢休敲大不不','丢休敲大跟滚','丢不敲大跟滚','丢不敲不不不','丢休敲不不不','丢不敲不跟不']),
    weakBetMinFen:7, roomSetting:'底皮'+unit+'/'+unit*2, money, minBuyin:unit*10,
    playersStart:players, playersLeft:players, foldsSoFar:0, roundActs:Math.round(rnd()*players),
    ownActionCount:Math.round(rnd()*2), ownLastAction:pick(['none','大','敲','跟']),
    seat:1, roundNumber:10, hour:12, weekday:4, isBanker:0, intent:'neutral',
    genScore:call, tableBet:myBet+call, myBet, beicount:myBet+call,
    mangAmount:Math.round(rnd()*30)*unit, mangTimes:Math.round(rnd()*2),
    minOppMoney:money, raiserMoney:money, raiserRaises:Math.round(rnd()*3),
    betUnits:[call||unit,(call||unit)*2], beiShuMax:call, table};
  let r;
  try { r = policy.decide(ctx, strategy.decide(ctx)); } catch(e){ flag('抛异常', e.message, ctx); continue; }
  const grade = strategy.handGrade(hand).grade;

  // ① 散牌却发招/跟（除高芒果例外）
  const highMango = Number(ctx.mangAmount)>0 && Number(ctx.mangAmount) >= 0.5*money;
  const hasMain0 = hand.some(c=>[2,8,12].includes(c[1]) && !(Number(c[1])===2 && (Number(c[0])===1 || Number(c[0])===3)));
  // 与 policy 一致：拆牌后两门都 ≥7 就不算散牌
  let thick0 = false;
  if (hc >= 4) { const sp=strategy.chooseSplit(hand,{},table); const cs=sp.cards||[]; if (cs.length>=4) thick0 = Math.min(strategy.pairFen(cs[0],cs[1],{}),strategy.pairFen(cs[2],cs[3],{})) >= 7; }
  // 与 policy 一致：按实际点数判断是否真散牌
  //   带主：两张 ≥4 点就不算散牌（8♣6♥ 4 点，第四张能裂变地杠）
  //   无主：两张 ≥6 点就不算散牌（6♦J♠ 7 点）
  // （客服 2026-12-11：这些牌被判散牌一路休，反馈「改了无数次没根治」）
  let realPt0 = 0;
  if (hc === 2) realPt0 = Math.floor(strategy.pairFen(hand[0],hand[1],{}));
  else { for (let a=0;a<hand.length;a++) for (let b=a+1;b<hand.length;b++) realPt0 = Math.max(realPt0, Math.floor(strategy.pairFen(hand[a],hand[b],{}))); }
  const scatterFloor0 = hasMain0 ? 4 : 6;
  const trueScatter0 = realPt0 < scatterFloor0;
  if (grade<=2 && trueScatter0 && !hasMain0 && !thick0 && (r.action==='da'||r.action==='gen') && !highMango) flag('散牌发招/跟', 'grade2 仍在买牌', ctx, r);
  // ② 带主却弃（三种合法例外之外）
  const hasMain = hand.some(c=>[2,8,12].includes(c[1]) && !(Number(c[1])===2 && (Number(c[0])===1 || Number(c[0])===3)));
  if (hasMain && r.action==='diu' && call>0) {
    const sp = strategy.chooseSplit(hand,{},table); const cs=sp.cards||[];
    const dead4 = hc>=4 && cs.length>=4 && Math.max(strategy.pairFen(cs[0],cs[1],{}),strategy.pairFen(cs[2],cs[3],{}))<=7;
    let cands3 = 0;
    if (hc===3) { for (let a=0;a<3;a++) for (let b=a+1;b<3;b++) cands3 = Math.max(cands3, strategy.pairFen(hand[a],hand[b],{})); }
    const dead3 = hc===3 && cands3<=7;
    // 三张 8 点档（<9）：带主也不该被「带主不弃」保护（前3张只有8点，第4张凑对子是运气）
    const dead3b = hc===3 && cands3 < 9;
    // 两张超烂（≤4 点）：主牌救不回来，弃是对的
    // （客服 2026-12-11：德高 8♦4♦ 2 点，被反 720/1440 还在跟）
    let cands2 = 0;
    if (hc<=2) { for (let a=0;a<hand.length;a++) for (let b=a+1;b<hand.length;b++) cands2 = Math.max(cands2, strategy.pairFen(hand[a],hand[b],{})); }
    const dead2 = hc<=2 && cands2<=4;
    const vis10 = Math.max(0,...table.map(t=>{const c=(t.cards||[]);return c.length>=2?strategy.pairFen(c[c.length-2],c[c.length-1],{}):0}));
    // 跟不起又没有「敲」时，弃是唯一可行动作，不算问题
    const rf = strategy.parseRole(ctx.role);
    const canAct = (call <= money && rf.gen) || (rf.qiao && call > money);
    if (!dead4 && !dead3 && !dead3b && !dead2 && !(vis10>=10) && canAct) flag('带主弃牌', 'hasMain 仍弃', ctx, r);
  }
  // ③ 跟注 0 却敲/跟
  const g0 = strategy.handGrade(hand).grade;
  const tier0 = (function(){ let m=0; for(let a=0;a<hand.length;a++)for(let b=a+1;b<hand.length;b++) m=Math.max(m, strategy.pairFen(hand[a],hand[b],{})); return m; })();
  // 高芒果（≥ 自己余额或 ≥ 全部筹码）时抢芒果全下是允许的
  // （policy 里 `芒果大于余额，全下抢` 这条）
  // 芒果接近余额（≥60% 余额）也算允许——policy 里「散牌芒果接近余额，偶尔抢」
  const mang0 = Number(ctx.mangAmount) || 0;
  const mangGrab0 = mang0 > 0 && (mang0 > money || (money > 0 && mang0 >= 0.6 * money));
  // 余额极小（≤ 2 个底皮）时全下等于象征性投入，不算问题
  const tinyStack = money > 0 && money <= 2 * unit;
  if (call===0 && (r.action==='qiao'||r.action==='gen') && ctx.tableBet<=myBet
      && g0 < 6 && tier0 < 8 && !mangGrab0 && !tinyStack) {
    flag('无注却跟/敲', 'call=0', ctx, r);
  }
  // ④ 加注超余额
  if (r.action==='da' && Number(r.amount) > myBet+money) flag('加注超余额', 'amount>stack', ctx, r);
  // ⑤ 四张死牌却敲/大
  if ((r.action==='qiao'||r.action==='da') && hc>=4) {
    const sp = strategy.chooseSplit(hand,{},table); const cs=sp.cards||[];
    if (cs.length>=4 && Math.max(strategy.pairFen(cs[0],cs[1],{}),strategy.pairFen(cs[2],cs[3],{}))<=7 && !hasMain) flag('死牌敲/大', 'dead4 仍加注', ctx, r);
  }
  // ⑥ 最后说话（roundActs 够）且点力≥5 却休
  //    但三张阶段「没成型（最好 <8 点）」时休是对的——前 3 张就该定型，
  //    7 点以下凑第 4 张是运气，不该强推发招。
  //    （客服 2026-12-11：德高 J♠5♠2♥ 7 点、天哥 J♠4♣2♦ 6 点都在发招）
  const roleFlags = strategy.parseRole(ctx.role);
  // 两张阶段组合 <6 点时休也是对的（10♦2♥=2 这种）
  let flatTwo = false;
  if (hc <= 2 && hand.length === 2) {
    flatTwo = Math.floor(strategy.pairFen(hand[0],hand[1],{})) < 6;
  }
  let flatThree = false;
  if (hc === 3) {
    let b3 = 0;
    for (let a=0;a<hand.length;a++) for (let b=a+1;b<hand.length;b++)
      b3 = Math.max(b3, strategy.pairFen(hand[a],hand[b],{}));
    // 双刀（2+Q）虽然第四张容易裂变成杠，但三张时只有 4 点，
    // 按客服口径「前 3 张就该看出牌不行」，仍算没成型。
    flatThree = Math.floor(b3) < 8;
  }
  if (ctx.roundActs >= players-1 && call===0 && strategy.handGrade(hand).grade>=4
      && roleFlags.da && r.action==='xiu' && !flatThree && !flatTwo) flag('最后说话却休', 'lastToAct xiu', ctx, r);
}
console.log('审计样本', N);
const keys = Object.keys(issues);
if (!keys.length) console.log('未发现问题');
else { for (const k of keys) { console.log('\n【'+k+'】 '+issues[k].length+(issues[k].length>=5?'+':'')); issues[k].forEach(x=>console.log('   ', JSON.stringify(x))); } }
