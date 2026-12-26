'use strict';
const {Core}=require('..');

// Only the external score functions below know the target. The two paths
// share all installed operations and have distinct learned retrieval histories.
function build(options={}) {
  const {needGain=1,affectGain=1,seed=1}=options;
  const needs=[0,1].map(()=>({d:1,a:1,l:0,tonic:0,dose:0,sensitivity:0,block:0}));
  const edges=needs.map((_,need)=>({id:'r'+need,need,discover:true,auto:.5,threshold:.01}));
  const c=new Core({needs,edges,discovery:{window:'adaptive',seed,needGain,affectGain}});
  c.step();
  return c;
}
function tryTask(c,need,context,score){
  const edge='r'+need;
  const start=c.preview(edge,context);
  const changes=[],windows=[];
  for(let i=0;i<100;i++){
    const x=i+50;
    const a=c.schedule(c.nextTime,{type:'cue',edge,context,x}).step().action;
    if(a){
      const side=a.trial.view.side;
      if(windows[windows.length-1]!==side)windows.push(side);
      c.feedback(a.token,Number(a.value===score(x)));
    }
    changes.push(...c.step().adaptations);
    if(c.predict(edge,context,x)!==null)
      return {context,need,attempts:i+1,start:start.side,windows,changes,probe:c.predict(edge,context,7)};
  }
  throw Error('unconfirmed task '+context);
}
function prepare(c) {
  const scores=[x=>x+2,x=>2*x+2,x=>2*x+1,x=>4*x,x=>4*x+6];
  scores.forEach((f,i)=>tryTask(c,0,'k'+i,f));
  return c;
}
function demo(){
  const c=prepare(build());
  const initial=[0,1].map(i=>c.preview('r'+i,'fresh').side);
  const outcomes=[
    tryTask(c,0,'x',x=>16*x+30),
    tryTask(c,1,'y',x=>x+3),
    tryTask(c,0,'z',x=>16*x+31)
  ];
  const next=[0,1].map(i=>c.preview('r'+i,'fresh').side);
  return {initial,outcomes,next,organization:c.inspect().organization,skills:c.inspect().skills.inventions};
}
module.exports={build,prepare,tryTask,demo};
if(require.main===module){
  const r=demo();
  const label=s=>s==='first'?'早期组':'近期组';
  console.log('IDDCD 3.0 Alpha 3 | 同一技能库，两项需要');
  console.log('初始检索顺序',...r.initial.map(label));
  for(const entry of r.outcomes){
    const change=entry.changes[0];
    console.log('需要',entry.need,'任务',entry.context,
      entry.windows.map(label).join(' → '),entry.attempts,'次尝试，输入 7 的输出为',entry.probe);
    if(change)console.log('条件预测权重',change.weightAtPrediction.toFixed(4),'→',change.weightAfter.toFixed(4));
  }
  console.log('下个新情境各自优先检索',...r.next.map(label));
}
