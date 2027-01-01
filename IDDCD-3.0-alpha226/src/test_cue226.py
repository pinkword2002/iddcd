"""Controlled tests of release filtering, without opening any held-out trace."""
from unittest import TestCase,main
from unittest.mock import patch

from check_cue226 import accepted,application
from cue226 import ALLOWED, Selective, filter_release, specs, EXEC, CUT, POST, MASK
from cue226_stats import action_delta
from duration226 import TAGS
from lab225 import SITE
from recovery226 import Duration226


class Cues(TestCase):
    def test_controls(self):
        sample=("related","other","duration")
        rows=[(s,.8,key,1,0) for s,key in enumerate(sample)]
        for arm in ALLOWED:
            expected=tuple(i for i,key in enumerate(sample) if accepted(arm,key))
            self.assertEqual(filter_release((0,1,2),rows,ALLOWED[arm]),expected)
            self.assertEqual(filter_release((),rows,ALLOWED[arm]),())
            self.assertEqual(filter_release((1,0),rows,ALLOWED[arm]),
                             tuple(i for i in (1,0) if i in expected))
        self.assertRaises(ValueError,accepted,"full","unknown")

    def test_must_check_candidate_membership(self):
        rows=[(15,.2,"disputed",0,0)]
        self.assertRaises(AssertionError,filter_release,(15,),rows,ALLOWED["full"])
        self.assertRaises(AssertionError,application,"full",dict(before=2,released=2,t=1),4,[])
        self.assertRaises(AssertionError,application,"full",dict(before=2,released=2,t=1),2,[])

    def test_embargo_keeps_grades(self):
        sites=list(SITE)[:3]
        book={s:(0,None,0,None) for s in sites}
        kind=dict(zip(sites,("related","other","duration"),strict=True))
        for name,mask in zip(ALLOWED,(7,5,6,4,0),strict=True):
            q=Selective()
            q.t=CUT
            q.returned["x"]=True
            q.log=bytearray(POST*4)
            q.accept=ALLOWED[name]
            with patch.object(Duration226,"evidence",
                 lambda self,s,*args,**kwargs:(.99,kind[s],int(kind[s]!="duration"),0)):
                permitted,_=q.release(book,sites,True,"adaptive226")
            self.assertEqual(sum(1<<SITE[s] for s in permitted),mask)
            self.assertEqual(MASK.unpack_from(q.log,0)[0],7)
            self.assertEqual(q.pending,{s:(CUT,k) for s,k in kind.items()})

    def test_wrong_lineage_rejected(self):
        details=[(CUT+1,i,TAGS.index(tag),0,0,.9)
                 for i,tag in enumerate(("other","duration","related"))]
        p=dict(before=7,released=6,t=CUT+1)
        self.assertEqual(application("linked",p,7,details),{1:"duration",2:"related"})
        self.assertRaises(AssertionError,application,"time",p,7,details)
        self.assertRaises(AssertionError,application,"other",p,7,details)
        self.assertRaises(AssertionError,application,"linked",dict(p,t=CUT),7,details)

    def test_interaction_sign(self):
        data=dict(arms={k:dict(values={"S":v}) for k,v in
                        dict(full=5,linked=4,other=5,time=2,none=8).items()})
        self.assertEqual(action_delta(data,"interaction"),-2)
        self.assertEqual(action_delta(data,"linked-full"),-1)
        self.assertEqual(action_delta(data,"time-none"),-6)

    def test_work_and_coverage(self):
        a=specs()
        self.assertEqual(128*EXEC,1851392)
        self.assertEqual(len({s for s,_,_ in a}),128)
        self.assertTrue(all(32661000<=s<32661128 for s,_,_ in a))
        for phase in ("SS","SL","LS","LL"):
            self.assertEqual(sum(p==phase for _,p,_ in a),32)


if __name__=="__main__":
    main()
