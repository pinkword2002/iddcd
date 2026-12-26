'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {Core, executeSkill} = require('..');

// With this shuffle the initial hypothesis is BA (2x+1). All scoring is
// performed outside the agent. The cue never specifies an output or program.
const BA = x => 2*x + 1, AA = x => x + 2;
const edge = {id:'solve', discover:true, threshold:.1};
const cue = (x,context='K',id='solve') => ({type:'cue',edge:id,context,x});
const clone = x => JSON.parse(JSON.stringify(x));
const kinds = frame => frame.changes.map(e => e.kind);
function start(options={}) {
  const c=new Core({
    needs:[{d:1,a:1,l:0,tonic:0,sensitivity:0,dose:0}],
    edges:[edge],discovery:{depth:2,seed:1,reuse:true},...options
  });
  assert.equal(c.step().action,null);
  return c;
}
function request(c,x,context='K',id='solve') {
  c.schedule(c.time+1,cue(x,context,id));
  const f=c.step();
  assert.equal(f.action?.id,id);
  assert.equal(f.action.trial.context,context);
  assert.equal(f.action.trial.x,x);
  assert.equal(f.action.value,f.action.trial.value);
  return f;
}
function attempt(c,x,target=BA,context='K',id='solve') {
  const decision=request(c,x,context,id);
  c.feedback(decision.action.token,Number(decision.action.value===target(x)));
  const delivery=c.step();
  assert.equal(delivery.action,null);
  return {decision,delivery};
}
function train(c) {
  attempt(c,3);
  attempt(c,9);
  assert.equal(c.predict('solve','K',7),BA(7));
  return c;
}

test('发现 | 同一输入连胜不确认，单点碰撞在新输入上被反驳',()=>{
  const c=start();
  assert.equal(AA(1),BA(1));
  for(let n=0;n<5;n++) {
    const {decision}=attempt(c,1,AA);
    assert.equal(decision.action.value,3);
    assert.equal(c.predict('solve','K',8),null);
  }
  const s=c.inspect();
  assert.equal(s.discovery[0].observed,5);
  assert.deepEqual(s.discovery[0].focus.xs,[1]);
  assert.equal(s.skills.inventions.length,0);
  const falsified=attempt(c,5,AA);
  assert.equal(falsified.decision.action.trial.stage,'verify');
  assert.notEqual(falsified.decision.action.value,AA(5));
  assert.ok(kinds(falsified.delivery).includes('negative'));
  assert.equal(c.inspect().discovery[0].focus,null);
  assert.equal(c.predict('solve','K',11),null);
  const later=request(c,12);
  assert.notEqual(later.action.trial.key,falsified.decision.action.trial.key);
  c.feedback(later.action.token,null);
});

test('发现 | 只根据两个不同输入的真实回执确认；读出冻结，禁止安装仍可推断',()=>{
  for(const install of [true,false]) {
    const c=start({install});
    assert.equal(c.predict('solve','K',7),null);
    attempt(c,3);
    assert.equal(c.predict('solve','K',7),null);
    const trial=request(c,5);
    assert.equal(trial.action.trial.stage,'verify');
    c.feedback(trial.action.token,Number(trial.action.value===BA(5)));
    assert.equal(c.predict('solve','K',7),null);
    const next=c.step();
    assert.deepEqual(kinds(next),[install?'install':'confirmed']);
    const saved=c.snapshot();
    for(const x of [-13,0,1,7,11]) assert.equal(c.predict('solve','K',x),BA(x));
    assert.deepEqual(c.snapshot(),saved);
    assert.equal(saved.state.skills.inventions.length,Number(install));
    const use=request(c,9);
    assert.equal(use.action.trial.stage,'use');
    assert.equal(use.action.trial.parts.length,install?1:2);
    assert.equal(use.action.trial.atoms,2);
    c.feedback(use.action.token,null);
  }
});

test('发现 | 同批到达按动作时间登记，对本批选路没有回溯作用',()=>{
  const c=start();
  const a=request(c,3);
  c.feedback(a.action.token,Number(a.action.value===BA(3)),2);
  const b=request(c,5);
  c.feedback(b.action.token,Number(b.action.value===BA(5)),1);
  assert.deepEqual(c.inspect().discovery,[]);
  const same=request(c,11);
  assert.equal(same.action.trial.stage,'search');
  assert.equal(same.action.trial.parts.length,2);
  assert.deepEqual(same.changes.map(e=>e.at),[1,2]);
  assert.deepEqual(kinds(same),['candidate','install']);
  assert.deepEqual(c.inspect().discovery[0].focus.xs,[3,5]);
  assert.equal(c.inspect().graph.edges[0].n,2);
  c.feedback(same.action.token,null);
  const later=request(c,12);
  assert.equal(later.action.trial.stage,'use');
  assert.equal(later.action.trial.parts.length,1);
  c.feedback(later.action.token,null);
});

test('发现 | 早期失败延迟到达只补记证据，不撤销已确认的晚期绑定',()=>{
  const c=start();
  const obsolete=request(c,6);
  c.feedback(obsolete.action.token,Number(obsolete.action.value===AA(6)),5);
  for(const x of [2,8]) {
    const row=request(c,x);
    c.feedback(row.action.token,Number(row.action.value===BA(x)));
  }
  assert.deepEqual(kinds(c.step()),['install']);
  assert.equal(c.predict('solve','K',4),BA(4));
  c.step();
  const late=c.step();
  assert.equal(late.t,6);
  assert.deepEqual(kinds(late),['stale']);
  const s=c.inspect(), r=s.discovery[0];
  assert.deepEqual([r.last,r.stale,r.observed],[3,1,3]);
  assert.deepEqual([s.graph.edges[0].n,s.graph.edges[0].s],[3,2]);
  assert.equal(c.predict('solve','K',4),BA(4));
});

test('发现 | 回执按路径与情境隔离，反例撤销情境绑定但保留结构',()=>{
  const c=train(start({edges:[edge,{...edge,id:'other'}]}));
  const catalogue=c.inspect().skills.inventions;
  assert.equal(catalogue.length,1);
  assert.equal(c.predict('other','K',8),null);
  assert.equal(c.predict('solve','L',8),null);
  attempt(c,3,BA,'L');
  attempt(c,3,BA,'K','other');
  assert.equal(c.predict('other','K',8),null);
  assert.equal(c.predict('solve','L',8),null);
  assert.equal(c.inspect().discovery.length,3);
  assert.equal(c.predict('solve','K',8),BA(8));
  const {delivery}=attempt(c,7,AA);
  assert.ok(kinds(delivery).includes('withdraw'));
  assert.equal(c.predict('solve','K',8),null);
  assert.deepEqual(c.inspect().skills.inventions,catalogue);
  assert.equal(executeSkill(c.inspect().skills,catalogue[0].skill,8),BA(8));
  for(let i=0;i<10&&c.predict('solve','K',8)===null;i++) attempt(c,12+i,AA);
  assert.equal(c.predict('solve','K',8),AA(8));
  assert.equal(c.predict('solve','L',8),null);
  assert.equal(c.predict('other','K',8),null);
  assert.equal(executeSkill(c.inspect().skills,catalogue[0].skill,8),BA(8));
});

test('发现 | 未行动、未回执、缺失反馈与失败分账，不得替未选路径写回',()=>{
  const c=start({edges:[edge,{...edge,id:'other'}]});
  assert.equal(c.step().action,null);
  assert.throws(()=>c.feedback('motor-1',1));
  c.schedule(2,cue(3)).schedule(2,cue(9,'K','other'));
  const f=c.step();
  assert.ok(f.action);
  assert.throws(()=>c.step());
  assert.throws(()=>c.feedback('motor-1',1));
  assert.throws(()=>c.feedback(f.action.token,0,0));
  assert.deepEqual(c.inspect().discovery,[]);
  c.feedback(f.action.token,null);
  assert.throws(()=>c.feedback(f.action.token,0));
  assert.deepEqual(c.step().changes,[]);
  assert.deepEqual(c.inspect().discovery,[]);
  assert.equal(c.inspect().missing,1);
  assert.ok(c.inspect().graph.edges.every(e=>e.n===0));
  const g=request(c,10);
  c.feedback(g.action.token,0);
  assert.deepEqual(kinds(c.step()),['negative']);
  assert.equal(c.inspect().graph.edges.find(e=>e.id==='other').n,0);
  assert.equal(c.inspect().discovery[0].observed,1);
});

test('发现 | 只接收可观察的输入，拒绝答案、手工组合和未来结果注入',()=>{
  const c=start();
  for(const extra of [{y:5},{parts:['A','B']},{goal:'BA'},{x:2.1},{context:''}]) {
    assert.throws(()=>c.schedule(1,{...cue(3),...extra}));
  }
  const f=request(c,3);
  assert.throws(()=>c.schedule(2,{type:'outcome',at:1,id:'solve',token:f.action.token,need:0,
    y:1,trial:f.action.trial}));
  const token=f.action.token;
  f.action.trial.parts[0]='bogus';
  f.action.trial.value=99;
  c.feedback(token,1);
  assert.equal(c.step().feedback[0].trial.value,7);
  assert.notEqual(c.inspect().discovery[0].focus.parts[0],'bogus');
});

test('发现 | JSON 恢复覆盖未登记回执、在途记录、交叉延迟与确认后的再次调用',()=>{
  const c=start();
  for(let t=1;t<=24;t++){
    const x=3+t;
    const ctx=t%3?'K':'L';
    c.schedule(t,cue(x,ctx));
    const resumed=Core.resume(clone(c.snapshot()));
    const f=c.step();
    assert.deepEqual(resumed.step(),f);
    assert.ok(f.action);
    const pending=Core.resume(clone(c.snapshot()));
    const y=Number(f.action.value===(ctx==='K'?BA(x):AA(x)));
    for(const a of [c,resumed,pending]) a.feedback(f.action.token,y,t%4===1?4:1);
    assert.deepEqual(c.snapshot(),resumed.snapshot());
    assert.deepEqual(c.snapshot(),pending.snapshot());
  }
  for(let i=0;i<5;i++) {
    const b=Core.resume(clone(c.snapshot()));
    assert.deepEqual(c.step(),b.step());
  }
  assert.equal(c.inspect().discovery.reduce((n,v)=>n+v.observed,0),24);
  assert.equal(c.predict('solve','K',100),BA(100));
});

test('发现 | 拒绝伪造的操作签名、在途回执、情境绑定和证据数',()=>{
  const c=train(start());
  const f=request(c,7);
  function reject(edit){
    const snapshot=clone(c.snapshot());
    edit(snapshot.state);
    assert.throws(()=>Core.resume(snapshot));
  }
  reject(s=>s.pending.trial.atoms++);
  reject(s=>s.pending.trial.value++);
  reject(s=>s.pending.trial.parts=['not-installed']);
  reject(s=>s.pending.trial.key='1:2');
  reject(s=>s.pending.trial.stage='set-answer');
  reject(s=>s.discovery[0].observed++);
  reject(s=>s.discovery.push(clone(s.discovery[0])));
  reject(s=>s.discovery[0].focus.xs=[3,3]);
  reject(s=>s.discovery[0].focus.accepted=false);
  reject(s=>s.discovery[0].focus.skill='A');
  reject(s=>s.discovery[0].focus.key='2:0');
  reject(s=>s.discovery[0].last=s.t);
  c.feedback(f.action.token,1,5);
  reject(s=>s.queue[0].event.trial.value++);
  reject(s=>s.queue[0].event.trial.context='');
  assert.deepEqual(Core.resume(clone(c.snapshot())).snapshot(),c.snapshot());
});
