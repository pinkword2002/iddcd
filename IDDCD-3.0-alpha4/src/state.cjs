'use strict';
const {isDeepStrictEqual:equal}=require('node:util');
const {keys,list,check,unit,nat,period,name,nonnegative,cmp,stimulus,normalize}=require('./config.cjs');
const {createMind,validateMind}=require('./appraisal.cjs');
const {createGraph,validateGraph}=require('./graph.cjs');
const {createSkills,validateSkills}=require('./skills.cjs');
const {emptyRelease}=require('./balance.cjs');
const D=require('./dynamics.cjs');
const {validateRecords,validateTrial}=require('./discovery.cjs');

const org=require('./organization.cjs');
const FORMAT='iddcd-3.0-alpha.4';
function init(c) {
  const n=c.needs.length, zeros=()=>Array(n).fill(0);
  const pick=k=>c.needs.map(row=>row[k]);
  return {t:-1,position:c.position,clocks:Object.fromEntries(Object.keys(c.clocks).map(k=>[k,0])),
    d:pick('d'),a:pick('a'),l:pick('l'),block:pick('block'),m:0,drive:D.initial(c.drive),
    B:c.body.initial,p:D.neutral(n),relief:zeros(),calming:zeros(),release:emptyRelease(),
    mind:createMind(n),graph:createGraph(c.edges),skills:createSkills(),paidCues:0,accounts:[],discovery:[],organization:c.needs.map(org.initial),jobs:[],queue:[],
    pending:null,ids:[],recall:[],finished:[],attempts:0,missing:0};
}
function eventKey(e) {
  switch(e.type) {
    case 'cue': return 'u:'+e.edge;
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
  if(event.type==='cue')check(!queue.some(i=>i.due===due&&i.event.type==='cue'&&i.event.edge===event.edge),'duplicate cue');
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
  const fields=extra?['type','id','at','token','y','need']:['id','token','at','need'];
  if(c.edges.some(e=>e.id===v.id&&e.discover)){
    fields.push('trial');
    validateTrial(v.trial,s.skills,c.discovery,s.organization[v.need]?.evidence);
  }
  keys(v,fields,'receipt',true);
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
  validateRecords(s,c);
  require('./budget.cjs').validate(s,c);
  vec(s.organization,row=>{org.validate(row);return true;},n,'organization');
  for(const [i,row] of s.organization.entries()){
    const credits=s.discovery.filter(r=>c.edges.some(e=>e.id===r.edge&&e.need===i))
       .reduce((sum,r)=>sum+r.credits,0);
    check(credits===row.evidence,'organization ledger');
  }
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
      if(e.type==='cue')check(c.edges.some(x=>x.id===e.edge&&x.discover),'unknown cue edge');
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
