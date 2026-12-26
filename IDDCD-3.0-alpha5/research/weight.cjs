'use strict';
// Pair two persistent learners, then measure one-task interventions on a
// common history. Only the evaluator creates copies or knows the targets.
const assert=require('node:assert/strict');
const {Core,version}=require('..');
const {build}=require('./transfer.cjs');
const {first,runWord}=require('./symbolic.cjs');
const {sequence}=require('./scenarios.cjs');
const {chain,series}=require('./chains.cjs');
const {solve}=require('./budget.cjs');
const {paired}=require('./organization.cjs');
const protocol=require('./weight-protocol.json');
assert.equal(version,protocol.version);
assert.deepEqual(protocol.probes,require('./budget-protocol.json').probes);
const edge='response';
const codes={pass:'P',unavailable:'A',unretrieved:'R',timeout:'T',wrong:'W'};
const sum=xs=>xs.reduce((a,b)=>a+b,0);
function targets(world,seed,levels){
  if(world==='series')return series(seed,levels);
  if(world==='chain')return chain(seed);
  return sequence(seed,world);
}
function record(c,context,word,budget,slots){
  const o=c.quote(edge,context).view.origin;
  const estimate=(1-o.mix)*o.slow+o.mix*o.fast;
  const r=solve(c,context,word,budget,protocol.switchCost,50,slots);
  assert.equal(r.start,'first');
  return {result:codes[r.result],estimate,spent:r.spent,missed:r.missed,
    attempts:r.attempts,switches:r.switches,firstSwitch:r.switchLog[0]?.after??null,
    credits:r.changes.length};
}
// The source is at an episode boundary, with no unrevealed outcome. The copy
// gets the same remaining resources, time, evidence, candidate seed and goals.
function intervene(c,source=.5){
  const saved=c.snapshot();
  assert(source===null||source===.5);
  assert.equal(saved.config.discovery.timingWeight,source);
  assert.equal(saved.state.pending,null);
  assert.equal(saved.state.queue.length,0);
  saved.config.discovery.timingWeight=source===null ? .5 : null;
  return Core.resume(saved);
}
function path(k,condition,arm,quick=false,plan=protocol){
  const [world,budget,slots,levels]=condition;
  const seeds=quick?plan.quick:plan.seeds[world];
  const subjectSeed=seeds.subject+k,envSeed=seeds.environment+k;
  assert(Object.hasOwn(protocol.arms,arm));
  const c=build(subjectSeed,{...protocol.common,...protocol.arms[arm],slots,budget,switchCost:protocol.switchCost});
  const replay=arm==='neutral'||(plan.reverse&&arm==='learned');
  const retained=[],records=[],replays=[];
  let trainingSpent=0;
  for(const [i,word] of first.entries()){
    const id='prior'+i;
    const r=solve(c,id,word,budget,protocol.switchCost,10,slots);
    assert.equal(r.result,'pass');
    trainingSpent+=r.spent;
    retained.push([id,word]);
  }
  assert.equal(c.inspect().skills.inventions.length,4);
  const tasks=targets(world,envSeed,levels);
  for(const [i,{word}] of tasks.entries()){
    const id='t'+i;
    if(replay)replays.push(record(intervene(c,protocol.arms[arm].timingWeight),id,word,budget,slots));
    const row=record(c,id,word,budget,slots);
    if(replay)assert.equal(row.estimate,replays[i].estimate);
    if(row.result==='P')retained.push([id,word]);
    records.push(row);
  }
  for(const [id,w] of retained)for(const x of protocol.probes)
    assert.equal(c.predict(edge,id,x),runWord(w,x));
  assert.equal(c.inspect().organization[0].evidence,sum(records.map(r=>r.credits)));
  return {subjectSeed,envSeed,tasks,trainingSpent,retained:retained.length,records,replays};
}
function summarize(paths,levels,replay=false){
  const bySeed=paths.map(p=>{
    const rows=replay?p.replays:p.records;
    const sumKey=k=>sum(rows.map(r=>r[k]));
    return {results:rows.map(r=>r.result).join(''),spent:sumKey('spent'),switches:sumKey('switches'),
      attempts:sumKey('attempts'),missed:sumKey('missed'),credits:sumKey('credits'),
      turns:rows.map(r=>r.firstSwitch),estimates:rows.map(r=>r.estimate)};
  });
  const zeros=()=>({n:0,P:0,T:0,A:0,R:0,W:0});
  const groups={base:zeros(),extension:zeros()};
  const passes=Array(levels).fill(0);
  const perSeed=bySeed.map(({results},k)=>{
    let pass=0;
    for(const [i,code] of [...results].entries()){
      const group=groups[paths[k].tasks[i].group];
      group.n++;group[code]++;
      if(code==='P'){
        pass++;
        if(levels)passes[i%levels]++;
      }
    }
    return pass;
  });
  const sumKey=k=>sum(bySeed.map(r=>r[k]));
  const n=groups.base.n+groups.extension.n;
  const costs={spent:sumKey('spent'),attempts:sumKey('attempts'),switches:sumKey('switches'),missed:sumKey('missed')};
  assert.equal(costs.spent,n+costs.attempts+costs.missed+protocol.switchCost*costs.switches);
  const train=replay?{}:{trainingSpent:sum(paths.map(p=>p.trainingSpent)),retained:sum(paths.map(p=>p.retained))};
  return {n,pass:sum(perSeed),...groups,levels:passes,...costs,...train,credits:sumKey('credits'),perSeed,bySeed};
}
function compare(x,y){
  let gained=0,lost=0,turnChanges=0;
  for(const [i,a] of x.bySeed.entries()){
    const b=y.bySeed[i];
    for(const [j,r] of [...a.results].entries()){
      if(r==='P'&&b.results[j]!=='P')gained++;
      if(r!=='P'&&b.results[j]==='P')lost++;
      if(a.turns[j]!==b.turns[j])turnChanges++;
    }
  }
  assert.equal(gained-lost,x.pass-y.pass);
  return {...paired(x,y),gained,lost,turnChanges};
}
function cell(condition,quick=false){
  const [world,budget,slots,levels]=condition;
  const count=quick?protocol.quick.count:protocol.count;
  const arms={},comparisons={};
  const methods=world==='series'?['neutral','learned']:Object.keys(protocol.arms);
  for(const arm of methods){
    const paths=Array.from({length:count},(_,k)=>path(k,condition,arm,quick));
    arms[arm]=summarize(paths,levels);
    if(arm==='neutral')arms.replay=summarize(paths,levels,true);
    assert.equal(arms[arm].trainingSpent,arms.neutral.trainingSpent);
  }
  for(const [x,y] of [['learned','neutral'],['replay','neutral'],['learned','fixed25'],['learned','fixed15']])
    if(arms[y])comparisons[x+'-'+y]=compare(arms[x],arms[y]);
  return {world,budget,slots,levels,arms,comparisons};
}
function report(quick=false,conditions=protocol.conditions){
  return {protocol,quick,cells:conditions.map(c=>cell(c,quick))};
}
module.exports={protocol,targets,intervene,path,summarize,compare,cell,report};
if(require.main===module){
  const args=process.argv.slice(2);
  const families=['mixed','chain','series'].filter(s=>args.includes('--'+s));
  const conditions=protocol.conditions.filter(([w])=>!families.length||families.includes(w));
  console.log(JSON.stringify(report(args.includes('--quick'),conditions),null,2));
}
