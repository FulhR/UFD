"""Second method for the fire, written apart from fire.py: a flat map of 19 hexagonal windings. Every winding is a fine grid; every wall is a metal strip in 14 pieces,
with insulation on both faces, joined to the other walls at the corners. The middle winding burns (or more than one)."""
import numpy as np,scipy.sparse as sp,scipy.sparse.linalg as la,sys,time
def run(d=.0426,al=.5e-3,ins=1.1e-3,H=.13,whl=888e3,rho=2670.,kjwh=5.8,body=.45,T0=40.,k_ins=.05,k_cell=.9,px=9e-4,fires=(0,),bare=False,plate=1.5e-3,tend=900.,frac=.93*.985*.96,nseg=14,film=4e-4/.2,skin=1e-4,full=False,cells=19,wet=False,h_boil=1e4,dry=(),q_max=1e9):
    """wet: there is water in the walls, which holds them at 109 C while each m2 of face takes less than q_max W (dry: windings whose shared walls have lost it). (full=True also gives the kg of steam and the largest W per m2 of wall face)"""
    p=d+al+ins+2*skin+2e-4;cen=sorted([(p*(i+j/2),p*3**.5/2*j) for j in range(-6,7) for i in range(-9,10)],key=lambda q:round(q[0]**2+q[1]**2,9))[:cells];m=len(cen)
    n=int(np.ceil(d*1.16/px/2))*2;c=(np.arange(n)+.5)*px-n*px/2;X,Y=np.meshgrid(c,c);hx=lambda x,y:np.maximum(np.abs(x),np.maximum(np.abs(.5*x+3**.5/2*y),np.abs(-.5*x+3**.5/2*y)))
    inside=hx(X,Y)<d/2;loc=-np.ones((n,n),int);nc=inside.sum();loc[inside]=np.arange(nc);xy=np.c_[X[inside],Y[inside]];scale=.866*d*d/(nc*px*px)
    rows,cols,G=[],[],[];cap=[]
    def link(a,b,g): rows.append(a);cols.append(b);G.append(g)
    for i in range(m):
        for A,B in((loc[:,:-1],loc[:,1:]),(loc[:-1],loc[1:])):
            ok=(A>=0)&(B>=0);link(A[ok]+i*nc,B[ok]+i*nc,np.full(ok.sum(),k_cell))
        cap.append(np.full(nc,rho*1050*px*px*scale))
    N=m*nc;walls={};sides={};L=d/3**.5;corner={};nn=N;h=L/nseg
    metal=2.7e3*900*(al+2*skin);kt=160*(al+2*skin)
    for i,(cx,cy) in enumerate(cen):
        for s in range(6):
            th=s*np.pi/3;nx,ny=np.cos(th),np.sin(th);wx,wy=cx+nx*p/2,cy+ny*p/2;key=(round(wx/p*1e3),round(wy/p*1e3))
            first=key not in walls
            if first:
                walls[key]=nn;cap.append(np.full(nseg,metal*h));link(np.arange(nn,nn+nseg-1),np.arange(nn+1,nn+nseg),np.full(nseg-1,kt/h))
                nn+=nseg
                for e in(-1,1):
                    qx,qy=wx-ny*e*p/3**.5/2,wy+nx*e*p/3**.5/2;corner.setdefault((round(qx/p*1e2),round(qy/p*1e2)),[]).append((walls[key]+(0 if e<0 else nseg-1)))
            sides.setdefault(key,[]).append(i)
            ids=walls[key]+np.arange(nseg);u=(np.arange(nseg)+.5)*h-L/2;tx,ty=-ny,nx
            # the direction along a wall seen from the other side is reversed
            if not first: u=-u
            for w,uu in zip(ids,u):
                for off in(-.25,.25):
                    P=np.array([nx*(d/2-px*.5)+tx*(uu+off*h),ny*(d/2-px*.5)+ty*(uu+off*h)]);k=np.argmin(((xy-P)**2).sum(1));r=film/2+px/2/k_cell+(0 if bare else ins/2/k_ins)
                    link(np.array([w]),np.array([i*nc+k]),np.array([h/2/r]))
    for v in corner.values():
        for a in range(len(v)):
            for b in range(a): link(np.array([v[a]]),np.array([v[b]]),np.array([kt/h]))
    # plate under the cells
    ck=np.repeat(np.arange(m),nc);link(np.arange(N),nn+ck,np.full(N,25*3/H**2*px*px*scale));near=[(i,j) for i in range(m) for j in range(i) if np.hypot(cen[i][0]-cen[j][0],cen[i][1]-cen[j][1])<1.1*p]
    for i,j in near: link(np.array([nn+i]),np.array([nn+j]),np.array([160*plate/H/3**.5]))
    cap.append(np.full(m,2.43e6*plate/H*p*p*.866));M=nn+m
    a,b,g=map(np.concatenate,(rows,cols,G));Lm=sp.coo_matrix((np.r_[g,g,-g,-g],(np.r_[a,b,a,b],np.r_[a,b,b,a])),(M,M)).tocsc();cap=np.concatenate(cap)
    T=np.full(M,T0);src=np.zeros(M);tau=10.
    for f in fires: src[f*nc:(f+1)*nc]=.866*d*d*frac*whl*kjwh*1e3*body/tau*(H-.0055)/H/nc
    peak=np.full(m,T0);mean=np.full(m,T0);t=0.;lu={};act=np.zeros(M,bool);full_=np.zeros(M,bool);wall=np.zeros(M,bool);wall[N:M-m]=True;[wall.__setitem__(slice(walls[a],walls[a]+nseg),False) for a,b in sides.items() if len(b)==2 and set(b)<=set(dry)];steam=0.;gb=2*h*h_boil;reds=0
    while t<tend:
        dt=1. if t<30 else 6.
        if dt not in lu: lu[dt]=la.splu((sp.diags(cap/dt)+Lm).tocsc())
        if wet:
            for rep in range(15):
                key=(dt,act.tobytes())
                if key not in lu: lu={dt:lu[dt],key:la.splu((sp.diags(cap/dt+gb*act)+Lm).tocsc())}
                U=lu[key].solve(cap/dt*T+src*(t<tau)+gb*act*109.-full_*q_max*2*h);new=wall&(U>109.)&~full_;burst=new&(gb*(U-109.)>q_max*2*h);back=full_&(U<109.+q_max/h_boil)
                if (new==act).all() and not burst.any() and not back.any(): break
                full_=(full_|burst)&~back if rep<10 else full_|burst;act=(new|back)&~full_
            q=gb*(U-109.)*act+full_*q_max*2*h;reds=max(reds,q.max()/(2*h));steam+=q.sum()*dt*H/1.1e6;T=U;t+=dt
        else: T=lu[dt].solve(cap/dt*T+src*(t<tau));t+=dt
        c2=T[:N].reshape(m,nc);peak=np.maximum(peak,c2.max(1));mean=np.maximum(mean,c2.mean(1))
    return (peak,mean,steam,reds) if full else peak
if __name__=='__main__':
    t=time.time();a=eval('dict(%s)'%(sys.argv[1] if len(sys.argv)>1 else ''));p,q,w,z=run(full=True,**a);print(a,'burning',p[0].round(),'six neighbours',p[1:7].round(),'their mean',q[1:7].max().round(),'next ring',p[7:19].max().round(),'steam kg',round(w,2),'W/m2',round(z),round(time.time()-t),'s',flush=True)
