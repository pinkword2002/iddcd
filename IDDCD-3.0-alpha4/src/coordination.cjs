'use strict';
const {name,check,stimulus}=require('./config.cjs');

// This is a routing key for repeated computations, not a proof that the
// operations should be installed. Only the input/output samples reach fitting.
function sequenceName(first,second) {
  check(name(first)&&name(second),'sequence names');
  const label='seq/'+first.length+'/'+first+second;
  check(name(label),'sequence label too long');
  return label;
}
function spontaneous(c,s,t,jobs,results) {
  if(!c.compose||!results.length) return [];
  const proposals=[];
  for(const r of results) {
    const spec=jobs.find(j=>j.spec.job===r.id).spec;
    if(!spec.after)continue;
    const parent=s.recall.find(p=>p.id===spec.after);
    if(!parent||parent.y!==r.x||[parent.skill,r.skill].includes('I'))continue;
    if(parent.skill.length+r.skill.length>119)continue;
    const skill=sequenceName(parent.skill,r.skill);
    // No judgement or expected output from the environment, no evaluator.
    if(s.skills.installed.some(e=>e.skill===skill))continue;
    proposals.push(stimulus({type:'lesson',job:'@pair/'+t+'/'+proposals.length,
      skill,x:parent.x,y:r.y},c.needs.length));
  }
  return proposals;
}
module.exports={sequenceName,spontaneous};
