'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {classify} = require('../research/coverage.cjs');
const {first, novel, feasible} = require('../research/symbolic.cjs');

const id = n => '@auto/' + n;
const initial = first.map((word,i) => ({skill:id(i+1), parts:[...word], born:i+1}));

test('覆盖审计与独立的 76 个单组合可达性判断一致', () => {
  first.forEach((op,i) => {
    for (const word of novel) {
      const result = classify(initial, [[id(i+1)]], word, false, false);
      assert.equal(result, feasible([op], word) ? 'timeout' : 'unretrieved');
    }
  });
});

test('分时检索的构件不能跨窗口拼接，后来同窗可改变归类', () => {
  const split = [[id(1)], [id(4)]];
  assert.equal(classify(initial, split, 'AABB', false, false), 'unretrieved');
  assert.throws(() => classify(initial, split, 'AABB', true, true), /outside/);
  const together = Object.freeze([...split, Object.freeze([id(4),id(1)])]);
  assert.equal(classify(initial, together, 'AABB', false, false), 'timeout');
  assert.equal(classify(initial, together, 'AABB', true, true), 'pass');
});

test('嵌套结构作为整体调用，错误确认与目录不可达分开记录', () => {
  const word = 'ABABABAB';
  assert.equal(classify(initial, [[id(2)]], word, false, false), 'unavailable');
  assert.equal(classify(initial, [[id(2)]], word, true, false), 'wrong');
  const extended = [...initial,{skill:id(5), parts:[id(2),id(2)], born:5}];
  assert.equal(classify(extended, [[id(5)]], word, true, true), 'pass');
  assert.equal(classify(extended, [[id(2)]], word, false, false), 'unretrieved');
});

test('没有行动与只用基础操作的行动可区分，同义串按函数判等', () => {
  assert.equal(classify([], [], 'AB', false, false), 'unretrieved');
  assert.equal(classify([], [[]], 'BAA', true, true), 'pass');
  assert.equal(classify([], [[]], 'A', false, false), 'timeout');
  assert.throws(() => classify([], [], 'A', true, true), /outside/);
  assert.throws(() => classify(initial, [[id(5)]], 'A', false, false));
  assert.throws(() => classify(initial, [[1,2,3,4,5].map(id)], 'A', false, false));
  assert.throws(() => classify([{skill:id(1),parts:[id(2),'A']}], [], 'A', false, false));
});
