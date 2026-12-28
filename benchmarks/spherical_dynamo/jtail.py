"""Certified constants C(t) >= (V/2) sup_x max_e tr(e^2 (H_A+t H_B))/|e|^2 for the pairs with a mode above K:
  H_A = sum_{low} E E^T/K^2,  H_B = 2 sum_{high, k<=K} E E^T/K^2 + sum_{k>K} E E^T/k^2.   jtail.py K LAMBDA part nparts [h0 [first]]"""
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
TG=[arb(v)/100 for v in(30,35,40,45,50,55,60,65,70,80)]
def F(M,r):
    """4 pi sum_{k<=K} c E E^T for the two weights (cA,cB): lists of value, first, second derivative (radial, tangential)"""
    z=lambda:[arb(0)]*3
    o=[(z(),z()),(z(),z())]
    for (l,t),ks in M.items():
        L=l*(l+1);r2=r*r;i2=1/r2;i4=i2*i2
        for k,iN,cs in ks:
            a,b=SS(l,k*r);w=L*i2-k*k;d=k*b;dd=w*a
            h=(a*a,2*a*d,2*(d*d+a*dd));hr=None
            if t=='P':
                g=iN*L*L*(2*l+1)/(k*k)
                hr=(g*h[0]*i4,g*i4*(h[1]-4*h[0]/r),g*i4*(h[2]-8*h[1]/r+20*h[0]*i2))
                ddd=w*d-2*L*a*i2/r
                h=(d*d,2*d*dd,2*(dd*dd+d*ddd))
            g=iN*L*(2*l+1)/2/(k*k)
            ht=(g*h[0]*i2,g*i2*(h[1]-2*h[0]/r),g*i2*(h[2]-4*h[1]/r+6*h[0]*i2))
            for (R,T),c in zip(o,cs):
                if c is None: continue
                for q in(0,1,2):
                    T[q]+=c*ht[q]
                    if hr: R[q]+=c*hr[q]
    return o
def prep(K,LAM):
    ctx.prec=200+int(2.2*K);M=all_modes(K);K2=arb(K)**2;o={}
    for (l,t),z in M.items():
        o[l,t]=[]
        for k in z:
            low=bool(k*k<LAM); assert low or bool(k*k>LAM)
            o[l,t].append((k,1/norm2(l,t,k),(1/K2,-1/(k*k)) if low else (None,2/K2-1/(k*k))))
    return o
W3=[(arb(2)/3,arb(1)/3),(arb(1)/2,arb(1)/2),(arb(0),arb(1))]
def cell(M,lo,hi):
    c=arb((lo+hi)/2);h=arb((hi-lo)/2*(1+1e-12)+1e-15);B=arb(float(c),float(h)*(1+1e-12));s=1-B*B;LK=max(l for l,_ in M)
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
    A0,B0=F(M,c);A1,B1=F(M,B);out=[]
    V=arb.pi()*4/3;f=V/(8*arb.pi())                       # (V/2)/(4 pi)
    for t in TG:
        best=0.
        for x,y in W3:
            v=[x*(A0[0][q]+t*B0[0][q])+y*(A0[1][q]+t*B0[1][q]) for q in(0,1)]
            s2=x*(A1[0][2]+t*B1[0][2])+y*(A1[1][2]+t*B1[1][2])+t*(x*sR+y*sT)
            u=v[0]+t*(x*(vR+eR)+y*(vT+eT))+abs(v[1]+t*(x*dR+y*dT))*h+s2.abs_upper()*h*h/2
            best=max(best,float((u*f).upper()))
        out.append(best)
    return out
def centre(M,r0):
    """bound on [0,r0]: every positive weight is kept with |j_l(y)|<=y^l/(2l+1)!!, |S_l'(y)|<=(l+1)y^l/(2l+1)!!*(1+y^2); negative ones only for l=1 P modes"""
    B=arb(r0/2,r0/2*(1+1e-12));s=1-B*B;R=T=arb(0);p=arb(1);r2=arb(r0*(1+1e-12))**2
    for l in range(1,LR+1):
        g=G(l,B,s,[p]);R+=g[0];T+=g[1];p=(p.upper()*r2)*arb(.5,.5)
    e=rest(B,s);R+=e;T+=e;o=[[arb(0),arb(0)],[R,T]]
    for (l,t),ks in M.items():
        L=l*(l+1);df=arb(1)
        for i in range(1,l+1): df*=2*i+1
        for k,iN,cs in ks:
            y=k*arb(r0*(1+1e-12));q=y**(l-1)/df;y2=y*y
            up=(0,iN*L*(2*l+1)/2*(y*q)**2) if t=='T' else (iN*(2*l+1)*(L*k*q)**2,iN*(2*l+1)*L/2*(k*(l+1)*q*(1+y2))**2)
            lo=(iN*k*k*4/3*(1-y2)**2,iN*k*k*4/3*(1-y2*3/4)**2) if (l,t)==(1,'P') else (0,0)
            for w,c in zip(o,cs):
                if c is None: continue
                for i in(0,1): w[i]+=c*(up[i] if bool(c>0) else lo[i])
    f=arb(1)/6
    return [max(float((f*(x*(o[0][0]+t*o[1][0])+y*(o[0][1]+t*o[1][1]))).upper()) for x,y in W3) for t in TG]
if __name__=='__main__':
    import os
    K=float(sys.argv[1]);LAM=float(sys.argv[2]);pt,n=int(sys.argv[3]),int(sys.argv[4]);h0=float(sys.argv[5]) if len(sys.argv)>5 else .0004
    first=int(sys.argv[6]) if len(sys.argv)>6 else 0          # skip cells already done elsewhere
    M=prep(K,LAM);r0=.1/K;r=r0;cells=[]
    while r<1:
        h=min(.006*r,h0*(4 if r<.8 else 2 if r<.95 else 1 if r<.992 else .1));b=min(1.,r+h);cells.append((r,b));r=b
    out='jtail_%g_%g_%d_%d.log'%(K,LAM,pt,n);done=set()
    if os.path.exists(out): done={z.split()[0] for z in open(out) if z.rstrip().endswith('END')}
    fo=open(out,'a');W=lambda key,a,b,v:print(key,'%.17g %.17g'%(a,b),*['%.9f'%(x+2e-9) for x in v],'END',file=fo,flush=True)
    if pt==0 and 'C' not in done: W('C',0,r0,centre(M,r0))
    for i in list(range(pt,len(cells),n))[first:]:
        if str(i) not in done: W(str(i),*cells[i],cell(M,*cells[i]))
    print('CELLS',len(cells),file=fo,flush=True)
