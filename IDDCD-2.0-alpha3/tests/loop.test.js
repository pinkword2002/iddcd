'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {Loop,World,Individual,Learner,preset,score,compose,predictRule,ruleName,bits,scenarios}=require('../src/loop');
const {natural}=require('../src/experiments');
const participant=(level='integrated')=>new Loop({seed:2333,scenario:'complex',level,options:{trial:level==='integrated'}});
test('need is necessary for voluntary action in this design',()=>{
 const a=new Individual();a.need=0;
 assert.equal(a.probability(),0);assert.equal(a.decide(1,1,0).choice,0);
 a.finish(0,0,{ok:null,amount:0});assert(a.need>0&&a.probability()>0);
});
test('rest is not an observation',()=>{
 const a=new Individual();a.fatigue=.4;
 a.finish(10,0,{ok:null,amount:0});
 assert.equal(a.brain.trials,0);assert.equal(a.brain.episode.length,0);assert(a.fatigue<.4);
});
test('an action changes individual and environment together',()=>{
 const w=new World(),a=new Individual(),s=w.next();
 const r=w.respond(s,s.y);
 assert(r.ok);assert.equal(r.amount,.34);assert(Math.min(...w.water)<1);
 a.finish(s.x,s.y,r);assert(a.need<.62&&a.fatigue>.12);
 const total=w.water[0]+w.water[1];w.respond(w.next(),0);assert(w.water[0]+w.water[1]>total);
});
test('supply cannot go below zero and does not invent water',()=>{
 const w=new World();w.water=[.01,.02];
 assert.equal(w.respond({y:1},1).amount,.01);
 assert(Math.abs(w.water[0]-.085)<1e-8);
});
test('world change invisible until the next outcome',()=>{
 const a=participant().run(52);const b=Loop.resume(a.snapshot());
 b.change('reverse');const l=a.advance(),r=b.advance();
 assert.equal(l.truth,-r.truth);assert.equal(l.p,r.p);assert.equal(l.choice,r.choice);assert.equal(l.x,r.x);
});
test('test set held apart from training',()=>{
 for(let seed=10;seed<30;seed++){
  const w=new World(seed);
  assert.equal(new Set(w.train.concat(w.sealed)).size,256);
  assert.equal(w.train.length,128);
  assert(w.train.some(x=>predictRule(15,x)!==predictRule(240,x)));
  for(let n=0;n<550;n++)assert(!w.sealed.includes(w.next().x));
 }
});
test('the first 32 steps are not an end condition',()=>{
 const a=participant('basic').run(1600);
 assert.equal(a.world.t,1600);assert(a.agent.effort>0&&a.agent.effort<1600);
 assert.equal(a.agent.brain.updates,0);assert.equal(a.agent.brain.episode.length,0);
});
test('identical seeds run identically',()=>{
 const a=participant().run(450),b=participant().run(450);
 assert.deepEqual(a.snapshot(),b.snapshot());
});
test('checkpoint preserves active candidate, memory, future draws and environment',()=>{
 const a=participant().run(160);a.change('restore');const saved=a.snapshot();
 const b=Loop.resume(saved);
 for(let k=0;k<560;k++)assert.deepEqual(a.advance(),b.advance());
 assert.equal(saved.world.t,160);
 assert.deepEqual(a.snapshot(),b.snapshot());
});
test('audit readouts are state independent',()=>{
 const a=participant().run(80);const earlier=a.snapshot();
 for(let i=0;i<80;i++)a.transfer();
 assert.deepEqual(a.snapshot(),earlier);
});
test('memory-only can use an experience but cannot infer a relationship',()=>{
 const m=new Learner(preset('memory'));
 assert.equal(m.predict(0),1);m.update(0,-1,false);
 assert.equal(m.predict(0),-1);assert.equal(m.predict(2),1);assert.equal(m.rule,0);
});
test('turning on new functions never replays unrecorded past events',()=>{
 const a=participant('basic').run(60);const before=a.agent.effort;
 a.set(preset('memory'));assert.equal(a.agent.brain.episode.length,0);a.run(24);
 assert.equal(a.agent.brain.episode.length,a.agent.effort-before);assert.equal(a.world.t,84);
});
test('current skill survives pausing learning',()=>{
 const a=participant().run(70),b=a.agent.brain;
 const r=b.rule;assert(r);a.set({learning:false});a.run(180);assert.equal(b.rule,r);
});
test('automatic search can continue without report or a compiled message',()=>{
 const a=participant(),b=participant();b.set({compile:false,report:false});
 for(let i=0;i<325;i++){
  const x=a.advance(),y=b.advance();
  assert.equal(y.report,null);assert.equal(x.choice,y.choice);assert.equal(x.rule,y.rule);
 }
});
test('emotion and cognitive evidence update on different channels',()=>{
 const m=new Learner({...preset('integrated'),learning:false});
 m.update(0,-1,false);assert(m.affect<0);assert.equal(m.rule,0);
 const old=m.affect;m.set({emotion:false});m.update(0,1,true);assert.equal(old,m.affect);
});
test('a rest step cannot validate a rule or create new observations',()=>{
 const l=participant().run(160),m=l.agent.brain;
 assert(m.ticket);const before=JSON.stringify(m.ticket),t=m.trials;
 for(let j=0;j<20;j++)m.rest();
 assert.equal(before,JSON.stringify(m.ticket));assert.equal(m.trials,t);
});
test('a pending hypothesis needs genuinely new outcomes',()=>{
 const m=new Learner(preset('adaptive'));m.startTrial(3,false);
 for(let j=0;j<6;j++)m.update(j,predictRule(3,j),true);
 assert.equal(m.rule,0);assert.equal(m.ticket.seen,6);
 m.update(6,predictRule(3,6),true);assert.equal(m.rule,3);
});
test('a late candidate can still accumulate enough positive evidence',()=>{
 const m=new Learner(preset('adaptive'));m.serial=10000;m.startTrial(3,false);
 for(let j=0;j<50;j++)m.update(j,predictRule(3,j),true);
 assert.equal(m.rule,3);
});
test('review does not start on a single error',()=>{
 const a=participant().run(50),b=a.agent.brain,r=b.rule;
 while(b.pressure>0)b.update(0,predictRule(r,0),true);
 b.update(0,-predictRule(r,0),false);
 assert.equal(b.mode,'stable');assert.equal(b.rule,r);
});
test('contradictions initiate review even when the clock is not supplied',()=>{
 const b=new Learner(preset('adaptive')),r=3;
 b.startTrial(r,false);
 for(let i=0;i<7;i++)b.update(i,predictRule(r,i),true);
 assert.equal(b.mode,'stable');assert.equal(b.pressure,0);assert.equal(b.streak,0);
 for(let i=0;i<3;i++)b.update(i,-predictRule(r,i),false);
 assert.equal(b.mode,'review');assert.equal(b.rule,r);assert.equal(b.window.length,3);
 b.set({review:false});assert.equal(b.mode,'stable');assert.equal(b.ticket,null);
});
test('fixed version keeps the old rule when the task changes',()=>{
 const s=participant('fixed').run(100),r=s.agent.brain.rule;s.run(160);
 assert.equal(s.agent.brain.rule,r);assert.equal(s.agent.brain.alarms,0);assert(s.transfer()<1);
});
test('new combinations grow in two stages and remain bounded',()=>{
 const s=participant().run(85);const b=s.agent.brain;assert.equal(b.bank.length,36);
 s.run(110);assert.equal(b.bank.length,162);assert.equal(new Set(b.bank).size,162);
 assert.equal(bits(b.rule),4);assert.equal(s.transfer(),1);
});
test('rule polarity does not affect the number of cues',()=>{
 for(let r=1;r<256;r++)assert.equal(bits(-r),bits(r));
});
test('order-four terms can be formed by extending parents',()=>{
 assert.deepEqual(compose([7],4),[15,23,39,71,135]);assert.equal(ruleName(-90),'−X2·X4·X5·X7');
});
test('trial changes action availability before a durable change',()=>{
 const a=participant().run(160),b=a.agent.brain;
 assert.notEqual(b.rule,b.usable());assert.equal(a.transfer(),1);
 const tmp=b.usable();a.set({trial:false});assert(a.transfer()<1);
 a.set({trial:true});a.run(10);assert.equal(b.rule,tmp);assert.equal(b.rule,b.usable());
});
test('an unsuccessful trial can be revoked while keeping the old skill',()=>{
 const a=participant().run(160),b=a.agent.brain,r=b.rule;
 const challenger=b.usable();
 for(let j=0;j<3;j++)b.update(j,-predictRule(challenger,j),false);
 assert.equal(b.rule,r);assert.equal(b.usable(),r);
});
test('a stored structure can be recalled after an intervening one',()=>{
 const a=new Loop({scenario:'return',seed:20001});
 a.run(320);assert(a.agent.brain.recalls>0);assert.equal(a.transfer(),1);
});
test('budget can delay a search without changing the observation count',()=>{
 const m=new Learner(preset('integrated'));
 for(let j=0;j<9;j++)m.update(j,predictRule(5,j),true,1);
 assert.equal(m.tests,0);m.rest();assert.equal(m.tests,1);assert.equal(m.trials,9);
});
test('state capacity and numeric bounds hold across all scenarios',()=>{
 for(const scene of scenarios){
  const sim=new Loop({scenario:scene});
  sim.run(680,e=>{
   const b=sim.agent.brain;
   assert(b.episode.length<=64&&b.window.length<=48&&b.archive.length<=6&&b.bank.length<=162);
   for(const v of [e.need,e.fatigue,e.p,...e.water])assert(v>=0&&v<=1);
  });
 }
});
test('random outcome has no transfer metric in the score table',()=>{
 const r=natural(42,'random','integrated');assert(!('pass64' in r));
 assert.equal(new Loop({scenario:'random'}).run(120).transfer(),null);
});
test('invalid input and invalid controls are rejected',()=>{
 assert.throws(()=>participant().run(-1));assert.throws(()=>new World(8,'?'));
 assert.throws(()=>new World(8,'replace',.8));assert.throws(()=>new Learner().update(500,1,true));
 assert.throws(()=>participant().set({invisible:true}));assert.throws(()=>Loop.resume({}));
});

test('same snapshot can branch with or without rule review',()=>{
 const sim=new Loop({level:'basic',seed:2333,scenario:'manual'}).run(32);
 for(const level of ['sense','memory','fixed']){sim.set(preset(level));sim.run(64);}
 assert.equal(sim.world.t,224);assert.equal(sim.transfer(),1);
 const fork=Loop.resume(sim.snapshot());fork.set(preset('adaptive'));
 for(const path of [sim,fork]){path.change('replace');path.run(65);assert.equal(path.world.t,289);}
 assert.equal(sim.transfer(),57/128);assert.equal(fork.transfer(),1);
 assert.equal(sim.world.key,fork.world.key);assert.notEqual(sim.agent.brain.rule,fork.agent.brain.rule);
});
