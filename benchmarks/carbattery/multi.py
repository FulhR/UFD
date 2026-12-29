"""Several windings burn at once: with water, with the water boiling worse than expected, and with one zone emptied. python -m benchmarks.carbattery.multi usual|hard BURNING,DRY,LIMIT ...
DRY: how many windings, from the middle out, have lost the water between them. LIMIT: kW per m2 that boiling can take (94 by the formula, 24 if it is a quarter; 0: no water anywhere)"""
import sys,numpy as np
from . import lattice as l
BASE=dict(d=.0376,al=.6e-3,skin=1e-4,H=.136,whl=896.16e3,rho=2667.,px=1.8e-3,cells=61,full=True)
DATA=dict(usual=dict(kjwh=5.8,body=.45,T0=40.),hard=dict(kjwh=6.5,body=.5,T0=45.))
def case(nm,K,dry,lim):
    k=dict(ins=.6e-3,k_ins=.09 if nm=='usual' else .15) if lim else dict(ins=1.6e-3,k_ins=.05 if nm=='usual' else .09)
    p,q,w,z=l.run(fires=tuple(range(K)),dry=tuple(range(dry)),wet=lim>0,q_max=lim*1e3 or 1.,**BASE,**DATA[nm],**k);return p[K:].max(),q[K:].max(),w
if __name__=='__main__':
    for a in sys.argv[2:]:
        K,D,Q=map(int,a.split(','));t,m,w=case(sys.argv[1],K,D,Q);print(sys.argv[1],'burning',K,'dry',D,'limit',Q,'| hottest point of the others',round(t),'mean of the hottest winding',round(m),'steam kg',round(w,2),flush=True)
