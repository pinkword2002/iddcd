"""Generate deterministic outputs. No training or participant data."""
from pathlib import Path
import json,sys,itertools
from dataclasses import asdict,replace
from model import (contrast,readout,parse,probe,move,Event,loop,State,
                   Settings,ordered_memory,sequential,bounds,additive)
from scenarios import cases

def dumps(obj):
    return json.dumps(obj,ensure_ascii=False,indent=2,sort_keys=True,allow_nan=False)+'\n'

def default(directory):
    directory=Path(directory)
    directory.mkdir(parents=True,exist_ok=True)
    def write(name,obj):
        (directory/(name+'.json')).write_text(dumps(obj),encoding='utf-8')
    config=Settings()
    initial=State()
    scripts=cases()
    write('inputs',{'state':asdict(initial),'settings':asdict(config),
         'scenes':[asdict(s) for s in scripts],
         'probe':{'d0':1,'growth':.25,'rho':.5,'additive_decay':.8,'target':'B'}})
    runs={m:loop(scripts,m) for m in ['shared','ordered','no_effect']}
    write('loop',runs)
    cross=contrast();same=contrast(source='B')
    write('seven_conditions',{'across_tasks':cross,'within_task':same})
    checks=[]
    for o,b in ((1,1),(0,1),(1,0),(0,0)):
        s=move(1,Event('A',0.,b))
        checks.append(dict(objective=o,belief=b,attainment_if_aligned=b,
                           p_objective=.6-.2*o,p_current=.6-.2*b,
                           p_shared=readout(s['end']),unknown_bounds=bounds(1,Event('A',0,None))))
    write('q25',checks)
    seqs=[]
    for toks in itertools.product(['A+','B+','A*','B*','0'],repeat=4):
        code=' '.join(toks);events=parse(code)
        d=sequential(events);z=ordered_memory(events)
        seqs.append({'events':code,'d':d,'history_index':z,'additive':additive(events),**probe(events)})
    write('four_steps',seqs)
    # Sensitivity: keep the pressure increments within [0, .5] to avoid clipping in 3 steps.
    sweep=[]
    for source in 'AB':
        for r,g,h in itertools.product([0,.25,.5,.75,1.],[0,.125,.25,.5],[.4,.8,1.]):
            data=contrast(r,g,source,h)
            sweep.append({'source':source,'rho':r,'G':g,'decay':h,
                  'expected_delta':.4*r*g,
                  **{m+'_adj':z['adjusted'] for m,z in data['contrasts'].items()},
                  'raw_additive':data['contrasts']['additive']['raw']})
    write('grid',sweep)
    # Ablation in the closed loop: only change w, eta and rho, not the environment.
    model_sweep=[]
    for w,eta,rho in itertools.product([0,.175,.35,.525,.70],[0,.15,.3,.45,.6],[0,.25,.5,.75,1.]):
        settings=replace(config,effect=(w,0.),eta=eta,rho=rho)
        l1=loop(scripts,'shared',settings)
        l2=loop(scripts,'ordered',settings)
        l0=loop(scripts,'no_effect',settings)
        model_sweep.append(dict(w=w,eta=eta,rho=rho,
            choices=[z["action"] for z in l1],
            decisions_diff_ordered=sum(a['action']!=b['action'] for a,b in zip(l1,l2)),
            decisions_diff_off=sum(a['action']!=b['action'] for a,b in zip(l1,l0)),
            max_delta_ordered=max(abs(a['start']-b['start']) for a,b in zip(l1,l2)),
            last_stock=l1[-1]['end']))
    write('loop_grid',model_sweep)
    summary={
        'input_kind':'synthetic, deterministic, no participant data',
        'n_four_steps':len(seqs),'n_sweep':len(sweep),'n_loop_sweep':len(model_sweep),
        'n_grid_control_violations':sum(abs(s['additive_adj'])>1e-12 or
             abs(s['shared_adj']-s['expected_delta'])>1e-12 for s in sweep),
        'n_actions_diff_off_default':sum(x['action']!=y['action'] for x,y in zip(runs['shared'],runs['no_effect'])),
        'n_actions_diff_ordered_default':sum(x['action']!=y['action'] for x,y in zip(runs['shared'],runs['ordered'])),
        'n_grid_any_action_diff_ordered':sum(r['decisions_diff_ordered']>0 for r in model_sweep),
        'n_grid_any_action_diff_off':sum(r['decisions_diff_off']>0 for r in model_sweep),
        'max_grid_stock_diff_ordered':max(r['max_delta_ordered'] for r in model_sweep),
        'max_abs_four_step_difference':max(abs(r['history_index']-r['d']) for r in seqs),
        'n_four_step_different_from_unordered':sum(abs(r['shared']-r['unordered'])>1e-12 for r in seqs),
        'n_four_step_different_from_local':sum(abs(r['shared']-r['local'])>1e-12 for r in seqs),
        'contrasts':cross['contrasts']}
    write('summary',summary)
    return summary

if __name__=='__main__':
    dest=sys.argv[1] if len(sys.argv)>1 else 'rerun'
    print(dumps(default(dest)))
