'use strict';
// Follow-up after the main comparison, deliberately independent seed ranges.
// Keep the same four-slot limit, outcome space, budget, charge and verifier.
const {path,summarize,paired}=require('./organization.cjs');
const {version}=require('..');
const settings={subjectStart:101001,envStart:111001};
function report(count=32) {
  const cells=[];
  for(const world of ['lag','mixed'])for(const window of ['rotate','adaptive']){
    const rows={};
    for(const catalogue of ['tail','uniform','linked']){
      const runs=Array.from({length:count},(_,k)=>path(k,world,window,2,{...settings,discovery:{catalogue}}));
      rows[catalogue]=summarize(runs);
      rows[catalogue].middleAccess=runs.reduce((a,p)=>{
        let n=4;
        for(const l of p.logs){
          if(l.windows.some(w=>w.some(id=>{const j=Number(id.slice(6));return j>4&&j<=n-4;})))a++;
          if(l.result==='pass')n++;
        }
        return a;
      },0);
    }
    cells.push({world,window,rows,linkedMinusTail:paired(rows.linked,rows.tail),
      linkedMinusUniform:paired(rows.linked,rows.uniform)});
  }
  return {version,count,...settings,price:2,cells};
}
module.exports={report};
if(require.main===module)console.log(JSON.stringify(report(process.argv.includes('--quick')?2:32),null,2));
