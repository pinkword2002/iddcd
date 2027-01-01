"""Independent shadow audit. No sampled world or experiment driver needed."""
from copy import deepcopy
from unittest import TestCase, main

import distill_check226 as audit


class ShadowChecks(TestCase):
    def test_return_counts_as_peer_for_32_days(self):
        rows = list(audit._onsets({20:(1,1), 30:(2,0), 40:(3,1), 42:(3,1),
                                   1025:(1,0), 1026:(1,1), 1058:(2,1), 1059:(3,0),
                                   1060:(1,0), 1061:(1,1), 1062:(1,0)}))
        self.assertEqual([r.t for r in rows],[1025,1058,1059,1060,1062])
        self.assertEqual(rows[1].bits,(True,False,False,True,False,True))
        self.assertEqual(rows[2].bits,(True,True,False,True,False,True))
        self.assertEqual(rows[-1].bits,(True,False,False,False,True,True))
        rows=list(audit._onsets({2:(1,1), 3:(2,0),1025:(1,0),1026:(1,1),1059:(2,1)}))
        self.assertFalse(rows[-1].bits[5])

    def test_last_return_before_expiry_and_new_receipt(self):
        for width in (144,145):
            rows=list(audit._onsets({1:(4,0),1025:(4,1),1025+width:(4,0)}))
            self.assertEqual(len(rows),1+(width==145))
        rows=list(audit._onsets({1:(0,0),2:(1,0),3:(2,0),4:(3,0),
                                637:(0,1),640:(1,1),641:(2,1),1024:(3,1),
                                2144:(3,0),2145:(0,0)}))
        self.assertEqual([r.t for r in rows],[637,641,1024,2144])

    def test_exact_split_tie_and_rejection(self):
        rows=[audit._Report(t,j,0,(j%2, j%2, 0,0,0,0),(),())
              for j,t in enumerate((20,24,28,32,36,40,641,645,649,653))]
        codes=[(15*(j%2),)*5 for j in range(10)]
        table=audit._fit(rows,codes)
        self.assertEqual(table[0],0)
        self.assertEqual(audit._predict(table,rows[0]),(.25,)*5)
        self.assertEqual(audit._predict(table,rows[1]),(.75,)*5)
        self.assertIsNone(audit._fit(rows[:-1],codes[:-1])[0])
        self.assertIsNone(audit._fit(rows[1:],codes[1:])[0])
        bad=audit._fit(rows,codes[:6]+codes[6:][::-1])
        self.assertIsNone(bad[0])
        self.assertEqual(audit._predict(bad,rows[0]),(.5,)*5)
        self.assertEqual(audit._predict(audit._fit([],[]),rows[0]),(.5,)*5)

    def test_sham_preserves_whole_vectors_and_cut(self):
        t=(96,100,104,128,129,140,147,512,641,645,649,653,657)
        rows=[audit._Report(a,0,0,(),(),()) for a in t]
        codes=[(i,1,1,1,0) for i in range(len(t))]
        expected=[2,3,0,1,6,4,5,7,12,8,9,10,11]
        self.assertEqual(audit._permuted(rows,codes),[codes[k] for k in expected])

    def test_proxy_cutoff_and_adoption_threshold(self):
        rows=[audit._Report(650+20*j,j,0,(),(.5,)*5,()) for j in range(8)]
        book={r.t+k:(r.site,int(k<9)) for r in rows for k in (0,8,10)}
        p=(15,15,0,0,0)
        table=(None,(p,p),p)
        self.assertTrue(audit._grant(rows,table,book))
        self.assertFalse(audit._grant(rows[:-1],table,book))
        item=rows[0]._replace(t=1022)
        self.assertEqual(list(audit._proxy(item,{1023:(0,2),1024:(0,0)})),
                         [(0,1),(1,0),(2,0),(3,0),(4,0)])
        self.assertEqual(list(audit._proxy(item,{1023:(0,2),1025:(0,0)})),[(0,1)])
        self.assertEqual(list(audit._proxy(rows[0],{794:(0,1)})),[(i,1) for i in range(5)])
        self.assertEqual(list(audit._proxy(rows[0],{795:(0,1)})),[])

    def test_complete_audit_and_tampering(self):
        visits=[(10,0,0),(100,1,0),(1024,0,1),(1025,1,1)]
        days=[((),(),[0]*20) for _ in range(2240)]
        days[1023][2][0]=1
        for date in range(1025,1033):
            days[date-1][2][1]=1
        n=[.9916434416555461,.7961389795870457,.5349147475599954,
           .35619521895877804,.21369001030068832]
        teach=[.96875,.75,.5625,.4375,.3125]
        q=[15,11,8,7,5]
        lesson=dict(t=1024,site=0,native=n,code=q)
        trial=dict(t=1025,site=1,old=0,truth=[1,0,0,0,0],N=n,T=teach,A=n)
        # The only lesson came in the validation interval. No refitting.
        for tag in "MSR":
            trial[tag]=[.5]*5
        record=dict(training=[lesson],test=[trial],rule=None,sham_rule=None,adopt=False)
        self.assertTrue(audit.check(visits,record,days))
        for col in ("truth","M","R","S","A","T","N"):
            tampered=deepcopy(record)
            tampered["test"][0][col][0]=0
            self.assertRaises(ValueError,audit.check,visits,tampered,days)
        for change in (dict(adopt=True),dict(rule=0),dict(test=[]),dict(training=[lesson,lesson])):
            self.assertRaises(ValueError,audit.check,visits,dict(record,**change),days)
        self.assertRaises(ValueError,audit.check,visits+[visits[-1]],record,days)
        tampered=deepcopy(record)
        tampered["training"][0]["code"][3]=8
        self.assertRaises(ValueError,audit.check,visits,tampered,days)
        days[9][2][0]=3
        self.assertRaises(ValueError,audit.check,visits,record,days)


if __name__=="__main__":
    main()
