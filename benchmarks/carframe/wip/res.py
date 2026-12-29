import sys; sys.argv=['x']; exec(open('/tmp/car/lp.py').read().split("if __name__")[0])
c=Car(); b,t=c.bars(1.2); g,_=ground(c,'carbon tube',b,t)
from scipy import sparse; from scipy.sparse.linalg import lsqr
A=sparse.hstack([g.B,g.P]).tocsr(); names={}
for k,v in c.sets.items():
    for i in v: names.setdefault(i,k)
for k,f in c.loads.items():
    r=lsqr(A,-f.ravel(),atol=1e-12,btol=1e-12,iter_lim=20000)[0]; e=(A@r+f.ravel()).reshape(-1,3); j=np.argsort(-np.abs(e).max(1))[:5]
    print(k,[(names[i],c.x[i].tolist(),e[i].round(0).tolist()) for i in j if np.abs(e[i]).max()>1])
