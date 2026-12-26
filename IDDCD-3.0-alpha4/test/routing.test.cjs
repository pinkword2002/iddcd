'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {Core} = require('../index.cjs');

// 固定需要与资源，隔离反馈通过路径图影响决策的效应。
const base = {
  needs:[{d:1, a:1, l:0, tonic:0, sensitivity:0, dose:0}],
  mind:{auto:0, zBias:0}, retry:'none'
};
const fork = [
  {id:'left', to:'L', need:null}, {id:'right', to:'R', need:null},
  {id:'A', from:'L'}, {id:'B', from:'R'}
];
const direct = [{id:'A'}, {id:'B'}];
const evidence = c => c.inspect().graph.edges.map(e=>[e.id,e.n,e.s]);

test('routing | a learned outcome changes the next two-step route only in joint mode', () => {
  function trial(policy, y) {
    const c = new Core({...base, policy, edges:fork});
    const frames = [];
    for (let t = 0; t <= 6; t++) {
      const f = c.step();
      frames.push(f);
      if (f.action?.token) c.feedback(f.action.token, t === 2 ? y : null);
    }
    assert.deepEqual(evidence(c), [['A',1,y],['B',0,0],['left',0,0],['right',0,0]]);
    assert.deepEqual(frames.slice(1,5).map(f=>f.action.id), ['left','A','left','A']);
    assert.equal(frames[3].feedback[0].y, y);
    return frames;
  }
  for (const policy of ['plan','learn','joint']) {
    const loss = trial(policy,0), win = trial(policy,1);
    assert.deepEqual(loss[3].channels, win[3].channels); // 本批交付，仍只读旧图。
    assert.deepEqual(loss[3].action, win[3].action);
    assert.deepEqual(win.slice(5).map(f=>f.action.id), ['left','A']);
    const ids = loss.slice(5).map(f=>f.action.id);
    if (policy === 'joint') {
      assert.deepEqual(ids, ['right','B']);
      assert.equal(loss[5].action.goal, 'B');
      const route = loss[5].channels.find(k=>k.id === 'right');
      assert.equal(route.suggestion.steps, 2);
    } else {
      assert.deepEqual(ids, ['left','A']);
    }
  }
});

test('routing | a delayed outcome stays private and cannot change an action in its delivery batch', () => {
  const origin = new Core({...base, edges:direct});
  assert.equal(origin.step().action, null);
  const {token} = origin.step().action;
  const state = origin.snapshot();
  const win = Core.resume(state).feedback(token,1,3);
  const loss = Core.resume(state).feedback(token,0,3);
  for (let t = 2; t <= 4; t++) {
    assert.deepEqual(win.inspect(), loss.inspect());
    assert.equal(Object.hasOwn(win.inspect(), 'queue'), false);
    const a = win.step(), b = loss.step();
    assert.equal(a.t,t);
    assert.equal(a.action.id, 'A');
    assert.deepEqual(a.channels,b.channels);
    assert.deepEqual(a.action,b.action);
    if (t < 4) assert.deepEqual(a,b);
    else assert.deepEqual([a.feedback[0].y,b.feedback[0].y],[1,0]);
    win.feedback(a.action.token,null);
    loss.feedback(b.action.token,null);
  }
  assert.deepEqual(evidence(loss), [['A',1,0],['B',0,0]]);
  assert.deepEqual(evidence(win), [['A',1,1],['B',0,0]]);
  assert.equal(win.step().action.id, 'A');
  assert.equal(loss.step().action.id, 'B');
});

test('routing | only one real motor receipt can modify its own evidence', () => {
  const c = new Core({...base, edges:direct});
  assert.throws(()=>c.schedule(0,{type:'outcome', id:'B', need:0, y:1}));
  assert.throws(()=>c.feedback('motor-0',1));
  c.step();
  const f = c.step();
  const token = f.action.token;
  assert.equal(f.action.id, 'A');
  f.action.id = 'B'; // 返回值不持有内部引用。
  assert.equal(c.pending.id, 'A');
  const before = c.snapshot();
  assert.throws(()=>c.step());
  assert.throws(()=>c.feedback('motor-99',1));
  assert.throws(()=>c.feedback(token,1,0));
  assert.throws(()=>c.feedback(token,0.5));
  assert.deepEqual(c.snapshot(),before);
  c.feedback(token,0);
  assert.throws(()=>c.feedback(token,1));
  assert.deepEqual(evidence(c),[['A',0,0],['B',0,0]]);
  const next = c.step();
  assert.equal(next.feedback[0].id,'A');
  assert.deepEqual(evidence(c),[['A',1,0],['B',0,0]]);
  c.feedback(next.action.token,null);
  const after = c.step();
  assert.deepEqual(after.feedback,[]);
  assert.equal(c.inspect().missing,1);
  assert.deepEqual(evidence(c),[['A',1,0],['B',0,0]]);
});

test('routing | automatic execution and subthreshold directed effort do not create a goal', () => {
  const c = new Core({...base,policy:'learn',needs:[{...base.needs[0],d:0.1}],
    edges:[{id:'habit',auto:0.4,threshold:0.2}]});
  const automatic = c.step();
  assert.equal(automatic.m,0);
  assert.equal(automatic.action.id,'habit');
  assert.equal(automatic.action.goal,null);
  c.feedback(automatic.action.token,null);
  const partial = c.step();
  const motor = partial.channels.find(k=>k.kind === 'motor');
  assert.ok(motor.directed > 0 && motor.directed < motor.threshold);
  assert.ok(motor.feasible);
  assert.equal(partial.action.goal,null);
  c.feedback(partial.action.token,null).schedule(2,{type:'signal',need:0,d:1});
  for (let t=2;t<4;t++) c.feedback(c.step().action.token,null);
  assert.equal(c.step().action.goal,'habit');
});

test('routing | a newly installed skill unlocks a path on the next batch', () => {
  const c = new Core({...base, edges:[
    {id:'go', to:'L', need:null}, {id:'task', from:'L', skill:'AB', input:4}
  ]});
  c.schedule(0,{type:'lesson',job:'demo1',skill:'AB',x:1,y:4});
  c.schedule(1,{type:'lesson',job:'demo2',skill:'AB',x:3,y:8});
  assert.equal(c.step().action,null);
  const install = c.step();
  assert.equal(install.action,null);
  assert.deepEqual(install.completed,['demo2']);
  const walk = c.step();
  assert.equal(walk.action.id,'go');
  assert.equal(walk.action.goal,'task');
  assert.equal(walk.action.token,null);
  assert.equal(c.pending,null);
  const perform = c.step();
  assert.equal(perform.action.id,'task');
  assert.equal(perform.action.value,10);
  assert.deepEqual(evidence(c),[['go',0,0],['task',0,0]]);
});

test('routing | a batch with no open channels preserves the resource ledger', () => {
  const c = new Core({clocks:{read:2},body:{reserve:0.2,control:0.1}});
  assert.equal(c.step().t,0);
  const quiet = c.step();
  assert.equal(quiet.t,1);
  assert.equal(quiet.action,null);
  assert.deepEqual(quiet.channels,[]);
  assert.deepEqual(quiet.ledger,{capacity:1, control:0, reserved:0.2, used:0, free:0.8});
  assert.equal(c.step().channels[0].kind,'read');
});
