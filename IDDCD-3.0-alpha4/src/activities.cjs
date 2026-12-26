'use strict';
const {plan}=require('./discovery.cjs');
const D = require('./dynamics.cjs');
const {advise} = require('./graph.cjs');
const {executeSkill,learnSkills,removeSkill} = require('./skills.cjs');
const {loadOf} = require('./appraisal.cjs');
const {check,cmp,nat,clip} = require('./config.cjs');

function addTime(t,delta) {
  const next=t+delta;
  check(nat(next)&&next>t,'clock overflow');
  return next;
}
function availableAt(t,edge) {
  const rem=t%edge.period, diff=edge.phase-rem;
  return diff>=0?t+diff:addTime(t,edge.period+diff);
}
// Calendars advance in discrete event time. There is no update for skipped instants.
function nextTime(s,c) {
  let t=Math.min(...Object.values(s.clocks));
  for(const m of s.queue) t=Math.min(t,m.due);
  for(const j of s.jobs) t=Math.min(t,j.due);
  for(const e of c.edges) if(!e.discover&&e.from===s.position)
    t=Math.min(t,availableAt(s.t+1,e));
  check(nat(t)&&t>s.t,'next event time');
  return t;
}
function startJob(spec,t) {
  return {spec,due:t,left:spec.steps,waits:0,input:spec.after?null:spec.x};
}

// Input, automatic processing, and an executed motor command compete for a
// common budget. No candidate changes a learned weight during arbitration.
function allocate(c,s,t,due,events,charges) {
  const {d,a,m,position}=s;
  const body=c.body, delta=s.t<0?0:t-s.t;
  const B=clip(s.B+(body.regen-body.keep)*delta);
  const capacity=body.capacity*B;
  const readyJobs=s.jobs.concat(events.filter(e=>e.type==='lesson'||e.type==='compute')
      .map(e=>startJob(e,t))).sort((a,b)=>cmp(a.spec.job,b.spec.job));
  const jobs=readyJobs.map(j=>{
    if(j.input!==null) return j;
    const prior=s.recall.find(e=>e.id===j.spec.after);
    return prior?{...j,input:prior.y}:j;
  });
  const map=new Map(c.edges.map(e=>[e.id,e]));
  // Never plan a path through an endpoint that this version cannot execute.
  const cues=new Map(events.filter(e=>e.type==='cue').map(e=>[e.edge,e]));
  const paid=new Map();
  for(const q of charges){
    if(q.allowed)paid.set(q.edge,q.view);
    else cues.delete(q.edge);
  }
  const trials=new Map(),values=new Map();
  for(const e of c.edges)if(e.discover&&!cues.has(e.id))values.set(e.id,null);
  for(const e of c.edges) if(e.skill!==null) values.set(e.id,executeSkill(s.skills,e.skill,e.input));
  const graph=values.size ? {...s.graph,edges:s.graph.edges.filter(e=>values.get(e.id)!==null)} : s.graph;
  const proposals=advise(graph,{position,t,d,a,options:c});
  const channels=[];
  for(const suggestion of proposals) {
    const e=map.get(suggestion.id);
    if(t%e.period!==e.phase) continue;
    channels.push({kind:'motor',id:e.id,auto:e.auto,weight:suggestion.weight,
        threshold:e.threshold,bias:0,suggestion});
  }
  if(due.read) channels.push({kind:'read',id:'read',weight:0,bias:c.mind.zBias,
    auto:c.mind.auto+c.mind.emotionCost*loadOf(s.mind,c.mind.load),threshold:c.mind.threshold});
  for(const {spec,due:when,input} of jobs) if(when===t&&input!==null) {
    channels.push({kind:'task',id:spec.job,weight:spec.weight,auto:spec.auto,
      threshold:spec.threshold,bias:0});
  }
  const reg=channels.some(k=>k.auto>0||m*k.weight>0)?Math.min(capacity,body.control):0;
  const reserved=Math.min(capacity-reg,body.reserve);
  const resource=capacity-reg-reserved;
  const z=s.p.z;
  const out=!channels.length?{effort:[],unused:resource}:D.route(m,{resource,z,weights:channels.map(k=>k.weight),
      threshold:channels.map(k=>k.threshold),auto:channels.map(k=>k.auto),affinity:channels.map(k=>k.bias)});
  let winner=null, used=0, directed=0, canRead=false;
  const working=new Set();
  for(const [i,k] of channels.entries()) {
    k.allocation=out.effort[i];
    k.directed=out.contribution[i];
    k.feasible=out.feasible[i];
    // No program runs on a channel that did not obtain its minimum allocation.
    if(k.feasible&&k.kind==='motor'&&cues.has(k.id)){
      const trial=plan(s,c.discovery,map.get(k.id).need,cues.get(k.id),paid.get(k.id));
      if(trial){
        k.threshold+=c.discovery.stepCost*(trial.parts.length-1);
        k.feasible=k.allocation>=k.threshold;
        if(k.feasible){trials.set(k.id,trial);values.set(k.id,trial.value);}
      }else k.feasible=false;
    }
    used+=k.allocation; directed+=k.directed;
    if(!k.feasible) continue;
    if(k.kind==='read') canRead=true;
    else if(k.kind==='task') working.add(k.id);
    else if(!winner || k.allocation>winner.allocation) winner=k;
  }
  const ledger={capacity,control:reg,reserved,used,free:out.unused};
  check(Math.abs(used+reg+reserved+out.unused-capacity)<1e-10,'resource conservation');
  let action=null;
  if(winner) {
    const {id,directed:credit,suggestion,threshold}=winner;
    const {from,to,need}=map.get(id);
    action={id,at:t,from,to,need,token:need===null?null:'motor-'+t,
      goal:credit>0&&credit>=threshold?suggestion.goal:null,value:values.get(id)??null};
    if(trials.has(id))action.trial=trials.get(id);
  }
  return {ledger,channels,action,canRead,working,jobs,directed:clip(directed),
    B:clip(B-body.fatigue*(used+reg))};
}

function processJobs(c,s,t,events,allocation) {
  const jobs=[],examples=[],results=[],completed=[],cancelled=[],failed=[];
  const kills=new Set(events.filter(e=>e.type==='cancel').map(e=>e.job));
  const forget=new Set(events.filter(e=>e.type==='forget').map(e=>e.skill));
  for (const job of allocation.jobs) {
    const {spec,due,input}=job;
    const left=job.left-Number(allocation.working.has(spec.job));
    if(left===0) {
      // At a shared completion time both results stand, even if a cancel
      // proposal arrives at exactly this time.
      if(spec.type==='lesson') {
        examples.push({skill:spec.skill,x:input,y:spec.y});
      } else {
        const y=executeSkill(s.skills,spec.skill,input);
        if(y===null){ failed.push(spec.job); continue; }
        results.push({type:'result',id:spec.job,skill:spec.skill,x:input,y});
      }
      completed.push(spec.job);
    } else if(kills.has(spec.job)) cancelled.push(spec.job);
    else {
      const waits=job.waits+Number(input===null&&due===t);
      // A result becomes available only after compilation. A failed source,
      // an evicted message or a missing input must not keep scheduling forever.
      if(input===null&&due===t&&(waits>=128||(s.finished.includes(spec.after)&&
         !s.mind.pending.some(e=>e.type==='result'&&e.id===spec.after)))) {
        failed.push(spec.job);
      } else jobs.push({...job,left,waits,due:due===t?addTime(t,spec.period):due});
    }
  }
  let skills=examples.length?learnSkills(s.skills,examples,{install:c.install}):s.skills;
  // Explicit withdrawal overrides installation in a conflicting batch.
  for(const id of [...forget].sort()) skills=removeSkill(skills,id);
  return {jobs,skills,results,completed,cancelled,failed};
}
module.exports={allocate,processJobs,nextTime,addTime};
