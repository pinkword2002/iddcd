'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {chain} = require('../research/chains.cjs');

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

test('链式任务 | 四条独立起步的链，每层增加一步，不能绕开直接前驱', () => {
  const seeds = [0, 1, 0x80000000, 0xffffffff, ...Array.from({length: 32}, (_, i) => 171001 + i)];
  for (const seed of seeds) {
    const tasks = chain(seed);
    assert.equal(tasks.length, 16);
    assert.equal(new Set(tasks.map(t => id(t.word))).size, 16);
    const seen = initial.slice();
    for (const [i, {word, group}] of tasks.entries()) {
      const step = i % 4;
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
