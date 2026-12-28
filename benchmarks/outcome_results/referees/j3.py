"""Referee, problem 3: one error model for both designs. Errors in N, capacitor non-linearity handled by exact inversion."""
import numpy as np
e0=8.854e-12
DP=dict(name='P',t=.2e-3,w=3e-3,L=21.4e-3,m=.060/9.81,A=5.76e-4,g=60e-6,diff=False,alpha=2.6e-6,arm=4e-3,held=True,ecc=False)
DQ=dict(name='Q',t=.15e-3,w=2.5e-3,L=22e-3,m=7e-3,A=9e-4,g=150e-6,x0=-45e-6,diff=True,alpha=3.25e-6,arm=10e-3,held=False,ecc=True)
B=dict(sC=.1e-15,nav=4,tc=-61e-6,utc=1.5e-6,uT=.03,cal=5e-6,draft=.35e-6,moist=.1e-6,vib=3e-4,mis=.025,
 hyst=5e-6,joint=.1e-9,dTheld=.01,dTfree=.05,plume=.02e-6)   # dT: pad side minus twin after 1 K drift; plume: N per K of face minus room, changed by the ball
def kk(d): return 8*169e9*d['w']*d['t']**3/d['L']**3
def sim(d,s,n=3000,seed=1):
    s={**B,**s}; r=np.random.default_rng(seed); k=kk(d); F=np.linspace(5e-3,.1,20); sh=(n,20,25); out=0
    sc=s['sC']/np.sqrt(s['nav'])
    F=F[None,:,None]; u=lambda: r.standard_normal((n,1,1)); v=lambda: r.standard_normal(sh); z=lambda:r.standard_normal((n,1,25))
    T=r.uniform(15,35,(n,1,1)); sg=r.choice([-1,1],(n,1,1))
    if d['held']:   # inside 37 C; .3 W of electronics and 64 mW/K of shell: control is lost above about 32 C
        Tin=np.maximum(37,T+.3/.064); off=(Tin-37)+.01*(T-25); dT=s['dTheld']*u(); com=.01*sg+np.where(T+.3/.064>37,1,0)*sg; face=.7*(37-T)
    else: off=T-25; dT=s['dTfree']*u(); com=sg; face=3.
    gain=s['utc']*u()*off+B['tc']*s['uT']*u()+s['cal']*u()
    x=F/k
    # capacitor noise expressed as travel; pad and twin; zero and reading
    if d['diff']:
        def sx(xp): C1=e0*d['A']/(d['g']-xp);C2=e0*d['A']/(d['g']+xp);S=C1+C2;return np.sqrt((2*C2)**2+(2*C1)**2)/S**2*sc*d['g']
        nz=np.sqrt(sx(d['x0'])**2*3)+0; nn=np.sqrt(sx(d['x0']+x)**2)*v()+sx(d['x0'])*v()+np.sqrt(2)*sx(d['x0'])*z()
    else:
        C0=e0*d['A']/d['g']; C=e0*d['A']/(d['g']-x); D=C-C0
        nn=d['g']*np.sqrt(1/C**2+(D/C**2)**2)*sc*v()+d['g']/C0*sc*z()
    sag=d['m']*9.81
    zero=abs(s['tc'])*sag*(com*s['mis']*u()+dT)+k*d['alpha']*d['arm']/2*(dT*u()+0)+k*d['alpha']*50e-6*com*s['mis']*u()
    e=F*gain+F*s['hyst']*r.uniform(-1,1,sh)+k*s['joint']*v()+k*nn+zero+s['draft']*v()+s['moist']*v()+s['vib']*d['m']*s['mis']*v()+s['plume']*face*r.uniform(-1,1,(n,1,25))
    return np.abs(e).mean()*1e6
if __name__=='__main__':
    print('k',kk(DP),kk(DQ),'sag um',DP['m']*9.81/kk(DP)*1e6,DQ['m']*9.81/kk(DQ)*1e6)
    S={'middle':{}, "P's own losses":dict(hyst=2.2e-6,joint=0,cal=4e-6,plume=0,dTfree=.03), "Q's own losses":dict(hyst=2e-5,joint=.3e-9,draft=.05e-6,plume=0,dTfree=.03,uT=.05),
       'Q losses + draught .35':dict(hyst=2e-5,joint=.3e-9,dTfree=.03,uT=.05),'no joint':dict(joint=0),'joint .2nm':dict(joint=.2e-9),'joint .3 nm':dict(joint=.3e-9),'dTfree .1':dict(dTfree=.1),'dTfree .03':dict(dTfree=.03),
       'dTheld .03':dict(dTheld=.03),'plume 0':dict(plume=0),'plume .05':dict(plume=.05e-6),'utc 0.5ppm':dict(utc=.5e-6),'utc 3ppm':dict(utc=3e-6),'draft .1':dict(draft=.1e-6),
       'optimistic':dict(joint=0,hyst=1e-6,draft=.05e-6,plume=0,dTfree=.02,cal=3e-6),'pessimistic':dict(joint=.3e-9,hyst=2e-5,draft=1e-6,dTfree=.15,dTheld=.03,plume=.05e-6,cal=1e-5,vib=1e-3,utc=3e-6)}
    for n,s in S.items(): a,b=sim(DP,s),sim(DQ,s); print(f'{n:26s} P {a:.3f} uN  Q {b:.3f} uN  Q/P {b/a:.2f}')
