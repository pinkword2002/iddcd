'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const D=require('../src/dynamics'), P=require('../src/probe');
const {DynamicLoop}=require('../src/agent');
const {MultiLoop}=require('../src/multi');
const {trial}=require('../src/study3');
const eq=(a,b)=>assert(Math.abs(a-b)<1e-10,a+' not close to '+b);
const sum=a=>a.reduce((x,y)=>x+y,0);
const one={d:[0],a:[0],blocked:[0]};
const gap=[0,1e-8,.2,.6,1];
test('161 • both latent conditions required, no positive cutoff',()=>{
 for(const d of gap)for(const a of gap)assert.equal(D.generate([d],[a]).total>0,d>0&&a>0);
});
test('161 • Z alone cannot form a new directed goal, but automatic activity and release can coexist',()=>{
 const f=D.route(0,{z:4,weights:[1,1],auto:[0,.3],threshold:.12,affinity:[0,.8]});
 assert.equal(f.act,1);assert.equal(f.goalCandidate,-1);
 eq(D.pressure({...D.neutral(1),z:4},{...one,releaseRun:.2}).next.z,3.8);
});
test('162 • attention bias can change actual choice without changing raw direction or strength',()=>{
 const opt={weights:[.55,.5],affinity:[0,1]};
 const a=D.route(.8,opt),b=D.route(.8,{...opt,z:5});
 assert.deepEqual(a.directed,b.directed);assert.equal(a.act,0);assert.equal(b.act,1);
});
test('163 • satisfied or inactive need stops generation but can leave a positive state',()=>{
 for(const [d,a] of [[0,0],[.8,0],[0,.8]]){
  const c=D.settings();const g=D.generate([d],[a]);
  eq(g.total,0);eq(D.advance([.8],g.total,c).m,.6);
 }
});
test('163 • one pulse cannot distinguish simple retention from accumulation',()=>{
 const rows=kind=>P.trace({kind}).map(x=>x.m);
 assert.deepEqual(rows('stock'),rows('common'));
 eq(P.trace({count:3,kind:'stock'})[2].m,1.85);eq(P.trace({count:3})[2].m,.8);
});
test('163 • repeated activity is not charged unless cost is enabled',()=>{
 for(const cost of [0,.25]){
   eq(P.trace({cost})[1].m,cost===0?.60:.48);
   eq(P.trace({cost,allowUse:false})[1].m,.60);
 }
});
test('164 • only the linked counterpart redirects, no production needed',()=>{
 const targets={redirect:2,clear:-1,disconnect:-1,retain:0,automatic:2};
 for(const [condition,target] of Object.entries(targets)){
   const x=P.trace({condition})[1];
   eq(x.total,0);assert.equal(x.act,target);
   assert.equal(x.goalCandidate,condition==='automatic'?-1:target);
 }
});
test('164 • direction can disappear while strength persists',()=>{
 const x=P.trace({condition:'disconnect'})[1];
 assert(x.m>0);assert.deepEqual(x.directed,[0,0,0]);
});
test('165 • all 45 source allocations have one trajectory only under exchangeability',()=>{
 const r=P.diagnostics();assert.equal(r.n,45);
 assert.equal(r.signatures.redirect.joint,1);assert.equal(r.signatures.redirect.firstRedirect,45);
 assert.equal(r.signatures.restricted.joint,45);assert(r.signatures.restricted.act>1);
});
test('165 • nonidentical two-component decompositions can have identical future sums',()=>{
 const a=D.settings(),b=D.settings({kind:'twin'});
 for(let k=0;k<=10;k++){
  let x=[.8],y=[k*.08,.8-k*.08];
  for(let t=0;t<200;t++){
   const u=(t*73%47)/30;
   x=D.advance(x,u,a).state;y=D.advance(y,u,b,(t%11)/10).state;
   eq(sum(x),sum(y));
  }
 }
});
test('165 • same total and different current composition can change future retention',()=>{
 const c=D.settings({kind:'mixed'});
 eq(D.advance([.8,0],0,c).m,.48);eq(D.advance([0,.8],0,c).m,.72);
 const m=P.trace({kind:'mixed'}), s=P.trace({kind:'common'});
 eq(m[1].m,s[1].m);eq(m[2].m,.468);eq(s[2].m,.45);
 assert.equal(m[2].act,2);assert.equal(s[2].act,-1);
});
test('different per-activity thresholds change the set of eligible activities',()=>{
 const plan=m=>D.route(m,{weights:[.6,.55],threshold:[.18,.08]});
 assert.equal(plan(.25).act,1);assert.equal(plan(.5).act,0);
});
test('resource is bounded and may be idle even under parallel claims',()=>{
 for(const x of gap)for(const r of gap){
  const f=D.route(x,{weights:[.1,.5,2.5],auto:[x,r,0],resource:r,available:[true,false,true]});
  eq(sum(f.effort)+f.unused,r);eq(f.effort[1],0);assert(f.unused>=0);
 }
});
test('pressure has three gates and a variable obstruction threshold',()=>{
 for(const d of [0,1])for(const a of [0,1])for(const b of [0,.4,1]){
   const x=D.pressure(D.neutral(1),{d:[d],a:[a],blocked:[b],theta:[.5]});
   assert.equal(x.added[0]>0,d*a*b>0&&b>.5);
 }
});
test('source alternation need not reset global duration, and Z production spends no pressure',()=>{
 const old={levels:[.32,0],age:1,z:.2};
 const x=D.pressure(old,{d:[0,1],a:[0,1],blocked:[0,1],theta:[0,0],k:.32,feedback:[.32,0]});
 eq(x.next.levels[0],0);eq(x.next.levels[1],.32);assert.equal(x.next.age,2);assert(x.born>0);
 const y=D.pressure(x.next,{d:[0,0],a:[0,0],blocked:[0,0]});
 assert(y.born>0);eq(y.next.levels[1],.32);
});
test('joint facilitation, inhibition, overlap, and no generation from zero pressure',()=>{
 const run=(options)=>D.pressure({levels:[.17,.17],age:2,z:0},{d:[0,0],a:[0,0],blocked:[0,0],...options}).born;
 assert(run({synergy:.1})>run({}));assert(run({})>0);
 eq(run({inhibition:.05}),0);eq(run({overlap:.05}),0);
 eq(D.pressure(D.neutral(1),{...one,synergy:2,delay:1}).born,0);
});
test('unitary Z persists, release is bounded, feedback remains independent',()=>{
 let s={levels:[.2],age:0,z:40};
 for(let j=0;j<500;j++)s=D.pressure(s,one).next;
 eq(s.z,40);
 const x=D.pressure(s,{...one,releaseRun:3,releaseGoal:4,releaseOverlap:1});
 eq(x.released,6);eq(x.next.z,34);eq(x.next.levels[0],.2);
 const y=D.pressure(x.next,{...one,releaseGoal:35,feedback:[.3]});
 eq(y.next.z,0);eq(y.next.levels[0],0);
});
test('decision preview does not alter state or read future direction labels',()=>{
 const m=new DynamicLoop().run(123),snap=m.snapshot();
 const v={open:[true,true],order:1,cue:0};const a=m.decide(m.d,v), b=m.decide(m.d,{...v,hidden:1});
 assert.deepEqual(a,b);assert.deepEqual(m.snapshot(),snap);
});
test('activation clamp, environmental closure, residual route and physical feedback operate separately',()=>{
 const m=new DynamicLoop({threshold:.01}).setActivation([0,0,0]);
 const f=m.tick();assert.equal(f.act,-1);eq(f.plan.input.total,0);
 m.setActivation([1,1,1]).intervene('foodOff',4).run(4,e=>assert.notEqual(e.act,1));
 m.history=[0,0,1];m.setDeficits([0,0,0]);
 const x=m.tick();assert.equal(x.act,2);eq(x.plan.input.total,0);assert(x.plan.dynamics.m>0);
 assert.deepEqual(x.feedback.relief,[0,0,0]);
});
test('new snapshot preserves all pending events, dynamic state and learned feedback',()=>{
 const a=new DynamicLoop({drive:{kind:'mixed',cost:.1}}).run(95).intervene('waterOff');
 const snapshot=a.snapshot(),b=DynamicLoop.resume(JSON.parse(JSON.stringify(snapshot)));
 for(let i=0;i<512;i++)assert.deepEqual(a.tick(),b.tick());
 assert.deepEqual(a.snapshot(),b.snapshot());assert.throws(()=>DynamicLoop.resume(new MultiLoop().snapshot()));
});
test('environment streams stay paired with Alpha 2 under different decisions',()=>{
 const a=new DynamicLoop({seed:213}),b=new MultiLoop({seed:213});
 for(let t=0;t<500;t++){
   const x=a.tick(),y=b.tick();
   for(const key of ['open','cue','order','x'])assert.deepEqual(x[key],y[key]);
 }
});
test('bad inputs are rejected, caps and cost hold in long sequences',()=>{
 for(const f of [()=>D.settings({kind:'absent'}),()=>D.settings({cost:-1}),()=>D.generate([1],[]),
    ()=>D.advance([-1],0,D.settings()),()=>D.route(1,{weights:[NaN]}),
    ()=>D.route(1,{weights:[.5],threshold:[-.1]}),()=>D.pressure(D.neutral(1),{...one,releaseOverlap:1})])assert.throws(f);
 for(const kind of D.kinds){
  const c=D.settings({kind,cap:1.8,cost:.01});let state=D.initial(c);
  for(let i=0;i<5000;i++){const a=D.advance(state,i%4,c);assert(a.m>=0&&a.m<=1.8+1e-12);state=D.settle(a.state,.15,c);}
 }
});
test('stored diagnostics, baseline comparison and all replay counts are coherent',()=>{
 assert.deepEqual(require('../results/probes.json'),P.diagnostics());
 const summary=require('../results/batch.json');
 for(const tab of Object.values(summary.scenes))for(const row of Object.values(tab))assert.equal(sum(row.pairedVsA2),128);
 const a=trial(310001,'timed'), rows=require('node:fs').readFileSync(__dirname+'/../results/pairs.csv','utf8').split('\n');
 const b=rows.filter(x=>x.startsWith('timed,310001,')).map(x=>+x.split(',')[3]);
 assert.deepEqual(a.map(x=>x.high),b);
 for(const row of Object.values(require('../results/replay.json'))){
   assert.equal(row.thresholdOff,0);assert.equal(row.firstChoice,0);
   assert(row.heterogeneous.every(r=>r.rank<=r.different&&r.different<=row.steps));
 }
});
