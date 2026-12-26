'use strict';
// An agent sees a cue, never a target value or the correct program. Programs
// receive evidence ONLY through receipts belonging to selected motor actions.
const {makeEvaluator,installProgram}=require('./skills.cjs');
const {keys,check,name,nat,cmp,list}=require('./config.cjs');

const org=require('./organization.cjs');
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
  let old=catalogue.get(skills);
  if(old?.tag===tag) return old;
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
  const obj={run,size,programs,tag};
  catalogue.set(skills,obj);
  return obj;
}
function record(records,id,context) {
  return records.find(x=>x.edge===id&&x.context===context);
}
function preview(state,cfg,need,edge,context){
  return org.view(state,cfg,need,record(state.discovery,edge,context));
}
function plan(state,cfg,need,cue) {
  const {skills,discovery:records}=state;
  const {edge,context,x}=cue;
  const r=record(records,edge,context);
  const view=org.view(state,cfg,need,r);
  const {programs,run,size}=book(skills,cfg,view.ids);
  const encode=(parts,key,stage)=>{
    const value=run(parts,x);
    if(value===null)return null;
    return {context,x,parts:parts.slice(),key,value,stage,atoms:size(parts),view};
  };
  if(r?.focus){
    const {key,parts,accepted,skill}=r.focus;
    const f=encode(skill?[skill]:parts,key,accepted?'use':'verify');
    return f;
  }
  const skip=new Set(r?.rejected??[]);
  const all=programs.filter(p=>!skip.has(p.key));
  const pool=all.length?all:programs;
  const offset=cfg.strategy==='resample'&&r?mix(cfg.seed+r.observed)%programs.length:0;
  const order=cfg.strategy==='resample'?programs:pool;
  for(let j=0;j<order.length;j++){
    const {parts,key}=order[(j+offset)%order.length];
    const value=encode(parts,key,all.length?'search':'restart');
    if(value)return value;
  }
  return null;
}
function predict(skills,records,edge,context,x) {
  check(name(edge)&&name(context)&&Number.isSafeInteger(x),'prediction');
  const f=record(records,edge,context)?.focus;
  return f?.accepted?makeEvaluator(skills)(f.skill?[f.skill]:f.parts,x):null;
}
function update(state,skills,feedback,c) {
  const {install}=c;
  let records=state.discovery;
  const organization=state.organization.slice(),adaptations=[],changes=[];
  const rows=feedback.filter(f=>f.trial).sort((a,b)=>a.at-b.at);
  if(!rows.length)return {records,skills,changes,organization,adaptations};
  records=records.slice();
  const modified=new Set();
  for(const {id,trial:p,at,y,need} of rows){
    let r=record(records,id,p.context);
    if(!r){
      r={edge:id,context:p.context,last:-1,observed:0,stale:0,rejected:[],focus:null,
        origin:p.view.origin,misses:0,credits:0};
      records.push(r);
    }else if(!modified.has(r)){
      const index=records.indexOf(r);
      r=records[index]=structuredClone(r);
    }
    modified.add(r);
    const emit=(kind,skill=null)=>changes.push({edge:id,context:p.context,at,kind,skill});
    r.observed++;
    // Older evidence still counts in the graph and need ledgers. Do not let
    // an obsolete policy receipt roll back a newer context-specific binding.
    if(at<=r.last){r.stale++;emit('stale');continue;}
    r.last=at;
    if(p.stage==='restart')r.rejected=[];
    const same=r.focus?.key===p.key;
    if(p.stage==='use'&&!same){r.stale++;emit('stale');continue;}
    if(y===0){
      r.misses++;
      if(same){
        if(r.focus.accepted){emit('withdraw',r.focus.skill);r.rejected=[];}
        r.focus=null;
      }
      if(!r.rejected.includes(p.key))r.rejected.push(p.key);
      emit('negative');
    } else {
      r.rejected=r.rejected.filter(k=>k!==p.key);
      if(!same){
        // A competing result needs its own confirmation. No credit transfer.
        if(r.focus?.accepted)emit('withdraw',r.focus.skill);
        r.focus={key:p.key,parts:p.parts.slice(),xs:[p.x],accepted:false,skill:null,view:p.view};
        emit('candidate');
      } else if(!r.focus.accepted&&!r.focus.xs.includes(p.x)) {
        r.focus.xs.push(p.x);
        r.focus.accepted=true;
        const learned=org.learn(organization[need],skills,r.focus,c.discovery);
        if(learned){
          organization[need]=learned.next;
          r.credits++;
          adaptations.push({id,context:p.context,at,need,...learned.event});
        }
        if(install){
          const z=installProgram(skills,r.focus.parts);
          skills=z.skills;r.focus.skill=z.skill;
          emit(z.added?'install':'reuse',z.skill);
        } else emit('confirmed');
      }
    }
  }
  records.sort((a,b)=>cmp(a.edge,b.edge)||cmp(a.context,b.context));
  return {records,skills,changes,organization,adaptations};
}
function validateTrial(p,skills,cfg,evidence) {
  keys(p,['context','x','parts','key','value','stage','atoms','view'],'trial shape',true);
  const {run,size}=book(skills,cfg);
  check(name(p.context)&&Number.isSafeInteger(p.x)&&Number.isSafeInteger(p.value)
    &&Array.isArray(p.parts)&&p.parts.length<=cfg.depth&&run(p.parts,p.x)===p.value
    &&signature(run,p.parts)===p.key&&size(p.parts)===p.atoms&&nat(p.atoms)
    &&['search','restart','use','verify'].includes(p.stage),'trial data');
  org.validateView(p.view,skills,cfg,p.parts,p.stage==='use',evidence);
  if(p.stage==='use')check(p.parts.every(id=>['A','B'].includes(id)||skills.inventions
    .slice(0,p.view.count).some(v=>v.skill===id)),'direct call');
}
function validateRecords(s,c) {
  const run=makeEvaluator(s.skills),pairs=new Set(),counts=new Map();
  list(s.discovery,r=>{
    keys(r,['edge','context','last','observed','stale','rejected','focus','origin','misses','credits'],'record keys',true);
    const pair=JSON.stringify([r.edge,r.context]);
    check(!pairs.has(pair)&&c.edges.some(e=>e.id===r.edge&&e.discover)&&name(r.context),'context');
    pairs.add(pair);
    check(nat(r.last)&&r.last<s.t&&nat(r.observed)&&nat(r.stale)&&r.stale<r.observed,'record counts');
    const evidence=s.organization[c.edges.find(e=>e.id===r.edge).need].evidence;
    org.checkOrigin(r.origin,c.discovery,evidence);
    check(nat(r.misses)&&nat(r.credits)&&r.misses+2*r.credits<=r.observed-r.stale,'credit count');
    counts.set(r.edge,(counts.get(r.edge)??0)+r.observed);
    list(r.rejected,k=>name(k)&&/^\d+:\d+$/.test(k),'rejected');
    check(new Set(r.rejected).size===r.rejected.length,'duplicate rejection');
    const f=r.focus;
    if(f!==null){
      keys(f,['parts','key','xs','accepted','skill','view'],'binding',true);
      list(f.xs,Number.isSafeInteger,'examples',1);
      check(f.xs.length<=2&&new Set(f.xs).size===f.xs.length&&f.accepted===(f.xs.length===2)
        &&f.xs.length<=r.observed-r.stale&&name(f.key)&&Array.isArray(f.parts)
        &&f.parts.length<=c.discovery.depth&&signature(run,f.parts)===f.key
        &&!r.rejected.includes(f.key),'binding evidence');
      org.validateView(f.view,s.skills,c.discovery,f.parts,false,evidence);
      if(f.accepted&&c.install) check(name(f.skill)&&signature(run,[f.skill])===f.key,'installed reference');
      else check(f.skill===null,'unconfirmed reference');
    }
    return true;
  },'discovery');
  for(const e of c.edges)if(e.discover)
    check((counts.get(e.id)??0)===s.graph.edges.find(x=>x.id===e.id).n,'discovery ledger');
}
module.exports={preview,plan,predict,update,validateTrial,validateRecords};
