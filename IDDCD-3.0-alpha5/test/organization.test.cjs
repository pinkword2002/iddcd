'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {Core}=require('..');
const {demo}=require('../examples/organization.cjs');
const {build,episode}=require('../research/transfer.cjs');
const {first}=require('../research/symbolic.cjs');
const {solve,paired,path}=require('../research/organization.cjs');
const {report}=require('../research/modulation.cjs');

test('同一目录不同需要的起始检索顺序分离，影子预测只在可判别时计分',()=>{
  const {initial,next,outcomes,organization}=demo();
  assert.deepEqual(initial,['first','first']);
  assert.deepEqual(next,['recent','first']);
  assert.deepEqual(outcomes.map(r=>r.probe),[142,10,143]);
  const updates=outcomes.flatMap(r=>r.changes);
  assert.equal(updates[0].weightAfter,.5);
  assert.ok(updates[2].weightAfter<.5);
  assert.equal(organization[0].history,'11');
  assert.equal(organization[1].history,'0');
});

test('相同证据下，增益改变幅度，关闭调节时恢复对照',()=>{
  const {arms:a}=report(2);
  assert.deepEqual(a.hope,a.despair);
  assert.deepEqual(a.quiet,a.automatic);
  assert.deepEqual(a.active,a.off);
  assert(a.mixed.etaFast>a.hope.etaFast&&a.hope.etaFast>a.active.etaFast);
  assert(a.active.etaSlow>a.automatic.etaSlow);
  assert.deepEqual(a.automatic.attempts,a.mixed.attempts);
});

test('任务预算先收费后行动，余额不足时不会获得下一份证据',()=>{
  const c=build(1,{window:'rotate',span:24});
  for(const [i,w] of [...first,'ABAB'].entries())assert(episode(c,'k'+i,w,{limit:43}).ok);
  const initial=c.snapshot();
  const r=solve(c,'new','ABABABAB',2,27);
  assert.equal(r.result,'unretrieved');
  assert.equal(r.spent,25);
  assert.equal(r.attempts,24);
  assert.equal(r.switches,0);
  assert.equal(c.inspect().attempts-initial.state.attempts,24);
  const next=solve(Core.resume(initial),'new','ABABABAB',2,28);
  assert.equal(next.switches,1);
  assert.equal(next.attempts,25);
  assert.equal(next.spent,28);
  assert.equal(next.result,'timeout');
});

test('账本逐任务相符，序列内旧情境复测计入预学习项，比较以整条序列为单位',()=>{
  const p=path(0,'mixed','adaptive',2,{subjectStart:101,envStart:201});
  assert.equal(p.logs.length,16);
  assert.equal(p.passed,4+p.logs.filter(l=>l.result==='pass').length);
  for(const r of p.logs){
    assert.equal(r.spent,1+r.attempts+r.missed+2*r.switches);
    assert(r.spent<=50);
    assert.equal(r.windows.length,r.switches+1);
    assert(r.windows.every(w=>w.length<=4));
  }
  const d=paired({perSeed:[1,2,2]},{perSeed:[0,2,3]});
  assert.deepEqual([d.win,d.tie,d.loss,d.mean],[1,1,1,0]);
});

test('关联检索只读已经确认的实际构建关系，目录变化不污染已发出的快照',()=>{
  // @auto/5 has two incoming uses. At ten items it lies outside both ends.
  const c=build(1,{window:'rotate',catalogue:'linked'});
  for(const [i,w] of [...first,'ABAB','ABABABAB','ABABA','AAA','AABB','BBBB'].entries()){
    const row=episode(c,'learn'+i,w,{limit:135});
    assert.ok(row.ok,w);
  }
  assert.equal(c.inspect().skills.inventions.length,10);
  const old=c.snapshot();
  const r=solve(c,'independent','ABABB',2,28);
  assert.equal(r.windows.length,2);
  assert(r.windows[1].includes('@auto/5'));
  const b=Core.resume(JSON.parse(JSON.stringify(old)));
  assert.deepEqual(solve(b,'independent','ABABB',2,28),r);
  assert.deepEqual(Core.resume(b.snapshot()).snapshot(),c.snapshot());
});

test('新参数拒绝非法值，默认选择自适应与原有的近期目录',()=>{
  const c=new Core().snapshot().config.discovery;
  assert.deepEqual([c.window,c.catalogue,c.span],['adaptive','tail',24]);
  for(const discovery of [{span:0},{needGain:2},{affectGain:-1},{catalogue:'oracle'}])
    assert.throws(()=>new Core({discovery}));
});
