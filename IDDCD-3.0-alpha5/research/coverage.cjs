'use strict';
// Offline audit only. Expand the starting catalogue independently of the
// learner. A new binding acquired at the end of this episode cannot help it.
const {runWord} = require('./symbolic.cjs');

function classify(inventions, windows, word, accepted, ok, slots = 4) {
  if (!Number.isInteger(slots) || slots < 2 || slots > 6) throw new RangeError('invalid capacity');
  if (!Array.isArray(inventions) || !Array.isArray(windows) ||
      typeof accepted !== 'boolean' || typeof ok !== 'boolean' || (ok && !accepted))
    throw new TypeError('invalid coverage record');
  const table = new Map([['A','A'], ['B','B']]);
  for (const {skill, parts} of inventions) {
    if (typeof skill !== 'string' || !/^@auto\/[1-9]\d*$/.test(skill) || table.has(skill) ||
        !Array.isArray(parts) || parts.length < 2 || parts.length > 4)
      throw new TypeError('invalid invention');
    let expanded = '';
    for (const id of parts) {
      if (!table.has(id)) throw new TypeError('unknown or forward reference');
      expanded += table.get(id);
    }
    table.set(skill, expanded);
  }
  // All A/B words are affine, so agreement at both 0 and 1 is decisive.
  const zero = runWord(word, 0), one = runWord(word, 1);
  function matches(candidate) {
    try {
      return runWord(candidate, 0) === zero && runWord(candidate, 1) === one;
    } catch (err) {
      // Each primitive is monotone and nondecreasing on nonnegative inputs.
      // An overflowing candidate cannot equal the safe target at both points.
      if (err instanceof RangeError) return false;
      throw err;
    }
  }
  function reachable(basis) {
    return basis.some(left => matches(left) || basis.some(right => matches(left + right)));
  }
  // Never pool windows. Two components seen separately cannot be called together.
  const checked = new Set();
  let found = false;
  for (const ids of windows) {
    if (!Array.isArray(ids) || ids.length > slots || new Set(ids).size !== ids.length)
      throw new TypeError('invalid search window');
    for (const id of ids)
      if (!table.has(id) || id === 'A' || id === 'B') throw new TypeError('unknown window entry');
    const key = ids.slice().sort().join(',');
    if (!found && !checked.has(key)) {
      checked.add(key);
      found = reachable(['A', 'B', ...ids.map(id => table.get(id))]);
    }
  }
  if (ok && !found) throw new Error('success outside all attempted windows');
  if (accepted) return ok ? 'pass' : 'wrong';
  if (found) return 'timeout';
  return reachable([...table.values()]) ? 'unretrieved' : 'unavailable';
}

module.exports = {classify};
