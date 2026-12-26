'use strict';
const {baseline,forks,simulate}=require('./worlds.cjs');
const {version}=require('..');
const assert=require('node:assert/strict');
const full=!process.argv.includes('--quick');
const count=full?256:16;
const mean=a=>a.reduce((s,v)=>s+v,0)/a.length;
const round=v=>Number(v.toFixed(6));
function report(config,world,first) {
  const rows=Array.from({length:count},(_,i)=>simulate(config,first+i,world));
  const row=Object.fromEntries(Object.keys(rows[0]).map(k=>[k,round(mean(rows.map(r=>r[k])))]));
  return {row,rows};
}
function paired(a,b) {
  const del=a.map((x,i)=>x.S-b[i].S);
  const diff=mean(del), se=Math.sqrt(mean(del.map(x=>(x-diff)**2))/(del.length-1));
  return {mean:round(diff),se:round(se),above:del.filter(d=>d>0).length,
    equal:del.filter(d=>d===0).length,below:del.filter(d=>d<0).length};
}
const settings={base:{},timed:{retry:'timed'},constant:{retry:'constant'},
  noZ:{retry:'timed',mind:{zBias:0}},fixed:{retry:'timed',learning:'fixed'}};
const udm={},fork={};
for(const w of ['reversal','recover','blocked','equal']) {
  udm[w]={};
  for(const [label,delta] of Object.entries(settings)) udm[w][label]=report(baseline(delta),w,129).row;
}
if(full){
  assert.equal(udm.recover.base.secondA,0);
  assert.equal(udm.blocked.timed.A,35);
  assert.equal(udm.blocked.constant.A,79);
  assert.equal(udm.recover.timed.S,15.253906);
  assert.equal(udm.reversal.base.S,29.078125);
}
for(const w of ['stationary','reversal','equal']){
  const results={};
  fork[w]={};
  for(const [label,policy,learning] of [['plan','plan'],['learn','learn'],
     ['joint','joint'],['meta','joint','meta'],['fixed','joint','fixed']]){
    const r=report(forks(policy,learning),w,1025);
    results[label]=r.rows;
    fork[w][label]=r.row;
  }
  fork[w].jointMinusPlan=paired(results.joint,results.plan);
  fork[w].metaMinusJoint=paired(results.meta,results.joint);
}
console.log(JSON.stringify({version,count,ticks:120,udmStart:129,forkStart:1025,udm,fork},null,2));
