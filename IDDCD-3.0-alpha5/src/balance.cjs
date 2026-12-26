'use strict';
const D = require('./dynamics.cjs');
const {clip,check,unit,nonnegative}=require('./config.cjs');

const emptyRelease=()=>({run:0,goal:0,overlap:0,extra:0});
function blockage(s) {
  const high=s.d.map(()=>0), low=s.d.map(()=>0);
  for(const {n,s:w,need:i} of s.graph.edges) if(i!==null) {
    high[i]=Math.max(high[i],(n-w)/(n+1));
    low[i]=Math.max(low[i],w/(n+1));
  }
  return high.map((x,i)=>s.block[i]??x*(1-low[i]));
}
// Independent local clocks may consume the same observation at different
// times. No consumer can charge it twice or overwrite a slower consumer.
function integrate(s,c,due,events,feedback,allocation) {
  const relief=s.relief.slice(), calming=s.calming.slice();
  const release={...s.release};
  for(const e of feedback) {
    relief[e.need]+=e.y;
    calming[e.need]+=e.y;
  }
  const signals=events.filter(e=>e.type==='signal');
  for(const e of events) if(e.type==='release')
    for(const key of Object.keys(release)) release[key]+=e[key];
  const generated=D.generate(s.d,s.a);
  const input=due.drive ? D.advance(s.drive,generated.total,c.drive).state : s.drive;
  const drive=c.drive.cost?D.settle(input,allocation.directed,c.drive):input;
  const m=drive.reduce((p,v)=>p+v,0);
  const b=blockage(s);
  const mix=c.pressure;
  const pStep=due.pressure ? D.pressure(s.p,{
    d:s.d,a:s.a,blocked:b,theta:c.needs.map(x=>x.theta),
    feedback:calming.map(v=>mix.relief*v),gate:mix.gate,delay:mix.delay,
    k:mix.k,rate:mix.rate,releaseRun:release.run,releaseGoal:release.goal,
    releaseOverlap:release.overlap,releaseExtra:release.extra
  }):null;
  const l=s.l.slice(),d=s.d.slice(),a=s.a.slice(),block=s.block.slice();
  for(const [i,n] of c.needs.entries()) {
    if(due.life) l[i]=clip(.8*s.l[i]+.2*clip(n.tonic+n.sensitivity*s.d[i]));
    if(due.need) {
      d[i]=clip(s.d[i]+s.l[i]+n.affectGain*s.mind.despair[i]-n.dose*relief[i]);
      relief[i]=0;
    }
  }
  for(const e of signals) for(const [key,arr] of [['a',a],['d',d],['block',block]])
    if(Object.hasOwn(e,key)) arr[e.need]=e[key];
  check(l.every(unit)&&d.every(unit)&&Object.values(release).every(nonnegative),'need/release overflow');
  const changed={d,a,l,block,m,drive,p:pStep?.next??s.p,
    relief,calming:due.pressure?calming.fill(0):calming,release:due.pressure?emptyRelease():release};
  return {changed,b,generated:due.drive?generated.g:null,pressure:pStep&&{
    added:pStep.added,effective:pStep.effective,born:pStep.born,released:pStep.released
  }};
}
module.exports={integrate,emptyRelease};
