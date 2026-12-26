'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {chain, series} = require('../research/chains.cjs');

// 独立计算 ax+b。每个 A 对 b 的贡献为 1,2,...,a 中的某个二次幂。
// 最少用 floor(b/a) 个 a，再把余数按二进制展开。B 的次数固定为 log2(a)。
function affine(word) {
  let a = 1, b = 0;
  for (const letter of word) {
    if (letter === 'A') b++;
    else { a *= 2; b *= 2; }
  }
  return [a, b];
}
const id = word => affine(word).join('/');
function minimum(word) {
  const [a, b] = affine(word);
  return Math.log2(a) + Math.floor(b / a) + (b % a).toString(2).replaceAll('0', '').length;
}
const initial = ['A', 'B', 'AA', 'AB', 'BA', 'BB'];
const reachable = (basis, word) => {
  const target = id(word);
  return basis.some(x => id(x) === target || basis.some(y => id(x + y) === target));
};

function audit(tasks, seed, levels, count) {
  assert.equal(tasks.length, count);
  assert.equal(new Set(tasks.map(t => id(t.word))).size, count);
  assert.equal(tasks.filter(t => t.group === 'base').length, count / levels);
  const seen = initial.slice();
  for (const [i, {word, group}] of tasks.entries()) {
    const step = i % levels;
    assert.match(word, /^[AB]+$/);
    assert.equal(minimum(word), 4 + step);
    assert.equal(group, step ? 'extension' : 'base');
    assert.equal(reachable(initial, word), step === 0);
    if (step) {
      const prev = seen.at(-1);
      assert.ok(['A','B'].some(op => word === op + prev || word === prev + op));
      assert.ok(reachable(['A','B',prev], word));
      assert.ok(!reachable(seen.slice(0, -1), word), seed + ' ' + word);
    }
    seen.push(word);
  }
}

const seeds = start => [0, 1, 0x80000000, 0xffffffff, ...Array.from({length:32}, (_,i) => start+i)];
test('链式任务 | 四条独立起步的链，每层增加一步，不能绕开直接前驱', () => {
  for (const seed of seeds(171001)) audit(chain(seed), seed, 4, 16);
  // 固定 Alpha 4 的一条轨迹，避免两个接口同时改变而掩盖兼容性问题。
  assert.deepEqual(chain(171001).map(t => t.word), [
    'AAAB','AAABB','AAAABB','AAAABBA','BBBA','BBBBA','BBBBAB','ABBBBAB',
    'BABA','ABABA','ABABAB','AABABAB','ABBA','ABBAB','AABBAB','AABBABA'
  ]);
});

test('链式任务 | 只接受无符号 32 位种子，生成结果互不影响', () => {
  const a = chain(0), b = chain(1);
  assert.notDeepEqual(a, b);
  assert.deepEqual(a, chain(0));
  a[0].word = 'modified';
  assert.notEqual(chain(0)[0].word, 'modified');
  for (const seed of [-1, 1.5, 2**32, NaN, Infinity, '1', undefined])
    assert.throws(() => chain(seed), RangeError);
});

test('等题数链式任务 | 两、四、六层均有十二个不同目标，每层都需要直接前驱', () => {
  for (const seed of seeds(251001)) for (const levels of [2,4,6]) {
    const tasks = series(seed, levels);
    audit(tasks, seed, levels, 12);
    if (levels === 4) assert.deepEqual(tasks, chain(seed).slice(0, 12));
    assert.deepEqual(series(seed, levels), tasks);
  }
});

test('等题数链式任务 | 拒绝非法层数与种子，不共享可变结果', () => {
  for (const levels of [0,1,3,5,8,2.5,'4',null,undefined,NaN])
    assert.throws(() => series(0,levels), RangeError);
  for (const levels of [2,4,6]) {
    for (const seed of [-1,1.5,2**32,NaN,Infinity,'1',undefined])
      assert.throws(() => series(seed,levels), RangeError);
    const a = series(0,levels);
    assert.notDeepEqual(a, series(1,levels));
    a[0].word = 'modified';
    assert.notEqual(series(0,levels)[0].word, 'modified');
  }
});
