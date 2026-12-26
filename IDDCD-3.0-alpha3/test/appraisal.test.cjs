'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const { createMind, updateMind, validateMind, loadOf, checkAppraisal } =
  require('../src/appraisal.cjs');

const opinion = (id, judgment, extra = {}) => ({
  type: 'appraisal', id, need: 0, target: '认可', context: '本次评审', source: '结构-' + id,
  deadline: 8, phase: 'final', judgment, confidence: 0.95, doubt: true, ...extra
});
const update = (mind, events, options = {}) => {
  const next = updateMind(mind, {
    t: mind.lastTick + 1, d: [0.8, 0.5], a: [1, 0.4],
    canRead: true, intermediate: false, topK: 2, decay: 0.5, events, ...options
  });
  validateMind(JSON.parse(JSON.stringify(next)), 2);
  return next;
};

test('独立来源的评价可同时新生，低报告容量只改变可访问内容', () => {
  const pair = [opinion('p', 'possible'), opinion('n', 'impossible')];
  const first = update(createMind(2), pair);
  assert.deepEqual(first, update(createMind(2), [...pair].reverse(), {canRead: false}));
  assert.deepEqual(first.hope, [0.8, 0]);
  assert.deepEqual(first.despair, [0.8, 0]);
  assert.deepEqual(first.visible, []);
  assert.equal(loadOf(first, 'sum'), 1.6);
  assert.equal(loadOf(first, 'net'), 0);
  assert.equal(loadOf(first, 'max'), 0.8);
  assert.equal(first.births[0].confidence, 0.95);
  assert.equal(first.births[0].doubt, true);
  const noRead = update(first, [], {canRead: false});
  assert.deepEqual(noRead.visible, []);
  assert.deepEqual(noRead.births, []);
  assert.equal(noRead.pending.length, 2);
  assert.deepEqual(noRead.hope, [0.4, 0]);
  const one = update(noRead, [], {topK: 1});
  assert.deepEqual(one.visible, [pair[1]]);
  assert.deepEqual(one.hope, [0.2, 0]);
  const two = update(one, []);
  assert.deepEqual(two.visible, [pair[0]]);
  assert.deepEqual(two.pending, []);
  assert.deepEqual(update(two, []).visible, []);
});

test('同向双来源可累积，跨需要不相减', () => {
  const m = update(createMind(2), [
    opinion('a', 'possible'), opinion('b', 'possible'),
    opinion('c', 'impossible', {need: 1})
  ]);
  assert.deepEqual(m.hope, [1.6, 0]);
  assert.deepEqual(m.despair, [0, 0.2]);
  for (const mode of ['net', 'max', 'sum']) assert.equal(loadOf(m, mode), 1.8);
  assert.throws(() => loadOf(m, 'unknown'));
});

test('不同消息类型的编号可以重复，同分次序可复现', () => {
  const events = [
    opinion('1', 'possible'),
    {id: '1', type: 'feedback', edge: 'A', need: 0, y: 0},
    {id: '1', type: 'result', skill: 'AB', x: 4, y: 10}
  ];
  const opts = {d: [1, 0], a: [1, 1]};
  const first = update(createMind(2), events, opts);
  assert.deepEqual(first, update(createMind(2), [...events].reverse(), opts));
  assert.equal(update(first, [], {topK: 1024}).visible.length, 3);
});

test('未知、缺失或激活为零、过期与中间阶段的处理可区分', () => {
  const m = createMind(2);
  const mid = [opinion('m', 'impossible', {phase: 'mid'})];
  assert.equal(loadOf(update(m, mid), 'sum'), 0);
  assert.equal(loadOf(update(m, mid, {intermediate: true}), 'sum'), 0.8);
  const answer = [opinion('ans', 'possible')];
  assert.equal(loadOf(update(m, answer, {d: [0, 0]}), 'sum'), 0);
  assert.equal(loadOf(update(m, answer, {a: [0, 0]}), 'sum'), 0);
  assert.equal(loadOf(update(m, answer, {t: 8}), 'sum'), 0.8);
  const late = update(m, answer, {t: 9});
  assert.equal(loadOf(late, 'sum'), 0);
  assert.deepEqual(update(late, []).visible, answer);
  const unknown = update(m, [opinion('u', 'unknown', {confidence: 0, doubt: false})]);
  assert.equal(loadOf(unknown, 'sum'), 0);
  assert.equal(unknown.births[0].judgment, 'unknown');
});

test('路径失败与运算结果不自动判定为不可能；消息、快照彼此隔离', () => {
  const events = [
    {id: 'f', type: 'feedback', edge: 'A', need: 0, y: 0},
    {id: 'r', type: 'result', skill: 'AB', x: 4, y: 10}
  ];
  const snapshot = structuredClone(events);
  const first = update(createMind(2), events, {canRead: false});
  events[0].y = 1;
  assert.equal(loadOf(first, 'sum'), 0);
  const second = update(first, [], {topK: 0});
  assert.deepEqual(second.pending, first.pending);
  const third = update(second, []);
  assert.deepEqual(third.visible, [snapshot[1], snapshot[0]]);
  third.visible[0].y = 42;
  assert.equal(second.pending[0].y, 10);
  assert.equal(first.pending[0].y, 10);
  assert.throws(() => update(second, [], {t: second.lastTick}));
});

test('未读缓冲有界，按旧消息优先淘汰并记账', () => {
  let m = createMind(2);
  for (let i = 0; i < 130; i++) {
    m = update(m, [opinion(String(i), 'unknown')], {canRead: false});
  }
  assert.equal(m.dropped, 2);
  assert.equal(m.pending.length, 128);
  assert.equal(m.pending[0].id, '2');
  const next = update(m, [], {topK: 128});
  assert.equal(next.visible.length, 128);
  assert.equal(next.pending.length, 0);
});

test('拒绝非法来源、未知字段、同批重复和损坏的快照', () => {
  for (const patch of [{need: 2}, {source: ''}, {truth: true}, {judgment: 'maybe'},
    {confidence: NaN}, {phase: 'x'}, {deadline: -1}, {doubt: 1}]) {
    assert.throws(() => checkAppraisal(opinion('k', 'possible', patch), 2));
  }
  const obj = opinion('k', 'possible');
  assert.throws(() => update(createMind(2), [obj, obj]));
  const m = update(createMind(2), [obj]);
  assert.throws(() => update(m, [obj]));
  for (const bad of [{hope: [0]}, {hope: [0, 0]}, {despair: [0, -1]},
    {lastTick: 0.5}, {lastTick: -1}, {dropped: -1},
    {pending: [{type: 'result', id: 2}]}, {visible: [obj]}, {wrong: 0},
    {births: [{...obj, hope: 0.8, despair: 0.8}]}]) {
    assert.throws(() => validateMind({...m, ...bad}, 2));
  }
});
