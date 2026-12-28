"""No-slip velocity basis: certified node values and Gram matrix (ball arithmetic)."""
from flint import arb,arb_mat,ctx
PREC=420
def gauss(N):
    ctx.prec=PREC
    x=[];w=[]
    for i in range(N):
        a,b=arb.legendre_p_root(N,i,weight=True); x.append((a+1)/2); w.append(b/2)
    return x,w
def jac(n,b,y):
    """P_k^{(0,b)}(y), k=0..n+1, and derivatives"""
    P=[arb(1),(-b+(2+b)*y)/2];d=[arb(0),(2+b)/2]
    for k in range(2,n+1):
        c=2*k+b;a1=2*k*(k+b)*(c-2);a2=-(c-1)*b*b/a1;a3=(c-2)*(c-1)*c/a1;a4=2*(k-1)*(k+b-1)*c/a1;e=a2+a3*y
        P.append(e*P[-1]-a4*P[-2]); d.append(a3*P[-2]+e*d[-1]-a4*d[-2])
    return P,d
def basis(l,ty,D,x):
    """list over basis index of rows (U0,Us) at nodes: radial amplitude and tangential amplitude; plus curl rows for the Gram matrix.
    u=T(f): V=(0,s f,s f); u=P(f): V=(L f/r,-s (rf)'/r,s (rf)'/r); |curl T(f)|^2=int L[L f^2+(rf)'^2], |curl P(f)|^2=int L (L f/r -(rf)'')^2."""
    ctx.prec=PREC; n=max(1,(D-l)//2+3); L=l*(l+1); s=arb(L).sqrt(); b=arb(2*l+1)/2
    A=[[] for _ in range(n)];B=[[] for _ in range(n)];G=[[] for _ in range(n)]
    for r in x:
        y=2*r*r-1;P,d=jac(n+1,b,y);rl=r**l
        dd=[((k*(k+b+1))*P[k]*(-1)-(b-(b+2)*y)*d[k])/(1-y*y) for k in range(n+2)]
        for i in range(1,n+1):
            a,m,c=2*l+4*i+1,2*l+4*i+3,2*l+4*i+5
            if ty=='T': q,dq,ddq=[Z[i]-Z[i-1] for Z in(P,d,dd)];N=arb(L*a).sqrt()
            else: q,dq,ddq=[a*Z[i+1]-2*m*Z[i]+c*Z[i-1] for Z in(P,d,dd)];N=arb(L*m).sqrt()*a*c
            f=rl*q/N; g=rl*((l+1)*q+4*r*r*dq)/N                 # f, (r f)'
            if ty=='T':
                A[i-1].append(f*0);B[i-1].append(s*f);G[i-1]+=[L*f,s*g]
            else:
                A[i-1].append(L*f/r);B[i-1].append(s*g/r)
                # (r f)''=d/dr[r^l((l+1)q+4r^2 q')]
                h=rl/r*(l*((l+1)*q+4*r*r*dq)+4*r*r*((l+1)*dq+2*dq+4*r*r*ddq))/N
                G[i-1].append(s*(L*f/r-h))
    return A,B,G
if __name__=='__main__':
    import time
    for l,t,D in((1,'T',20),(1,'P',20),(6,'P',30),(3,'T',180),(4,'P',180),(150,'P',180)):
        t0=time.time();x,w=gauss(D+8);A,B,G=basis(l,t,D,x);n=len(A)
        rep=len(G[0])//len(x);W=[u.sqrt() for u in w for _ in range(rep)]
        M=arb_mat(n,len(W),[g*u for r in G for g,u in zip(r,W)]);Q=M*M.transpose()
        e=max(float((Q[i,j]-(i==j)).abs_upper()) for i in range(n) for j in range(n));print(l,t,D,'n',n,'max|Gram-I|',e,'t %.1f'%(time.time()-t0))
