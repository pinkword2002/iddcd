/* IDDCD 2.0 alpha 1. This file is shared by the browser and the CLI.
   All input to the learner is explicit. No simulation clock, correct future
   labels, evaluator, change points or external log are passed to Learner. */
(function(host, factory) {
  const api=factory();
  if (typeof module!=='undefined' && module.exports) module.exports=api;
  else host.IDDCD=api;
})(typeof globalThis==='undefined'?this:globalThis,function(){
'use strict';
const clamp=(x,lo=0,hi=1)=>Math.max(lo,Math.min(hi,x));
const bits=x=>{x=Math.abs(x);let k=0;for(;x;x&=x-1)k++;return k;};
const signs=Array.from({length:256},(_,x)=>Int8Array.from({length:256},(_,m)=>bits(x&m)%2?-1:1));
function predictRule(r,x){return signs[x][Math.abs(r)]*(r<0?-1:1);}
function ruleName(r) {
  if(!r)return '尚无';
  const a=[];for(let i=0;i<8;i++)if(Math.abs(r)&(1<<i))a.push('X'+(i+1));
  return (r<0?'−':'')+a.join('·');
}
function compose(pool,degree){
  // Construct children only when triggered. Extend a parent with one unused cue.
  const next=new Set();
  for(const p of pool)if(bits(p)===degree-1)for(let j=0;j<8;j++){
    const bit=1<<j;if(!(p&bit))next.add(p|bit);
  }
  return Array.from(next).sort((a,b)=>a-b);
}
const singles=Array.from({length:8},(_,j)=>1<<j);
const pairs=compose(singles,2);
const full=[...singles,...pairs];
for(let d=3;d<=4;d++)full.push(...compose(full,d));
const quads=full.filter(m=>bits(m)===4);
const common={trial:false,strict:true,perception:false,memory:false,learning:false,review:false,grow:false,
  recall:false,emotion:false,attention:false,compile:false,report:false};
function preset(level='adaptive'){
  const names=['basic','sense','memory','fixed','adaptive','growing','integrated'];
  const i=names.indexOf(level);if(i<0)throw Error('Unknown level '+level);
  return {...common,perception:i>=1,memory:i>=2,learning:i>=3,review:i>=4,
    grow:i>=5,recall:i>=5,emotion:i>=6,attention:i>=6,compile:i>=6,report:i>=6};
}
function options(o={}) {
  for(const k of Object.keys(o))if(!Object.hasOwn(common,k)||typeof o[k]!=='boolean')throw Error('Invalid option '+k);
  return {...common,...o};
}
function clone(a){return JSON.parse(JSON.stringify(a));}
function push(a,v,n){a.push(v);if(a.length>n)a.shift();}
function rank(rows,bank,exclude=0){
  let best=0,a=-1,b=-1;
  for(const mask of bank){
    let s=0;for(const z of rows)s+=signs[z.x][mask]*z.y;
    const r=(s<0?-1:1)*mask;
    if(r===exclude)continue;
    s=Math.abs(s);
    if(s>a){b=a;a=s;best=r;}else if(s>b)b=s;
  }
  return {r:best,errors:(rows.length-a)/2,margin:(a-b)/2};
}
function recentMatch(rows,r){let n=0;for(const z of rows)n+=+(predictRule(r,z.x)===z.y);return n;}
class Learner {
  constructor(opt=preset('integrated')){
    this.opt=options(opt);
    this.rule=0; this.episode=[]; this.window=[]; this.archive=[];
    this.bank=[...singles,...pairs];this.depth=2;
    this.mode='search';this.pressure=0;this.streak=0;this.ticket=null;
    this.affect=0;this.budget=0;this.proposal=0;this.work=0;this.trials=0;
    this.updates=0;this.alarms=0;this.recalls=0;this.additions=0;this.tests=0;
    this.lastPacket=null;this.lastReport=null;this.lastFit=-1;
    this.serial=0;this.recheck=0;
  }
  set(patch){
    const was=this.opt;
    this.opt=options({...was,...patch});
    if(!this.opt.review){
      this.pressure=0;this.streak=0;
      if(this.mode==='review'){
        this.mode='stable';this.window=[];this.ticket=null;this.lastFit=-1;
      }
    }
    if(this.opt.strict!==was.strict||(!this.opt.recall&&this.ticket&&this.ticket.retrieved)){
      this.ticket=null;this.lastFit=-1;
    }
    if(!this.opt.compile)this.lastPacket=null;
    if(!this.opt.compile||!this.opt.report)this.lastReport=null;
  }
  usable(){
    const t=this.ticket;
    if(this.opt.trial&&this.opt.learning&&this.opt.review&&this.rule&&this.mode==='review'&&t&&
       t.r!==this.rule&&t.logEvidence>=Math.log(8))return t.r;
    return this.rule;
  }
  predict(x,coin=1){
    const o=this.opt;
    if(!o.perception)return coin;
    if(this.rule)return predictRule(this.usable(),x);
    if(o.memory)for(let j=this.episode.length-1;j>=0;j--)if(this.episode[j].x===x)return this.episode[j].y;
    return signs[x][1];
  }
  startTrial(r,retrieved){
    // The test starts AFTER proposal. At most .05 of total risk is spent
    // under conditionally fair labels, summing .05 / (j*(j+1)).
    const j=++this.serial;
    this.ticket={r,retrieved,bad:0,seen:0,strict:this.opt.strict,logEvidence:0,
                 threshold:Math.log(20*j*(j+1))};
  }
  note(x,y,correct){
    // Each observed label has unit weight. The episodic store is separate
    // from the bounded working window needed to fit candidates.
    this.trials++;
    const o=this.opt;
    if(o.emotion)this.affect+=.09*((correct?1:-1)-this.affect);
    if(!o.perception)return [];
    const z={x,y};const events=[];
    if(o.memory)push(this.episode,z,64);
    if(!o.learning)return events;
    if(this.mode==='stable'){
      if(!o.review)return events;
      const miss=predictRule(this.rule,x)!==y;
      this.pressure=Math.max(0,this.pressure+(miss?3:-1));
      this.streak=this.pressure>0?this.streak+1:0;
      if(this.pressure<8)return events;
      this.alarms++;events.push('review');this.mode='review';this.recheck=0;
      this.window=o.memory?this.episode.slice(-Math.min(this.streak,12)):[z];
      this.ticket=null;this.pressure=0;this.streak=0;this.lastFit=-1;this.budget=0;
    }else{
      push(this.window,z,48);
      if(this.mode==='review'&&o.strict){
        this.recheck++;
        if(this.recheck===8&&recentMatch(this.window.slice(-8),this.rule)>=7){
          this.accept({r:this.rule},events);return events;
        }
      }
      if(this.ticket){
        const p=this.ticket;
        const hit=predictRule(p.r,x)===y;
        p.seen++;p.bad+=+(!hit);
        p.logEvidence+=Math.log(hit?1.8:.2);
        if(p.strict?p.logEvidence>=p.threshold:(p.seen===4&&p.bad<=(p.retrieved?0:1))){
          this.accept(p,events);return events;
        }
        if(p.strict?(p.logEvidence<=-2.30||p.seen>=Math.max(32,Math.ceil(p.threshold/Math.log(1.8))+8)):p.seen>=4){
          this.ticket=null;events.push('reject');
        }
      }
    }
    return events;
  }
  accept(candidate,events){
    const r=candidate.r,old=this.rule;
    if(r!==old){
      if(old){this.archive=this.archive.filter(m=>m!==old&&m!==r);push(this.archive,old,6);}
      this.rule=r;this.updates++;
      if(candidate.retrieved){events.push('recall');this.recalls++;}
      else events.push(old?'replace':'acquire');
    }else events.push('retain');
    this.ticket=null;this.window=[];this.mode='stable';this.lastFit=-1;
    this.pressure=0;this.streak=0;this.budget=0;
  }
  process(active=true,load=0){
    // Resource allocation can finish a computation on a rest step. No
    // confidence can accrue from counting the same observation again.
    const o=this.opt,events=[];
    this.lastPacket=null;this.lastReport=null;
    if(!o.perception||!o.learning||this.mode==='stable'||this.ticket||this.lastFit===this.trials)return events;
    const w=this.window,n=w.length;
    if(n<5)return events;
    if(o.recall&&this.mode==='review'&&n<=9){
      const retrieved=this.archive.filter(r=>recentMatch(w,r)===n);
      if(retrieved.length===1){
        this.startTrial(retrieved[0],true);
        events.push('retrieve');return events;
      }
    }
    if(n<9)return events;
    // Search in priority order, with a bounded computation budget.
    this.budget=Math.min(500,this.budget+(o.attention?Math.round((active?68:122)*(1-.55*clamp(load))):200));
    if(this.budget<this.bank.length)return events;
    this.lastFit=this.trials;this.budget-=this.bank.length;
    this.work+=this.bank.length*n;this.tests++;
    const q=rank(w,this.bank);
    const enough=q.errors<=Math.floor(n*.16)&&q.margin>=1&&n-3*q.errors>=9;
    if(enough){
      this.proposal=q.r;
      this.startTrial(q.r,false);
      events.push('candidate');
    }else if(o.grow&&this.depth<4&&n>=10+3*(this.depth-2)){
      const extension=compose(this.bank,this.depth+1);
      this.depth++;this.bank.push(...extension);this.additions+=extension.length;
      events.push('grow');this.lastFit=-1;
    }
    return events;
  }
  packet(events,need,observed){
    // P filters a limited set of messages. Reporting is an independent
    // output channel. It has no write access to structural selection.
    this.lastPacket=null;this.lastReport=null;
    if(!this.opt.compile)return;
    const items=[['need',need,.2+need]];
    if(this.opt.emotion)items.push(['affect',this.affect,.3+Math.abs(this.affect)]);
    if(this.pressure>0)items.push(['conflict',this.pressure,.4+this.pressure/8]);
    if(this.ticket)items.push(['candidate',this.ticket.r,1.3]);
    if(events.some(k=>['acquire','replace','recall'].includes(k)))items.push(['rule',this.rule,1.6]);
    if(observed!==null)items.push(['outcome',Number(observed),.6]);
    const v=items.sort((a,b)=>b[2]-a[2]).slice(0,this.opt.attention?2:items.length);
    this.lastPacket=Object.fromEntries(v.map(([key,val])=>[key,['rule','candidate'].includes(key)?ruleName(val):Math.round(val*100)/100]));
    if(this.opt.report)this.lastReport=clone(this.lastPacket);
  }
  update(x,y,correct,load=0,need=0){
    if(!Number.isInteger(x)||x<0||x>255||Math.abs(y)!==1)throw Error('observation');
    const events=this.note(x,y,correct);
    events.push(...this.process(true,load));
    this.packet(events,need,correct);
    return events;
  }
  rest(load=0,need=0){
    const events=this.process(false,load);this.packet(events,need,null);return events;
  }
}
class Random {
  constructor(seed){this.state=seed>>>0;for(let i=0;i<8;i++)this.draw();}
  draw(){this.state=(Math.imul(this.state,1664525)+1013904223)>>>0;return this.state/4294967296;}
  int(n){return Math.floor(this.draw()*n);}
  shuffle(xs){for(let i=xs.length-1;i>0;i--){const j=this.int(i+1);[xs[i],xs[j]]=[xs[j],xs[i]];}return xs;}
}
const scenarios=['stable','reverse','replace','complex','return','random','noisy','burst','manual'];
class World {
  constructor(seed=20001,scenario='complex',noise=.05){
    if(!scenarios.includes(scenario)||!Number.isInteger(seed)||!Number.isFinite(noise)||noise<0||noise>.5)throw Error('world');
    const init=new Random(seed);
    this.seed=seed;this.scenario=scenario;this.noise=noise;
    const patterns=init.shuffle(Array.from({length:256},(_,i)=>i));
    this.train=patterns.slice(0,128);this.sealed=patterns.slice(128);
    const signed=ms=>ms[init.int(ms.length)]*(init.draw()<.5?-1:1);
    this.first=signed(pairs);
    this.other=signed(pairs.filter(m=>m!==Math.abs(this.first)));
    this.quad=signed(quads);
    this.key=this.first;this.turn=105+init.int(41);this.back=this.turn+104;
    this.t=0;this.water=[1,1];
    this.random=new Random(seed+986053);
    this.order=new Random(seed+588903);this.schedule=[];
    this.manual=null;
  }
  change(what){
    if(!['reverse','replace','complex','restore'].includes(what))throw Error('change');
    this.manual=what;
  }
  next(){
    const t=++this.t;
    let change=this.manual;this.manual=null;
    if(!change&&t===this.turn){
      if(this.scenario==='return')change='replace';
      else if(['reverse','replace','complex'].includes(this.scenario))change=this.scenario;
    }
    if(!change&&this.scenario==='return'&&t===this.back)change='restore';
    const old=this.key;
    if(change==='reverse')this.key=-old;
    if(change==='replace')this.key=Math.abs(old)===Math.abs(this.other)?this.first:this.other;
    if(change==='complex')this.key=Math.abs(old)===Math.abs(this.quad)?-this.quad:this.quad;
    if(change==='restore')this.key=this.first;
    if(!this.schedule.length)this.schedule=this.order.shuffle(this.train.slice());
    const x=this.schedule.pop();
    const noise=this.scenario==='random' ? .5 : this.scenario==='noisy' ? .15 : this.noise;
    const glitch=this.scenario==='burst'&&t>=this.turn&&t<this.turn+6;
    const y=predictRule(this.key,x)*(this.random.draw()<noise?-1:1)*(glitch?-1:1);
    return {x,y,coin:this.random.draw()<.5?-1:1,draw:this.random.draw(),changed:old!==this.key};
  }
  respond(s,choice){
    const ok=choice===0?null:s.y===choice;
    const index=choice===1?0:1;
    const amount=ok?Math.min(.34,this.water[index]):0;
    this.water[index]-=amount;
    for(let i=0;i<2;i++)this.water[i]=clamp(this.water[i]+.085);
    return {ok,amount};
  }
}
class Individual {
  constructor(opt=preset('integrated')){
    this.brain=new Learner(opt);this.need=.62;this.fatigue=.12;
    this.effort=0;this.drunk=0;
  }
  probability(){
    const emotion=this.brain.opt.emotion?this.brain.affect:0;
    const drive=this.need*(1+.18*emotion);
    return drive/(drive+.13+.48*this.fatigue);
  }
  decide(x,coin,draw){
    const p=this.probability();
    return {p,choice:draw<p?this.brain.predict(x,coin):0};
  }
  finish(x,choice,result){
    let events;
    if(choice){
      this.effort++;this.drunk+=result.amount;
      const seenLabel=result.ok?choice:-choice;
      events=this.brain.update(x,seenLabel,result.ok,this.fatigue,this.need);
    }else events=this.brain.rest(this.fatigue,this.need);
    this.fatigue=clamp(this.fatigue+(choice ? .085 : -.16));
    this.need=clamp(this.need+.115-result.amount);
    return events;
  }
}
function score(model,test,truth){
  // Read only. No target bit is shown to the model. Expected chance
  // accuracy for an individual with no sensory pathway is exactly 1/2.
  if(model.opt&&!model.opt.perception)return .5;
  let right=0;
  for(const x of test)right+=+(model.predict(x)===predictRule(truth,x));
  return right/test.length;
}
class Loop {
  constructor({seed=20001,scenario='complex',noise=.05,level='integrated',options:opt={}}={}){
    this.world=new World(seed,scenario,noise);
    this.agent=new Individual({...preset(level),...opt});
  }
  set(patch){this.agent.brain.set(patch);}
  change(action){this.world.change(action);}
  advance(){
    const w=this.world,a=this.agent,b=a.brain;
    const s=w.next(),need=a.need,used=b.usable();
    const {p,choice}=a.decide(s.x,s.coin,s.draw);
    const feedback=w.respond(s,choice);
    const events=a.finish(s.x,choice,feedback);
    // Audit only, never provided to the next decision.
    return {t:w.t,x:s.x,choice,p,used,usable:b.usable(),needBefore:need,need:a.need,fatigue:a.fatigue,
      amount:feedback.amount,ok:feedback.ok,water:w.water.slice(),steps:a.effort,
      mode:b.mode,pressure:b.pressure,events,rule:b.rule,depth:b.depth,
      alternatives:b.bank.length,ticket:b.ticket?b.ticket.r:0,affect:b.affect,
      report:b.lastReport,changed:s.changed,truth:w.key};
  }
  transfer(){return this.world.scenario==='random'?null:score(this.agent.brain,this.world.sealed,this.world.key);}
  run(n,watch){
    if(!Number.isSafeInteger(n)||n<0)throw Error('nonnegative step count');
    for(let i=0;i<n;i++){const e=this.advance();if(watch)watch(e);}
    return this;
  }
  snapshot(){return clone({format:'IDDCD-loop-alpha1',world:this.world,agent:this.agent});}
  static resume(data){
    const d=clone(data);
    if(!d||d.format!=='IDDCD-loop-alpha1')throw Error('unsupported checkpoint');
    const e=new Loop({seed:d.world.seed,scenario:d.world.scenario,noise:d.world.noise});
    e.world=Object.assign(e.world,d.world);
    for(const k of ['random','order'])e.world[k]=Object.assign(new Random(1),d.world[k]);
    e.agent=Object.assign(e.agent,d.agent);
    e.agent.brain=Object.assign(new Learner(options(d.agent.brain.opt)),d.agent.brain);
    return e;
  }
}
// A simple competing strategy. Every 1 or 8 observations, fit the whole
// predefined family on a short recent window, without detecting a change.
class Rolling {
  constructor(period=1){this.period=period;this.window=[];this.rule=0;this.work=0;this.trials=0;}
  predict(x){return this.rule?predictRule(this.rule,x):signs[x][1];}
  update(x,y){
    push(this.window,{x,y},24);this.trials++;
    if(this.trials%this.period===0){this.rule=rank(this.window,full).r;this.work+=this.window.length*full.length;}
  }
}
return {Learner,World,Loop,Individual,Rolling,preset,scenarios,score,predictRule,compose,ruleName,bits};
});
