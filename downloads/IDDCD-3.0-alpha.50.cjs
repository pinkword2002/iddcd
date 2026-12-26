#!/usr/bin/env node
'use strict';

/**
 * IDDCD 3.0 Alpha 50 | 决策、来源与注意分配的独立复现实验
 * 从本轮保留下来的算法和种子恢复。仅含简化决策环境及其检查。
 * 使用 Node.js 18.17+，无第三方依赖。不读写数据文件。
 */
const assert = require('node:assert/strict');

// 与 IDDCD-3.0-alpha5/research/worlds.cjs 使用同一随机序列。
function random(seed) {
  let s = seed >>> 0;
  return () => {
    let t = s = (s + 0x6D2B79F5) >>> 0;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const sigmoid = x => 1 / (1 + Math.exp(-x));
const logit = p => Math.log(p / (1 - p));
const clip = x => Math.max(-6, Math.min(6, x));
const near = (a, b) => assert.ok(Math.abs(a - b) < 1e-10, a + ' vs ' + b);
const range = n => Array.from({length: n}, (_, i) => i);
const mean = xs => xs.reduce((s, x) => s + x, 0) / xs.length;
const fmt = x => (100 * x).toFixed(2) + '%';
const revised = Object.freeze({compete: true, alpha: .06});

// 同一时刻、同一选项下，root 标识独立观测。转述保留原始标识。
// 内部模拟与记忆重放可用于其他过程，不产生额外的外部观测。
function groups(signals) {
  const seen = new Map();
  for (const event of signals) {
    if (event.kind === 'imagined' || event.kind === 'replay') continue;
    const {origin, vote} = event;
    const root = event.root ?? origin;
    const old = seen.get(root);
    assert.ok(vote === 0 || vote === 1);
    if (old) {
      assert.ok(old.origin === origin && old.vote === vote, '同源内容冲突');
      old.n++;
    } else {
      seen.set(root, {root, origin, vote, n: 1});
    }
  }
  return [...seen.values()];
}

class Kernel {
  constructor(options = revised) {
    this.cfg = options;
    this.prior = options.prior || [.82, .69, .60];
    this.sources = this.prior.map(p => ({slow: p, fast: p, edge: 0}));
    this.history = [.5, .5];
    this.quality = 0;
    this.esteem = .5;
    this.resource = 1;
    this.stress = this.load = this.fatigue = 0;
    this.sadness = this.threat = 0;
    this.count = 0;
    this.watermark = -1;
    this.accepted = new Set();
  }

  snapshot() {
    const cost = this.cfg.noAffect ? 0 : this.sadness + .5 * this.threat;
    const attention = this.cfg.noCapacity ? 1 : this.resource;
    const gain = attention * (1 + .6 * cost);
    const rates = this.sources.map(({fast, slow, edge}, i) => {
      if (this.cfg.mode === 'fixed') return this.prior[i];
      if (this.cfg.mode === 'fast') return fast;
      if (this.cfg.mode === 'slow') return slow;
      const gate = sigmoid(-1.8 + edge * gain);
      return (1 - gate) * slow + gate * fast;
    });
    return {
      rates, slow: this.sources.map(s => s.slow), fast: this.sources.map(s => s.fast),
      expected: this.history.map(q => .1 + .8 * q),
      gate: sigmoid(this.quality)
    };
  }

  propose(signals, j, state, time) {
    const refs = groups(signals).sort((a, b) => a.root === b.root ? 0 : a.root < b.root ? -1 : 1);
    let net = 0;
    for (const e of refs) {
      const r = state.rates[e.origin];
      assert.ok(r > 0 && r < 1);
      // duplicate 仅用于重复计数的反例组。
      net += (2 * e.vote - 1) * logit(r) * (this.cfg.duplicate ? e.n : 1);
    }
    const p = sigmoid(net);
    const h = state.expected[j];
    const choice = this.cfg.compete
      ? state.gate * p + (1 - state.gate) * h
      : sigmoid(net + (this.cfg.history ?? .18) * logit(h));
    return {j, time, token: time * 2 + j, p, choice, refs, state};
  }

  decide(time, signals, reverse = false) {
    const state = this.snapshot();
    const out = [];
    for (const j of reverse ? [1, 0] : [0, 1]) out[j] = this.propose(signals[j], j, state, time);
    const j = +(out[1].choice > out[0].choice);
    return {j, chosen: out[j], out};
  }

  consume(a, y, time, capacity = null) {
    assert.ok(time > a.time, '反馈不得提前');
    if (a.time < Math.max(time, this.watermark) - 64 || this.accepted.has(a.token)) return false;
    assert.ok(y === 0 || y === 1);
    this.watermark = Math.max(time, this.watermark);
    this.accepted.add(a.token);
    if (this.accepted.size > 64) {
      for (const id of this.accepted) {
        if (Math.floor(id / 2) < this.watermark - 64) this.accepted.delete(id);
      }
    }
    // 用行动前冻结的预测计算两种时间尺度各自的预测误差。
    for (const {origin: k, vote} of a.refs) {
      const s = this.sources[k];
      const hit = +(vote === y);
      const fast = a.state.fast[k], slow = a.state.slow[k];
      const ll = Math.log(hit ? fast / slow : (1 - fast) / (1 - slow));
      s.edge = clip(.91 * s.edge + ll);
      s.slow = .967 * s.slow + .030 * hit + .003 * this.prior[k];
      s.fast = .665 * s.fast + .32 * hit + .015 * this.prior[k];
    }
    if (this.cfg.compete) {
      const p = a.p, h = a.state.expected[a.j];
      this.quality = clip(.94 * this.quality + Math.log(y ? p / h : (1 - p) / (1 - h)));
    }

    // 保留 Alpha 31、32、34、35、37 中进入决策或报告的状态分量。
    const loss = 1 - y, surprise = Math.abs(y - a.p);
    this.stress = .64 * this.stress + (1 - .64) * loss;
    this.load = .94 * this.load + .06 * this.stress;
    this.fatigue = .96 * this.fatigue + .12 * (.2 + .5 * surprise) * (1 - this.fatigue);
    this.sadness = .65 * this.sadness + (1 - .65) * loss;
    this.threat = .65 * this.threat + (1 - .65) * surprise;
    this.history[a.j] += (this.cfg.alpha ?? .25) * (y - this.history[a.j]);
    if (++this.count % 8 === 0) {
      const target = .7 * (.5 * this.history[0] + .5 * this.history[1]) + .15;
      this.esteem += .2 * (target - this.esteem);
      this.fatigue *= 1 - .45 * .7;
    }
    const extra = 1 - (1 - .55 * this.stress) * (1 - .60 * this.load);
    const lapse = 1 - (1 - .50 * this.fatigue * this.fatigue) * (1 - extra);
    this.resource = capacity ?? (1 - lapse);
    return true;
  }

  report(frame = 0) {
    return sigmoid(logit(.01 + .98 * this.esteem) + frame);
  }
}

// 环境先生成两个选项各自的潜在结果。模型只接收可见信号和所选项的延迟反馈。
function world(seed, n, kind, copies = 5) {
  const r = random(seed);
  return range(n).map(t => {
    const mid = Math.floor(t / (n / 3)) === 1;
    const rates = kind === 'noise' ? [.5, .5, .5]
      : kind === 'aba' && mid ? [.18, .69, .60] : [.82, .69, .60];
    const prior = kind === 'context' ? (mid ? .18 : .82) : .5;
    const truth = [+(r() < prior), +(r() < 1 - prior)];
    const signals = truth.map(y => {
      const rows = rates.map((q, origin) => ({origin, vote: y ^ +(r() >= q)}));
      for (let i = 0; i < copies; i++) rows.push(rows[2]);
      return rows;
    });
    return {signals, truth};
  });
}

function trial(stream, cfg, sham) {
  const kernel = new Kernel(cfg);
  let wins = 0, brier = 0;
  for (let t = 0; t < stream.length; t++) {
    const {signals, truth} = stream[t];
    const {j, chosen, out} = kernel.decide(4 * t, signals);
    wins += truth[j];
    brier += out.reduce((s, v, i) => s + (v.choice - truth[i]) ** 2, 0) / 2;
    kernel.consume(chosen, (cfg.fake ? sham[t].truth : truth)[j], 4 * t + 2);
  }
  return {success: wins / stream.length, brier: brier / stream.length};
}

function benchmark(seed, n, kind) {
  const arms = {
    fixed: {mode: 'fixed', history: 0}, plain: {history: 0}, revised,
    duplicate: {...revised, duplicate: true}, fake: {...revised, fake: true}
  };
  const totals = Object.fromEntries(Object.keys(arms).map(k => [k, {success: 0, brier: 0}]));
  const differences = [];
  for (let i = 0; i < n; i++) {
    const stream = world(seed + i, 96, kind);
    const sham = world(seed + i + 500000, 96, kind);
    let delta = 0;
    for (const [k, cfg] of Object.entries(arms)) {
      const v = trial(stream, cfg, sham);
      totals[k].success += v.success / n;
      totals[k].brier += v.brier / n;
      if (k === 'revised') delta += v.success;
      if (k === 'fixed') delta -= v.success;
    }
    differences.push(delta);
  }
  const diff = mean(differences);
  const se = Math.sqrt(differences.reduce((s, x) => s + (x - diff) ** 2, 0) / n / (n - 1));
  return {kind, totals, paired95: [diff - 1.96 * se, diff + 1.96 * se]};
}

// 三个来源各有 24 次独立校准记录。历史次数相同，可信度排序等于答对次数排序。
// 本实验中每条可见消息的清晰度都等于 1，有限工作区只接纳排名前两条。
function attention(seed, n) {
  const totals = [0, 0, 0, 0, 0];
  for (let i = 0; i < n; i++) {
    const r = random(seed + i);
    const prior = [.82, .69, .60].map(q => range(24).filter(() => r() < q).length);
    const preferred = prior.indexOf(Math.max(...prior));
    const stream = world(seed + i + 100000, 24, 'stable', 0);
    const outcomes = totals.map((_, mode) => {
      const kernel = new Kernel();
      let wins = 0;
      for (let t = 0; t < stream.length; t++) {
        const {signals, truth} = stream[t];
        const input = signals.map((v, j) => {
          const root = v.map(row => ({...row, root: 6 * t + 3 * j + row.origin}));
          const extra = {...root[preferred], kind: mode >= 3 ? 'replay' : 'relay'};
          const raw = mode === 0 ? root : [...root, extra, extra];
          const pool = mode === 2 || mode === 4 ? groups(raw) : raw;
          return pool.sort((a, b) => prior[b.origin] - prior[a.origin]).slice(0, 2);
        });
        const d = kernel.decide(4 * t, input);
        const y = truth[d.j];
        wins += y;
        kernel.consume(d.chosen, y, 4 * t + 1);
      }
      return wins;
    });
    assert.equal(outcomes[0], outcomes[2]);
    assert.equal(outcomes[0], outcomes[4]);
    outcomes.forEach((x, j) => { totals[j] += x / 24 / n; });
  }
  const [clean, late, early, replay, protectedReplay] = totals;
  return {clean, late, early, replay, protectedReplay};
}

function allocate(kernel, t, input, cost, capacity) {
  assert.ok(capacity >= 0 && cost > 0);
  return cost > capacity
    ? {decision: null, used: 0, free: capacity}
    : {decision: kernel.decide(t, input), used: cost, free: capacity - cost};
}

function invariants(n) {
  const model = new Kernel({...revised, prior: [.8, .8, .8]});
  const event = (origin, vote = 1, kind = 'observed') => ({origin, vote, kind});
  const probability = rows => model.propose(rows, 0, model.snapshot(), 0).p;
  near(probability([event(0), event(0), event(0)]), .8);
  near(probability([event(0), event(1), event(2)]), 64 / 65);
  near(probability([event(0), event(1, 0, 'replay'), event(2, 0, 'imagined')]), .8);
  assert.throws(() => probability([event(0), event(0, 0)]), /同源内容冲突/);

  let changed = 0;
  for (let i = 0; i < n; i++) {
    const [first, next] = world(3910000000 + i, 3, 'aba', 0);
    const a = new Kernel(), b = new Kernel(), c = new Kernel();
    const input = first.signals;
    const u = a.decide(0, input);
    const v = b.decide(0, input.map(rows => rows.slice().reverse()), true);
    const w = c.decide(0, input.map(rows => [...rows, rows[0], {...rows[1], kind: 'replay'}, rows[1]]));
    for (const j of [0, 1]) {
      near(u.out[j].choice, v.out[j].choice);
      near(u.out[j].p, w.out[j].p);
    }
    assert.equal(u.j, v.j);
    assert.equal(u.j, w.j);
    const denied = allocate(c, 0, input, 1, 0);
    assert.equal(denied.decision, null);
    assert.equal(denied.used, 0);
    const allowed = allocate(c, 0, input, 1, 1.5);
    near(allowed.used + allowed.free, 1.5);
    const y = first.truth[u.j];
    assert.throws(() => a.consume(u.chosen, y, 0), /反馈不得提前/);
    assert.ok(a.consume(u.chosen, y, 1));
    assert.ok(b.consume(v.chosen, 1 - y, 1));
    assert.ok(c.consume(w.chosen, y, 1));
    const saved = a.snapshot();
    assert.ok(!a.consume(u.chosen, 1 - y, 2));
    assert.equal(a.count, 1);
    assert.deepEqual(saved, c.snapshot());
    assert.ok(a.report(1) > a.report(0));
    assert.deepEqual(saved, a.snapshot());
    assert.notDeepEqual(saved, b.snapshot());
    changed += +(a.decide(4, next.signals).j !== b.decide(4, next.signals).j);
  }
  return changed;
}

function soak(n, steps) {
  let skipped = 0, updates = 0;
  for (let i = 0; i < n; i++) {
    const m = new Kernel(), r = random(3920000000 + i);
    let first;
    for (let t = 0; t < steps; t++) {
      const time = t * 4, phase = (t >> 8) % 4;
      const feed = range(2).map(() => range(3).map(origin => ({
        origin, vote: phase === 0 ? 0 : phase === 1 ? 1 : +(r() < .5)
      })));
      const {decision} = allocate(m, time, feed, 1, t % 41 === 40 ? 0 : 1 + r());
      if (!decision) { skipped++; continue; }
      first ??= decision.chosen;
      const y = phase === 0 ? 1 : phase === 1 ? 0 : +(r() < .5);
      assert.ok(m.consume(decision.chosen, y, time + 1));
      updates++;
      for (const v of [decision.chosen.p, decision.chosen.choice, m.resource, m.esteem,
                       m.fatigue, m.stress, m.load, m.sadness, m.threat]) {
        assert.ok(v >= 0 && v <= 1 && Number.isFinite(v));
      }
      for (const s of m.sources) {
        assert.ok(s.fast > 0 && s.fast < 1 && s.slow > 0 && s.slow < 1 && Math.abs(s.edge) <= 6);
      }
      assert.ok(Math.abs(m.quality) <= 6 && m.accepted.size <= 64);
    }
    assert.equal(m.consume(first, 1, steps * 4 + 1), false);
  }
  assert.equal(skipped + updates, n * steps);
  return {steps: n * steps, updates, skipped};
}

function main(args) {
  if (args.includes('--help')) {
    console.log('node IDDCD-3.0-alpha.50.cjs [--quick | --full]');
    return;
  }
  const full = args.includes('--full');
  if (args.length > 1 || (args.length && !full && args[0] !== '--quick')) {
    throw Error('参数只能是 --quick 或 --full');
  }
  const n = full ? 4096 : 128;
  console.log('IDDCD 3.0 Alpha 50 · 合成模拟 · 每组轨迹数', n);
  const changed = invariants(n);
  const endurance = full ? soak(16, 16384) : soak(2, 512);
  console.log('反转反馈后下一次改变选择的轨迹数', changed);
  console.log('长程检查', endurance);
  if (full) {
    assert.equal(changed, 922);
    assert.equal(endurance.updates, 255760);
  }

  const rounds = full ? [0, 1] : [0];
  for (const round of rounds) {
    const seed = 3740000000 + round * 100000000;
    const channel = attention(3930000000 + round * 10000000, n);
    console.log('环境起始种子', seed);
    console.log('注意实验', Object.fromEntries(Object.entries(channel).map(([k, v]) => [k, fmt(v)])));
    for (const kind of ['aba', 'stable', 'context', 'noise']) {
      const result = benchmark(seed, n, kind);
      const scores = Object.fromEntries(Object.entries(result.totals).map(([k, v]) => [k, fmt(v.success)]));
      console.log(kind, scores, '修订组减固定组的配对区间', result.paired95.map(fmt));
      if (full && !round && kind === 'aba') {
        near(result.totals.revised.success, .6478551228841136);
        near(channel.early, .6809387207031279);
      }
    }
  }
  console.log('检查通过。模拟用于比较模型假设，不能用于个人心理评估。');
}

module.exports = {Kernel, attention, benchmark, invariants, soak, world, trial};
if (require.main === module) main(process.argv.slice(2));
