'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {version} = require('..');
const {path} = require('../research/weight.cjs');
const plan = require('../research/weight-protocol.json');
const study = require('../research/weight.json');
const {protocol:replication} = require('../research/recheck.cjs');
const recheck = require('../research/recheck.json');
const {first,runWord} = require('../research/symbolic.cjs');
const {chain,series} = require('../research/chains.cjs');
const {sequence} = require('../research/scenarios.cjs');
const {switchCost} = plan;
const origins = {replay:'neutral',frozen:'learned'};
const sum = xs => xs.reduce((a,b) => a+b, 0);
const costs = ['spent','attempts','missed','switches','credits'];

test('权重复核 | 正式种子、操作条件与容量和层数的完整交叉', () => {
  assert.equal(study.quick,false);
  assert.equal(version,'3.0.0-alpha.5');
  assert.equal(plan.version,version);
  assert.deepEqual(study.protocol,plan);
  assert.equal(plan.count,32);
  assert.equal(switchCost,2);
  assert.deepEqual(plan.arms.neutral,{timing:'budget',timingWeight:.5});
  assert.deepEqual(plan.arms.learned,{timing:'budget',timingWeight:null});
  assert.deepEqual(plan.conditions, [
    ['mixed',50,4,0],['chain',34,4,4],['mixed',34,4,0],['chain',50,4,4],
    ...[2,4,6].flatMap(d => [3,4,5].map(s => ['series',34,s,d]))
  ]);
  assert.deepEqual(study.cells.map(c => [c.world,c.budget,c.slots,c.levels]),plan.conditions);
  assert.equal(recheck.quick,false);
  assert.deepEqual(recheck.protocol,replication);
  assert.equal(replication.count,64);
  assert.equal(replication.reverse,true);
  assert.equal(replication.switchCost,switchCost);
  assert.deepEqual(replication.conditions,plan.conditions.slice(0,2));
  assert.deepEqual(recheck.cells.map(c => [c.world,c.budget,c.slots,c.levels]),replication.conditions);
  const used = new Set();
  const previous = [require('../research/budget-protocol.json'),require('../research/scarcity.cjs').protocol];
  for (const p of [...previous,plan,replication])
    for (const {subject,environment} of Object.values(p.seeds))
      for (const start of [subject,environment]) for (let k=0;k<p.count;k++) {
        assert.ok(!used.has(start+k));
        used.add(start+k);
      }
});

// 独立枚举同一窗口中能调用的函数，绝不拼接两次检索的构件。
const key = w => [runWord(w,-1),runWord(w,2)].join('/');
function menu(macros) {
  const basis = ['A','B',...macros];
  return new Set(basis.flatMap(x => [x,...basis.map(y => x+y)]).map(key));
}
function auditTrace(cell,arm,k,tasks) {
  const {arms,budget,slots,levels} = cell;
  const r = arms[arm].bySeed[k];
  // replay 沿用 neutral 历史，frozen 沿用 learned 历史，副本结果不带入下一题。
  const source = arms[origins[arm] ?? arm].bySeed[k];
  assert.deepEqual(r.estimates,source.estimates);
  for (const xs of [r.results,r.estimates,r.turns]) assert.equal(xs.length,tasks.length);
  for (const field of costs) assert.ok(Number.isSafeInteger(r[field]) && r[field]>=0);
  assert.equal(r.spent,tasks.length+r.attempts+r.missed+switchCost*r.switches);
  assert.ok(r.spent<=tasks.length*budget);
  assert.equal(r.missed,0);
  assert.ok(r.switches>=r.turns.filter(t => t!==null).length);
  const known = first.slice();
  let early = menu(known.slice(0,slots));
  for (const [i,{word}] of tasks.entries()) {
    const code = r.results[i], t = r.turns[i], estimate = r.estimates[i];
    assert.ok(estimate>=0 && estimate<=1);
    if (origins[arm]) {
      if (estimate===.5) assert.equal(t,source.turns[i]);
      if (t===source.turns[i]) assert.equal(code,source.results[i]);
    }
    if (levels && i%levels) assert.equal(code==='A',source.results[i-1]!=='P');
    const target = key(word);
    if (t!==null) {
      assert.ok(known.length>slots && t+2+switchCost<=budget);
      // 第 t 次排除后，剩余候选 N−t 与可尝试次数同时减 t，缺口恒定。
      const q = arm==='neutral' || arm==='frozen' ? .5 : estimate;
      const deficit = Math.max(0,2*early.size-(budget-switchCost-2));
      assert.equal(t,plan.arms[arm]?.span ?? Math.max(1,early.size-Math.floor(q*deficit)));
    }
    const seen = early.has(target) || (t!==null && menu(known.slice(-slots)).has(target));
    // 此处整数输入 >=50，不同仿射候选在试探区间不相交。
    if (seen) assert.ok(code==='P' || code==='T');
    else assert.equal(code,menu(known).has(target) ? 'R' : 'A');
    if (source.results[i]==='P') {
      known.push(word);
      if (known.length<=slots) early = menu(known);
    }
  }
  const passed = [...r.results].filter(c => c==='P').length;
  assert.ok(r.credits<=passed);
  return passed;
}

function paired(a,b) {
  const d = a.perSeed.map((x,i) => x-b.perSeed[i]);
  const count = d.length;
  const mean = sum(d)/count;
  const se = Math.sqrt(sum(d.map(x => (x-mean)**2))/(count*(count-1)));
  let gained=0,lost=0,turnChanges=0;
  for (const [k,x] of a.bySeed.entries()) {
    const y = b.bySeed[k];
    for (const [i,result] of [...x.results].entries()) {
      gained += Number(result==='P' && y.results[i]!=='P');
      lost += Number(result!=='P' && y.results[i]==='P');
      turnChanges += Number(x.turns[i]!==y.turns[i]);
    }
  }
  assert.equal(gained-lost,a.pass-b.pass);
  return {mean,se,win:d.filter(x=>x>0).length,tie:d.filter(x=>x===0).length,
    loss:d.filter(x=>x<0).length,gained,lost,turnChanges};
}

function checkCell(cell,{count,seeds,reverse}) {
  const {world,budget,slots,levels,arms} = cell;
  test((reverse ? '双向复核 | ' : '权重复核 | ') + [world,budget,slots,levels].join('/'), () => {
    const length = world==='series' ? 12 : 16;
    const tasks = Array.from({length:count},(_,k) => {
      const seed = seeds[world].environment+k;
      return world==='mixed' ? sequence(seed,world) : world==='chain' ? chain(seed) : series(seed,levels);
    });
    const fixed = world==='series' || reverse ? [] : ['fixed25','fixed15'];
    assert.deepEqual(Object.keys(arms),reverse ? ['neutral','learned','replay','frozen'] :
      ['neutral','replay','learned',...fixed]);
    // 四个早期构件给出 25 个函数。预算 34 时中性规则的首次切换点为
    // 25−0.5×(50−30)=15。这两批轨迹连后续通过、费用和估计也相同。
    if (budget===34 && arms.fixed15) assert.deepEqual(arms.neutral,arms.fixed15);
    for (const [arm,row] of Object.entries(arms)) {
      assert.equal(row.bySeed.length,count);
      assert.equal(row.n,length*count);
      assert.equal(row.base.n,row.n/(levels || 2));
      assert.equal(row.extension.n,row.n-row.base.n);
      const passes = tasks.map((ts,k) => auditTrace(cell,arm,k,ts));
      assert.deepEqual(row.perSeed,passes);
      assert.equal(row.pass,sum(passes));
      for (const field of costs) assert.equal(row[field],sum(row.bySeed.map(r => r[field])));
      const depth = Array(levels).fill(0);
      for (const group of ['base','extension']) {
        const counts = {n:0,P:0,T:0,A:0,R:0,W:0};
        for (const [k,r] of row.bySeed.entries()) for (const [i,c] of [...r.results].entries()) {
          if (tasks[k][i].group!==group) continue;
          counts.n++; counts[c]++;
          if (levels && c==='P') depth[i%levels]++;
        }
        assert.deepEqual(row[group],counts);
      }
      assert.deepEqual(row.levels,depth);
      if (origins[arm]) assert.ok(!('retained' in row || 'trainingSpent' in row));
      else {
        assert.equal(row.trainingSpent,arms.neutral.trainingSpent);
        assert.equal(row.retained,row.pass+4*count);
      }
    }
    const pairs = [['learned','neutral'],['replay','neutral'],...fixed.map(x => ['learned',x])];
    if (reverse) pairs.push(['learned','frozen']);
    assert.deepEqual(cell.comparisons,Object.fromEntries(pairs.map(([a,b]) => [a+'-'+b,paired(arms[a],arms[b])])));
  });
}
for (const cell of study.cells) checkCell(cell,plan);
for (const cell of recheck.cells) checkCell(cell,replication);

function reproduce({cells,protocol},indices) {
  for (const i of indices) for (const arm of ['neutral','learned']) {
    const p = path(0,protocol.conditions[i],arm,false,protocol);
    const {world,arms} = cells[i];
    assert.equal(p.subjectSeed,protocol.seeds[world].subject);
    assert.equal(p.envSeed,protocol.seeds[world].environment);
    const branch = arm==='neutral' ? 'replay' : 'frozen';
    for (const [name,rows] of [[arm,p.records],[branch,p.replays]]) {
      if (!arms[name]) { assert.deepEqual(rows,[]); continue; }
      const r = arms[name].bySeed[0];
      assert.equal(rows.map(x => x.result).join(''),r.results);
      assert.deepEqual(rows.map(x => x.firstSwitch),r.turns);
      assert.deepEqual(rows.map(x => x.estimate),r.estimates);
      for (const field of costs) assert.equal(sum(rows.map(x => x[field])),r[field]);
    }
  }
}
test('权重复核 | 两个主条件和六层链从空白重放', () => reproduce(study,[0,1,11]));
test('双向复核 | 从空白重放持续主体及两种历史上的单题副本', () => reproduce(recheck,[0,1]));
