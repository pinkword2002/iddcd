'use strict';
const {Core,assess,sequenceName}=require('..');

function session({compose=true,install=true,topK=4}={}) {
  const skill=sequenceName('A','B');
  const c=new Core({needs:[{d:0,l:0,tonic:0,sensitivity:0}],compose,install,
    mind:{topK},edges:[{id:'supply',skill,input:8,threshold:.2}]});
  // Two ordinary activities, with the second reading the first through
  // preconscious compilation. No lesson, target answer or reward is sent.
  for(const [t,x] of [[0,1],[4,3]]) {
    c.schedule(t,{type:'compute',job:'first-'+t,skill:'A',x});
    c.schedule(t,{type:'compute',job:'next-'+t,skill:'B',after:'first-'+t});
  }
  c.schedule(8,{type:'signal',need:0,d:1});
  const heldout=[0,2,4,5].map(x=>({x,y:2*(x+1)}));
  const before=assess(c.inspect().skills,heldout);
  const frames=[];
  for(let i=0;i<12;i++){
    const f=c.step();
    frames.push(f);
    if(f.action?.token)c.feedback(f.action.token,Number(f.action.value===18));
  }
  const after=assess(c.inspect().skills,heldout);
  return {frames,before,after,state:c.inspect()};
}
if(require.main===module) {
  const main=session();
  console.table(main.frames.map(f=>({
    t:f.t,缺失:f.d[0],动力:f.m,活动:f.completed.join(','),
    读出:f.visible.map(r=>r.id).join(','),组合提案:f.proposals.length,
    结构版本:f.versions.skills,行动输出:f.action?.value??'—',反馈:f.feedback.length,更新后缺失:f.next.d[0]
  })));
  console.log('单次调用测试的最大正确数（共 4 项）');
  console.table({学习前:main.before.matched,开放组合:main.after.matched,
    冻结写入:session({install:false}).after.matched,关闭组合:session({compose:false}).after.matched,
    关闭编译读出:session({topK:0}).after.matched});
}
module.exports={session};
