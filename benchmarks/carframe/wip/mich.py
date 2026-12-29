import sys,time,math; sys.path.insert(0,'/home/user/UFD/universal-form-discovery/tools')
import ufd_topology as T, numpy as np
k=sys.argv[1]; n=int(sys.argv[2])
# half-plane, L=1
w,h=1.0,1.0
X=np.array([(i/n,j/n) for i in range(0,n+1) for j in range(0,n+1)])   # half of it by symmetry: x=0 is the middle
at=lambda x,y:int(np.argmin(((X-[x,y])**2).sum(1)))
b=T.connect(X,3); f=np.zeros((len(X),2)); held=[2*i for i in range(len(X)) if X[i,0]==0]
if k=='point': f[at(0,0)]=(0,-.5); held.append(2*at(1,0)+1); exact=math.pi/2
else:
    # uniform load w=1 over rows of pins 2L apart; symmetric at the pin and at mid span
    held+=[2*i for i in range(len(X)) if X[i,0]==1]+[2*at(1,0)+1]
    for i in range(n+1): f[at(i/n,0)]=(0,-(1/n if 0<i<n else .5/n))
    exact=(4/3+math.pi/2)/2
t=time.time(); g=T.Ground(X,b,[f],held); r=g.solve(np.flatnonzero(g.length<3.1/n)); print(k,n,len(b),r['mass'],r['bound'],exact,r['mass']/exact-1,'%.0fs'%(time.time()-t))
