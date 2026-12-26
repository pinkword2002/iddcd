'use strict';
// Both interventions begin with the exact same experience. Only the
// evaluator holds the two scoring functions and controls the copies.
const {Core}=require('..');
const {tryTask}=require('./budget.cjs');
function prepare(){
  const c=new Core({
    needs:[{d:1,l:.06,tonic:.06,sensitivity:0,dose:.20}],
    edges:[{id:'response',discover:true,threshold:.01}],
    discovery:{seed:4,stepCost:.01,slots:4,window:'rotate',timing:'budget',
      timingWeight:.5,budget:34,switchCost:2}
  });
  c.step();
  const warm=[x=>x+2,x=>2*x+2,x=>2*x+1,x=>4*x,x=>4*x+6,x=>x+3];
  warm.forEach((score,i)=>{
    if(!tryTask(c,'warm'+i,score).pass)throw Error('预学习未完成');
  });
  return c;
}
function demo(){
  const c=prepare();
  const o=c.preview('response','K').origin;
  const learned=(1-o.mix)*o.slow+o.mix*o.fast;
  const rows=[];
  for(const [word,score] of [['BBB',x=>8*x],['ABA',x=>2*x+3]]){
    for(const timingWeight of [.5,null]){
      const state=c.snapshot();
      state.config.discovery.timingWeight=timingWeight;
      const copy=Core.resume(state);
      const r=tryTask(copy,'K',score);
      rows.push({word,mode:timingWeight===null?'learned':'neutral',q:timingWeight??learned,...r});
    }
  }
  return {learned,rows};
}
module.exports={prepare,demo};
if(require.main===module){
  const {learned,rows}=demo();
  console.log('IDDCD 3.0 Alpha 5  |  经验能改善换组时机吗？');
  console.log('同一份六构件目录，每题预算 34，换组费 2。学习得到的近期权重为',learned.toFixed(4));
  for(const row of rows){
    const when=row.switches.length?'第 '+row.switches[0].after+' 次后换组':'未换组';
    console.log(row.word,row.mode==='learned'?'学习权重':'固定 0.5',when,'· 花费',row.spent,
      row.pass?'· 通过，输入 7 得到 '+row.probe:'· 未确认');
  }
  console.log('学习组在早期组多试了一次。两道特选题展示了这一次机会的收益与代价。');
}
