"""A hit from below: a ball or a dull edge pushes into a stack of round plates with crushable layers between them, and the windings on top (they stay still).
Plates: rings of shell with stretching and bending, plastic in three layers through the thickness. Large deflection, explicit in time. SI units.
Upwards is positive: plate 0 is the one that is struck."""
import sys
import numpy as np
from numba import njit
@njit(cache=True,fastmath=True)
def march(r0,t,E,nu,sy,H,rho,q,Rb,mass,v0,push,edge,dt,tend,bond):
    """t,E,sy,H,rho: one value per plate. q[k]=(strength Pa, elastic travel m, thickness m, locking share, hard Pa per m) of the layer above plate k; the last one is the windings.
    push>0: the ball moves at that speed instead of flying with mass and v0. edge: 0 ball (rings), 1 long edge (a strip, per metre). Returns ball travel, force, plates' dent, strains"""
    P=len(t);n=len(r0);dr=r0[1]-r0[0];w=np.zeros((P,n));u=np.zeros((P,n));vw=np.zeros((P,n));vu=np.zeros((P,n));ep=np.zeros((P,n-1,3,2));eq=np.zeros((P,n-1,3));zs=np.array([-.387298,0.,.387298]);wt=np.array([5/18.,8/18.,5/18.])
    area=np.zeros(n)
    for i in range(n): a=max(r0[i]-dr/2,0.);b=min(r0[i]+dr/2,r0[-1]);area[i]=(b-a) if edge else np.pi*(b*b-a*a)
    crush=np.zeros((P,n));zb=-1e-6;vb=push if push>0 else v0;tm=0.;m=int(tend/dt);out=np.zeros((400,3+P));io=0;ev=m//400+1;W=0.;Fs=0.;fmax=0.;top=0.
    fu=np.zeros((P,n));fw=np.zeros((P,n));ka=np.zeros(n)
    for s in range(m):
        fu[:]=0.;fw[:]=0.
        for p in range(P):
            Gm=E[p]/(1-nu*nu)
            for i in range(n-1):
                rm=.5*(r0[i]+r0[i+1]);A=1. if edge else 2*np.pi*rm
                du=(u[p,i+1]-u[p,i])/dr;sl=(w[p,i+1]-w[p,i])/dr;er=du+.5*sl*sl;um=.5*(u[p,i]+u[p,i+1]);et=0. if edge else um/rm
                # slopes of the neighbours give the curvature
                sm=(w[p,i]-w[p,i-1])/dr if i>0 else (0. if False else -sl);sp=(w[p,i+2]-w[p,i+1])/dr if i<n-2 else sl
                kr=-(sp-sm)/(2*dr) if i>0 else -(sp-sm)/(2*dr);kt=0. if edge else -sl/rm
                Nr=Nt=Mr=Mt=0.
                for l in range(3):
                    z=zs[l]*2*t[p]*.5*1.;a=er+z*kr-ep[p,i,l,0];b=et+z*kt-ep[p,i,l,1];sr=Gm*(a+nu*b);st=Gm*(b+nu*a);vm=np.sqrt(sr*sr-sr*st+st*st+1e-6);Y=sy[p]+H[p]*eq[p,i,l]
                    if vm>Y:
                        f=Y/vm;nr=sr*f;nt=st*f;da=((sr-nr)-nu*(st-nt))/E[p];db=((st-nt)-nu*(sr-nr))/E[p];ep[p,i,l,0]+=da;ep[p,i,l,1]+=db;eq[p,i,l]+=np.sqrt(4/3.*(da*da+db*db+da*db));sr=nr;st=nt
                    Nr+=wt[l]*sr;Nt+=wt[l]*st;Mr+=wt[l]*sr*z;Mt+=wt[l]*st*z
                Nr*=t[p];Nt*=t[p];Mr*=t[p];Mt*=t[p]
                V=A*dr
                # virtual work of er, et, kr, kt
                fu[p,i]+=V*Nr/dr;fu[p,i+1]-=V*Nr/dr;fw[p,i]+=V*Nr*sl/dr;fw[p,i+1]-=V*Nr*sl/dr
                if not edge: fu[p,i]-=V*Nt*.5/rm;fu[p,i+1]-=V*Nt*.5/rm;c=-V*Mt/rm/dr;fw[p,i+1]-=c;fw[p,i]+=c
                c=-V*Mr/(2*dr*dr)
                if i<n-2: fw[p,i+2]-=c;fw[p,i+1]+=c
                else: fw[p,i+1]-=c;fw[p,i]+=c
                if i>0: fw[p,i]+=c;fw[p,i-1]-=c
                else: fw[p,1]-=c;fw[p,0]+=c
        for p in range(P):
            for i in range(n):
                d=w[p,i]-(w[p+1,i] if p<P-1 else 0.);c=crush[p,i];S,el,h,lock,hard=q[p];k=S/el
                # plastic crushing: elastic part d-c
                Y=S+hard*max(0.,c-lock*h);g=k*(d-c)
                if g>Y: c+=(g-Y)/(k+(hard if c>lock*h else 0.));crush[p,i]=c;g=k*(d-c)
                if g<0.: g=max(g,-bond) if bond>0 else 0.
                fw[p,i]-=g*area[i]
                if p<P-1: fw[p+1,i]+=g*area[i]
        F=0.
        for i in range(n):
            if r0[i]<Rb:
                y=zb-(Rb-np.sqrt(Rb*Rb-r0[i]*r0[i]));d=y-(w[0,i])
                if d>0: g=3e12*d*area[i];g=max(0.,g+2e5*(vb-vw[0,i])*area[i]);fw[0,i]+=g;F+=g
        for p in range(P):
            for i in range(n):
                mm=area[i]*(rho[p]*t[p]+30.);c=np.exp(-dt*400.)
                vu[p,i]=0. if i==0 or i==n-1 else (vu[p,i]+dt*fu[p,i]/mm)*c;vw[p,i]=(vw[p,i]+dt*fw[p,i]/mm)*c
                if i==n-1: vw[p,i]=0.
                u[p,i]+=dt*vu[p,i];w[p,i]+=dt*vw[p,i]
        if push<=0: vb-=dt*F/mass
        zb+=dt*vb;W+=F*vb*dt;Fs+=(F-Fs)*min(1.,dt/5e-5);fmax=max(fmax,Fs);top=max(top,zb)
        if s%ev==0: out[io,0]=zb;out[io,1]=Fs;out[io,2]=W;out[io,3:]=w[:,0];io+=1
        if push<=0 and vb<-.3*v0 : break
        if push<=0 and vb<0 and F==0.: break
        if zb!=zb: break
    e=np.zeros(P)
    for p in range(P):
        for i in range(n-1): e[p]=max(e[p],eq[p,i,1],.5*(eq[p,i,0]+eq[p,i,2]))
    return out[:io],w,crush,e,fmax,top
def plate(t,sy,H=1.2e9,E=205e9,rho=7850.): return (t,E,sy,H,rho)
def layer(S,h,lock=.7,el=2e-4,hard=None): return (S,el,h,lock,hard or S/(.1*h))
def hit(plates,layers,J=150.,m=10.,Rb=.015,R=.15,n=100,edge=0,push=0.,depth=.01,bond=0.):
    a=np.array(plates,float);q=np.array(layers,float);r=np.linspace(0,R,n);h=r[1];c=5400.;dt=.35*min(h/c,h*h/(a[:,0].max()*c)*1.0);v=np.sqrt(2*J/m);T=depth/push if push else .02
    o,w,cr,e,F,top=march(r,a[:,0],a[:,1],.3,a[:,2],a[:,3],a[:,4],q,Rb,m,v,push,edge,dt,T,bond);return dict(curve=o,dent=w[:,0]*1e3,most=o[:,3:].max(0)*1e3,crush=cr[:,0]*1e3,strain=e,kN=F/1e3,push=top*1e3,J=o[-1,2])
AL=lambda t,sy=250e6:plate(t,sy,H=.5e9,E=70e9,rho=2700.)
if __name__=='__main__' and not sys.argv[1:]:
    import time
    # Processes 13 (2025) 1639: 400 J, ball of 25 mm, 15 kg; steel 980DP 0.8 mm, honeycomb 5 mm, aluminium 1.5 mm, honeycomb of 12 MPa instead of cells: dents 8.44 and 4.07 mm
    for n in(76,100,130):
        t=time.time();r=hit([plate(.8e-3,750e6,H=2.5e9),AL(1.5e-3,275e6)],[layer(21e6,.005),layer(12e6,.05)],400.,15.,.0125,n=n);print(n,'test 8.44 and 4.07 mm | model dent',r['dent'].round(2),'most',r['most'].round(2),'kN',round(r['kN'],1),'strain',r['strain'].round(3),'J',round(r['J']),round(time.time()-t,1),'s',flush=True)
CF=(1.5e-3,60e9,60e6,1e8,1550.)      # carbon skins count as already cracked: they only stretch at 60 MPa
#        yield, hardening, E, density, strain at which it cracks under a ball. 980DP cracked at 130 to 150 J in the test, where this model gives 0.24; the others are assumed from their elongation
SKIN=dict(dp980=(750e6,2.5e9,205e9,7850.,.24),steel1500=(1200e6,2.0e9,205e9,7850.,.14),titanium=(880e6,1.0e9,114e9,4430.,.16),al7075=(500e6,.7e9,71e9,2810.,.11))
def comb(S): return 25.+11.*S/1e6            # kg/m3 of aluminium honeycomb or foam that crushes at S; from catalogue values in memory: 1 MPa 40, 5 MPa 80, 10 MPa 130
def guard(mat,t,S1,h1,S2,h2=.022,sheet=2.7e-3,wind=8e6,J=150.,Rb=.015,**k):
    """guard skin, crush layer S1 h1, carbon skin of the floor of the car, its core S2 h2, carbon skin, 4 mm of soft mat, floor of the box, windings"""
    sy,H,E,rho,ef=SKIN[mat];r=hit([(t,E,sy,H,rho),CF,CF,AL(sheet)],[layer(S1,h1),layer(S2,h2),layer(.3e6,.004,lock=.8,hard=1e10),layer(wind,.136,el=5e-4)],J,Rb=Rb,**k)
    r['kg_m2']=t*rho+comb(S1)*h1;r['safe']=ef/r['strain'][0];r['cell']=r['most'][3];return r
if __name__=='__main__':
    if sys.argv[1:]==['search']:
        L=[]
        for mat,ts in(('dp980',(.8e-3,1.2e-3)),('steel1500',(.6e-3,.8e-3,1.0e-3,1.2e-3)),('titanium',(1e-3,1.5e-3,2e-3)),('al7075',(2e-3,3e-3,4e-3))):
            for t_ in ts:
                for S in(2e6,5e6,10e6):
                    for S2 in(1e6,3e6,6e6):
                        h=.010-t_
                        r=guard(mat,t_,S,h,S2,J=300.,n=76);L.append((r['kg_m2']*.56+(comb(S2)-80)*.022*.56*(S2>1e6),mat,t_*1e3,S/1e6,S2/1e6,round(r['cell'],2),round(r['safe'],2),round(r['kN']),r['most'].round(1).tolist()))
        for x in sorted(L,key=lambda x:x[0]): print(round(x[0],1),*x[1:])
BEST=('dp980',1.2e-3,5e6,.0088,1e6)
def stiffness(R,depth=.04):
    """slow push by a round object fixed to the ground: travel, force, strain of the guard along the way"""
    ds=np.linspace(.004,depth,10);return ds,np.array([(lambda r:(r['curve'][-1,1],r['strain'][0],r['cell']))(guard(*BEST,Rb=R,push=3.,depth=d,R=.2,n=90)) for d in ds])
def climb(ds,F,over,v,L=.15,mass=900.,wheel=1.2e5,length=.46):
    """a fixed object stands `over` above the lowest point of the guard and the car drives over it. L: length of the sloping front of the guard. Greatest push into the guard"""
    dt=2e-5;y=vy=t=0.;top=0.
    while v*t<L+length:
        d=over*min(1,v*t/L)-y;top=max(top,d);f=np.interp(max(d,0),np.r_[0,ds],np.r_[0,F]) if d>0 else 0.;vy+=dt*(f-wheel*y)/mass;y+=dt*vy;t+=dt
    return top,y
def spread(n,J,seed=1):
    r=np.random.default_rng(seed);u=r.uniform;o=[]
    for _ in range(n):
        sy,H,E,rho,_e=SKIN['dp980'];S1,S2=5e6*u(.6,1.3),1e6*u(.4,1.5);f=u(.6,1.2);q=hit([(1.2e-3,E,sy*u(.9,1.15),H*u(.5,1.3),rho),(1.5e-3,60e9,60e6*f,1e8,1550.),(1.5e-3,60e9,60e6*f,1e8,1550.),AL(2.7e-3,u(150e6,260e6))],[layer(S1,.0088,lock=u(.6,.75)),layer(S2,.022,lock=u(.6,.75)),layer(.3e6,.004,lock=.8,hard=1e10),layer(u(3e6,12e6),.136,el=u(2e-4,1e-3))],J,Rb=.015*u(.9,1.1),n=90)
        o.append((u(.22,.29)/q['strain'][0],q['most'][3]))
    return np.array(o)
if __name__=='__main__' and sys.argv[1:]==['final']:
    for J in(150.,300.,450.): r=guard(*BEST,J=J);print('ball of 30 mm',J,'J | guard, its core, floor of the car, floor of the box mm',r['most'].round(2),'margin to crack',round(r['safe'],2),'kN',round(r['kN']))
    r=hit([CF,CF,AL(2.7e-3)],[layer(1e6,.022),layer(.3e6,.004,lock=.8,hard=1e10),layer(8e6,.136,el=5e-4)],150.);print('without a guard, 150 J',r['most'].round(2),'strain',r['strain'].round(2),'| box alone',hit([AL(2.7e-3)],[layer(8e6,.136,el=5e-4)],150.)['most'].round(1))
if __name__=='__main__' and sys.argv[1:2]==['ride']:
    R=float(sys.argv[2])
    for R in(R,):
        ds,q=stiffness(R);k=np.interp(.24,q[:,1],ds) if q[-1,1]>.24 else ds[-1];Fk=np.interp(k,ds,q[:,0]);print('object of radius',R*1e3,'mm: the guard cracks at',round(k*1e3,1),'mm and',round(Fk/1e3),'kN; floor of the box then mm',round(np.interp(k,ds,q[:,2])*1e3 if q[:,2].max()<.05 else np.interp(k,ds,q[:,2]),2))
        for L in(.15,.5): print('   front slope',L,'m; tallest overlap that it rides over, mm',{v:max([o for o in range(2,61) if climb(ds,q[:,0],o/1e3,v/3.6,L)[0]<k] or [0]) for v in(10,30,50,80,120)})
if __name__=='__main__' and sys.argv[1:2]==['draws']:
    J=float(sys.argv[2]);o=spread(80,J,int(sys.argv[3]));print('doubtful data',J,'J: guard whole',(o[:,0]>1).mean(),'worst margin',o[:,0].min().round(2),'floor of the box mm 50 95 100 %',np.percentile(o[:,1],(50,95,100)).round(2))
