'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const {sequence} = require('../research/scenarios.cjs');
const {first, novel, runWord} = require('../research/symbolic.cjs');
const key = w => [runWord(w, -3), runWord(w, 9)].join('/');
const basis = ['A','B', ...first];
const old = new Set([...basis, ...basis.flatMap(x => basis.map(y => x + y))].map(key));
const split = (rows, group) => rows.filter(t => t.group === group).map(t => t.word);

test('任务生成 | 独立种子复现、基础任务排列完整，修改一次结果不会改变后续生成', () => {
  for (const kind of ['mixed', 'lag', 'plain']) {
    const from = sequence(0, kind);
    assert.deepEqual(from, sequence(0, kind));
    assert.notDeepEqual(from, sequence(1, kind));
    from[0].word = 'bad';
    assert.notEqual(sequence(0, kind)[0].word, 'bad');
  }
  for (const seed of [0, 21, 1000, 2**32-1]) {
    const rows = sequence(seed, 'plain');
    assert.equal(rows.length, 19);
    assert.deepEqual(split(rows, 'base').sort(), [...novel].sort());
  }
  assert.throws(() => sequence(0, 'future'));
  for (const n of [-1, .1, 2**32, NaN]) assert.throws(() => sequence(n, 'mixed'));
});

test('任务生成 | 混合和延迟覆盖相同的十六种函数，四段各含两项基础和两种扩展', () => {
  for (let seed = 0; seed < 512; seed++) {
    const m = sequence(seed, 'mixed'), l = sequence(seed, 'lag');
    assert.equal(m.length, 16);
    assert.equal(l.length, 16);
    assert.equal(new Set(m.map(t => key(t.word))).size, 16);
    assert.deepEqual(l.slice(0, 8), m.filter(t => t.group === 'base'));
    assert.deepEqual(l.slice(8).map(t => t.word).sort(), split(m, 'extension').sort());
    assert.ok(l.slice(8).every(t => t.group === 'extension'));
    for (let i = 0; i < 16; i += 4) {
      const [x, y, p, q] = m.slice(i, i + 4);
      for (const t of [x, y]) {
        assert.equal(t.group, 'base');
        assert.ok(novel.includes(t.word) && t.word.length === 4 && old.has(key(t.word)));
      }
      for (const t of [p, q]) {
        assert.equal(t.group, 'extension');
        assert.ok(!old.has(key(t.word)));
      }
      const [one, two] = [p.word, q.word].sort((a,b) => a.length - b.length);
      assert.ok([x.word + y.word, y.word + x.word].includes(two));
      assert.ok([x.word, y.word].some(w => ['A','B'].some(op =>
        one === op + w || one === w + op)));
    }
  }
});

test('任务生成 | 从已出现的目标及初始库再组合两项，训练区间不会出现不同函数的单点碰撞', () => {
  // 每个可能的构件最多 8 个字母，串长至多 16。对 ax+b 有 0 ≤ b/a ≤ 16。
  // 若 a<c，斜率均为 2 的幂，故 c−a≥a。当 x>16 时 ax+b < cx，函数可区分。
  for (const kind of ['mixed', 'lag', 'plain']) {
    const words = [...basis, ...sequence(1234,kind).map(t => t.word)];
    const programs = [...words, ...words.flatMap(x => words.map(y => x+y))];
    const distinct = new Set(programs.map(key)).size;
    for (let x = 50; x <= 92; x++)
      assert.equal(new Set(programs.map(w => runWord(w, x))).size, distinct);
  }
});
