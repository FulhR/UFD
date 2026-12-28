"""Tests of the sharper split, points 1 to 4 of the page.   joint_split.py
algebra: random matrices.  flows: for every u of the basis, in seven families, S(u)+C must be larger than the exact sum over the modes up to K2;
the control without C must fail."""
import numpy as np
import joint_kernel as k
from joint_tail_wall import C
def algebra():
    g=np.random.default_rng(1);w1=9;w2=9;tight=0;t2=0
    for tr in range(4000):
        p,q=g.integers(1,6,2);A=g.normal(size=(p,p));A=A+A.T;A/=np.linalg.norm(A,2);m=g.uniform(.1,3);A*=m*g.choice([1,-1,.5])
        if g.random()<.5: A=m*np.outer(*(2*[np.eye(p)[0]]))
        H=g.normal(size=(q,q));H=(H+H.T)*g.uniform(0,2)
        v=g.normal(size=q)
        if g.random()<.5: H=np.outer(v,v)*g.uniform(0,1)
        B=g.normal(size=(p,q))*g.uniform(0,2)
        if g.random()<.5: B=np.outer(np.eye(p)[0],g.normal(size=q))
        if g.random()<.3 and np.linalg.matrix_rank(H)==1: B=np.outer(np.eye(p)[0],v)*g.uniform(0,2)
        top=np.linalg.eigvalsh(np.block([[A,B],[B.T,H]]))[-1];t=g.uniform(.2,1.5);P=(B**2).sum()+t*(H**2).sum()
        # smallest l>m with (l-m)(l-(l-m)/(4t))>=P : (1-1/(4t)) l^2 + ... solve by bisection where increasing
        f=lambda l:(l-m)*(l-(l-m)/(4*t))-P
        lo,hi=m,m+1e-9
        if t<=.25: continue
        while f(hi)<0: hi=m+(hi-m)*2
        for _ in range(80):
            c=(lo+hi)/2
            if f(c)<0: lo=c
            else: hi=c
        w1=min(w1,hi-top);tight=max(tight,top/hi)
        N=30;D=g.normal(size=(N,N));D=D+D.T;k=np.sort(g.uniform(1,10,N));K0,K=3,6;Q=np.linalg.qr(g.normal(size=(N,N)))[0];d=Q.T@D@Q;e=d/np.outer(k,k)
        lo_=k<=K0;hi_=~lo_;ins=k<=K;PL=(e[np.ix_(lo_,hi_)]**2).sum();PH=(e[np.ix_(hi_,hi_)]**2).sum()
        DE=(d**2).sum(0)/k**2                 # |D E_a|^2
        wt=np.where(lo_[:,None],hi_[None,:]-k[None,:]**2/K**2,t*(hi_[None,:]-2*k[None,:]**2/K**2));S=(wt*e**2)[np.ix_(ins,ins)].sum()
        C=(DE[lo_]).sum()/K**2+t*(2*DE[hi_&ins].sum()/K**2+(DE[~ins]/k[~ins]**2).sum())
        w2=min(w2,(S+C-PL-t*PH)/(PL+t*PH));t2=max(t2,(PL+t*PH)/(S+C))
    print('step 1: smallest margin %.2e, tightest ratio %.6f'%(w1,tight));print('steps 2-4: smallest relative margin %.2e, tightest ratio %.4f'%(w2,t2))
def flows():
    K,LAM,K2=60.,400.,115.;N=int(1.45*K2)+130;td=[(1,0),(1,1),(2,0),(3,1),(6,0),(12,1),(25,0)]
    r=np.array([.3,.9,.97,.98,.985,.99,.993,.996,1.]);c=C(K,LAM,(.4,),300,r)[0].max();print('C(0.4) K=60: %.7f'%c)
    k.setup(K,LAM,N);A={z:k.form(*z,90) for z in td};k.setup(K2,LAM,N,plain=1);
    for z in td:
        B=k.form(*z,90);S=A[z][0]+.4*A[z][1];E=B[0]+.4*B[1];print('%d %s  max S+C %.6f  max exact(k<=%g) %.6f  smallest eigenvalue of S+C-exact %.6f  of S-exact (control, without C) %.6f'%(z[0],'TP'[z[1]],np.linalg.eigvalsh(S)[-1]+c,K2,np.linalg.eigvalsh(E)[-1],np.linalg.eigvalsh(S+c*np.eye(90)-E)[0],np.linalg.eigvalsh(S-E)[0]),flush=True)
if __name__=='__main__': algebra();flows()
