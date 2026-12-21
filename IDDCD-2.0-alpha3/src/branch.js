'use strict';
const fs=require('node:fs'),path=require('node:path');
const {MultiLoop}=require('./multi');
function runBranch(seed,scene){
  const sim=new MultiLoop({seed,scene});
  const summary={warnings:0,changed:0,fewer:0,same:0,more:0,with:0,without:0,withMax:0,withoutMax:0};
  sim.run(240);
  while(sim.env.t<475){
    // Only the recorder uses the schedule to snapshot before the cue.
    if(sim.env.t+1!==sim.env.nextMark){sim.tick();continue;}
    const snap=sim.snapshot();
    const event=sim.tick();
    if(event.cue<0)throw Error('missing cue');
    let withCount=+event.high,withMax=Math.max(...event.after);
    sim.run(5,e=>{withCount+=+e.high;withMax+=Math.max(...e.after);});
    summary.warnings++;
    let withoutCount=withCount,withoutMax=withMax;
    if(event.act!==event.greedy){
      summary.changed++;
      const control=MultiLoop.resume(snap);
      const then=control.setPolicy('largest').tick();
      if(then.act!==event.greedy||then.cue!==event.cue)throw Error('counterfactual mismatch');
      withoutCount=+then.high;withoutMax=Math.max(...then.after);
      control.setPolicy('learned').run(5,e=>{withoutCount+=+e.high;withoutMax+=Math.max(...e.after);});
      if(sim.env.t!==control.env.t||sim.env.rs!==control.env.rs)throw Error('exogenous schedules diverged');
    }
    summary[withCount<withoutCount?'fewer':withCount>withoutCount?'more':'same']++;
    summary.with+=withCount;summary.without+=withoutCount;
    summary.withMax+=withMax;summary.withoutMax+=withoutMax;
  }
  return summary;
}
function run(dir){
 const rows=[];
 for(const scene of ['timed','swap','unrelated','shortage']){
   for(let block=0;block<16;block++){
     const out={scene,block,n:32};
     for(let i=0;i<32;i++){
       const p=runBranch(910001+block*997+i,scene);
       for(const [k,v] of Object.entries(p))out[k]=(out[k]||0)+v;
     }
     rows.push(out);
   }
   console.log('branch',scene);
 }
 fs.writeFileSync(path.join(dir,'branch.json'),JSON.stringify(rows,null,1)+'\n',{flag:'wx'});
}
module.exports={runBranch,run};
if(require.main===module)run(process.argv[2]||'rerun');
