#!/usr/bin/env node
'use strict';
// 全量回归：覆盖 2026-12-08 ~ 12-12 全部历史案例
// 三层验证：
//   ① 牌面 → 牌型判定（37 种牌型，必须 100% 正确）
//   ② 拆牌不破坏成型牌（5 条客观规则）
//   ③ 117 个历史案例 × 4 种情境的内部一致性（无异常、无超余额）
//   ④ 30 个关键决策场景（期望行为）
// 用法：node regress-all.js
const path=require('path');
const strategy=require('./strategy');
const policy=require('./policy');
policy.init({mode:'amount',persona:1,weakBetMinFen:7,modelPath:path.join(__dirname,'models/human_policy_v7.json'),logger:()=>{},counterRaise:true,counterSmallUnits:1.5,counterMinTier:11,mainShoveChance:0.1,callGate:true,callGateUnits:1.5,callGateStackRatio:0.5,gambleMinUnits:3,gambleMaxStackRatio:0.35,gambleChance:0.2,mangoEnabled:true,mangoBase:1000,mangoMainMultiplier:1.5,mangoXiuBase:320,mangoCouBase:240,mangoTrashLimit:320,mangoTrashStackMax:600,aggression:0.5});

let totalFail=0;
function section(title){ console.log('\n=== '+title+' ==='); }
function report(name,pass,fail,details){
  console.log('  '+name+': '+pass+'/'+(pass+fail)+(fail===0?' ✓':' ✗'));
  if(details&&details.length) details.slice(0,10).forEach(d=>console.log('    ✗ '+d));
  totalFail+=fail;
}

// ── ① 牌型表（来自 服务器文档整理/牌型.txt）
section('① 牌面 → 牌型判定（37 种）');
const TYPES=[
  ['丁皇',[4,1],[2,3],21],['天对',[2,12],[0,12],20],['地对',[2,2],[0,2],19],
  ['人对',[2,8],[0,8],18],['和对',[2,4],[0,4],17],['梅十对',[3,10],[1,10],16],
  ['板凳对',[3,4],[1,4],16],['长三对',[3,6],[1,6],16],['虎头对',[3,11],[1,11],15],
  ['苕十对',[2,10],[0,10],15],['猫猫对',[2,6],[0,6],15],['膏药对',[2,7],[0,7],15],
  ['黑九对',[3,9],[1,9],14],['黑八对',[3,8],[1,8],14],['黑七对',[3,7],[1,7],14],
  ['黑五对',[3,5],[1,5],14],
  ['天九王',[2,12],[3,9],13],['天九王黑Q',[3,12],[3,9],13],['天九王方片9',[2,12],[0,9],13],
  ['地九王',[0,2],[3,9],12],['地九王黑2',[3,2],[1,9],12],
  ['天杠',[2,12],[3,8],11],['天杠黑Q',[3,12],[2,8],11],['天杠黑Q黑8',[1,12],[1,8],11],
  ['地杠',[0,2],[3,8],10],['地杠红2',[2,2],[3,8],10],['地杠黑2',[3,2],[2,8],10],
  ['天关九',[2,12],[1,7],9],['地关九',[2,2],[3,7],9],
  ['灯笼九',[0,8],[3,11],9],['和五九',[0,4],[1,5],9],['梅十九',[3,10],[3,9],9],
  ['板五九',[3,4],[3,5],9],['丁长九',[3,6],[2,3],9],['乌龙九',[3,11],[3,8],9],
  ['茄十九',[2,10],[3,9],9],['丁猫九',[2,6],[2,3],9],
];
let p1=0,f1=0; const d1=[];
for(const [n,a,b,e] of TYPES){
  const f=Math.floor(strategy.pairFen(a,b,{}));
  if(f===e) p1++; else {f1++; d1.push(n+' '+strategy.pairName(a,b,{})+' got '+f+' expect '+e);}
}
report('牌型表',p1,f1,d1);

// ── ② 拆牌规则
section('② 拆牌不破坏成型牌');
const SPLITS=[
  ['天杠11优先地杠10',[[2,6],[2,12],[2,8],[2,2]],[],11],
  ['对子≥14不拆',[[3,10],[3,5],[1,10],[1,7]],[],16],
  ['对面成对扯尾子大',[[3,7],[0,8],[0,2],[3,9]],[{cards:[[3,5],[1,5]]}],9],
  ['地杠10不拆6/5',[[2,3],[2,2],[3,8],[2,8]],[],10],
  ['天九王不拆',[[1,9],[1,7],[2,12],[2,6]],[{cards:[[1,8],[2,8]]}],13],
  ['豆豆vs天九王13扯尾大',[[2,7],[3,4],[0,2],[2,8]],[{cards:[[1,6],[3,8]]},{cards:[[0,12],[3,9]]}],6],
  ['洛子霜vs地九王12扯8/8',[[0,10],[0,6],[2,12],[0,8]],[{cards:[[1,6],[0,2]]},{cards:[[3,9],[2,12]]}],8],
  ['豆豆打鸡但对家天关九该扯7/7',[[2,6],[2,12],[1,5],[3,11]],[{cards:[[2,7],[2,12]]},{cards:[[2,8],[3,9]]}],7],
  ['洛子霜对家买出8该扯6/3',[[1,6],[2,2],[1,7],[1,4]],[{cards:[[2,4],[2,8]]}],6],
  ['不羁的风对双花十该扯9/5',[[0,12],[3,4],[3,7],[3,11]],[{cards:[[2,10],[3,10]]}],9],
  ['清欢对可见3点该扯5/5(包牌)',[[2,7],[1,5],[3,10],[1,8]],[{cards:[[3,7],[4,1]]}],5],
  ['清欢对地九王12也扯5/5',[[2,7],[1,5],[3,10],[1,8]],[{cards:[[1,9],[0,2]]}],5],
  ['清欢对单张9也该扯5/5',[[2,7],[1,5],[3,10],[1,8]],[{cards:[[1,9]]}],5],
];
let p2=0,f2=0; const d2=[];
for(const [n,h,t,expectHi] of SPLITS){
  const sp=strategy.chooseSplit(h,{},t);
  const c=sp.cards;
  const hi=Math.floor(Math.max(strategy.pairFen(c[0],c[1],{}),strategy.pairFen(c[2],c[3],{})));
  if(hi===expectHi) p2++; else {f2++; d2.push(n+' got '+hi+' expect '+expectHi);}
}
report('拆牌',p2,f2,d2);

// ── ③ 117 个历史案例 × 4 情境一致性
section('③ 历史案例内部一致性（117 例 × 4 情境）');
let HIST=[]; try{HIST=require('./regress-cases.json');}catch(e){}
if(!HIST.length){ console.log('  (跳过：regress-cases.json 不存在)'); }
else{
  let p3=0,f3=0; const d3=[];
  for(const c of HIST){
    for(const [sn,call,money,myBet] of [['先手',0,3000,0],['被跟200',200,3000,0],['被反2000',2000,3000,1000],['余额紧',200,300,0]]){
      try{
        const ctx={hand:c.c,handCount:c.c.length,role:'丢休敲大跟滚',weakBetMinFen:7,roomSetting:'底皮20/40',money,minBuyin:200,playersStart:4,playersLeft:4,foldsSoFar:0,roundActs:3,ownActionCount:2,ownLastAction:'大',seat:1,roundNumber:1,hour:22,weekday:5,isBanker:0,intent:'neutral',genScore:call,tableBet:call,myBet:myBet||0,beicount:call,mangAmount:200,mangTimes:1,minOppMoney:3000,raiserMoney:3000,raiserRaises:1,beiShuMax:call,betUnits:[20,40],table:[]};
        const r=policy.decide(ctx,strategy.decide(ctx));
        if(r.action==='da' && Number(r.amount)>money+myBet){f3++;d3.push('#'+c.n+' '+sn+' 加注超余额');}
        else if(r.action==='gen' && call>money+myBet){f3++;d3.push('#'+c.n+' '+sn+' 跟注超余额');}
        else p3++;
      }catch(e){f3++;d3.push('#'+c.n+' '+sn+' 异常 '+e.message);}
    }
  }
  report('一致性',p3,f3,d3);
}

// ── ④ 关键决策场景
section('④ 关键决策场景（期望行为）');
const U=20;
function dec(h,call,money,myBet,role,table,mang){
  const ctx={hand:h,handCount:h.length,role:role||'丢休敲大跟滚',weakBetMinFen:7,roomSetting:'底皮20/40',money,minBuyin:200,playersStart:3,playersLeft:3,foldsSoFar:0,roundActs:3,ownActionCount:2,ownLastAction:'大',seat:1,roundNumber:1,hour:22,weekday:5,isBanker:0,intent:'neutral',genScore:call,tableBet:call,myBet:myBet||0,beicount:call,mangAmount:mang||200,mangTimes:1,minOppMoney:3000,raiserMoney:3000,raiserRaises:1,beiShuMax:call,betUnits:[20,40],table:table||[]};
  const cc={};for(let i=0;i<30;i++){const x=policy.decide(ctx,strategy.decide(ctx));cc[x.action]=(cc[x.action]||0)+1}
  return cc;
}
const SCEN=[
  ['161 对子明牌被连加认亏', dec([[3,11],[1,11],[3,8],[3,4]],640,3100,320,'丢休敲大跟滚',[{cards:[[0,12],[2,12]]}]),'fold'],
  ['162 对面明牌大过所有组合', dec([[3,10],[0,7],[2,10],[1,8]],640,1100,0,'丢休敲大跟滚',[{cards:[[2,2],[1,9]]}]),'fold'],
  ['163 头尾都厚两门≥8', dec([[0,8],[1,8],[3,8],[2,8]],640,3000,0),'play'],
  ['166 成型头板五九', dec([[3,4],[3,5],[2,6],[1,8]],200,3000,0),'play'],
  ['167 三张定型外面压过', dec([[3,10],[0,7],[2,10]],640,1100,0,'丢休敲大跟滚',[{cards:[[2,2],[1,9]]}]),'fold'],
  ['169 两张组合不出成型牌', dec([[0,2],[3,10]],0,3000,0),'fold'],
  ['170 两门都不大不跟大注', dec([[1,4],[0,7],[3,8],[0,10]],640,6280,0),'fold'],
  ['175 尾门1点不跟大注', dec([[0,4],[3,11],[2,7],[2,8]],960,3000,0),'fold'],
  ['176 两张没成型不给芒果全下', dec([[0,12],[1,5]],400,720,0,null,1966),'fold'],
  ['178 弱牌不享六倍连贯', dec([[3,7],[0,7],[1,8],[1,9]],280,600,120),'fold'],
  ['179 尾门必输到640就停', dec([[1,8],[1,4],[2,4],[1,5]],640,1040,320),'fold'],
  ['181 板五九9/3跟640', dec([[3,6],[1,7],[3,4],[3,5]],640,320,320),'fold'],
  ['182 整体太弱不跟大注', dec([[3,6],[0,8],[3,5]],800,1900,200),'fold'],
  ['184 天九王判强牌', dec([[2,12],[3,9],[3,10],[3,6]],100,100,0,'丢休敲大跟滚',null,160),'play'],
  ['185 天杠11不拆成地杠10', dec([[2,6],[2,12],[2,8],[2,2]],640,1900,0),'play'],
  ['186 三张没成型不享翻倍', dec([[0,4],[3,9],[3,6],[3,7]],320,1260,160),'fold'],
  ['189 三张判级取最佳组合', dec([[3,4],[0,8],[2,12]],0,3000,0,'丢休敲大不不'),'play'],
  ['190 烂牌翻倍80%丢', dec([[1,5],[2,6],[3,10],[1,8]],640,3100,320),'fold'],
  ['191 对面成型我们没成型', dec([[2,2],[1,5],[1,7],[3,11]],2240,1120,1120,'丢休敲大跟滚',[{cards:[[0,12],[2,12]]}]),'fold'],
  ['192 黑Q+8天杠11', dec([[2,8],[3,8],[3,12]],0,2180,0,'丢休敲大不不'),'play'],
  ['194 天杠11vs地九王全下', dec([[3,8],[3,10],[3,6],[3,12]],1200,1540,600,'丢不敲不不不',[{cards:[[3,9],[2,2]]}]),'play'],
  ['195 余额0对面成型认亏', dec([[0,4],[0,6],[2,8],[0,10]],2880,0,160,'丢休敲大跟滚',[{cards:[[3,12],[0,8]]},{cards:[[3,9],[2,2]]}]),'fold'],
  ['196 三张没成型不跟大注', dec([[3,6],[3,7],[2,8]],720,2000,360),'fold'],
  ['197 两张超烂不跟大注', dec([[0,8],[0,4]],720,2000,200),'fold'],
  ['198 带主4点发招', dec([[2,6],[1,8]],0,3000,0),'play'],
  ['199a 天哥三张4点不发', dec([[0,2],[0,12],[3,11]],200,3000,200),'fold'],
  ['199b 天哥四张4/1不发', dec([[0,2],[0,12],[3,11],[2,10]],1600,3000,1600),'fold'],
  ['200 虎头对15vs天对20认亏', dec([[3,11],[1,11],[3,8],[3,4]],640,3100,320,'丢休敲大跟滚',[{cards:[[0,12],[2,12]]}]),'fold'],
  ['201a 天关九vs天杠11该跟', dec([[3,7],[3,12],[3,4]],720,460,360,'丢休敲大跟滚',[{cards:[[2,12],[3,8]]}]),'play'],
  ['201b 天关九vs天九王13认亏', dec([[3,7],[3,12],[3,4]],720,460,360,'丢休敲大跟滚',[{cards:[[2,12],[3,9]]}]),'fold'],
  ['201c 地关九vs天杠11该跟', dec([[2,2],[3,7],[3,4]],720,460,360,'丢休敲大跟滚',[{cards:[[2,12],[3,8]]}]),'play'],
  ['202a 天关九跟不起该发招', dec([[3,7],[0,12],[3,4]],360,820,40,'丢休敲大不滚'),'play'],
  ['202b 天关九跟不起有敲该敲', dec([[3,7],[0,12],[3,4]],1440,820,40,'丢不敲不不不'),'play'],
  ['202c 天关九跟得起该跟', dec([[3,7],[0,12],[3,4]],720,820,40),'play'],
  ['202d 地关九跟不起该敲', dec([[2,2],[3,7],[3,4]],1440,820,40,'丢不敲不不不'),'play'],
  ['203a 天关九vs地九王12该跟', dec([[3,7],[0,12],[3,4]],720,820,40,'丢休敲大跟滚',[{cards:[[3,9],[2,2]]}]),'play'],
  ['204a 沈子川7♦8♦10♦三张8点该休', dec([[0,7],[0,8],[0,10]],560,3000,200),'fold'],
  ['204b 三张和五九9.8该打', dec([[0,4],[1,5],[0,2]],560,3000,200),'play'],
  ['204c 三张天杠11该打', dec([[2,2],[3,8],[0,12]],560,3000,200),'play'],
  ['205a 天牌Q+10两张2点该喊', dec([[2,12],[3,10]],0,3000,0),'play'],
  ['205b 天牌Q+4两张6点该喊', dec([[2,12],[2,4]],0,3000,0),'play'],
  ['205c 含8+6四点在喊', dec([[1,8],[3,6]],0,3000,0),'play'],
  ['205d 含8+3一点不喊', dec([[3,3],[0,8]],0,3000,0),'fold'],
  ['205e 无主4+7一点不喊', dec([[2,4],[0,7]],0,3000,0),'fold'],
  ['206a 沈子川三张5点不买第四张', dec([[1,6],[1,7],[3,8]],200,3000,0),'fold'],
  ['206b 陆野竹梅十对三张仍该发重招', dec([[3,10],[1,10],[3,4]],0,3000,0),'play'],
  ['206c 陆野竹梅十对三张有敲该敲', dec([[3,10],[1,10],[3,4]],700,3000,200,'丢不敲不不不'),'play'],
  ['207a 陆野竹三张8.16被大800该丢', dec([[2,10],[2,6],[2,8]],800,1340,0),'fold'],
  ['207b 陆野竹三张8.16只有敲档也丢', dec([[2,10],[2,6],[2,8]],800,1340,0,'丢不敲不不不'),'fold'],
  ['208a 洛子霜天关九该买', dec([[0,2],[2,7],[2,12]],200,3000,0),'play'],
  ['208b 洛子霜地关九天关九只有敲该敲', dec([[0,2],[2,7],[2,12]],200,3000,0,'丢不敲不不不'),'play'],
  ['209a 天关九vs对面12点该发招', dec([[0,2],[2,7],[2,12]],200,1020,200,'丢休敲大不滚',[{cards:[[3,9],[2,2]]}]),'play'],
  ['209b 天关九vs两家9/11/12该发招', dec([[0,2],[2,7],[2,12]],200,1020,200,'丢休敲大不滚',[{cards:[[3,9],[2,10]]},{cards:[[2,12],[3,8]]},{cards:[[3,9],[2,2]]}]),'play'],
  ['209c 天关九vs对面13点该休', dec([[0,2],[2,7],[2,12]],200,1020,200,'丢休敲大不滚',[{cards:[[2,12],[3,9]]}]),'fold'],
  ['210a 洛子霜三张8点先手该休', dec([[0,2],[2,6],[1,4]],0,1720,0),'fold'],
  ['210b 洛子霜三张8点被跟380该休', dec([[0,2],[2,6],[1,4]],380,1720,0),'fold'],
  ['210c 洛子霜三张8点被跟760该休', dec([[0,2],[2,6],[1,4]],760,1720,0),'fold'],
  ['211a 三张8点已投74%该跟到底', dec([[3,4],[0,2],[4,1]],560,100,280),'play'],
  ['211b 三张8点已投74%只有敲该敲', dec([[3,4],[0,2],[4,1]],560,100,280,'丢不敲不不不'),'play'],
  ['212a 天杠11vs天九王13认亏', dec([[4,1],[2,4],[0,12],[1,8]],3840,2700,1080,'丢不敲大跟滚',[{cards:[[0,12],[1,9]]}]),'fold'],
  ['212b 天杠11vs地九王12仍可跟', dec([[4,1],[2,4],[0,12],[1,8]],3840,2700,1080,'丢不敲大跟滚',[{cards:[[3,9],[0,2]]}]),'play'],
  ['213a 天杠11只跟不反(可见5点)', dec([[4,1],[2,4],[0,12],[1,8]],480,3540,120,'丢不敲大跟滚',[{cards:[[0,6],[3,9]]}]),'play'],
  ['213b 天杠11四张只跟不反', dec([[4,1],[2,4],[0,12],[1,8]],3840,2700,1080,'丢不敲大跟滚',[{cards:[[0,6],[3,9]]}]),'play'],
  ['214a 清欢三张5点已投77%该跟', dec([[0,12],[2,3],[3,10]],400,120,400),'play'],
  ['214b 清欢三张5点已投77%只有敲该敲', dec([[0,12],[2,3],[3,10]],400,120,400,'丢不敲不不不'),'play'],
  ['215a 清欢三张8点已投67%该跟', dec([[0,12],[2,4],[2,6]],400,200,400),'play'],
  ['215b 清欢三张8点已投67%只有敲该敲', dec([[0,12],[2,4],[2,6]],400,200,400,'丢不敲不不不'),'play'],
  ['216a 清欢三张6点对天杠11该弃', dec([[2,2],[3,4],[2,10]],560,800,200,'丢休敲大跟滚',[{cards:[[0,8],[3,12]]}]),'fold'],
  ['216b 清欢三张6点对天杠已投74%仍弃', dec([[2,2],[3,4],[2,10]],1120,200,560,'丢休敲大跟滚',[{cards:[[0,8],[3,12]]}]),'fold'],
  ['217a 洛子霜三张8点对面可见含8该休', dec([[0,4],[0,8],[1,10]],0,3000,0,'丢休敲大跟滚',[{cards:[[3,8],[1,7]]}]),'fold'],
  ['217b 洛子霜三张8点对面无配牌小牌可发', dec([[0,4],[0,8],[1,10]],0,3000,0,'丢休敲大跟滚',[{cards:[[1,5],[0,6]]}]),'play'],
  ['218a 不羁四张9/1死门跟1280该弃', dec([[1,8],[3,5],[1,4],[2,3]],1280,2880,480),'fold'],
  ['218b 不羁四张9/1死门跟640该弃', dec([[1,8],[3,5],[1,4],[2,3]],640,2880,480),'fold'],
  ['218c 不羁四张9/1死门只有敲该弃', dec([[1,8],[3,5],[1,4],[2,3]],1280,2880,480,'丢不敲不不不'),'fold'],
];
let p4=0,f4=0; const d4=[];
for(const [name,cc,expect] of SCEN){
  const tot=Object.values(cc).reduce((a,b)=>a+b,0);
  const foldRate=((cc.diu||0)+(cc.xiu||0))/tot;
  const ok = expect==='play' ? foldRate<=0.15 : foldRate>=0.85;
  if(ok) p4++; else {f4++; d4.push(name+' got '+JSON.stringify(cc)+' expect '+expect);}
}
report('决策场景',p4,f4,d4);

// ── ⑤ 暗牌防泄漏（不变量：桌面只能有对手买出来的两张）
section('⑤ 暗牌防泄漏（塞 4 张必须等价于只留最后 2 张）');
{
  const cases = [
    ['天杠11', [[0,12],[4,1],[1,8],[2,4]], [[0,2],[0,12],[0,6],[3,9]]],
    ['天关九', [[0,2],[2,7],[2,12],[1,9]], [[3,6],[0,12],[0,2],[2,7]]],
    ['8点档', [[0,2],[2,6],[1,4],[3,8]], [[1,3],[2,12],[2,7],[1,5]]],
  ];
  let p5 = 0, f5 = 0; const d5 = [];
  for (const [name, hand, four] of cases) {
    const last2 = four.slice(-2);
    const mk = (tb) => ({
      hand, handCount: hand.length, role: '丢不敲大跟滚', weakBetMinFen: 7,
      roomSetting: '底皮20/40', money: 3000, minBuyin: 200, playersStart: 3,
      playersLeft: 3, foldsSoFar: 0, roundActs: 2, ownActionCount: 2,
      ownLastAction: '跟', seat: 2, roundNumber: 1, hour: 22, weekday: 6,
      isBanker: 0, intent: 'neutral', genScore: 480, tableBet: 480, myBet: 120,
      beicount: 480, mangAmount: 120, mangTimes: 1, minOppMoney: 20000,
      raiserMoney: 20000, raiserRaises: 1, beiShuMax: 480,
      betUnits: [20, 40, 120, 480], table: [{ cards: tb }],
    });
    const a = []; const b = [];
    for (let i = 0; i < 25; i += 1) {
      a.push(policy.decide(mk(last2), strategy.decide(mk(last2))).action);
      b.push(policy.decide(mk(four), strategy.decide(mk(four))).action);
    }
    const same = a.join() === b.join();
    // 拆牌层同样检查
    const spA = strategy.chooseSplit(hand, {}, [{ cards: last2 }]);
    const spB = strategy.chooseSplit(hand, {}, [{ cards: four }]);
    const sameSplit = JSON.stringify(spA.cards) === JSON.stringify(spB.cards);
    if (same && sameSplit) p5 += 1;
    else { f5 += 1; d5.push(name + ' 泄漏：决策=' + same + ' 拆牌=' + sameSplit); }
  }
  report('防泄漏', p5, f5, d5);
}

// ── 总结
console.log('\n'+'='.repeat(50));
if(totalFail===0) console.log('全部通过 ✓');
else console.log('失败 '+totalFail+' 项 ✗');
process.exit(totalFail===0?0:1);
