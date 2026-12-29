"""Largest steady current for ten seconds from 30% charge, by the porous-electrode model, for many electrodes. Parts run side by side."""
import sys,json,itertools
from . import pulse
# silicon anode: same capacity in a much thinner coating (see cell.py), written here as an equivalent thinner layer with the same model
part,parts=int(sys.argv[1]),int(sys.argv[2])
import pybamm
base=pulse.params
def params(q,ep,en,si,scale):
    p,cp,cn=base(q=q,ep=ep,en=en,scale=scale)
    if si:   # thinner layer: thickness x s, concentration / s
        s=si;p['Negative electrode thickness [m]']*=s;cn/=s;p['Maximum concentration in negative electrode [mol.m-3]']=cn
        k=3.19*scale;p['Negative electrode exchange-current density [A.m-2]']=lambda ce,cs,csm,T:k*pybamm.sqrt(ce/1000)*2*pybamm.sqrt(pybamm.maximum(cs/csm*(1-cs/csm),1e-6))
        p['Negative particle diffusivity [m2.s-1]']=7.5e-14
    return p,cp,cn
pulse.params=params
res=[]
for n,(si,q,ep,en) in enumerate(itertools.product((0,.57),(1.4,2.,2.6,3.2,4.),(.2,.27,.34),(.27,.36))):
    if n%parts!=part: continue
    k=dict(q=q,ep=ep,en=en,si=si,scale=.5);best=0;lo,hi=3.,60.;row=None
    for _ in range(7):
        c=(lo*hi)**.5
        try: r=pulse.pulse(c,.3,**k);ok=r['end']>9.99 and r['V']-c*k['q']*1.5e-3>2.9
        except Exception as e: ok=False
        if ok: lo=c;row=r
        else: hi=c
    print(json.dumps(dict(si=si,q=q,ep=ep,en=en,C=lo,V=row and row['V'],V0=row and row['V0'],asr1=pulse.pulse(1,.5,**k)['asr'])),flush=True)
