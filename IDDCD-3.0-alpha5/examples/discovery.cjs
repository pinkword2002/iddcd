'use strict';
const {Core}=require('..');

// Two environments with opaque context names. Only the environment sees score().
function demo(reuse=true) {
  const c=new Core({needs:[{d:1,a:1,l:.06,tonic:.06,sensitivity:0,dose:.2}],
    edges:[{id:'response',discover:true,threshold:.01}],
    discovery:{depth:2,stepCost:.01,seed:1,reuse}});
  c.step();
  const history=[];
  function learn(context,base,score) {
    for(let i=0;i<26;i++) {
      const x=base+i;
      c.schedule(c.nextTime,{type:'cue',edge:'response',context,x});
      const f=c.step(),a=f.action;
      const bit=a?Number(a.value===score(x)):null;
      if(a)c.feedback(a.token,bit);
      const receipt=c.step();
      history.push({t:f.t,context,x,parts:a?.trial.parts,value:a?.value,bit,
        changes:receipt.changes.map(e=>e.kind)});
      if(c.predict('response',context,x)!==null)break;
    }
  }
  learn('K',10,x=>2*x+2);
  learn('L',50,x=>4*x+6);
  const probes=['K','L'].map(context=>c.predict('response',context,7));
  return {history,probes,skills:c.inspect().skills.inventions};
}
module.exports={demo};
if(require.main===module) {
  const on=demo(), off=demo(false);
  console.log('IDDCD 3.0 Alpha 2 | 从成败反馈中学习组合，单次最多调用两步');
  console.log('A 表示加一，B 表示翻倍。环境只回传本次回答的成败。');
  for(const r of on.history) console.log(
    't='+r.t,r.context,'x='+r.x,r.parts?.join(' → ')??'未执行','输出',r.value,
    '回执',r.bit,r.changes.join(' '));
  for(const s of on.skills)console.log('学得',s.skill,'=',s.parts.join(' → '));
  console.log('新输入 7，在情境 K、L 中分别输出',...on.probes);
  console.log('关闭跨情境复用后的输出',...off.probes,'（null 表示未确认）');
}
