'use strict';
const fs=require('node:fs'),path=require('node:path');
const {MultiLoop,scenes,policies}=require('./multi');
const size=32,blocks=16,begin=910001;
function sample(seed,scene,policy,params={}){
 const m=new MultiLoop({seed,scene,policy,params});
 let total=0,threshold=0,mild=0,extreme=0,maxSum=0,alerts=0,change=0,opposite=0;
 let meanW=0,meanF=0,meanR=0,water=0,food=0,rest=0,idle=0,failed=0,blocked=0,delayed=0,conflict=0;
 let opening=0,closing=0,run=0,longest=0,learned=0,correct=0,highW=0,highF=0,highR=0;
 let start=0,finish=0;
 for(let t=1;t<=480;t++){
   const e=m.tick();
   if(t<=240)continue;
   const d=e.after,z=Math.max(...d);
   total++;maxSum+=z;meanW+=d[0];meanF+=d[1];meanR+=d[2];
   highW+=+(d[0]>=.70);highF+=+(d[1]>=.70);highR+=+(d[2]>=.70);
   threshold+=+e.high;mild+=+(z>=.50);extreme+=+(z>=.85);
   run=e.high?run+1:0;longest=Math.max(longest,run);
   if(t<=300){opening+=+e.high;start+=z;}
   if(t>=421){closing+=+e.high;finish+=z;}
   if(e.cue!==-1){
     alerts++;change+=+(e.act!==e.greedy);opposite+=+(e.act!==e.opposite);
     // Diagnostic only. Hidden states enter the recorder after the action.
     const p=m.belief.p(e.cue);
     if(p[0]!==p[1]){learned++;correct+=+((p[0]>p[1]?0:1)===m.env.due);}
   }
   conflict+=+e.conflict;water+=+(e.act===0);food+=+(e.act===1);rest+=+(e.act===2);idle+=+(e.act===-1);
   failed+=+(e.ok===false);
   for(let i=0;i<3;i++)if(e.before[i]>=.40){
     blocked+=+(e.reasons[i]==='blocked');delayed+=+(e.reasons[i]==='deferred');
   }
 }
 const end=m.audit();
 return {high:threshold/total,mild:mild/total,extreme:extreme/total,max:maxSum/total,
   waterGap:meanW/total,foodGap:meanF/total,restGap:meanR/total,
   waterHigh:highW/total,foodHigh:highF/total,restHigh:highR/total,
   first60:opening/60,last60:closing/60,firstMax:start/60,lastMax:finish/60,
   longest,alerts,change,opposite,learned,correct,conflict:conflict/total,water,food,rest,idle,
   failed,blocked,delayed,waterPass:+(end[0].transfer===1),foodPass:+(end[1].transfer===1)};
}
function means(rows){
 let out={};for(const k of Object.keys(rows[0]))out[k]=rows.reduce((s,r)=>s+r[k],0)/rows.length;return out;
}
function write(file,data){fs.writeFileSync(file,JSON.stringify(data,null,1)+'\n',{flag:'wx'});}
function pilot(){
 const raw=[];
 for(const scene of scenes.filter(s=>s!=='light'))for(const policy of policies){
   const params=scene==='shortage'?{}:{rates:[.083,.061]};
   raw.push({scene,policy,...means(Array.from({length:24},(_,j)=>sample(802001+j,scene,policy,params)))});
 }
 const sweep=[];
 for(const scale of [1.12,1.22,1.32,1.42,1.52,1.62,1.72,1.82])for(const span of [5,6,7]){
   const params={rates:[.083*scale,.061*scale],span};
   const {high,max,conflict}=means(Array.from({length:24},(_,j)=>sample(802001+j,'timed','largest',params)));
   sweep.push({scale,span,high,max,conflict});
 }
 return {raw,sweep};
}
function continuous(){
 const sim=new MultiLoop({seed:40102,scene:'swap'}),counter={};
 let branch=null,match=0;
 for(let i=1;i<=100000;i++){
   if(i%2500===0){
     sim.intervene('foodRoute');if(branch)branch.intervene('foodRoute');
   }
   const e=sim.tick();
   if(i===50000)branch=MultiLoop.resume(sim.snapshot());
   else if(branch){
     if(JSON.stringify(e)!==JSON.stringify(branch.tick()))throw Error('replay '+i);
     match++;
   }
   if(!e.after.every(x=>x>=0&&x<=1))throw Error('bounds');
   for(const k of e.reasons)counter[k]=(counter[k]||0)+1;
 }
 if(JSON.stringify(sim.snapshot())!==JSON.stringify(branch.snapshot()))throw Error('final checkpoint');
 return {steps:sim.env.t,checked:match,attempts:sim.attempts,idle:sim.pauses,critical:sim.critical,counter,
  trialCounts:sim.brains.map(b=>b.trials),longestMemory:sim.brains.map(b=>b.episode.length)};
}
function execute(directory,group){
 fs.mkdirSync(directory,{recursive:true});
 if(group==='check'){
   write(path.join(directory,'pilot.json'),pilot());write(path.join(directory,'long.json'),continuous());return;
 }
 if(!scenes.includes(group))throw Error(group);
 const data=[];
 for(let b=0;b<blocks;b++)for(const p of policies){
   const raw=Array.from({length:size},(_,i)=>sample(begin+b*997+i,group,p));
   data.push({scene:group,block:b,policy:p,n:size,...means(raw)});
 }
 write(path.join(directory,group+'.json'),data);
 console.log('Finished',group);
}
if(require.main===module)execute(process.argv[2]||'rerun',process.argv[3]||'timed');
module.exports={sample,means,execute,pilot};
