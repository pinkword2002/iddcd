'use strict';

const {test} = require('node:test');
const assert = require('node:assert/strict');
const {createSkills, learnSkills, executeSkill, validateSkills, assess, removeSkill}
  = require('../src/skills.cjs');

const lesson = (skill, f, xs) => xs.map(x => ({skill, x, y: f(x)}));
const first = lesson('C', x => 2 * (x + 1), [1, 3]);
const second = lesson('D', x => 4 * x + 6, [0, 3]);
const contract = [0, 2, 4, 5].map(x => ({x, y: 2 * (x + 1)}));

test('识别、安装和只读测试分别进行', () => {
  const start = createSkills();
  assert.equal(assess(start, contract).matched, 0);
  const a = learnSkills(start, [first[0]]);
  assert.deepEqual(a.lessons[0].candidates, [['A', 'B'], ['B', 'B']]);
  const b = learnSkills(a, [first[1]], {install: false});
  assert.deepEqual(b.lessons[0].candidates, [['A', 'B']]);
  assert.equal(executeSkill(b, 'C', 7), null);
  assert.equal(assess(b, contract).capable, false);
  const c = learnSkills(b, first);
  const frozen = JSON.stringify(c);
  assert.deepEqual(assess(c, contract), {capable: true, matched: 4, total: 4, best: 'C'});
  assert.equal(executeSkill(c, 'C', 7), 16);
  assert.equal(JSON.stringify(c), frozen);
  assert.deepEqual(start, createSkills());
  assert.deepEqual(b.installed, []);
});

test('同刻去重、顺序无关，新协调操作不能同刻参与下一次学习', () => {
  const batch = [...first, ...second];
  const x = learnSkills(createSkills(), [...batch, ...first]);
  const y = learnSkills(createSkills(), batch.reverse());
  assert.deepEqual(x, y);
  assert.deepEqual(x.installed.map(o => o.skill), ['C']);
  assert.equal(executeSkill(x, 'D', 5), null);
  assert.deepEqual(learnSkills(x, first), x);
  const z = learnSkills(x, second);
  assert.deepEqual(z.installed[1].parts, ['C', 'C']);
  assert.equal(executeSkill(z, 'D', 5), 26);
  assert.deepEqual(learnSkills(z, second), z);
});

test('解除安装会影响关联功能，重新学习后可以恢复', () => {
  const a = learnSkills(learnSkills(createSkills(), first), second);
  const b = removeSkill(a, 'C');
  assert.equal(executeSkill(b, 'D', 7), null);
  assert.equal(executeSkill(b, 'C', 7), null);
  assert.deepEqual(b.installed, [a.installed[1]]);
  assert.equal(executeSkill(a, 'D', 7), 34);
  const c = learnSkills(JSON.parse(JSON.stringify(b)), first);
  assert.equal(executeSkill(c, 'D', 7), 34);
  assert.ok(c.installed[0].born > a.installed[0].born);
  assert.deepEqual(c.installed[1], a.installed[1]);
});

test('同一合同不能在不同输入间切换规则，恒等与基础操作独立可用', () => {
  const s = createSkills();
  const r = assess(s, [{x: 0, y: 1}, {x: 3, y: 6}]);
  assert.equal(r.matched, 1);
  assert.equal(r.capable, false);
  assert.equal(assess(s, [{x: 5, y: 5}]).best, 'I');
  assert.equal(executeSkill(s, 'A', -2), -1);
  assert.equal(executeSkill(s, 'B', 6), 12);
  assert.equal(executeSkill(s, 'B', Number.MAX_SAFE_INTEGER), null);
  assert.equal(executeSkill(s, 'missing', 5), null);
});

test('四种基础组合均可从新示例识别，不为矛盾的示例安装规则', () => {
  for (const p of ['A', 'B']) for (const q of ['A', 'B']) {
    const s = createSkills();
    const f = x => executeSkill(s, q, executeSkill(s, p, x));
    const learned = learnSkills(s, lesson('组合', f, [-3, 9]));
    assert.deepEqual(learned.installed[0].parts, [p, q]);
    assert.equal(executeSkill(learned, '组合', 35), f(35));
  }
  const conflict = learnSkills(createSkills(), [...first, {...first[1], y: 9}]);
  assert.deepEqual(conflict.lessons[0].candidates, []);
  assert.deepEqual(conflict.installed, []);
});

test('拒绝非法示例、空合同和损坏的结构快照', () => {
  const s = learnSkills(learnSkills(createSkills(), first), second);
  assert.throws(() => learnSkills(s, [{skill: 'A', x: 0, y: 5}]));
  assert.throws(() => learnSkills(s, [{skill: 'op', x: 1, y: NaN}]));
  assert.throws(() => assess(s, []));
  assert.throws(() => removeSkill(s, 'B'));
  const cycle = structuredClone(s);
  cycle.installed[0].parts[0] = 'D';
  assert.throws(() => validateSkills(cycle), /cyclic/);
  const damaged = structuredClone(s);
  damaged.installed[0].born = s.version + 1;
  assert.throws(() => validateSkills(damaged));
  assert.throws(() => validateSkills({...s, answer: 42}));
});
