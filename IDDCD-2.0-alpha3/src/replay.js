'use strict';
// Identical histories: only a single reference agent can change the next observation.
// Alternative dynamics see the same entire history and are never handed the hidden future.
const fs=require('node:fs');
const {DynamicLoop}=require('./agent');
const {scenes}=require('./multi');
const D=require('./dynamics');
const configs=['instant','common','mixed','stock'].map(kind=>D.settings({kind}));
const output={};
const limits=[[.08,.13,.18],[.08,.18,.13],[.13,.08,.18],[.13,.18,.08],[.18,.08,.13],[.18,.13,.08]];
for(const scene of scenes) {
  const counts=output[scene]={steps:0,differentM:0,thresholdOff:0,thresholdOn:0,firstChoice:0, heterogeneous:limits.map(threshold=>({threshold,different:0,rank:0}))};
  for(let seed=310001;seed<=310032;seed++){
    const ref=new DynamicLoop({seed,scene});
    const states=configs.map(c=>D.initial(c));
    for(let t=1;t<=480;t++){
      const old=ref.tension, e=ref.tick();
      const {weights,input}=e.plan;
      const args={weights,resource:1-.25*e.before[2],order:e.order,available:[...e.open,true],
        z:old.z, affinity:old.levels.map(x=>ref.attention*x/(1+x))};
      const ms=configs.map((c,i)=>{
        const next=D.advance(states[i],input.total,c);
        states[i]=next.state;
        return next.m;
      });
      const actions=threshold=>ms.map(m=>D.route(m,{...args,threshold}).act);
      const on=actions(.13), off=actions(0);
      if(on[1]!==e.act || ms[1]!==e.plan.dynamics.m)throw Error('reference replay differs');
      for(const setting of counts.heterogeneous){
        const a=actions(setting.threshold);
        setting.different+=+a.some(x=>x!==a[0]);
        setting.rank+=+(new Set(a.filter(x=>x>=0)).size>1);
      }
      counts.steps++;
      counts.differentM+=+ms.some(m=>Math.abs(m-ms[0])>1e-10);
      counts.thresholdOff+=+off.some(a=>a!==off[0]);
      counts.thresholdOn+=+on.some(a=>a!==on[0]);
      counts.firstChoice+=+on.some(a=>a>=0&&on.find(x=>x>=0)!==a);
    }
  }
}
const j=JSON.stringify(output,null,2)+'\n';
if(process.argv[2])fs.writeFileSync(process.argv[2],j,{flag:'wx'});else process.stdout.write(j);
