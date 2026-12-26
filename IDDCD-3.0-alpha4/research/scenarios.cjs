'use strict';

// 评测环境独自保留 word 和 group。调用者只把不含类别的情境编号和输入交给主体。
// 延迟与混合顺序用同一份任务表；生成过程从不接收主体状态或试探结果。
const {first, novel, runWord} = require('./symbolic.cjs');
const {random} = require('./worlds.cjs');
const signature = word => runWord(word, 0) + '/' + runWord(word, 1);
const four = novel.filter(word => word.length === 4);
const initial = ['A', 'B', ...first, ...novel].map(signature);

function shuffle(input, rng) {
  const out = input.slice();
  for (let i = out.length - 1; i > 0; i--) {
    const j = Math.floor(rng() * (i + 1));
    [out[i], out[j]] = [out[j], out[i]];
  }
  return out;
}

function select(options, used = new Set(initial), index = 0) {
  if (index === options.length) return [];
  // 双构件的候选优先。若与已选任务同义则换一个，必要时回溯，不重抽基础任务。
  for (const word of options[index]) {
    const key = signature(word);
    if (used.has(key)) continue;
    used.add(key);
    const tail = select(options, used, index + 1);
    if (tail) return [word, ...tail];
    used.delete(key);
  }
  return null;
}

function sequence(seed, kind) {
  if (!Number.isSafeInteger(seed) || seed < 0 || seed >= 2 ** 32)
    throw new RangeError('expected a uint32 seed');
  if (!['mixed', 'lag', 'plain'].includes(kind))
    throw new RangeError('expected mixed, lag or plain');
  const rng = random(seed);
  const base = word => ({word, group: 'base'});
  const extension = word => ({word, group: 'extension'});
  if (kind === 'plain') return shuffle(novel, rng).map(base);

  const pool = shuffle(four, rng).slice(0, 8);
  const pairs = Array.from({length: 4}, (_, i) => pool.slice(i * 2, i * 2 + 2));
  const cross = pairs.map(([x, y]) => shuffle([x + y, y + x], rng));
  const simple = pairs.map(pair => shuffle(pair.flatMap(x =>
    [x + 'A', 'A' + x, x + 'B', 'B' + x]), rng));
  const extra = select([...cross, ...simple]);
  if (!extra) throw new Error('no distinct out-of-range extensions for this sample');
  const mixed = pairs.flatMap((pair, i) => [
    ...pair.map(base), ...shuffle([extra[i], extra[i + 4]], rng).map(extension)
  ]);
  if (kind === 'mixed') return mixed;
  return [...mixed.filter(t => t.group === 'base'),
    ...shuffle(mixed.filter(t => t.group === 'extension'), rng)];
}

module.exports = {sequence};
