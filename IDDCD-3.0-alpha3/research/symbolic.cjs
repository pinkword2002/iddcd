'use strict';

// 独立可达性对照。只使用基础操作的数学定义，不读取主体、学习记录或评测答案。
// 串按从左到右执行。一次调用可以是一个基础操作，也可以是一个已学的完整串。
const first = Object.freeze(['AA', 'AB', 'BA', 'BB']);

function runWord(word, x) {
  if (typeof word !== 'string' || !/^[AB]+$/.test(word) || !Number.isSafeInteger(x))
    throw new TypeError('expected an A/B word and a safe integer');
  for (const op of word) {
    x = op === 'A' ? x + 1 : 2 * x;
    if (!Number.isSafeInteger(x)) throw new RangeError('unsafe intermediate value');
  }
  return x;
}

// 所有基础操作的复合都是仿射函数，故在 0 和 1 两点的值唯一标识其语义。
// 先按调用次数、再按字典序生成。重复语义只保留首次出现的串。
// 两个相同函数接上相同后缀仍然相同，保留较短代表不会遗漏可达函数。
function signature(word) {
  return runWord(word, 0) + ',' + runWord(word, 1);
}

function reachable(prereqs, depth) {
  if (!Array.isArray(prereqs) || !prereqs.every(w => first.includes(w)))
    throw new TypeError('prerequisites must be two-operation A/B words');
  if (!Number.isSafeInteger(depth) || depth < 0 || depth > 4)
    throw new RangeError('enumeration supports 0 to 4 calls');
  const options = ['A', 'B', ...new Set(prereqs)].sort();
  const seen = new Map();
  let frontier = [''];
  for (let level = 0; level < depth; level++) {
    const next = [];
    for (const prefix of frontier) for (const op of options) {
      const word = prefix + op;
      const key = signature(word);
      if (seen.has(key)) continue;
      seen.set(key, word);
      next.push(word);
    }
    frontier = next;
  }
  return seen;
}

const elementary = reachable([], 2);
const novel = Object.freeze([...reachable([], 4)]
  .filter(([key]) => !elementary.has(key))
  .map(([, word]) => word));

function feasible(prereqs, target, depth = 2) {
  return reachable(prereqs, depth).has(signature(target));
}

const total = cells => cells.reduce((sum, cell) => sum + cell, 0);
function coverage(cells) {
  const hits = total(cells);
  return {hits, total: cells.length, rate: hits / cells.length};
}

function summary() {
  const row = (pre, targets, depth = 2) => targets.map(t => Number(feasible(pre, t, depth)));
  const matrix = first.map(w => row([w], novel));
  const columnTotals = novel.map((_, j) => total(matrix.map(r => r[j])));
  const squareTargets = first.map(w => w + w);
  return {
    first, novel, matrix, rowTotals: matrix.map(total), columnTotals,
    oneMacro: coverage(matrix.flat()),
    unionAcrossSubjects: coverage(columnTotals.map(n => Number(n > 0))),
    squareTargets, squareMatrix: first.map(w => row([w], squareTargets)),
    baseTwo: coverage(row([], novel)),
    baseFour: coverage(row([], novel, 4)),
    allFour: coverage(row(first, novel))
  };
}

module.exports = {first, novel, runWord, feasible, summary};
if (require.main === module) console.log(JSON.stringify(summary(), null, 2));
