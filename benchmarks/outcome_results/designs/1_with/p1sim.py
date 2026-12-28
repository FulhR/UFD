"""Cold pot that goes to the centre of the heated patch. Plate: 2-D in-plane finite volumes, 1 mm cells, lumped in thickness
(+ q t/2k for the mean of the thickness when the heat enters by the lower face). Pot: mass of salt, water and heat balance."""
import numpy as np
k,Cv,tp=35.,3.0e6,5e-4; q0=86/9e-4
def pw(T): # water-like props
    return None
def sol(x,T):
    """NH4NO3 solution, x = g salt per g water, T in C: density, cp, conductivity, viscosity (engineering fits, +-10 %)"""
    w=x/(1+x); rho=1000+430*w; cp=4180*(1-.72*w); lam=(.565+.0015*T)*(1-.30*w)
    mu=1.79e-3*np.exp(-.0335*T+.00016*T*T)*(1+.1*w+1.0*w*w)
    return rho,cp,lam,mu
def hsol(x): return 321e3/(1+.71*x)       # J/g*1e3; integral heat, fitted to 60 g in 100 g water = 27.2 K
def h_jet(V,D,f,H,x,T,der):
    rho,cp,lam,mu=sol(x,T); Re=rho*V*D/mu; Pr=mu*cp/lam; sf=np.sqrt(f); HD=H/D
    K=(1+(HD*sf/.6)**6)**-.05; G=2*sf*(1-2.2*sf)/(1+.2*(HD-6)*sf)
    return der*K*G*.5*Re**(2/3)*Pr**.42*lam/D,Re,Pr
def h_out(Tw,Tb): # reference law of the statement for still water + boiling
    d=np.maximum(Tw-Tb,.01); return 1240*(d/50)**(1/3)
BASE=dict(ms=1.55e-3,x=.65,Rf=4.5e-3,Dj=.4e-3,nj=37,Hj=1.0e-3,V=4.,Cd=.8,eta_p=.30,eta_m=.55,der=.75,t_on=7.,t_diss=1.5,off=1.5e-3,
  Uw=40.,Aw=4.5e-4,Rfoot_wall=.6e-3,leak=.03e-6,T0=25.,shell=.30e-3*1700,motor_heat=.0,Tpre=0.,out_mult=1.,hyst=0,t_ramp=.3,Rg=0.,Vg=2.,Dg=.6e-3,fg=.05,Hg=1.5e-3,mix=.5,wire=5.)
def run(P=None,trace=False,dt=None,dx=1e-3,L=.05,tend=20.):
    p=dict(BASE);p.update(P or {})
    n=int(round(L/dx)); xs=(np.arange(n)+.5)*dx-L/2; X,Y=np.meshgrid(xs,xs)
    heat=((abs(X)<.015)&(abs(Y)<.015))*q0
    r=np.hypot(X-p['off'],Y)
    # smooth coverage of foot
    cov=np.clip((p['Rf']-r)/dx+.5,0,1); wall=np.clip((p['Rf']+p['Rfoot_wall']-r)/dx+.5,0,1)-cov
    grd=np.clip((p['Rg']-r)/dx+.5,0,1)-cov-wall; grd=np.maximum(grd,0); Tg=p['T0']; Ag=max(np.pi*(p['Rg']**2-(p['Rf']+p['Rfoot_wall'])**2),0)
    T=np.full((n,n),p['T0']); Tb=np.full((n,n),p['T0']); a=k/Cv
    dt=dt or min(.2*dx*dx/a,.004)
    ms=p['ms']; mw=ms/p['x']; diss=0.; Tp=p['T0']+p['Tpre']; Af=np.pi*p['Rf']**2; f=p['nj']*np.pi/4*p['Dj']**2/Af
    Qf=p['nj']*np.pi/4*p['Dj']**2*p['V']
    acc=0;m=0;log=[];E=dict(plate=0,wall=0,leak=0,pump=0); Eel=0; c0=n//2
    ctr=lambda T:.25*(T[c0-1,c0-1]+T[c0,c0]+T[c0-1,c0]+T[c0,c0-1]) if n%2==0 else T[c0,c0]
    for i in range(int(round(tend/dt))):
        t=i*dt
        on=t>=p['t_on']
        ho=h_out(T,Tb)*p['out_mult']; qo=ho*(T-Tb)+1e4*np.maximum(T-105,0)
        if on:
            s=min(1,(t-p['t_on'])/p['t_ramp']+.05); xx=diss*ms/mw
            hj,Re,Pr=h_jet(p['V']*s,p['Dj'],f,p['Hj'],xx,Tp,p['der'])
            qj=hj*(T-Tp); hg=h_jet(p['Vg']*s,p['Dg'],p['fg'],p['Hg'],0.,Tg,p['der'])[0] if Ag else 0.; qg=hg*(T-Tg); qs=cov*qj+grd*qg+(1-cov-wall-grd)*qo; Qg=Ag*p['fg']*p['Vg']; Pg=.5*1000*p['Vg']**2/p['Cd']**2*Qg/p['eta_p']
            rho,cp,lam,mu=sol(xx,Tp); M=mw+diss*ms; C=M*cp+(1-diss)*ms*1700+p['shell']
            nd=1-(1-diss)*np.exp(-dt/p['t_diss']); dH=ms*(nd*hsol(nd*ms/mw)-diss*hsol(xx)); diss=nd
            dp=.5*rho*(p['V']*s)**2/p['Cd']**2; Ph=dp*Qf*s; Pf=Ph/p['eta_p']; Eel+=(Pf+Pg)/p['eta_m']*dt
            Qpl=(cov*qj).sum()*dx*dx; Qw=p['Uw']*p['Aw']*(p['T0']+5-Tp); Ql=p['leak']*rho*cp*(p['T0']+8-Tp)
            Tp+=((Qpl+Qw+Ql+Pf)*dt-dH)/C
            E['plate']+=Qpl*dt;E['wall']+=Qw*dt;E['leak']+=Ql*dt;E['pump']+=Pf*dt
            Tb=Tb+(1-cov-grd)*(qo*dt)/(990*4180*.01); Tg+=((grd*qg).sum()*dx*dx+Pg+((1-cov-wall-grd)*qo).sum()*dx*dx*.5)*dt/(414*p['mix'])
        else:
            qs=qo; Tb=Tb+qo*dt/(990*4180*.01); hj=0;Re=Pr=0
        Tq=np.pad(T,1,mode='edge'); lap=(Tq[2:,1:-1]+Tq[:-2,1:-1]+Tq[1:-1,2:]+Tq[1:-1,:-2]-4*T)/dx**2
        T=T+dt*(k*lap/Cv+(heat-qs)/(Cv*tp))
        if t>=10-1e-9: acc+=ctr(T);m+=1
        if trace and i%int(.5/dt)==0: log.append((round(t,2),round(ctr(T),1),round(Tp,1),round(hj),round(T.max(),1),round(diss,2)))
    num=acc/m; Tfp=-26.*p['x']   # rough freezing line, about -17 at 0.65-0.75
    o=dict(T_mean2D=num,T=num+q0*tp/(2*k),Tpot=Tp,h=hj,Tguard=Tg,hg=hg if Ag else 0,Qg=Qg*1e6 if on else 0,Pel=Eel/max(t-p['t_on'],1),Re=Re,Pr=Pr,Eel=Eel,Q=Qf*1e6,f=f,**{'E_'+a:b for a,b in E.items()},vol=(mw+ms/1.6)*1e6/1000*1.,Tedge=T.max())
    if trace:o['log']=log
    return o
if __name__=='__main__':
    ref=run(dict(t_on=99)); print('reference still water (paper says 107):',ref['T_mean2D'])
    o=run(trace=True); 
    for l in o.pop('log'): print(l)
    print({a:round(float(b),3) for a,b in o.items()})
    for nm,P in {'dx .5':None}.items(): print(nm,run(dx=.5e-3)['T'])
    for key,vals in dict(Rf=(3.5e-3,5.5e-3),x=(.5,.8,1.),V=(2.5,5.5),off=(0,2.5e-3),t_on=(6,8,8.5),ms=(1.2e-3,2e-3),der=(.5,1),leak=(0,.1e-6),Uw=(0,400),t_diss=(.7,3),out_mult=(2,4)).items():
        print(key,[(v,round(run({key:v})['T'],2)) for v in vals])
