"""One burning cell in a row of cells. One-dimensional heat flow across the big faces, plus a sideways path along every layer to a cold plate, with nothing pumped.
Layers between cells may hold water: it boils at a fixed temperature until it is gone, then the dry layer insulates."""
import numpy as np
from numba import njit
#            k W/mK, rho, c, latent J/kg, boiling C, k when dry, share of mass left when dry, k growth per C, k along the layer
MAT={'air':(.05,1.1,1000,0,1e9,0,1,1.2e-4,.05),'aerogel':(.018,180,1000,0,1e9,0,1,6.0e-5,.03),'glass_bubbles':(.064,86,900,0,1e9,0,1,4e-5,.064),
 'ceramic_paper':(.06,220,1000,0,1e9,0,1,1.2e-4,.1),'mica':(.3,2200,880,0,1e9,0,1,0,.3),'aluminium':(160,2700,900,0,1e9,0,1,0,160),'steel':(16,7900,500,0,1e9,0,1,0,16),
 'gel':(.45,1060,3300,1.35e6,107,.08,.40,0,.45),'salt_gel':(.60,1450,2000,1.10e6,120,.10,.60,0,.60),'wax_graphite':(5.,880,2100,1.8e5,55,5.,1.,0,8.),'foam':(.045,250,1300,0,1e9,0,1,1e-4,.045),
 'leaf':(.45,1070,3300,1.1e6,109,.035,.05,8e-5,.45),'dielectric':(.065,1550,1100,1.1e5,65,.02,.05,8e-5,.065),'film':(.2,1500,1300,0,1e9,0,1,0,8.),'copper':(390,8960,385,0,1e9,0,1,0,390)}
NAMES=list(MAT);TAB=np.array([MAT[n] for n in NAMES],float)
LEAF=NAMES.index('leaf');DIEL=NAMES.index('dielectric')
@njit(cache=True)
def run(mat,dx,area,plate,cellid,Q,tau,h,Cp,Gp,T0,tend,TAB,cellp,limit,qcap,pooled,trace):
    """mat: material of each node (-1 cell); dx m; area m2; plate: index of its plate node; cellid: 0 burning, 1.. others, -1 gap; Q J in all the burning nodes; cellp k,rho,c,k_along.
    qcap: largest heat that a water leaf can turn into steam, W per m2 of leaf; pooled: the leaf is refilled from the common reserve.
    Heat flow is implicit in time. Returns hottest temperature in each cell (up to 4), time of the hottest point of cell 1, end time, J boiled"""
    n=len(mat);np_=int(plate.max())+1;T=np.full(n,T0);P=np.full(np_,T0);w=np.zeros(n);C=np.zeros(n);k=np.zeros(n);kd=np.zeros(n);kg=np.zeros(n);ka=np.zeros(n);Tb=np.full(n,1e9);left=np.ones(n)
    mc=0.
    for i in range(n):
        if mat[i]<0: k[i]=cellp[0];C[i]=cellp[1]*cellp[2]*dx[i]*area[i];ka[i]=cellp[3]
        else:
            m=TAB[mat[i]];k[i]=m[0];C[i]=m[1]*m[2]*dx[i]*area[i];w[i]=m[1]*dx[i]*area[i]*m[3];Tb[i]=m[4];kd[i]=m[5];left[i]=m[6];kg[i]=m[7];ka[i]=m[8]
            if (mat[i]==LEAF or mat[i]==DIEL) and pooled: w[i]=1e30
        if cellid[i]==0: mc+=C[i]
    wet=w>0;peak=np.full(4,T0);tm=0.;t=0.;boiled=0.
    A=np.zeros(n);B=np.zeros(n);D=np.zeros(n);G=np.zeros(n-1);S=np.zeros(n);hold=np.zeros(n,np.bool_);extra=np.zeros(n)
    while t<tend:
        dt=.25 if t<tau+15 else (.6 if t<120 else (2. if t<400 else 4.))
        for i in range(n): S[i]=ka[i]*dx[i]*area[i]/h*3./h
        for i in range(n-1):
            a=k[i]+kg[i]*(T[i]-20);b=k[i+1]+kg[i+1]*(T[i+1]-20)
            G[i]=min(area[i],area[i+1])/(dx[i]/2/a+dx[i+1]/2/b+1e-4)
        for i in range(n): hold[i]=wet[i] and T[i]>=Tb[i]-1e-9; extra[i]=0.
        for rep in range(3):
            for i in range(n):
                if hold[i] and extra[i]==0.: A[i]=0.;B[i]=1.;D[i]=Tb[i];continue
                g=C[i]/dt+S[i];r=C[i]/dt*T[i]+S[i]*P[plate[i]]-extra[i]
                if i>0: g+=G[i-1]
                if i<n-1: g+=G[i]
                if cellid[i]==0 and t<tau: r+=Q/tau*C[i]/mc
                B[i]=g;D[i]=r;A[i]=0.
            # Thomas algorithm; A holds the upper factor
            for i in range(n):
                lo=0. if i==0 or (hold[i] and extra[i]==0.) else -G[i-1];up=0. if i==n-1 or (hold[i] and extra[i]==0.) else -G[i]
                if i==0: den=B[0];A[0]=up/den;D[0]=D[0]/den
                else: den=B[i]-lo*A[i-1];A[i]=up/den;D[i]=(D[i]-lo*D[i-1])/den
            for i in range(n-2,-1,-1): D[i]-=A[i]*D[i+1]
            again=False
            for i in range(n):
                if wet[i] and not hold[i] and D[i]>Tb[i]: hold[i]=True;again=True
            for i in range(n):
                if hold[i] and extra[i]==0.:
                    f=-S[i]*(D[i]-P[plate[i]])
                    if i>0: f+=G[i-1]*(D[i-1]-D[i])
                    if i<n-1: f+=G[i]*(D[i+1]-D[i])
                    if f<0: hold[i]=False;again=True
                    elif (mat[i]==LEAF or mat[i]==DIEL) and f>qcap*area[i]: extra[i]=qcap*area[i];again=True
            if not again: break
        for i in range(n):
            if hold[i]:
                f=extra[i]
                if f==0.:
                    f=-S[i]*(D[i]-P[plate[i]])
                    if i>0: f+=G[i-1]*(D[i-1]-D[i])
                    if i<n-1: f+=G[i]*(D[i+1]-D[i])
                if f>0:
                    w[i]-=f*dt;boiled+=f*dt
                    if w[i]<=0: wet[i]=False;k[i]=kd[i];ka[i]=kd[i];C[i]*=left[i]
        dP=np.zeros(np_)
        for i in range(n): dP[plate[i]]+=S[i]*(D[i]-P[plate[i]]);T[i]=D[i]
        m=int(np.ceil(dt*4*Gp/Cp))+1
        for _ in range(m):
            for j in range(np_): P[j]+=dP[j]*dt/m/Cp
            if np_>1:
                q=np.zeros(np_)
                for j in range(np_-1): f=Gp*(P[j]-P[j+1]);q[j]-=f;q[j+1]+=f
                for j in range(np_): P[j]+=q[j]*dt/m/Cp
        t+=dt;hot=0.
        for i in range(n):
            c=cellid[i]
            if c>=0 and c<4 and T[i]>peak[c]:
                peak[c]=T[i]
                if c==1: tm=t
            if c==1 and T[i]>hot: hot=T[i]
        if peak[1]>limit: break
        if t>tau+60 and hot<peak[1]-8.: break
    return peak,tm,t,boiled
def boil_dielectric(gap,height):
    q0=13.**.5*1.1e5*(.010*9.81*1550)**.25; return q0*.16/(1+6.7e-4*(1550/13.)**.6*height/gap)
def boil_limit(gap,height,mix=.6):
    """critical heat flux of water in a narrow vertical gap open at the top (Monde 1982 form), W/m2 of wall, times a factor for the glycol"""
    q0=.598**.5*2.257e6*(.0589*9.81*958)**.25; return mix*q0*.16/(1+6.7e-4*(958/.598)**.6*height/gap)
def stack(t_cell,gap,others=3,ncell=9):
    """nodes for half a burning cell, then gap, cell, gap, cell ... gap: list of (material name, m)"""
    mat,dx,pl,cid=[],[],[],[]
    def cell(L,c,p,n):
        for _ in range(n): mat.append(-1);dx.append(L/n);pl.append(p);cid.append(c)
    cell(t_cell/2,0,0,max(4,ncell//2))
    for j in range(others):
        for name,L in gap:
            m=NAMES.index(name);n=1 if name in('leaf','dielectric') or MAT[name][0]>=5 or L<2e-4 else max(2,min(8,int(np.ceil(L/2.5e-4))))
            for _ in range(n): mat.append(m);dx.append(L/n);pl.append(j);cid.append(-1)
        cell(t_cell,j+1,j+1,ncell)
    return np.array(mat),np.array(dx),np.array(pl),np.array(cid)
def slab(t_cell,h,gap,whl,kjwh=5.8,body=.6,rho=2300.,T0=40.,tau=15.,plate_mm=1.5,kc=.9,c=1050.,ka=25.,tend=1500.,limit=1e9,others=3,pooled=True,mix=.6):
    """whl: Wh per m3 of cell. Everything per m2 of big face"""
    mat,dx,pl,cid=stack(t_cell,gap,others);a=np.ones(len(dx));pitch=t_cell+sum(g[1] for g in gap)
    Q=whl*t_cell/2*kjwh*1e3*body; Cp=2700*900*plate_mm*1e-3*pitch/h; Gp=160*plate_mm*1e-3/h/pitch
    qc=max([boil_limit(L,h,mix) for m,L in gap if m=='leaf'] or [0.])
    return run(mat,dx,a,pl,cid,Q,tau,h,Cp,Gp,T0,tend,TAB,np.array([kc,rho,c,ka]),limit,qc,pooled,False)
if __name__=='__main__':
    import time
    # published tests: which thickness stops the fire
    # CATL 51 Ah, 25 mm thick, 144 x 90 mm, 817 g, 3.70 V, glass-bubble plates: 1.5 and 2 mm fail, 3 mm holds (runaway onset about 240 C at the surface; the near face rose up to 180 C)
    v=.144*.090*.025;e=51*3.7/v;r=.817/v
    slab(.025,.09,[('aerogel',.002)],e)
    for body in(.45,.6,.75):
        print('body share',body)
        for L in(1.5,2,3): p,tm=slab(.025,1e3,[('glass_bubbles',L/1e3)],e,5.5,body,r,25.)[:2];print('  bubbles',L,p.round(),round(tm))
        # NCM622 60 Ah pouch, 12 mm thick, 313 x 101 mm, 830 g; 2 mm of wet mat plus a cold plate: next cell below 100 C; dry insulation alone fails
        v=.313*.101*.012;e2=60*3.66/v;r2=.83/v
        for g in([('ceramic_paper',.002)],[('aerogel',.002)],[('salt_gel',.002)]): p,tm=slab(.012,1e3,g,e2,5.,body,r2,25.)[:2];q=slab(.012,.101,g,e2,5.,body,r2,25.,plate_mm=40)[0];print('  60 Ah',g,'no plate',p.round(),'plate',q.round())
        # NCM811/Si-C 320 Wh/kg, thickness not given (8 to 14 mm tried), aerogel: 1.2 and 1.8 fail, 2.3 holds
        for t in(8,14): print('  Si-C',t,'mm',[slab(t/1e3,1e3,[('aerogel',L/1e3)],750e3,5.5,body,2350,25.)[0][1].round() for L in(1.2,1.8,2.3,2.8)])
    t=time.time()
    for _ in range(50): slab(.006,.06,[('film',1e-4),('gel',.001),('film',1e-4)],890e3)
    print((time.time()-t)/50*1e3,'ms')
