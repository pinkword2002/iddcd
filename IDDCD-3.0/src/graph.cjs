'use strict';

// 一个图版本对应一次非空的证据提交，版本计数不用于判定能力获得。
const RATE_SLOW = 0.10, RATE_FAST = 0.40, DISCOUNT = 0.85;
const natural = x => Number.isSafeInteger(x) && x >= 0;
const unit = x => Number.isFinite(x) && x >= 0 && x <= 1;
const name = x => typeof x === 'string' && x.trim() !== '' && x.length <= 128;
function check(ok, why) {
  if (!ok) throw new RangeError('graph: ' + why);
}
function shape(obj, fields) {
  return obj && typeof obj === 'object' && !Array.isArray(obj)
    && Object.keys(obj).length === fields.length && fields.every(k => Object.hasOwn(obj, k));
}
const FIELDS = ['id','from','to','need','n','s','w','eta','last','fast','slow','advantage','shadowAt'];

function validateGraph(graph, needCount) {
  check(needCount === undefined || (natural(needCount) && needCount > 0), 'needCount');
  check(shape(graph, ['version', 'edges']) && natural(graph.version) && Array.isArray(graph.edges), 'schema');
  const ids = new Set();
  let delivered = 0;
  for (const e of graph.edges) {
    check(shape(e, FIELDS) && name(e.id) && name(e.from) && name(e.to), 'edge schema');
    check(!ids.has(e.id), 'duplicate id');
    ids.add(e.id);
    check(e.need === null || (natural(e.need) && (needCount === undefined || e.need < needCount)), 'need');
    check(natural(e.n) && natural(e.s) && e.s <= e.n && (e.need !== null || !e.n), 'counts');
    check(e.n ? natural(e.last) : e.last === null, 'last');
    check(unit(e.w) && unit(e.eta) && unit(e.fast) && unit(e.slow), 'estimates');
    check(Number.isFinite(e.advantage) && Math.abs(e.advantage) <= 10 + 1e-10, 'advantage');
    check(e.shadowAt === null || (e.n && natural(e.shadowAt) && e.shadowAt <= e.last), 'shadowAt');
    delivered += e.n;
  }
  check(graph.version <= delivered && (graph.version > 0 || !delivered), 'version');
  return true;
}

function createGraph(edges) {
  check(Array.isArray(edges), 'edges');
  // 只引入已知拓扑，环境的开奖参数或评价者信息不能通过对象展开进入图。
  const graph = {version: 0, edges: edges.map(({id, from, to, need}) => ({
    id, from, to, need, n: 0, s: 0, w: 0.5, eta: 0.25, last: null,
    fast: 0.5, slow: 0.5, advantage: 0, shadowAt: null
  }))};
  validateGraph(graph);
  return graph;
}

// 同批到达的结果共享旧参数。计数逐条累计，每条边学习一次批均值。
function learn(edge, batch, t, mode) {
  const {n, s, eligible, hits} = batch;
  const next = {...edge, n: edge.n + n, s: edge.s + s, last: t};
  check(natural(next.n), 'evidence overflow');
  if (mode === 'frozen') return next; // 证据仍记录，仅冻结路径估计与学习机制。
  const delta = s / n - edge.w;
  const gain = mode === 'fixed' ? 0.25 : edge.eta;
  next.w = edge.w + gain * delta;
  if (mode === 'adaptive') {
    const mae = (s * (1 - edge.w) + (n - s) * edge.w) / n;
    next.eta = 0.9 * edge.eta + 0.1 * (0.10 + 0.60 * mae);
  } else if (mode === 'fixed') {
    next.eta = gain;
  } else if (mode === 'meta') {
    // 只用影子生成之后发起的同路径尝试评分。并发在途的旧结果不能评判新规则。
    if (eligible) {
      const y = hits / eligible;
      // 两组平方误差均值作差时，组内方差抵消。
      next.advantage = 0.9 * edge.advantage + (y-edge.slow)**2 - (y-edge.fast)**2;
      next.eta = RATE_SLOW + (RATE_FAST-RATE_SLOW) / (1 + Math.exp(-4 * next.advantage));
    }
    if (edge.shadowAt === null || eligible) {
      next.fast = edge.w + RATE_FAST * delta;
      next.slow = edge.w + RATE_SLOW * delta;
      next.shadowAt = t;
    }
  }
  return next;
}

function updateGraph(graph, feedback, t, {learning = 'adaptive'} = {}) {
  check(natural(t) && Array.isArray(feedback), 'feedback clock');
  check(['adaptive', 'fixed', 'meta', 'frozen'].includes(learning), 'learning');
  const lookup = new Map(graph.edges.map(e => [e.id, e]));
  const batches = new Map();
  for (const row of feedback) {
    check(row && lookup.has(row.id) && (row.y === 0 || row.y === 1) &&
      natural(row.at) && row.at <= t, 'feedback');
    const edge = lookup.get(row.id);
    if (edge.need === null) continue; // 确定性通行不提供补给成败证据。
    check(edge.last === null || edge.last <= t, 'delivery order');
    const b = batches.get(row.id) ?? {n: 0, s: 0, eligible: 0, hits: 0};
    b.n++;
    b.s += row.y;
    if (edge.shadowAt !== null && row.at > edge.shadowAt) {
      b.eligible++;
      b.hits += row.y;
    }
    batches.set(row.id, b);
  }
  const version = graph.version + Number(batches.size > 0);
  check(natural(version), 'version overflow');
  return {version, edges: graph.edges.map(e => batches.has(e.id)
    ? learn(e, batches.get(e.id), t, learning) : {...e})};
}

function evidenceWeight(e, t, retry) {
  if (e.need === null) return 1;
  let extra = 0;
  if (e.n) {
    check(t >= e.last, 'prediction before observation');
    if (retry === 'timed') extra = 0.15 * Math.min(1, (t - e.last) / 12);
    if (retry === 'constant') extra = 0.15;
  }
  return e.w + 0.35 / Math.sqrt(1 + e.n) + extra;
}

const none = () => ({weight: 0, plan: 0, goal: null, steps: null});
function extend(tail) {
  return tail && tail.goal !== null
    ? {weight: DISCOUNT * tail.weight, plan: DISCOUNT * tail.plan, goal: tail.goal, steps: tail.steps + 1}
    : none();
}
function better(a, b) {
  if (a.goal === null) return false;
  if (!b || a.weight !== b.weight) return !b || a.weight > b.weight;
  return a.steps !== b.steps ? a.steps < b.steps : a.goal < b.goal;
}

// 仅给出每个当前动作的方向权重。机会、动力、资源、启动阈值和执行均由核心统一处理。
function advise(graph, {position, t, d, a, options = {}}) {
  const {policy = 'joint', retry = 'none', horizon = 8} = options;
  check(name(position) && natural(t) && natural(horizon) && horizon > 0 && horizon <= 64, 'decision context');
  check(['learn', 'joint', 'plan'].includes(policy), 'policy');
  check(['none', 'timed', 'constant'].includes(retry), 'retry');
  check(Array.isArray(d) && Array.isArray(a) && d.length > 0 && d.length === a.length, 'needs');
  for (let i = 0; i < d.length; i++) check(unit(d[i]) && unit(a[i]), 'need state');
  const here = graph.edges.filter(e => e.from === position)
    .sort((x,y) => x.id < y.id ? -1 : x.id > y.id ? 1 : 0);
  if (policy === 'learn') {
    return here.map(e => ({id: e.id, weight: evidenceWeight(e, t, retry), plan: 0,
      goal: e.need === null ? null : e.id, steps: e.need === null ? null : 1}));
  }

  // 先给所有已知终点估值，再逐层沿通行边反传。当前缺失为零时仍可利用留存动力。
  // 0.25、0.75 与折扣为待检验的工程参数。候选权重不是成功概率。
  const terminal = new Map();
  const transit = [];
  let best = new Map();
  for (const e of graph.edges) {
    if (e.need === null) {
      transit.push(e);
      continue;
    }
    check(e.need < d.length, 'unknown need');
    const plan = 0.25 + 0.75 * d[e.need] * a[e.need];
    const weight = policy === 'joint' ? plan * evidenceWeight(e, t, retry) : plan;
    const path = {weight, plan, goal: e.id, steps: 1};
    terminal.set(e.id, path);
    if (better(path, best.get(e.from))) best.set(e.from, path);
  }
  // 首条边由调用方指定，余下路径至多 horizon - 1 步。正折扣使有环路径无额外优势。
  for (let h = 2; h < horizon && h <= transit.length + 1; h++) {
    const next = new Map(best);
    let changed = false;
    for (const e of transit) {
      const path = extend(best.get(e.to));
      if (better(path, next.get(e.from))) {
        next.set(e.from, path);
        changed = true;
      }
    }
    if (!changed) break;
    best = next;
  }
  return here.map(e => ({id: e.id, ...(terminal.get(e.id) ??
    (horizon > 1 ? extend(best.get(e.to)) : none()))}));
}

module.exports = {createGraph, updateGraph, advise, validateGraph};
