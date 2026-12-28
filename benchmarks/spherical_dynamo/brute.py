"""Independent check of the reduced formula: direct 3-D quadrature with explicit Cartesian vector fields (no 3j symbols, no reduced amplitudes).
For u of degree lu (m=mu) and full multiplets A,B: V*sum_{ma,mb}|int u.(sym A x curl B)|^2 compared with V*T^2/(2lu+1)."""
import numpy as np,sys
from scipy.special import spherical_jn as j,sph_harm_y
from math import sqrt,pi
nr,nt,nf=40,28,56
x,w=np.polynomial.legendre.leggauss(nr);r=(x+1)/2;wr=w/2*r*r
c,wc=np.polynomial.legendre.leggauss(nt);ph=np.arange(nf)*2*pi/nf
th=np.arccos(c);TH,PH=np.meshgrid(th,ph,indexing='ij');st=np.sin(TH)
def ang(l,m):
    """Y, dY/dtheta, (1/sin) dY/dphi"""
    Y,g=sph_harm_y(l,m,TH,PH,diff_n=1)
    return Y,g[...,0],1j*m*Y/st
def T(l,m,f):            # curl(x f Y) = f * (grad Y x x): components (r,theta,phi)
    Y,a,b=ang(l,m);z=np.zeros_like(Y);return np.stack([f[:,None,None]*q for q in(z,b,-a)])
def P(l,m,f,dg):         # curl curl(x f Y): (L f/r Y, (rf)'/r dY)
    Y,a,b=ang(l,m);return np.stack([(l*(l+1)*f/r)[:,None,None]*Y,(dg/r)[:,None,None]*a,(dg/r)[:,None,None]*b])
W=wr[:,None,None]*wc[None,:,None]*2*pi/nf
ip=lambda a,b:(a.conj()*b*W).sum()
from scipy.optimize import brentq
def zero(l,t,i):
    f=(lambda k:j(l,k)) if t=='T' else (lambda k:j(l,k)+k*j(l,k,True))
    g=np.linspace(l*.6+.5,l+30,2000);v=f(g);s=np.where(v[:-1]*v[1:]<0)[0][i];return brentq(f,g[s],g[s+1],xtol=1e-14)
def mag(l,t,i):
    k=zero(l,t,i);f=j(l,k*r);d=f+k*r*j(l,k*r,True);o=[]
    for m in range(-l,l+1):
        a=T(l,m,f);b=P(l,m,f,d);E,C=(a,b) if t=='T' else (b,k*k*a);n=sqrt(ip(C,C).real);o.append((E/n,C/n))
    return k,o
def vel(l,t,m):          # an explicit no-slip field, normalised by |curl u|^2 = |grad u|^2 computed from its own curl
    if t=='T': f=r**l*(1-r*r);d=(l+1)*r**l-(l+3)*r**(l+2);u=T(l,m,f);cu=P(l,m,f,d)
    else:
        f=r**l*(1-r*r)**2;d=(l+1)*r**l-2*(l+3)*r**(l+2)+(l+5)*r**(l+4)
        L=l*(l+1);lap=(2*-(2*(2*l+3)))*r**l+ (4*(2*l+5))*r**(l+2)  # Laplacian_l f
        u=P(l,m,f,d);cu=T(l,m,-lap)
    return u/sqrt(ip(cu,cu).real)
sys.path.insert(0,'.')
import mid_cert as mc,modes,ub
from flint import ctx
rng=[(1,'P',0,'P','P',1,2,0,1),(2,'T',1,'T','P',2,2,0,1),(3,'P',1,'P','P',2,3,1,0),(1,'T',1,'P','P',2,2,0,1),(2,'T',0,'T','T',2,1,0,1),(3,'P',1,'T','P',2,2,1,0),(2,'P',0,'T','T',2,2,0,1),(4,'T',3,'P','T',3,3,2,2),(2,'T',1,'T','P',2,1,0,1)]
D=20;NR=60;gx,gw=ub.gauss(NR)
for lu,tu,mu,ta,tb,la,lb,ia,ib in rng:
    u=vel(lu,tu,mu);ka,A=mag(la,ta,ia);kb,B=mag(lb,tb,ib)
    s=0
    for Ea,Ca in A:
        for Eb,Cb in B:
            F=np.cross(Ea,Cb,axis=0)+np.cross(Eb,Ca,axis=0);s+=abs(((u.conj()*F).sum(0)*W).sum()/2)**2
    # reduced formula with the same u = first element of the certified basis
    ub.basis;Ua,Ub,_=ub.basis(lu,tu,D,gx);ctx.prec=200
    U1=np.array([float(v.mid()) for v in Ub[0]]);U0=np.array([float(v.mid()) for v in Ua[0]])
    Wg=np.array([float((a*b*b).mid()) for a,b in zip(gw,gx)])
    def md(l,t,k):
        from flint import arb
        K=[z for z in modes.roots(l,t,k+1.) if abs(float(z.mid())-k)<1e-6][0];L=l*(l+1);n=1/modes.norm2(l,t,K).sqrt();q=[[],[],[]]
        for z in gx:
            z=z.mid();S,d=modes.SS(l,K*z);f=S/(K*z)
            for a,b in zip(q,(arb(L).sqrt()*f*n,L*f/z*n,arb(L).sqrt()*d/z*n)): a.append(float(b.mid()))
        T1,P0,P1=map(np.array,q);return ((None,T1),(P0,P1)) if t=='T' else ((P0,P1),(None,T1*k*k))
    Ea,Ca=md(la,ta,ka);Eb,Cb=md(lb,tb,kb);e,cc=mc.coef(lu,la,lb);S=mc.SIG;t=0
    sg=-1 if ta!=tb else 1
    for Xa,sa,Xb,sb,s0 in((Ea,S[ta],Cb,S[mc.FL[tb]],1),(Ca,S[mc.FL[ta]],Eb,S[tb],-sg)):
        for (iu,i1,i2),v in zip(((0,1,1),(1,0,1),(1,1,0)),mc.kinds(e,cc,S[tu],sa,sb)):
            if (tu=='T' and iu==0) or Xa[i1] is None or Xb[i2] is None: continue
            t+=float(v.mid())*s0*(Wg*(U0,U1)[iu]*Xa[i1]*Xb[i2]).sum()
    print(lu,tu,mu,'|',la,ta,ia,'|',lb,tb,ib,' direct %.12e  reduced %.12e'%(s,(t/4)**2/(2*lu+1)),flush=True)
