'use strict';
const {checkAppraisal} = require('./appraisal.cjs');
const D = require('./dynamics.cjs');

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
  clocks:{},body:{},pressure:{},mind:{},install:true,compose:false,discovery:{}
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
  c.discovery=fields(c.discovery,{depth:2,reuse:true,window:'adaptive',catalogue:'tail',span:24,
      slots:4,timingWeight:null,timing:'fixed',budget:null,switchCost:2,failureGain:0,needGain:1,affectGain:1,seed:1,strategy:'eliminate',stepCost:.02},
    {depth:k=>period(k)&&k<=4,reuse:bool,window:oneOf('recent','first','rotate','reverse','slow','conditional','adaptive'),catalogue:oneOf('tail','linked','uniform'),span:period,seed:v=>nat(v)&&v<2**32,
      slots:k=>nat(k)&&k>=2&&k<=6,timingWeight:nullable(unit),
      timing:oneOf('fixed','exhaust','budget'),budget:nullable(period),
      switchCost:k=>nat(k)&&k<Number.MAX_SAFE_INTEGER,
      strategy:oneOf('eliminate','resample')},'discovery');
  const d=c.discovery;
  if(d.timing!=='fixed')check(d.budget!==null&&d.strategy==='eliminate'&&d.reuse
    &&!['first','recent'].includes(d.window),'dynamic timing requires budget, elimination and two windows');
  check(d.timingWeight===null||(d.timing==='budget'&&!d.failureGain),'timingWeight requires budget timing without failure gain');
  check(!d.failureGain||d.timing==='budget','failureGain requires budget timing');
  const ids=new Set();
  list(c.edges,isObject,'edges');
  c.edges=c.edges.map(e=>{
    const o=fields(e,{id:'',from:'home',to:'home',need:0,period:1,phase:0,
      threshold:.2,auto:0,skill:null,input:0,discover:false},{
        id:name,from:name,to:name,need:nullable(i=>nat(i)&&i<c.needs.length),
        period,phase:nat,auto:nonnegative,skill:nullable(name),input:numeric,discover:bool},'edge');
    check(!ids.has(o.id)&&o.phase<o.period,'edge id/phase');
    check(!o.discover||(o.need!==null&&o.skill===null&&o.input===0),'discovery edge');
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
    case 'cue':
      keys(e,['type','edge','context','x'],'cue fields',true);
      check(name(e.edge)&&name(e.context)&&numeric(e.x),'cue');
      return e;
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
      check(name(e[k])&&(e.type!=='forget'||(!['I','A','B'].includes(e[k])&&!e[k].startsWith('@auto/'))),e.type);
      return e;
    }
    case 'lesson':
    case 'compute': {
      const types={type:name,job:name,skill:name,period,steps:period,auto:nonnegative,
        weight:nonnegative,threshold:unit,x:numeric};
      const def={type:e.type,job:'',skill:'',period:1,steps:1,auto:.6,weight:0,threshold:.5};
      if(e.type==='lesson') {
        check(name(e.skill)&&!e.skill.startsWith('@auto/')&&!['A','B','I'].includes(e.skill),'primitive name');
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
