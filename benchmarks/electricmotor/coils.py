"""Real wound coils in the field of the section: constant wire, planar trapezoids side by side."""
import numpy as np
from .coil3d import coil_points
def geometry(ri,ro,tc,nc,ff,clear=.4e-3,eye=1.2e-3):
    """constant wire: the side is as wide as the sector allows at its narrowest radius"""
    a=ri*np.pi/nc-clear-eye/2            # side width at ri
    return a, a*tc*ff
def turns(ri,ro,nc,a,clear=.4e-3,ns=8,nl=16,nt=8):
    P=[];D=[];W=[]; half=np.pi/nc
    for k in range(ns):
        u=(k+.5)/ns; r1=ri-a*(1-u); r2=ro+a*(1-u)
        rr=np.linspace(r1,r2,nl+1); an=lambda r:(r*half-clear-u*a)/r
        an_=np.maximum(np.array([an(r) for r in rr]),2e-4/rr)
        o=np.linspace(an_[-1],-an_[-1],nt+1); i=np.linspace(-an_[0],an_[0],nt+1)
        path=np.concatenate([np.c_[rr,an_],np.c_[np.full(nt,r2),o[1:]],np.c_[rr[::-1][1:],-an_[::-1][1:]],np.c_[np.full(nt,r1),i[1:]]])
        P.append((path[1:]+path[:-1])/2); D.append(path[1:]-path[:-1]); W.append(np.full(len(path)-1,1/ns))
    return map(np.concatenate,(P,D,W))
def kd(nc,p):
    """distribution factor of nc coils and p pole pairs in three balanced phases (star of slots)"""
    a=(np.arange(nc)*p*360/nc)%360; best=0
    v=np.exp(1j*np.deg2rad(a))
    # each coil may be reversed: put it in the nearest of six 60-degree belts, best shift
    for sh in np.linspace(0,60,61):
        b=((a-sh)%360)//60; sg=np.where(b%2==0,1,-1); ph=np.array([0,2,1,0,2,1])[b.astype(int)]
        c=[abs((v*sg)[ph==k].sum()) for k in range(3)]; n=[(ph==k).sum() for k in range(3)]
        if len(set(n))==1 and max(c)-min(c)<1e-6*nc: best=max(best,c[0]/n[0])
    return best
def performance(s,B,ri,ro,tc,p,nc,ff,rho):
    a,Acu=geometry(ri,ro,tc,nc,ff)
    P,D,W=turns(ri,ro,nc,a)
    zc=np.abs(s.zc)<tc/2; bz=s.cell(B[2]).reshape(s.nr,s.nz)[:,zc].mean(1)
    K=np.sum(W*P[:,0]*D[:,0]*np.interp(P[:,0],s.rc,bz)*np.exp(1j*p*P[:,1]))
    ln=np.sum(W*np.hypot(D[:,0],P[:,0]*D[:,1])); k=kd(nc,p)
    KT=nc*abs(K)*k/np.sqrt(2)               # N m per ampere-turn rms
    R=nc*rho*ln/Acu
    return dict(G=KT**2/R,KT=KT,R=R,a=a,Acu=Acu,Vcu=nc*ln*Acu,len=ln,kd=k,K=abs(K))
