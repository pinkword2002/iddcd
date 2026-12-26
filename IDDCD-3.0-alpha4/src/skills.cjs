'use strict';

// §8 与 §12.4。学习器能比较两步组合，执行器只能读取已安装的规则。
// 基础操作都是仿射函数。压缩为 [a,b] 可避免重复调用组合时的指数展开。
const primitive = new Map([['I', [1, 0]], ['A', [1, 1]], ['B', [2, 0]]]);
const integer = Number.isSafeInteger;
const order = (a, b) => a < b ? -1 : a > b ? 1 : 0;
const byName = (a, b) => order(a.skill, b.skill);
const byCase = (a, b) => order(a.x, b.x) || order(a.y, b.y);
const byPair = (a, b) => order(a[0], b[0]) || order(a[1], b[1]);
const PREFIX = '@auto/';
const isTarget = name => typeof name === 'string' && name.trim() !== '' &&
  !primitive.has(name) && !name.startsWith(PREFIX);
function check(ok, why) { if (!ok) throw new TypeError('skills: ' + why); }
function shape(obj, fields) {
  return obj && typeof obj === 'object' && !Array.isArray(obj)
    && Object.keys(obj).length === fields.length && fields.every(f => Object.hasOwn(obj, f));
}
function sorted(list, compare, valid) {
  check(Array.isArray(list), 'array required');
  for (let i = 0; i < list.length; i++) {
    check(valid(list[i]) && (!i || compare(list[i - 1], list[i]) < 0), 'invalid or unsorted record');
  }
}

function createSkills() { return {version: 0, installed: [], lessons: [], inventions: []}; }

// parts = [first, second]，按从左到右的顺序执行。超出安全整数范围则不可用。
function compose(first, second) {
  if (!first || !second) return null;
  const a = second[0] * first[0], b = second[0] * first[1] + second[1];
  return integer(a) && integer(b) ? [a, b] : null;
}
function evaluate(rule, x) {
  if (!rule) return null;
  const y = rule[0] * x + rule[1];
  return integer(y) ? y : null;
}

// 缺少依赖时保留调用方的结构，恢复依赖后按名称重新解析。
function compile(state) {
  const rules = new Map(state.installed.map(r => [r.skill, r.parts]));
  const ops = new Map(primitive), stack = new Set();
  function resolve(name) {
    if (ops.has(name)) return ops.get(name);
    if (!rules.has(name)) return null;
    check(!stack.has(name), 'cyclic dependency');
    stack.add(name);
    const [one, two] = rules.get(name);
    const rule = compose(resolve(one), resolve(two));
    stack.delete(name);
    ops.set(name, rule);
    return rule;
  }
  for (const key of rules.keys()) resolve(key);
  return ops;
}

// 候选按从左到右顺序执行。只允许基础操作和已有的自主组合。
// 用仿射系数去重，避免在单一输入上恰巧相等的两个程序被误合并。
function programRule(ops, parts) {
  if (!Array.isArray(parts) || !parts.length || parts.length > 4) return null;
  let rule = primitive.get('I');
  for (let i = 0; i < parts.length; i++) {
    if (!Object.hasOwn(parts, i)) return null;
    rule = compose(rule, ops.get(parts[i]));
    if (!rule) return null;
  }
  return rule;
}
const key = op => op[0] + ':' + op[1];

// 依次重建目录。只有已验证的前序结构可作为构件，禁止前向引用和循环。
function checked(state) {
  check(shape(state, ['version', 'installed', 'lessons', 'inventions']) && integer(state.version)
    && state.version >= 0 && Array.isArray(state.lessons) && Array.isArray(state.inventions), 'bad state');
  const names = new Set(state.lessons.map(l => l?.skill));
  const part = id => id === 'A' || id === 'B' || names.has(id);
  const pair = (v, target) => Array.isArray(v) && v.length === 2
    && part(v[0]) && part(v[1]) && !v.includes(target);
  sorted(state.lessons, byName, l => {
    if (!shape(l, ['skill', 'cases', 'candidates']) || !isTarget(l.skill)) return false;
    sorted(l.cases, byCase, p => shape(p, ['x', 'y']) && integer(p.x) && integer(p.y));
    sorted(l.candidates, byPair, v => pair(v, l.skill));
    return l.cases.length > 0 && state.version > 0;
  });
  sorted(state.installed, byName, r => shape(r, ['skill', 'parts', 'born'])
    && names.has(r.skill) && pair(r.parts, r.skill) && integer(r.born)
    && r.born > 0 && r.born <= state.version);
  const lessons = compile(state);
  const auto = new Map([['A', primitive.get('A')], ['B', primitive.get('B')]]);
  const known = new Map([...auto].map(([id, op]) => [key(op), id]));
  let last = 0;
  for (let i = 0; i < state.inventions.length; i++) {
    const row = state.inventions[i];
    check(shape(row, ['skill', 'parts', 'born']) && row.skill === PREFIX + (i + 1) &&
      integer(row.born) && row.born > last && row.born <= state.version &&
      Array.isArray(row.parts) && row.parts.length >= 2, 'bad invention');
    const rule = programRule(auto, row.parts);
    check(rule && !known.has(key(rule)), 'invalid or duplicate program');
    auto.set(row.skill, rule);
    known.set(key(rule), row.skill);
    last = row.born;
  }
  return {lessons, auto, known};
}
function validateSkills(state) {
  checked(state);
  return true;
}

// 闭包只持有此版本的编译产物，可重复评估而不读未来安装的结构。
function makeEvaluator(state) {
  const {auto} = checked(state);
  return (parts, x) => integer(x) ? evaluate(programRule(auto, parts), x) : null;
}

// 反馈所需的证据和稳定性由调用方判断。本层只负责原子安装和语义去重。
function installProgram(state, parts) {
  const {auto, known} = checked(state);
  const rule = programRule(auto, parts);
  check(rule, 'invalid or overflowing program');
  const existing = known.get(key(rule));
  if (existing) return {skills: state, skill: existing, added: false};
  const skill = PREFIX + (state.inventions.length + 1);
  const born = state.version + 1;
  check(integer(born), 'version overflow');
  const skills = structuredClone(state);
  skills.inventions.push({skill, parts: parts.slice(), born});
  skills.version = born;
  return {skills, skill, added: true};
}

// 证据按 (skill,x,y) 去重。相同 x 对应矛盾 y 时，确定性模型没有匹配项。
function learnSkills(state, examples, {install = true} = {}) {
  const {lessons: ops} = checked(state);
  check(Array.isArray(examples) && typeof install === 'boolean', 'examples or install');
  const groups = new Map();
  for (const row of examples) {
    check(isTarget(row?.skill) && integer(row.x) && integer(row.y), 'bad example');
    if (!groups.has(row.skill)) groups.set(row.skill, []);
    groups.get(row.skill).push({x: row.x || 0, y: row.y || 0});
  }

  // 全批共用旧结构快照。新装配的技能只能从下一批起作为构件。
  const basis = [...ops.keys()].filter(id => id !== 'I' && ops.get(id)).sort();
  const next = structuredClone(state);
  const lessons = new Map(next.lessons.map(l => [l.skill, l]));
  const installed = new Set(next.installed.map(r => r.skill));
  let changed = false;
  for (const [skill, rows] of groups) {
    const old = lessons.get(skill);
    const cases = [...(old?.cases ?? []), ...rows].sort(byCase)
      .filter((row, i, all) => !i || byCase(row, all[i - 1]));
    if (old && cases.length === old.cases.length && installed.has(skill)) continue;
    const candidates = [];
    for (const first of basis) for (const second of basis) {
      if (first === skill || second === skill) continue;
      const op = compose(ops.get(first), ops.get(second));
      if (op && cases.every(p => evaluate(op, p.x) === p.y)) candidates.push([first, second]);
    }
    if (!old || cases.length !== old.cases.length ||
        JSON.stringify(old.candidates) !== JSON.stringify(candidates)) {
      lessons.set(skill, {skill, cases, candidates});
      changed = true;
    }
    // 新证据会更新候选。替换已装规则必须显式解除原安装。
    if (install && !installed.has(skill) && candidates.length === 1) {
      next.installed.push({skill, parts: candidates[0].slice(), born: state.version + 1});
      changed = true;
    }
  }
  next.lessons = [...lessons.values()].sort(byName);
  next.installed.sort(byName);
  if (changed) next.version++;
  validateSkills(next);
  return next;
}

function removeSkill(state, skill) {
  validateSkills(state);
  check(isTarget(skill), 'invalid removal');
  const next = structuredClone(state);
  next.installed = next.installed.filter(r => r.skill !== skill);
  if (next.installed.length !== state.installed.length) next.version++;
  validateSkills(next);
  return next;
}

function executeSkill(state, skill, x) {
  const {lessons, auto} = checked(state);
  check(integer(x), 'invalid input');
  return evaluate(auto.get(skill) ?? lessons.get(skill), x);
}

// 研究者只读测试。每项合同必须由同一条已可执行规则完成。
function assess(state, cases) {
  const {lessons, auto} = checked(state);
  check(Array.isArray(cases) && cases.length > 0, 'empty or invalid contract');
  for (const p of cases) check(integer(p?.x) && integer(p.y), 'invalid test case');
  let matched = -1, best = null;
  for (const id of [...primitive.keys(), ...state.installed.map(r => r.skill),
      ...state.inventions.map(r => r.skill)]) {
    const op = auto.get(id) ?? lessons.get(id);
    if (!op) continue;
    let count = 0;
    for (const point of cases) count += Number(evaluate(op, point.x) === point.y);
    if (count > matched) { matched = count; best = id; }
  }
  return {capable: matched === cases.length, matched, total: cases.length, best};
}

module.exports = {createSkills, learnSkills, executeSkill, validateSkills, assess, removeSkill,
  installProgram, makeEvaluator};
