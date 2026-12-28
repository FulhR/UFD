"""Exact sign checks of the l>=600 coefficient bounds used by tail.rest."""
import sympy as sp
l,x=sp.symbols('l x');q=sp.Rational
D=(2*l-3)*(2*l-1)*(2*l+3)*(2*l+5);t3=2*l+3;t5=2*l+5
c={'R':(6*l*(l+1)/D, l**2*(l+2)/(t3**2*t5), 3*l*(2*l**3+l**2-9*l-5)/((l+1)*(2*l-1)*t3**2*t5), 3*l**2*(4*l**3-14*l**2-56*l-23)/((l+1)**2*D*t3)),
   'T':(5*l*(l+1)/D,(l**4+12*l**3+39*l**2+46*l+15)/(2*(l+1)*t3**2*t5),-5*l*(l+1)/(2*(2*l-1)*t3*t5),-5*l*(l+1)/D)}
b=(q(38,100)/l**2,q(13,100),q(4,10)/l,q(4,10)/l**2)
from tail_sym import kern,l as L
for n,g in zip('RT',kern()):                                  # coefficients equal the derived kernels
    X,Y,Z=g[2,2],g[0,2],g[-2,2]
    for u,v in zip((g[1,0],X,-(2*X+Y),X+Y+Z),c[n]): assert sp.simplify(u.subs(L,l)-v)==0
def nonneg(e):
    n,d=sp.fraction(sp.together(e.subs(l,x+600)))
    return all(all(k>0 for k in sp.Poly(sp.expand(p),x).coeffs()) for p in(n,d)) or all(all(k<0 for k in sp.Poly(sp.expand(p),x).coeffs()) for p in(n,d))
for n in 'RT':
    for i,(u,v) in enumerate(zip(c[n],b)):
        assert nonneg(v-u),(n,i); assert nonneg(v+u),(n,i)
    assert nonneg(c[n][1])
# sums over l>L0=600: sum 1/l^2<=1/L0; sum t^(l-1) s^2 = s t^L0; (B/l) sum t^(l-1) s <= t^L0/L0; sum t^(l-1)/l^2 <= t^L0/L0
print('coefficient bounds for l>=600: OK')
