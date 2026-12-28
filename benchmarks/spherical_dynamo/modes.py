"""Certified pseudo-vacuum magnetic modes of the unit ball with k <= K (ball arithmetic).
S_l(y)=y j_l(y).  T modes: S_l(k)=0.  P modes: S_l'(k)=0.  All have k^2 > l(l+1) (Rayleigh quotient)."""
from flint import arb,ctx
from math import sqrt
ctx.prec=200
HP=arb.pi()/2
def S(l,y): return (HP*y).sqrt()*y.bessel_j(arb(2*l+1)/2)
def SS(l,y):
    """S and S' (Taylor form when y is not exact: Arb's Bessel balls blow up with the radius)"""
    if float(y.rad())!=0: return taylor(l,y.mid(),float(y.rad())*(1+1e-9))
    a=S(l,y); return a,(l+1)*a/y-S(l+1,y)
def taylor(l,m,h):
    """balls containing S,S' on [m-h,m+h]; uses S''=(L/y^2-1)S and |j_l|<=1/sqrt(2l+1)"""
    L=l*(l+1);Y=arb(m,h); a,b=SS(l,m); w=L/(Y*Y)-1; h=arb(h);I=arb(0,1)
    Yu=Y.abs_upper(); Bs=Yu/arb(2*l+1).sqrt()
    if float(Yu)<1:                                    # |j_l(y)|<=y^l/(2l+1)!! (DLMF 10.14.4)
        z=Yu
        for i in range(1,l+1): z=z*Yu/(2*i+1)
        Bs=min(Bs,z,key=lambda t:float(t.upper()))
    Bs=Bs.abs_upper(); M2=w.abs_upper()*Bs
    A=a+I*(abs(b)*h+h*h/2*M2).abs_upper()
    B1=(abs(b)+h*M2).abs_upper(); M3=(w.abs_upper()*B1+(2*L/(Y*Y*Y)).abs_upper()*Bs)
    B=b+I*(abs((L/(m*m)-1)*a)*h+h*h/2*M3).abs_upper()
    return A,B
def fd(l,t,y):
    a,b=SS(l,y); return (a,b) if t=='T' else (b,(arb(l*(l+1))/(y*y)-1)*a)
def iv(a,b): return arb((a+b)/2,(b-a)/2*(1+1e-15)+1e-300)
def roots(l,t,K):
    """every zero in (sqrt(l(l+1)),K]; raises if completeness cannot be certified"""
    out=[]; st=[]
    a=sqrt(l*(l+1))*(1-1e-15); n=max(1,int((K-a)/1.0)+1); h=(K-a)/n
    if a>=K: return out
    pts=[a+i*h for i in range(n)]+[K]
    st=[(pts[i],pts[i+1]) for i in range(n)]
    while st:
        a,b=st.pop()
        if b-a<1e-9: raise RuntimeError(('undecided',l,t,a,b))
        f,d=fd(l,t,iv(a,b))
        if not f.contains(0): continue
        if d.contains(0): m=(a+b)/2; st+=[(a,m),(m,b)]; continue
        fa,fb=fd(l,t,arb(a))[0],fd(l,t,arb(b))[0]
        if fa.contains(0) or fb.contains(0): raise RuntimeError(('endpoint zero',l,t,a,b))
        if (fa>0)==(fb>0): continue
        # bisection then interval Newton
        pos=bool(fb>0)
        while b-a>1e-6:
            m=(a+b)/2;fm=fd(l,t,arb(m))[0]
            if (fm>0)==pos: b=m
            else: a=m
        X=iv(a-1e-9,b+1e-9)
        for _ in range(20):
            c=X.mid(); N=c-fd(l,t,c)[0]/fd(l,t,X)[1]
            if not N.overlaps(X): raise RuntimeError('newton')
            if N.rad()<X.rad(): X=N
        if float(X.rad())>1e-26: raise RuntimeError(("wide",l,t,X))
        # existence re-check by sign change at the ends
        e=arb(max(float(X.rad())*4,1e-30)); u,v=fd(l,t,(X.mid()-e).mid())[0],fd(l,t,(X.mid()+e).mid())[0]
        if not ((u<0 and v>0) or (u>0 and v<0)): raise RuntimeError(('sign',l,t,X))
        out.append(X.mid()+arb(0,1)*e.abs_upper())
    return sorted(out,key=lambda z:float(z.mid()))
def norm2(l,t,k):
    """|curl E|^2 for E=T(j_l(kr)Y) (T) or P(j_l(kr)Y) (P)"""
    L=l*(l+1); a,b=SS(l,k)
    return b*b*L/2 if t=='T' else (1-L/(k*k))*a*a*L*k*k/2
def all_modes(K):
    o={}
    for l in range(1,int(K)+1):
        for t in 'TP':
            z=roots(l,t,K)
            if z: o[l,t]=z
    return o
if __name__=='__main__':
    import sys,time;t0=time.time();K=float(sys.argv[1]);m=all_modes(K)
    print('K',K,'families',len(m),'radial modes',sum(map(len,m.values())),'with 2l+1:',sum((2*l+1)*len(z) for (l,t),z in m.items()),'max radius',max(float(k.rad()) for z in m.values() for k in z),'t %.1f'%(time.time()-t0))
    f=sorted(float(k.mid()) for z in m.values() for k in z)
    print('first',f[:3],'near 20:',[x for x in f if abs(x-20)<.1],'near sqrt200',[x for x in f if abs(x-200**.5)<.1],'last',f[-1])
