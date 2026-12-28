from p4_flash import *
import json
from multiprocessing import Pool
D=dict(V=140e3,Q=6.0,f1=.75e9,f2=1.10e9,Z1=12.,Z2=8.5,T0=1.6e-9,Twin=8e-9,jit=.5e-9)
def g(a): return a[0],run({**P,**D,**a[1]},a[2],seed=a[3],verbose=False)
jobs=[('design',{},2500,s) for s in range(4)]+[('Twin 7 ns',dict(Twin=7e-9),1500,9),('Twin 7.5 ns',dict(Twin=7.5e-9),1500,9),
 ('Tsys 300 K, 140 kV',dict(Tsys=300.),1500,9),('Tsys 300 K, 220 kV',dict(Tsys=300.,V=220e3),1500,9),('jitter 1 ns, 12 ns',dict(jit=1e-9,T0=3e-9,Twin=12e-9),1500,9),
 ('matrix error 10 %',dict(Herr=.1),1500,9),('30 % less radiated',dict(eta_tx=.28),1500,9)]
if __name__=='__main__':
    with Pool(4) as p: R=p.map(g,jobs)
    d=[r for n,r in R if n=='design']
    print('design: BER mean',np.mean([r['ber_mean'] for r in d]),'worst bit (max over 56, mean of seeds)',np.mean([r['ber_worst_bit'] for r in d]),{k:v for k,v in d[0].items() if 'ber' not in k})
    for n,r in R[4:]: print(n,'mean %.4f worst %.4f  %.3g bit/min  Es/N0 %.1f %.1f'%(r['ber_mean'],r['ber_worst_bit'],r['bits_per_min'],*r['EsN0_direct']))
    q={**P,**D}; E=d[0]['E_store_J']; print('energy per flash, all 112 charged J',28*2*sum(E),'fired J',14*sum(E))
