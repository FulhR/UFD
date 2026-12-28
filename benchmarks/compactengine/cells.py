"""Thrust efficiency of the real exits of the cells, solved in three dimensions.

Two ways to go from a round throat to the exit: "area" changes every section by the same rule, and in "mer" each meridian is
its own parabola. python -m benchmarks.compactengine.cells takes half a minute with 4 cores.
"""
import numpy as np
from concurrent.futures import ProcessPoolExecutor

from .nozzle import run, g, gs
from .shapes import bell
from .flow import ideal
from .system import table


def ray(shape,phi):
    """radius from the centroid to the outline. shape=(ri,ro,half angle) of a ring sector; the x axis points outwards"""
    ri,ro,h=shape
    A=h*(ro**2-ri**2); c=2/3*(ro**3-ri**3)/(ro**2-ri**2)*np.sin(h)/h; out=[]
    for f in phi:
        lo,hi=0,3*ro
        for _ in range(60):
            m=(lo+hi)/2;x=c+m*np.cos(f);y=m*np.sin(f);r=np.hypot(x,y); ok=ri<=r<=ro and abs(np.arctan2(y,x))<=h
            lo,hi=(m,hi) if ok else (lo,m)
        out.append(lo)
    return np.array(out)
def one(a):
    tag,shape,eps,Lf,dn,de,q,mode,n,nj,nk=a
    _,tn,te=table(eps,Lf); phi=np.linspace(0,np.pi,nk+1)
    nm=lambda s:s*np.sqrt(np.pi/(np.sum(s[1:]*s[:-1]*np.sin(np.diff(phi)))))
    h=nm(ray(shape,phi)); 
    if mode=='area':
        x,r=bell(eps,Lf,tn+dn,te+de,n=n)
        Rf=lambda i,p:(lambda w:r[i]*nm((1-w)+w*h))(np.clip((r[i]-1.05)/(r[-1]-1.05),0,1)**q)
    else:   # every meridian is its own parabola towards its own exit radius
        L=Lf*(np.sqrt(eps)-1)/np.tan(np.radians(15)); W=[]
        for s in h:
            e2=eps*s*s; Lf2=L*np.tan(np.radians(15))/(np.sqrt(e2)-1)
            k=(s-1)
            x,r=bell(e2,Lf2,tn+dn+q*20*k,te+de+q*14*k,n=n); W.append(r)
        W=np.array(W).T; Rf=lambda i,p:W[i]
    o=run(x,Rf,phi,nj); return tag,mode,dn,de,q,round(o['F_wall']/o['mdot']/(ideal(o['eps'],g)[2]/gs),5),round(o['eps'],2)

if __name__=='__main__':
    c=np.sqrt(np.array([1,7,19])/19); rings=dict(ring1=(c[0],c[1],np.pi/6),ring2=(c[1],c[2],np.pi/12)); G=(100,18,20);F=(140,30,40)
    f=np.sqrt(np.linspace(3.2**2,4.5**2,6))
    A=[(k,s,32.,1.,0,0,1.,'area',*G) for k,s in rings.items()]+[(k,s,32.,1.,0,0,q,'mer',*G) for k,s in rings.items() for q in (.5,1.,1.5,2.,2.5)]
    A+=[(f'outer engine, row {i+1} of 5',(f[i],f[i+1],np.pi/80),38.,1.,0,0,2.,'mer',*G) for i in range(5)]
    A+=[(k+' fine',s,32.,1.,0,0,2.,'mer',*F) for k,s in rings.items()]+[('round fine',(0,1,np.pi),32.,1.,0,0,1.,'area',*F)]
    with ProcessPoolExecutor(4) as ex:
        for r in ex.map(one,A): print(*r,flush=True)
