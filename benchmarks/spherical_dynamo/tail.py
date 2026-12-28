"""Certified upper bound of R_tail(K) (mu^2 units).  tail.py K part nparts"""
import sys
from modes import *
from math import pi as PI
def G(l,r,s,p):
    """(gR,gR',gR'',gT,gT',gT'') of 4*pi*sum_{m,n} E E^T/k^2 ; p=[r^(2l-2),r^(2l-3),r^(2l-4)] ; s=1-r^2"""
    l=arb(l);D=(2*l-3)*(2*l-1)*(2*l+3)*(2*l+5);t3=2*l+3;t5=2*l+5
    cR=6*l*(l+1)/D;cT=5*l*(l+1)/D
    q=((l*l*(l+2)/(t3*t3*t5), 3*l*(((2*l+1)*l-9)*l-5)/((l+1)*(2*l-1)*t3*t3*t5), 3*l*l*(((4*l-14)*l-56)*l-23)/((l+1)*(l+1)*D*t3)),
       (((((l+12)*l+39)*l+46)*l+15)/(2*(l+1)*t3*t3*t5), -5*l*(l+1)/(2*(2*l-1)*t3*t5), -cT))
    o=[]
    for c1,(A,B,C) in zip((cR,cT),q):
        # f=p*(A s^2+B s+C), s'=-2r
        v=(A*s+B)*s+C; o.append(c1*r+p[0]*v)
        if len(p)>1:
            n=2*l-2; w=2*A*s+B; dv=-2*r*w; ddv=-2*w+8*A*r*r
            o.append(c1+n*p[1]*v+p[0]*dv); o.append(n*(n-1)*p[2]*v+2*n*p[1]*dv+p[0]*ddv)
    return o
LR=600                                       # degrees summed one by one; the rest by the closed estimate
def rest(r,s):
    """sum over l>LR of g_l, for l>=600: c1<=.38/l^2, 0<=A<=.13, |B|<=.4/l, |C|<=.4/l^2 (checked in tail_check.py)"""
    t=(r*r)**LR; L=arb(LR)
    return arb('.38')*r/L+arb('.13')*s*t+arb('.4')/L*t+arb('.4')/L*t
def F(M,K,r,ball):
    """finite part sum_{k<=K} 4 pi E E^T (1/k^2-1/K^2): value, first and second derivative (radial, tangential)"""
    R=[arb(0)]*3;T=[arb(0)]*3;K2=arb(K)**2
    for (l,t),ks in M.items():
        L=l*(l+1);r2=r*r
        for k,cn in ks:
            y=k*r
            a,b=SS(l,y)
            w=arb(L)/r2-k*k           # a''=w a, a'=k b=:d (derivatives in r)
            d=k*b; dd=w*a
            aa=a*a;ad=a*d;q2=d*d+a*dd  # (a^2)''/2
            if t=='T': h=(aa,2*ad,2*q2)
            else:
                h=(aa,2*ad,2*q2); c=cn*L*2*(2*l+1)/2/(k*k)      # radial: (2l+1) L^2 f^2/r^2 /N2, f=a/(k r)
                g=c*L/L*L      # (2l+1) L^2/(N2 k^2) / r^4
                i4=1/(r2*r2)
                R[0]+=g*h[0]*i4; R[1]+=g*i4*(h[1]-4*h[0]/r); R[2]+=g*i4*(h[2]-8*h[1]/r+20*h[0]/r2)
                ddd=w*d-2*L*a/(r2*r)
                h=(d*d,2*d*dd,2*(dd*dd+d*ddd))                  # ((rf)')^2=(d/k)^2
            g=cn*L*(2*l+1)/2/(k*k)     # each tangential: (2l+1) L/2 * f^2 (T) or (rf)'^2/r^2 (P); both are h/(k^2 r^2)
            i2=1/r2
            T[0]+=g*h[0]*i2; T[1]+=g*i2*(h[1]-2*h[0]/r); T[2]+=g*i2*(h[2]-4*h[1]/r+6*h[0]/r2)
    return R,T
def prep(K):
    M=all_modes(K);K2=arb(K)**2
    return {(l,t):[(k,(1/(k*k)-1/K2)/norm2(l,t,k)) for k in z] for (l,t),z in M.items()}
W3=[(arb(2)/3,arb(1)/3),(arb(1)/2,arb(1)/2),(arb(0),arb(1))]
def cell(M,K,lo,hi):
    c=arb((lo+hi)/2);h=arb((hi-lo)/2*(1+1e-12)+1e-15);B=arb(float(c),float(h)*(1+1e-12));s=1-B*B;LK=int(K)
    vR=vT=dR=dT=arb(0);sR=sT=arb(0)
    s0=1-c*c;p=[arb(1),1/c,1/(c*c)];q=[arb(1),1/B,1/(B*B)]
    bi=B*B;ci=c*c;pb=arb(1);pc=arb(1);eR=eT=arb(0)
    lo2=arb(lo)**2;hi2=arb(hi)**2;pl=arb(1);ph=arb(1);I=arb(0,1)
    for l in range(1,LR+1):
        P=(pl+ph)/2+I*((ph-pl)/2).abs_upper()          # r^(2l-2) on the cell, monotone in r
        if l<=LK:
            g=G(l,c,s0,[pc,pc*p[1],pc*p[2]]);vR+=g[0];dR+=g[1];vT+=g[3];dT+=g[4]
            g=G(l,B,s,[P,P*q[1],P*q[2]]);sR+=g[2];sT+=g[5]
        else: g=G(l,B,s,[P]);eR+=g[0];eT+=g[1]
        pc*=ci;pl*=lo2;ph*=hi2
    e=rest(B,s);eR+=e;eT+=e
    r0,t0=F(M,K,c,False);r1,t1=F(M,K,B,True)
    vR-=r0[0];dR-=r0[1];sR-=r1[2];vT-=t0[0];dT-=t0[1];sT-=t1[2]
    f=arb.pi()*4;V=arb.pi()*4/3
    out=[]
    for x,y in W3:
        u=x*(vR+eR)+y*(vT+eT)+abs(x*dR+y*dT)*h+(x*sR+y*sT).abs_upper()*h*h/2
        out.append(float((u*V/f).upper()))
    return max(out),float((vR+eR).mid())/12.566,float((vT+eT).mid())/12.566
def centre(M,K,r0):
    """bound on [0,r0]: subtract only l=1 P modes, with j1(y)/y>=(1-y^2)/3 and S1'(y)/y>=(2/3)(1-3y^2/4)"""
    B=arb(r0/2,r0/2*(1+1e-12));s=1-B*B;R=T=arb(0);p=arb(1);r2=arb(r0*(1+1e-12))**2
    for l in range(1,LR+1):
        g=G(l,B,s,[p]);R+=g[0];T+=g[1];p=(p.upper()*r2)*arb(.5,.5)
    e=rest(B,s);R+=e;T+=e
    for k,cn in M[1,'P']:
        y2=k*k*r2
        R-=cn*k*k*4/3*(1-y2)**2;T-=cn*k*k*4/3*(1-y2*3/4)**2
    f=arb(1)/3
    return max(float((f*(x*R+y*T)).upper()) for x,y in W3)
if __name__=='__main__':
    K=float(sys.argv[1]);pt,n=int(sys.argv[2]),int(sys.argv[3]);h0=float(sys.argv[4]) if len(sys.argv)>4 else .0004
    M=prep(K);r=.1/K;cells=[]
    while r<1:
        # finer near the wall, geometric near the centre
        h=min(.006*r,h0*(4 if r<.8 else 2 if r<.95 else 1 if r<.992 else .1));b=min(1.,r+h);cells.append((r,b));r=b
    best=(centre(M,K,.1/K),0,.1/K)
    if pt==0: print('centre',best)
    for a,b in cells[pt::n]:
        v=cell(M,K,a,b)
        if v[0]>best[0]: best=(v[0],a,b)+v[1:]
        print('%.6f %.6f %.7f %.3e %.3e'%(a,b,*v))
    print('PART',pt,n,'cells',len(cells),'best',best)
