"""Second program for R_tail in double precision: kernels by numerical integration of Green's functions, modes by SciPy."""
import numpy as np,sys
from scipy.special import spherical_jn as j
from scipy.optimize import brentq
from math import pi
gx,gw=np.polynomial.legendre.leggauss(60)
def seg(a,b): return (a+b)/2+(b-a)/2*gx,(b-a)/2*gw
def pieces(cuts):
    X,W=zip(*[seg(a,b) for a,b in zip(cuts[:-1],cuts[1:]) if b-a>1e-14]);return np.concatenate(X),np.concatenate(W)
def green(l,be,s,t):
    a=np.minimum(s,t);b=np.maximum(s,t);return a**(l+1)*(b**-float(l)+be*b**(l+1))/(2*l+1)
def dgreen(l,be,r,t):   # d/dr G(r,t)
    return np.where(t<r,t**(l+1)*(-l*r**(-l-1.)+be*(l+1)*r**l),(l+1)*r**l*(t**-float(l)+be*t**(l+1)))/(2*l+1)
def kern(l,r):
    """4 pi * sum over all modes of (radial, tangential) E^2/k^2"""
    c0=[max(0,r-60*r/l),r-15*r/l,r-4*r/l,r,min(1,r+4*r/l),min(1,r+15*r/l),1];c0=sorted(set(max(0.,min(1.,z)) for z in c0))
    t,w=pieces(c0);A=(w*green(l,-1.,r,t)**2).sum();be=l/(l+1);C=Cd=0.
    g,d=green(l,be,r,t),dgreen(l,be,r,t)
    for ti,wi,gi,di in zip(t,w,g,d):
        c=sorted(set(c0+[ti]));s,v=pieces(c);q=green(l,be,ti,s)*v
        C+=wi*gi*(q*green(l,be,r,s)).sum();Cd+=wi*di*(q*dgreen(l,be,r,s)).sum()
    return l*(l+1)*(2*l+1)*C/r**4,(2*l+1)/2*(A+Cd)/r**2
def closed(l,r):
    s=1-r*r;p=r**(2*l-2);D=(2*l-3)*(2*l-1)*(2*l+3)*(2*l+5)
    R=6*l*(l+1)/D*r+p*(l*l*(l+2)/((2*l+3)**2*(2*l+5))*s*s+3*l*(2*l**3+l*l-9*l-5)/((l+1)*(2*l-1)*(2*l+3)**2*(2*l+5))*s+3*l*l*(4*l**3-14*l*l-56*l-23)/((l+1)**2*D*(2*l+3)))
    T=5*l*(l+1)/D*(r-p)+p*((l**4+12*l**3+39*l*l+46*l+15)/(2*(l+1)*(2*l+3)**2*(2*l+5))*s*s-5*l*(l+1)/(2*(2*l-1)*(2*l+3)*(2*l+5))*s)
    return R,T
if __name__=='__main__':
    worst=0
    for l in(1,2,3,6,15,40):
        for r in(.2,.7,.95,.995):
            a=np.array(kern(l,r));b=np.array(closed(l,r));worst=max(worst,(abs(a-b)/abs(b)).max())
    print('closed kernels vs numerical Green integrals: worst relative difference %.1e'%worst)
    K=float(sys.argv[1]);rs=np.concatenate([np.linspace(.01,.9,90),np.linspace(.9,1,401)[1:]])
    hR=np.zeros(len(rs));hT=hR*0
    for l in range(1,4001):
        a,b=closed(l,rs);hR+=a;hT+=b
    hR+=.375*rs/4000.5;hT+=.3125*rs/4000.5
    for l in range(1,int(K)+1):
        L=l*(l+1);y=np.arange(L**.5*.9999,K+.05,.05);y=np.append(y[y<K],K)
        for t,f in(('T',lambda z:j(l,z)),('P',lambda z:j(l,z)+z*j(l,z,True))):
            v=f(y)
            for i in np.where(v[:-1]*v[1:]<0)[0]:
                k=brentq(f,y[i],y[i+1],xtol=1e-13);F=j(l,k*rs);G=F+k*rs*j(l,k*rs,True)
                xx,ww=seg(0,.5);x2,w2=seg(.5,1);xx=np.append(xx,x2);ww=np.append(ww,w2);I=(ww*xx**2*j(l,k*xx)**2).sum()
                m=(1/k**2-1/K**2)*(2*l+1)
                if t=='T': hT-=m/2*F**2/(k*k*I)
                else: hR-=m*L*F**2/rs**2/(k**4*I);hT-=m/2*G**2/rs**2/(k**4*I)
    v=np.maximum.reduce([2/3*hR+hT/3,(hR+hT)/2,hT])/3
    i=v.argmax();print('K',K,'max %.7f at r=%.5f'%(v[i],rs[i]),*[' r=%.4f: %.7f'%(rs[q],v[q]) for q in(49,267,410,489)])
