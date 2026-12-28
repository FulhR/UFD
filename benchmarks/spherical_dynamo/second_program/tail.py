"""Second program for R_tail(K): direct sum over the modes k<=K2 of E E^T/max(K,k)^2, |curl E|=1. The part above K2 is estimated from the
density of modes, inside the ball (1,1) and at the wall (2,0).   tail.py K K2"""
import os,sys
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
from math import pi
from bess import jl_all,modes
K=float(sys.argv[1]);K2=float(sys.argv[2])
r=np.array([.002,.02,.1,.3,.5,.8,.9445,.9803,.99,.995,.998,.99975,1.])
M=modes(K2,.05 if K2>400 else .02);hR=np.zeros(len(r));hT=np.zeros(len(r));cnt=0
print('radial modes',sum(len(v) for v in M.values()),'Weyl leading term (2l+1 weighted)',2*(4*pi/3)*K2**3/(6*pi**2),'counted',sum((2*k[0]+1)*len(v) for k,v in M.items()),flush=True)
lm=max(k[0] for k in M);keys=list(M);ks=np.concatenate([M[k] for k in keys]);ls=np.concatenate([np.full(len(M[k]),k[0]) for k in keys]);ts=np.concatenate([np.full(len(M[k]),k[1]) for k in keys])
o=np.argsort(ls);ks,ls,ts=ks[o],ls[o],ts[o]
for s in range(0,len(ks),3000):
    k,l,t=ks[s:s+3000],ls[s:s+3000],ts[s:s+3000];i=np.arange(len(k));top=l.max()+1
    J=jl_all(top,k);a,b=J[l,i],J[l+1,i];am=(2*l+1)/k*a-b;I=.5*(a*a-am*b);L=l*(l+1)
    x=np.outer(k,r);X=jl_all(top,x);j=X[l,i];j1=X[l+1,i];dq=((l+1)[:,None]*j-x*j1)/r
    W=1/np.maximum(K,k)**2*(2*l+1)/(4*pi)
    # sum_m |Y|^2=(2l+1)/4pi ; sum_m |grad Y|^2 = L(2l+1)/4pi, half per direction
    N=np.where(t==0,k*k*L*I,k**4*L*I)
    hT+=((W*L/2/N)[:,None]*np.where((t==0)[:,None],j,dq)**2).sum(0)
    hR+=((W/N*(t==1))[:,None]*(L[:,None]*j/r)**2).sum(0)
rest=1/(3*pi**2*K2)
V=4*pi/3
f=lambda R,T:V*np.max([(2*R+T)/3,(R+T)/2,T],0)
for i in range(len(r)): print('r %.5f'%r[i],'hR %.4e hT %.4e'%(hR[i],hT[i]),'k<=K2 only %.7f'%f(hR[i],hT[i]),'with bulk rest %.7f'%f(hR[i]+rest,hT[i]+rest),'with wall rest (2,0) %.7f'%f(hR[i]+2*rest,hT[i]))
