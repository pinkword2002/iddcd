'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path');
const {MultiLoop,policies,scenes,choose,Prediction,config,transition}=require('../src/multi');
const {example,pair,simulate}=require('../src/compare');
const {runBranch}=require('../src/branch');
const {sample}=require('../src/study');
const plain={cue:-1,open:[true,true],order:0};
const eq=(a,b)=>assert(Math.abs(a-b)<1e-10,a+' != '+b);
const read=f=>JSON.parse(fs.readFileSync(path.join(__dirname,'..','results',f+'.json')));
test('zero deficits preclude directed action even under strong cues',()=>{
 for(const policy of policies){
  const sim=new MultiLoop({policy,deficits:[0,0,0]});
  const e=sim.tick();assert.equal(e.act,-1);assert.equal(e.ok,null);assert.equal(e.after[2],0);
  assert(e.after[0]>0);assert(e.after[1]>0);
  const c=choose([0,.01,0],{...plain,cue:0},sim.belief,policy,config({boost:5}));
  assert.equal(c.act,1);assert.equal(c.a[0],0);
 }
});
test('need is not the same as an opportunity to act',()=>{
 const m=new MultiLoop({deficits:[1,.5,.3]});
 m.intervene('waterOff');
 const e=m.tick();assert.equal(e.act,1);assert.equal(e.reasons[0],'blocked');
 assert.equal(e.reasons[2],'deferred');assert.equal(e.after[0],1);assert(e.score[0]>e.score[1]);
});
test('fatigue by itself can motivate recovery and resists new evidence',()=>{
 const m=new MultiLoop({deficits:[0,0,.8]});
 const e=m.tick();assert.equal(e.act,2);eq(e.after[2],.53);assert.equal(e.ok,null);
 assert.deepEqual(m.brains.map(a=>a.trials),[0,0]);
});
test('all blocked causes one quiet step when there is no fatigue',()=>{
 const m=new MultiLoop({deficits:[.9,.8,0]});
 const e=m.intervene('waterOff').intervene('foodOff').tick();
 assert.equal(e.act,-1);assert.deepEqual(e.reasons,['blocked','blocked','inactive']);
 assert.deepEqual(m.wait,[1,1,0]);
});
test('resource shutdown lasts exactly the requested number of steps',()=>{
 const m=new MultiLoop({scene:'steady'});m.intervene('foodOff',5);
 for(let i=0;i<5;i++)assert.equal(m.tick().open[1],false);
 assert.equal(m.tick().open[1],true);
});
test('joint transition charges one action and maintains other deficits',()=>{
 const x=[.52,.35,.2],v=transition(x,0,.38,config({}));
 eq(v[0],.274);eq(v[1],.449);eq(v[2],.3);assert.deepEqual(x,[.52,.35,.2]);
});
test('the chosen learner alone receives actual direction feedback',()=>{
 const m=new MultiLoop({seed:5302});
 let n=[0,0];
 m.run(800,e=>{
   if([0,1].includes(e.act))n[e.act]++;
   assert.deepEqual(m.brains.map(b=>b.trials),n);
   if(e.ok===false)assert.equal(e.reasons[e.act],'failed');
   assert.equal(e.feasible[e.act]||false,e.act!==-1);
 });
 assert(n.every(x=>x>50));assert(m.succeeded.every((v,i)=>v<n[i]));
});
test('correct side with empty inventory is different from direction failure',()=>{
 let seen=false;
 for(let seed=0;seed<20;seed++){
  const m=new MultiLoop({seed});m.env.stock[0]=[0,0];const e=m.tick();
  if(e.ok){seen=true;assert.equal(e.amount,0);assert.equal(e.reasons[0],'empty');}
 }
 assert(seen);
});
test('belief updates only on the next observed closure',()=>{
 const q=new Prediction();
 q.see({...plain,cue:0},.84);assert.deepEqual(q.p(0),[.5,.5]);
 q.see({...plain,open:[false,true]},.84);eq(q.p(0)[0],2/3);
 q.see({...plain,cue:1},.84);q.see({...plain,open:[false,false]},.84);
 assert.deepEqual(q.p(1),[.5,.5]);
});
test('recent evidence can outweigh an earlier mapping',()=>{
 const q=new Prediction();
 for(let i=0;i<31;i++){
   q.see({...plain,cue:0},.84);
   q.see({...plain,open:i<21?[false,true]:[true,false]},.84);
 }
 assert(q.p(0)[0]<.5);assert(q.p(0,'cumulative')[0]>.5);
});
test('no alert and no learned difference are both neutral',()=>{
 const q=new Prediction(),cfg=config({});
 for(const cue of [-1,0,1])assert.equal(choose([.6,.59,.19],{...plain,cue},q,'learned',cfg).act,0);
});
test('one marked state can select three different actions',()=>{
 const q=new Prediction();q.recent=[[20,0],[0,20]];
 const d=[.38,.35,.55];
 assert.deepEqual([-1,0,1].map(cue=>choose(d,{...plain,cue},q,'learned',config({})).act),[2,0,1]);
 assert.deepEqual(d,[.38,.35,.55]);
});
test('true opportunity and error outcomes are invisible to the first decision',()=>{
 const fixed=new MultiLoop({seed:2333}).run(125),changed=MultiLoop.resume(fixed.snapshot());
 changed.intervene('foodRoute');
 const a=fixed.tick(),b=changed.tick();
 assert.deepEqual(a.p,b.p);assert.equal(a.act,1);assert.equal(b.act,a.act);
 assert.equal(a.side,b.side);assert.notEqual(a.ok,b.ok);
});
test('the same random seed pairs offers and side labels despite different actions',()=>{
 const a=new MultiLoop({seed:777}),b=new MultiLoop({seed:777,policy:'cycle'});let diff=0;
 for(let i=0;i<500;i++){
  const e=a.tick(),f=b.tick();diff+=+(e.act!==f.act);
  for(const k of ['open','cue','order','x'])assert.deepEqual(e[k],f[k]);
  assert.equal(a.env.rs,b.env.rs);
  for(let j=0;j<2;j++)assert.equal(a.env.source[j].random.state,b.env.source[j].random.state);
 }
 assert(diff>0);
});
test('disabling all boost gives exactly the largest-gap action sequence',()=>{
 const a=new MultiLoop({seed:425,params:{boost:0}}),b=new MultiLoop({seed:425,policy:'largest'});
 for(let i=0;i<500;i++){const e=a.tick(),f=b.tick();assert.equal(e.act,f.act);assert.deepEqual(e.after,f.after);}
});
test('permuting marker meanings does not change closures',()=>{
 const a=new MultiLoop(),b=new MultiLoop().intervene('flip');
 a.setPolicy('largest');b.setPolicy('largest');
 for(let i=0;i<520;i++){
  const l=a.tick(),r=b.tick();assert.deepEqual(l.open,r.open);assert.equal(l.act,r.act);
  if(l.cue>=0)assert.equal(r.cue,1-l.cue);
 }
});
test('changing deficits never fabricates past or future evidence',()=>{
 const m=new MultiLoop().run(45),s=m.snapshot();m.setDeficits([.6,0,1]);
 assert.deepEqual(m.snapshot().state.brains,s.state.brains);
 assert.deepEqual(m.snapshot().state.env,s.state.env);
});
test('committed direction skill is separate from route selection',()=>{
 const m=new MultiLoop().run(235);const x=m.audit(),sav=m.snapshot();assert(x.every(z=>z.transfer===1));
 assert.deepEqual(sav,m.snapshot());m.setPolicy('largest').setDeficits([0,0,1]);
 assert.equal(m.tick().act,2);assert.deepEqual(x,m.audit());
});
test('load a checkpoint when a closure is pending, continue on exactly the same path',()=>{
 const m=MultiLoop.resume(example(0));m.tick();assert(m.env.due>=0);m.intervene('foodRoute');
 const before=m.snapshot(),other=MultiLoop.resume(JSON.parse(JSON.stringify(before)));
 for(let j=0;j<650;j++)assert.deepEqual(m.tick(),other.tick());
 assert.equal(before.state.env.t,126);assert.deepEqual(m.snapshot(),other.snapshot());
});
test('comparison preserves its starting state and confines the intervention to one step',()=>{
 const original=example(0),old=JSON.stringify(original),r=pair(original);
 assert.equal(JSON.stringify(original),old);assert.equal(r.t,126);
 assert.deepEqual([r.left.high,r.right.high],[1,4]);assert.deepEqual([r.left.path[0].act,r.right.path[0].act],[1,0]);
 for(let j=0;j<6;j++){
  const a=r.left.path[j],b=r.right.path[j];assert.deepEqual(a.open,b.open);assert.deepEqual(a.x,b.x);
  assert.equal(b.policy,j===0?'largest':'learned');assert.equal(a.policy,'learned');
 }
});
test('picked negative and misleading-cue examples are real',()=>{
 const b=pair(example(1)),c=pair(example(2));
 assert.deepEqual([b.left.high,b.right.high],[6,3]);assert.equal(b.left.path[0].ok,false);
 assert.equal(b.left.path[1].open[1],false);assert.equal(c.left.path[1].open[0],false);
 assert.deepEqual([c.left.high,c.right.high],[5,2]);
});
test('state, bounded learning memories, inventories and accounting across all configurations',()=>{
 for(const scene of scenes)for(const policy of policies){
  const m=new MultiLoop({seed:29,scene,policy});
  m.run(525,e=>{
   assert.equal(e.reasons.length,3);
   for(const v of [...e.after,...m.env.stock.flat()])assert(v>=0&&v<=1);
   for(const b of m.brains){assert(b.window.length<=48);assert(b.episode.length<=64);assert(b.archive.length<=6);}
   if(e.act<0||e.act===2)assert.equal(e.amount,0);
  });
  assert.equal(m.attempts.reduce((a,b)=>a+b)+m.pauses,m.env.t);
 }
});
test('wrong arguments are rejected',()=>{
 for(const opt of [{seed:-1},{seed:2.5},{policy:'a'},{scene:'_'},{deficits:[2,1,1]},{params:{span:9}},{params:{boost:8}},{params:{noise:1}}])assert.throws(()=>new MultiLoop(opt));
 const m=new MultiLoop();
 for(const f of [()=>m.intervene('???'),()=>m.setPolicy('bad'),()=>m.run(-1),()=>m.intervene('foodOff',0),()=>MultiLoop.resume({}),()=>simulate(m.snapshot(),'learned',0)])assert.throws(f);
});
test('stored paired summaries conserve counts and reproduce a whole batch',()=>{
 const target=read('timed').find(r=>r.policy==='learned'&&r.block===0);
 let high=0,all=0;
 for(let i=0;i<32;i++){high+=sample(910001+i,'timed','learned').high;all+=runBranch(910001+i,'timed').changed;}
 eq(high/32,target.high);assert.equal(all,read('branch').find(r=>r.scene==='timed'&&r.block===0).changed);
 for(const r of read('branch'))assert.equal(r.same+r.fewer+r.more,r.warnings);
});
