"""Second program for joint.py (signed weights): plain double precision, own Bessel, coupling and velocity code.
joint_mid.py K part nparts T1,P1|all LAMBDA"""
import os,sys
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np,time
from math import pi,sqrt
from fractions import Fraction
from bess import jl_all,modes
F=[1]
for i in range(1,1000):F.append(F[-1]*i)
def w3sq(a,b,c,m1,m2,m3):
    lo=max(0,b-c-m1,a-c+m2);hi=min(a+b-c,a-m1,b+m2)
    if hi<lo: return 0.
    # sum_k (-1)^k prod ratios -> evaluate by Horner from the end
    h_n,h_d=1,1
    for k in range(hi-1,lo-1,-1):
        rn=(a+b-c-k)*(a-k-m1)*(b-k+m2);rd=(k+1)*(c-b+k+1+m1)*(c-a+k+1-m2)
        h_n,h_d=rd*h_d-rn*h_n,rd*h_d
    k=lo;d=F[k]*F[c-b+k+m1]*F[c-a+k-m2]*F[a+b-c-k]*F[a-k-m1]*F[b-k+m2]
    n=F[a+b-c]*F[a-b+c]*F[-a+b+c]*F[a+m1]*F[a-m1]*F[b+m2]*F[b-m2]*F[c+m3]*F[c-m3]
    return float(Fraction(n*h_n*h_n,F[a+b+c+1]*d*d*h_d*h_d)) if h_n else 0.
def ang(l,a,b):
    """sum over m_a,m_b (fixed m) of |A|^2 (even) or |E|^2 (odd), signs irrelevant: one reduced number per triple"""
    p=(2*l+1)*(2*a+1)*(2*b+1)/(4*pi)/(2*l+1)
    if (l+a+b)%2==0: return p*w3sq(l,a,b,0,0,0)
    return p*l*(l+1)*a*(a+1)*w3sq(l,a,b,1,-1,0)
def fields(K,r):
    M=modes(K);lm=max(k[0] for k in M);out={}
    allk=np.concatenate(list(M.values()));J=jl_all(lm+1,np.outer(allk,r));p=0
    for (l,t),k in M.items():
        n=len(k);j=J[l,p:p+n];j1=J[l+1,p:p+n];p+=n;L=l*(l+1);x=k[:,None]*r;dq=((l+1)*j-x*j1)/r       # (r f)'/r, f=j_l(kr)
        jk=jl_all(l+1,k)[[l,l+1]]
        # int_0^1 f^2 r^2 dr, closed form for j_l: 1/2[j_l^2 - j_{l-1}j_{l+1}]
        jm=(2*l+1)/k*jk[0]-jk[1];I=.5*(jk[0]**2-jm*jk[1])
        Tn=L*I;c=1/np.sqrt(k*k*Tn if t==0 else k**4*Tn);c=c[:,None]
        # triples (radial, grad, rotated-grad)
        T=(None,None,-j);P=(L*j/r,dq,None);z=lambda X,s:tuple(None if v is None else v*c*s for v in X)
        out[l,t]=(k,z(T,1),z(P,1)) if t==0 else (k,z(P,1),z(T,k[:,None]**2))
    return out
def ubasis(l,t,n,r,w):
    """r^l (1-r^2)^p P_i^{(2p,l+1/2)}(2r^2-1), orthonormalised numerically in the curl product; returns (rad,grad,rot) rows"""
    p=1+t;al=2.*p;be=l+.5;y=2*r*r-1
    def jac(a,b,n):
        P=[np.ones_like(y),(a+1)+(a+b+2)*(y-1)/2]
        for k in range(2,n):
            c=2*k+a+b;P.append(((c-1)*(c*(c-2)*y+a*a-b*b)*P[-1]-2*(k+a-1)*(k+b-1)*c*P[-2])/(2*k*(k+a+b)*(c-2)))
        return np.array(P[:n])
    i=np.arange(n);P0=jac(al,be,n);z=np.zeros((1,len(r)))
    P1=np.vstack([z,jac(al+1,be+1,n)])[:n]*((i+al+be+1)/2)[:,None];P2=np.vstack([z,z,jac(al+2,be+2,n)])[:n]*((i+al+be+1)*(i+al+be+2)/4)[:,None]
    # g=(1-r^2)^p P ; derivatives in r
    q=1-r*r;dP=4*r*P1;ddP=4*P1+16*r*r*P2
    g=q**p;dg=-2*p*r*q**(p-1);ddg=-2*p*q**(p-1)+(4*p*(p-1)*r*r if p>1 else 0)
    G=g*P0;dG=dg*P0+g*dP;ddG=ddg*P0+2*dg*dP+g*ddP
    s=np.exp(l*np.log(r));f=s*G;L=l*(l+1);rf1=s*((l+1)*G+r*dG)          # f, (rf)'
    lap=s*(ddG+(2*l+2)/r*dG)                                            # Delta_l f
    if t==0: C=np.concatenate([L*f,sqrt(L)*rf1],1);W=np.concatenate([w,w])
    else: C=sqrt(L)*lap*r;W=w
    sc=1/np.sqrt((C*C*W).sum(1));A=(C*sc[:,None]*np.sqrt(W)).T
    Q,R=np.linalg.qr(A);X=np.linalg.inv(R).T*sc                          # rows: orthonormal combos
    return (None,None,-X@f) if t==0 else (X@(L*f/r),X@(rf1/r),None)
TG=[.3,.35,.4,.45,.5,.55,.6,.65,.7,.8]
def Rmid(l,t,fam,LAM,K,n,r,w):
    U=ubasis(l,t,n,r,w);W=w*r*r;Lu=l*(l+1);UW=[None if v is None else v*W for v in U]
    R=[np.zeros((n,n)) for _ in(0,1)]
    for (a,ta),(ka,Ea,Ja) in fam.items():
        La=a*(a+1)
        for (b,tb),(kb,Eb,Jb) in fam.items():
            if (b,tb)<(a,ta) or abs(a-b)>l or a+b<l: continue
            Lb=b*(b+1);even=(l+a+b)%2==0;T=0.
            # e = 1/2 [ u.(Ea x Jb) + u.(Eb x Ja) ]; products written as (u comp, a comp, b comp, coefficient)
            for X,Y,sg in((Ea,Jb,1),(Ja,Eb,-1)):     # u.(Eb x Ja) = -u.(Ja x Eb)
                if even: # A parts: r.(X1 x X2) -> (a1 b2 - b1 a2) * C_{third;12}
                    cu,ca,cb=(La+Lb-Lu)/2,(Lb+Lu-La)/2,(Lu+La-Lb)/2
                    terms=[(0,1,2,cu),(0,2,1,-cu),(2,0,1,ca),(1,0,2,-ca),(1,2,0,cb),(2,1,0,-cb)]
                    # uc (X x Y): a_X b_Y - b_X a_Y ; Xc (Y x u): a_Y b_u - b_Y a_u ; Yc (u x X): a_u b_X - b_u a_X
                else: terms=[(0,1,1,1),(0,2,2,1),(1,0,1,1),(2,0,2,1),(1,1,0,1),(2,2,0,1)]
                for i,j,k,cf in terms:
                    if UW[i] is None or X[j] is None or Y[k] is None or cf==0: continue
                    T=T+(sg*cf*.5)*((X[j][:,None,:]*Y[k][None,:,:]).reshape(-1,len(r))@UW[i].T)
            if np.isscalar(T): continue
            g=ang(l,a,b)*(1 if (a,ta)==(b,tb) else 2)
            low=lambda k:k*k<LAM
            wLH=np.zeros((len(ka),len(kb)));wHH=wLH.copy()
            for p in range(len(ka)):          # explicit sum over the two orders of the pair
                for x,y in((ka[p],kb),(kb,ka[p])):
                    lx=np.broadcast_to(low(x),kb.shape);ly=np.broadcast_to(low(y),kb.shape);c=np.broadcast_to((y/K)**2,kb.shape)
                    wLH[p]+=np.where(lx,np.where(ly,0,1)-c,0)/2;wHH[p]+=np.where(lx,0,np.where(ly,0,1)-2*c)/2
            R[0]+=g*(T.T*wLH.ravel())@T;R[1]+=g*(T.T*wHH.ravel())@T
    return [4*pi/3*max(0,np.linalg.eigvalsh(R[0]+t_*R[1])[-1]) for t_ in TG]
if __name__=='__main__':
    K=float(sys.argv[1]);pt,npt=int(sys.argv[2]),int(sys.argv[3]);LAM=float(sys.argv[5])
    N=int(1.45*K)+130;x,w=np.polynomial.legendre.leggauss(N);r=(x+1)/2;w=w/2;fam=fields(K,r);lm=max(k[0] for k in fam)
    todo=[(l,t) for l in range(1,2*lm+1) for t in(0,1)]
    if sys.argv[4]!='all': todo=[(int(s[1:]),'TP'.index(s[0])) for s in sys.argv[4].split(',')]
    for l,t in todo[pt::npt]:
        t0=time.time();n=max(4,int((2.7*K-l)/2)+4);print(l,'TP'[t],n,*('%.9f'%v for v in Rmid(l,t,fam,LAM,K,n,r,w)),'%.0fs'%(time.time()-t0),flush=True)
