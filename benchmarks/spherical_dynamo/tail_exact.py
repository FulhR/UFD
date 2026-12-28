"""Exact kernels G_l(r): sums over ALL radial modes n of E E^T / k^2 for degree l, as rational polynomials in r.
E is a pseudo-vacuum curl-curl eigenfield of the unit ball with unit |curl E| (unnormalised L2)."""
from flint import fmpq
def add(*ps):
    o={}
    for p in ps:
        for a,c in p.items(): o[a]=o.get(a,fmpq(0))+c
    return {a:c for a,c in o.items() if c!=0}
def mul(p,q):
    o={}
    for a,c in p.items():
        for b,d in q.items(): o[a+b]=o.get(a+b,fmpq(0))+c*d
    return {a:c for a,c in o.items() if c!=0}
def sc(p,s): return {a:c*s for a,c in p.items()}
def der(p): return {a-1:c*a for a,c in p.items() if a}
def mon(a,c=1): return {a:fmpq(c) if not isinstance(c,fmpq) else c}
def quad(l,psi,rho,beta,neumann,order):
    """<w, A^{-order} w>, w = psi(r) t^(l+1) on t<r, rho(r)(t^-l + beta t^(l+1)) on t>r;
    A = -d2/dt2 + l(l+1)/t^2 on (0,1), w regular at 0, w'(1)=0 (neumann) or w(1)=0. Result: Laurent polynomial in r."""
    ins={l+1:psi}; out={-l:rho,l+1:sc(rho,beta)}       # t-power -> polynomial in r
    L=l*(l+1); wi,wo=ins,out
    if order==1:
        pi={};po={}
        for src,dst in((ins,pi),(out,po)):
            for a,c in src.items(): dst[a+2]=sc(c,fmpq(-1,(a+2)*(a+1)-L))
        # add c1 t^(l+1) inside; c2 t^-l + c3 t^(l+1) outside
        ev=lambda P,d:add(*[mul(c,mon(a-d,(a if d else 1))) for a,c in P.items()])      # value/derivative at t=r
        if neumann: b=add(*[sc(c,fmpq(a)) for a,c in po.items()])
        else: b=add(*po.values())
        # outer bc: neumann: b - l c2 + (l+1) c3 = 0 ; dirichlet: b + c2 + c3 = 0  -> c3 = e*c2 + f
        e=fmpq(l,l+1) if neumann else fmpq(-1); f=sc(b,fmpq(-1,l+1) if neumann else fmpq(-1))
        # jumps at r: (c1-c3) r^(l+1) - c2 r^-l = J0 ; (c1-c3)(l+1) r^l + l c2 r^(-l-1) = J1
        J0=add(ev(po,0),sc(ev(pi,0),fmpq(-1)));J1=add(ev(po,1),sc(ev(pi,1),fmpq(-1)))
        # multiply second by r: (l+1)X + l Y = r J1, X - Y = J0, X=(c1-c3) r^(l+1), Y=c2 r^-l
        X=sc(add(mul(mon(1),J1),sc(J0,fmpq(l))),fmpq(1,2*l+1)); Y=add(X,sc(J0,fmpq(-1)))
        c2=mul(Y,mon(l)); c3=add(sc(c2,e),f); c1=add(mul(X,mon(-l-1)),c3)
        pi[l+1]=add(pi.get(l+1,{}),c1); po[-l]=add(po.get(-l,{}),c2); po[l+1]=add(po.get(l+1,{}),c3)
        wi,wo=pi,po
    tot=[]
    for a,c in ins.items():
        for b,d in wi.items(): tot.append(mul(mul(c,d),mon(a+b+1,fmpq(1,a+b+1))))
    for a,c in out.items():
        for b,d in wo.items():
            n=a+b+1
            assert n!=0,(l,a,b)
            tot.append(mul(mul(c,d),add(mon(0,fmpq(1,n)),mon(n,fmpq(-1,n)))))
    return add(*tot)
def kernels(l):
    """returns (gR,gT) times 4*pi: radial and (each) tangential diagonal entries of sum_{m,n} E E^T/k^2"""
    i=fmpq(1,2*l+1)
    psiD=add(mon(-l,i),mon(l+1,-i));rho=mon(l+1,i);be=fmpq(l,l+1);psiN=add(mon(-l,i),mon(l+1,i*be))
    A=quad(l,psiD,rho,fmpq(-1),False,0)                              # toroidal: q=r f, f^2=q^2/r^2
    C=quad(l,psiN,rho,be,True,1); Cd=quad(l,der(psiN),der(rho),be,True,1)
    gR=mul(C,mon(-4,fmpq(l*(l+1)*(2*l+1))))
    gT=add(mul(A,mon(-2,fmpq(2*l+1,2))),mul(Cd,mon(-2,fmpq(2*l+1,2))))
    return gR,gT
if __name__=='__main__':
    for l in(1,2,5): print(l,*kernels(l))
