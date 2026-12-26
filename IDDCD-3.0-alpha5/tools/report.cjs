'use strict';
// Embed measured outcomes and the corresponding deterministic task order.
const fs=require('node:fs');
const path=require('node:path');
const {targets}=require('../research/weight.cjs');
const {version}=require('..');
const datasets=[require('../research/weight.json'),require('../research/recheck.json')];
const rows=datasets.flatMap(({protocol,cells,quick},index)=>{
  if(quick||version!==protocol.version)throw Error('expected full version-matched results');
  return cells.map(({world,levels,slots,budget,arms,comparisons})=>{
    const {subject,environment}=protocol.seeds[world];
    const tasks=Array.from({length:protocol.count},(_,i)=>targets(world,environment+i,levels));
    return {index,world,budget,slots,levels,subject,environment,tasks,arms,comparisons};
  });
});
const template=fs.readFileSync(path.join(__dirname,'report-template.html'),'utf8');
const data=JSON.stringify(rows).replaceAll('<','\\u003c');
const html=template.replace('/*RESULTS*/[]',()=>data);
const output=process.argv[2]||path.resolve(__dirname,'../dist/IDDCD-3.0-alpha.5.html');
fs.mkdirSync(path.dirname(output),{recursive:true});
fs.writeFileSync(output,html);
