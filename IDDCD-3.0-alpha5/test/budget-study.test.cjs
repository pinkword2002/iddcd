'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {version} = require('..');
const {path} = require('../research/budget.cjs');
const protocol = require('../research/budget-protocol.json');
const study = require('../research/budget.json');
const {protocol:replication} = require('../research/scarcity.cjs');
const scarcity = require('../research/scarcity.json');
const {sequence} = require('../research/scenarios.cjs');
const {chain} = require('../research/chains.cjs');
const {first, runWord} = require('../research/symbolic.cjs');
const sum = xs => xs.reduce((a,b) => a + b, 0);
const code = {P:'pass', T:'timeout', A:'unavailable', R:'unretrieved', W:'wrong'};

test('预算研究 | 正式协议、独立种子和全部条件', () => {
  const n = protocol.count;
  assert.equal(study.quick, false);
  assert.equal(version, '3.0.0-alpha.5');
  assert.deepEqual(study.protocol, protocol);
  assert.equal(protocol.version, version);
  assert.equal(n, 32);
  assert.equal(study.cells.length, 8);
  assert.equal(Object.keys(protocol.arms).length, 7);
  assert.deepEqual(protocol.arms.fixed25, {window:'rotate',span:25});
  assert.deepEqual(study.cells.map(c => [c.world,c.budget,c.price]), protocol.conditions);
  for (const k of ['subject','environment'])
    assert.ok(Math.abs(protocol.seeds.legacy[k] - protocol.seeds.chain[k]) >= n);
});

test('低预算复核 | 新种子与主研究分离，三种策略在相同条件下比较', () => {
  assert.equal(scarcity.quick, false);
  assert.deepEqual(scarcity.protocol, replication);
  assert.equal(replication.version, version);
  assert.equal(replication.count, 64);
  assert.deepEqual(replication.probes, protocol.probes);
  assert.deepEqual(replication.conditions, [['mixed',34,2],['chain',34,2]]);
  assert.deepEqual(scarcity.cells.map(c => [c.world,c.budget,c.price]), replication.conditions);
  assert.deepEqual(replication.arms, {
    fixed25:protocol.arms.fixed25, fixed15:{window:'rotate',span:15}, budget:protocol.arms.budget
  });
  assert.deepEqual(replication.comparisons, [
    ['budget','fixed25'], ['budget','fixed15'], ['fixed15','fixed25']
  ]);
  const used = new Set();
  for (const p of [protocol,replication]) for (const seeds of Object.values(p.seeds)) {
    for (const start of [seeds.subject,seeds.environment]) for (let i=0; i<p.count; i++) {
      assert.ok(!used.has(start+i));
      used.add(start+i);
    }
  }
});

// 用测试点重建仿射系数，直接合成至多两个构件，独立核对不可达分类。
const affine = w => [runWord(w, 1) - runWord(w, 0), runWord(w, 0)];
function reachable(macros, [a,b]) {
  const basis = [[1,1],[2,0], ...macros];
  return basis.some(([s,t]) => (s === a && t === b) ||
    basis.some(([u,v]) => s*u === a && t*u+v === b));
}

function auditArm(row, tasks, {world,price,budget}, spec, n) {
  const empty = () => ({n:0,pass:0,timeout:0,unavailable:0,unretrieved:0,wrong:0});
  const groups = {base:empty(),extension:empty()}, levels = [0,0,0,0];
  const length = world === 'plain' ? 19 : 16;
  assert.equal(row.n, n * length);
  assert.equal(row.base.n, n * ({plain:19,mixed:8,lag:8,chain:4})[world]);
  assert.equal(row.extension.n, row.n - row.base.n);
  assert.equal(row.bySeed.length, n);
  let requiredCredits = 0;
  const passes = row.bySeed.map(({results,spent}, k) => {
    assert.equal(results.length, length);
    assert.ok(Number.isSafeInteger(spent) && spent >= 2*length && spent <= length*budget);
    const known = first.map(affine);
    for (const [i,{word,group}] of tasks[k].entries()) {
      const c = results[i], target = affine(word);
      assert.ok(Object.hasOwn(code,c));
      groups[group].n++;
      groups[group][code[c]]++;
      assert.equal(c === 'A', !reachable(known,target));
      if (world === 'chain' && i%4) assert.equal(c === 'A', results[i-1] !== 'P');
      if (c === 'P' || c === 'T')
        assert.ok(reachable(known.slice(0,4),target) || reachable(known.slice(-4),target));
      if (c === 'P') {
        // 只靠两组共有构件无法完成时，至少有一条可判别的确认记录。
        if (!reachable(known.slice(-4).filter(v => known.indexOf(v)<4),target)) requiredCredits++;
        levels[i%4]++;
        known.push(target);
      }
    }
    return known.length - first.length;
  });
  for (const group of Object.keys(groups)) assert.deepEqual(row[group], groups[group]);
  if (world === 'chain') assert.deepEqual(row.levels, levels);
  assert.deepEqual(row.perSeed, passes);
  assert.equal(row.pass, sum(passes));
  assert.equal(row.retained, 4*n + row.pass);
  assert.ok(requiredCredits <= row.adaptations && row.adaptations <= row.pass);
  assert.equal(row.spent, sum(row.bySeed.map(x => x.spent)));
  assert.equal(row.spent, row.n + row.attempts + row.missed + price*row.switches);
  assert.equal(row.trainingSpent, row.trainingAttempts + 4*n);
  assert.equal(row.totalSpent, row.trainingSpent + row.spent);
  assert.ok(row.calls >= row.attempts && row.calls <= 2*row.attempts && row.atoms >= row.calls);
  if (spec.window === 'rotate') assert.equal(row.recentFirst, 0);
  assert.equal(row.switches, sum(Object.values(row.switchReasons)));
  assert.equal(row.switchReasons.periodic, spec.span ? row.switches : 0);
  if (spec.timing !== 'budget') assert.equal(row.switchReasons.reserve, 0);
  const {first:early,recent,failedTasks} = row.losses;
  assert.ok(early <= row.n && recent <= row.n && failedTasks <= row.n-row.pass);
  assert.ok(failedTasks <= early+recent && early+recent <= row.switches + row.n);
  if (spec.span) assert.equal(early+recent+row.depleted, 0);
}

// 主样例回执逐项交付，每笔学习都应引用上一条可判别确认留下的历史。
function auditLearning(sample) {
  const slots = ['','0','1','00','01','10','11'];
  const state = {history:'',evidence:0,slow:.5,fast:slots.map(() => .5),advantage:0};
  for (const [i,l] of sample.logs.entries()) for (const e of l.changes) {
    assert.equal(e.context,'t'+i);
    assert.equal(e.history,state.history);
    assert.equal(e.signal,Number(e.side === 'recent'));
    const j = slots.indexOf(e.history), y = e.signal;
    assert.equal(e.surprise,(state.slow-y)**2 - (state.fast[j]-y)**2);
    state.advantage = Math.max(-8,Math.min(8,.9*state.advantage+e.surprise));
    state.fast[j] += e.etaFast*(y-state.fast[j]);
    state.slow += e.etaSlow*(y-state.slow);
    state.evidence++;
    state.history = (state.history+y).slice(-2);
  }
  assert.deepEqual(sample.org,state);
}

function compare(a,b,n) {
  const d = a.perSeed.map((v,i) => v - b.perSeed[i]);
  const mean = sum(d) / n;
  const se = Math.sqrt(sum(d.map(x => (x-mean)**2)) / (n*(n-1)));
  return {mean,se,win:d.filter(x => x>0).length,tie:d.filter(x => x===0).length,
    loss:d.filter(x => x<0).length};
}

function checkCell(label, plan, cell) {
  const n = plan.count;
  const {world,budget,price,arms,sample} = cell;
  test(label + ' | 逐任务审计与整条轨迹配对 ' + [world,budget,price].join('/'), () => {
    const {subject,environment} = plan.seeds[world === 'chain' ? 'chain' : 'legacy'];
    const tasks = Array.from({length:n}, (_,k) =>
      world === 'chain' ? chain(environment+k) : sequence(environment+k,world));
    assert.deepEqual(Object.keys(arms), Object.keys(plan.arms));
    for (const [arm,spec] of Object.entries(plan.arms)) {
      auditArm(arms[arm], tasks, cell, spec, n);
      assert.equal(arms[arm].trainingSpent, arms.fixed25.trainingSpent);
    }
    const pairs = plan.comparisons.map(([a,b]) => [a+'-'+b,compare(arms[a],arms[b],n)]);
    assert.deepEqual(cell.comparisons, Object.fromEntries(pairs));
    assert.equal(sample.subjectSeed,subject);
    assert.equal(sample.envSeed,environment);
    assert.deepEqual(sample.logs.map(({word,group}) => ({word,group})), tasks[0]);
    assert.equal(sample.passed, arms.budget.perSeed[0] + 4);
    assert.equal(sample.trainingSpent, sample.training + 4);
    auditLearning(sample);
    const trace = arms.budget.bySeed[0];
    assert.equal(sum(sample.logs.map(l => l.spent)), trace.spent);
    for (const [i,l] of sample.logs.entries()) {
      assert.equal(l.result, code[trace.results[i]]);
      assert.equal(l.switches, l.switchLog.length);
      assert.equal(l.spent, 1 + l.attempts + l.missed + price*l.switches);
      assert.ok(l.spent <= budget);
      assert.equal(l.exhausted.length, new Set(l.exhausted).size);
      assert.ok(l.changes.length <= Number(l.stop === 'confirmed'));
      for (const [j,s] of l.switchLog.entries()) {
        assert.equal(s.remaining, budget - 1 - s.after - j*price);
        assert.equal(s.slots, s.remaining - price - 1);
        assert.ok(s.slots >= 1);
        assert.equal(s.deficit, Math.max(0,s.left+s.total-s.slots));
        assert.equal(s.reason, s.left ? 'reserve' : 'exhaust');
        if (s.left) assert.ok(j === 0 && s.left < s.total && s.left <= s.other*s.deficit);
      }
    }
  });
}
for (const cell of study.cells) checkCell('预算研究', protocol, cell);
for (const cell of scarcity.cells) checkCell('低预算复核', replication, cell);

test('预算研究 | 从空白主体重放主条件和独立链式任务首条轨迹', () => {
  for (const world of ['mixed','chain']) {
    const cell = study.cells.find(c => c.world===world && c.budget===50 && c.price===2);
    assert.deepEqual(path(0,[world,50,2],'budget'),cell.sample);
  }
});

test('低预算复核 | 重放两种任务的首条样例，核对固定周期对照', () => {
  for (const {world,budget,price,arms,sample} of scarcity.cells) {
    const condition = [world,budget,price];
    assert.deepEqual(path(0,condition,'budget',false,replication),sample);
    for (const arm of ['fixed15','fixed25']) {
      const {logs} = path(0,condition,arm,false,replication);
      const trace = arms[arm].bySeed[0];
      assert.equal(sum(logs.map(l => l.spent)),trace.spent);
      for (const [i,l] of logs.entries()) {
        assert.equal(l.result,code[trace.results[i]]);
        for (const [j,s] of l.switchLog.entries()) {
          assert.equal(s.reason,'periodic');
          assert.equal(s.after,(j+1)*replication.arms[arm].span);
        }
      }
    }
  }
});
