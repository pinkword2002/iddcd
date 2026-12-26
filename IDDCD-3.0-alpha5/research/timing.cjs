'use strict';
// Exploratory timing sensitivity on new trajectories. A 25-item catalogue
// exists after the first four acquisitions. A 24-failure schedule can leave
// exactly one candidate untested in that catalogue.
const {path,summarize,paired}=require('./organization.cjs');
const {version}=require('..');
const settings={subjectStart:121001,envStart:131001};
function report(count=32) {
  const cells=[];
  for(const world of ['plain','mixed','lag'])for(const window of ['rotate','adaptive']){
    const rows={};
    for(const span of [12,24,25]){
      const runs=Array.from({length:count},(_,k)=>path(k,world,window,2,{...settings,discovery:{span}}));
      rows[span]=summarize(runs);
    }
    cells.push({world,window,rows,span25minus24:paired(rows[25],rows[24]),
      span12minus24:paired(rows[12],rows[24])});
  }
  return {version,count,...settings,price:2,cells};
}
module.exports={report};
if(require.main===module)console.log(JSON.stringify(report(process.argv.includes('--quick')?2:32),null,2));
