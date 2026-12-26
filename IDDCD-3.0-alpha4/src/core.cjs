'use strict';
const {normalize,check,stimulus,period,name}=require('./config.cjs');
const {allocate,processJobs,nextTime,addTime}=require('./activities.cjs');
const {updateMind}=require('./appraisal.cjs');
const {updateGraph}=require('./graph.cjs');
const {spontaneous}=require('./coordination.cjs');
const {integrate}=require('./balance.cjs');
const meter=require('./budget.cjs');
const discovery=require('./discovery.cjs');
const {FORMAT,init,enqueue,validateSnapshot}=require('./state.cjs');

// All writes are proposals from the pre-batch state. The reference to the new
// state is published exactly once, after every proposal has succeeded.
function batch(c,s) {
  check(!s.pending,'feedback required for '+s.pending?.token);
  const t=nextTime(s,c);
  const clocks={...s.clocks}, due={};
  for(const [k,p] of Object.entries(c.clocks)) {
    due[k]=clocks[k]===t;
    if(due[k]) clocks[k]=addTime(t,p);
  }
  let cut=0;
  while(cut<s.queue.length&&s.queue[cut].due===t) cut++;
  const events=s.queue.slice(0,cut).map(x=>x.event);
  const feedback=events.filter(e=>e.type==='outcome');
  const paid=meter.settle(s,c,events);
  const alloc=allocate(c,s,t,due,events.filter(e=>['compute','lesson','cue'].includes(e.type)),paid.charges);
  const {action,channels,ledger}=alloc;
  const tasks=processJobs(c,s,t,events,alloc);
  const balance=integrate(s,c,due,events,feedback,alloc);
  const graph=feedback.length?updateGraph(s.graph,feedback,t,c):s.graph;
  const messages=events.filter(e=>e.type==='appraisal').concat(tasks.results,
    feedback.map(e=>({type:'feedback',id:e.token,edge:e.id,y:e.y,need:e.need})));
  const mind=updateMind(s.mind,{...c.mind,t,d:s.d,a:s.a,events:messages,
    canRead:alloc.canRead,decay:due.emotion?c.mind.decay:1});
  const recall=mind.visible.some(e=>e.type==='result')?
    s.recall.concat(mind.visible.filter(e=>e.type==='result')).slice(-128):s.recall;
  const finished=s.finished.concat(tasks.completed,tasks.failed,tasks.cancelled);
  const acquired=discovery.update(s,tasks.skills,feedback,c,paid.accounts);
  const pending=action?.token?{at:t,id:action.id,need:action.need,token:action.token}:null;
  if(action?.trial)pending.trial=action.trial;
  let next={...s,t,clocks,queue:s.queue.slice(cut),...balance.changed,graph,mind,
    B:alloc.B,recall,finished,jobs:tasks.jobs,skills:acquired.skills,accounts:acquired.accounts,
    paidCues:s.paidCues+paid.charges.filter(q=>q.allowed).length,
    discovery:acquired.records,organization:acquired.organization,position:action?.to??s.position,
    pending,attempts:s.attempts+Number(pending!==null)};
  const proposals=spontaneous(c,s,t,alloc.jobs,tasks.results);
  for(const job of proposals) next=enqueue(next,addTime(t,1),job);
  const frame={t,due,proposals,charges:paid.charges,exhaustions:acquired.exhaustions,changes:acquired.changes,adaptations:acquired.adaptations,position:s.position,d:s.d,a:s.a,m:s.m,z:s.p.z,
    blocked:balance.b,generated:balance.generated,pressure:balance.pressure,
    channels,ledger,action,feedback,visible:mind.visible,births:mind.births,
    results:tasks.results,completed:tasks.completed,failed:tasks.failed,cancelled:tasks.cancelled,
    versions:{graph:graph.version,skills:next.skills.version},
    next:{position:next.position,d:next.d,a:next.a,m:next.m,z:next.p.z,p:next.p.levels,B:next.B}};
  return {next,frame};
}

class Core {
  #c; #s;
  constructor(config={}) {
    this.#c=normalize(config);
    this.#s=init(this.#c);
  }
  get nextTime(){return nextTime(this.#s,this.#c);}
  get time(){return this.#s.t;}
  // Read-only forecast of the view, never of the environment or the correct answer.
  quote(edge,context){
    const e=this.#c.edges.find(v=>v.discover&&v.id===edge);
    check(e&&name(context),'unknown discovery edge or context');
    check(this.#c.discovery.budget!==null,'quote requires discovery.budget');
    return structuredClone(meter.quote(this.#s,this.#c.discovery,e.need,edge,context));
  }
  preview(edge,context){
    if(this.#c.discovery.budget!==null)return this.quote(edge,context).view;
    const e=this.#c.edges.find(v=>v.discover&&v.id===edge);
    check(e&&name(context),'unknown discovery edge or context');
    return structuredClone(discovery.preview(this.#s,this.#c.discovery,e.need,edge,context));
  }
  predict(edge,context,x){return discovery.predict(this.#s.skills,this.#s.discovery,edge,context,x);}
  get pending(){return structuredClone(this.#s.pending);}
  schedule(at,event) {
    const e=stimulus(event,this.#c.needs.length);
    if(e.type==='cue')check(this.#c.edges.some(k=>k.id===e.edge&&k.discover),'unknown cue edge');
    check(!e.job?.startsWith('@pair/')&&!(e.type==='lesson'&&e.skill.startsWith('seq/')),
      'reserved coordination namespace');
    this.#s=enqueue(this.#s,at,e);
    return this;
  }
  step() {
    const {next,frame}=batch(this.#c,this.#s);
    const result=structuredClone(frame);
    this.#s=next;
    return result;
  }
  feedback(token,y,delay=1) {
    const r=this.#s.pending;
    check(r&&r.token===token,'no matching motor decision');
    check(period(delay)&&(y===null||y===0||y===1),'feedback must be 0, 1, or null with positive delay');
    const s=y===null?{...this.#s,missing:this.#s.missing+1}:
      enqueue(this.#s,addTime(r.at,delay),{...r,type:'outcome',y});
    this.#s={...s,pending:null};
    return this;
  }
  // An observer may inspect internal states, never use a future receipt here.
  inspect() {
    const {queue,ids,...observed}=this.#s;
    return structuredClone(observed);
  }
  // A snapshot is privileged. It contains the future inbox, not just current perception.
  snapshot() {return structuredClone({format:FORMAT,config:this.#c,state:this.#s});}
  static resume(input) {
    const {c,s}=validateSnapshot(input);
    const core=new Core(c);
    core.#s=s;
    return core;
  }
}
module.exports={Core};
