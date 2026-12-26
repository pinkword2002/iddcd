'use strict';
// Fix the number of decisions by allowing both automatic initiation and
// directed effort. The decision must still pass through the core.
const {simulate,forks,random}=require('./worlds.cjs');
const {version}=require('..');
const assert=require('node:assert/strict');
const count=256, first=1281, ticks=120;
function auto(config) {
  return {...config,edges:config.edges.map(edge=>({...edge,auto:.25,threshold:.04}))};
}
// External comparators, not a core agent. First attempt t=1 then every 2 ticks.
function comparator(seed,world,key) {
  const rng=random(seed);
  let S=0,A=0,choice=0;
  const latest=[];
  for(let t=0;t<ticks;t++){
    const draws=[rng(),rng()];
    const best=(seed%2)^Number(world==='reversal'&&t>=60);
    if(t%2===0){
      // The observation from t-1 cannot influence the current route.
      // Every decision has access to at most the result from t-3.
      const last=latest[latest.length-2];
      choice=key==='alternating'?A%2:!last?0:last.success?last.j:1-last.j;
    }else{
      const j=choice;
      const success=draws[j]<(world==='equal'?.5:j===best?.8:.2);
      latest.push({j,success});
      S+=Number(success);
      A++;
    }
  }
  return {S,A};
}
function paired(a,b) {
  const d=a.map((r,i)=>r-b[i]);
  const avg=x=>x.reduce((p,v)=>p+v,0)/x.length;
  const mean=avg(d), se=Math.sqrt(avg(d.map(v=>(v-mean)**2))/(d.length-1));
  return {mean,se,above:d.filter(y=>y>0).length,tied:d.filter(y=>y===0).length,below:d.filter(y=>y<0).length};
}
const worlds={};
for (const world of ['stationary','reversal','equal']) {
  const vectors={};
  for (const key of ['plan','learn','joint','alternating','staySwitch']) {
    const config=['alternating','staySwitch'].includes(key)?null:auto(forks(key));
    vectors[key]=Array.from({length:count},(_,i)=>{
      const row=config?simulate(config,first+i,world,ticks):comparator(first+i,world,key);
      assert.equal(row.A,60);
      if(config)assert.equal(row.moves,120);
      return row.S;
    });
  }
  assert.deepEqual(vectors.plan,vectors.learn);
  const means=Object.fromEntries(Object.entries(vectors).map(([k,v])=>[k,v.reduce((a,b)=>a+b,0)/count]));
  worlds[world]={means,jointMinusPlan:paired(vectors.joint,vectors.plan),
    jointMinusAlternating:paired(vectors.joint,vectors.alternating),
    jointMinusStaySwitch:paired(vectors.joint,vectors.staySwitch)};
}
console.log(JSON.stringify({version,count,first,ticks,attempts:60,worlds},null,2));
