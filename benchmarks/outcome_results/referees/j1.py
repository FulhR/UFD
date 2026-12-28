import numpy as np
q=86/9e-4;Cp=1500.;k=35.
# ---- P: finned channels; analytic fin + slit flow
def P(mu=8.15e-4,kw=.615,rc=4.165e6,eta=.2,sched=((25,1.8),(60,.42)),kg=1755.,tanks=2,Rc=1e-6,patchx0=.02,hf=1.):
    p,t,H,g,L,W=.2e-3,10e-6,.9e-3,.19e-3,.1,.1
    Hc=H-t; area=Hc*g/p*W; asp=g/Hc; Dh=2*g*Hc/(g+Hc)
    fRe=24*(1-1.3553*asp+1.9467*asp**2-1.7012*asp**3); Nu=8.235*(1-2.0421*asp+3.0853*asp**2-2.4765*asp**3)
    h=hf*Nu*kw/Dh; m=np.sqrt(2*h/(kg*t)); Lf=H+g/2; ef=np.tanh(m*Lf)/(m*Lf)
    # per pitch: base half foot (wet g/2.. one side) + fin
    G=h*(2*Lf*ef*1+g*1.0*.5+g*.5)/p   # one wall per pitch, both sides wet, feet and gaps
    Rb=(10e-6/16+Rc)/.5+ .5*(p/2)/35*.35   # half contact area, small constriction in plate
    R=1/G+Rb+5e-4/(3*k)               # heat from below: mean of plate to top surface
    def flow(Pe):
        lo,hi=1e-7,1e-3
        for _ in range(60):
            Q=(lo*hi)**.5;u=Q/area;v=Q/2/72e-6
            dp=2*fRe*mu*u*L/Dh**2*1.0+(2*u*u+1.5*v*v)*.5*996
            if dp*Q>eta*Pe:hi=Q
            else:lo=Q
        return Q,dp
    F=[flow(e) for _,e in sched]
    ny=100;dy=L/ny;y=(np.arange(ny)+.5)*dy;ht=((y>patchx0)&(y<patchx0+.03))*q
    T=np.full(ny,25.);Tw=T.copy();side=25.;V=100e-6-area*L;tk=np.full(tanks,25.);dt=2e-4;acc=[]
    for i in range(int(20/dt)):
        Q=F[0][0];ta=Q/W;ti=tk[-1];qq=(T-Tw)/R
        up=np.r_[ti,Tw[:-1]];Tw=Tw+dt*(qq-ta*rc*(Tw-up)/dy)/(rc*area/W)
        Tq=np.r_[T[0],T,T[-1]];T=T+dt*((ht-qq)/Cp+k/3e6*(Tq[2:]-2*T+Tq[:-2])/dy**2)
        out=.3*Tw[-1]+.7*ti+sched[0][1]/(rc*Q)
        prev=out
        n=tk.copy()
        for j in range(tanks):n[j]+=dt*Q/(V/tanks)*(prev-tk[j]);prev=tk[j]
        tk=n
        if i*dt>=10:acc.append((np.interp(patchx0+.015,y,T),ti))
    a=np.mean(acc,0);return dict(T=round(a[0],2),bath=round(a[1],2),R=R,Q=F[0][0]*1e6,dp=F[0][1],h=h,ef=ef)
print('P',P())
for n,d in {'task water':dict(mu=5.45e-4,kw=.64,rc=4.138e6),'1 tank':dict(tanks=1),'3 tanks':dict(tanks=3),'eta .12':dict(eta=.12),'eta .08':dict(eta=.08),'foil k 1000':dict(kg=1000.),'contact 1e-5':dict(Rc=1e-5),'contact 5e-5':dict(Rc=5e-5),'far pos':dict(patchx0=.05),'h/2':dict(hf=.5),'const1W':dict(sched=((60,1.),))}.items():print(n,P(**d))
# ---- Q: cold pot, own 2-D
def Qd(ms=1.6e-3,mw=2.13e-3,off=1.5e-3,hin=36000.,hg=21000.,td=1.5,leak=.03e-6,ton=8.8,Hs=None,UA=.018,cpf=.72,shell=.5,Rf=3.3e-3,Rl=4.2e-3,Rg=9e-3,Pp=.27,dx=.5e-3,Lt=.05,T0=25.,ramp=.3,miss=False):
    n=int(Lt/dx);x=(np.arange(n)+.5)*dx-Lt/2;X,Y=np.meshgrid(x,x);ht=((abs(X)<.015)&(abs(Y)<.015))*q
    r=np.hypot(X-off,Y);s=lambda a:np.clip((a-r)/dx+.5,0,1);ci=s(Rf);cw=s(Rl)-ci;cg=s(Rg)-s(Rl);co=1-s(Rg)
    T=np.full((n,n),T0);Tb=T.copy();Tp=T0;Tg=T0;d=0.;dt=dx*dx/(k/3e6)*.2;acc=[];c=n//2;E=0
    H=lambda x_:321e3/(1+.71*x_) if Hs is None else Hs
    for i in range(int(20/dt)):
        t=i*dt;dT=np.maximum(T-Tb,.01);qo=1240*(dT/50)**(1/3)*(T-Tb)+1e4*np.maximum(T-105,0)
        if t<ton:qs=qo;Tb+=qo*dt/41400
        else:
            f=min(1,(t-ton)/ramp+.05)**.67
            qi=hin*f*(T-Tp);qg=hg*f*(T-Tg);qs=ci*qi+cg*qg+co*qo;Tb+=co*qo*dt/41400
            w=d*ms/(mw+d*ms);C=(mw+d*ms)*4180*(1-cpf*w)+(1-d)*ms*1700+shell
            dn=d+(1-d)*dt/td;dH=ms*(dn*H(dn*ms/mw)-d*H(d*ms/mw));d=dn;Qp=(ci*qi).sum()*dx*dx;E+=Qp*dt
            Tp+=((Qp+UA*(T0+5-Tp)+leak*4.0e6*(T0+8-Tp)+Pp)*dt-dH)/C
            Tg+=((cg*qg).sum()*dx*dx+.08+.5*(co*qo).sum()*dx*dx)*dt/(414*.5)
        Tq=np.pad(T,1,mode='edge');T=T+dt*((ht-qs)/Cp+k/3e6*(Tq[2:,1:-1]+Tq[:-2,1:-1]+Tq[1:-1,2:]+Tq[1:-1,:-2]-4*T)/dx**2)
        if t>=10:acc.append(T[c-1:c+1,c-1:c+1].mean())
    return dict(T=round(np.mean(acc)+q*5e-4/(3*k),2),Tpot=round(Tp,1),Tguard=round(Tg,1),E=round(E),Tmax=round(T.max(),1))
print('ref',Qd(ton=99));print('Q',Qd(),flush=True)
for n,d in {'exact':dict(off=0.),'off2.5':dict(off=2.5e-3),'off4':dict(off=4e-3),'hin/2':dict(hin=18000.),'hg/2':dict(hg=10500.),'both/2':dict(hin=18000.,hg=10500.),'td3':dict(td=3.),'td5':dict(td=5.),'leak x10':dict(leak=.3e-6),'salt1.2':dict(ms=1.2e-3),'ton 10':dict(ton=10.),'pessimistic':dict(off=2.5e-3,hin=18000.,hg=12000.,td=3.,leak=.1e-6,ms=1.4e-3,ton=9.3),'no salt':dict(ms=1e-7),}.items():print(n,Qd(**d),flush=True)
