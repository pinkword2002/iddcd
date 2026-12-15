from paths import *
def frontier(m,c,q,p):
    return max(Q(0),p*m[0]-c,p*m[0]+(q-p)*m[1]-(2-p)*c)
def validate():
    checks=0
    for k,rate in product(models,(Q(0),Q(1,20),Q(1,10),Q(3,20),Q(1,5))):
        m=levels(k,rate)[1:]
        assert m[0]>=m[1]>0
        for cost in [Q(i,100) for i in (10,20,25,28,30,32,35,40,50)]:
            prev=Q(0)
            for i in range(49):
                row=(40,i,48-i,12)
                q=frontier(m,cost,Q(4,5),Q(i,60))
                assert solve(row,m,2,cost=cost)[0]==q>=prev
                prev=q
                checks+=1
    print('monotone and formula checks',checks)
    for m in models:
        v=levels(m)[1:]
        print(m,'break-even costs with 2 slots')
        for i in (6,18,42):
            p=Q(i,60)
            pc=max(v[0]*p,(v[0]*p+(Q(4,5)-p)*v[1])/(2-p))
            print(i,float(pc))
if __name__=='__main__': validate()
