'use strict';
// One account per (edge, context). Only paid windows can be enumerated. The
// quote is a pure proposal from the pre-batch state, including for missed cues.
const {check,keys,list,nat,period,name,clip}=require('./config.cjs');
const org=require('./organization.cjs');
const {book}=require('./programs.cjs');

const matches=(edge,context)=>r=>r.edge===edge&&r.context===context;
const changed=(a,b)=>a.ids.length!==b.ids.length||a.ids.some((v,i)=>v!==b.ids[i]);

function lossCounts(accounts,need){
  const counts={first:0,recent:0};
  for(const a of accounts)if(a.need===need)for(const side of a.exhausted)counts[side]++;
  return counts;
}
function preference(o,prior,cfg){
  // A constant intervenes only on the timing decision. Both groups keep
  // identical learning rules and the same choice of starting side.
  if(cfg.timingWeight!==null)return cfg.timingWeight;
  const p=(1-o.mix)*o.slow+o.mix*o.fast;
  return clip(p+cfg.failureGain*(prior.first-prior.recent)/(2+prior.first+prior.recent));
}
function inventory(skills,cfg,view,rejected){
  const {programs}=book(skills,cfg,view.ids);
  const skip=new Set(rejected);
  return {total:programs.length,left:programs.reduce((n,x)=>n+Number(!skip.has(x.key)),0)};
}

// Keep the catalogue prefix fixed through a dynamic search, including across
// delayed receipts and learning on other paths. Use no new target information.
function decide(s,cfg,a,r,remaining){
  const view=a.view;
  const {count,side,origin}=view;
  const {total,left}=inventory(s.skills,cfg,view,r?.rejected);
  const recent=preference(origin,a.prior,cfg);
  const other=side==='first'?recent:1-recent;
  const slots=remaining-cfg.switchCost-1; // reserve one verification
  const deficit=Math.max(0,left+total-slots);
  const stats={total,left,other,slots,deficit};
  const stay={view,stats,reason:'continue'};
  if(count<=cfg.slots)return left?stay:{...stay,reason:'depleted'};
  // Unvisited side size is unknown. Proxy it with this paid window's size.
  // Never budget-switch back and forth. On depletion, a return is useful
  // only if a previously paid window has untried functions.
  const early=cfg.timing==='budget'&&!a.switches&&left<total&&left<=other*deficit;
  if(left&&!early)return stay;
  if(slots<1)return left?stay:{...stay,reason:'insufficient'};
  const next=org.toggled(side);
  const alternate={count,origin,side:next,ids:org.slice(s.skills,next,count,cfg)};
  if(a.switches&&!inventory(s.skills,cfg,alternate,r?.rejected).left)
    return {...stay,reason:'depleted'};
  return {view:alternate,stats,reason:left?'reserve':'exhaust'};
}

function quote(s,cfg,need,edge,context){
  const same=matches(edge,context);
  const a=s.accounts.find(same),r=s.discovery.find(same);
  const remaining=cfg.budget-(a?.spent??0);
  const dynamic=cfg.timing!=='fixed';
  let view,reason,stats=null;
  if(dynamic&&a&&!r?.focus){
    ({view,reason,stats}=decide(s,cfg,a,r,remaining));
  }else{
    view=org.view(s,cfg,need,r);
    reason=r?.focus?(r.focus.accepted?'direct':'verify'):!a?'open':
      changed(a.view,view)?'periodic':'continue';
  }
  const swap=!!a&&view.side!=='direct'&&changed(a.view,view);
  const fee=!a?1:swap?cfg.switchCost:0;
  const minimum=dynamic&&!r?.focus?2:1;
  if(reason!=='depleted'&&remaining-fee<minimum)reason='insufficient';
  const allowed=reason!=='depleted'&&reason!=='insufficient';
  return {edge,context,remaining,allowed,reason,view:allowed?view:null,stats,
    swap:allowed&&swap,fee:allowed?fee:0,charge:allowed?fee+1:0};
}

function settle(s,c,events){
  let accounts=s.accounts;
  const charges=[];
  if(c.discovery.budget!==null)for(const cue of events)if(cue.type==='cue'){
    const {edge,context}=cue;
    const need=c.edges.find(e=>e.id===edge).need;
    const q=quote(s,c.discovery,need,edge,context);
    charges.push(q);
    if(!q.allowed)continue;
    if(accounts===s.accounts)accounts=accounts.slice();
    const i=accounts.findIndex(matches(edge,context));
    const a=accounts[i]??{edge,context,need,spent:0,opportunities:0,switches:0,
      prior:lossCounts(s.accounts,need),exhausted:[]};
    accounts[i<0?accounts.length:i]={...a,spent:a.spent+q.charge,
      opportunities:a.opportunities+1,switches:a.switches+Number(q.swap),
      view:q.view.side==='direct'?a.view:q.view};
  }
  return {charges,accounts};
}

// Called *only* on a non-stale negative receipt. Coverage refers to rejected
// function keys, including those shared with another window, never mere time.
function exhausted(accounts,skills,cfg,r,view){
  if(view.count<=cfg.slots)return null;
  const i=accounts.findIndex(matches(r.edge,r.context)),a=accounts[i];
  // A shared function rejected on one side can finish the other as well.
  const paid=a.switches?[view.side,org.toggled(view.side)]:[view.side];
  const sides=paid.filter(side=>{
    if(a.exhausted.includes(side))return false;
    const ids=org.slice(skills,side,view.count,cfg);
    return !inventory(skills,cfg,{ids},r.rejected).left;
  });
  if(!sides.length)return null;
  const next=accounts.slice();
  next[i]={...a,exhausted:a.exhausted.concat(sides)};
  return {accounts:next,sides};
}

function validate(s,c){
  const cfg=c.discovery;
  const seen=new Set();
  list(s.accounts,a=>{
    keys(a,['edge','context','need','spent','opportunities','switches','prior','exhausted','view'],'account fields',true);
    const id=JSON.stringify([a.edge,a.context]);
    check(cfg.budget!==null&&!seen.has(id)&&name(a.context)&&c.edges.some(e=>
      e.discover&&e.id===a.edge&&e.need===a.need),'budget identity');
    seen.add(id);
    check(period(a.opportunities)&&a.opportunities<=s.t+1&&nat(a.switches)&&a.switches<a.opportunities
      &&nat(a.spent)&&a.spent<=cfg.budget&&a.spent===1+a.opportunities+cfg.switchCost*a.switches,'budget ledger');
    org.validateView(a.view,s.skills,cfg,[],false,s.organization[a.need].evidence);
    keys(a.prior,['first','recent'],'prior counts',true);
    const all=lossCounts(s.accounts,a.need);
    for(const k of ['first','recent'])check(nat(a.prior[k])&&a.prior[k]<=all[k]-Number(a.exhausted.includes(k)),'prior losses');
    list(a.exhausted,k=>['first','recent'].includes(k),'loss sides');
    check(new Set(a.exhausted).size===a.exhausted.length,'duplicate loss');
    const r=s.discovery.find(matches(a.edge,a.context));
    if(cfg.timing==='fixed')check(!a.exhausted.length,'fixed losses');
    else{
      check(a.view.side===(a.switches%2?org.toggled(a.view.origin.start):a.view.origin.start),'switch parity');
      if(a.exhausted.length){
        check(a.view.count>cfg.slots&&a.exhausted.every(k=>k===a.view.side||a.switches>0),'unpaid loss');
        const required=new Set();
        for(const side of a.exhausted){
          const ids=org.slice(s.skills,side,a.view.count,cfg);
          for(const {key} of book(s.skills,cfg,ids).programs)required.add(key);
        }
        check(r?.misses>=required.size,'unearned loss');
      }
    }
    return true;
  },'accounts');
  // Includes missing receipts and blocked actions, absent from the graph ledger.
  check(nat(s.paidCues)&&s.paidCues===s.accounts.reduce((n,a)=>n+a.opportunities,0),'paid cue count');
  if(cfg.budget===null)return;
  if(c.edges.every(e=>e.discover||e.need===null))check(s.paidCues>=s.attempts,'unpaid attempts');
  const counts=new Map();
  function claim(edge,context,n){
    const k=JSON.stringify([edge,context]);
    counts.set(k,(counts.get(k)??0)+n);
  }
  for(const r of s.discovery)claim(r.edge,r.context,r.observed);
  if(s.pending?.trial)claim(s.pending.id,s.pending.trial.context,1);
  for(const {event:e} of s.queue)if(e.type==='outcome'&&e.trial)claim(e.id,e.trial.context,1);
  for(const a of s.accounts){
    const key=JSON.stringify([a.edge,a.context]);
    check((counts.get(key)??0)<=a.opportunities,'unpaid trials');
    counts.delete(key);
  }
  check(!counts.size,'missing account');
}
module.exports={quote,settle,exhausted,validate};
