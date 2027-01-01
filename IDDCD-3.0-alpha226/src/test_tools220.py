"""Independent numerical and archive-format tests on synthetic and development rows."""
from base64 import b64encode, b64decode
from copy import deepcopy
import json
import unittest
import zlib

import replay220 as replay
import statistics_check220 as independent
import stats220
from factors220 import contributions


class Checks(unittest.TestCase):
    def test_decoded_history_hash_is_portable(self):
        z = replay.main.trial((2204551, 'burst', 223, 64), ('adaptive220', 'rival220'))
        baseline = replay.hashed(z, 64)
        for m,x in z['ledger'].items():
            z['ledger'][m]=b64encode(zlib.compress(zlib.decompress(b64decode(x)), 0)).decode()
        x=z['arms']['adaptive220']
        raw=zlib.decompress(b64decode(x['marks']))
        x['marks']=b64encode(zlib.compress(raw,0)).decode()
        self.assertEqual(replay.hashed(z,64),baseline)
        x['marks']=b64encode(zlib.compress(bytes([raw[0]^4])+raw[1:])).decode()
        self.assertNotEqual(replay.hashed(z,64),baseline)

    def test_symmetric_bootstrap_crosscheck_and_rejection(self):
        x=[-1.,-.02,0.,1.,2.,4.]
        draws=stats220.resamples(6,403,6000)
        z=stats220.paired(x,draws,30)
        independent.assess(x,z,draws,30)
        z['interval'][0]+=.001
        with self.assertRaises(AssertionError):
            independent.assess(x,z,draws,30)

    def test_subset_and_permutation_agree(self):
        order = independent.FACTORS
        cells=[.33,.29,.35,.28,.26,.29,.27,.24]
        b=[{key:{'gap':v} for key,v in zip(order,cells)} for _ in range(5)]
        q=contributions(cells)
        for bit,name in ((1,'map'),(2,'service'),(4,'coordination')):
            self.assertAlmostEqual(independent.shares(b,'gap',bit),q[name][0])

    def test_case_reference_rejects_change(self):
        path=replay.HERE/'sample220.json'
        if not path.exists():
            self.skipTest('sample archive not built')
        x=json.loads(path.read_bytes())
        self.assertEqual(set(x['cases']),set(replay.CASES)|set(replay.REOPEN))
        case=x['cases']['tradeoff']
        y=deepcopy(x)
        y['cases']['tradeoff']['sha256']='invalid'
        with self.assertRaises(AssertionError):
            replay.regenerate('tradeoff',y)
        self.assertEqual(len(case['sha256']),64)

    def test_study_view(self):
        with self.assertRaises(ValueError):
            replay.cohort('extended','rival220')
        if not (replay.HERE/'results220.json').exists():
            self.skipTest('full study being assembled')
        for group in replay.main.PHASES:
            q=replay.cohort(group,'adaptive219')
            self.assertEqual(tuple(q['means']),replay.main.arms(group))
            for f,x in q['differences'].items():
                self.assertAlmostEqual(q['means']['adaptive220'][f]-q['means']['adaptive219'][f],x['mean'])

    def test_two_site_timeline_boundaries(self):
        info=json.loads((replay.HERE/replay.SOURCE).read_bytes())
        negative=replay.witness('stable',info)
        self.assertEqual(negative['events'],[])
        data=replay.witness('isolated',info)
        self.assertEqual(len(data['events']),1)
        e=data['events'][0]
        self.assertEqual((e['first'],e['second'],e['sites']),(1279,1291,[0,16]))
        self.assertFalse(set(e['sites']) & set(e['all_hidden_next_step']))


if __name__=='__main__':
    unittest.main()
