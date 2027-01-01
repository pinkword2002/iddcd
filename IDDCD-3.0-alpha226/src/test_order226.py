"""Regression tests for verifier order. Synthetic clocks only."""
from base64 import b64encode
from unittest import TestCase, main

import check_duration226 as chk
import duration226 as lab
from duration_order226 import align, order
from recovery226 import Duration226


def example(book):
    ids = {n:s for s,n in lab.SITE.items()}
    person = Duration226()
    for day,s,prev,v in ((1,7,None,0),(2,6,None,0),(3,7,0,1),
                         (4,6,0,1),(10,7,1,0),(12,7,0,1)):
        t = lab.CUT+day
        person.observe(t,ids[s],prev,v)
        book.at(t,(t,s,prev,v))
    buf = bytearray()
    lab.forecast(person,buf)
    return list(lab.ALARM.iter_unpack(buf)),list(book.alarms(t))


def archive(rows):
    return [{"alarms":b64encode(b"".join(lab.ALARM.pack(*row) for row in rows))}]


def compare(rows,jobs):
    stored = list(lab.records(next(rows)["alarms"],lab.ALARM))
    given,rebuilt = example(chk.Reconstruction())
    if given!=stored:
        raise AssertionError("different archive")
    for x,y in zip(stored,rebuilt,strict=True):
        if (x[:11]!=y[:11] or
            not all(chk.close(a,b) for a,b in zip(x[11:],y[11:],strict=True))):
            raise AssertionError("verification failure")
    return {"counts":{"queries":len(given)}}


class Alignment(TestCase):
    def test_synthetic_reversal(self):
        real,scorer = example(chk.Reconstruction())
        self.assertEqual([v[3] for v in scorer],[7,6])
        self.assertEqual([v[3] for v in real],[6,7])
        initial = chk.Reconstruction
        _,log = align(archive(real),[(1,)],compare)
        self.assertIs(chk.Reconstruction,initial)
        self.assertEqual(log["counts"]["moved"],2)
        self.assertEqual(log["checked_predictions"],30)
        self.assertEqual(log["reconstructed_digest"],log["key_digest"])

    def test_duplicate_or_cross_time(self):
        (x,y),_ = example(chk.Reconstruction())
        self.assertRaises(AssertionError,order,[x,x],x[0])
        self.assertRaises(AssertionError,order,[x,y],x[0]+1)
        self.assertRaises(AssertionError,order,[x,(*y[:3],x[3],*y[4:])],x[0])
        self.assertRaises(AssertionError,order,[x,(*x[:3],y[3],*x[4:])],x[0])

    def test_input_is_immutable(self):
        q = chk.Reconstruction
        (x,y),_ = example(q())
        for wrong in ([x],[y,x],[x,x],[x,y,y],[(*x[:-1],x[-1]+.001),y]):
            with self.assertRaises(AssertionError):
                align(archive(wrong),[(1,)],compare)
            self.assertIs(chk.Reconstruction,q)

    def test_no_silent_drop_or_substitution(self):
        (x,y),_ = example(chk.Reconstruction())
        def pretend(rows, specs):
            list(rows)
            example(chk.Reconstruction())
            return {"counts":{"queries":2}}
        for wrong in ([x],[y,x],[x,y,y],[y,y]):
            with self.assertRaisesRegex(AssertionError,"key coverage"):
                align(archive(wrong),[(2,)],pretend)


if __name__=="__main__":
    main()
