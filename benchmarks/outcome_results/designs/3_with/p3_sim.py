"""Soft pad carried whole by a single-crystal silicon flexure, read by capacitance against an identical, untouched twin.
Monte Carlo over built units, room temperatures, 25 points and 20 forces.  Units SI inside, uN printed."""
import numpy as np, math
eps=8.854e-12
D=dict(
 E=169e9,nu=.28,t=200e-6,w=3e-3,L=21.4e-3,narm=8,       # arms of silicon <110>; 2 membranes x 4 arms for each platform
 hmem=4e-3,Lkth=1.0,                                     # distance between the two membranes of one platform
 side=24e-3,gap=60e-6,                                   # sensing plate and gap at zero force (sag of own weight already taken)
 Wt=0.060,                                               # weight of pad + carrier + plates, N
 dC=0.1e-15,nread=4,                                     # noise of one reading at 20/s; readings in the 0.2 s mean
 tcF=-58e-6,utc=1.5e-6,uT=0.02,                          # known slope of the gain with temperature, its uncertainty 1/K, thermometer K
 dTtwin=0.010,aSi=2.6e-6,                                # difference of temperature pad side/twin after the drift of 1 K
 hyst=1e-6,hystpar=2e-3,kpar=2.0,                        # silicon, and glue/wires in parallel (N/m) with hysteresis 0.2 %
 slope=5e-4,                                             # lack of parallelism of the two membranes, rad (rms)
 mis=0.02,                                               # mismatch of twin (mass, stiffness)
 ucal=4e-6,                                              # calibration: masses with certificate 2 ppm + local g 3 ppm
 draft=0.35e-6,vib=5e-4,moist=0.1e-6,                     # N rms, m/s2 rms, N rms
 twin=True,elec1=True,Tset=37.,leak=0.01)            # inside is held at Tset; the pad side moves leak K per K of room
def run(n=300,seed=0,parts=False,**kw):
    p=dict(D);p.update(kw);rng=np.random.default_rng(seed)
    k0=p['narm']*p['E']*p['w']*p['t']**3/p['L']**3
    kax=p['E']*p['w']*p['t']/p['L']; kth=(2*kax)*(p['hmem']**2)/2           # tilt held by the pull of the arms
    A=p['side']**2; q=p['side']/4
    grid=np.linspace(-7.5e-3,7.5e-3,5); PX,PY=[a.ravel() for a in np.meshgrid(grid,grid)]
    F=np.linspace(5e-3,100e-3,20); FF,X=np.meshgrid(F,PX); _,Y=np.meshgrid(F,PY)
    m=p['Wt']/9.81
    def sense(Fv,X,Y,u,T0,dT,rng,N,ss):
        # true mechanics: linear spring + small stretching of the arms + coupling of load place and membrane slope
        ktrue=u['k']*(1+(p['tcF']+u['etc'])*(T0-25))
        x=Fv/ktrue; x=x*(1-u['c3']*x**2/p['t']**2)
        thx,thy=Fv*X/kth,Fv*Y/kth
        x=x+(Fv*X/p['hmem']*u['sx']+Fv*Y/p['hmem']*u['sy'])/ktrue
        # zero after the drift: only the part that the twin does not share
        frac=p['mis'] if p['twin'] else 1.
        z=(abs(p['tcF'])*p['Wt']*((p['leak'] if p['Tset'] else 1.0)*frac+u['dT'])/ktrue + p['aSi']*p['hmem']*u['dT']/2 + (0 if p['twin'] else p['aSi']*p['gap']*(p['leak'] if p['Tset'] else 1.0)))*dT
        vib=rng.normal(0,p['vib']/math.sqrt(p['nread'])*frac,x.shape)*m/ktrue
        fl=(rng.normal(0,p['draft'],x.shape)+rng.normal(0,p['moist'],x.shape))*ss/ktrue
        hy=(rng.uniform(-1,1,x.shape)*(p['hyst']+p['hystpar']*p['kpar']/ktrue))*x*ss
        xx=x+(z+vib+fl+hy)
        # one amplifier listens to pad unit and twin, driven in opposition: it reads the difference D itself (0.1 fF once),
        # three more tones on the four quarters give the sum S and the two tilts Tx, Ty (0.1 fF each)
        s=p['dC']/math.sqrt(N); no=lambda: rng.normal(0,s,x.shape); S=0;Tx=0;Ty=0
        for sx,sy in ((1,1),(1,-1),(-1,1),(-1,-1)):
            Cq=eps*A/4/(p['gap']-xx-sx*q*thx-sy*q*thy); S=S+Cq; Tx=Tx+sx*Cq; Ty=Ty+sy*Cq
        C2=eps*A/p['gap']; Dm=S-C2+no()
        if p['elec1']: Sm=S+no()
        else: Sm=S+2*no(); Dm=S-C2+math.sqrt(5)*no()                     # the older way: five separate readings
        d=p['gap']*Dm/Sm; gl=p['gap']-d; gx=(Tx+no())/Sm*gl/q; gy=(Ty+no())/Sm*gl/q
        return d,gx,gy
    def feat(d,gx,gy):
        a=d/3e-5; b=gx*1e6; c=gy*1e6
        return np.stack([a,a**2,a**3,b,c,a*b,a*c,b*b,c*c,b*c],-1).reshape(-1,10)
    res=[]; Tcal=25.                                       # gain is referred to the state during the calibration (room at 25 C)
    for i in range(n):
        u=dict(k=k0*rng.normal(1,.03),etc=rng.normal(0,p['utc']),c3=0.01*rng.normal(1,.2),sx=rng.normal(0,p['slope']),sy=rng.normal(0,p['slope']),dT=rng.normal(0,p['dTtwin']))
        # one calibration at 25 C with known masses at the 25 points, ten loads of each
        ff=feat(*sense(FF,X,Y,u,25.,0.,rng,p['nread']*10,.3)); fz=feat(*sense(FF*0,X,Y,u,25.,0.,rng,p['nread']*10,.3)).mean(0)
        cf=np.linalg.lstsq(ff-fz,FF.ravel(),rcond=None)[0]*(1+rng.normal(0,p['ucal']))
        Tr=rng.uniform(15,35); dT=rng.choice([-1,1]); T0=Tcal+(p['leak']*(Tr-25) if p['Tset'] else Tr-25)
        # zero is taken again before each touch, at a temperature 1 K away
        z0=feat(*sense(FF*0,X,Y,u,T0,0.,rng,p['nread'],0.))
        r=feat(*sense(FF,X,Y,u,T0,dT,rng,p['nread'],1.))
        Tm=T0+rng.normal(0,p['uT']); est=((r-z0)@cf)*(1+p['tcF']*(Tm-25))
        res.append(np.abs(est-FF.ravel()).mean())
    res=np.array(res)*1e6
    return res.mean(),np.quantile(res,.95),dict(k=k0,kth=kth,travel_um=.1/k0*1e6,tilt_edge_um=.1*7.5e-3/kth*p['side']/2*1e6)
if __name__=='__main__':
    # softness of the pad: ball of 5 mm radius on a bonded layer (Hertz with the finite-thickness series for nu near 0.5)
    def push(d,Er=50e3,h=8e-3,R=5e-3):
        c=math.sqrt(R*d)/h; return 4/3*Er/(1-.49**2)*math.sqrt(R)*d**1.5*(1+1.133*c+1.283*c*c+.769*c**3+.0975*c**4)
    d=next(x for x in np.arange(1e-5,3e-3,1e-6) if push(x)>=.1); print(f"pad yields {d*1e3:.3f} mm at 100 mN")
    m,q95,i=run(1000); print(f"MAE mean over units {m:.3f} uN = {m*1e-3:.6f} mN ; 95 % of units below {q95:.3f} uN",i)
    print("each cause removed (uN):")
    for nme,kw in {"capacitance noise":dict(dC=0),"gain slope unknown":dict(utc=0,uT=0),"calibration masses and g":dict(ucal=0),"twin temperature":dict(dTtwin=0),"air draughts":dict(draft=0),"vibration":dict(vib=0),"moisture":dict(moist=0),"hysteresis":dict(hyst=0,hystpar=0),"membrane slope":dict(slope=0)}.items():
        print(f"  without {nme:28s} {run(300,**kw)[0]:.3f}")
    print("changes:")
    for nme,kw in {"five separate readings":dict(elec1=False),"no twin":dict(twin=False),"not thermostated":dict(Tset=0,uT=.05),"gap 45 um":dict(gap=45e-6,L=18e-3),"gap 50 um":dict(gap=50e-6,L=18.6e-3),"gap 80 um":dict(gap=80e-6,L=21.8e-3),"softer, gap 60":dict(L=21e-3),"stiffer, gap 60":dict(L=18.5e-3),"spring alloy: hysteresis 3e-5, slope 10 ppm/K unknown 3":dict(hyst=3e-5,tcF=1e-5,utc=3e-6),"steel, no twin":dict(twin=False,tcF=-260e-6,utc=2e-5,hyst=1e-4,aSi=16e-6),
      "pessimistic x3 on draught, vibration, twin dT, cal":dict(draft=.9e-6,vib=1.5e-3,dTtwin=.03,ucal=24e-6)}.items():
        a=run(300,**kw); print(f"  {nme:60s} {a[0]:.3f} (95 %: {a[1]:.3f})")
