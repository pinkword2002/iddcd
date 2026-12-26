'use strict';

// UDM §6、§12.1。评价事件已经给定；外部路径失败不会在这里变成“不可能”。
// 读出代表本刻可访问的消息。情绪生成不依赖这些消息能否被读出。
const MAX_PENDING = 128;
const appraisalFields = [
  'type', 'id', 'need', 'source', 'target', 'context', 'deadline',
  'judgment', 'confidence', 'doubt', 'phase'
];
const mindFields = ['hope', 'despair', 'visible', 'pending', 'births', 'lastTick', 'dropped'];
const unit = n => Number.isFinite(n) && n >= 0 && n <= 1;
const natural = n => Number.isSafeInteger(n) && n >= 0;
const name = s => typeof s === 'string' && s.trim().length > 0;
const eventKey = e => e.type + ':' + e.id;

function check(condition, label) {
  if (!condition) throw new TypeError('appraisal: ' + label);
}

function exact(row, fields) {
  return row && typeof row === 'object' && !Array.isArray(row) &&
    Object.keys(row).length === fields.length && fields.every(k => Object.hasOwn(row, k));
}

function vector(values, count, valid, label) {
  check(Array.isArray(values) && values.length === count, label);
  for (let i = 0; i < count; i++) check(valid(values[i]), label);
}

function checkAppraisal(e, count) {
  check(natural(count) && exact(e, appraisalFields) && e.type === 'appraisal', 'fields');
  check(name(e.id) && name(e.source) && name(e.target) && name(e.context), 'source / target / context');
  check(natural(e.need) && e.need < count && natural(e.deadline), 'need / deadline');
  check(['possible', 'impossible', 'unknown'].includes(e.judgment), 'judgment');
  check(unit(e.confidence) && typeof e.doubt === 'boolean', 'confidence / doubt');
  check(e.phase === 'mid' || e.phase === 'final', 'phase');
  return true;
}

function checkEvent(e, count) {
  if (e?.type === 'appraisal') return checkAppraisal(e, count);
  if (e?.type === 'result') {
    check(exact(e, ['type', 'id', 'skill', 'x', 'y']) && name(e.id) && name(e.skill) &&
      Number.isSafeInteger(e.x) && Number.isSafeInteger(e.y), 'result');
    return;
  }
  check(e?.type === 'feedback' && exact(e, ['type', 'id', 'edge', 'y', 'need']) &&
    name(e.id) && name(e.edge) && (e.y === 0 || e.y === 1) &&
    natural(e.need) && e.need < count, 'feedback');
}

function createMind(count) {
  check(natural(count) && count > 0, 'need count');
  return {
    hope: Array(count).fill(0), despair: Array(count).fill(0),
    visible: [], pending: [], births: [], lastTick: -1, dropped: 0
  };
}

function validateMind(mind, count) {
  check(natural(count) && count > 0 && exact(mind, mindFields), 'state');
  const stock = v => Number.isFinite(v) && v >= 0;
  vector(mind.hope, count, stock, 'hope');
  vector(mind.despair, count, stock, 'despair');
  check((mind.lastTick === -1 || natural(mind.lastTick)) && natural(mind.dropped), 'clock / drops');
  check(Array.isArray(mind.pending) && mind.pending.length <= MAX_PENDING &&
    Array.isArray(mind.visible) && mind.visible.length <= MAX_PENDING, 'queues');
  const ids = new Set();
  for (const row of [...mind.pending, ...mind.visible]) {
    checkEvent(row, count);
    check(!ids.has(eventKey(row)), 'duplicate message');
    ids.add(eventKey(row));
  }
  check(Array.isArray(mind.births), 'births');
  if (mind.lastTick === -1) {
    check(!ids.size && !mind.births.length && !mind.dropped &&
      !mind.hope.some(Boolean) && !mind.despair.some(Boolean), 'initial state');
  }
  const birthIds = new Set();
  const h = Array(count).fill(0), v = Array(count).fill(0);
  for (const row of mind.births) {
    const { hope, despair, ...event } = row;
    checkAppraisal(event, count);
    check(!birthIds.has(row.id) && unit(hope) && unit(despair) &&
      (hope === 0 || event.judgment === 'possible') &&
      (despair === 0 || event.judgment === 'impossible') &&
      (event.deadline >= mind.lastTick || !(hope || despair)), 'birth');
    birthIds.add(row.id);
    h[row.need] += hope;
    v[row.need] += despair;
  }
  check(h.every((x, i) => x <= mind.hope[i] && v[i] <= mind.despair[i]), 'birth exceeds stock');
  return true;
}

// 每个局部时钟提交一次留存。相同时刻不重复收费或衰减。
function updateMind(mind, {
  t, d, a, events = [], canRead, decay = 0.5, topK = 1, intermediate = false
}) {
  const count = mind.hope.length;
  check(natural(t) && t > mind.lastTick, 'non-increasing clock');
  vector(d, count, unit, 'deficit');
  vector(a, count, unit, 'activation');
  check(unit(decay) && natural(topK) && typeof intermediate === 'boolean' &&
    typeof canRead === 'boolean' && Array.isArray(events), 'controls');

  // 最多读取上一批已有的消息。先到先读，同批优先考虑当前活跃的需要，
  // 同分时用稳定编号裁决。机会不足的项目可等待后续调度。
  const slots = canRead ? topK : 0;
  const visible = mind.pending.slice(0, slots).map(row => ({ ...row }));
  const waiting = mind.pending.slice(slots);
  const ids = new Set(mind.pending.map(eventKey));
  for (const event of events) {
    checkEvent(event, count);
    check(!ids.has(eventKey(event)), 'duplicate message');
    ids.add(eventKey(event));
  }
  const score = e => e.type === 'result' ? 1 : d[e.need] * a[e.need];
  const batch = [...events].sort((u, v) =>
    score(v) - score(u) || (eventKey(u) < eventKey(v) ? -1 : eventKey(u) > eventKey(v) ? 1 : 0));

  // 新生和留存分账。未知、过期和未开放的中间评价仍可被编译。
  const hope = mind.hope.map(x => x * decay);
  const despair = mind.despair.map(x => x * decay);
  const births = [];
  for (const event of batch) {
    if (event.type !== 'appraisal') continue;
    const i = event.need;
    const eligible = t <= event.deadline && (intermediate || event.phase === 'final');
    const amount = eligible ? d[i] * a[i] : 0;
    const h = event.judgment === 'possible' ? amount : 0;
    const v = event.judgment === 'impossible' ? amount : 0;
    hope[i] += h;
    despair[i] += v;
    births.push({ ...event, hope: h, despair: v });
  }

  // 满载时先淘汰最早未读项。单批超过容量时保留该批优先级最高的部分。
  const room = Math.max(0, MAX_PENDING - batch.length);
  const keep = waiting.slice(Math.max(0, waiting.length - room));
  const pending = keep.concat(batch.slice(0, MAX_PENDING)).map(row => ({ ...row }));
  const dropped = mind.dropped + (waiting.length + batch.length - pending.length);
  check(natural(dropped), 'drop counter overflow');
  return { hope, despair, visible, pending, births, lastTick: t, dropped };
}

// 仅在各需要内部组合，再跨需要求和。该选项不覆盖原始的两条情绪记录。
function loadOf(mind, mode) {
  check(['sum', 'net', 'max'].includes(mode), 'load mode');
  return mind.hope.reduce((acc, h, i) => {
    const v = mind.despair[i];
    return acc + (mode === 'net' ? Math.abs(h - v) : mode === 'max' ? Math.max(h, v) : h + v);
  }, 0);
}

module.exports = { createMind, updateMind, validateMind, loadOf, checkAppraisal };
