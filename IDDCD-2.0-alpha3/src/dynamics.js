/* IDDCD 2.0 Alpha 3. Pure operations shared by the laboratory and the agent.
   No cue identity, need label, environment seed or score enters the anonymous dynamics. */
(function(root, factory) {
  const api = factory();
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.Dynamics = api;
})(globalThis, function() {
'use strict';
const sum = xs => xs.reduce((s, x) => s + x, 0);
const kinds = ['instant','common','twin','mixed','stock'];
const modes = {instant:'即时响应', common:'单状态', twin:'等速双状态', mixed:'快慢双状态', stock:'累加存量'};
const defaults = Object.freeze({kind:'common', rho:.75, spread:.15, rise:1, cap:3, cost:0});
function check(ok, message) { if (!ok) throw new RangeError(message); }
function nonneg(x) {return Number.isFinite(x) && x >= 0;}
function unit(x) {return nonneg(x) && x <= 1;}
function vec(a,n,ok,name) {
  check(Array.isArray(a) && a.length===n, name);
  for (let i=0; i<n; i++) check(ok(a[i]), name);
}
function settings(options={}) {
  const c={...defaults,...options};
  check(Object.keys(c).every(k=>Object.hasOwn(defaults,k)), 'unknown drive setting');
  check(kinds.includes(c.kind) && unit(c.rho) && unit(c.spread) && unit(c.cost) &&
        nonneg(c.rise) && c.rise>0 && nonneg(c.cap) && c.cap>0, 'drive parameters');
  check(c.kind!=='mixed' || (c.rho>=c.spread && c.rho+c.spread<=1), 'invalid two retention rates');
  return Object.freeze(c);
}
function generate(d,a) {
  check(Array.isArray(d)&&d.length>0,'need dimension');
  vec(d,d.length,unit,'deficit'); vec(a,d.length,unit,'activation');
  // Product is a provisional input law, not the definition of current strength.
  const g = d.map((x,i)=>x*a[i]);
  return {g, total:sum(g)};
}
function initial(c) {return (c.kind==='mixed'||c.kind==='twin')?[0,0]:[0];}
function advance(prev,input,c,share=.5) {
  const two=c.kind==='twin'||c.kind==='mixed';
  vec(prev,two?2:1,x=>nonneg(x)&&x<=c.cap,'drive state');
  check(nonneg(input),'input');
  const target=Math.min(c.cap,input);
  const m=sum(prev);
  check(unit(share)&&m<=c.cap+1e-10,'state mass or split fraction');
  if (c.kind==='instant') return {state:[target],m:target};
  if (c.kind==='stock') {
    const next=Math.min(c.cap,c.rho*m+input);
    return {state:[next],m:next};
  }
  // For a rise, split ONLY the increment into two anonymous components.
  // For a fall, the same fraction of each component is above target.
  // Equal retention yields identical totals even for different internal splits.
  let state;
  if (m<=target) {
    const delta=Math.min(c.rise,target-m);
    state=two?[prev[0]+share*delta,prev[1]+(1-share)*delta]:[m+delta];
  } else {
    const retained=target/m;
    state=prev.map((x,k)=>{
      const r=c.rho+(c.kind==='mixed'?(k===0?-c.spread:c.spread):0);
      return x*(retained+(1-retained)*r);
    });
  }
  return {state,m:sum(state)};
}
function settle(state,usage,c) {
  check(unit(usage),'usage');
  // Cost is an experimental switch. The baseline makes no charge per use.
  return state.map(x=>x*(1-c.cost*usage));
}
// Direction, automatic processing, resource allocation and execution are separate.
// Each opportunity is one activity, not necessarily a source of motivation.
function route(m, {weights, resource=1, threshold=0, available, auto, affinity, z=0, order=0}) {
  const n=weights.length;
  const limits=Array.isArray(threshold)?threshold:Array(n).fill(threshold);
  vec(limits,n,nonneg,'threshold');
  check(n>0 && nonneg(m) && nonneg(z) && unit(resource) &&
     Number.isSafeInteger(order) && order>=0 && order<n, 'routing input');
  vec(weights,n,nonneg,'weights');
  const open=available??Array(n).fill(true);
  const base=auto??Array(n).fill(0);
  const bias=affinity??Array(n).fill(0);
  vec(open,n,x=>typeof x==='boolean','available');
  vec(base,n,nonneg,'automatic'); vec(bias,n,x=>Number.isFinite(x)&&Math.abs(x)<=1,'affinity');
  const directed=weights.map(w=>w*m);
  const gain=bias.map(x=>1+x*(z/(1+z)));
  const claims=directed.map((q,j)=>open[j]?(q+base[j])*gain[j]:0);
  const scale=resource/Math.max(1,sum(claims));
  const effort=claims.map(x=>x*scale);
  const contribution=directed.map((q,j)=>open[j]?q*gain[j]*scale:0);
  const feasible=effort.map((x,i)=>x>0 && x>=limits[i]);
  let act=-1;
  for(let j=0;j<n;j++) {
    const i=(order+j)%n;
    if(feasible[i] && (act<0 || effort[i]>effort[act])) act=i;
  }
  // An automatic channel alone may run but cannot form a new goal.
  const goalCandidate=act>=0 && contribution[act]>0 && contribution[act]>=limits[act]?act:-1;
  const unused=Math.max(0,resource-sum(effort));
  return {directed,contribution,effort,unused,feasible,act,goalCandidate};
}
// Pressure and the proposed Z variable are model constructs. All quantities are unitless.
// No generation of Z spends pressure. Release does not itself modify pressure.
function neutral(n) {
  check(Number.isSafeInteger(n)&&n>0,'pressure dimension');
  return {levels:Array(n).fill(0), age:0, z:0};
}
function pressure(prev, {d,a,blocked,feedback,theta,synergy=0,inhibition=0,overlap=0,
    gate=.30, delay=2, k=.12, rate=.10, releaseRun=0,releaseGoal=0,releaseOverlap=0,releaseExtra=0}) {
  const {g}=generate(d,a), n=g.length;
  const relief=feedback??Array(n).fill(0), th=theta??Array(n).fill(.35);
  vec(prev.levels,n,nonneg,'pressure'); vec(blocked,n,unit,'obstruction');
  vec(relief,n,nonneg,'relief'); vec(th,n,unit,'adaptation');
  check(Number.isSafeInteger(prev.age)&&prev.age>=0&&Number.isSafeInteger(delay)&&delay>=1,
        'duration');
  check([prev.z,synergy,inhibition,overlap,gate,k,rate,releaseRun,releaseGoal,releaseOverlap,releaseExtra].every(nonneg),
        'pressure parameters');
  check(releaseOverlap<=Math.min(releaseRun,releaseGoal)&&(!releaseExtra||(releaseGoal>0&&releaseRun>0)),
        'interaction without two release paths');
  const added=g.map((x,i)=>k*x*Math.max(0,blocked[i]-th[i]));
  const levels=added.map((x,i)=>Math.max(0,prev.levels[i]+x-relief[i]));
  const raw=sum(levels);
  const effective=raw>0?Math.max(0,raw+synergy-inhibition-overlap):0;
  const age=effective>gate?prev.age+1:0;
  const born=age>=delay?rate*(effective-gate):0;
  const released=Math.min(prev.z+born,releaseRun+releaseGoal-releaseOverlap+releaseExtra);
  const z=prev.z+born-released;
  check(Number.isFinite(z),'overflow in Z');
  return {next:{levels,age,z},added,effective,born,released};
}
return {generate, settings, modes, kinds, initial, advance, settle, route, neutral, pressure};
});
