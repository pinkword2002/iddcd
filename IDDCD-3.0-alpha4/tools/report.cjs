'use strict';
// Build one offline reader from measured trajectories. No model runs in HTML.
const fs=require('node:fs');
const path=require('node:path');
const {chain}=require('../research/chains.cjs');
const {sequence}=require('../research/scenarios.cjs');
const {version}=require('..');
const datasets=[require('../research/budget.json'),require('../research/scarcity.json')];
const rows=datasets.flatMap(({protocol,cells,quick},index)=>{
  if(quick||version!==protocol.version)throw Error('expected full version-matched results');
  return cells.map(({world,budget,price,arms,comparisons})=>{
    const {subject,environment}=protocol.seeds[world==='chain'?'chain':'legacy'];
    const tasks=Array.from({length:protocol.count},(_,i)=>
      world==='chain'?chain(environment+i):sequence(environment+i,world));
    return {index,world,budget,price,subject,environment,tasks,arms,comparisons};
  });
});
const template=fs.readFileSync(path.join(__dirname,'report-template.html'),'utf8');
const data=JSON.stringify(rows).replaceAll('<','\\u003c');
const html=template.replace('/*RESULTS*/[]',()=>data);
const output=process.argv[2]||path.resolve(__dirname,'../dist/IDDCD-3.0-alpha.4.html');
fs.mkdirSync(path.dirname(output),{recursive:true});
fs.writeFileSync(output,html);
