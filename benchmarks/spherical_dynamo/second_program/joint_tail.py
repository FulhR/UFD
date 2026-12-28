"""Second program for jtail.py: direct mode sums up to k<=K2 plus the density estimate of the rest.  joint_tail.py K K2 LAMBDA"""
import os,sys
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
from math import pi
from bess import jl_all,modes
K=float(sys.argv[1]);K2=float(sys.argv[2]);LAM=float(sys.argv[3]);TG=(.3,.35,.4,.45,.5,.55,.6,.65,.7,.8)
r=np.array([.002,.02,.1,.3,.5,.8,.9445,.9803,.99,.995,.998,.99975,1.])
M=modes(K2,.05 if K2>400 else .02);hR=np.zeros((2,len(r)));hT=hR*0
print('radial modes',sum(len(v) for v in M.values()),'Weyl leading term (2l+1 weighted)',2*(4*pi/3)*K2**3/(6*pi**2),'counted',sum((2*k[0]+1)*len(v) for k,v in M.items()),flush=True)
lm=max(k[0] for k in M);keys=list(M);ks=np.concatenate([M[k] for k in keys]);ls=np.concatenate([np.full(len(M[k]),k[0]) for k in keys]);ts=np.concatenate([np.full(len(M[k]),k[1]) for k in keys])
o=np.argsort(ls);ks,ls,ts=ks[o],ls[o],ts[o]
for s in range(0,len(ks),3000):
    k,l,t=ks[s:s+3000],ls[s:s+3000],ts[s:s+3000];i=np.arange(len(k));top=l.max()+1
    J=jl_all(top,k);a,b=J[l,i],J[l+1,i];am=(2*l+1)/k*a-b;I=.5*(a*a-am*b);L=l*(l+1)
    x=np.outer(k,r);X=jl_all(top,x);j=X[l,i];j1=X[l+1,i];dq=((l+1)[:,None]*j-x*j1)/r
    wt=(np.where(k*k<LAM,1/K**2,0),np.where(k*k<LAM,0,np.where(k<=K,2/K**2,1/k**2)));fac=(2*l+1)/(4*pi)
    # sum_m |Y|^2=(2l+1)/4pi ; sum_m |grad Y|^2 = L(2l+1)/4pi, half per direction
    N=np.where(t==0,k*k*L*I,k**4*L*I)
    a2=np.where((t==0)[:,None],j,dq)**2;b2=(L[:,None]*j/r)**2
    for q in(0,1):
        W=wt[q]*fac;hT[q]+=((W*L/2/N)[:,None]*a2).sum(0);hR[q]+=((W/N*(t==1))[:,None]*b2).sum(0)
rest=1/(3*pi**2*K2);V=4*pi/3
for i in range(len(r)):
    out=[]
    for t in TG:
        R=hR[0]+t*hR[1];T=hT[0]+t*hT[1];f=lambda a,b:V/2*max((2*a+b)/3,(a+b)/2,b)
        out.append(max(f(R[i]+t*rest,T[i]+t*rest) if r[i]<.98 else 0,f(R[i]+2*t*rest,T[i]) if r[i]>.98 else 0))
    print('%.5f'%r[i],*['%.6f'%v for v in out])
