'use strict';
// Exploratory replication on disjoint seeds. Add the reverse intervention
// to check whether conclusions depend on whose histories are held fixed.
const assert=require('node:assert/strict');
const {protocol:main,path,summarize,compare}=require('./weight.cjs');
const protocol={
  version:main.version,count:64,reverse:true,
  quick:{subject:901,environment:1001,count:2},
  seeds:{mixed:{subject:281001,environment:291001},chain:{subject:301001,environment:311001}},
  conditions:[['mixed',50,4,0],['chain',34,4,4]],
  fields:main.fields,switchCost:main.switchCost,probes:main.probes,common:main.common,
  arms:{learned:main.arms.learned,neutral:main.arms.neutral},
  question:'Does the full-trajectory difference replicate? Compare immediate effects on both neutral and learned histories with matched stopping and verification.'
};
function cell(condition,quick=false){
  const [world,budget,slots,levels]=condition;
  const n=quick?protocol.quick.count:protocol.count;
  const runs=arm=>Array.from({length:n},(_,k)=>path(k,condition,arm,quick,protocol));
  const neutral=runs('neutral'),learned=runs('learned');
  const arms={neutral:summarize(neutral,levels),learned:summarize(learned,levels),
    replay:summarize(neutral,levels,true),frozen:summarize(learned,levels,true)};
  assert.equal(arms.learned.trainingSpent,arms.neutral.trainingSpent);
  const comparisons={'learned-neutral':compare(arms.learned,arms.neutral),
    'replay-neutral':compare(arms.replay,arms.neutral),'learned-frozen':compare(arms.learned,arms.frozen)};
  return {world,budget,slots,levels,arms,comparisons};
}
function report(quick=false){
  return {protocol,quick,cells:protocol.conditions.map(c=>cell(c,quick))};
}
module.exports={protocol,cell,report};
if(require.main===module)console.log(JSON.stringify(report(process.argv.includes('--quick')),null,2));
