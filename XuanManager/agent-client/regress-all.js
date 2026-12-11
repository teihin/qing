const strategy=require('./strategy');
const policy=require('./policy');
policy.init({mode:'amount',persona:1,weakBetMinFen:7,modelPath:__dirname + '/models/human_policy_v7.json',logger:()=>{},counterRaise:true,counterSmallUnits:1.5,counterMinTier:11,mainShoveChance:0.1,callGate:true,callGateUnits:1.5,callGateStackRatio:0.5,gambleMinUnits:3,gambleMaxStackRatio:0.35,gambleChance:0.2,mangoEnabled:true,mangoBase:1000,mangoMainMultiplier:1.5,mangoXiuBase:320,mangoCouBase:240,mangoTrashLimit:320,mangoTrashStackMax:600,aggression:0.5});
const U=20;
function dec(h,call,money,myBet,role,table,mang,hc){
  const n = hc||h.length;
  const ctx={hand:h.slice(0,n),handCount:n,role:role||'丢休敲大跟滚',weakBetMinFen:7,roomSetting:'底皮20/40',money,minBuyin:200,playersStart:3,playersLeft:3,foldsSoFar:0,roundActs:3,ownActionCount:2,ownLastAction:'大',seat:1,roundNumber:1,hour:22,weekday:5,isBanker:0,intent:'neutral',genScore:call,tableBet:call,myBet:myBet||0,beicount:call,mangAmount:mang||200,mangTimes:1,minOppMoney:3000,raiserMoney:3000,raiserRaises:1,beiShuMax:call,betUnits:[20,40],table:table||[]};
  const cc={};
  for(let i=0;i<40;i++){const x=policy.decide(ctx,strategy.decide(ctx));cc[x.action]=(cc[x.action]||0)+1}
  return cc;
}
let pass=0, fail=0;
const fails=[];
function check(id,name,cc,expect){
  const total=Object.values(cc).reduce((a,b)=>a+b,0);
  const foldRate=((cc.diu||0)+(cc.xiu||0))/total;
  const raiseRate=((cc.da||0)+(cc.qiao||0)+(cc.gen||0))/total;
  let ok=false, desc='';
  if(expect==='fold'){ ok = foldRate>=0.9; desc='弃率'+(foldRate*100).toFixed(0)+'%'; }
  else if(expect==='play'){ ok = raiseRate>=0.9; desc='打率'+(raiseRate*100).toFixed(0)+'%'; }
  else if(expect==='fold80'){ ok = foldRate>=0.75; desc='弃率'+(foldRate*100).toFixed(0)+'%'; }
  if(ok){pass++;} else {fail++; fails.push(id+' '+name+' → '+JSON.stringify(cc)+' 期望'+expect);}
  console.log((ok?'✓':'✗')+' #'+id+' '+name.padEnd(30)+JSON.stringify(cc).padEnd(26)+desc);
}

console.log('\n=== 160~170：同点数头牌 / 对子止损 / 明牌压制 ===');
check('161','对子明牌被连加认亏', dec([[3,11],[1,11],[3,8],[3,4]],640,3100,320,'丢休敲大跟滚',[{cards:[[0,12],[2,12]]}]), 'fold');
check('162','对面明牌大过所有组合', dec([[3,10],[0,7],[2,10],[1,8]],640,1100,0,[{cards:[[2,2],[1,9]]}]), 'fold');
check('163','头尾都厚(两门≥8)不打', dec([[0,8],[1,8],[3,8],[2,8]],640,3000,0), 'play');
check('166','成型头板五九9.68', dec([[3,4],[3,5],[2,6],[1,8]],200,3000,0), 'play');
check('167','三张定型外面压过', dec([[3,10],[0,7],[2,10]],640,1100,0,[{cards:[[2,2],[1,9]]}]), 'fold');
check('169','两张组合不出成型牌', dec([[0,2],[3,10]],0,3000,0), 'fold');
check('170','两门都不大不跟大注', dec([[1,4],[0,7],[3,8],[0,10]],640,6280,0), 'fold');

console.log('\n=== 172~181：花牌/天杠随机/尾门必输 ===');
check('175','尾门1点不跟大注', dec([[0,4],[3,11],[2,7],[2,8]],960,3000,0), 'fold');
check('176','两张没成型不给芒果全下', dec([[0,12],[1,5]],400,720,0,null,1966), 'fold');
check('177','地杠10不拆成6/5', dec([[2,3],[2,2],[3,8],[2,8]],0,1860,0), 'play');
check('178','弱牌不享六倍连贯', dec([[3,7],[0,7],[1,8],[1,9]],280,600,120), 'fold');
check('179','尾门必输到640就停', dec([[1,8],[1,4],[2,4],[1,5]],640,1040,320), 'fold');
check('180','洛子霜第一张买定就丢', dec([[3,5],[2,8],[3,8],[1,7]],160,760,0), 'fold');
check('181','板五九9/3跟640', dec([[3,6],[1,7],[3,4],[3,5]],640,320,320), 'fold');

console.log('\n=== 182~189：太弱/大王花牌/九王判级/拆牌 ===');
check('182','整体太弱不跟大注', dec([[3,6],[0,8],[3,5]],800,1900,200), 'fold');
check('184','天九王判强牌(有跟档)', dec([[2,12],[3,9],[3,10],[3,6]],100,100,0,'丢休敲大跟滚',null,160), 'play');
check('185','天杠11不拆成地杠10', dec([[2,6],[2,12],[2,8],[2,2]],640,1900,0), 'play');
check('186','三张没成型不享翻倍', dec([[0,4],[3,9],[3,6],[3,7]],320,1260,160), 'fold');
check('187','对面成对扯尾子大', dec([[3,7],[0,8],[0,2],[3,9]],0,3000,0,[{cards:[[3,5],[1,5]]}]), 'play');
check('189','三张判级取最佳组合', dec([[3,4],[0,8],[2,12]],0,3000,0,'丢休敲大不不'), 'play');

console.log('\n=== 190~199：烂牌翻倍/成型牌压制/牌型表/买牌成球 ===');
check('190','烂牌翻倍80%丢', dec([[1,5],[2,6],[3,10],[1,8]],640,3100,320), 'fold80');
check('191','对面成型我们没成型认亏', dec([[2,2],[1,5],[1,7],[3,11]],2240,1120,1120,'丢休敲大跟滚',[{cards:[[0,12],[2,12]]}]), 'fold');
check('192','黑Q+8=天杠11', dec([[2,8],[3,8],[3,12]],0,2180,0,'丢休敲大不不'), 'play');
check('194','天杠11vs地九王12全下', dec([[3,8],[3,10],[3,6],[3,12]],1200,1540,600,'丢不敲不不不',[{cards:[[3,9],[2,2]]}]), 'play');
check('195','余额0对面成型认亏', dec([[0,4],[0,6],[2,8],[0,10]],2880,0,160,'丢休敲大跟滚',[{cards:[[3,12],[0,8]]},{cards:[[3,9],[2,2]]}]), 'fold');
check('196','三张没成型不跟大注', dec([[3,6],[3,7],[2,8]],720,2000,360), 'fold');
check('197','两张超烂不跟大注', dec([[0,8],[0,4]],720,2000,200), 'fold');
check('198','带主4点发招', dec([[2,6],[1,8]],0,3000,0), 'play');
check('199a','天哥三张4点不发', dec([[0,2],[0,12],[3,11]],200,3000,200), 'fold');
check('199b','天哥四张4/1不发', dec([[0,2],[0,12],[3,11],[2,10]],1600,3000,1600), 'fold');

console.log('\n=== 附加：牌型表全量 ===');
const types=[['丁皇',[4,1],[2,3],21],['天对',[2,12],[0,12],20],['地对',[2,2],[0,2],19],['人对',[2,8],[0,8],18],['和对',[2,4],[0,4],17],['梅十对',[3,10],[1,10],16],['虎头对',[3,11],[1,11],15],['天九王',[2,12],[3,9],13],['地九王',[0,2],[3,9],12],['天杠',[2,12],[3,8],11],['地杠',[2,2],[3,8],10],['天关九',[2,12],[1,7],9],['黑Q天杠',[3,12],[2,8],11],['黑2地杠',[3,2],[2,8],10]];
let tpass=0;
for(const [n,a,b,e] of types){ const f=Math.floor(strategy.pairFen(a,b,{})); if(f===e) tpass++; else console.log('  ✗ '+n+' got '+f+' expect '+e); }
console.log('  牌型表 '+tpass+'/'+types.length+' 正确');

console.log('\n=== 结果 ===');
console.log('通过 '+pass+' / 失败 '+fail);
if(fails.length){ console.log('\n失败明细:'); fails.forEach(f=>console.log('  '+f)); }
