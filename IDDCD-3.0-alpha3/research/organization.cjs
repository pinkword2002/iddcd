'use strict';
// Only this evaluation process knows the intended answer and the task family.
const assert=require('node:assert/strict');
const {build,episode}=require('./transfer.cjs');
const {sequence}=require('./scenarios.cjs');
const {first,runWord}=require('./symbolic.cjs');
const {classify}=require('./coverage.cjs');
const protocol=require('./protocol.json');
const {version}=require('..');
assert.equal(version,protocol.version);
const edge='response',hold=(c,id,w)=>protocol.probes.every(x=>c.predict(edge,id,x)===runWord(w,x));
function solve(c,context,word,price,budget=protocol.budget) {
  const old=c.inspect().skills.inventions;
  let last=null,spent=0,switches=0,attempts=0,calls=0,atoms=0,accepted=false,missed=0;
  const windows=[],changes=[];
  while(spent<budget) {
    // A read-only preview meters the intended view before any scoring or action.
    // Only the evaluator charges research budget units. They do not alter simulated time.
    const v=c.preview(edge,context);
    const ids=v.ids.join('/');
    const swap=last!==null&&last!==ids;
    const fee=last===null?1:swap?price:0;
    if(spent+fee+1>budget)break;
    if(swap)switches++;
    last=ids;
    spent+=fee+1;
    const x=50+attempts+missed;
    const a=c.schedule(c.nextTime,{type:'cue',edge,context,x}).step().action;
    if(a){
      assert.deepEqual(a.trial.view,v);
      assert(a.trial.parts.length<=2&&v.ids.length<=4);
      attempts++;
      calls+=a.trial.parts.length;
      atoms+=a.trial.atoms;
      windows.push(v.ids);
      c.feedback(a.token,Number(a.value===runWord(word,x)));
    }else missed++;
    const receipt=c.step();
    changes.push(...receipt.adaptations);
    if(c.predict(edge,context,x)!==null){accepted=true;break;}
  }
  const ok=accepted&&hold(c,context,word);
  const result=classify(old,windows,word,accepted,ok);
  assert(spent<=budget);
  return {result,attempts,calls,atoms,spent,switches,missed,changes,
    windows:windows.filter((v,i)=>!i||v.join('/')!==windows[i-1].join('/'))};
}
function path(seed,world,window,price,options={}){
  const subjectSeed=(options.subjectStart??protocol.seedStart)+seed;
  const envSeed=(options.envStart??protocol.environmentStart)+seed;
  const c=build(subjectSeed,{window,span:protocol.span,...options.discovery});
  const retained=[],logs=[];
  let training=0;
  for(const [i,word] of first.entries()){
    const context='prior'+i;
    const init=episode(c,context,word,{base:10,limit:43});
    assert(init.ok);training+=init.attempts;
    retained.push([context,word]);
  }
  assert.equal(c.inspect().skills.inventions.length,4);
  for(const [i,task] of sequence(envSeed,world).entries()) {
    const context='t'+i;
    const r=solve(c,context,task.word,price);
    logs.push({...task,...r});
    if(r.result==='pass')retained.push([context,task.word]);
  }
  const passed=retained.filter(([id,word])=>hold(c,id,word)).length;
  assert.equal(passed,retained.length);
  const org=c.inspect().organization[0];
  assert.equal(org.evidence,logs.flatMap(l=>l.changes).length);
  return {subjectSeed,envSeed,training,passed,logs,org};
}
function summarize(paths){
  const list=paths.flatMap(p=>p.logs);
  const perSeed=paths.map(p=>p.logs.filter(l=>l.result==='pass').length);
  const count=f=>list.filter(f).length;
  const breakdown=group=>{
    const inGroup=r=>group===r.group;
    const row={n:count(inGroup)};
    for(const reason of ['pass','wrong','unavailable','unretrieved','timeout'])
      row[reason]=count(r=>inGroup(r)&&r.result===reason);
    return row;
  };
  const totals={};
  for(const key of ['attempts','spent','switches','missed','calls','atoms'])
    totals[key]=list.reduce((s,x)=>s+x[key],0);
  const add=a=>a.reduce((x,y)=>x+y,0);
  return {n:list.length,pass:add(perSeed),base:breakdown('base'),extension:breakdown('extension'),
    ...totals,retained:add(paths.map(p=>p.passed)),trainingAttempts:add(paths.map(p=>p.training)),
    adaptations:add(paths.map(p=>p.org.evidence)),perSeed};
}
function paired(a,b) {
  const differences=a.perSeed.map((n,i)=>n-b.perSeed[i]);
  const mean=differences.reduce((p,n)=>p+n,0)/differences.length;
  const se=differences.length<2?null:Math.sqrt(differences.reduce((p,n)=>p+(n-mean)**2,0)
        /(differences.length*(differences.length-1)));
  return {mean,se,win:differences.filter(d=>d>0).length,tie:differences.filter(d=>d===0).length,
    loss:differences.filter(d=>d<0).length};
}
function cell(world,price,count,options={}){
  const policies={},contrasts={};
  let sample;
  for(const window of protocol.policies){
    const runs=Array.from({length:count},(_,k)=>path(k,world,window,price,options));
    if(window==='adaptive')sample=runs[0];
    policies[window]=summarize(runs);
  }
  for(const name of protocol.policies)if(name!=='adaptive')
    contrasts[name]=paired(policies.adaptive,policies[name]);
  return {world,price,policies,contrasts,sample};
}
function report(quick=false,worlds=protocol.worlds,costs=protocol.costs){
  const count=quick?2:protocol.count;
  const options=quick?{subjectStart:101,envStart:201}:{};
  const cells=worlds.flatMap(w=>costs.map(p=>cell(w,p,count,options)));
  return {protocol,quick,count,...options,cells};
}
module.exports={solve,path,summarize,paired,cell,report};
if(require.main===module) {
  const args=process.argv.slice(2);
  const pick=protocol.worlds.filter(w=>args.includes('--'+w));
  const reportData=report(args.includes('--quick'),pick.length?pick:undefined);
  console.log(JSON.stringify(reportData,null,2));
}
