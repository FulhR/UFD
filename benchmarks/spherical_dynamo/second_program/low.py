"""Independent check of the low block: (1) S in the stored certificate is a zero form on real fields, (2) lambda_max(G+S)<=mu^2 with G computed here,
(3) lower estimate of mu_LL by ascent.  Everything from own Bessel, coupling and velocity code.
low.py certificate.bin Lambda [ascents]"""
import struct,sys
import numpy as np
from math import pi,sqrt,lgamma
from fractions import Fraction
from functools import lru_cache
from mid import fields,ubasis,F as FC
def cg(a,al,b,be,c):
    ga=al+be
    if abs(ga)>c or abs(al)>a or abs(be)>b or c<abs(a-b) or c>a+b: return 0.
    s=0
    for k in range(max(0,b-c-al,a-c+be),min(a+b-c,a-al,b+be)+1):
        s+=Fraction((-1)**k,FC[k]*FC[a+b-c-k]*FC[a-al-k]*FC[b+be-k]*FC[c-b+al+k]*FC[c-a-be+k])
    p=Fraction((2*c+1)*FC[c+a-b]*FC[c-a+b]*FC[a+b-c]*FC[c+ga]*FC[c-ga]*FC[a-al]*FC[a+al]*FC[b-be]*FC[b+be],FC[a+b+c+1])
    return (1 if s>0 else -1)*sqrt(p*s*s) if s else 0.
LM=17;x,w=np.polynomial.legendre.leggauss(60);st=np.sqrt(1-x*x)
def alp(l,m): # normalised P_lm with Condon-Shortley, m>=0, value and theta derivative
    def P(l,m):
        if l<m: return 0*x
        p=np.ones_like(x)
        for k in range(1,m+1): p=-p*(2*k-1)*st
        if l==m: return p
        q=x*(2*m+1)*p
        for n in range(m+2,l+1): p,q=q,((2*n-1)*x*q-(n+m-1)*p)/(n-m)
        return q
    N=sqrt((2*l+1)/(4*pi))*np.exp(.5*(lgamma(l-m+1)-lgamma(l+m+1)));p=P(l,m)*N
    return p,(l*x*p-(l+m)*(P(l-1,m)*N if l>m else 0))/st
@lru_cache(None)
def Y(l,m):
    p,d=alp(l,abs(m));s=(-1)**m if m<0 else 1
    return s*p,s*d
@lru_cache(None)
def ang(a,b,J):
    """even: sum CG int YJ0 Ya Yb ; odd: i * real number of sum CG int YJ0 r.(grad Ya x grad Yb)"""
    s=0.;y=Y(J,0)[0]
    for m in range(-min(a,b),min(a,b)+1):
        A,dA=Y(a,m);B,dB=Y(b,-m);c=cg(a,m,b,-m,J)
        s+=c*2*pi*np.sum(w*y*(A*B if (a+b+J)%2==0 else -m/st*(dA*B+A*dB)))
    return s
def main(path,Lam):
    xr,wr=np.polynomial.legendre.leggauss(160);r=(xr+1)/2;wr=wr/2;fam=fields(sqrt(Lam),r);V=4*pi/3
    sh=sorted((k,l,t,n) for (l,t),v in fam.items() for n,k in enumerate(v[0]));Sn=len(sh)
    cp=lambda i,e:[None if q is None else q[sh[i][3]] for q in fam[sh[i][1],sh[i][2]][1+e]]
    E=[cp(i,0) for i in range(Sn)];C=[cp(i,1) for i in range(Sn)];par=[(-1)**(l+t) for _,l,t,_ in sh];ls=[s[1] for s in sh]
    blocks={}
    for i in range(Sn):
        for j in range(i,Sn):
            for J in range(abs(ls[i]-ls[j]),ls[i]+ls[j]+1):
                if i==j and J%2: continue
                blocks.setdefault((J,par[i]*par[j]),[]).append((i,j))
    U={}
    def red(J,t,i,j):
        if (J,t) not in U: U[J,t]=[None if q is None else q*wr*r*r for q in ubasis(J,t,40,r,wr)]
        u=U[J,t];a,b=ls[i],ls[j];La,Lb,Lu=a*(a+1),b*(b+1),J*(J+1);o=0.
        for X,Yv,sg in((E[i],C[j],1),(C[i],E[j],-1)):
            if (a+b+J)%2==0:
                cu,ca,cb=(La+Lb-Lu)/2,(Lb+Lu-La)/2,(Lu+La-Lb)/2;T=[(0,1,2,cu),(0,2,1,-cu),(2,0,1,ca),(1,0,2,-ca),(1,2,0,cb),(2,1,0,-cb)]
            else: T=[(0,1,1,1),(0,2,2,1),(1,0,1,1),(2,0,2,1),(1,1,0,1),(2,2,0,1)]
            for p,q,s,c in T:
                if u[p] is not None and X[q] is not None and Yv[s] is not None: o=o+sg*c*(u[p]@(X[q]*Yv[s]))
        return o*ang(a,b,J)
    G={}
    for (J,p),pl in blocks.items():
        M=np.zeros((40,len(pl)))
        if J:
            t=0 if -p==(-1)**J else 1
            for c,(i,j) in enumerate(pl):
                z=red(J,t,i,j)              # full symmetrised pair (i,j)+(j,i)
                M[:,c]=z*(.5 if i==j else 1/sqrt(2))
                if (ls[i]+ls[j]+J)%2: M[:,c]*=-1   # i * i^1 = -1 (the odd angular factor is i*real, column phase +i)
        G[J,p]=V*M.T@M
    print('blocks',len(G),'shells',Sn,'HS-type bound mu(no S) %.6f'%sqrt(max(np.linalg.eigvalsh(g)[-1] for g in G.values())))
    f=open(path,'rb');mg,lam,nu,nb,mu,Rm=struct.unpack('<idiidd',f.read(36));print('certificate Lambda',lam,'Nu',nu,'blocks',nb,'mu stated %.9f'%mu);S={}
    for _ in range(nb):
        J,p,n=struct.unpack('<3i',f.read(12));S[J,p]=np.frombuffer(f.read(8*n*n)).reshape(n,n);assert n==len(blocks[J,p]),(J,p,n,len(blocks[J,p]))
    assert set(S)==set(blocks) and not f.read(1)
    top=max((np.linalg.eigvalsh(G[k]+S[k])[-1],k) for k in S);print('own G + S: sqrt(lambda_max) %.9f'%sqrt(top[0]),'block',top[1],' below the proved cap:',top[0]<={200:.037921,400:.038513}.get(Lam,mu)**2, 'asym',max(abs(s-s.T).max() for s in S.values()),'norm S %.3f mu^2'%(max(abs(np.linalg.eigvalsh(s)).max() for s in S.values())/top[0]))
    CG={(a,b,J):np.array([[cg(a,m,b,M-m,J) if abs(M-m)<=b else 0. for m in range(-a,a+1)] for M in range(-J,J+1)]) for a in set(ls) for b in set(ls) for J in range(abs(a-b),a+b+1)}
    def vec(c):
        out={}
        for (J,p),pl in blocks.items():
            v=np.zeros((2*J+1,len(pl)),complex)
            for q,(i,j) in enumerate(pl):
                a,b=ls[i],ls[j];W=CG[a,b,J];M=np.arange(-J,J+1)[:,None];mb=M-np.arange(-a,a+1);ok=abs(mb)<=b
                v[:,q]=(W*c[i]*np.where(ok,c[j][np.clip(mb+b,0,2*b)],0)).sum(1)*(1 if i==j else sqrt(2))*(-1j)**((a+b+J)%2)
            out[J,p]=v
        return out
    form=lambda D,v:sum(np.einsum('mi,ij,mj->',v[k].conj(),D[k],v[k]).real for k in v)
    rng=np.random.default_rng(5)
    def rnd(real=True,scale=None):
        c=[]
        for i,l in enumerate(ls):
            z=rng.normal(size=2*l+1)+1j*rng.normal(size=2*l+1)
            if real: s=(-1.)**np.arange(-l,l+1);z=(z+s*z[::-1].conj())/2
            c.append(z*(1 if scale is None else scale[i]))
        n=sqrt(sum((abs(z)**2).sum() for z in c));return [z/n for z in c]
    for tr in range(6):
        sc=None if tr<3 else np.exp(rng.normal(size=Sn)*2);v=vec(rnd(True,sc));print('real field: Parseval-1 %.1e'%(sum((abs(q)**2).sum() for q in v.values())-1),' v*Sv/mu^2 %.2e'%(form(S,v)/mu**2),' v*Gv/mu^2 %.4f'%(form(G,v)/mu**2))
    v=vec(rnd(False));print('control, field not real: v*Sv/mu^2 %.2e'%(form(S,v)/mu**2))
    # ascent of F over real c by power-type iteration using numerical gradient through linearisation c -> B(c,c)
    best=0
    def grad(c,v):
        g=[np.zeros(2*l+1,complex) for l in ls]
        for (J,p),pl in blocks.items():
            h=v[J,p]@G[J,p]      # dF = 2 Re sum conj(h) dv
            for q,(i,j) in enumerate(pl):
                a,b=ls[i],ls[j];W=CG[a,b,J]*(1 if i==j else sqrt(2))*(-1j)**((a+b+J)%2);M=np.arange(-J,J+1)[:,None];mb=M-np.arange(-a,a+1);ok=abs(mb)<=b;ix=np.clip(mb+b,0,2*b)
                Z=W*ok*h[:,q].conj()[:,None]
                g[i]+=(Z*c[j][ix]).sum(0).conj()
                t=np.zeros(2*b+1,complex);np.add.at(t,ix,Z*c[i][None,:]);g[j]+=t.conj()
        out=[]
        for l,z in zip(ls,g): s=(-1.)**np.arange(-l,l+1);out.append((z+s*z[::-1].conj())/2)
        return out
    for tr in range(int(sys.argv[3]) if len(sys.argv)>3 else 3):
        c=rnd(True,np.array([1/s[0]**1.5 for s in sh]));old=0
        for it in range(120):
            v=vec(c);val=form(G,v);g=grad(c,v);n=sqrt(sum((abs(z)**2).sum() for z in g));c=[z/n+.3*y for z,y in zip(g,c)];n=sqrt(sum((abs(z)**2).sum() for z in c));c=[z/n for z in c]
            if val-old<1e-7*val and it>20: break
            old=val
        best=max(best,val);print('ascent',tr,it,'mu >= %.6f'%sqrt(val),flush=True)
    print('bracket: %.6f <= mu_LL <= certificate'%sqrt(best))
main(sys.argv[1],float(sys.argv[2]))
