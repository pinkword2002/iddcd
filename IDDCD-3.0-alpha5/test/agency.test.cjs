'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {Core} = require('..');

const need = {d: 1, a: 1, l: 0, tonic: 0, sensitivity: 0, dose: 0};
const edge = {id: 'solve', discover: true, threshold: .1};
const make = overrides => new Core({
  needs: [need], edges: [edge], discovery: {depth: 2, seed: 1, reuse: true}, ...overrides
});
const cue = (x = 5, context = 'K') => ({type: 'cue', edge: edge.id, context, x});
const present = (c, x, context) => c.schedule(c.nextTime, cue(x, context)).step();
const clone = c => Core.resume(JSON.parse(JSON.stringify(c.snapshot())));
const near = (a, b) => assert.ok(Math.abs(a - b) < 1e-10, a + ' vs ' + b);
const solve = f => f.channels.find(k => k.id === edge.id && k.kind === 'motor');
const belief = (id, judgment) => ({type: 'appraisal', id, source: id, target: 'goal',
  context: 'K', need: 0, deadline: 30, judgment, confidence: .9, doubt: false, phase: 'final'});

function checkNoEvidence(c) {
  const s = c.inspect();
  assert.deepEqual(s.discovery, []);
  assert.deepEqual(s.skills.inventions, []);
  assert.equal(s.graph.edges.find(e => e.id === edge.id).n, 0);
  assert.equal(c.predict(edge.id, 'K', 13), null);
}

test('线索不能携带答案或指定程序，过期线索和资源不足均不产生尝试', () => {
  const c = make({body: {initial: 0, regen: .04}});
  c.step();
  for (const fields of [{y: 12}, {answer: 12}, {parts: ['A', 'B']}, {value: 12}]) {
    assert.throws(() => c.schedule(1, {...cue(), ...fields}));
  }
  const f = present(c);
  assert.equal(f.action, null);
  assert.equal(f.ledger.capacity, .04);
  assert.equal(c.pending, null);
  while (c.nextTime <= 26) assert.equal(c.step().action, null);
  checkNoEvidence(c);
  assert.equal(present(c).action.id, edge.id);
});

test('同刻竞争失败的方案无回执、无证据，也不消耗探索序列', () => {
  const other = {id: 'other', period: 3, phase: 1, auto: 3, threshold: .01};
  const c = make({edges: [edge, other]});
  c.step();
  const absent = clone(c);
  const lost = present(c);
  const control = absent.step();
  assert.equal(lost.action.id, other.id);
  assert.equal(control.action.id, other.id);
  assert.ok(solve(lost).allocation > 0);
  c.feedback(lost.action.token, 0);
  absent.feedback(control.action.token, 0);
  const f = present(c);
  assert.deepEqual(f.action.trial, present(absent).action.trial);
  assert.equal(f.feedback[0].id, other.id);
  assert.deepEqual(f.changes, []);
  c.feedback(f.action.token, null);
  c.step();
  checkNoEvidence(c);
});

test('零缺失或未激活时线索不自行产生动力，撤去缺失后已有动力仍可参与', () => {
  for (const patch of [{d: 0}, {a: 0}]) {
    const c = make({needs: [{...need, ...patch}]});
    c.step();
    const f = present(c);
    assert.deepEqual(f.generated, [0]);
    assert.equal(f.m, 0);
    assert.equal(f.next.m, 0);
    assert.equal(f.action, null);
    assert.ok(f.channels.every(k => k.directed === 0));
    checkNoEvidence(c);
  }
  const c = make({edges: [{...edge, threshold: .01}]});
  c.schedule(0, {type: 'signal', need: 0, d: 0}).step();
  c.step();
  const retained = present(c);
  assert.deepEqual(retained.generated, [0]);
  near(retained.m, .75);
  assert.ok(solve(retained).directed > 0 && retained.action?.token);
});

test('相反回执在交付当批仍不能改变当前程序与资源分配', () => {
  const initial = make();
  initial.step();
  const trial = present(initial);
  const win = clone(initial).feedback(trial.action.token, 1, 3);
  const loss = clone(initial).feedback(trial.action.token, 0, 3);
  for (let t = 2; t <= 4; t++) {
    assert.deepEqual(win.inspect(), loss.inspect());
    const yes = present(win, t), no = present(loss, t);
    assert.deepEqual(yes.channels, no.channels);
    assert.deepEqual(yes.action, no.action);
    if (t < 4) assert.deepEqual(yes, no);
    else assert.deepEqual([yes.feedback[0].y, no.feedback[0].y], [1, 0]);
    win.feedback(yes.action.token, null);
    loss.feedback(no.action.token, null);
  }
  const first = trial.action.trial.key;
  assert.equal(present(win, 9).action.trial.key, first);
  assert.notEqual(present(loss, 9).action.trial.key, first);
});

test('倒序收件以原始行动绑定证据，旧失败不推翻后续两次不同输入的确认', () => {
  const c = make();
  c.step();
  const old = present(c, 2);
  c.feedback(old.action.token, 0, 5);
  const first = present(c, 3);
  c.feedback(first.action.token, 1);
  c.step();
  assert.equal(c.predict('solve', 'K', 3), null);
  const second = present(c, 4);
  assert.equal(first.action.trial.key, second.action.trial.key);
  c.feedback(second.action.token, 1);
  c.step();
  const before = c.predict('solve', 'K', 3);
  assert.equal(before, first.action.value);
  const replay = clone(c);
  const stale = c.step();
  assert.deepEqual(stale, replay.step());
  assert.equal(stale.feedback[0].at, old.t);
  assert.equal(stale.feedback[0].trial.x, 2);
  assert.equal(c.predict('solve', 'K', 3), before);
  assert.equal(c.inspect().graph.edges[0].n, 3);
  assert.equal(c.inspect().discovery[0].stale, 1);
});

test('同一输入的重复成功和另一情境的成功都不足以完成确认', () => {
  const c = make();
  c.step();
  for (const [x, context] of [[5,'K'], [5,'K'], [8,'L']]) {
    const f = present(c,x,context);
    c.feedback(f.action.token, 1);
    c.step();
  }
  assert.equal(c.predict('solve','K',9), null);
  assert.equal(c.predict('solve','L',9), null);
  assert.deepEqual(c.inspect().skills.inventions, []);
  const second = present(c,8,'K');
  c.feedback(second.action.token, 1);
  c.step();
  assert.equal(c.predict('solve','K',8), second.action.value);
  assert.equal(c.predict('solve','L',8), null);
});

test('情绪占用资源使探索暂缓，同向双来源也能导致同样结果', () => {
  const trial = (judgment, load, emotionCost) => {
    const c = make({mind: {emotionCost, load}});
    c.schedule(0, belief('one','possible')).schedule(0, belief('two',judgment));
    c.step();
    const f = present(c);
    assert.deepEqual(f.d, [1]);
    assert.deepEqual(f.generated, [1]);
    assert.equal(f.m, 1);
    near(f.ledger.used + f.ledger.free + f.ledger.control + f.ledger.reserved, f.ledger.capacity);
    checkNoEvidence(c);
    return f;
  };
  const opposite = trial('impossible','sum',8);
  const same = trial('possible','sum',8);
  const net = trial('impossible','net',8);
  const off = trial('impossible','sum',0);
  assert.equal(opposite.action, null);
  assert.equal(same.action, null);
  near(solve(opposite).allocation, solve(same).allocation);
  assert.ok(solve(opposite).allocation < solve(off).allocation);
  assert.equal(net.action.id, edge.id);
  assert.deepEqual(net.action, off.action);
});

test('关闭情绪资源偏置后，绝望量仅经后续缺失更新影响新动力', () => {
  function trace(affectGain) {
    const c = make({needs: [{...need, d: .5, affectGain}], mind: {emotionCost: 0}});
    c.schedule(0, belief('signal','impossible'));
    c.step();
    const f = present(c);
    c.feedback(f.action.token, null);
    return [f, c.step(), c.step()];
  }
  const yes = trace(.4), no = trace(0);
  assert.deepEqual(yes[0].action, no[0].action);
  assert.deepEqual(yes[0].channels, no[0].channels);
  near(yes[0].next.d[0], .7);
  near(no[0].next.d[0], .5);
  near(yes[1].m, no[1].m);
  near(yes[1].generated[0], .7);
  near(no[1].generated[0], .5);
  near(yes[2].m, .7);
  near(no[2].m, .5);
});
