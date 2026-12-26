'use strict';
// The evaluator alone holds targets and test inputs. Fees are enforced in Core.
// Independently reconstruct them here from the actually offered windows.
const assert=require('node:assert/strict');
const {version}=require('..');
const {build}=require('./transfer.cjs');
const {first,runWord}=require('./symbolic.cjs');
const {chain}=require('./chains.cjs');
const {sequence}=require('./scenarios.cjs');
const {classify}=require('./coverage.cjs');
const {paired,summarize}=require('./organization.cjs');
const protocol=require('./budget-protocol.json');
assert.equal(version,protocol.version);
const edge='response';
const hold=(c,context,word)=>protocol.probes.every(x=>c.predict(edge,context,x)===runWord(word,x));

function solve(c,context,word,budget,price,base=50,slots=4){
  const old=c.inspect().skills.inventions;
  let attempts=0,missed=0,spent=0,calls=0,atoms=0,accepted=false,stop;
  const windows=[],switchLog=[],changes=[],exhausted=[];
  let previous=null;
  for(let i=0;i<=budget;i++){
    const q=c.quote(edge,context);
    assert.equal(q.remaining,budget-spent);
    if(!q.allowed){stop=q.reason;break;}
    const ids=q.view.ids.join(',');
    const swap=i>0&&ids!==previous;
    const charge=1+(i===0?1:swap?price:0);
    assert.equal(q.charge,charge);
    assert(spent+charge<=budget);
    if(swap)switchLog.push({after:i,side:q.view.side,reason:q.reason,remaining:q.remaining,...q.stats});
    previous=ids;
    const x=base+i;
    const f=c.schedule(c.nextTime,{type:'cue',edge,context,x}).step();
    assert.deepEqual(f.charges,[q]);
    spent+=charge;
    const a=f.action;
    if(a){
      assert.deepEqual(a.trial.view,q.view);
      assert(a.trial.parts.length<=2&&q.view.ids.length<=slots);
      attempts++;
      calls+=a.trial.parts.length;
      atoms+=a.trial.atoms;
      windows.push(q.view.ids);
      c.feedback(a.token,Number(a.value===runWord(word,x)));
    }else missed++;
    const receipt=c.step();
    changes.push(...receipt.adaptations);
    exhausted.push(...receipt.exhaustions.map(e=>e.side));
    if(c.predict(edge,context,x)!==null){accepted=true;stop='confirmed';break;}
  }
  const row=c.inspect().accounts.find(a=>a.context===context&&a.edge===edge);
  assert.equal(row.spent,spent);
  assert.equal(row.switches,switchLog.length);
  assert.deepEqual(row.exhausted,exhausted);
  assert.equal(spent,1+attempts+missed+price*row.switches);
  const result=classify(old,windows,word,accepted,accepted&&hold(c,context,word),slots);
  return {result,attempts,missed,spent,calls,atoms,switches:row.switches,stop,
    start:row.view.origin.start,switchLog,exhausted,changes};
}

function path(k,condition,arm,quick=false,study=protocol){
  const [world,budget,price]=condition;
  const seeds=quick?study.quick:study.seeds[world==='chain'?'chain':'legacy'];
  const subjectSeed=seeds.subject+k,envSeed=seeds.environment+k;
  const slots=study.arms[arm].slots??4;
  const c=build(subjectSeed,{...study.arms[arm],budget,switchCost:price});
  const retained=[],logs=[];
  let training=0,trainingSpent=0;
  for(const [i,word] of first.entries()){
    const context='prior'+i;
    const r=solve(c,context,word,budget,price,10,slots);
    assert.equal(r.result,'pass');
    training+=r.attempts;
    trainingSpent+=r.spent;
    retained.push([context,word]);
  }
  assert.equal(c.inspect().skills.inventions.length,4);
  const tasks=world==='chain'?chain(envSeed):sequence(envSeed,world);
  for(const [i,task] of tasks.entries()){
    const context='t'+i;
    const r=solve(c,context,task.word,budget,price,50,slots);
    logs.push({...task,...r});
    if(r.result==='pass')retained.push([context,task.word]);
  }
  const passed=retained.filter(([id,word])=>hold(c,id,word)).length;
  assert.equal(passed,retained.length);
  const org=c.inspect().organization[0];
  assert.equal(org.evidence,logs.flatMap(l=>l.changes).length);
  return {subjectSeed,envSeed,training,trainingSpent,passed,logs,org};
}

function aggregate(runs,world){
  const row=summarize(runs);
  const logs=runs.flatMap(r=>r.logs);
  const count=f=>logs.filter(f).length;
  const switches=logs.flatMap(l=>l.switchLog);
  const loss=logs.flatMap(l=>l.exhausted);
  row.trainingSpent=runs.reduce((s,x)=>s+x.trainingSpent,0);
  row.totalSpent=row.spent+row.trainingSpent;
  row.recentFirst=count(l=>l.start==='recent');
  row.switchReasons=Object.fromEntries(['periodic','reserve','exhaust'].map(reason=>
    [reason,switches.filter(v=>v.reason===reason).length]));
  row.depleted=count(l=>l.stop==='depleted');
  row.losses={first:loss.filter(v=>v==='first').length,recent:loss.filter(v=>v==='recent').length,
    failedTasks:count(l=>l.result!=='pass'&&l.exhausted.length>0)};
  row.bySeed=runs.map(p=>({
    spent:p.logs.reduce((sum,r)=>sum+r.spent,0),
    // task order is deterministic from the environment seed
    results:p.logs.map(l=>({pass:'P',timeout:'T',unavailable:'A',unretrieved:'R',wrong:'W'})[l.result]).join('')
  }));
  if(world==='chain')row.levels=[0,1,2,3].map(j=>logs.filter((l,i)=>i%4===j&&l.result==='pass').length);
  return row;
}
function cell(condition,quick=false,study=protocol){
  const [world,budget,price]=condition;
  const n=quick?study.quick.count:study.count;
  const arms={},comparisons={};
  let sample;
  for(const arm of Object.keys(study.arms)){
    const paths=Array.from({length:n},(_,k)=>path(k,condition,arm,quick,study));
    if(arm==='budget')sample=paths[0];
    const a=arms[arm]=aggregate(paths,world);
    assert.equal(a.trainingSpent,Object.values(arms)[0].trainingSpent);
    assert.equal(a.trainingSpent,a.trainingAttempts+4*n);
    assert.equal(a.n+a.attempts+a.missed+price*a.switches,a.spent);
    assert.equal(a.switches,Object.values(a.switchReasons).reduce((s,v)=>s+v,0));
  }
  for(const [x,y] of study.comparisons)comparisons[x+'-'+y]=paired(arms[x],arms[y]);
  return {world,budget,price,arms,comparisons,sample};
}
function report(quick=false,conditions=protocol.conditions){
  return {protocol,quick,cells:conditions.map(condition=>cell(condition,quick))};
}
module.exports={solve,path,aggregate,cell,report};
if(require.main===module){
  const args=process.argv.slice(2);
  const conditions=protocol.conditions.filter(([world])=>args.includes('--'+world));
  console.log(JSON.stringify(report(args.includes('--quick'),conditions.length?conditions:undefined),null,2));
}
