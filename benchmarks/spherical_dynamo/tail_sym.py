"""Same algebra as tail_exact.py with symbolic l: exponents a+b*l stored as (a,b). Prints G_l = r*c1 + r^(2l-2)*(A s^2 + B s + C), s=1-r^2."""
import sympy as sp
l=sp.symbols('l',positive=True)
E=lambda p:p[0]+p[1]*l
def norm(o): 
    o={a:sp.cancel(c) for a,c in o.items()};return {a:c for a,c in o.items() if c!=0}
def add(*ps):
    o={}
    for p in ps:
        for a,c in p.items(): o[a]=o.get(a,0)+c
    return norm(o)
def mul(p,q):
    o={}
    for a,c in p.items():
        for b,d in q.items():
            k=(a[0]+b[0],a[1]+b[1]); o[k]=o.get(k,0)+c*d
    return norm(o)
def sc(p,s): return norm({a:c*s for a,c in p.items()})
def der(p): return norm({(a[0]-1,a[1]):c*E(a) for a,c in p.items()})
def mon(a,c=1): return {a if isinstance(a,tuple) else (a,0):sp.sympify(c)}
def sh(a,n): return (a[0]+n,a[1])
IN=(1,1);OUT=(0,-1);I=sp.Integer
def quad(psi,rho,beta,neumann,order):
    ins={IN:psi};out={OUT:rho,IN:sc(rho,beta)};L=l*(l+1);wi,wo=ins,out
    if order:
        pi,po={},{}
        for src,dst in((ins,pi),(out,po)):
            for a,c in src.items(): b=sh(a,2);dst[b]=sc(c,-1/(E(b)*(E(b)-1)-L))
        ev=lambda P,d:add(*[mul(c,mon(sh(a,-d),E(a) if d else 1)) for a,c in P.items()])
        b=add(*[sc(c,E(a)) for a,c in po.items()]) if neumann else add(*po.values())
        e=l/(l+1) if neumann else I(-1);f=sc(b,-1/(l+1) if neumann else -1)
        J0=add(ev(po,0),sc(ev(pi,0),-1));J1=add(ev(po,1),sc(ev(pi,1),-1))
        X=sc(add(mul(mon(1),J1),sc(J0,l)),1/(2*l+1));Y=add(X,sc(J0,-1))
        c2=mul(Y,mon((0,1)));c3=add(sc(c2,e),f);c1=add(mul(X,mon((-1,-1))),c3)
        pi[IN]=add(pi.get(IN,{}),c1);po[OUT]=add(po.get(OUT,{}),c2);po[IN]=add(po.get(IN,{}),c3);wi,wo=pi,po
    tot=[]
    for a,c in ins.items():
        for b,d in wi.items(): k=(a[0]+b[0]+1,a[1]+b[1]);tot.append(mul(mul(c,d),mon(k,1/E(k))))
    for a,c in out.items():
        for b,d in wo.items():
            k=(a[0]+b[0]+1,a[1]+b[1]);n=E(k);tot.append(mul(mul(c,d),add(mon(0,1/n),mon(k,-1/n))))
    return add(*tot)
def kern():
    i=1/(2*l+1);rho=mon(IN,i);be=l/(l+1)
    psiD=add(mon(OUT,i),mon(IN,-i));psiN=add(mon(OUT,i),mon(IN,i*be))
    A=quad(psiD,rho,I(-1),False,0);C=quad(psiN,rho,be,True,1);Cd=quad(der(psiN),der(rho),be,True,1)
    gR=mul(C,mon(-4,l*(l+1)*(2*l+1)));gT=add(mul(A,mon(-2,(2*l+1)/2)),mul(Cd,mon(-2,(2*l+1)/2)))
    return gR,gT
if __name__=='__main__':
    for n,g in zip('RT',kern()):
        print(n,{k:sp.factor(c) for k,c in g.items()})
        c={k:v for k,v in g.items() if k!=(1,0)}
        assert set(c)<={(2,2),(0,2),(-2,2)}
        x,y,z=[c.get(k,I(0)) for k in((2,2),(0,2),(-2,2))]
        # x r^4+y r^2+z with r^2=1-s : x s^2 -(2x+y) s + (x+y+z)
        f=[g[1,0],x,-(2*x+y),x+y+z]
        for m,q in zip(('c1','A','B','C'),f): q=sp.factor(q);print(' ',n,m,'=',q)
        from tail_exact import kernels
        for L in(1,2,3,7,50):
            ex=kernels(L)['RT'.index(n)]
            for k,v in g.items():
                q=sp.Rational(str(ex.get(k[0]+k[1]*L,0)));assert sp.simplify(v.subs(l,L)-q)==0,(L,k)
        print(' matches the exact rational kernels for l=1,2,3,7,50')
