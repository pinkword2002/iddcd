'use strict';
// A paired demonstration. Only these external functions know the answers.
const {Core}=require('..');
const edge='response';
const training=[x=>x+2,x=>2*x+2,x=>2*x+1,x=>4*x,x=>4*x+6];
function tryTask(c,context,score){
  const switches=[];
  let attempts=0,spent=0;
  for(let x=50;;x++){
    const q=c.quote(edge,context);
    if(!q.allowed)break;
    const frame=c.schedule(c.nextTime,{type:'cue',edge,context,x}).step();
    const bill=frame.charges[0];
    spent+=bill.charge;
    if(bill.swap)switches.push({after:attempts,reason:bill.reason,left:bill.stats?.left});
    if(frame.action){
      attempts++;
      c.feedback(frame.action.token,Number(frame.action.value===score(x)));
    }
    c.step();
    if(c.predict(edge,context,x)!==null)break;
  }
  const probe=c.predict(edge,context,7);
  return {switches,attempts,spent,probe,pass:probe===score(7)};
}
function prepare(timing,budget,switchCost){
  const c=new Core({
    needs:[{d:1,l:.06,tonic:.06,sensitivity:0,dose:.20}],
    edges:[{id:edge,discover:true,threshold:.01}],
    discovery:{seed:1,stepCost:.01,window:'rotate',span:25,timing,budget,switchCost}
  });
  c.step();
  training.forEach((score,i)=>{
    if(!tryTask(c,'warm'+i,score).pass)throw Error('预学习未完成');
  });
  return c.snapshot();
}
function demo(budget=34,switchCost=2){
  const rows=[];
  for(const timing of ['fixed','budget']){
    const start=prepare(timing,budget,switchCost);
    for(const [word,score] of [['ABA',x=>2*x+3],['ABABABAB',x=>16*x+30]]){
      const r=tryTask(Core.resume(start),'K',score);
      rows.push({word,timing,...r});
    }
  }
  return rows;
}
module.exports={demo,prepare,tryTask};
if(require.main===module){
  console.log('IDDCD 3.0 Alpha 4  |  什么时候该换组？');
  console.log('每题 34 单位，首次检索 1，换组 2，每次机会 1。每道题从相同的五个已学构件开始。');
  const rows=demo();
  for(const word of ['ABA','ABABABAB']){
    console.log('\n目标',word,'（仅评分器可见）');
    for(const row of rows.filter(r=>r.word===word)){
      const s=row.switches[0];
      const when=s?'第 '+s.after+' 次后换组'+(s.left===undefined?'':'，原组还剩 '+s.left+' 个候选'):'未换组';
      console.log(row.timing==='fixed'?'固定 25 次':'按预算切换',when,'· 花费',row.spent,
        row.pass?'· 通过，输入 7 得到 '+row.probe:'· 未确认');
    }
  }
  console.log('\n提前换组解出了第二题，也错过了第一题。这里是两道特选示例，完整比较见研究记录。');
}
