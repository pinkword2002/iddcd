'use strict';
const {MultiLoop,scenes}=require('./multi');
const {DynamicLoop}=require('./agent');
const {diagnostics}=require('./probe');
const fs=require('node:fs'),path=require('node:path');
const strategies=['a2','instant','common','mixed','stock'];
const names={a2:'Alpha 2',instant:'即时响应',common:'单状态',mixed:'快慢双状态',stock:'累加存量'};
const round=x=>+x.toFixed(10);
function trial(seed,scene,threshold=.13) {
  const models=strategies.map(kind=>kind==='a2'?new MultiLoop({seed,scene}):
    new DynamicLoop({seed,scene,drive:{kind},threshold}));
  const metrics=strategies.map(()=>({high:0,peak:0,idle:0,meanM:0,vsCommon:0,vsOld:0}));
  for(let t=1;t<=480;t++){
    const es=models.map(m=>m.tick());
    if(t<=240)continue;
    for(let j=0;j<models.length;j++){
      const x=metrics[j],e=es[j];
      x.high+=+e.high;
      x.peak+=Math.max(...e.after);
      x.idle+=+(e.act<0);
      x.meanM+=e.plan?e.plan.dynamics.m:0;
      x.vsCommon+=+(e.act!==es[2].act);
      x.vsOld+=+(e.act!==es[0].act);
    }
  }
  metrics[0].meanM=null;
  return metrics;
}
function study(){
  const n=128, start=310001, window=240,rows=[];
  const summary={seeds:n,first:start,last:start+n-1,burn:240,window,strategies,names,scenes:{}};
  for(const scene of scenes){
    const sample=[];
    for(let k=0;k<n;k++){
      const seed=start+k;
      const result=trial(seed,scene);
      sample.push(result);
      result.forEach((x,j)=>rows.push([scene,seed,strategies[j],x.high,round(x.peak/window),x.idle,
        j>0?round(x.meanM/window):'',x.vsCommon,x.vsOld].join(',')));
    }
    const tab=summary.scenes[scene]={};
    for(let j=0;j<strategies.length;j++){
      const row=tab[strategies[j]]={};
      for(const key of Object.keys(sample[0][j])) {
        row[key]=sample[0][j][key]===null?null:round(sample.reduce((v,x)=>v+x[j][key],0)/(n*window));
      }
      row.pairedVsA2=['fewer','equal','more'].map((_,k)=>sample.filter(x=>Math.sign(x[j].high-x[0].high)===k-1).length);
    }
    console.error(scene,strategies.map(k=>(100*tab[k].high).toFixed(2)).join(' '));
  }
  return {'batch.json':JSON.stringify(summary,null,2)+'\n',
    'pairs.csv':['scene,seed,model,high_steps,mean_peak,idle_steps,mean_drive,actions_different_from_common,actions_different_from_a2',...rows].join('\n')+'\n',
    'probes.json':JSON.stringify(diagnostics(),null,2)+'\n'};
}
if(require.main===module){
  const out=path.resolve(process.argv[2]||'rerun');
  fs.mkdirSync(out,{recursive:false});
  for(const [name,value] of Object.entries(study()))fs.writeFileSync(path.join(out,name),value,{flag:'wx'});
}
module.exports={study,trial};
