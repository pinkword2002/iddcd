from unittest import TestCase
from matched222 import plan, POOL, VERSION, jobs, streams


def inputs(na, nb):
    return {k:dict(export=dict(format=VERSION,rules=[[i%2,[[[0,i+1,1]]]] for i in range(n)]))
            for k,n in zip(POOL,(na,nb),strict=True)}


class Recipient(TestCase):
    def test_shorter_unchanged_and_order_preserved(self):
        for x,y in ((10,7),(4,10),(5,5),(0,6),(0,0)):
            records=inputs(x,y)
            info=plan(7,records)
            self.assertEqual(plan(7,records),info)
            self.assertEqual(records,inputs(x,y))
            for i,name in enumerate(("real","sham")):
                full=info["inputs"][info["refs"]["full_"+name]]["rules"]
                eq=info["inputs"][info["refs"]["equal_"+name]]["rules"]
                self.assertEqual(len(eq),min(x,y))
                self.assertEqual(full,records[POOL[i]]["export"]["rules"])
                self.assertEqual([r for r in full if r in eq],eq)
                if len(full)==min(x,y):
                    self.assertEqual(info["refs"]["full_"+name],info["refs"]["equal_"+name])
            self.assertEqual(info["inputs"][info["refs"]["blank"]]["rules"],[])
            if x==y:
                self.assertEqual(len(info["inputs"]),1+int(x>0))

    def test_pair_independence(self):
        self.assertEqual(len({x for j in jobs() for x in j}),128)
        self.assertEqual(len({x for j in jobs() for x in streams(*j)}),128)
