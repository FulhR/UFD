"""Problem 3: soft pad on a rigid table carried by a stress-free silicon flexure pair; the spring is the silicon,
not the rubber.  Differential capacitor reads the table; an identical unloaded twin below is subtracted.
Monte Carlo over units: calibration at 25 C, zero, 1 K drift, 20 forces x 25 points."""
import numpy as np, sys
e0=8.854e-12
P=dict(t=150e-6,w=2.5e-3,L=22e-3,n=8,E=169e9,   # flexure: 2 planes x 4 pinwheel arms, <110> silicon
 d=150e-6,x0=-45e-6,A=9.0e-4,Cp=2e-12,          # capacitor gap, rest offset of moving plate, area per side, guarded stray per side
 sC=0.1e-15,nav=4,                              # noise per capacitance reading (20/s data), readings averaged (0.2 s at 20/s)
 beta=-6.4e-5,dbeta=1.5e-6,sTherm=0.05,sTn=0.005,  # stiffness tempco, its uncertainty after correction, thermometer error (K)
 drift=1.0,asym=50e-6,alpha=3.25e-6,grad=0.03,Lg=10e-3,twin=0.15,  # thermal zero drift; twin leaves this fraction
 hyst=2e-5,cal=5e-6,joint=0.3e-9,               # flexure+joint hysteresis, reference masses, random joint relaxation (m, rms)
 ecc=0.2e-3,H=12e-3,Klat=6e6,                   # electrode centroid error, distance of flexure planes, in-plane stiffness of one plane
 mv=7e-3,avib=3e-4,vtwin=0.03,Fair=5e-8,Fhum=1e-7,   # moving mass, residual vibration in 0.2 s, air currents, humidity (N)
 h_rubber=0.02,bypass=0.0,                      # rubber hysteresis; share of force that leaves the table (0: open 0.5 mm moat)
 units=600,Trange=(15.,35.))
F20=np.linspace(5,100,20)*1e-3; g=np.linspace(-7.5e-3,7.5e-3,5)
PX,PY=[a.ravel() for a in np.meshgrid(g,g)]
def k0(p): return p['n']*p['E']*p['w']*p['t']**3/p['L']**3
def sim(p,seed=2,off=()):
    q=dict(p); [q.__setitem__(o,0.) for o in off]; p=q
    rng=np.random.default_rng(seed); k25=k0(p); out=[]
    def caps(x):      # x = position of moving plate from the middle
        return e0*p['A']/(p['d']-x)+p['Cp'], e0*p['A']/(p['d']+x)+p['Cp']
    def ratio(x,nav):
        a,b=caps(x); s=p['sC']/np.sqrt(nav); a=a+s*rng.standard_normal(np.shape(x)); b=b+s*rng.standard_normal(np.shape(x)); return (a-b)/(a+b)
    for u in range(p['units']):
        beta=p['beta']+p['dbeta']*rng.standard_normal(); exy=p['ecc']*rng.standard_normal(2); tb=p['sTherm']*rng.standard_normal()
        krot=2*p['Klat']*(p['H']/2)**2
        def pos(F,px,py,T,dz):   # static equilibrium; dz thermal shift of the plate
            return p['x0']+F*(1/(k25*(1+beta*(T-25)))+(px*exy[0]+py*exy[1])/krot)+dz
        # calibration at 25 C, centre, 11 masses, 10 repeats, twin is read too
        Fc=np.linspace(0,0.102,11); Ft=Fc*(1+p['cal']*rng.standard_normal(11))
        r=np.mean([ratio(pos(Ft,0,0,25.,0),p['nav']) for _ in range(10)],0); r2=np.mean([ratio(p['x0'],p['nav']) for _ in range(10)])
        c=np.polyfit(r,Fc,5)     # force scale at 25 C
        # field use: random room temperature; zero, then 1 K drift, then reading
        T=rng.uniform(*p['Trange'],25); s=rng.choice([-1,1],25)*p['drift']; Tz=np.clip(T-s,10,40)
        F=F20[:,None]*np.ones(25)
        def th(shape): return p['asym']*rng.standard_normal()*p['alpha'],p['grad']*p['Lg']*p['alpha']*rng.standard_normal(shape)
        a,b=th(25); common=a*s+b*p['drift']; a1,b1=th(25); a2,b2=th(25)
        dz1=common+p['twin']*(a1*s+b1); dz2=common+p['twin']*(a2*s+b2)
        vib=p['mv']*p['avib']; v=vib*rng.standard_normal((20,25)); 
        extra=v*(1+p['vtwin']*rng.standard_normal())+(p['Fair']*rng.standard_normal((20,25))+p['Fhum']*rng.standard_normal(25))
        hy=1+p['hyst']*rng.uniform(-1,1,(20,25))
        rub=1-p['bypass']*(1+p['h_rubber']*rng.uniform(-1,1,(20,25)))
        ju=p['joint']*rng.standard_normal((20,25))
        def lin(r,Tr):           # evaluation: scale of 25 C, then temperature law of silicon with the unit's own thermometer
            return np.polyval(c,r)*(1+p['beta']*(Tr-25))
        Tm=T+tb+p['sTn']*rng.standard_normal((20,25)); Tzm=Tz+tb
        zero1=lin(ratio(pos(0*PX,PX,PY,Tz,0),p['nav']),Tzm); zero2=lin(ratio(p['x0']+0*PX,p['nav']),Tzm)
        m1=lin(ratio(pos(F*hy*rub+extra,PX,PY,T,dz1)+ju,p['nav']),Tm)
        m2=lin(ratio(p['x0']+v/k25+dz2+0*F,p['nav']),Tm)
        out.append((m1-zero1)-(m2-zero2)-F)
    e=np.array(out)*1e3; mae=np.abs(e).mean((1,2))
    return dict(k=k25,MAE=mae.mean(),p95_unit=np.quantile(mae,.95),by_force=np.abs(e).mean((0,2)),worst_point=np.abs(e).mean((0,1)).max())
def pad(F,E,h,R=5e-3,nu=.49):  # indentation of a bonded layer by a rigid ball (Dimitriadis, nu=0.5)
    lo,hi=0,5e-3
    for _ in range(80):
        d=(lo+hi)/2; X=np.sqrt(R*d)/h; f=4/3*E/(1-nu**2)*np.sqrt(R)*d**1.5*(1+1.133*X+1.283*X**2+.769*X**3+.0975*X**4)
        lo,hi=(d,hi) if f<F else (lo,d)
    return d
if __name__=='__main__':
    print('pad yields at 100 mN, mm: E=50 kPa h=8 mm',pad(.1,50e3,8e-3)*1e3,' h=6 mm',pad(.1,50e3,6e-3)*1e3)
    r=sim(P); print({k:(np.round(v,5) if np.ndim(v) else float('%.5g'%v)) for k,v in r.items()})
    print('--- error if one cause is removed'); 
    for o in ('sC','dbeta','sTherm','asym','grad','hyst','cal','joint','ecc','avib','Fair','Fhum'): print(o,round(sim(P,off=(o,))['MAE'],6))
    print('--- only listed items'); 
    print('sweep t,d'); 
    for t in(80e-6,100e-6,120e-6,150e-6,200e-6):
        for d in (.1e-3,.15e-3,.25e-3,.4e-3):
            k=k0({**P,'t':t}); x=.1/k
            if x/2>.42*d: continue
            q={**P,'t':t,'d':d,'x0':-x/2,'units':200}; print(t,d,round(k),round(sim(q)['MAE'],6))
