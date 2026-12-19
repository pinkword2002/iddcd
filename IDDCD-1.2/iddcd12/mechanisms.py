"""Small interventions for hypotheses outside the observed four-choice task."""
from pathlib import Path
import copy,csv
import numpy as np
from .access import Workspace
from .dynamics import Person,clip,unit,orientation,mutual
from .community import Community,Design
from .study import save_csv


def shift(need, previous, upward=.18, fallback=.15):
    """Simultaneous activation. Optional adjacent effects, no rigid ladder."""
    n=unit(need,(5,)).copy()
    s=np.nan_to_num(previous['sat'][0],nan=0.)
    a=previous['act'][0]
    n[1:]+=upward*(s*a)[:-1]
    n[:-1]+=fallback*previous['pressure'][0,1:]
    return clip(n)


def dyad(role,scope='teacher_student'):
    """One synchronous event. All roles emit the same surface praise.
    Contact-specific satisfaction and dependencies are scenario inputs.
    """
    if role not in ('genuine','required','mixed','unknown'):raise ValueError(role)
    teacher=Person(1)
    pupil=Person(1)
    teacher.need[:]=[0.,.5,0.,0.,float(role in ('genuine','mixed'))]
    pupil.need[:]=[0.,0.,1.,0.,0.]
    teacher.begin(restraint=float(role=='required'),accept_action=float(role!='required'))
    pupil.begin()
    satisfied=float(role in ('genuine','mixed'))
    t=teacher.finish([0.,float(role not in ('mixed','required')),0.,0.,satisfied],experience=0.)
    s=pupil.finish([0.,0.,1.,0.,0.],experience=0.)
    pair=mutual(bool(t['act'][0,4]),bool(s['act'][0,2]),t['sat'][0,4]==1,s['sat'][0,2]==1,True,True)
    if role=='unknown':pair=None
    if scope=='teacher_school':
        pair=False if role in ('mixed','required') else None
    elif scope!='teacher_student':raise ValueError('scope')
    return dict(case=role,scope=scope,visible='praise',pair='unknown' if pair is None else int(pair),
                pressure_teacher='' if role=='unknown' else t['pressure'].sum(),
                shift_safety='' if role=='unknown' else float(shift(teacher.need[0],t)[1]))


def internal_edit(cycles=8,feedback=.35,compile_on=True):
    """A deliberately incorrect self-estimate can bias attention and future activation.
    No real satisfaction, new external feedback, or change in the need alphabet.
    """
    ws=Workspace(1,compile_on=compile_on)
    salience=.2
    belief=.9
    rows=[]
    for t in range(cycles):
        original=salience
        if t==cycles//2:belief=.2
        packet=ws.transfer([('interpretation',belief,lambda x:np.round(x,4))],
                            [[1.]],[[True]])['interpretation'][0]
        if np.isfinite(packet):
            salience+=feedback*(packet-salience)
        rows.append(dict(t=t+1,compile=int(compile_on),gain=feedback,
            belief=belief,before=original,after=salience,external_supply=0))
    return rows


def counterfactuals(out):
    save_csv(out/'relations.csv',[dyad(r,s) for r in ('genuine','required','mixed','unknown')
                                for s in ('teacher_student','teacher_school')])
    save_csv(out/'self_update.csv',internal_edit()+internal_edit(feedback=0.)+internal_edit(compile_on=False))
    # Hold a full-state copy and identical future random draws. No log read.
    a=Community(64,Design(seed=78012))
    a.run(10)
    same=copy.deepcopy(a)
    swap=copy.deepcopy(a)
    swap.context[:]=.05
    wipe=copy.deepcopy(a)
    wipe.agent.stock[:]=0.
    rows=[]
    for t in range(12):
        ref=a.advance()
        for name,w in [('same',same),('environment',swap),('stock',wipe)]:
            d=w.advance()
            rows.append(dict(t=t+1,intervention=name,
               probability_gap=np.mean(abs(ref['willing']-d['willing'])),
               different_decisions=np.sum(ref['go']!=d['go']),
               different_feedback=np.sum(ref['response']!=d['response']),
               stock_gap=np.mean(abs(ref['balance']-d['balance']))))
    save_csv(out/'state_forks.csv',rows)
    rows=[]
    for self_w,other in [(1,0),(.9,.1),(.5,.5),(.1,.9),(0,1),(None,None)]:
        rows.append(dict(self_weight=self_w,other_weight=other,state=orientation(self_w,other) or 'unknown'))
    save_csv(out/'orientations.csv',rows)
