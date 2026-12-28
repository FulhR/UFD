"""Rotor whose blades weigh their own lift. Unsteady blade-element model, batch of variants.
Lift: thin section with Wagner lag (Jones, 2 states) + added mass (Theodorsen terms), Prandtl tip loss,
momentum theory with Buhl correction, two-step dynamic inflow (Oye), rigid blade free in pitch."""
import numpy as np
rho=1025.; R=10.; A=np.pi*R*R; KT=.5*rho*A
COMP=[(0.20,0.01,0),(0.17,0.023,1.1),(0.14,0.05,2.3),(0.12,0.11,3.9),(0.10,0.23,5.0),(0.08,0.47,0.7)]
def u_of(t): return 2.5+sum(a*np.sin(2*np.pi*f*t+p) for a,f,p in COMP)
def du_of(t): return sum(a*2*np.pi*f*np.cos(2*np.pi*f*t+p) for a,f,p in COMP)
r0=1.8; NS=18
s=(1-np.cos(np.linspace(0,np.pi,NS+1)))/2*0.6+0.4*np.linspace(0,1,NS+1)
re=r0+(R-r0)*s; r=.5*(re[1:]+re[:-1]); dr=np.diff(re)
SL=2*np.pi*.95
def ind(CT,F):
    CT=np.clip(CT,-1,2.2)
    x=CT/F
    lo=.5*(1-np.sqrt(np.maximum(1-x,0)))
    hi=(18*F-20-3*np.sqrt(np.maximum(CT*(50-36*F)+12*F*(3*F-4),0)))/(36*F-50)
    return np.where(CT<.96*F,lo,hi)
def tip(N,phi): return np.clip(2/np.pi*np.arccos(np.exp(-N/2*(R-r)/(r*np.maximum(np.abs(np.sin(phi)),1e-3)))),.05,1)
def geometry(Om,CLd,N,cmin=.35,cmax=2.0,a=1/3,u=2.5,cap=None):
    """chord and twist for even induction at the design stream"""
    phi=np.arctan2(u*(1-a),Om*r)
    for _ in range(50):
        F=tip(N,phi); ap=a*(1-a)*u*u/(Om*r)**2   # swirl
        phi=np.arctan2(u*(1-a),Om*r*(1+ap))
        W2=(u*(1-a))**2+(Om*r*(1+ap))**2
        dT=.5*rho*u*u*2*np.pi*r*4*a*(1-a)*F
        c=dT/(N*.5*rho*W2*CLd*np.cos(phi))
    c=np.clip(c,cmin,cmax)
    return c,phi-CLd/SL
def run(V,dt=.02,T=600.,warm=60.,uf=u_of,duf=du_of,full=False,noise=0):
    """V: dict of arrays (nv,) or (nv,NS). keys N,Om,c,tw,ea(axis ahead of quarter chord /c, may be (nv,NS)),
    kres (N m/rad), hyst (fraction of M0), I0 (kg m2 dry), M0 (N m), cd0, Vn (m3 body), eta, fixed(bool), Kd extra damping"""
    g=lambda k,d=0.: np.asarray(V.get(k,d),float)
    c=np.atleast_2d(g('c')); nv=max(c.shape[0],*(np.atleast_1d(g(k)).shape[0] for k in V if k not in('c','tw','ea')))
    ex=lambda k,d=0.: np.broadcast_to(np.atleast_1d(g(k,d)),(nv,)).copy()
    c=np.broadcast_to(c,(nv,NS)); tw=np.broadcast_to(np.atleast_2d(g('tw')),(nv,NS))
    ea=g('ea',.1); ea=np.broadcast_to(ea if ea.ndim==2 else np.atleast_1d(ea)[:,None],(nv,NS))
    N=ex('N',3)[:,None];Om=ex('Om')[:,None];kres=ex('kres');hy=ex('hyst');I0=ex('I0');M0=ex('M0');cd0=ex('cd0',.010)[:,None]
    Vn=ex('Vn',0);CDn=ex('CDn',.0);eta=ex('eta',.912);fixed=ex('fixed',0)>0;Kd=ex('Kd',0);tthk=ex('tc',.16)[:,None]
    Pil=ex('pile',0)  # pile diameter
    b=c/2; aa=-(.5+2*ea)      # axis position in half chords aft of mid chord
    Up=Om*r
    n=int((T+warm)/dt); w1=np.full((nv,NS),.7); w=w1.copy(); ap=np.zeros((nv,NS))
    x1=np.zeros((nv,NS)); x2=x1.copy(); th=ex('th0'); om=np.zeros(nv); z=np.zeros(nv)
    Qprev=None; Wn_prev=None; Fh=np.zeros((n,nv)); Ph=np.zeros((n,nv)); Th=np.zeros((n,nv)); CLm=np.zeros(nv); amx=np.zeros((nv,NS))-9
    Ma=np.pi*rho*b*b; Iadd=(Ma*b*b*(1/8+aa*aa)*dr).sum(1)
    thacc=np.zeros(nv)
    # trim of the constant moment from the fixed side: load cell -> PI, present stream speed -> derivative feed-forward
    Kp=ex('Kp');Ki=ex('Ki');Kf=ex('Kf');Kf2=ex('Kf2');Tref=ex('Tref',1.);ctl=(Kp+Ki+abs(Kf))>0
    tm=V.get('tm',.05);tact=V.get('tact',.10);nd=int(round(V.get('delay',.04)/dt));tuf=V.get('tuf',.25);sN=V.get('sN',.002);sU=V.get('sU',.01)
    rng=np.random.default_rng(V.get('seed',0)); buf=[np.zeros(nv)]*(nd+1); em=np.zeros(nv);I=np.zeros(nv);dl=np.zeros(nv);uf1=uf(-warm);uf2=uf1;nT=0.;nU=0.
    Dl=np.zeros((n,nv)); spd=V.get('spd',0.)     # spd=1: the trim acts on the rotor speed instead (rival)
    for i in range(n):
        t=i*dt-warm; u=uf(t); ud=duf(t)
        Ux=u-w; Ut=Up*(1+spd*dl[:,None])*(1+ap); W=np.hypot(Ux,Ut); phi=np.arctan2(Ux,Ut)
        beta=tw+th[:,None]               # + is towards feather
        al=phi-beta; tr=-om[:,None]      # nose-up rate of the section
        Q=W*al+b*(.5-aa)*tr
        if Qprev is None: Qprev=Q; x1=np.zeros_like(Q); x2=x1.copy(); Wn_prev=Ux*np.cos(beta)
        # Wagner lag  phi(s)=1-.165e^-.0455s-.335e^-.3s ; deficiency form
        ds=W*dt/b; dQ=Q-Qprev; Qprev=Q
        x1=x1*np.exp(-.0455*ds)+.165*dQ; x2=x2*np.exp(-.3*ds)+.335*dQ
        Qe=Q-x1-x2
        cl=SL*Qe/W; cls=np.where(cl>1.0,1.0+.45*np.tanh((cl-1.0)/.45),cl)
        Lc=.5*rho*W*W*c*cls
        wd=(Ux*np.cos(beta)-Wn_prev)/dt if i else np.zeros_like(Ux); Wn_prev=Ux*np.cos(beta)
        Ln=Ma*(wd+W*tr-b*aa*(-thacc[:,None]))
        cd=cd0+.0075*(cls-.5)**2+np.where(cls>1.1,.25*(cls-1.1)**2,0)
        D=.5*rho*W*W*c*cd
        cph,sph=Ux/W,Ut/W   # sin, cos of phi
        Lt=Lc+Ln
        dT=N*(Lt*sph+D*cph)*dr; dQt=N*(Lt*cph-D*sph)*r*dr
        dTq=N*(Lc*sph+D*cph)*dr
        # section volume in accelerating water
        FK=N*rho*.685*tthk*c*c*dr*ud
        Tm=dT.sum(1)+FK.sum(1)
        # hinge: nose-up moment about axis (per blade), without the th'' part which goes to inertia
        Mn=(Ma*(b*aa*wd-W*b*(.5-aa)*tr)*dr).sum(1)+(2*b*(aa+.5)/2*Lc*dr).sum(1) - (rho*.685*tthk*c*c*(0.25*c*(0.6)+ea*c)*ud*dr).sum(1)*0
        # hysteretic part (Dahl) of the hinge
        sg=np.sign(om)*1.; z=np.clip(z+om*dt/ .004,-1,1)
        Ms=M0*(1+dl*(1-spd))+kres*th+V.get('k2',0.)*th**2+V.get('k3',0.)*th**3       # nose-up moment of the constant spring, residual stiffness
        # th + is feather = nose-down.  I th'' = -(Mn + Ms) - friction
        acc=(-(Mn+Ms)-hy*M0*z-Kd*om)/(I0+Iadd)
        acc=np.where(fixed,0,acc); om=om+acc*dt; om=np.where(fixed,0,om); th=th+om*dt; thacc=acc
        # body and pile
        ub=u*.75
        Fb=.5*rho*CDn*ub*abs(ub)+rho*Vn*1.1*ud
        Fp=0
        if Pil.any(): Fp=.5*rho*.6*Pil*(10*u*u+10*(.6*u)**2)+rho*np.pi/4*Pil**2*2*20*ud
        Fh[i]=Tm+Fb+Fp; Dl[i]=dl
        if ctl.any():
            if i%max(1,int(round(.1/dt)))==0: nT=rng.normal()*sN; nU=rng.normal()*sU     # noise held for 0.1 s
            buf.append((Fh[i]-Tref)/Tref+nT); em=em+(buf.pop(0)-em)*min(1,dt/tm)
            um=u+nU; a1=(um-uf1)/tuf; uf1=uf1+a1*dt; a2=(uf1-uf2)/tuf; uf2=uf2+a2*dt     # a2 = filtered du/dt
            I=np.clip(I+Ki*em*dt,-.4,.4)*(t>-warm+10)
            cmd=np.clip(-(Kp*em+I)-Kf*a2-Kf2*(a1-a2),-.45,.45)*ctl*(t>-warm+10); dl=dl+(cmd-dl)*dt/tact
        Th[i]=th; Ph[i]=(dQt.sum(1)*Om[:,0]*(1+spd*dl))
        if t>0: amx=np.maximum(amx,cls)
        # inflow
        F=tip(N,phi); CT=dTq/(.5*rho*u*u*2*np.pi*r*dr)
        an=np.clip(ind(CT,F),-.2,.85); wq=an*u
        am=np.clip(np.mean(w,1,keepdims=True)/u,0,.5); t1=1.1/(1-1.3*am)*R/u; t2=(.39-.26*(r/R)**2)*t1
        wq_prev=wq if i==0 else wqp; H=wq+.6*t1*(wq-wq_prev)/dt; wqp=wq
        w1=w1+(H-w1)*(1-np.exp(-dt/t1)); w=w+(w1-w)*(1-np.exp(-dt/t2))
        apq=np.clip(dQt/(4*np.pi*rho*r**3*dr*F*np.maximum(Ux,.3)*Om),-.1,.6); ap=ap+(apq-ap)*min(1,dt/.5)
    k=int(warm/dt); f=Fh[k:]; P=Ph[k:]*eta-5e3
    out=dict(num=100*f.std(0)/f.mean(0),F=f.mean(0)/1e3,P=P.mean(0)/1e3,thsd=np.degrees(Th[k:].std(0)),thr=np.degrees(Th[k:].max(0)-Th[k:].min(0)),clmax=amx.max(1),dlsd=100*Dl[k:].std(0),Pmin=P.min(0)/1e3,Pmax=P.max(0)/1e3)
    if full: out.update(dl=Dl[k:],f=f,p=P,th=Th[k:],t=np.arange(len(f))*dt)
    return out
