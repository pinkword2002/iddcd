'use strict';
// Learn from the constituents actually used on confirmed trials. No task
// labels, evaluation probes, target values or future receipts are inputs.
const {check,keys,nat,list,unit}=require('./config.cjs');
const patterns=['','0','1','00','01','10','11'];
const toggled=s=>s==='first'?'recent':'first';
const validSide=x=>['first','recent'].includes(x);
const mixWeight=a=>1/(1+Math.exp(-a));
function initial(){
  return {evidence:0,history:'',slow:.5,fast:patterns.map(()=>.5),advantage:0};
}
function validate(row){
  keys(row,['evidence','history','slow','fast','advantage'],'organization fields',true);
  check(nat(row.evidence)&&patterns.includes(row.history)&&row.history.length===Math.min(2,row.evidence)
    &&unit(row.slow)&&Number.isFinite(row.advantage)&&Math.abs(row.advantage)<=8,'organization');
  list(row.fast,unit,'conditional rates',patterns.length);
  check(row.fast.length===patterns.length,'conditional table size');
  if(!row.evidence)check(row.slow===.5&&row.fast.every(x=>x===.5)&&row.advantage===0,'empty organization');
}
function startSide(method,o){
  if(method==='first'||method==='rotate')return 'first';
  if(method==='recent'||method==='reverse')return 'recent';
  const w=method==='slow'?0:method==='conditional'?1:o.mix;
  return (1-w)*o.slow+w*o.fast>.5?'recent':'first';
}
function origin(state,need,cfg){
  const row=state.organization[need];
  const load=state.mind.hope[need]+state.mind.despair[need];
  const o={history:row.history,slow:row.slow,fast:row.fast[patterns.indexOf(row.history)],
    mix:mixWeight(row.advantage),need:state.d[need]*state.a[need],affect:Math.min(1-Number.EPSILON,load/(1+load))};
  return {...o,start:startSide(cfg.window,o)};
}
function checkOrigin(o,cfg,evidence) {
  keys(o,['history','slow','fast','mix','need','affect','start'],'origin fields',true);
  check(patterns.includes(o.history)&&[o.slow,o.fast,o.mix,o.need,o.affect].every(unit)
      &&o.history.length<=evidence&&o.affect<1&&o.mix>=mixWeight(-8)&&o.mix<=mixWeight(8)
    &&o.start===startSide(cfg.window,o),'origin');
  if(!o.history)check(o.slow===.5&&o.fast===.5&&o.mix===.5,'empty history');
}
// Only the first n confirmed structures existed at the decision. Newer
// objects must never change either the attribution or replay of that decision.
function alternate(skills,n,cfg){
  const rows=skills.inventions.slice(0,n), k=cfg.slots;
  if(cfg.catalogue==='tail'||n<=2*k)return rows.slice(-k);
  const rank=rows.map(()=>0);
  if(cfg.catalogue==='linked'){
    // One vote per distinct parent using an operation, even if used twice.
    for(const r of rows)for(const key of new Set(r.parts))
      if(key.startsWith('@auto/'))rank[Number(key.slice(6))-1]++;
  }else{
    // Uniform subset control via seeded Fisher-Yates. No target or labels.
    let z=(cfg.seed^0x85ebca6b)>>>0;
    for(let i=k;i<n;i++)rank[i]=i;
    for(let i=n-1;i>k;i--){
      z=(Math.imul(1664525,z)+1013904223)>>>0;
      const j=k+Math.floor((i-k+1)*z/(2**32));
      [rank[i],rank[j]]=[rank[j],rank[i]];
    }
  }
  const pool=rows.map((_,i)=>i).slice(k);
  pool.sort((a,b)=>rank[b]-rank[a]||b-a);
  return pool.slice(0,k).sort((a,b)=>a-b).map(i=>rows[i]);
}
function slice(skills,side,n,cfg){
  const rows=side==='first'?skills.inventions.slice(0,Math.min(n,cfg.slots)):alternate(skills,n,cfg);
  return rows.map(r=>r.skill);
}
function view(state,cfg,need,r) {
  if(r?.focus&&!r.focus.accepted)return r.focus.view; // finish verification in the original window
  const o=r?.origin??origin(state,need,cfg);
  const n=state.skills.inventions.length;
  if(r?.focus?.accepted)return {origin:o,count:n,side:'direct',ids:[]};
  const swap=cfg.reuse&&n>cfg.slots&&!validSide(cfg.window)&&Math.floor((r?.misses??0)/cfg.span)%2;
  const side=swap?toggled(o.start):o.start;
  return {origin:o,count:n,side,ids:cfg.reuse?slice(state.skills,side,n,cfg):[]};
}
function validateView(v,skills,cfg,parts,direct,evidence){
  keys(v,['origin','count','side','ids'],'view fields',true);
  checkOrigin(v.origin,cfg,evidence);
  check(nat(v.count)&&v.count<=skills.inventions.length&&
    (direct?v.side==='direct':validSide(v.side)),'view side');
  if(!direct&&validSide(cfg.window))check(v.side===cfg.window,'fixed side');
  const ids=cfg.reuse&&!direct?slice(skills,v.side,v.count,cfg):[];
  check(Array.isArray(v.ids)&&ids.length===v.ids.length&&ids.every((s,i)=>s===v.ids[i]),'view ids');
  if(!direct)check(parts.every(s=>s==='A'||s==='B'||ids.includes(s)),'part outside view');
}
// One label per confirmed acquisition. No evidence is inferred for skills
// that were not tried. If all constituents are shared, neither side gets credit.
function learn(row,skills,focus,cfg){
  const {count,side,origin:o}=focus.view;
  if(!cfg.reuse||count<=cfg.slots||side==='direct')return null;
  const other=slice(skills,toggled(side),count,cfg);
  if(!focus.parts.some(id=>id.startsWith('@auto/')&&!other.includes(id)))return null;
  const y=Number(side==='recent');
  const surprise=(o.slow-y)**2-(o.fast-y)**2;
  // Fast and slow learning use the same truthful/observed feedback. Arousal and
  // need change the gain, never the sign or the truth criterion of the receipt.
  const level=(cfg.needGain*o.need+cfg.affectGain*o.affect)/2;
  const etaSlow=.125+.0625*level, etaFast=.625+.25*level;
  const j=patterns.indexOf(o.history);
  const fast=row.fast.slice();
  fast[j]+=etaFast*(y-fast[j]);
  const advantage=Math.max(-8,Math.min(8,.9*row.advantage+surprise));
  const next={history:(row.history+y).slice(-2),evidence:row.evidence+1,fast,
    slow:row.slow+etaSlow*(y-row.slow),advantage};
  const event={side,history:o.history,signal:y,etaSlow,etaFast,surprise,
    weightAtPrediction:o.mix,weightAfter:mixWeight(advantage)};
  return {next,event};
}
module.exports={slice,toggled,initial,validate,view,validateView,checkOrigin,learn};
