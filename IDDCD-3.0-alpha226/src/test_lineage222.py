from unittest import TestCase,main

from lineage222 import ChildNetwork
from test_network222 import rule,experience,x


class Scope(TestCase):
    def test_origin_filter(self):
        g=ChildNetwork("adaptive222")
        g._add(0,1,1,rule(0,5),"external")
        g._add(0,1,1,rule(0,5)+rule(1,5),"fused",(1,3))
        g._add(0,1,1,(((0,5,1),(1,5,1)),),"differentiated",(1,))
        g._add(0,0,1,rule(1,5),"generated")
        for i in range(1,5):
            experience(g,i,x(2,2),1)
        self.assertEqual({p.uid for p in g.nodes.values() if p.live},{1,2,3,4})
        self.assertEqual({p.uid for _,p in g.eligible()},{3,4})
        g.disabled=True
        self.assertEqual({p.uid for _,p in g.eligible()},{4})


if __name__=="__main__":
    main()
