'use strict';
const {makeEvaluator}=require('./skills.cjs');
const catalogue=new WeakMap();
function signature(run,parts) {
  const b=run(parts,0),m=run(parts,1);
  return b===null||m===null?null:(m-b)+':'+b;
}
function mix(v) {
  v=Math.imul(v^(v>>>16),0x7feb352d);
  v=Math.imul(v^(v>>>15),0x846ca68b);
  return (v^(v>>>16))>>>0;
}
function book(skills,cfg,ids=[]) {
  // The cache belongs to a read-only skill snapshot. It holds no outcome or cue.
  const tag=[cfg.reuse,cfg.window,cfg.depth,cfg.seed,...ids].join('/');
  let cached=catalogue.get(skills);
  if(!cached)catalogue.set(skills,cached=new Map());
  if(cached.has(tag))return cached.get(tag);
  const run=makeEvaluator(skills);
  const counts=new Map([['A',1],['B',1]]);
  const size=parts=>parts.reduce((a,k)=>a+counts.get(k),0);
  for(const i of skills.inventions)counts.set(i.skill,size(i.parts));
  const basis=['A','B',...ids];
  const seen=new Set(),programs=[];
  let level=[[]];
  for(let i=0;i<cfg.depth;i++){
    const next=[];
    for(const prev of level)for(const part of basis){
      const parts=prev.concat(part),key=signature(run,parts);
      if(key===null||seen.has(key))continue;
      seen.add(key);
      next.push(parts);programs.push({parts,key});
    }
    level=next;
  }
  // Fisher-Yates over distinct functions. No names or hidden labels enter the seed.
  for(let i=programs.length-1;i>0;i--){
    const j=mix((cfg.seed+Math.imul(i,0x9e3779b9))>>>0)%(i+1);
    [programs[j],programs[i]]=[programs[i],programs[j]];
  }
  const obj={run,size,programs};
  cached.set(tag,obj);
  return obj;
}
module.exports={signature,mix,book};
