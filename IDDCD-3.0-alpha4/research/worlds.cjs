'use strict';
const {Core}=require('..');
const assert=require('node:assert/strict');

// All stochastic information stays in this evaluator. Each clock samples
// both potential outcomes before observing the decision, including pauses.
function random(seed) {
  let s=seed>>>0;
  return ()=>{
    let t=s=(s+0x6D2B79F5)>>>0;
    t=Math.imul(t^(t>>>15),t|1);
    t^=t+Math.imul(t^(t>>>7),t|61);
    return ((t^(t>>>14))>>>0)/4294967296;
  };
}
function baseline(overrides={}) {
  return {policy:'learn',retry:'none',edges:[{id:'A',period:2},{id:'B',period:3}],...overrides};
}
function forks(policy,learning='adaptive') {
  const edges=[
    {id:'left',need:null,to:'west'},{id:'right',need:null,to:'east'},
    {id:'A',from:'west'},{id:'B',from:'east'}
  ].map(e=>({...e,threshold:.08}));
  return {policy,learning,retry:'timed',edges,horizon:2};
}
function simulate(config,seed,world,ticks=120) {
  const rng=random(seed);
  const core=new Core(config);
  let S=0,A=0,moves=0,sqd=0,secondS=0,secondA=0,optimal=0;
  const atHalf=ticks/2;
  assert(['recover','equal','blocked','reversal','stationary'].includes(world));
  for(let t=0;t<ticks;t++){
    const best=(seed%2)^Number(world==='reversal'&&t>=atHalf);
    const y=[0,1].map(j=>Number(rng()<(world==='blocked'||world==='recover'&&t<atHalf?
      0:world==='equal'?.5:j===best?.8:.2)));
    const f=core.step();
    assert.equal(f.t,t);
    sqd+=f.d[0]**2;
    if(f.action) moves++;
    if(f.action?.token) {
      const j=f.action.id==='A'?0:1;
      A++;S+=y[j];optimal+=Number(j===best);
      if(t>=atHalf){secondS+=y[j];secondA++;}
      core.feedback(f.action.token,y[j]);
    }
  }
  const s=core.snapshot().state;
  const n=s.graph.edges.reduce((a,e)=>a+e.n,0);
  const wins=s.graph.edges.reduce((a,e)=>a+e.s,0);
  const pending=s.queue.map(i=>i.event).filter(e=>e.type==='outcome');
  assert.equal(A,n+pending.length);
  assert.equal(S,wins+pending.reduce((a,e)=>a+e.y,0));
  return {S,A,moves,d2:sqd/ticks,secondS,secondA,optimal,ever:Number(secondS>0)};
}
module.exports={random,baseline,forks,simulate};
