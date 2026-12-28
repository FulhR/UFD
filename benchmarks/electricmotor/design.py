"""The frozen design. python -m benchmarks.electricmotor.design prints it with three meshes."""
from .machine import *
X=(.110,.033,.0060,.0050,.8); V0=(.011,.0104,.0516,.0911,.9599,.4682); PP=16; OM=1953.
def D(**k): return design(k.pop("x",X+V0),k.pop('p',PP),2,om=k.pop('om',OM),h=k.pop('h',.6e-3),**k)
if __name__=='__main__':
    for h in(1e-3,.6e-3,.4e-3):
        d=D(h=h); print(h,'mass %.2f J%.1f G%.3f Lcu%.1f ed%.2f air%.2f eff%.4f'%(d['mass'],d['J'],d['G'],d['Lcu']/1e3,d['Leddy']/1e3,d['Lair']/1e3,d['eff']))
