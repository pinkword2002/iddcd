'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {first, novel, runWord, feasible, summary} = require('../research/symbolic.cjs');

test('数学对照按真实函数判等，既保留不同顺序也排除同义串', () => {
  assert.equal(runWord('AB', 3), 8);
  assert.equal(runWord('BA', 3), 7);
  // x=1 时错误规则 BB 也会输出 4，仅靠一次命中不能区分二者。
  assert.equal(runWord('AB', 1), runWord('BB', 1));
  assert.notEqual(runWord('AB', 3), runWord('BB', 3));
  assert.equal(feasible([], 'BAA', 2), true); // BAA 与 AB 均为 2x+2
  assert.equal(feasible(['BA'], 'ABAA'), false);
  assert.equal(feasible(['AB'], 'ABAA'), true); // A→AB 与 ABAA 均为 2x+4
  assert.equal(feasible(['AB'], 'BAA', 1), true);
  assert.equal(feasible(['AB'], 'BA', 1), false);
  assert.equal(feasible([], 'A', 0), false);
});

test('独立枚举 30 个基础串，排除旧能力后只保留 19 个新函数', () => {
  // 另用不剪枝的全串及两个不同的测点核对。
  const key = word => [runWord(word, -3), runWord(word, 11)].join('/');
  let layer = [''];
  const all = [];
  for (let depth = 1; depth <= 4; depth++) {
    layer = layer.flatMap(w => [w + 'A', w + 'B']);
    all.push(...layer);
  }
  const old = new Set(all.filter(w => w.length <= 2).map(key));
  const expected = new Set(all.map(key).filter(k => !old.has(k)));
  assert.equal(all.length, 30);
  assert.equal(new Set(all.map(key)).size, 25);
  assert.equal(old.size, 6);
  assert.equal(novel.length, 19);
  assert.deepEqual(new Set(novel.map(key)), expected);
  for (const prereqs of [[], ...first.map(w => [w]), first]) {
    const basis = ['A', 'B', ...prereqs];
    const two = new Set([...basis, ...basis.flatMap(p => basis.map(q => p + q))].map(key));
    for (const w of all) assert.equal(feasible(prereqs, w), two.has(key(w)));
  }
});

test('匹配和错配矩阵、跨主体覆盖、同一主体四个结构共存分别计量', () => {
  const s = summary();
  assert.deepEqual(s.first, ['AA', 'AB', 'BA', 'BB']);
  assert.deepEqual(s.rowTotals, [3, 5, 4, 4]);
  assert.deepEqual(s.oneMacro, {hits:16,total:76,rate:16/76});
  assert.equal(s.unionAcrossSubjects.hits, 11);
  assert.deepEqual(s.squareTargets, ['AAAA', 'ABAB', 'BABA', 'BBBB']);
  assert.deepEqual(s.squareMatrix, first.map((_, i) => first.map((_, j) => Number(i === j))));
  assert.deepEqual(s.baseTwo, {hits:0,total:19,rate:0});
  assert.deepEqual(s.baseFour, {hits:19,total:19,rate:1});
  assert.deepEqual(s.allFour, s.baseFour);
  assert.ok(first.every(w => !feasible([], w + w, 3)));
});

test('非法操作、非整数和无效上限均被拒绝', () => {
  assert.throws(() => runWord('AC', 2));
  assert.throws(() => runWord('AB', 2.5));
  assert.throws(() => runWord('B', Number.MAX_SAFE_INTEGER));
  assert.throws(() => feasible(['B'], 'AB'));
  assert.throws(() => feasible([], 'AB', -1));
});
