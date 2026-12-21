/* The displayed counterfactual changes a policy for one tick, never the seed. */
(function(host,init){
 if(typeof module!=='undefined'&&module.exports)module.exports=init(require('./multi'));
 else host.Compare=init(host.IDDCD2);
})(globalThis,function(M){
'use strict';
const {MultiLoop}=M;
const examples=[
 {seed:2333,step:126,scene:'timed'},
 {seed:2338,step:183,scene:'timed'},
 {seed:2333,step:162,scene:'unrelated'}
];
function simulate(snapshot,first,n=6){
 const sim=MultiLoop.resume(snapshot).setPolicy(first),path=[];
 if(!Number.isInteger(n)||n<1||n>5000)throw Error('window');
 path.push(sim.tick());
 sim.setPolicy('learned').run(n-1,e=>path.push(e));
 return {path,high:path.filter(e=>e.high).length,peak:Math.max(...path.flatMap(e=>e.after))};
}
function pair(snapshot){
 const left=simulate(snapshot,'learned'),right=simulate(snapshot,'largest');
 return {left,right,seed:snapshot.state.env.seed,scene:snapshot.state.env.scene,t:snapshot.state.env.t+1};
}
function example(index){
 const {step,seed,scene}=examples[index];
 return new MultiLoop({seed,scene}).run(step-1).snapshot();
}
return {simulate,pair,example,examples};
});
