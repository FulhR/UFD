"""Problem 1: finned suction channel with folded graphite foil. Reads p1_cell.py. Usage: python3 p1_final.py [opt]"""
import numpy as np, sys
from p1_cell import cell
P=86.; q=P/9e-4; W=.1; KNO3=345. # J/g absorbed on dissolution (34.9 kJ/mol)
F={10:(1950,2130),17:(1850,2100)}
def design(p,tf,H,Afin=.1*.1,L=.1,width=.1,mu=8.15e-4,kw=.615,rc=4.165e6,rho=996.,eta=.20,sched=((25.,1.8),(60.,.42)),
           mfix=1.45,derate=.9,tb=10e-6,Rc=1e-6,kap=2.,ntank=3,Vres=None,mlim=3.,use_salt=False,nx=11,nz=26,trace=False):
    k,d=F[tf]
    mfin=d*tf*1e-6*(H/p+1)*Afin*1e3; mlm=6400*tb*.5*Afin*1e3
    salt=mlim-mfix-mfin-mlm
    if salt<0: return dict(T=99.-salt*10)
    spare=salt; salt=salt if use_salt else 0.
    c=cell(p,tf*1e-6,H,kg=k*derate,tb=tb,Rc=Rc,mu=mu,rc=rc,kw=kw,nx=nx,nz=nz)
    def dp(Q):
        u=Q/(c['area']*width); vd=Q/2/(6e-3*12e-3)
        return Q*L/(c['G']*width)+kap*.5*rho*u*u+1.5*.5*rho*vd*vd
    def flow(Pel):
        lo,hi=1e-7,1e-3
        for _ in range(60):
            Q=(lo*hi)**.5
            if dp(Q)*Q>eta*Pel: hi=Q
            else: lo=Q
        return Q
    fl=[(te,Pe,flow(Pe)) for te,Pe in sched]
    # transient: channel water (1 cell) + ntank tanks in series, salt absorbs its heat evenly during the first 8 s in tank 1
    Vch=c['area']*width*L; V=(100e-6-Vch)/ntank
    T=np.full(ntank,25.); Tch=25.; dt=.005; hist=[]; t=0.
    heat=0.
    while t<60:
        for te,Pe,Q in fl:
            if t<te: break
        Tin=T[-1]
        # plate/fin lag: 1500 J/m2K*R ; water in channel responds within transit time
        lag=1-np.exp(-t/(1500*c['R']+.1/2*c['area']*width/Q))
        rise_c=q*.015/(rc*Q/width)*lag
        Tp=Tin+rise_c+q*c['R']*lag
        Tout=Tch+Pe/(rc*Q)
        sink=salt*KNO3/8*(t<8)
        dT=np.empty(ntank); prev=Tout
        for i in range(ntank): dT[i]=Q/V*(prev-T[i]); prev=T[i]
        dT[0]-=sink/(rc*V)
        Tch+=dt*(Q*(Tin-Tch)+P/rc)/Vch
        T+=dt*dT; t+=dt; hist.append((t,Tp,Tin,rise_c))
    h=np.array(hist); m=(h[:,0]>10)&(h[:,0]<=20)
    r=dict(T=h[m,1].mean(),Tin=h[m,2].mean(),rise=h[m,3].mean(),film=q*c['R'],T60=h[-1,1],Tmax=h[:,1].max(),R=c['R'],Rtop=c['Rtop'],Q1=fl[0][2],dp1=dp(fl[0][2]),u1=fl[0][2]/c['area']/width,
           Q2=fl[1][2] if len(fl)>1 else 0,mfin=mfin,mlm=mlm,spare=spare-salt,salt=salt,mtot=mfix+mfin+mlm+salt)
    if trace: r['trace']=[(s,round(float(h[int(s/.005)-1,1]),2)) for s in (1,2,5,10,15,20,30,60)]
    return r
show=lambda r:{k:(float('%.5g'%v) if not isinstance(v,list) else v) for k,v in r.items()}
B=dict(p=.20e-3,tf=10,H=.9e-3)
if __name__=='__main__':
    if len(sys.argv)>1:
        res=[]
        for tf in F:
            for p in np.arange(.15,.36,.02):
                for H in np.arange(.4,1.8,.1):
                    res.append((design(p*1e-3,tf,H*1e-3,nx=7,nz=18)['T'],tf,round(p,3),round(H,2)))
        res.sort(); print(res[:8]); print([r for r in res if r[1]==17][:3])
    print('BASE',show(design(**B,trace=True)))
    V={'water data of the task':dict(mu=5.445e-4,kw=.64,rc=4.138e6),'steady 1 W':dict(sched=((60.,1.),)),'well mixed tank':dict(ntank=1),
       'pump chain 12 %':dict(eta=.12),'graphite k x0.7':dict(derate=.63),'contact 3x':dict(Rc=5e-6),'fine grid':dict(nx=16,nz=36),
       'motor +0.2 g, fins 0.8 mm':dict(mfix=1.65,H=.72e-3),'KNO3 with the spare mass':dict(use_salt=True)}
    for n,v in V.items(): print(n,show(design(**{**B,**v})))
    print('patch wholly >=20 mm from edge: fins on 66x66 mm',show(design(.21e-3,10,1.9e-3,Afin=.066**2,L=.066,width=.066)))
