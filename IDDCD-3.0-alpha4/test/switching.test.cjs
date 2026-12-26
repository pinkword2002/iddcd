'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {Core}=require('..');
const {build,episode}=require('../research/transfer.cjs');
const {solve}=require('../research/budget.cjs');
const {first}=require('../research/symbolic.cjs');
const {demo,prepare}=require('../examples/budget.cjs');
const edge='response';
const unreachable='BBBBBBBBBBBBB';
const restore=c=>Core.resume(JSON.parse(JSON.stringify(c.snapshot())));
function warm(cfg={},overrides={}){
  const c=build(1,{window:'rotate',timing:'budget',budget:50,switchCost:2,...cfg},overrides);
  for(const [i,w] of [...first,'ABAB'].entries())assert(episode(c,'p'+i,w).ok);
  return c;
}
function act(c,context,x,id=edge){
  return c.schedule(c.nextTime,{type:'cue',edge:id,context,x}).step().action;
}
function miss(c,context,x,id=edge){
  const a=act(c,context,x,id);
  c.feedback(a.token,0);
  return c.step();
}

test('切换 | 同一目录在不同费用下保留不同的候选数，span 不参与预算规则',()=>{
  for(const [budget,switchCost,after,left] of [[50,2,23,2],[34,2,15,10],[50,10,19,6],[60,2,25,0]]){
    const row=solve(warm({budget,switchCost,span:1}),'K','ABABABAB',budget,switchCost);
    const [turn]=row.switchLog;
    assert.equal(row.result,'pass');
    assert.equal(turn.reason,left?'reserve':'exhaust');
    assert.deepEqual([turn.after,turn.left,turn.total,turn.other],[after,left,25,.5]);
    assert.equal(turn.slots,budget-2-after-switchCost);
  }
  const x=solve(warm({timing:'exhaust'}),'k','ABABABAB',50,2);
  assert.equal(x.switchLog[0].after,25);
  const y=solve(warm({switchCost:49}),'k',unreachable,50,49);
  assert.deepEqual([y.stop,y.attempts,y.spent,y.switches],['insufficient',25,26,0]);
});

test('切换 | 时间不足时不得启动无法复核的新候选，已有候选可用最后的机会',()=>{
  const c=build(1,{timing:'budget',budget:3});
  const a=act(c,'K',50);
  c.feedback(a.token,1);
  c.step();
  const q=c.quote(edge,'K');
  assert.deepEqual([q.reason,q.remaining,q.charge],['verify',1,1]);
  const b=act(c,'K',51);
  assert.equal(a.trial.key,b.trial.key);
  c.feedback(b.token,1);
  c.step();
  assert.notEqual(c.predict(edge,'K',7),null);
  assert.equal(c.preview(edge,'K'),null);
  const d=build(1,{timing:'budget',budget:3});
  miss(d,'K',50);
  assert.equal(d.quote(edge,'K').remaining,1);
  assert.equal(act(d,'K',51),null);
  assert.deepEqual(restore(d).snapshot(),d.snapshot());
});

test('切换 | 两组共享的函数只试一次，排除它可以同时查尽两侧，两侧相抵',()=>{
  const c=warm({failureGain:.25});
  const seen=new Set();
  while(c.quote(edge,'K').allowed){
    const a=act(c,'K',50+seen.size);
    assert(!seen.has(a.trial.key));
    seen.add(a.trial.key);
    c.feedback(a.token,0);
    c.step();
  }
  assert.equal(seen.size,35);
  assert.equal(c.quote(edge,'K').reason,'depleted');
  assert.deepEqual(c.inspect().accounts.at(-1).exhausted.sort(),['first','recent']);
  assert.equal(c.inspect().organization[0].evidence,0);
  const d=restore(c);
  miss(d,'next',50);
  assert.equal(d.quote(edge,'next').stats.other,.5);
});

test('切换 | 查尽单侧只影响相同需要的后续情境，既不记对侧成功也不更改先前预测',()=>{
  const needs=[0,1].map(()=>({d:1,l:.06,tonic:.06,dose:.2}));
  const edges=[edge,'same','other'].map((id,i)=>({id,need:Number(i===2),discover:true,threshold:.01}));
  const c=warm({switchCost:49,failureGain:.25},{needs,edges});
  const before=c.inspect().organization;
  miss(c,'early',50);
  const old=c.quote(edge,'early');
  for(let i=0;i<25;i++){
    const f=miss(c,'K',50+i);
    assert.equal(f.exhaustions.length,Number(i===24));
    assert.deepEqual(f.adaptations,[]);
  }
  assert.deepEqual(c.inspect().organization,before);
  assert.deepEqual(c.quote(edge,'early'),old);
  for(const id of ['same','other']){
    miss(c,'fresh',50,id);
    const q=c.quote(id,'fresh');
    assert.equal(q.stats.other,id==='same'?.5+.25/3:.5);
  }
  assert.deepEqual(restore(c).snapshot(),c.snapshot());
});

test('切换 | 延迟与缺失没有提前排除候选，挂起换组可恢复，篡改信用或删除账户会被拒绝',()=>{
  const c=warm({failureGain:.25});
  const lost=act(c,'K',50);
  c.feedback(lost.token,null);
  c.step();
  const removed=c.snapshot();
  removed.state.accounts.pop();
  assert.throws(()=>Core.resume(removed));
  assert.equal(c.quote(edge,'K').stats.left,25);
  const late=act(c,'K',51);
  c.feedback(late.token,0,4);
  const fresh=act(c,'K',52);
  c.feedback(fresh.token,0);
  c.step();
  const bad=c.snapshot();
  bad.state.accounts.at(-1).exhausted=['first'];
  assert.throws(()=>Core.resume(bad));
  c.step();
  assert.equal(c.step().changes[0].kind,'stale');
  assert.equal(c.quote(edge,'K').stats.left,24);
  for(let i=0;i<30&&!c.quote(edge,'K').swap;i++)miss(c,'K',53+i);
  const q=c.quote(edge,'K');
  assert.equal(q.reason,'reserve');
  assert(q.stats.left>2);
  const a=act(c,'K',99);
  const d=restore(c);
  for(const v of [c,d])v.feedback(a.token,0,2);
  for(let i=0;i<2;i++)assert.deepEqual(c.step(),d.step());
  assert.deepEqual(d.snapshot(),c.snapshot());
});

test('切换 | 交错情境只能从首次付费时的目录检索，不能借用后来安装的构件',()=>{
  const c=warm();
  miss(c,'K',50);
  assert(episode(c,'else','ABABABAB',{limit:50}).ok);
  assert.equal(c.inspect().skills.inventions.length,6);
  for(let i=0;i<22;i++)miss(c,'K',51+i);
  const a=act(c,'K',100);
  assert.equal(a.trial.view.count,5);
  assert.deepEqual(a.trial.view.ids,['@auto/2','@auto/3','@auto/4','@auto/5']);
  assert.deepEqual(restore(c).snapshot(),c.snapshot());
});

test('切换 | 两个反向示例、快照版本和失败增益限制',()=>{
  assert.deepEqual(demo().map(r=>[r.pass,r.spent]),[[true,18],[false,34],[false,33],[true,34]]);
  const old=prepare('budget',50,2);
  old.format='iddcd-3.0-alpha.3';
  assert.throws(()=>Core.resume(old));
  for(const failureGain of [NaN,1.01,-.1])assert.throws(()=>build(1,{timing:'budget',budget:30,failureGain}));
  assert.throws(()=>build(1,{failureGain:.5}));
});

test('切换 | 固定周期的内部扣款复现上一版外部收费的逐题结果和行动成本',()=>{
  const old=require('../research/organization.cjs');
  const current=require('../research/budget.cjs');
  for(const span of [24,25]){
    const saved=old.path(0,'mixed','rotate',2,{subjectStart:301,envStart:401,discovery:{span}});
    const next=current.path(0,['mixed',50,2],'fixed'+span,true);
    for(const k of ['org','training','passed'])assert.deepEqual(next[k],saved[k]);
    for(const [i,r] of saved.logs.entries())
      for(const k of ['result','attempts','spent','switches','calls','atoms','changes'])
        assert.deepEqual(next.logs[i][k],r[k]);
  }
});
