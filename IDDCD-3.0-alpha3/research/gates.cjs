'use strict';
// An external judgment is a manipulation, not an inferred emotional appraisal.
// With no fatigue and no pressure bias on monitoring, isolate motor eligibility.
const {Core,version}=require('..');
const {episode}=require('./transfer.cjs');
const {first}=require('./symbolic.cjs');
const arms={
  directed:{},noDeficit:{d:0},inactive:{a:0},automatic:{d:0,auto:1},
  possible:{judgments:['possible']},
  twoSame:{judgments:['possible','possible']},
  opposite:{judgments:['possible','impossible']},
  net:{judgments:['possible','impossible'],load:'net'},
  off:{judgments:['possible','impossible'],emotionCost:0}
};
function start(seed,{d=1,a=1,auto=0,load='sum',judgments=[],emotionCost=8}) {
  const c=new Core({needs:[{d,a,l:0,tonic:0,sensitivity:0,dose:0}],
    mind:{zBias:0,emotionCost,load,decay:.7},
    edges:[{id:'response',discover:true,threshold:.1,auto}],
    discovery:{depth:2,seed,stepCost:.02}});
  for(const [i,judgment] of judgments.entries()){
    c.schedule(0,{type:'appraisal',id:'a'+i,source:'s'+i,target:'T',
      context:'K',need:0,deadline:100,judgment,confidence:.9,doubt:false,phase:'final'});
  }
  c.step();
  return c;
}
function report(n=32) {
  const data={};
  for(const [arm,params] of Object.entries(arms)){
    const rows=[];
    for(let i=0;i<n;i++) for(const word of first) {
      const c=start(5001+i,params);
      const r=episode(c,'K',word,{base:10,limit:16});
      rows.push({...r,installed:c.inspect().skills.inventions.length});
    }
    data[arm]={n:rows.length,by8:rows.filter(v=>v.ok&&v.round<=8).length,
      by16:rows.filter(v=>v.ok).length,installed:rows.reduce((a,v)=>a+v.installed,0),
      attempted:rows.filter(v=>v.attempts>0).length,
      missed:rows.reduce((a,v)=>a+v.round-v.attempts,0)};
  }
  return {version,firstSeed:5001,seeds:n,limit:16,arms,data};
}
module.exports={report};
if(require.main===module)console.log(JSON.stringify(report(),null,2));
