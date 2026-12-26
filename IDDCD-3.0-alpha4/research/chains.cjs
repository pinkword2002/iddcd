'use strict';

// 只用环境种子和目标函数生成任务。主体是否学会上一层不改变后续呈现。
const {first, novel, runWord} = require('./symbolic.cjs');
const {random} = require('./worlds.cjs');
const key = word => [runWord(word, 0), runWord(word, 1)].join('/');
const initial = ['A', 'B', ...first];
const roots = novel.filter(w => w.length === 4);

// 枚举原始操作的最短长度，排除 BAA 与 AB 这类形式增长、语义未增长的扩展。
const shortest = new Map();
let level = [''];
for (let depth = 1; depth <= 7; depth++) {
  level = level.flatMap(w => [w + 'A', w + 'B']);
  for (const w of level) if (!shortest.has(key(w))) shortest.set(key(w), depth);
}

function options(words) {
  const step = words.length % 4;
  if (!step) return roots.filter(w => !words.includes(w));
  const last = words.at(-1);
  // 即便其他先前目标都已安装，拿走直接前驱后也不能用一至两次调用绕过它。
  const basis = initial.concat(words.slice(0, -1));
  const bypass = new Set(basis.map(key));
  for (const a of basis) for (const b of basis) bypass.add(key(a + b));
  const out = new Map();
  for (const w of [last + 'A', last + 'B', 'A' + last, 'B' + last]) {
    const id = key(w);
    if (shortest.get(id) === 4 + step && !bypass.has(id)) out.set(id, w);
  }
  return [...out.values()];
}

function chain(seed) {
  if (!Number.isSafeInteger(seed) || seed < 0 || seed >= 2 ** 32)
    throw new RangeError('expected a uint32 seed');
  const rng = random(seed);
  // 按种子确定分支次序，碰到死路就回溯，每个分支最多访问一次。
  function extend(words) {
    if (words.length === 16) return words;
    const pool = options(words);
    while (pool.length) {
      const [next] = pool.splice(Math.floor(rng() * pool.length), 1);
      const result = extend(words.concat(next));
      if (result) return result;
    }
    return null;
  }
  const words = extend([]);
  if (!words) throw new Error('no four disjoint chains');
  return words.map((word, i) => ({word, group: i % 4 ? 'extension' : 'base'}));
}

module.exports = {chain};
