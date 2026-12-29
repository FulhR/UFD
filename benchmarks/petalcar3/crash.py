"""Crash estimates for the one-hull car: lumped masses and crush forces, not a crash simulation. SI units."""
import numpy as np
G=9.81
KG=dict(kerb=897.,two=1057.)          # with the wound battery of 241 kg; with the battery of today 1044 and 1204
def curve(p):
    p=np.array(p,float); return lambda s: np.interp(s,p[:,0],p[:,1])
def hit(m1,v,F,m2=None,F2=None,dt=2e-5,occ=None,tmax=.25,trace=False):
    """mass m1 (the car) meets a rigid wall (m2=None) or a moving body m2 at v. F, F2: crush force of the car and of the other body, in series.
    occ=(mass, slack, stiffness, force limit): a person held by belt and bag"""
    x=np.linspace(0,1.6,8001); f=np.maximum.accumulate(F(x)); f=f+np.arange(len(f))*1e-3
    if F2 is None: S=lambda d:(np.interp(d,x,f),d)
    else:
        g=np.maximum.accumulate(F2(x))+np.arange(len(x))*1e-3; lv=np.unique(np.r_[f,g]); dd=np.interp(lv,f,x)+np.interp(lv,g,x)
        S=lambda d:(np.interp(d,dd,lv),np.interp(np.interp(d,dd,lv),f,x))
    vc,vb=(v,0.) if m2 is None else (0.,v); d=s=t=0; A=[];xo=vo=0.; vo=vc; xo=xc=0.; R=[]; go=True
    while t<tmax:
        r=vc-vb if m2 is None else vb-vc
        if r<=0: go=False
        q,c=S(d) if go else (0.,s); d+=max(r,0)*dt; s=max(s,c)
        sg=-1 if m2 is None else 1; a=sg*q/m1; vc+=a*dt
        if m2 is not None: vb-=q/m2*dt
        elif not go: vc=0.
        xc+=vc*dt; A.append(abs(a)/G)
        if occ:
            mo,sl,k,lim=occ; e=(xo-xc)*(1 if m2 is None else -1); h=min(max(e-sl,0)*k,lim) if (vo-vc)*(1 if m2 is None else -1)>0 else (min(max(e-sl,0)*k,lim)*.2)
            ao=-h/mo*(1 if m2 is None else -1); vo+=ao*dt; xo+=vo*dt; R.append((h/mo/G,e))
        t+=dt
    A=np.array(A); n=int(.003/dt); o=dict(crush_m=round(float(s),3),peak_g=round(float(A.max()),1),mean_g=round(float(A[A>.5].mean()),1),stop_ms=round(1e3*float((A>.5).sum()*dt)))
    if trace: o['trace']=[(round(1e3*i*dt,1),round(float(A[i]),1)) for i in range(0,len(A),100)]
    if occ: R=np.array(R); o.update(person_peak_g=round(float(np.minimum.reduce([R[n:,0],R[:-n,0]]).max()),1),person_travel_m=round(float(R[:,1].max()),3))
    return o
# --- crush laws -----------------------------------------------------------------------------------------------------------------
FRONT=dict(room=.80,use=.75,force=232e3)            # from the nose beam (x .05) to the front motors (x .85); tubes fold over 75 % of their length
REAR=dict(room=.72,use=.75,force=270e3)             # from the tail beam (x 4.60) to the gears (x 3.88)
SIDE=dict(room=.315,use=.72,stress=3.2e6,height=.29,pole=.254,density=110.)   # core between the skin (y .955) and the wall of the cell (y .62); z .13 to .42
def tubes(q): u=q['room']*q['use']; return curve([(0,40e3),(.05,.8*q['force']),(.10,q['force']),(u,1.08*q['force']),(q['room'],3.5*q['force']),(q['room']+.05,2.5e6)])
def side(width,q=SIDE,extra=0.): u=q['room']*q['use']; f=q['stress']*q['height']*width+extra; return curve([(0,.2*f),(.02,f),(u,1.05*f),(q['room'],4*f),(q['room']+.04,3e6)])
def cores():
    e=lambda v,m:.5*m*v*v; v=56/3.6
    return dict(front_energy_kJ=e(v,KG['two'])/1e3,front_tubes_kg_at_40kJkg=e(v,KG['two'])/40e3,side_core_kg_both=2*1.75*SIDE['height']*SIDE['room']*SIDE['density'],side_core_kJ_per_kg=SIDE['stress']*SIDE['use']/SIDE['density']/1e3)
OCC=(52.,.03,75e3,16e3)                             # 52 kg of chest, head and pelvis share carried by belt and bag
BARRIER_US=curve([(0,60e3),(.03,290e3),(.45,300e3),(.49,3e6)])          # block of 0.31 MPa, 1.676 x 0.559 m
BARRIER_ODB=curve([(0,40e3),(.02,.342e6*.8*.35),(.45,.342e6*.8*.45),(.50,3e6)])     # honeycomb of 0.342 MPa (from memory), touched over 0.8 m of width and 0.35 to 0.45 m of height. The car answers with .62 of its front force: one row of tubes and part of the other through the beam (assumed)
RIGID=curve([(0,5e6),(1,6e6)])
def cases(m=None):
    k=1/3.6; f=tubes(FRONT); r=tubes(REAR); m=m or KG['two']; o={}
    o['front, flat wall, 50 km/h (UN R137)']=hit(m,50*k,f,occ=OCC)
    o['front, flat wall, 56 km/h (FMVSS 208)']=hit(m,56*k,f,occ=OCC)
    o['front, flat wall, 64 km/h (beyond the rules)']=hit(m,64*k,f,occ=OCC)
    o['front, one side only, 40 % of the width against a block that yields, 56 km/h (UN R94)']=hit(m,56*k,lambda q:.62*f(q),1e9,BARRIER_ODB,occ=OCC)
    o['the same at 64 km/h (beyond the rules)']=hit(m,64*k,lambda q:.62*f(q),1e9,BARRIER_ODB,occ=OCC)
    o['side, pole 254 mm, 32 km/h, at the centre of mass (UN R135, FMVSS 214)']=hit(m,32*k,side(.254),occ=(35.,.05,60e3,9e3))
    o['side, pole, 40 km/h (beyond the rules)']=hit(m,40*k,side(.254))
    o['side, barrier 1368 kg, 53 km/h (FMVSS 214)']=hit(m,53*k*np.sin(np.radians(63+27)),side(.60),1368.,BARRIER_US,occ=(35.,.05,60e3,9e3))
    o['side, barrier 950 kg, 50 km/h (UN R95)']=hit(m,50*k,side(.60),950.,curve([(0,30e3),(.10,150e3),(.35,260e3),(.5,1e6),(.55,3e6)]),occ=(35.,.05,60e3,9e3))
    o['rear, barrier 1368 kg, 80 km/h (FMVSS 305a)']=hit(m,80*k,r,1368.,BARRIER_US)
    o['rear, rigid 1100 kg, 50 km/h (UN R153)']=hit(m,50*k,r,1100.,RIGID)
    o['rear, rigid 1368 kg, 80 km/h (harder than the rules)']=hit(m,80*k,r,1368.,RIGID)
    return {a:b for a,b in o.items() if b}
def wall(F=None,span=.55,h=.29,d=.08,t=.004):
    """wall of the cell behind the pole: box beam of carbon between two cross walls, then the cross wall squashed by all the force"""
    F=F or 1.05*SIDE['stress']*SIDE['height']*SIDE['pole']; I=2*h*t*((d-t)/2)**2+2*t*(d-2*t)**3/12; M=F*span/8*1.5; A=2*.29*.004
    return dict(force_kN=F/1e3,bending_MPa=M*d/2/I/1e6,squash_MPa=F/A/1e6,allowed_MPa=350)
# --- roof -----------------------------------------------------------------------------------------------------------------------
NODES=dict(a=(1.22,.385,.585),m=(1.55,.395,.775),b=(1.88,.41,.955),r=(2.39,.460,.983),c=(2.68,.415,.985),g=(2.68,.587,.60),d=(2.68,.587,.34),e=(3.36,.40,.60),h=(1.905,.25,1.022),k=(2.68,.25,1.068))
TUBES=['am','mb','br','rc','dg','gc','ce','bh','ck']       # on each side; h-h and k-k join the sides
def frame(times=3.,D=.050,t=.002,fy=1100e6,E=205e9):
    """steel tubes glued in the cell: pillars, rails over the doors, header, hoop behind the heads, rear stays. The whole load on one side (FMVSS 216a: plate tilted 25 and 5 degrees)"""
    nm=[k+s for s in '+-' for k in NODES]; X=np.array([(x,y if s=='+' else -y,z) for s in '+-' for x,y,z in NODES.values()]); ix={n:i for i,n in enumerate(nm)}; nd=6*len(nm)
    B=[(p+s,q+s,D,t) for s in '+-' for p,q in TUBES]+[('h+','h-',D,t),('k+','k-',D,t)]; K=np.zeros((nd,nd)); El=[]; mass=0
    for p,q,d,w in B:
        i,j=ix[p],ix[q]; L=np.linalg.norm(X[j]-X[i]); A=np.pi*(d-w)*w; I=np.pi/64*(d**4-(d-2*w)**4); J=2*I; g=E/2.6; k=np.zeros((12,12)); mass+=A*L*7850
        a=E*A/L; k[np.ix_([0,6],[0,6])]=[[a,-a],[-a,a]]; a=g*J/L; k[np.ix_([3,9],[3,9])]=[[a,-a],[-a,a]]
        u=E*I/L**3; m=u*np.array([[12,6*L,-12,6*L],[6*L,4*L*L,-6*L,2*L*L],[-12,-6*L,12,-6*L],[6*L,2*L*L,-6*L,4*L*L]]); k[np.ix_([1,5,7,11],[1,5,7,11])]+=m; s=np.array([1,-1,1,-1]); k[np.ix_([2,4,8,10],[2,4,8,10])]+=m*np.outer(s,s)
        e=(X[j]-X[i])/L; r=np.array([0,0,1.]) if abs(e[2])<.9 else np.array([1.,0,0]); y=np.cross(r,e); y/=np.linalg.norm(y); R=np.array([e,y,np.cross(e,y)]); T=np.kron(np.eye(4),R); dof=np.r_[6*i:6*i+6,6*j:6*j+6]; K[np.ix_(dof,dof)]+=T.T@k@T; El.append((p,q,k,T,dof,A,I,d))
    W=times*KG['kerb']*9.8; c,s5=np.radians(25),np.radians(5); n=np.array([np.sin(s5)*1,-np.sin(c)*np.cos(s5),-np.cos(c)*np.cos(s5)]); f=np.zeros(nd)
    for k,h in(('b+',.35),('r+',.30),('c+',.35)): f[6*ix[k]:6*ix[k]+3]+=h*W*n
    fix=[6*ix[k+s]+i for k in 'ade' for s in '+-' for i in range(6)]; fr=np.setdiff1d(np.arange(nd),fix); u=np.zeros(nd); u[fr]=np.linalg.solve(K[np.ix_(fr,fr)],f[fr]); w=0; at=''
    for p,q,k,T,dof,A,I,d in El:
        l=k@(T@u[dof])
        for o in(0,6):
            sg=abs(l[o])/A+np.hypot(l[o+4],l[o+5])*d/2/I
            if sg>w: w=sg; at=p+q
    mv=max(abs(u[6*ix[k]:6*ix[k]+3]@n) for k in('b+','r+','c+')); return dict(load_kN=round(W/1e3,1),worst_MPa=round(w/1e6),at=at,limit_MPa=fy/1e6,margin=round(fy/w,2),travel_mm=round(1e3*mv,1),tubes_kg=round(mass,1))
# --- a cell burns ---------------------------------------------------------------------------------------------------------------
def firewall(T=900.,layers=((.0005,30.,7900.,500.),(.015,.035,180.,1000.),(.0005,30.,7900.,500.),(.010,.030,20.,1000.),(.003,.6,1550.,1000.)),h_in=60.,h_out=8.,tmax=1800.,limit=60.,T0=35.):
    """time until the side of the people reaches the limit, with gas at T touching the other side without a pause. layers: thickness, conductivity (hot), density, heat"""
    dx=.0005; z=[]
    for t,k,r,c in layers: z+=[(k,r*c)]*max(1,round(t/dx))
    k=np.array([q[0] for q in z]); C=np.array([q[1] for q in z])*dx; g=1/(dx/2/k[1:]+dx/2/k[:-1]); u=np.full(len(z),T0); dt=.3*min(C[1:-1]/(g[1:]+g[:-1])); t=0; out=None
    # implicit
    n=len(z); dt=.5; A=np.zeros((n,n))
    for i in range(n):
        A[i,i]+=C[i]/dt
        if i<n-1: A[i,i]+=g[i]; A[i,i+1]-=g[i]
        if i>0: A[i,i]+=g[i-1]; A[i,i-1]-=g[i-1]
    s=5.67e-8*.8; A[0,0]+=h_in; A[-1,-1]+=h_out; P=np.linalg.inv(A)
    while t<tmax:
        b=C/dt*u; b[0]+=h_in*T+s*((T+273)**4-(min(u[0],T)+273)**4)*1.; b[-1]+=h_out*T0; v=P@b; u=np.minimum(v,T); t+=dt
        if u[-1]>limit: out=t;break
    return dict(minutes_to_limit=None if out is None else round(out/60,1),side_of_people_C=round(float(u[-1]),1),after_min=round(t/60,1),kg_per_m2=round(sum(l[0]*l[2] for l in layers),2))
def vent(cells=1,gas_L=75.,seconds=5.,T=900.,area=.006):
    """gas of cells that burn at once, at its own temperature, through the pipe that leads it under the tail"""
    V=cells*gas_L/1e3*(T+273)/298/seconds; v=V/area; return dict(flow_m3s=round(V,4),speed_ms=round(v,1),pressure_Pa=round(.5*.3*v*v*2.5))
if __name__=='__main__':
    for a,b in cases().items(): print(a,b)
    print(cores()); print('wall',{k:round(v,1) for k,v in wall().items()})
    for t in(3.,4.): print('roof',t,frame(t))
    print('firewall',firewall()); print('vent 1 cell',vent(),'20 cells at once',vent(20))
