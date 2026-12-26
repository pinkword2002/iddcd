'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {Core}=require('..');
const {episode}=require('../research/transfer.cjs');

const copy=x=>JSON.parse(JSON.stringify(x));
const cue=(x,context='k',edge='response')=>({type:'cue',edge,context,x});
function make(discovery,body={}){
  const c=new Core({
    needs:[{d:1,l:0,tonic:0,sensitivity:0,dose:0}],
    edges:['response','other'].map(id=>({id,discover:true,threshold:.01})),
    body,discovery
  });
  c.step();
  return c;
}
function ledger(c,context='k',edge='response'){
  const rows=c.inspect().accounts.filter(r=>r.edge===edge&&r.context===context);
  assert.equal(rows.length,1);
  const [{spent,opportunities,switches}]=rows;
  return [spent,opportunities,switches];
}
// Compare a real batch with its public pre-batch quote. The quoted price
// itself is checked against independent, hand-counted amounts below.
function offer(c,event){
  const {edge,context}=event;
  const q=c.quote(edge,context);
  assert.deepEqual(c.preview(edge,context),q.allowed?q.view:null);
  const f=c.schedule(c.nextTime,event).step();
  assert.deepEqual(f.charges,[{edge,context,...q}]);
  if(f.action){
    assert.equal(q.allowed,true);
    assert.deepEqual(f.action.trial.view,q.view);
  }
  return f;
}

test('预算 | 默认关闭，拒绝非法计数及无法使用候选排除的切换配置',()=>{
  const c=make({});
  const {budget,switchCost,timing}=c.snapshot().config.discovery;
  assert.deepEqual([budget,switchCost,timing],[null,2,'fixed']);
  const f=c.schedule(c.nextTime,cue(10)).step();
  assert.ok(f.action);
  assert.deepEqual(f.charges,[]);
  assert.deepEqual(c.inspect().accounts,[]);
  for(const n of [-1,1.5,2**53,Infinity,'5']){
    assert.throws(()=>make({budget:n}));
    assert.throws(()=>make({budget:20,switchCost:n}));
  }
  assert.throws(()=>make({budget:0}));
  assert.throws(()=>make({budget:20,timing:'unknown'}));
  for(const timing of ['budget','exhaust']){
    for(const opts of [{budget:null},{strategy:'resample'},{reuse:false},{window:'first'},{window:'recent'}])
      assert.throws(()=>make({budget:20,timing,...opts}));
    for(const window of ['rotate','adaptive'])make({budget:20,timing,window});
  }
});

test('预算 | 不足首次检索时不能部分扣款，阻断不产生动作、回执或学习',()=>{
  const c=make({budget:1});
  const q=c.quote('response','k');
  assert.deepEqual([q.allowed,q.charge,q.remaining],[false,0,1]);
  for(let x=1;x<=2;x++){
    const f=offer(c,cue(x));
    assert.equal(f.action,null);
    assert.equal(c.pending,null);
    assert.throws(()=>c.feedback('motor-'+f.t,1));
    assert.deepEqual(c.quote('response','k'),q);
  }
  assert.equal(c.inspect().attempts,0);
  assert.deepEqual(c.inspect().discovery,[]);
});

test('预算 | 资源为零仍付机会费，空刻不收费，重复阻断不透支',()=>{
  const c=make({budget:3},{capacity:0});
  for(const [x,charge] of [2,1,0,0].entries()){
    const f=offer(c,cue(x));
    assert.equal(f.charges[0].charge,charge);
    assert.equal(f.action,null);
    assert.deepEqual(c.step().charges,[]);
    assert.deepEqual(ledger(c),x===0?[2,1,0]:[3,2,0]);
  }
  assert.deepEqual(c.inspect().discovery,[]);
  assert.deepEqual(Core.resume(copy(c.snapshot())).snapshot(),c.snapshot());
});

test('预算 | 同刻两条路径各付费，竞争落选和缺失回执不退款，情境独立',()=>{
  const c=make({budget:2});
  c.schedule(c.nextTime,cue(10,'k','other')).schedule(c.nextTime,cue(10));
  const f=c.step();
  assert.deepEqual(f.charges.map(q=>[q.edge,q.context,q.charge]).sort(),
    [['other','k',2],['response','k',2]]);
  c.feedback(f.action.token,null);
  assert.deepEqual(ledger(c,'k','other'),[2,1,0]);
  assert.deepEqual(ledger(c),[2,1,0]);
  assert.equal(c.inspect().missing,1);
  assert.deepEqual(c.inspect().discovery,[]);
  c.schedule(c.nextTime,cue(11,'fresh','other')).schedule(c.nextTime,cue(11));
  const g=c.step();
  assert.equal(g.action.id,'other');
  assert.equal(g.charges.find(q=>q.edge==='response').charge,0);
  assert.deepEqual(ledger(c,'fresh','other'),[2,1,0]);
  assert.deepEqual(ledger(c,'k','other'),[2,1,0]);
});

test('预算 | 只读报价不开户，目录增长使同侧构件变化时也要支付切换费',()=>{
  const c=make({budget:30,window:'rotate'});
  const before=c.snapshot(), initial=c.quote('response','k');
  assert.deepEqual([initial.remaining,initial.fee,initial.charge],[30,1,2]);
  initial.view.ids.push('fake');
  c.preview('response','k').origin.slow=0;
  assert.throws(()=>c.quote('unknown','k'));
  assert.throws(()=>c.quote('response',''));
  assert.deepEqual(c.snapshot(),before);
  const a=offer(c,cue(12)).action;
  assert.deepEqual(a.trial.view.ids,[]);
  c.feedback(a.token,null);
  assert.ok(episode(c,'prior','AA').ok);
  const saved=c.snapshot(), q=c.quote('response','k');
  assert.deepEqual([q.view.side,q.view.ids.length,q.remaining,q.fee,q.charge],['first',1,28,2,3]);
  q.view.ids.length=0;
  c.inspect().accounts.length=0;
  assert.deepEqual(c.snapshot(),saved);
  const b=offer(c,cue(13)).action;
  assert.equal(b.trial.view.ids.length,1);
  assert.deepEqual(ledger(c),[5,2,1]);
});

test('预算 | 固定轮换可用最后一单位试探，切换加机会费不足则整笔拒绝',()=>{
  for(const switchCost of [0,24,25]){
    const c=make({budget:28,window:'rotate',span:2,switchCost});
    for(const [i,w] of ['AA','AB','BA','BB','ABAB'].entries())
      assert.ok(episode(c,'prior'+i,w).ok);
    for(const x of [10,11]){
      const a=offer(c,cue(x)).action;
      assert.equal(a.trial.view.side,'first');
      c.feedback(a.token,0);
      c.step();
    }
    assert.deepEqual(ledger(c),[3,2,0]);
    const q=c.quote('response','k');
    assert.equal(q.remaining,25);
    const f=offer(c,cue(12));
    if(switchCost===25){
      assert.equal(f.action,null);
      assert.equal(q.charge,0);
      assert.deepEqual(ledger(c),[3,2,0]);
    }else{
      assert.equal(f.action.trial.view.side,'recent');
      assert.equal(q.charge,1+switchCost);
      assert.deepEqual(ledger(c),[4+switchCost,3,1]);
      c.feedback(f.action.token,null);
      assert.equal(c.quote('response','k').remaining,24-switchCost);
    }
    assert.deepEqual(Core.resume(copy(c.snapshot())).snapshot(),c.snapshot());
  }
});

test('预算 | 挂起动作、排队回执逐帧重放，余额耗尽仍交付在途反馈，拒绝篡改',()=>{
  const c=make({budget:3});
  const a=offer(c,cue(7)).action;
  const pending=Core.resume(copy(c.snapshot()));
  for(const agent of [c,pending]){
    agent.feedback(a.token,0,2);
    agent.schedule(agent.nextTime,cue(8));
    agent.schedule(agent.nextTime+1,cue(9));
  }
  const queued=Core.resume(copy(c.snapshot()));
  const bad=copy(c.snapshot());
  bad.state.accounts[0].spent++;
  assert.throws(()=>Core.resume(bad));
  for(let i=0;i<3;i++){
    const f=c.step();
    for(const other of [pending,queued]){
      assert.deepEqual(other.step(),f);
      assert.deepEqual(other.snapshot(),c.snapshot());
    }
    if(i===0)for(const agent of [c,pending,queued])agent.feedback(f.action.token,null);
    if(i===1){
      assert.equal(f.action,null);
      assert.equal(f.charges[0].charge,0);
      assert.equal(f.feedback[0].token,a.token);
      assert.equal(f.changes[0].kind,'negative');
    }
    assert.deepEqual(ledger(c),[3,2,0]);
  }
});
