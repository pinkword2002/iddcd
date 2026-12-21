'use strict';
const fs=require('node:fs'),path=require('node:path');
const {Loop,Learner,Rolling,World,preset,score,predictRule}=require('./loop.js');
const avg=xs=>xs.reduce((a,b)=>a+b,0)/xs.length;
const round=n=>+n.toFixed(7);
const aggregate=(rows)=>Object.fromEntries(Object.keys(rows[0]).map(k=>[k,avg(rows.map(r=>r[k]))]));
function levelOptions(level){
  const special={
    noRecall:{recall:false},noEmotion:{emotion:false},noFocus:{attention:false},
    silent:{report:false},noEpisode:{memory:false},noCompile:{compile:false},
    noExpansion:{grow:false},fast:{strict:false},cautious:{strict:true}
  };
  return special[level]?{...preset('integrated'),...special[level]}:preset(level);
}
function natural(seed,scenario,level){
  const env=new Loop({seed,scenario,options:levelOptions(level)});
  const w=env.world,b=env.agent.brain,t0=w.turn,back=w.back;
  let pre,pass64,passReturn,delay=65,returnDelay=65,acted=0,hits=0,gap=0,food=0;
  let any=0,wrongEver=0,alarm=0,loss=0,lastAttempts=0,winAttempts=0;
  const N=325;
  for(let t=1;t<=N;t++){
    const e=env.advance();
    if(e.rule)any=1;
    if(e.rule&&e.rule!==w.key)wrongEver=1;
    if(e.events.includes('review'))alarm=1;
    if(t===t0-1){pre=+(env.transfer()===1);lastAttempts=e.steps;}
    if(t>=t0&&t<t0+64){
      delay=Math.min(delay,e.rule===w.key?t-t0+1:65);
      loss+=+(e.rule!==w.key);
    }
    if(t===t0+63){pass64=+(env.transfer()===1);winAttempts=e.steps-lastAttempts;}
    if(t>=back&&t<back+64){
      if(e.rule===w.key)returnDelay=Math.min(returnDelay,t-back+1);
    }
    if(t===back+63)passReturn=+(env.transfer()===1);
    if(e.choice)acted++;
    hits+=+e.ok;gap+=e.need;food+=e.amount;
  }
  const nullcase=scenario==='random';
  let out={attempts:acted,success:acted?hits/acted:0,deficit:gap/N,water:food,
           anyRule:any,anyReview:alarm,reviews:b.alarms,changes:b.updates,
           recall:b.recalls,bank:b.bank.length,work:b.work};
  if(!nullcase)Object.assign(out,{pre,pass64,delay,loss,winAttempts,passReturn,returnDelay,end:+(env.transfer()===1)});
  if(['stable','noisy','burst'].includes(scenario))out.falseRule=wrongEver;
  return out;
}
function teacher(seed,scenario,levels){
  // Identical observed examples across controllers. No need dynamics here.
  const w=new World(seed,scenario),models={};
  for(const name of levels)models[name]=name==='recent'?new Rolling(1):name==='periodic'?new Rolling(8):new Learner(levelOptions(name));
  const result={};
  for(const k of levels)result[k]={mistakes:0,wrong64:0,pass64:0,pre:0,end:0,work:0};
  for(let t=1;t<=w.turn+95;t++){
    const {x,y}=w.next();
    for(const k of levels){
      let m=models[k],s=result[k];
      const p=m.predict(x);
      if(t>=w.turn&&t<w.turn+64){
        s.mistakes+=+(p!==y);
        s.wrong64+=+(p!==predictRule(w.key,x));
      }
      m.update(x,y,p===y);
      if(t===w.turn-1)s.pre=+(score(m,w.sealed,w.key)===1);
      if(t===w.turn+63)s.pass64=+(score(m,w.sealed,w.key)===1);
      if(t===w.turn+95){s.end=+(score(m,w.sealed,w.key)===1);s.work=m.work;}
    }
  }
  return result;
}
const core=['fixed','adaptive','growing','integrated'];
function design(){
  return {
    stable:['basic','sense','memory',...core,'noEpisode','noCompile','silent'],
    reverse:core,
    replace:[...core,'noEpisode','noFocus','noEmotion','fast'],
    complex:[...core,'noExpansion','noFocus','noEmotion','fast'],
    return:['fixed','adaptive','integrated','noRecall'],
    noisy:['fixed','adaptive','integrated','fast'],
    burst:['fixed','adaptive','integrated','fast'],
    random:['fixed','adaptive','integrated','fast']
  };
}
function dev(seed=90001,n=96,level='integrated'){
 const result={};
 for(const scenario of Object.keys(design())){
   const r=aggregate(Array.from({length:n},(_,i)=>natural(seed+i,scenario,level)));
   result[scenario]=r;
   console.log(scenario,...['pre','pass64','delay','anyRule','anyReview','falseRule','changes','end','passReturn'].map(k=>k+'='+(r[k]===undefined?'-':r[k].toFixed(3))));
 }
 return result;
}
module.exports={dev,design,aggregate,natural,teacher,levelOptions};
