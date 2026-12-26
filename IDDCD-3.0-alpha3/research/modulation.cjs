'use strict';
// Test whether a modulator can change the magnitude of an update without
// changing the evidence, its sign or the selected action. No human data.
const {version}=require('..');
const {prepare,build,tryTask}=require('../examples/organization.cjs');
const assert=require('node:assert/strict');
const conditions={
  automatic:{d:0},active:{d:1},quiet:{d:1,needGain:0},
  hope:{d:1,judgments:['possible']},despair:{d:1,judgments:['impossible']},
  mixed:{d:1,judgments:['possible','impossible']},
  off:{d:1,judgments:['possible','impossible'],affectGain:0}
};
function run(seed,{d,judgments=[],needGain=1,affectGain=1}) {
  const c=prepare(build({seed,needGain,affectGain}));
  c.schedule(c.nextTime,{type:'signal',need:0,d});
  c.step();
  for(const [i,judgment] of judgments.entries())c.schedule(c.nextTime,{type:'appraisal',
    id:'q'+i,source:'s'+i,target:'T',context:'fresh',need:0,deadline:c.nextTime,
    judgment,confidence:.9,doubt:false,phase:'final'});
  c.step();
  const result=tryTask(c,0,'fresh',x=>16*x+30);
  assert.equal(result.probe,142);
  const {signal,etaSlow,etaFast}=result.changes[0];
  assert.equal(signal,1);
  const {slow,fast}=c.inspect().organization[0];
  return {attempts:result.attempts,signal,etaSlow,etaFast,slow,conditional:fast[0]};
}
function report(count=16){
  const arms={};
  for(const [key,config] of Object.entries(conditions)){
    const trials=Array.from({length:count},(_,i)=>run(98001+i,config));
    const {attempts,...out}=trials[0];
    for(const {attempts:n,...rest} of trials)assert.deepEqual(rest,out);
    arms[key]={...out,attempts:trials.map(x=>x.attempts)};
    assert.deepEqual(arms[key].attempts,arms.automatic.attempts);
  }
  return {version,count,firstSeed:98001,arms};
}
module.exports={report};
if(require.main===module)console.log(JSON.stringify(report(),null,2));
