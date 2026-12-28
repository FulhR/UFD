"""Second route to C(t) of jtail.py: modes summed one by one up to K2, and above K2 the known field density next to a flat conducting wall
(1-3q radial, 1-1.5(s+q) tangential, z=2kd at a distance d).   joint_tail_wall.py K LAMBDA K2   compares t=.4 with the certified cells"""
import os,sys
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
from math import pi
from bess import jl_all,modes
def rest(K2,r):
    y=(np.polynomial.legendre.leggauss(4000)[0]+1)/2;w=np.polynomial.legendre.leggauss(4000)[1]/2;k=K2/y   # int dk/k^2 = int dy /K2
    o=[]
    for x in r:
        z=2*k*(1-x)
        with np.errstate(all='ignore'):
            q=np.where(z<1e-2,-1/3+z*z/30,np.cos(z)/z**2-np.sin(z)/z**3);s=np.where(z<1e-9,1,np.sin(z)/z)
        o.append(((w*(1-3*q)).sum(),(w*(1-1.5*(s+q))).sum()))
    return np.array(o).T/(3*pi**2*K2)
def C(K,LAM,ts,K2,r):
    M=modes(K2,.05);H=np.zeros((2,2,len(r)));k=np.concatenate(list(M.values()));l=np.concatenate([np.full(len(v),q[0]) for q,v in M.items()]);t=np.concatenate([np.full(len(v),q[1]) for q,v in M.items()])
    o=np.argsort(l);k,l,t=k[o],l[o],t[o]
    for s in range(0,len(k),3000):
        kk,ll,tt=k[s:s+3000],l[s:s+3000],t[s:s+3000];i=np.arange(len(kk));top=ll.max()+1;J=jl_all(top,kk);a,b=J[ll,i],J[ll+1,i];am=(2*ll+1)/kk*a-b
        L=ll*(ll+1);N=np.where(tt==0,kk*kk,kk**4)*L*.5*(a*a-am*b);x=np.outer(kk,r);X=jl_all(top,x);j=X[ll,i];dq=((ll+1)[:,None]*j-x*X[ll+1,i])/r
        c=(2*ll+1)/(4*pi)/N;eT=(c*L/2)[:,None]*np.where((tt==0)[:,None],j,dq)**2;eR=(c*(tt==1))[:,None]*(L[:,None]*j/r)**2
        low=kk*kk<LAM
        for q,wt in enumerate((low/K**2,np.where(low,0,np.where(kk<=K,2/K**2,1/kk**2)))): H[q,0]+=wt@eR;H[q,1]+=wt@eT
    z=rest(K2,r);out=[]
    for tq in ts:
        R=H[0,0]+tq*(H[1,0]+z[0]);T=H[0,1]+tq*(H[1,1]+z[1]);out.append(2*pi/3*np.max([(2*R+T)/3,(R+T)/2,T],0))
    return out
if __name__=='__main__':
    K,L,K2=map(float,sys.argv[1:4]);r=np.array([.05,.3,.7,.8,.9445,.97,.98,.985,.99,.992,.994,.995,.996,.997,.998,.999,.9995,1.]);o=C(K,L,(.4,),K2,r)[0]
    log=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','logs','jtail_%g_%g.log'%(K,L));cells=[list(map(float,z.split()[1:6])) for z in open(log) if z.split()[0].isdigit()]
    for x,v in zip(r,o):
        c=[q[4] for q in cells if q[0]<=x<=q[1]];print('%.5f second %.7f certified %.7f ratio %.4f'%(x,v,min(c),min(c)/v))
    print('max',o.max(),'certified max',max(q[4] for q in cells))
