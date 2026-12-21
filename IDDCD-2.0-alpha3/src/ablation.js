'use strict';
// Can the same priority ordering hide a change in all raw scores?
const {DynamicLoop}=require('./agent');
const {scenes}=require('./multi');
const fs=require('node:fs');
const result={};
const n=32;
for(const threshold of [0,.13]) {
  const tab=result[threshold]={};
  for(const scene of scenes) {
    let different=0, first=0, steps=0, differentM=0;
    for(let seed=310001;seed<310001+n;seed++){
      const sims=['instant','common','mixed','stock'].map(kind=>new DynamicLoop({seed,scene,threshold,drive:{kind}}));
      let seen=false;
      for(let t=1;t<=480;t++){
        const e=sims.map(x=>x.tick());
        const change=e.some(x=>x.act!==e[0].act);
        if(change&&!seen)first++;
        seen=seen||change;
        different+=+change;
        differentM+=+e.some(x=>Math.abs(x.plan.dynamics.m-e[0].plan.dynamics.m)>1e-10);
        steps++;
      }
    }
    tab[scene]={steps,seeds:n,differentM,different,anyDifferent:first};
  }
}
const j=JSON.stringify(result,null,2)+'\n';
if(process.argv[2])fs.writeFileSync(process.argv[2],j,{flag:'wx'});else process.stdout.write(j);
