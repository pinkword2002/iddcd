'use strict';
// Exploratory replication of the low-budget sign change. The period of 15
// corresponds to equal weights and 30 available search attempts after fees.
const {cell}=require('./budget.cjs');
const {version}=require('..');
const primary=require('./budget-protocol.json');
const protocol={
  version,count:64,
  seeds:{legacy:{subject:181001,environment:191001},chain:{subject:201001,environment:211001}},
  quick:{subject:501,environment:601,count:2},
  probes:primary.probes,
  conditions:[['mixed',34,2],['chain',34,2]],
  arms:{fixed25:primary.arms.fixed25,fixed15:{window:'rotate',span:15},budget:primary.arms.budget},
  comparisons:[['budget','fixed25'],['budget','fixed15'],['fixed15','fixed25']],
  question:'At 34 units, does the sign of the difference replicate? Compare an earlier fixed period on new trajectories.'
};
function report(quick=false){
  return {protocol,quick,cells:protocol.conditions.map(c=>cell(c,quick,protocol))};
}
module.exports={report,protocol};
if(require.main===module)console.log(JSON.stringify(report(process.argv.includes('--quick')),null,2));
