'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {Core} = require('..');
const {build,episode} = require('../research/transfer.cjs');
const {runWord} = require('../research/symbolic.cjs');

const need = {d:1,a:1,l:0,tonic:0,sensitivity:0,dose:0};
const edge = (id,need) => ({id,need,discover:true,threshold:.01});
const cue = (x,id='response') => ({type:'cue',edge:id,context:'K',x});
const copy = obj => JSON.parse(JSON.stringify(obj));
const early = 'AAA', recent = 'ABABABAB';

// Create a five-item catalogue entirely via environmental receipts. The first
// window alone supports AAA and the recent window alone supports ABABABAB.
function warm(options={}) {
  const c=build(1,{span:2},{needs:[need,need],
    edges:[edge('response',0),edge('same',0),edge('other',1)],...options});
  for(const [i,word] of ['AA','AB','BA','BB','ABAB'].entries())
    assert.ok(episode(c,'prior'+i,word).ok);
  const s=c.inspect();
  assert.equal(s.skills.inventions.length,5);
  assert.deepEqual(s.organization.map(r=>r.evidence),[0,0]);
  return c;
}
const origin=warm().snapshot();
const fresh = () => Core.resume(copy(origin));
function act(c,x,id='response'){
  c.schedule(c.nextTime,cue(x,id));
  const f=c.step();
  assert.equal(f.action?.id,id);
  return f.action;
}
function submit(c,x,word,id='response',delay=1){
  const a=act(c,x,id);
  c.feedback(a.token,Number(a.value===runWord(word,x)),delay);
  return a;
}
function candidate(c,word,id='response'){
  for(let x=70;x<170;x++){
    const a=submit(c,x,word,id);
    const f=c.step();
    assert.deepEqual(f.adaptations,[]);
    if(f.changes.some(e=>e.kind==='candidate'))return a.trial;
  }
  assert.fail('no candidate for '+word);
}
function confirm(c,word,id='response'){
  const a=submit(c,200,word,id);
  assert.equal(a.trial.stage,'verify');
  const f=c.step();
  assert.equal(c.predict(id,'K',-3),runWord(word,-3));
  return f;
}

test('组织 | 同一需要跨路径共享学习，另一需要可独立偏向相反窗口',()=>{
  const c=fresh(), initial=c.inspect().organization;
  candidate(c,recent);
  const f=confirm(c,recent);
  assert.deepEqual(f.adaptations.map(e=>[e.need,e.side,e.signal]),[[0,'recent',1]]);
  const [learned,unaffected]=c.inspect().organization;
  assert.equal(learned.evidence,1);
  assert.ok(learned.slow>.5 && learned.fast[0]>.5);
  assert.deepEqual(unaffected,initial[1]);
  assert.equal(c.preview('same','K').side,'recent');
  assert.equal(c.preview('other','K').side,'first');
  assert.equal(c.predict('same','K',0),null);
  candidate(c,early,'other');
  const g=confirm(c,early,'other');
  assert.deepEqual(g.adaptations.map(e=>[e.need,e.side,e.signal]),[[1,'first',0]]);
  const [a,b]=c.inspect().organization;
  assert.deepEqual(a,learned);
  assert.ok(b.slow<.5 && b.fast[0]<.5);
  assert.deepEqual([a.history,b.history],['1','0']);
  assert.equal(c.predict('response','K',17),runWord(recent,17));
});

test('组织 | 两窗口共有部件不足以为任一侧记功',()=>{
  const c=fresh(), before=c.inspect().organization;
  const t=candidate(c,'BBBA');
  const common=c.inspect().skills.inventions.slice(1,4).map(i=>i.skill);
  assert.ok(t.parts.every(id=>common.includes(id)));
  assert.deepEqual(confirm(c,'BBBA').adaptations,[]);
  assert.deepEqual(c.inspect().organization,before);
});

test('组织 | 复测沿用初始视图和历史，交叉学习只更新实际使用的条件槽',()=>{
  const c=fresh(), initial=candidate(c,recent);
  assert.equal(initial.view.side,'recent');
  candidate(c,early,'same');
  const first=confirm(c,early,'same').adaptations[0];
  assert.equal(first.signal,0);
  assert.equal(c.inspect().skills.inventions.length,6);
  assert.equal(c.preview('response','next').origin.history,'0');
  assert.deepEqual(c.preview('response','K'),initial.view);
  const a=submit(c,211,recent);
  assert.deepEqual(a.trial.view,initial.view);
  const second=c.step().adaptations[0];
  assert.deepEqual([second.history,second.signal,second.surprise],['',1,0]);
  const row=c.inspect().organization[0];
  assert.equal(row.history,'01');
  const prior=.5*(1-first.etaFast);
  assert.equal(row.fast[0],prior+second.etaFast*(1-prior));
  assert.ok(row.fast.slice(1).every(p=>p===.5));
  assert.deepEqual(Core.resume(copy(c.snapshot())).snapshot(),c.snapshot());
});

test('组织 | 同输入、丢失、迟到和已确认后的多次成功均不重复强化',()=>{
  const c=fresh(), t=candidate(c,early), before=c.inspect().organization;
  submit(c,t.x,early);
  assert.deepEqual(c.step().adaptations,[]);
  const lost=act(c,201);
  c.feedback(lost.token,null);
  assert.deepEqual(c.step().adaptations,[]);
  assert.equal(c.inspect().missing,1);
  assert.deepEqual(c.inspect().organization,before);
  const old=submit(c,202,early,'response',5);
  const newer=submit(c,203,early,'response',2);
  const sameBatch=submit(c,204,early);
  assert.deepEqual(c.inspect().organization,before);
  const f=c.step();
  assert.deepEqual(f.adaptations.map(e=>e.at),[newer.at]);
  assert.equal(f.feedback.length,2);
  assert.equal(sameBatch.trial.stage,'verify');
  const learned=c.inspect().organization;
  assert.equal(learned[0].evidence,1);
  const use=submit(c,205,early);
  assert.equal(use.trial.stage,'use');
  assert.equal(use.trial.view.side,'direct');
  const late=c.step();
  assert.deepEqual(late.changes.map(e=>[e.kind,e.at]),[['stale',old.at]]);
  assert.deepEqual(late.adaptations,[]);
  for(let x=206;x<=210;x++){
    submit(c,x,early);
    assert.deepEqual(c.step().adaptations,[]);
  }
  assert.deepEqual(c.inspect().organization,learned);
  assert.equal(c.inspect().discovery.find(r=>r.context==='K').credits,1);
});

test('组织 | 挂起动作和延迟回执经 JSON 恢复后与连续执行逐帧一致',()=>{
  const c=fresh();
  candidate(c,early);
  const a=act(c,201);
  const b=Core.resume(copy(c.snapshot()));
  for(const agent of [c,b])agent.feedback(a.token,Number(a.value===runWord(early,201)),3);
  const delayed=Core.resume(copy(b.snapshot()));
  for(let i=0;i<4;i++){
    const f=c.step();
    if(i<2)assert.deepEqual(f.adaptations,[]);
    if(i===2)assert.equal(f.adaptations.length,1);
    for(const agent of [b,delayed]){
      assert.deepEqual(agent.step(),f);
      assert.deepEqual(agent.snapshot(),c.snapshot());
    }
  }
  assert.equal(c.preview('response','K').side,'direct');
});

test('组织 | 只读预览、外部计算、读出和未获行动机会均不生成学习证据',()=>{
  const c=fresh(), saved=c.snapshot();
  const v=c.preview('response','K');
  v.ids.reverse();
  v.origin.slow=0;
  assert.equal(c.preview('response','K').origin.slow,.5);
  assert.equal(c.predict('response','K',24),null);
  assert.deepEqual(c.snapshot(),saved);
  for(const data of [{view:v},{side:'recent'},{signal:1},{origin:v.origin}])
    assert.throws(()=>c.schedule(c.nextTime,{...cue(24),...data}));
  c.schedule(c.nextTime,{type:'compute',job:'external',skill:'@auto/5',x:8});
  const f=c.step();
  assert.equal(f.results[0].y,runWord('ABAB',8));
  assert.equal(f.action,null);
  assert.ok(c.step().visible.some(e=>e.id==='external'));
  assert.deepEqual(c.inspect().organization,saved.state.organization);
  assert.deepEqual(c.inspect().discovery,saved.state.discovery);
  for(const opts of [{needs:[{...need,d:0}]},{body:{capacity:0}},{discovery:{stepCost:1}}]){
    const gated=new Core({needs:[need],edges:[edge('response',0)],...opts});
    gated.step();
    gated.schedule(gated.nextTime,cue(21));
    const blocked=gated.step();
    assert.equal(blocked.action,null);
    assert.equal(gated.pending,null);
    assert.throws(()=>gated.feedback('motor-'+blocked.t,1));
    assert.deepEqual(gated.step().adaptations,[]);
    assert.equal(gated.inspect().organization[0].evidence,0);
    assert.deepEqual(gated.inspect().discovery,[]);
  }
});

test('组织 | 无可见读出时仍由真实回执学习，情绪增益锁定在最初预测时',()=>{
  const c=warm({mind:{topK:0,decay:.5}});
  c.schedule(c.nextTime,{type:'appraisal',id:'outside',need:0,source:'environment',
    target:'event',context:'K',deadline:c.nextTime,judgment:'possible',phase:'final',
    confidence:1,doubt:false});
  assert.deepEqual(c.step().visible,[]);
  assert.equal(c.preview('response','K').origin.affect,.5);
  assert.equal(c.preview('other','K').origin.affect,0);
  const t=candidate(c,early);
  assert.equal(t.view.origin.affect,.5);
  assert.ok(c.preview('response','new').origin.affect<.5);
  const f=confirm(c,early);
  assert.deepEqual(f.visible,[]);
  assert.equal(f.adaptations[0].etaFast,.625+.25*(1+.5)/2);
  assert.deepEqual(c.inspect().organization.map(r=>r.evidence),[1,0]);
});

test('组织 | 快照拒绝污染的视图、来源、在途候选、信用账和学习表',()=>{
  const c=fresh();
  candidate(c,early);
  const a=act(c,212);
  function reject(edit){
    const saved=copy(c.snapshot());
    edit(saved.state);
    assert.throws(()=>Core.resume(saved),String(edit));
  }
  const focus=s=>s.discovery.find(r=>r.context==='K').focus;
  reject(s=>s.pending.trial.view.ids.reverse());
  reject(s=>s.pending.trial.view.count++);
  reject(s=>s.pending.trial.view.side='direct');
  reject(s=>s.pending.trial.view.origin.start='recent');
  reject(s=>s.pending.trial.view.origin.history='10');
  reject(s=>focus(s).view.ids[0]='@auto/5');
  reject(s=>focus(s).view.origin.affect=1);
  reject(s=>focus(s).view.origin.mix=1);
  reject(s=>focus(s).view.origin.history='10');
  reject(s=>focus(s).view.origin.slow=.1);
  reject(s=>s.organization[0].fast.pop());
  reject(s=>s.organization[0].advantage=9);
  c.feedback(a.token,1,2);
  reject(s=>s.queue[0].event.trial.view.ids[0]='A');
  c.step();
  assert.equal(c.step().adaptations.length,1);
  reject(s=>s.discovery.find(r=>r.context==='K').credits=0);
  reject(s=>s.organization[0].evidence++);
  assert.deepEqual(Core.resume(copy(c.snapshot())).snapshot(),c.snapshot());
});
