'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {demo}=require('../examples/discovery.cjs');
const {build,research,robustness}=require('../research/transfer.cjs');
const {report}=require('../research/gates.cjs');
const {Core}=require('..');

test('两层演示中两次调用已有结构产生第二个结构，禁止复用只能完成第一个情境',()=>{
  const result=demo();
  assert.deepEqual(result.probes,[16,34]);
  assert.deepEqual(result.skills.map(s=>s.parts),[['A','B'],['@auto/1','@auto/1']]);
  assert.deepEqual(demo(false).probes,[16,null]);
});

test('迁移实验在逐任务重置时达到独立枚举边界，四宏与四基础步逐对核对',()=>{
  const t=research(1);
  assert.deepEqual(t.successes,t.theory.matrix);
  assert.equal(t.arms.reuseOne.n,76);
  assert.equal(t.arms.reuseOne.pass,16);
  assert.equal(t.arms.withoutReuse.pass,0);
  assert.equal(t.arms.freeze.pass,0);
  assert.equal(t.arms.all.pass,19);
  assert.equal(t.arms.flat.pass,19);
  assert.deepEqual(t.allVersusFlat,{n:19,sameAttempts:19,sameAtoms:19,fewerCalls:19});
});

test('正确、错误、未确认三者互斥，遗漏反馈不能作为学习证据',()=>{
  const {arms}=robustness(4);
  for(const row of Object.values(arms))assert.equal(row.n,row.pass+row.wrong+row.unresolved);
  assert.equal(arms.missing.unresolved,16);
  assert.equal(arms.clean.pass,16);
});

test('动力和自动通道可以各自支持发现，外加的评价负荷可延后尝试',()=>{
  const {data:d}=report(2);
  assert.equal(d.directed.by8,8);
  assert.equal(d.noDeficit.attempted+d.inactive.attempted,0);
  assert.equal(d.automatic.installed,8);
  assert.deepEqual(d.twoSame,d.opposite);
  assert.equal(d.opposite.missed,16);
  assert.deepEqual(d.net,d.off);
  assert.deepEqual(d.off,d.directed);
});

test('反例 | 外界在正输入上与候选一致，跨出原假设空间后，即使环境诚实也会误认',()=>{
  const c=build(1);
  const environment=x=>2*Math.abs(x)+2;
  const present=(agent,x)=>{
    const a=agent.schedule(agent.nextTime,{type:'cue',edge:'response',context:'K',x}).step().action;
    const y=Number(a.value===environment(x));
    agent.feedback(a.token,y);
    return {a,y,changes:agent.step().changes};
  };
  for(let x=10;x<18&&c.predict('response','K',7)===null;x++)present(c,x);
  assert.equal(c.predict('response','K',7),16);
  assert.equal(c.predict('response','K',-7),-12);
  assert.equal(environment(-7),16);
  const previous=Core.resume(c.snapshot());
  const r=present(c,-7);
  assert.equal(r.y,0);
  assert.equal(r.a.trial.stage,'use');
  assert.ok(r.changes.some(k=>k.kind==='withdraw'));
  assert.equal(c.predict('response','K',-7),null);
  assert.equal(previous.predict('response','K',-7),-12);
  assert.equal(c.inspect().skills.inventions.length,1);
});

test('连续发展 | 旧情境可用和新组合能引用旧结构是不同的能力',()=>{
  const {rows,extension}=require('../research/stream.cjs').report(1);
  assert.equal(rows.first43.pass,19);
  assert.ok(rows.recent43.unavailable>0);
  for(const row of Object.values(rows)){
    assert.equal(row.pass+row.unavailable+row.timeout,19);
    assert.equal(row.retained,4+row.pass);
  }
  assert.deepEqual(extension.recent,{bridge:1,final:1,retained:1});
  assert.deepEqual(extension.first,{bridge:1,final:0,retained:1});
});

test('快照保留构件选择方式，拒绝未知的搜索窗口',()=>{
  const saved=build(1,{window:'first'}).snapshot();
  assert.equal(Core.resume(saved).snapshot().config.discovery.window,'first');
  saved.config.discovery.window='unknown';
  assert.throws(()=>Core.resume(saved));
});
