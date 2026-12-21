/* A controlled pulse task. Direction contacts are interventions, not results learned from people. */
(function(root,factory){
  if(typeof module!=='undefined' && module.exports) module.exports=factory(require('./dynamics'));
  else root.Probe=factory(root.Dynamics);
})(globalThis,function(D){
'use strict';
const names=['寻求认可','核对安全','探索规律'];
const contexts=['redirect','retain','clear','disconnect','automatic','restricted'];
const round=x=>Number(x.toFixed(10));
function trace({kind='common',count=1,dose=[.8,0,0],steps=10,condition='redirect',
                threshold=.46, cost=0, rho=.75,spread=.15, rise=1, cap=3, allowUse=true}={}){
  if(!Number.isInteger(count)||count<1||!Number.isInteger(steps)||steps<0||count+steps>10000||
     !contexts.includes(condition)||dose.length!==3) throw new RangeError('protocol');
  const c=D.settings({kind,cost,rho,spread,rise,cap});
  let memory=D.initial(c), sourceShare=[0,0,0];
  const rows=[];
  for(let t=1;t<=count+steps;t++) {
    const lag=t-count, on=lag<=0;
    const g=D.generate(on?dose:[0,0,0],on?[1,1,1]:[0,0,0]);
    if(lag===1&&condition==='clear') memory=D.initial(c);
    const {state,m}=D.advance(memory,g.total,c);
    // Association changes after the pulse via a new contact. The strength is held constant
    // across the structural interventions unless explicitly cleared or charged per use.
    let weights=[1,0,0], auto=[0,0,0];
    if(!on && condition!=='retain') weights=[0,0,1];
    if(!on && ['disconnect','automatic'].includes(condition)) weights=[0,0,0];
    if(!on && condition==='automatic') auto=[0,0,.65];
    if(condition==='restricted'){
      if(g.total>0) sourceShare=g.g.map(x=>x/g.total);
      weights=weights.map((x,j)=>x*sourceShare[j]);
    }
    const f=D.route(m,{weights,auto,threshold,resource:allowUse?1:0});
    const usage=f.act<0?0:Math.min(1,f.contribution[f.act]);
    memory=D.settle(state,usage,c);
    rows.push({t,lag,g:g.g,total:g.total,m,state,weights,...f,post:memory});
  }
  return rows;
}
function grid(){
  const doses=[];
  for(let i=0;i<=8;i++)for(let j=0;j<=8-i;j++) doses.push([i/10,j/10,(8-i-j)/10]);
  return doses;
}
function diagnostics() {
  const doses=grid();
  const signature=rows=>JSON.stringify(rows.map(e=>[round(e.m),...e.directed.map(round),e.act]));
  const signatures={};
  for(const condition of ['redirect','restricted']){
    const views=doses.map(dose=>trace({dose,condition}));
    signatures[condition]={
      joint:new Set(views.map(signature)).size, act:new Set(views.map(t=>t.map(e=>e.act).join(','))).size,
      firstRedirect:views.filter(t=>t[1].act===2).length
    };
  }
  const models={};
  for(const kind of D.kinds){
    const x=trace({kind}), y=trace({kind,count:3});
    models[kind]={single:x.map(z=>round(z.m)),triple:y.map(z=>round(z.m)),
       singleAct:x.map(z=>z.act),tripleAct:y.map(z=>z.act)};
  }
  const different=[];
  for(let k=1;k<=100;k++){
    const threshold=k/100;
    const m=trace({kind:'mixed',threshold}),c=trace({kind:'common',threshold});
    if(m[2].act!==c[2].act)different.push(threshold);
  }
  const use=[0,.25].map(cost=>[true,false].map(allowUse=>round(trace({cost,allowUse})[1].m)));
  const redirect={};
  for(const condition of contexts) {
    const {m,act,goalCandidate,contribution,effort}=trace({condition})[1];
    redirect[condition]={m:round(m),act,goalCandidate,contribution:contribution.map(round),effort:effort.map(round)};
  }
  const split={};
  for(const kind of ['twin','mixed']){
    const c=D.settings({kind});
    split[kind]=Array.from({length:11},(_,i)=>{
      const {state}=D.advance(D.initial(c),.8,c,i/10);
      const next=D.advance(state,0,c);
      return {share:i/10,parts:state.map(round),initial:round(state[0]+state[1]),after:round(next.m)};
    });
  }
  return {n:doses.length, signatures, models, thresholdsAtLag2:different,use,redirect,split};
}
return {trace,grid,diagnostics,names,contexts};
});
