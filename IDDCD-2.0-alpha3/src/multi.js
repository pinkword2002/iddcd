/* IDDCD 2.0 alpha 2. A public observation never includes tomorrow's closure,
   the scenario name, the schedule, the correct side or an evaluation result. */
(function(host,init){
  if(typeof module!=='undefined'&&module.exports)module.exports=init(require('./loop'));
  else host.IDDCD2=init(host.IDDCD);
})(globalThis,function(I){
'use strict';
const needs=['water','food','rest'];
const policies=['largest','learned','literal','cumulative','cycle'];
const scenes=['steady','timed','swap','unrelated','shortage','route','light'];
const base={rates:[.134,.099],cost:[.100,.125],dose:[.380,.335],regen:[.095,.084],
            recover:.27,span:5,boost:1.75,decay:.84,noise:.05};
const clip=x=>Math.max(0,Math.min(1,x));
const copy=x=>JSON.parse(JSON.stringify(x));
function checkOK(t,msg){if(!t)throw new Error(msg);}
const bounded=(x,min=0,max=1)=>Number.isFinite(x)&&x>=min&&x<=max;
function checkNeed(v){checkOK(Array.isArray(v)&&v.length===3&&v.every(x=>bounded(x)),'three deficits in [0,1]');}
function config(input){
  const c=copy(base);
  for(const [k,v] of Object.entries(input)){
    checkOK(Object.hasOwn(base,k),'unknown parameter '+k);
    if(Array.isArray(base[k])){
      checkOK(Array.isArray(v)&&v.length===2&&v.every(x=>bounded(x)),k);
      c[k]=v.slice();
    }else{
      checkOK(k==='span'?Number.isInteger(v)&&v>=1&&v<=8:bounded(v,0,k==='boost'?5:k==='noise' ? .5 : 1),k);
      c[k]=v;
    }
  }
  return c;
}
// A separate reproducible random stream for the opportunity schedule.
// Both direction worlds advance once per tick, including on rest steps.
function uniform(env){
  let x=env.rs=(env.rs+0x6D2B79F5)>>>0;
  x=Math.imul(x^(x>>>15),x|1);
  x^=x+Math.imul(x^(x>>>7),x|61);
  return ((x^(x>>>14))>>>0)/4294967296;
}
class Environment {
  constructor(seed,scene,c){
    this.seed=seed;this.scene=scene;this.rs=(seed^0x7dba5119)>>>0;
    this.t=0;this.nextMark=6+Math.floor(uniform(this)*6);
    this.due=-1;this.remaining=0;this.block=-1;
    this.source=[new I.World(seed,'manual',c.noise),new I.World((seed^0x9E3779B9)>>>0,'manual',c.noise)];
    this.stock=[[1,1],[1,1]];
    this.extra=[0,0];this.invert=false;
  }
  next(c){
    const t=++this.t;
    if(this.due!==-1){this.block=this.due;this.due=-1;this.remaining=c.span;}
    let cue=-1;
    if(t===this.nextMark&&this.scene!=='steady'){
      const chosen=uniform(this)<.5?0:1, redrawn=uniform(this)<.5?0:1;
      const flip=Number((this.scene==='swap'&&t>=241)!==this.invert);
      cue=this.scene==='unrelated'?redrawn:chosen^flip;
      this.due=chosen;this.nextMark=t+10+Math.floor(uniform(this)*5);
    }
    const closed=this.remaining>0?this.block:-1;
    if(this.remaining>0)this.remaining--;
    if(this.scene==='route'&&t===241)this.source[1].change('reverse');
    const pairs=this.source.map(w=>w.next());
    const open=[0,1].map(i=>i!==closed&&this.extra[i]===0);
    for(let i=0;i<2;i++)this.extra[i]=Math.max(0,this.extra[i]-1);
    const order=Math.floor(uniform(this)*3);
    return {visible:{cue,open,order,x:pairs.map(p=>p.x)},hidden:pairs};
  }
  finish(obs,act,side,c){
    const collect=act===0||act===1;
    const ok=collect?obs.hidden[act].y===side:null;
    const j=side===1?0:1;
    const amount=ok?Math.min(c.dose[act],this.stock[act][j]):0;
    if(ok)this.stock[act][j]-=amount;
    for(let i=0;i<2;i++)for(let k=0;k<2;k++)this.stock[i][k]=clip(this.stock[i][k]+c.regen[i]);
    return {ok,amount};
  }
}
// Each row stores evidence that a specific mark preceded a water/food closure.
// When both or neither close, the observation is uninformative.
class Prediction{
  constructor(){this.recent=[[0,0],[0,0]];this.all=[[0,0],[0,0]];this.pending=-1;}
  see(visible,decay){
    const {open,cue}=visible,j=this.pending;
    if(j>=0&&open[0]!==open[1]){
      const target=open[0]?1:0;
      for(let k=0;k<2;k++)this.recent[j][k]*=decay;
      this.recent[j][target]++;this.all[j][target]++;
    }
    this.pending=cue;
  }
  p(cue,strategy='learned'){
    if(cue<0||strategy==='largest'||strategy==='cycle')return [.5,.5];
    if(strategy==='literal')return cue===0?[1,0]:[0,1];
    const a=(strategy==='cumulative'?this.all:this.recent)[cue];
    return [(1+a[0])/(2+a[0]+a[1]),(1+a[1])/(2+a[0]+a[1])];
  }
}
// Scores depend only on current deficits and learned beliefs. Activation,
// eligibility and executed action remain different observables.
function choose(d,visible,belief,strategy,c,next=0){
  checkOK(policies.includes(strategy),'strategy');
  const p=belief.p(visible.cue,strategy);
  const a=[d[0]*(1+c.boost*Math.max(0,2*p[0]-1)),
           d[1]*(1+c.boost*Math.max(0,2*p[1]-1)),d[2]];
  const feasible=[visible.open[0]&&d[0]>0,visible.open[1]&&d[1]>0,d[2]>0];
  let act=-1;
  for(let j=0;j<3;j++){
    const i=((strategy==='cycle'?next:visible.order)+j)%3;
    if(feasible[i]&&(act===-1||a[i]>a[act]))act=i;
    if(strategy==='cycle'&&act!==-1)break;
  }
  return {act,a,p,feasible};
}
function transition(d,act,amount,c) {
  return [clip(d[0]+c.rates[0]-(act===0?amount:0)),clip(d[1]+c.rates[1]-(act===1?amount:0)),
    clip(d[2]+(act===2?-c.recover:act===-1?0:c.cost[act]))];
}
function routeForecast(m){
  return [m.rule,m.usable(),m.updates,m.alarms];
}
class MultiLoop{
  constructor({seed=2333,scene='timed',policy='learned',deficits=[.62,.48,.12],params={},trial=true}={}){
    checkOK(Number.isInteger(seed)&&bounded(seed,0,4294967295),'seed');
    checkOK(scenes.includes(scene),'scene');checkOK(policies.includes(policy),'policy');
    checkOK(typeof trial==='boolean','trial');checkNeed(deficits);
    const custom=scene==='shortage'?[.162,.125]:scene==='light'?[.083,.061]:base.rates;
    this.cfg=config({rates:custom,...params});
    this.env=new Environment(seed,scene,this.cfg);this.policy=policy;this.d=deficits.slice();
    this.brains=[0,1].map(()=>new I.Learner({...I.preset('integrated'),trial}));
    this.belief=new Prediction();this.next=0;this.wait=[0,0,0];
    this.attempts=[0,0,0];this.succeeded=[0,0];this.sums=[0,0];this.pauses=0;
    this.exposed=[0,0,0];this.conflicts=0;this.overrides=0;this.critical=0;
  }
  setPolicy(k){checkOK(policies.includes(k),'policy');this.policy=k;return this;}
  setDeficits(d){checkNeed(d);this.d=d.slice();return this;}
  intervene(what,duration=5){
    checkOK(Number.isInteger(duration)&&duration>=1&&duration<=200,'duration');
    if(what==='flip')this.env.invert=!this.env.invert;
    else if(what==='foodRoute')this.env.source[1].change('reverse');
    else if(what==='waterOff'||what==='foodOff')this.env.extra[what==='waterOff'?0:1]=duration;
    else if(what==='clear')this.env.extra=[0,0];
    else throw new Error('intervention');
    return this;
  }
  // Alpha 3 injection point. Preview is pure, so a cue reversal cannot commit twice.
  decide(d,v){return choose(d,v,this.belief,this.policy,this.cfg,this.next);}
  tick(){
    const w=this.env,c=this.cfg,d=this.d,obs=w.next(c),v=obs.visible;
    this.belief.see(v,c.decay);
    const sel=this.decide(d,v),act=sel.act;
    let greedy=act;
    if(sel.plan||this.policy==='cycle'||v.cue>=0)greedy=choose(d,v,this.belief,'largest',c).act;
    const opposite=v.cue>=0?this.decide(d,{...v,cue:1-v.cue}).act:act;
    const gather=act===0||act===1;
    const side=gather?this.brains[act].predict(v.x[act]):0;
    const {ok,amount}=w.finish(obs,act,side,c);
    let events=[];
    if(gather){
      const b=this.brains[act];
      events=b.update(v.x[act],ok?side:-side,ok,d[2],d[act]);
      this.succeeded[act]+=Number(ok);this.sums[act]+=amount;
    }
    if(act>=0){this.attempts[act]++;this.next=(act+1)%3;}
    else this.pauses++;
    const reasons=[];
    for(let i=0;i<3;i++){
      const tag=d[i]===0&&act!==i?'inactive':!sel.feasible[i]?'blocked':act!==i?'deferred':
        i===2?'recovered':!ok?'failed':amount>0?'obtained':'empty';
      reasons.push(tag);
      this.wait[i]=(tag==='inactive'||tag==='recovered'||tag==='obtained')?0:this.wait[i]+1;
    }
    const conflict=sel.feasible.filter((f,i)=>f&&d[i]>=.40).length>=2;
    this.conflicts+=+conflict;this.overrides+=+(act!==greedy);
    this.d=transition(d,act,amount,c);
    for(let i=0;i<3;i++)if(this.d[i]>=.70)this.exposed[i]++;
    const high=Math.max(...this.d)>=.70;this.critical+=+high;
    return {t:w.t,before:d.slice(),after:this.d.slice(),open:v.open,cue:v.cue,order:v.order,x:v.x,act,side,ok,amount,
       score:sel.a,p:sel.p,feasible:sel.feasible,greedy,opposite,reasons,wait:this.wait.slice(),conflict,high,events,
       changed:obs.hidden.map(z=>z.changed),policy:this.policy,...(sel.plan?{plan:sel.plan}:{})};
  }
  run(n,watch){
    checkOK(Number.isSafeInteger(n)&&n>=0,'steps');
    for(let i=0;i<n;i++){const e=this.tick();if(watch)watch(e,this);}
    return this;
  }
  audit(){
    return this.brains.map((m,i)=>{
      const w=this.env.source[i];
      return {counts:routeForecast(m),transfer:I.score(m,w.sealed,w.key),trials:m.trials};
    });
  }
  snapshot(){return copy({format:'IDDCD-multi-a2',state:this});}
  static resume(raw){
    checkOK(raw&&raw.format==='IDDCD-multi-a2'&&raw.state,'snapshot');
    const d=copy(raw.state),w=d.env;
    const sim=new MultiLoop({seed:w.seed,scene:w.scene,deficits:d.d,policy:d.policy,params:d.cfg});
    const env=sim.env,brains=sim.brains,oldSources=env.source;
    const sources=w.source.map((s,i)=>{
      const p=oldSources[i];
      const random=Object.assign(p.random,s.random),order=Object.assign(p.order,s.order);
      return Object.assign(p,s,{random,order});
    });
    const belief=Object.assign(sim.belief,d.belief);
    const loaded=d.brains.map((b,i)=>Object.assign(brains[i],b));
    Object.assign(sim,d,{env:Object.assign(env,w,{source:sources}),brains:loaded,belief});
    return sim;
  }
}
return {MultiLoop,needs,scenes,policies,base,choose,Prediction,transition,config};
});
