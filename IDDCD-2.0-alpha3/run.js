'use strict';
const {DynamicLoop}=require('./src/agent'),P=require('./src/probe'),D=require('./src/dynamics');
const fs=require('node:fs');
const args=process.argv.slice(2);
const help='node run.js probe [common|twin|mixed|stock|instant] [count] [condition]\n'+
  'node run.js loop [kind] [steps] [scene] [seed] [new_snapshot.json]\n'+
  'node run.js resume snapshot.json [steps] [new_snapshot.json]\n'+
  'conditions: '+P.contexts.join(', ');
function drive(kind) {if(!D.kinds.includes(kind))throw Error(help);return {kind};}
if(args.length===0||args[0]==='--help') console.log(help);
else if(args[0]==='probe'){
  const [,kind='common',n='1',condition='redirect']=args;
  const trace=P.trace({...drive(kind),count:Number(n),condition});
  console.table(trace.map(x=>({step:x.t,input:x.total,strength:+x.m.toFixed(6),
    raw:x.directed.map(a=>a.toFixed(3)).join(' '),action:P.names[x.act]||'等待',goal:P.names[x.goalCandidate]||'无'})));
}else if(['loop','resume'].includes(args[0])){
  const resume=args[0]==='resume', steps=Number(args[2]??12);
  if(!Number.isInteger(steps)||steps<0||steps>1000000)throw Error('steps');
  const m=resume?DynamicLoop.resume(JSON.parse(fs.readFileSync(args[1],'utf8'))):
    new DynamicLoop({drive:drive(args[1]||'common'),seed:Number(args[4]??2333),scene:args[3]||'timed'});
  const seen=[];
  m.run(steps,e=>{if(seen.length===12)seen.shift();
    seen.push({t:e.t,input:+e.plan.input.total.toFixed(4),m:+e.plan.dynamics.m.toFixed(4),
      action:['取水','觅食','休息'][e.act]||'静息',after:e.after.map(x=>x.toFixed(3)).join(' '),
      z:+e.feedback.pressure.next.z.toFixed(5)});
  });
  console.table(seen);
  const dest=resume?args[3]:args[5];
  if(dest)fs.writeFileSync(dest,JSON.stringify(m.snapshot()),{flag:'wx'});
}else throw Error(help);
