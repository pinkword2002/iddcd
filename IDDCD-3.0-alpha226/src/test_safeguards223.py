"""Additional post-audit restrictions independent of the sealed intervention controls."""
from unittest import TestCase,main

from mind223 import Individual223
from rights223 import ALL,D,E,G
from safeguards223 import tighten223,install223,measured223
from test_rights223 import ready,BOOK,CALM,HIGH


class Safeguards(TestCase):
    def test_manual_change_can_only_lower_a_ceiling(self):
        actor=Individual223(mode="child223",teacher_steps=0)
        actor.network222,p=ready("child223")
        self.assertFalse(tighten223(actor,p.uid,ALL)&D)
        self.assertEqual(tighten223(actor,p.uid,E|D|G),E|G)
        self.assertEqual(tighten223(actor,p.uid,ALL),E|G)
        self.assertEqual(tighten223(actor,p.uid,0),0)
        self.assertNotIn(p.uid,actor.network222.nodes)

    def test_new_recipient_does_not_mix_treatments(self):
        packet=ready()[0].packet()
        for a in (Individual223(),Individual223(mode="native223",teacher_steps=0),
                  Individual223(mode="child223",teacher_steps=0)):
            with self.assertRaises(RuntimeError):
                install223(a,packet)
        a=Individual223(teacher_steps=0)
        with self.assertRaises(ValueError):
            install223(a,dict(packet,rules=packet["rules"]*2))
        self.assertEqual(install223(a,packet),1)
        self.assertFalse(a.report222()["live"])
        with self.assertRaises(RuntimeError):
            install223(a,packet)

    def test_interventions_between_windows(self):
        a=Individual223(teacher_steps=0)
        a.network222,p=ready("adaptive223")
        g=a.network222
        g.profile[p.uid].update(examples=3.,net=.6)
        self.assertTrue(a.selective223()["rules"])
        self.assertFalse(measured223(a)["rules"])
        g.prepare(5,BOOK,{},CALM,0)
        for fn in (lambda:measured223(a),lambda:tighten223(a,p.uid,E)):
            with self.assertRaises(RuntimeError):
                fn()
        for t in range(6,18):
            g.settle(t,CALM)
        self.assertTrue(measured223(a)["rules"])

    def test_expired_sleep_does_not_prove_recovery(self):
        a=Individual223(teacher_steps=0,stream=3)
        g=a.network222
        from test_network222 import x,experience,rule
        p=g._add(0,1,1,rule(0,65),"external")
        for t in range(1,9):
            g.prepare(t-1,BOOK,{},CALM,1024)
            experience(g,t,x(3),1)
        for t in range(8,56):
            g.prepare(t,BOOK,{},CALM if (t-8)%12==0 else HIGH,0)
            g.settle(t+1,CALM if (t-7)%12==0 else HIGH)
        self.assertEqual(g.profile[p.uid]["sleep"],120)
        a.t=120
        self.assertTrue(a.selective223()["rules"])
        self.assertFalse(measured223(a)["rules"])


if __name__=="__main__":
    main()
