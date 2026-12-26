'use strict';
// IDDCD 3.0.0-alpha.1 | Node.js | run directly for demo or require for API.
// Dynamics derived from IDDCD 2.1. See the source package for tests and experimental boundaries.
const factories={"index.cjs":function(module,internal,entry){
'use strict';
const {Core}=internal("src/core.cjs");
const {assess,executeSkill}=internal("src/skills.cjs");
const {sequenceName}=internal("src/coordination.cjs");
module.exports={Core,sequenceName,assess,executeSkill,version:'3.0.0-alpha.1'};

},
"src/activities.cjs":function(module,internal,entry){
'use strict';
const D = internal("src/dynamics.cjs");
const {advise} = internal("src/graph.cjs");
const {executeSkill,learnSkills,removeSkill} = internal("src/skills.cjs");
const {loadOf} = internal("src/appraisal.cjs");
const {check,cmp,nat,clip} = internal("src/config.cjs");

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
  for(const e of c.edges) if(e.from===s.position)
    t=Math.min(t,availableAt(s.t+1,e));
  check(nat(t)&&t>s.t,'next event time');
  return t;
}
function startJob(spec,t) {
  return {spec,due:t,left:spec.steps,waits:0,input:spec.after?null:spec.x};
}

// Input, automatic processing, and an executed motor command compete for a
// common budget. No candidate changes a learned weight during arbitration.
function allocate(c,s,t,due,events) {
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
  const values=new Map();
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

},
"src/appraisal.cjs":function(module,internal,entry){
'use strict';

// UDM §6、§12.1。评价事件已经给定；外部路径失败不会在这里变成“不可能”。
// 读出代表本刻可访问的消息。情绪生成不依赖这些消息能否被读出。
const MAX_PENDING = 128;
const appraisalFields = [
  'type', 'id', 'need', 'source', 'target', 'context', 'deadline',
  'judgment', 'confidence', 'doubt', 'phase'
];
const mindFields = ['hope', 'despair', 'visible', 'pending', 'births', 'lastTick', 'dropped'];
const unit = n => Number.isFinite(n) && n >= 0 && n <= 1;
const natural = n => Number.isSafeInteger(n) && n >= 0;
const name = s => typeof s === 'string' && s.trim().length > 0;
const eventKey = e => e.type + ':' + e.id;

function check(condition, label) {
  if (!condition) throw new TypeError('appraisal: ' + label);
}

function exact(row, fields) {
  return row && typeof row === 'object' && !Array.isArray(row) &&
    Object.keys(row).length === fields.length && fields.every(k => Object.hasOwn(row, k));
}

function vector(values, count, valid, label) {
  check(Array.isArray(values) && values.length === count, label);
  for (let i = 0; i < count; i++) check(valid(values[i]), label);
}

function checkAppraisal(e, count) {
  check(natural(count) && exact(e, appraisalFields) && e.type === 'appraisal', 'fields');
  check(name(e.id) && name(e.source) && name(e.target) && name(e.context), 'source / target / context');
  check(natural(e.need) && e.need < count && natural(e.deadline), 'need / deadline');
  check(['possible', 'impossible', 'unknown'].includes(e.judgment), 'judgment');
  check(unit(e.confidence) && typeof e.doubt === 'boolean', 'confidence / doubt');
  check(e.phase === 'mid' || e.phase === 'final', 'phase');
  return true;
}

function checkEvent(e, count) {
  if (e?.type === 'appraisal') return checkAppraisal(e, count);
  if (e?.type === 'result') {
    check(exact(e, ['type', 'id', 'skill', 'x', 'y']) && name(e.id) && name(e.skill) &&
      Number.isSafeInteger(e.x) && Number.isSafeInteger(e.y), 'result');
    return;
  }
  check(e?.type === 'feedback' && exact(e, ['type', 'id', 'edge', 'y', 'need']) &&
    name(e.id) && name(e.edge) && (e.y === 0 || e.y === 1) &&
    natural(e.need) && e.need < count, 'feedback');
}

function createMind(count) {
  check(natural(count) && count > 0, 'need count');
  return {
    hope: Array(count).fill(0), despair: Array(count).fill(0),
    visible: [], pending: [], births: [], lastTick: -1, dropped: 0
  };
}

function validateMind(mind, count) {
  check(natural(count) && count > 0 && exact(mind, mindFields), 'state');
  const stock = v => Number.isFinite(v) && v >= 0;
  vector(mind.hope, count, stock, 'hope');
  vector(mind.despair, count, stock, 'despair');
  check((mind.lastTick === -1 || natural(mind.lastTick)) && natural(mind.dropped), 'clock / drops');
  check(Array.isArray(mind.pending) && mind.pending.length <= MAX_PENDING &&
    Array.isArray(mind.visible) && mind.visible.length <= MAX_PENDING, 'queues');
  const ids = new Set();
  for (const row of [...mind.pending, ...mind.visible]) {
    checkEvent(row, count);
    check(!ids.has(eventKey(row)), 'duplicate message');
    ids.add(eventKey(row));
  }
  check(Array.isArray(mind.births), 'births');
  if (mind.lastTick === -1) {
    check(!ids.size && !mind.births.length && !mind.dropped &&
      !mind.hope.some(Boolean) && !mind.despair.some(Boolean), 'initial state');
  }
  const birthIds = new Set();
  const h = Array(count).fill(0), v = Array(count).fill(0);
  for (const row of mind.births) {
    const { hope, despair, ...event } = row;
    checkAppraisal(event, count);
    check(!birthIds.has(row.id) && unit(hope) && unit(despair) &&
      (hope === 0 || event.judgment === 'possible') &&
      (despair === 0 || event.judgment === 'impossible') &&
      (event.deadline >= mind.lastTick || !(hope || despair)), 'birth');
    birthIds.add(row.id);
    h[row.need] += hope;
    v[row.need] += despair;
  }
  check(h.every((x, i) => x <= mind.hope[i] && v[i] <= mind.despair[i]), 'birth exceeds stock');
  return true;
}

// 每个局部时钟提交一次留存。相同时刻不重复收费或衰减。
function updateMind(mind, {
  t, d, a, events = [], canRead, decay = 0.5, topK = 1, intermediate = false
}) {
  const count = mind.hope.length;
  check(natural(t) && t > mind.lastTick, 'non-increasing clock');
  vector(d, count, unit, 'deficit');
  vector(a, count, unit, 'activation');
  check(unit(decay) && natural(topK) && typeof intermediate === 'boolean' &&
    typeof canRead === 'boolean' && Array.isArray(events), 'controls');

  // 最多读取上一批已有的消息。先到先读，同批优先考虑当前活跃的需要，
  // 同分时用稳定编号裁决。机会不足的项目可等待后续调度。
  const slots = canRead ? topK : 0;
  const visible = mind.pending.slice(0, slots).map(row => ({ ...row }));
  const waiting = mind.pending.slice(slots);
  const ids = new Set(mind.pending.map(eventKey));
  for (const event of events) {
    checkEvent(event, count);
    check(!ids.has(eventKey(event)), 'duplicate message');
    ids.add(eventKey(event));
  }
  const score = e => e.type === 'result' ? 1 : d[e.need] * a[e.need];
  const batch = [...events].sort((u, v) =>
    score(v) - score(u) || (eventKey(u) < eventKey(v) ? -1 : eventKey(u) > eventKey(v) ? 1 : 0));

  // 新生和留存分账。未知、过期和未开放的中间评价仍可被编译。
  const hope = mind.hope.map(x => x * decay);
  const despair = mind.despair.map(x => x * decay);
  const births = [];
  for (const event of batch) {
    if (event.type !== 'appraisal') continue;
    const i = event.need;
    const eligible = t <= event.deadline && (intermediate || event.phase === 'final');
    const amount = eligible ? d[i] * a[i] : 0;
    const h = event.judgment === 'possible' ? amount : 0;
    const v = event.judgment === 'impossible' ? amount : 0;
    hope[i] += h;
    despair[i] += v;
    births.push({ ...event, hope: h, despair: v });
  }

  // 满载时先淘汰最早未读项。单批超过容量时保留该批优先级最高的部分。
  const room = Math.max(0, MAX_PENDING - batch.length);
  const keep = waiting.slice(Math.max(0, waiting.length - room));
  const pending = keep.concat(batch.slice(0, MAX_PENDING)).map(row => ({ ...row }));
  const dropped = mind.dropped + (waiting.length + batch.length - pending.length);
  check(natural(dropped), 'drop counter overflow');
  return { hope, despair, visible, pending, births, lastTick: t, dropped };
}

// 仅在各需要内部组合，再跨需要求和。该选项不覆盖原始的两条情绪记录。
function loadOf(mind, mode) {
  check(['sum', 'net', 'max'].includes(mode), 'load mode');
  return mind.hope.reduce((acc, h, i) => {
    const v = mind.despair[i];
    return acc + (mode === 'net' ? Math.abs(h - v) : mode === 'max' ? Math.max(h, v) : h + v);
  }, 0);
}

module.exports = { createMind, updateMind, validateMind, loadOf, checkAppraisal };

},
"src/balance.cjs":function(module,internal,entry){
'use strict';
const D = internal("src/dynamics.cjs");
const {clip,check,unit,nonnegative}=internal("src/config.cjs");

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

},
"src/config.cjs":function(module,internal,entry){
'use strict';
const {checkAppraisal} = internal("src/appraisal.cjs");
const D = internal("src/dynamics.cjs");

const isObject = x => !!x && typeof x === 'object' && !Array.isArray(x)
  && [Object.prototype,null].includes(Object.getPrototypeOf(x));
const nonnegative = v => Number.isFinite(v) && v >= 0;
const unit = v => nonnegative(v) && v <= 1;
const nat = v => Number.isSafeInteger(v) && v >= 0;
const period = v => nat(v) && v > 0;
const name = v => typeof v === 'string' && v.trim().length > 0 && v.length<=128;
const bool = v => typeof v === 'boolean';
const numeric = v => Number.isSafeInteger(v);
const cmp = (a,b) => a<b?-1:a>b?1:0;
const clip = x => Math.max(0,Math.min(1,x));
function check(ok, label) { if(!ok) throw new RangeError('IDDCD: '+label); }
function keys(value, allowed, label, all=false) {
  check(isObject(value) && Object.keys(value).every(k=>allowed.includes(k)) &&
        (!all || allowed.every(k=>Object.hasOwn(value,k))), label);
}
function list(xs, fn, label, min=0) {
  check(Array.isArray(xs)&&xs.length>=min, label);
  for (let i=0;i<xs.length;i++) check(Object.hasOwn(xs,i)&&fn(xs[i]),label+'['+i+']');
}
function fields(input, defaults, types, label) {
  keys(input,Object.keys(defaults),label);
  const output={...defaults,...input};
  for(const [k,v] of Object.entries(output)) check((types[k]??unit)(v),label+'.'+k);
  return output;
}
const oneOf = (...opts) => s=>opts.includes(s);
const nullable = f=>x=>x===null||f(x);
const needDefaults={d:.8,a:1,l:.10,tonic:.08,sensitivity:.04,dose:.48,
  theta:.35,block:null,affectGain:0};
const defaults={
  policy:'joint',learning:'adaptive',retry:'timed',horizon:8,
  drive:{},needs:[{}],position:'home',edges:[],
  clocks:{},body:{},pressure:{},mind:{},install:true,compose:false
};
const periods={life:1,need:1,drive:1,pressure:1,emotion:1,read:1};
function normalize(input={}) {
  keys(input,Object.keys(defaults),'configuration');
  const c=structuredClone({...defaults,...input});
  check(oneOf('joint','learn','plan')(c.policy) &&
    oneOf('adaptive','fixed','meta','frozen')(c.learning) &&
    oneOf('none','timed','constant')(c.retry) && period(c.horizon) &&
    c.horizon<=64 && name(c.position) && bool(c.install)&&bool(c.compose),'options');
  c.clocks=fields(c.clocks,periods,Object.fromEntries(Object.keys(periods).map(k=>[k,period])),'clocks');
  c.body=fields(c.body,{initial:1,capacity:1,regen:0,keep:0,fatigue:0,control:0,reserve:0},{},'body');
  c.pressure=fields(c.pressure,{gate:.30,delay:2,k:.12,rate:.10,relief:.04},
    {delay:period,gate:nonnegative,k:nonnegative,rate:nonnegative,relief:nonnegative},'pressure');
  c.mind=fields(c.mind,{auto:.30,threshold:.10,zBias:1,decay:.8,topK:4,
      intermediate:false,emotionCost:0,load:'sum'},
    {zBias:v=>Number.isFinite(v)&&Math.abs(v)<=1,topK:nat,intermediate:bool,
      load:oneOf('sum','net','max'),emotionCost:nonnegative,auto:nonnegative},'mind');
  keys(c.drive,Object.keys(D.settings()),'drive');
  c.drive=D.settings(c.drive);
  list(c.needs,isObject,'needs',1);
  c.needs=c.needs.map(n=>fields(n,needDefaults,{block:nullable(unit)},'need'));
  const ids=new Set();
  list(c.edges,isObject,'edges');
  c.edges=c.edges.map(e=>{
    const o=fields(e,{id:'',from:'home',to:'home',need:0,period:1,phase:0,
      threshold:.2,auto:0,skill:null,input:0},{
        id:name,from:name,to:name,need:nullable(i=>nat(i)&&i<c.needs.length),
        period,phase:nat,auto:nonnegative,skill:nullable(name),input:numeric},'edge');
    check(!ids.has(o.id)&&o.phase<o.period,'edge id/phase');
    ids.add(o.id);
    return o;
  }).sort((a,b)=>cmp(a.id,b.id));
  return c;
}

// There is no public "success" stimulus. Only a receipt for an actual motor
// decision can create a feedback message.
function stimulus(raw,n) {
  check(isObject(raw),'stimulus');
  const e=structuredClone(raw);
  switch(e.type) {
    case 'appraisal':
      checkAppraisal(e,n);
      return e;
    case 'signal':
      keys(e,['type','need','d','a','block'],'signal');
      check(nat(e.need)&&e.need<n&&Object.keys(e).length>2,'signal.need');
      for(const k of ['d','a','block']) if(Object.hasOwn(e,k))
        check(unit(e[k])||(k==='block'&&e[k]===null),'signal.'+k);
      return e;
    case 'release': {
      const r=fields(e,{type:'release',run:0,goal:0,overlap:0,extra:0},
        {type:name,run:nonnegative,goal:nonnegative,overlap:nonnegative,extra:nonnegative},'release');
      check(r.overlap<=Math.min(r.run,r.goal)&&(!r.extra||(r.run>0&&r.goal>0)),'release overlap or extra');
      return r;
    }
    case 'forget':
    case 'cancel': {
      const k=e.type==='forget'?'skill':'job';
      keys(e,['type',k],e.type,true);
      check(name(e[k])&&(e.type!=='forget'||!['I','A','B'].includes(e[k])),e.type);
      return e;
    }
    case 'lesson':
    case 'compute': {
      const types={type:name,job:name,skill:name,period,steps:period,auto:nonnegative,
        weight:nonnegative,threshold:unit,x:numeric};
      const def={type:e.type,job:'',skill:'',period:1,steps:1,auto:.6,weight:0,threshold:.5};
      if(e.type==='lesson') {
        check(!['A','B','I'].includes(e.skill),'primitive name');
        types.y=numeric;
        return fields(e,{...def,x:null,y:null},types,'lesson');
      }
      types.after=nullable(name);
      const job=fields(e,{...def,x:0,after:null},types,'compute');
      check(job.job!==job.after,'self dependency');
      return job;
    }
    default: throw new RangeError('unknown stimulus: '+String(e.type));
  }
}
module.exports={normalize,stimulus,check,keys,list,nat,name,period,unit,nonnegative,clip,cmp};

},
"src/coordination.cjs":function(module,internal,entry){
'use strict';
const {name,check,stimulus}=internal("src/config.cjs");

// This is a routing key for repeated computations, not a proof that the
// operations should be installed. Only the input/output samples reach fitting.
function sequenceName(first,second) {
  check(name(first)&&name(second),'sequence names');
  const label='seq/'+first.length+'/'+first+second;
  check(name(label),'sequence label too long');
  return label;
}
function spontaneous(c,s,t,jobs,results) {
  if(!c.compose||!results.length) return [];
  const proposals=[];
  for(const r of results) {
    const spec=jobs.find(j=>j.spec.job===r.id).spec;
    if(!spec.after)continue;
    const parent=s.recall.find(p=>p.id===spec.after);
    if(!parent||parent.y!==r.x||[parent.skill,r.skill].includes('I'))continue;
    if(parent.skill.length+r.skill.length>119)continue;
    const skill=sequenceName(parent.skill,r.skill);
    // No judgement or expected output from the environment, no evaluator.
    if(s.skills.installed.some(e=>e.skill===skill))continue;
    proposals.push(stimulus({type:'lesson',job:'@pair/'+t+'/'+proposals.length,
      skill,x:parent.x,y:r.y},c.needs.length));
  }
  return proposals;
}
module.exports={sequenceName,spontaneous};

},
"src/core.cjs":function(module,internal,entry){
'use strict';
const {normalize,check,stimulus,period}=internal("src/config.cjs");
const {allocate,processJobs,nextTime,addTime}=internal("src/activities.cjs");
const {updateMind}=internal("src/appraisal.cjs");
const {updateGraph}=internal("src/graph.cjs");
const {spontaneous}=internal("src/coordination.cjs");
const {integrate}=internal("src/balance.cjs");
const {FORMAT,init,enqueue,validateSnapshot}=internal("src/state.cjs");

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
  const alloc=allocate(c,s,t,due,events);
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
  const pending=action?.token?{at:t,id:action.id,need:action.need,token:action.token}:null;
  let next={...s,t,clocks,queue:s.queue.slice(cut),...balance.changed,graph,mind,
    B:alloc.B,recall,finished,jobs:tasks.jobs,skills:tasks.skills,position:action?.to??s.position,
    pending,attempts:s.attempts+Number(pending!==null)};
  const proposals=spontaneous(c,s,t,alloc.jobs,tasks.results);
  for(const job of proposals) next=enqueue(next,addTime(t,1),job);
  const frame={t,due,proposals,position:s.position,d:s.d,a:s.a,m:s.m,z:s.p.z,
    blocked:balance.b,generated:balance.generated,pressure:balance.pressure,
    channels,ledger,action,feedback,visible:mind.visible,births:mind.births,
    results:tasks.results,completed:tasks.completed,failed:tasks.failed,cancelled:tasks.cancelled,
    versions:{graph:graph.version,skills:tasks.skills.version},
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
  get pending(){return structuredClone(this.#s.pending);}
  schedule(at,event) {
    const e=stimulus(event,this.#c.needs.length);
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

},
"src/dynamics.cjs":function(module,internal,entry){
// Derived verbatim from IDDCD 2.1, Dynamics. See PROVENANCE.md.
const Dynamics = (()=>{
'use strict';
const sum = xs => xs.reduce((s, x) => s + x, 0);
const kinds = ['instant','common','twin','mixed','stock'];
const modes = {instant:'即时响应', common:'单状态', twin:'等速双状态', mixed:'快慢双状态', stock:'累加存量'};
const defaults = Object.freeze({kind:'common', rho:.75, spread:.15, rise:1, cap:3, cost:0});
function check(ok, message) { if (!ok) throw new RangeError(message); }
function nonneg(x) {return Number.isFinite(x) && x >= 0;}
function unit(x) {return nonneg(x) && x <= 1;}
function vec(a,n,ok,name) {
  check(Array.isArray(a) && a.length===n, name);
  for (let i=0; i<n; i++) check(ok(a[i]), name);
}
function settings(options={}) {
  const c={...defaults,...options};
  check(Object.keys(c).every(k=>Object.hasOwn(defaults,k)), 'unknown drive setting');
  check(kinds.includes(c.kind) && unit(c.rho) && unit(c.spread) && unit(c.cost) &&
        nonneg(c.rise) && c.rise>0 && nonneg(c.cap) && c.cap>0, 'drive parameters');
  check(c.kind!=='mixed' || (c.rho>=c.spread && c.rho+c.spread<=1), 'invalid two retention rates');
  return Object.freeze(c);
}
function generate(d,a) {
  check(Array.isArray(d)&&d.length>0,'need dimension');
  vec(d,d.length,unit,'deficit'); vec(a,d.length,unit,'activation');
  // Product is a provisional input law, not the definition of current strength.
  const g = d.map((x,i)=>x*a[i]);
  return {g, total:sum(g)};
}
function initial(c) {return (c.kind==='mixed'||c.kind==='twin')?[0,0]:[0];}
function advance(prev,input,c,share=.5) {
  const two=c.kind==='twin'||c.kind==='mixed';
  vec(prev,two?2:1,x=>nonneg(x)&&x<=c.cap,'drive state');
  check(nonneg(input),'input');
  const target=Math.min(c.cap,input);
  const m=sum(prev);
  check(unit(share)&&m<=c.cap+1e-10,'state mass or split fraction');
  if (c.kind==='instant') return {state:[target],m:target,target,converged:true};
  if (c.kind==='stock') {
    const next=Math.min(c.cap,c.rho*m+input);
    return {state:[next],m:next,target,converged:Math.abs(next-target)<1e-9};
  }
  // For a rise, split ONLY the increment into two anonymous components.
  // For a fall, the same fraction of each component is above target.
  // Equal retention yields identical totals even for different internal splits.
  let state;
  if (m<=target) {
    const delta=Math.min(c.rise,target-m);
    state=two?[prev[0]+share*delta,prev[1]+(1-share)*delta]:[m+delta];
  } else {
    const retained=target/m;
    state=prev.map((x,k)=>{
      const r=c.rho+(c.kind==='mixed'?(k===0?-c.spread:c.spread):0);
      return x*(retained+(1-retained)*r);
    });
  }
  const stateM=sum(state);
  return {state,m:stateM,target,converged:Math.abs(stateM-target)<1e-9};
}
function settle(state,usage,c) {
  check(unit(usage),'usage');
  // Cost is an experimental switch. The baseline makes no charge per use.
  return state.map(x=>x*(1-c.cost*usage));
}
// Direction, automatic processing, resource allocation and execution are separate.
// Each opportunity is one activity, not necessarily a source of motivation.
function route(m, {weights, resource=1, threshold=0, available, auto, affinity, z=0, order=0}) {
  const n=weights.length;
  const limits=Array.isArray(threshold)?threshold:Array(n).fill(threshold);
  vec(limits,n,nonneg,'threshold');
  check(n>0 && nonneg(m) && nonneg(z) && unit(resource) &&
     Number.isSafeInteger(order) && order>=0 && order<n, 'routing input');
  vec(weights,n,nonneg,'weights');
  const open=available??Array(n).fill(true);
  const base=auto??Array(n).fill(0);
  const bias=affinity??Array(n).fill(0);
  vec(open,n,x=>typeof x==='boolean','available');
  vec(base,n,nonneg,'automatic'); vec(bias,n,x=>Number.isFinite(x)&&Math.abs(x)<=1,'affinity');
  const directed=weights.map(w=>w*m);
  const gain=bias.map(x=>1+x*(z/(1+z)));
  const claims=directed.map((q,j)=>open[j]?(q+base[j])*gain[j]:0);
  const scale=resource/Math.max(1,sum(claims));
  const effort=claims.map(x=>x*scale);
  const contribution=directed.map((q,j)=>open[j]?q*gain[j]*scale:0);
  const feasible=effort.map((x,i)=>x>0 && x>=limits[i]);
  let act=-1;
  for(let j=0;j<n;j++) {
    const i=(order+j)%n;
    if(feasible[i] && (act<0 || effort[i]>effort[act])) act=i;
  }
  // An automatic channel alone may run but cannot form a new goal.
  const goalCandidate=act>=0 && contribution[act]>0 && contribution[act]>=limits[act]?act:-1;
  const unused=Math.max(0,resource-sum(effort));
  return {directed,contribution,effort,unused,feasible,act,goalCandidate};
}
// Pressure and the proposed Z variable are model constructs. All quantities are unitless.
// No generation of Z spends pressure. Release does not itself modify pressure.
function neutral(n) {
  check(Number.isSafeInteger(n)&&n>0,'pressure dimension');
  return {levels:Array(n).fill(0), age:0, z:0};
}
function pressure(prev, {d,a,blocked,feedback,theta,synergy=0,inhibition=0,overlap=0,
    gate=.30, delay=2, k=.12, rate=.10, releaseRun=0,releaseGoal=0,releaseOverlap=0,releaseExtra=0}) {
  const {g}=generate(d,a), n=g.length;
  const relief=feedback??Array(n).fill(0), th=theta??Array(n).fill(.35);
  vec(prev.levels,n,nonneg,'pressure'); vec(blocked,n,unit,'obstruction');
  vec(relief,n,nonneg,'relief'); vec(th,n,unit,'adaptation');
  check(Number.isSafeInteger(prev.age)&&prev.age>=0&&Number.isSafeInteger(delay)&&delay>=1,
        'duration');
  check([prev.z,synergy,inhibition,overlap,gate,k,rate,releaseRun,releaseGoal,releaseOverlap,releaseExtra].every(nonneg),
        'pressure parameters');
  check(releaseOverlap<=Math.min(releaseRun,releaseGoal)&&(!releaseExtra||(releaseGoal>0&&releaseRun>0)),
        'interaction without two release paths');
  const added=g.map((x,i)=>k*x*Math.max(0,blocked[i]-th[i]));
  const levels=added.map((x,i)=>Math.max(0,prev.levels[i]+x-relief[i]));
  const raw=sum(levels);
  const effective=raw>0?Math.max(0,raw+synergy-inhibition-overlap):0;
  const age=effective>gate?prev.age+1:0;
  const born=age>=delay?rate*(effective-gate):0;
  const releaseCap=releaseRun+releaseGoal-releaseOverlap+releaseExtra;
  const released=Math.min(prev.z+born,releaseCap);
  const z=prev.z+born-released;
  check(Number.isFinite(z),'overflow in Z');
  return {next:{levels,age,z},added,effective,born,released,
          saturated:born>0&&released>=prev.z+born};
}
return {generate, settings, modes, kinds, initial, advance, settle, route, neutral, pressure};

})();
module.exports = Dynamics;

},
"src/graph.cjs":function(module,internal,entry){
'use strict';

// 一个图版本对应一次非空的证据提交，版本计数不用于判定能力获得。
const RATE_SLOW = 0.10, RATE_FAST = 0.40, DISCOUNT = 0.85;
const natural = x => Number.isSafeInteger(x) && x >= 0;
const unit = x => Number.isFinite(x) && x >= 0 && x <= 1;
const name = x => typeof x === 'string' && x.trim() !== '' && x.length <= 128;
function check(ok, why) {
  if (!ok) throw new RangeError('graph: ' + why);
}
function shape(obj, fields) {
  return obj && typeof obj === 'object' && !Array.isArray(obj)
    && Object.keys(obj).length === fields.length && fields.every(k => Object.hasOwn(obj, k));
}
const FIELDS = ['id','from','to','need','n','s','w','eta','last','fast','slow','advantage','shadowAt'];

function validateGraph(graph, needCount) {
  check(needCount === undefined || (natural(needCount) && needCount > 0), 'needCount');
  check(shape(graph, ['version', 'edges']) && natural(graph.version) && Array.isArray(graph.edges), 'schema');
  const ids = new Set();
  let delivered = 0;
  for (const e of graph.edges) {
    check(shape(e, FIELDS) && name(e.id) && name(e.from) && name(e.to), 'edge schema');
    check(!ids.has(e.id), 'duplicate id');
    ids.add(e.id);
    check(e.need === null || (natural(e.need) && (needCount === undefined || e.need < needCount)), 'need');
    check(natural(e.n) && natural(e.s) && e.s <= e.n && (e.need !== null || !e.n), 'counts');
    check(e.n ? natural(e.last) : e.last === null, 'last');
    check(unit(e.w) && unit(e.eta) && unit(e.fast) && unit(e.slow), 'estimates');
    check(Number.isFinite(e.advantage) && Math.abs(e.advantage) <= 10 + 1e-10, 'advantage');
    check(e.shadowAt === null || (e.n && natural(e.shadowAt) && e.shadowAt <= e.last), 'shadowAt');
    delivered += e.n;
  }
  check(graph.version <= delivered && (graph.version > 0 || !delivered), 'version');
  return true;
}

function createGraph(edges) {
  check(Array.isArray(edges), 'edges');
  // 只引入已知拓扑，环境的开奖参数或评价者信息不能通过对象展开进入图。
  const graph = {version: 0, edges: edges.map(({id, from, to, need}) => ({
    id, from, to, need, n: 0, s: 0, w: 0.5, eta: 0.25, last: null,
    fast: 0.5, slow: 0.5, advantage: 0, shadowAt: null
  }))};
  validateGraph(graph);
  return graph;
}

// 同批到达的结果共享旧参数。计数逐条累计，每条边学习一次批均值。
function learn(edge, batch, t, mode) {
  const {n, s, eligible, hits} = batch;
  const next = {...edge, n: edge.n + n, s: edge.s + s, last: t};
  check(natural(next.n), 'evidence overflow');
  if (mode === 'frozen') return next; // 证据仍记录，仅冻结路径估计与学习机制。
  const delta = s / n - edge.w;
  const gain = mode === 'fixed' ? 0.25 : edge.eta;
  next.w = edge.w + gain * delta;
  if (mode === 'adaptive') {
    const mae = (s * (1 - edge.w) + (n - s) * edge.w) / n;
    next.eta = 0.9 * edge.eta + 0.1 * (0.10 + 0.60 * mae);
  } else if (mode === 'fixed') {
    next.eta = gain;
  } else if (mode === 'meta') {
    // 只用影子生成之后发起的同路径尝试评分。并发在途的旧结果不能评判新规则。
    if (eligible) {
      const y = hits / eligible;
      // 两组平方误差均值作差时，组内方差抵消。
      next.advantage = 0.9 * edge.advantage + (y-edge.slow)**2 - (y-edge.fast)**2;
      next.eta = RATE_SLOW + (RATE_FAST-RATE_SLOW) / (1 + Math.exp(-4 * next.advantage));
    }
    if (edge.shadowAt === null || eligible) {
      next.fast = edge.w + RATE_FAST * delta;
      next.slow = edge.w + RATE_SLOW * delta;
      next.shadowAt = t;
    }
  }
  return next;
}

function updateGraph(graph, feedback, t, {learning = 'adaptive'} = {}) {
  check(natural(t) && Array.isArray(feedback), 'feedback clock');
  check(['adaptive', 'fixed', 'meta', 'frozen'].includes(learning), 'learning');
  const lookup = new Map(graph.edges.map(e => [e.id, e]));
  const batches = new Map();
  for (const row of feedback) {
    check(row && lookup.has(row.id) && (row.y === 0 || row.y === 1) &&
      natural(row.at) && row.at <= t, 'feedback');
    const edge = lookup.get(row.id);
    if (edge.need === null) continue; // 确定性通行不提供补给成败证据。
    check(edge.last === null || edge.last <= t, 'delivery order');
    const b = batches.get(row.id) ?? {n: 0, s: 0, eligible: 0, hits: 0};
    b.n++;
    b.s += row.y;
    if (edge.shadowAt !== null && row.at > edge.shadowAt) {
      b.eligible++;
      b.hits += row.y;
    }
    batches.set(row.id, b);
  }
  const version = graph.version + Number(batches.size > 0);
  check(natural(version), 'version overflow');
  return {version, edges: graph.edges.map(e => batches.has(e.id)
    ? learn(e, batches.get(e.id), t, learning) : {...e})};
}

function evidenceWeight(e, t, retry) {
  if (e.need === null) return 1;
  let extra = 0;
  if (e.n) {
    check(t >= e.last, 'prediction before observation');
    if (retry === 'timed') extra = 0.15 * Math.min(1, (t - e.last) / 12);
    if (retry === 'constant') extra = 0.15;
  }
  return e.w + 0.35 / Math.sqrt(1 + e.n) + extra;
}

const none = () => ({weight: 0, plan: 0, goal: null, steps: null});
function extend(tail) {
  return tail && tail.goal !== null
    ? {weight: DISCOUNT * tail.weight, plan: DISCOUNT * tail.plan, goal: tail.goal, steps: tail.steps + 1}
    : none();
}
function better(a, b) {
  if (a.goal === null) return false;
  if (!b || a.weight !== b.weight) return !b || a.weight > b.weight;
  return a.steps !== b.steps ? a.steps < b.steps : a.goal < b.goal;
}

// 仅给出每个当前动作的方向权重。机会、动力、资源、启动阈值和执行均由核心统一处理。
function advise(graph, {position, t, d, a, options = {}}) {
  const {policy = 'joint', retry = 'none', horizon = 8} = options;
  check(name(position) && natural(t) && natural(horizon) && horizon > 0 && horizon <= 64, 'decision context');
  check(['learn', 'joint', 'plan'].includes(policy), 'policy');
  check(['none', 'timed', 'constant'].includes(retry), 'retry');
  check(Array.isArray(d) && Array.isArray(a) && d.length > 0 && d.length === a.length, 'needs');
  for (let i = 0; i < d.length; i++) check(unit(d[i]) && unit(a[i]), 'need state');
  const here = graph.edges.filter(e => e.from === position)
    .sort((x,y) => x.id < y.id ? -1 : x.id > y.id ? 1 : 0);
  if (policy === 'learn') {
    return here.map(e => ({id: e.id, weight: evidenceWeight(e, t, retry), plan: 0,
      goal: e.need === null ? null : e.id, steps: e.need === null ? null : 1}));
  }

  // 先给所有已知终点估值，再逐层沿通行边反传。当前缺失为零时仍可利用留存动力。
  // 0.25、0.75 与折扣为待检验的工程参数。候选权重不是成功概率。
  const terminal = new Map();
  const transit = [];
  let best = new Map();
  for (const e of graph.edges) {
    if (e.need === null) {
      transit.push(e);
      continue;
    }
    check(e.need < d.length, 'unknown need');
    const plan = 0.25 + 0.75 * d[e.need] * a[e.need];
    const weight = policy === 'joint' ? plan * evidenceWeight(e, t, retry) : plan;
    const path = {weight, plan, goal: e.id, steps: 1};
    terminal.set(e.id, path);
    if (better(path, best.get(e.from))) best.set(e.from, path);
  }
  // 首条边由调用方指定，余下路径至多 horizon - 1 步。正折扣使有环路径无额外优势。
  for (let h = 2; h < horizon && h <= transit.length + 1; h++) {
    const next = new Map(best);
    let changed = false;
    for (const e of transit) {
      const path = extend(best.get(e.to));
      if (better(path, next.get(e.from))) {
        next.set(e.from, path);
        changed = true;
      }
    }
    if (!changed) break;
    best = next;
  }
  return here.map(e => ({id: e.id, ...(terminal.get(e.id) ??
    (horizon > 1 ? extend(best.get(e.to)) : none()))}));
}

module.exports = {createGraph, updateGraph, advise, validateGraph};

},
"src/skills.cjs":function(module,internal,entry){
'use strict';

// §8 与 §12.4。学习器能比较两步组合，执行器只能读取已安装的规则。
// 基础操作都是仿射函数。压缩为 [a,b] 可避免重复调用组合时的指数展开。
const primitive = new Map([['I', [1, 0]], ['A', [1, 1]], ['B', [2, 0]]]);
const integer = Number.isSafeInteger;
const order = (a, b) => a < b ? -1 : a > b ? 1 : 0;
const byName = (a, b) => order(a.skill, b.skill);
const byCase = (a, b) => order(a.x, b.x) || order(a.y, b.y);
const byPair = (a, b) => order(a[0], b[0]) || order(a[1], b[1]);
const isTarget = name => typeof name === 'string' && name.trim() !== '' && !primitive.has(name);
function check(ok, why) { if (!ok) throw new TypeError('skills: ' + why); }
function shape(obj, fields) {
  return obj && typeof obj === 'object' && !Array.isArray(obj)
    && Object.keys(obj).length === fields.length && fields.every(f => Object.hasOwn(obj, f));
}
function sorted(list, compare, valid) {
  check(Array.isArray(list), 'array required');
  for (let i = 0; i < list.length; i++) {
    check(valid(list[i]) && (!i || compare(list[i - 1], list[i]) < 0), 'invalid or unsorted record');
  }
}

function createSkills() { return {version: 0, installed: [], lessons: []}; }

// parts = [first, second]，按从左到右的顺序执行。超出安全整数范围则不可用。
function compose(first, second) {
  if (!first || !second) return null;
  const a = second[0] * first[0], b = second[0] * first[1] + second[1];
  return integer(a) && integer(b) ? [a, b] : null;
}
function evaluate(rule, x) {
  if (!rule) return null;
  const y = rule[0] * x + rule[1];
  return integer(y) ? y : null;
}

// 缺少依赖时保留调用方的结构，恢复依赖后按名称重新解析。
function compile(state) {
  const rules = new Map(state.installed.map(r => [r.skill, r.parts]));
  const ops = new Map(primitive), stack = new Set();
  function resolve(name) {
    if (ops.has(name)) return ops.get(name);
    if (!rules.has(name)) return null;
    check(!stack.has(name), 'cyclic dependency');
    stack.add(name);
    const [one, two] = rules.get(name);
    const rule = compose(resolve(one), resolve(two));
    stack.delete(name);
    ops.set(name, rule);
    return rule;
  }
  for (const key of rules.keys()) resolve(key);
  return ops;
}

function validateSkills(state) {
  check(shape(state, ['version', 'installed', 'lessons']) && integer(state.version)
    && state.version >= 0 && Array.isArray(state.lessons), 'bad state');
  const names = new Set(state.lessons.map(l => l?.skill));
  const part = id => id === 'A' || id === 'B' || names.has(id);
  const pair = (v, target) => Array.isArray(v) && v.length === 2
    && part(v[0]) && part(v[1]) && !v.includes(target);
  sorted(state.lessons, byName, l => {
    if (!shape(l, ['skill', 'cases', 'candidates']) || !isTarget(l.skill)) return false;
    sorted(l.cases, byCase, p => shape(p, ['x', 'y']) && integer(p.x) && integer(p.y));
    sorted(l.candidates, byPair, v => pair(v, l.skill));
    return l.cases.length > 0 && state.version > 0;
  });
  sorted(state.installed, byName, r => shape(r, ['skill', 'parts', 'born'])
    && names.has(r.skill) && pair(r.parts, r.skill) && integer(r.born)
    && r.born > 0 && r.born <= state.version);
  compile(state);
  return true;
}

// 证据按 (skill,x,y) 去重。相同 x 对应矛盾 y 时，确定性模型没有匹配项。
function learnSkills(state, examples, {install = true} = {}) {
  validateSkills(state);
  check(Array.isArray(examples) && typeof install === 'boolean', 'examples or install');
  const groups = new Map();
  for (const row of examples) {
    check(isTarget(row?.skill) && integer(row.x) && integer(row.y), 'bad example');
    if (!groups.has(row.skill)) groups.set(row.skill, []);
    groups.get(row.skill).push({x: row.x || 0, y: row.y || 0});
  }

  // 全批共用旧结构快照。新装配的技能只能从下一批起作为构件。
  const ops = compile(state);
  const basis = [...ops.keys()].filter(id => id !== 'I' && ops.get(id)).sort();
  const next = structuredClone(state);
  const lessons = new Map(next.lessons.map(l => [l.skill, l]));
  const installed = new Set(next.installed.map(r => r.skill));
  let changed = false;
  for (const [skill, rows] of groups) {
    const old = lessons.get(skill);
    const cases = [...(old?.cases ?? []), ...rows].sort(byCase)
      .filter((row, i, all) => !i || byCase(row, all[i - 1]));
    if (old && cases.length === old.cases.length && installed.has(skill)) continue;
    const candidates = [];
    for (const first of basis) for (const second of basis) {
      if (first === skill || second === skill) continue;
      const op = compose(ops.get(first), ops.get(second));
      if (op && cases.every(p => evaluate(op, p.x) === p.y)) candidates.push([first, second]);
    }
    if (!old || cases.length !== old.cases.length ||
        JSON.stringify(old.candidates) !== JSON.stringify(candidates)) {
      lessons.set(skill, {skill, cases, candidates});
      changed = true;
    }
    // 新证据会更新候选。替换已装规则必须显式解除原安装。
    if (install && !installed.has(skill) && candidates.length === 1) {
      next.installed.push({skill, parts: candidates[0].slice(), born: state.version + 1});
      changed = true;
    }
  }
  next.lessons = [...lessons.values()].sort(byName);
  next.installed.sort(byName);
  if (changed) next.version++;
  validateSkills(next);
  return next;
}

function removeSkill(state, skill) {
  validateSkills(state);
  check(isTarget(skill), 'invalid removal');
  const next = structuredClone(state);
  next.installed = next.installed.filter(r => r.skill !== skill);
  if (next.installed.length !== state.installed.length) next.version++;
  validateSkills(next);
  return next;
}

function executeSkill(state, skill, x) {
  validateSkills(state);
  check(integer(x), 'invalid input');
  return evaluate(compile(state).get(skill), x);
}

// 研究者只读测试。每项合同必须由同一条已可执行规则完成。
function assess(state, cases) {
  validateSkills(state);
  check(Array.isArray(cases) && cases.length > 0, 'empty or invalid contract');
  for (const p of cases) check(integer(p?.x) && integer(p.y), 'invalid test case');
  let matched = -1, best = null;
  const ops = compile(state);
  for (const id of [...primitive.keys(), ...state.installed.map(r => r.skill)]) {
    const op = ops.get(id);
    if (!op) continue;
    let count = 0;
    for (const point of cases) count += Number(evaluate(op, point.x) === point.y);
    if (count > matched) { matched = count; best = id; }
  }
  return {capable: matched === cases.length, matched, total: cases.length, best};
}

module.exports = {createSkills, learnSkills, executeSkill, validateSkills, assess, removeSkill};

},
"src/state.cjs":function(module,internal,entry){
'use strict';
const {isDeepStrictEqual:equal}=require('node:util');
const {keys,list,check,unit,nat,period,name,nonnegative,cmp,stimulus,normalize}=internal("src/config.cjs");
const {createMind,validateMind}=internal("src/appraisal.cjs");
const {createGraph,validateGraph}=internal("src/graph.cjs");
const {createSkills,validateSkills}=internal("src/skills.cjs");
const {emptyRelease}=internal("src/balance.cjs");
const D=internal("src/dynamics.cjs");

const FORMAT='iddcd-3.0-alpha.1';
function init(c) {
  const n=c.needs.length, zeros=()=>Array(n).fill(0);
  const pick=k=>c.needs.map(row=>row[k]);
  return {t:-1,position:c.position,clocks:Object.fromEntries(Object.keys(c.clocks).map(k=>[k,0])),
    d:pick('d'),a:pick('a'),l:pick('l'),block:pick('block'),m:0,drive:D.initial(c.drive),
    B:c.body.initial,p:D.neutral(n),relief:zeros(),calming:zeros(),release:emptyRelease(),
    mind:createMind(n),graph:createGraph(c.edges),skills:createSkills(),jobs:[],queue:[],
    pending:null,ids:[],recall:[],finished:[],attempts:0,missing:0};
}
function eventKey(e) {
  switch(e.type) {
    case 'outcome': return 'o:'+e.at;
    case 'signal': return 's:'+e.need+':'+Object.keys(e).sort().join(',');
    case 'lesson': case 'compute': return 'j:'+e.job;
    case 'appraisal': return 'a:'+e.id;
    case 'cancel': return 'c:'+e.job;
    case 'forget': return 'f:'+e.skill;
    case 'release': return 'r:'+JSON.stringify([e.run,e.goal,e.overlap,e.extra]);
  }
  throw new Error('invalid event');
}
const order=(x,y)=>x.due-y.due||cmp(eventKey(x.event),eventKey(y.event));
function conflicts(queue,due,event) {
  if(event.type==='signal') for(const next of queue) {
    const b=next.event;
    if(next.due===due&&b.type==='signal'&&event.need===b.need)
      for(const k of ['a','d','block']) check(!(k in b&&k in event),'conflicting signal');
  }
}
function enqueue(s,due,event) {
  check(nat(due)&&due>s.t,'events must target a future instant');
  conflicts(s.queue,due,event);
  let ids=s.ids;
  if(['appraisal','lesson','compute'].includes(event.type)){
    const id=eventKey(event);
    check(!ids.includes(id),'duplicate event id');
    ids=[...ids,id].sort();
  }
  return {...s,queue:[...s.queue,{due,event}].sort(order),ids};
}
function validateReceipt(v,c,s,extra) {
  keys(v,extra?['type','id','at','token','y','need']:['id','token','at','need'],'receipt',true);
  check(nat(v.at)&&v.at<=s.t&&v.token==='motor-'+v.at&&nat(v.need)&&
    c.edges.some(e=>e.id===v.id&&v.need===e.need&&v.at%e.period===e.phase),'receipt time/edge');
  if(extra) check(v.type==='outcome'&&(v.y===0||v.y===1),'receipt value');
}
function validateSnapshot(input) {
  const copy=structuredClone(input);
  keys(copy,['format','config','state'],'snapshot shape',true);
  check(copy.format===FORMAT,'snapshot version');
  const c=normalize(copy.config),s=copy.state, base=init(c), n=c.needs.length;
  check(equal(c,copy.config),'snapshot config mismatch');
  keys(s,Object.keys(base),'state shape',true);
  check((s.t===-1||nat(s.t))&&unit(s.B)&&
    (s.position===c.position||c.edges.some(e=>e.to===s.position)),'time/body/position');
  keys(s.clocks,Object.keys(c.clocks),'clocks',true);
  for(const [k,step] of Object.entries(c.clocks))
    check(nat(s.clocks[k])&&s.clocks[k]===(Math.floor(s.t/step)+1)*step,'clock '+k);
  function vec(arr,f,n,label) {list(arr,f,label,n);check(arr.length===n,label);}
  for(const k of ['d','a','l']) vec(s[k],unit,n,k);
  for(const k of ['calming','relief']) vec(s[k],nat,n,k);
  vec(s.block,x=>x===null||unit(x),n,'block');
  vec(s.drive,nonnegative,base.drive.length,'drive');
  check(nonnegative(s.m)&&s.m<=c.drive.cap+1e-10&&s.m===s.drive.reduce((a,b)=>a+b,0),'drive total');
  keys(s.p,['age','levels','z'],'pressure shape',true);
  vec(s.p.levels,nonnegative,n,'pressure');
  check(nat(s.p.age)&&nonnegative(s.p.z),'pressure state');
  keys(s.release,Object.keys(base.release),'release shape',true);
  stimulus({type:'release',...s.release},n);
  validateGraph(s.graph,n); validateSkills(s.skills); validateMind(s.mind,n);
  check(s.mind.lastTick===s.t&&s.mind.visible.length<=c.mind.topK,'mind clock/slots');
  check(c.edges.length===s.graph.edges.length,'graph size');
  let received=0;
  s.graph.edges.forEach((edge,i)=>{
    check(['id','from','to','need'].every(k=>edge[k]===c.edges[i][k])&&
      (edge.last===null||edge.last<=s.t),'graph identity');
    received+=edge.n;
  });
  list(s.ids,k=>typeof k==='string'&&/^[ja]:./s.test(k),'ids');
  check(s.ids.every((x,i)=>!i||s.ids[i-1]<x),'id order');
  const used=new Set(), ids=new Set(s.ids);
  function claim(event) {
    const id=eventKey(event);
    check(ids.has(id)&&!used.has(id),'id collision');
    used.add(id);
  }
  list(s.jobs,j=>{
    keys(j,['spec','left','due','input','waits'],'job',true);
    check(['lesson','compute'].includes(j.spec.type)&&equal(j.spec,stimulus(j.spec,n)),'job spec');
    claim(j.spec);
    return nat(j.waits)&&j.waits<128&&period(j.left)&&j.left<=j.spec.steps&&nat(j.due)&&j.due>s.t&&
      j.due<=s.t+j.spec.period&&(j.spec.after?(j.input===null||Number.isSafeInteger(j.input)):j.input===j.spec.x);
  },'jobs');
  const waiting=new Set();
  if(s.pending!==null) {
    validateReceipt(s.pending,c,s,false);
    check(s.pending.at===s.t,'pending time');
    waiting.add(s.pending.token);
  }
  const prior=[];
  list(s.queue,item=>{
    keys(item,['due','event'],'queued event',true);
    const {event:e,due}=item;
    if(e.type==='outcome') {
      validateReceipt(e,c,s,true);
      check(!waiting.has(e.token),'duplicate receipt');
      waiting.add(e.token);
    } else {
      check(equal(e,stimulus(e,n)),'invalid queued event');
      if(['lesson','compute','appraisal'].includes(e.type))claim(e);
      conflicts(prior,due,e);
    }
    prior.push(item);
    return nat(due)&&due>s.t;
  },'queue');
  check(s.queue.every((x,i)=>!i||order(s.queue[i-1],x)<=0),'queue order');
  list(s.finished,name,'finished');
  const finished=new Set(s.finished);
  check(finished.size===s.finished.length&&s.finished.every(id=>ids.has('j:'+id)&&!used.has('j:'+id)),
    'finished job index');
  check(s.ids.every(id=>!id.startsWith('j:')||used.has(id)||finished.has(id.slice(2))),'missing job');
  list(s.recall,e=>{
    keys(e,['type','id','skill','x','y'],'recall shape',true);
    return e.type==='result'&&name(e.id)&&name(e.skill)&&Number.isSafeInteger(e.x)&&Number.isSafeInteger(e.y);
  },'recall');
  check(s.recall.length<=128&&new Set(s.recall.map(v=>v.id)).size===s.recall.length,'recall limit');
  const queuedResults=new Set(s.mind.pending.filter(e=>e.type==='result').map(e=>e.id));
  check(s.recall.every(e=>!queuedResults.has(e.id)),'unread recall');
  for(const e of [...s.recall,...s.mind.visible,...s.mind.pending,...s.mind.births]){
    if(e.type==='result')check(finished.has(e.id),'future or missing result');
    else if(e.type==='appraisal')check(ids.has('a:'+e.id)&&!used.has('a:'+e.id),'future appraisal');
    else {
      const at=Number(e.id.slice(6));
      check(nat(at)&&e.id==='motor-'+at&&at<s.t&&!waiting.has(e.id)&&
        s.graph.edges.some(g=>g.id===e.edge&&g.need===e.need&&g.n>0),'invalid feedback message');
    }
  }
  check(nat(s.missing)&&nat(s.attempts)&&s.attempts<=s.t+1&&
    s.attempts===received+s.missing+waiting.size,'evidence ledger');
  return {c,s};
}
module.exports={FORMAT,init,enqueue,validateSnapshot};

},
"examples/demo.cjs":function(module,internal,entry){
'use strict';
const {Core,assess,sequenceName}=internal("index.cjs");

function session({compose=true,install=true,topK=4}={}) {
  const skill=sequenceName('A','B');
  const c=new Core({needs:[{d:0,l:0,tonic:0,sensitivity:0}],compose,install,
    mind:{topK},edges:[{id:'supply',skill,input:8,threshold:.2}]});
  // Two ordinary activities, with the second reading the first through
  // preconscious compilation. No lesson, target answer or reward is sent.
  for(const [t,x] of [[0,1],[4,3]]) {
    c.schedule(t,{type:'compute',job:'first-'+t,skill:'A',x});
    c.schedule(t,{type:'compute',job:'next-'+t,skill:'B',after:'first-'+t});
  }
  c.schedule(8,{type:'signal',need:0,d:1});
  const heldout=[0,2,4,5].map(x=>({x,y:2*(x+1)}));
  const before=assess(c.inspect().skills,heldout);
  const frames=[];
  for(let i=0;i<12;i++){
    const f=c.step();
    frames.push(f);
    if(f.action?.token)c.feedback(f.action.token,Number(f.action.value===18));
  }
  const after=assess(c.inspect().skills,heldout);
  return {frames,before,after,state:c.inspect()};
}
if(require.main===entry) {
  const main=session();
  console.table(main.frames.map(f=>({
    t:f.t,缺失:f.d[0],动力:f.m,活动:f.completed.join(','),
    读出:f.visible.map(r=>r.id).join(','),组合提案:f.proposals.length,
    结构版本:f.versions.skills,行动输出:f.action?.value??'—',反馈:f.feedback.length,更新后缺失:f.next.d[0]
  })));
  console.log('单次调用测试的最大正确数（共 4 项）');
  console.table({学习前:main.before.matched,开放组合:main.after.matched,
    冻结写入:session({install:false}).after.matched,关闭组合:session({compose:false}).after.matched,
    关闭编译读出:session({topK:0}).after.matched});
}
module.exports={session};

}};
const cache=new Map();
function internal(id){
  if(!cache.has(id)){
    const unit={exports:{}};
    cache.set(id,unit);
    factories[id](unit,internal,module);
  }
  return cache.get(id).exports;
}
module.exports=internal('index.cjs');
if(require.main===module)internal('examples/demo.cjs');
